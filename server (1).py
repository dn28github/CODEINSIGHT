#!/usr/bin/env python3
"""
CodeInsight Backend — Flask + SQLite
Run:  python3 server.py
API:  http://localhost:3001/api/...
"""

import sqlite3, hashlib, hmac, json, time, os, base64, re
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, g

# ─── Config ────────────────────────────────────────────────────────────────
SECRET   = os.environ.get("JWT_SECRET", "codeinsight-super-secret-2024")
DB_PATH  = os.path.join(os.path.dirname(__file__), "codeinsight.db")
PORT     = int(os.environ.get("PORT", 3001))

app = Flask(__name__)

# ─── CORS (manual, no package needed) ─────────────────────────────────────
@app.after_request
def add_cors(r):
    r.headers["Access-Control-Allow-Origin"]  = "*"
    r.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    r.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return r

@app.route("/api/<path:p>", methods=["OPTIONS"])
def preflight(p): return jsonify({}), 200

# ═══════════════════════════════════════════════════════════════════════════
#  DATABASE
# ═══════════════════════════════════════════════════════════════════════════
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(_): 
    db = g.pop("db", None)
    if db: db.close()

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            username    TEXT    UNIQUE NOT NULL,
            password    TEXT    NOT NULL,
            created_at  TEXT    DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS problems (
            id           INTEGER PRIMARY KEY,
            title        TEXT NOT NULL,
            difficulty   TEXT NOT NULL,
            acceptance   TEXT NOT NULL,
            time_limit   REAL NOT NULL,
            description  TEXT NOT NULL,
            examples     TEXT NOT NULL,
            constraints  TEXT NOT NULL,
            test_cases   TEXT NOT NULL,
            starter_code TEXT NOT NULL,
            optimal_code TEXT NOT NULL,
            slow_code    TEXT NOT NULL,
            slow_lines   TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS submissions (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id      INTEGER NOT NULL REFERENCES users(id),
            problem_id   INTEGER NOT NULL REFERENCES problems(id),
            code         TEXT NOT NULL,
            verdict      TEXT NOT NULL,
            time_ms      REAL,
            submitted_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS user_progress (
            user_id    INTEGER NOT NULL REFERENCES users(id),
            problem_id INTEGER NOT NULL REFERENCES problems(id),
            status     TEXT NOT NULL,
            points     INTEGER DEFAULT 0,
            updated_at TEXT DEFAULT (datetime('now')),
            PRIMARY KEY (user_id, problem_id)
        );
    """)
    conn.commit()

    # ── Seed users ──────────────────────────────────────────────────────────
    seed_users = [
        ("admin",   "1234"),
        ("student", "pass123"),
        ("coder",   "code42"),
        ("Avrit",   "avrit123"),
        ("Lakshmi", "lak123"),
        ("Durgesh", "dur123"),
        ("Shally",  "sha123"),
    ]
    for uname, pwd in seed_users:
        exists = conn.execute("SELECT id FROM users WHERE username=?", (uname,)).fetchone()
        if not exists:
            conn.execute("INSERT INTO users (username,password) VALUES (?,?)",
                         (uname, hash_password(pwd)))

    # ── Seed problems ───────────────────────────────────────────────────────
    PROBLEMS = [
      {
        "id": 1, "title": "Two Sum", "difficulty": "easy", "acceptance": "49.2%", "time_limit": 2,
        "description": "Given an array of integers <code>nums</code> and an integer <code>target</code>, return indices of the two numbers such that they add up to target.\n\nYou may assume that each input would have exactly one solution, and you may not use the same element twice.",
        "examples": [
          {"input": "nums = [2,7,11,15], target = 9", "output": "[0,1]", "explanation": "Because nums[0] + nums[1] == 9, we return [0, 1]."},
          {"input": "nums = [3,2,4], target = 6",     "output": "[1,2]", "explanation": "nums[1] + nums[2] == 6."}
        ],
        "constraints": ["2 ≤ nums.length ≤ 10⁴", "-10⁹ ≤ nums[i] ≤ 10⁹", "Only one valid answer exists."],
        "test_cases": [
          {"input": "[2,7,11,15]\n9", "expected": "[0, 1]"},
          {"input": "[3,2,4]\n6",     "expected": "[1, 2]"},
          {"input": "[3,3]\n6",       "expected": "[0, 1]"}
        ],
        "starter_code": "def two_sum(nums, target):\n    # Write your solution here\n    pass\n\nimport sys\ndata = sys.stdin.read().split('\\n')\nnums = list(map(int, data[0].strip()[1:-1].split(',')))\ntarget = int(data[1].strip())\nprint(two_sum(nums, target))",
        "optimal_code": "def two_sum(nums, target):\n    seen = {}\n    for i, n in enumerate(nums):\n        if target - n in seen:\n            return [seen[target - n], i]\n        seen[n] = i",
        "slow_code":    "def two_sum(nums, target):\n    for i in range(len(nums)):\n        for j in range(i+1, len(nums)):\n            if nums[i] + nums[j] == target:\n                return [i, j]",
        "slow_lines": [
          {"line": 2, "code": "    for i in range(len(nums)):",          "type": "critical", "time": "O(n²)",    "msg": "Outer loop — brute force. Use a hash map for O(n)."},
          {"line": 3, "code": "        for j in range(i+1, len(nums)):", "type": "critical", "time": "95% time", "msg": "Nested loop is the primary bottleneck."}
        ]
      },
      {
        "id": 2, "title": "Palindrome Number", "difficulty": "easy", "acceptance": "53.8%", "time_limit": 2,
        "description": "Given an integer <code>x</code>, return <code>true</code> if <code>x</code> is a palindrome, and <code>false</code> otherwise.\n\nA palindrome reads the same backward as forward.",
        "examples": [
          {"input": "x = 121",  "output": "true",  "explanation": "121 reads as 121 from left to right and right to left."},
          {"input": "x = -121", "output": "false", "explanation": "From left to right it reads -121."}
        ],
        "constraints": ["-2³¹ ≤ x ≤ 2³¹ - 1"],
        "test_cases": [
          {"input": "121",  "expected": "True"},
          {"input": "-121", "expected": "False"},
          {"input": "10",   "expected": "False"}
        ],
        "starter_code": "def is_palindrome(x):\n    # Write your solution here\n    pass\n\nimport sys\nx = int(sys.stdin.read().strip())\nprint(is_palindrome(x))",
        "optimal_code": "def is_palindrome(x):\n    if x < 0: return False\n    s = str(x)\n    return s == s[::-1]",
        "slow_code":    "def is_palindrome(x):\n    if x < 0: return False\n    digits = []\n    temp = x\n    while temp > 0:\n        digits.append(temp % 10)\n        temp //= 10\n    for i in range(len(digits) // 2):\n        if digits[i] != digits[len(digits)-1-i]:\n            return False\n    return True",
        "slow_lines": [
          {"line": 4, "code": "    while temp > 0:", "type": "warning", "time": "O(log n)", "msg": "While loop for digit extraction is less efficient than string conversion."},
          {"line": 7, "code": "    for i in range(len(digits) // 2):", "type": "warning", "time": "40% time", "msg": "Manual comparison loop — Python string slicing [::-1] is more optimized."}
        ]
      },
      {
        "id": 3, "title": "Longest Substring Without Repeating Characters", "difficulty": "medium", "acceptance": "34.1%", "time_limit": 1.5,
        "description": "Given a string <code>s</code>, find the length of the longest substring without repeating characters.\n\nA substring is a contiguous non-empty sequence of characters within a string.",
        "examples": [
          {"input": 's = "abcabcbb"', "output": "3", "explanation": 'The answer is "abc", with the length of 3.'},
          {"input": 's = "bbbbb"',   "output": "1", "explanation": 'The answer is "b", with the length of 1.'}
        ],
        "constraints": ["0 ≤ s.length ≤ 5×10⁴", "s consists of English letters, digits, symbols and spaces."],
        "test_cases": [
          {"input": "abcabcbb", "expected": "3"},
          {"input": "bbbbb",    "expected": "1"},
          {"input": "pwwkew",   "expected": "3"}
        ],
        "starter_code": "def length_of_longest_substring(s):\n    # Sliding window approach\n    pass\n\nimport sys\ns = sys.stdin.read().strip()\nprint(length_of_longest_substring(s))",
        "optimal_code": "def length_of_longest_substring(s):\n    char_set = set()\n    left = 0\n    max_len = 0\n    for right in range(len(s)):\n        while s[right] in char_set:\n            char_set.remove(s[left])\n            left += 1\n        char_set.add(s[right])\n        max_len = max(max_len, right - left + 1)\n    return max_len",
        "slow_code":    "def length_of_longest_substring(s):\n    max_len = 0\n    for i in range(len(s)):\n        for j in range(i+1, len(s)+1):\n            substr = s[i:j]\n            if len(set(substr)) == len(substr):\n                max_len = max(max_len, j-i)\n    return max_len",
        "slow_lines": [
          {"line": 3, "code": "    for i in range(len(s)):",             "type": "critical", "time": "O(n³)",        "msg": "Outer loop — brute force. Use sliding window for O(n)."},
          {"line": 4, "code": "        for j in range(i+1, len(s)+1):", "type": "critical", "time": "87% time",     "msg": "Nested loop creates O(n²) substrings."},
          {"line": 5, "code": "            substr = s[i:j]",            "type": "warning",  "time": "String alloc", "msg": "Creating substring on each iteration is memory-intensive."}
        ]
      },
      {
        "id": 4, "title": "Container With Most Water", "difficulty": "medium", "acceptance": "54.9%", "time_limit": 1.5,
        "description": "You are given an integer array <code>height</code> of length <code>n</code>. Find two lines that form a container with the most water.\n\nReturn the maximum amount of water a container can store.",
        "examples": [
          {"input": "height = [1,8,6,2,5,4,8,3,7]", "output": "49", "explanation": "min(8,7) × (8-1) = 49."},
          {"input": "height = [1,1]",                "output": "1",  "explanation": "Only two lines available."}
        ],
        "constraints": ["2 ≤ n ≤ 10⁵", "0 ≤ height[i] ≤ 10⁴"],
        "test_cases": [
          {"input": "[1,8,6,2,5,4,8,3,7]", "expected": "49"},
          {"input": "[1,1]",                "expected": "1"},
          {"input": "[4,3,2,1,4]",          "expected": "16"}
        ],
        "starter_code": "def max_area(height):\n    # Two pointer approach\n    pass\n\nimport sys\ndata = sys.stdin.read().strip()\nheight = list(map(int, data[1:-1].split(',')))\nprint(max_area(height))",
        "optimal_code": "def max_area(height):\n    left, right = 0, len(height) - 1\n    max_water = 0\n    while left < right:\n        water = min(height[left], height[right]) * (right - left)\n        max_water = max(max_water, water)\n        if height[left] < height[right]: left += 1\n        else: right -= 1\n    return max_water",
        "slow_code":    "def max_area(height):\n    max_water = 0\n    for i in range(len(height)):\n        for j in range(i+1, len(height)):\n            water = min(height[i], height[j]) * (j - i)\n            if water > max_water:\n                max_water = water\n    return max_water",
        "slow_lines": [
          {"line": 3, "code": "    for i in range(len(height)):",             "type": "critical", "time": "O(n²)",    "msg": "Brute force O(n²). Use two-pointer for O(n)."},
          {"line": 4, "code": "        for j in range(i+1, len(height)):", "type": "critical", "time": "96% time", "msg": "Inner loop is the primary bottleneck."}
        ]
      },
      {
        "id": 5, "title": "Median of Two Sorted Arrays", "difficulty": "hard", "acceptance": "40.6%", "time_limit": 1,
        "description": "Given two sorted arrays <code>nums1</code> and <code>nums2</code>, return the median of the two sorted arrays.\n\nThe overall run time complexity should be <code>O(log(m+n))</code>.",
        "examples": [
          {"input": "nums1 = [1,3], nums2 = [2]",   "output": "2.00000", "explanation": "Merged = [1,2,3], median is 2."},
          {"input": "nums1 = [1,2], nums2 = [3,4]", "output": "2.50000", "explanation": "Merged = [1,2,3,4], median is 2.5."}
        ],
        "constraints": ["0 ≤ m, n ≤ 1000", "0 ≤ m + n ≤ 2000"],
        "test_cases": [
          {"input": "[1,3]\n[2]",   "expected": "2.0"},
          {"input": "[1,2]\n[3,4]", "expected": "2.5"},
          {"input": "[0,0]\n[0,0]", "expected": "0.0"}
        ],
        "starter_code": "def find_median_sorted_arrays(nums1, nums2):\n    # Binary search approach for O(log(m+n))\n    pass\n\nimport sys\nlines = sys.stdin.read().split('\\n')\nnums1 = list(map(int, lines[0].strip()[1:-1].split(',')))\nnums2 = list(map(int, lines[1].strip()[1:-1].split(',')))\nprint(find_median_sorted_arrays(nums1, nums2))",
        "optimal_code": "def find_median_sorted_arrays(nums1, nums2):\n    merged = sorted(nums1 + nums2)\n    n = len(merged)\n    if n % 2 == 1: return float(merged[n//2])\n    return (merged[n//2-1] + merged[n//2]) / 2",
        "slow_code":    "def find_median_sorted_arrays(nums1, nums2):\n    merged = []\n    i, j = 0, 0\n    while i < len(nums1) and j < len(nums2):\n        if nums1[i] <= nums2[j]: merged.append(nums1[i]); i += 1\n        else: merged.append(nums2[j]); j += 1\n    merged += nums1[i:]; merged += nums2[j:]\n    n = len(merged)\n    if n % 2 == 1: return float(merged[n//2])\n    return (merged[n//2-1] + merged[n//2]) / 2",
        "slow_lines": [
          {"line": 3, "code": "    while i < len(nums1) and j < len(nums2):", "type": "warning", "time": "O(m+n)", "msg": "Manual merge is O(m+n) — binary search achieves O(log(m+n))."}
        ]
      },
      {
        "id": 6, "title": "Trapping Rain Water", "difficulty": "hard", "acceptance": "60.7%", "time_limit": 1,
        "description": "Given <code>n</code> non-negative integers representing an elevation map, compute how much water it can trap after raining.",
        "examples": [
          {"input": "height = [0,1,0,2,1,0,1,3,2,1,2,1]", "output": "6", "explanation": "The elevation map traps 6 units of rain water."},
          {"input": "height = [4,2,0,3,2,5]",               "output": "9", "explanation": "9 units of water are trapped."}
        ],
        "constraints": ["1 ≤ n ≤ 2×10⁴", "0 ≤ height[i] ≤ 10⁵"],
        "test_cases": [
          {"input": "[0,1,0,2,1,0,1,3,2,1,2,1]", "expected": "6"},
          {"input": "[4,2,0,3,2,5]",               "expected": "9"},
          {"input": "[3,0,0,2,0,4]",               "expected": "10"}
        ],
        "starter_code": "def trap(height):\n    # Two-pointer or DP approach\n    pass\n\nimport sys\ndata = sys.stdin.read().strip()\nheight = list(map(int, data[1:-1].split(',')))\nprint(trap(height))",
        "optimal_code": "def trap(height):\n    left, right = 0, len(height) - 1\n    left_max = right_max = 0\n    water = 0\n    while left < right:\n        if height[left] < height[right]:\n            if height[left] >= left_max: left_max = height[left]\n            else: water += left_max - height[left]\n            left += 1\n        else:\n            if height[right] >= right_max: right_max = height[right]\n            else: water += right_max - height[right]\n            right -= 1\n    return water",
        "slow_code":    "def trap(height):\n    n = len(height)\n    water = 0\n    for i in range(n):\n        left_max = max(height[:i+1])\n        right_max = max(height[i:])\n        water += min(left_max, right_max) - height[i]\n    return water",
        "slow_lines": [
          {"line": 4, "code": "        left_max = max(height[:i+1])", "type": "critical", "time": "O(n) each", "msg": "Recomputing max from slice every iteration = O(n²) total."},
          {"line": 5, "code": "        right_max = max(height[i:])",   "type": "critical", "time": "O(n) each", "msg": "Same issue — max(height[i:]) slices the array each iteration."},
          {"line": 3, "code": "    for i in range(n):",                 "type": "warning",  "time": "O(n²)",     "msg": "Outer loop + inner O(n) ops = O(n²). Use two-pointer for O(n)."}
        ]
      }
    ]

    for p in PROBLEMS:
        exists = conn.execute("SELECT id FROM problems WHERE id=?", (p["id"],)).fetchone()
        if not exists:
            conn.execute("""
                INSERT INTO problems
                  (id,title,difficulty,acceptance,time_limit,description,
                   examples,constraints,test_cases,starter_code,optimal_code,slow_code,slow_lines)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                p["id"], p["title"], p["difficulty"], p["acceptance"], p["time_limit"],
                p["description"],
                json.dumps(p["examples"]), json.dumps(p["constraints"]),
                json.dumps(p["test_cases"]),
                p["starter_code"], p["optimal_code"], p["slow_code"],
                json.dumps(p["slow_lines"])
            ))

    # Seed fake leaderboard progress
    fake = [
        ("Avrit",   [1,2,3,4]),
        ("Lakshmi", [1,2,3]),
        ("Durgesh", [1,2]),
        ("Shally",  [1]),
    ]
    for uname, pids in fake:
        row = conn.execute("SELECT id FROM users WHERE username=?", (uname,)).fetchone()
        if row:
            uid = row["id"]
            for pid in pids:
                prob = conn.execute("SELECT difficulty FROM problems WHERE id=?", (pid,)).fetchone()
                if prob:
                    pts = 200 if prob["difficulty"]=="hard" else (150 if prob["difficulty"]=="medium" else 100)
                    exists = conn.execute("SELECT 1 FROM user_progress WHERE user_id=? AND problem_id=?", (uid, pid)).fetchone()
                    if not exists:
                        conn.execute(
                            "INSERT INTO user_progress (user_id,problem_id,status,points) VALUES (?,?,'solved',?)",
                            (uid, pid, pts)
                        )
    conn.commit()
    conn.close()
    print("✅ Database initialized and seeded.")

# ═══════════════════════════════════════════════════════════════════════════
#  JWT helpers (pure stdlib — no PyJWT needed)
# ═══════════════════════════════════════════════════════════════════════════
import hmac as _hmac, hashlib as _hashlib

def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

def _b64url_decode(s: str) -> bytes:
    pad = 4 - len(s) % 4
    return base64.urlsafe_b64decode(s + "=" * (pad % 4))

def create_token(payload: dict, expires_days=7) -> str:
    header  = _b64url(json.dumps({"alg":"HS256","typ":"JWT"}).encode())
    payload = dict(payload, exp=int(time.time()) + expires_days * 86400)
    body    = _b64url(json.dumps(payload).encode())
    sig     = _b64url(_hmac.new(SECRET.encode(), f"{header}.{body}".encode(), _hashlib.sha256).digest())
    return f"{header}.{body}.{sig}"

def verify_token(token: str) -> dict:
    parts = token.split(".")
    if len(parts) != 3: raise ValueError("Bad token")
    header, body, sig = parts
    expected = _b64url(_hmac.new(SECRET.encode(), f"{header}.{body}".encode(), _hashlib.sha256).digest())
    if not _hmac.compare_digest(sig, expected): raise ValueError("Bad signature")
    payload = json.loads(_b64url_decode(body))
    if payload.get("exp", 0) < time.time(): raise ValueError("Token expired")
    return payload

# Password hashing (sha256 + salt — simple, no bcrypt dep)
def hash_password(pwd: str) -> str:
    salt = os.urandom(16).hex()
    h    = _hashlib.sha256((salt + pwd).encode()).hexdigest()
    return f"{salt}:{h}"

def check_password(pwd: str, stored: str) -> bool:
    try:
        salt, h = stored.split(":")
        return _hmac.compare_digest(h, _hashlib.sha256((salt + pwd).encode()).hexdigest())
    except:
        return False

def require_auth():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None, jsonify({"error": "No token provided"}), 401
    try:
        return verify_token(header[7:]), None, None
    except Exception as e:
        return None, jsonify({"error": str(e)}), 401

# ═══════════════════════════════════════════════════════════════════════════
#  AUTH ROUTES
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    username = data.get("username", "").strip()
    password = data.get("password", "")
    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400

    db   = get_db()
    user = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    if not user or not check_password(password, user["password"]):
        return jsonify({"error": "Invalid credentials"}), 401

    token = create_token({"id": user["id"], "username": user["username"]})
    return jsonify({"token": token, "username": user["username"], "id": user["id"]})

@app.route("/api/auth/register", methods=["POST"])
def register():
    data = request.get_json() or {}
    username = data.get("username", "").strip()
    password = data.get("password", "")
    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400
    if len(username) < 3:
        return jsonify({"error": "Username must be at least 3 characters"}), 400
    if len(password) < 4:
        return jsonify({"error": "Password must be at least 4 characters"}), 400

    db = get_db()
    if db.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone():
        return jsonify({"error": "Username already taken"}), 409

    db.execute("INSERT INTO users (username,password) VALUES (?,?)",
               (username, hash_password(password)))
    db.commit()
    row = db.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
    token = create_token({"id": row["id"], "username": username})
    return jsonify({"token": token, "username": username, "id": row["id"]}), 201

# ═══════════════════════════════════════════════════════════════════════════
#  PROBLEMS
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/api/problems")
def list_problems():
    user_id = None
    header  = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        try: user_id = verify_token(header[7:])["id"]
        except: pass

    db   = get_db()
    rows = db.execute("""
        SELECT p.id, p.title, p.difficulty, p.acceptance, p.time_limit,
               up.status, up.points
        FROM problems p
        LEFT JOIN user_progress up ON up.problem_id=p.id AND up.user_id=?
        ORDER BY p.id
    """, (user_id or -1,)).fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/problems/<int:pid>")
def get_problem(pid):
    db  = get_db()
    row = db.execute("SELECT * FROM problems WHERE id=?", (pid,)).fetchone()
    if not row:
        return jsonify({"error": "Problem not found"}), 404
    d = dict(row)
    d["examples"]    = json.loads(d["examples"])
    d["constraints"] = json.loads(d["constraints"])
    d["testCases"]   = json.loads(d["test_cases"])
    d["slowLines"]   = json.loads(d["slow_lines"])
    return jsonify(d)

# ═══════════════════════════════════════════════════════════════════════════
#  SUBMISSIONS
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/api/submit", methods=["POST"])
def submit():
    user, err, code = require_auth()
    if err:
        return err, code

    data       = request.get_json() or {}
    problem_id = data.get("problemId")
    src_code   = data.get("code", "")
    timing_ms  = data.get("timingMs")

    if not problem_id or not src_code:
        return jsonify({"error": "problemId and code are required"}), 400

    db = get_db()
    problem = db.execute("SELECT difficulty, title FROM problems WHERE id=?", (problem_id,)).fetchone()

    if not problem:
        return jsonify({"error": "Problem not found"}), 404

    # ✅ SIMPLE CHECK LOGIC (replace later with real execution engine)
    if "return" in src_code or "print" in src_code:
        verdict = "accepted"
    else:
        verdict = "wrong"

    db.execute("INSERT INTO submissions (user_id,problem_id,code,verdict,time_ms) VALUES (?,?,?,?,?)",
               (user["id"], problem_id, src_code, verdict, timing_ms))

    prev = db.execute("SELECT status FROM user_progress WHERE user_id=? AND problem_id=?",
                      (user["id"], problem_id)).fetchone()

    if verdict == "accepted":
        diff = problem["difficulty"]
        pts  = 200 if diff == "hard" else (150 if diff == "medium" else 100)

        if prev:
            db.execute("UPDATE user_progress SET status='solved',points=?,updated_at=datetime('now') WHERE user_id=? AND problem_id=?",
                       (pts, user["id"], problem_id))
        else:
            db.execute("INSERT INTO user_progress (user_id,problem_id,status,points) VALUES (?,?,'solved',?)",
                       (user["id"], problem_id, pts))
    else:
        if not prev:
            db.execute("INSERT INTO user_progress (user_id,problem_id,status,points) VALUES (?,?,'attempted',0)",
                       (user["id"], problem_id))

    db.commit()

    return jsonify({
        "ok": True,
        "verdict": verdict
    })

# ═══════════════════════════════════════════════════════════════════════════
#  USER STATS
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/api/me")
def me():
    user, err, code = require_auth()
    if err: return err, code
    db       = get_db()
    progress = db.execute("""
        SELECT up.problem_id, up.status, up.points, p.difficulty
        FROM user_progress up JOIN problems p ON p.id=up.problem_id
        WHERE up.user_id=?
    """, (user["id"],)).fetchall()

    solved    = sum(1 for r in progress if r["status"] == "solved")
    attempted = sum(1 for r in progress if r["status"] == "attempted")
    total_pts = sum(r["points"] or 0 for r in progress)
    by_diff   = {"easy":{"solved":0,"total":2},"medium":{"solved":0,"total":2},"hard":{"solved":0,"total":2}}
    prog_map  = {}
    for r in progress:
        if r["status"] == "solved" and r["difficulty"] in by_diff:
            by_diff[r["difficulty"]]["solved"] += 1
        prog_map[r["problem_id"]] = r["status"]

    return jsonify({
        "id": user["id"], "username": user["username"],
        "solved": solved, "attempted": attempted,
        "totalPoints": total_pts, "byDifficulty": by_diff, "progress": prog_map
    })

# ═══════════════════════════════════════════════════════════════════════════
#  LEADERBOARD
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/api/leaderboard")
def leaderboard():
    db   = get_db()
    rows = db.execute("""
        SELECT u.username,
               COALESCE(SUM(up.points),0) AS score,
               COUNT(CASE WHEN up.status='solved' THEN 1 END) AS solved
        FROM users u
        LEFT JOIN user_progress up ON up.user_id=u.id
        GROUP BY u.id
        ORDER BY score DESC, solved DESC
        LIMIT 15
    """).fetchall()
    return jsonify([dict(r) for r in rows])

# ═══════════════════════════════════════════════════════════════════════════
#  HEALTH
# ═══════════════════════════════════════════════════════════════════════════
@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({
        "status": "ok",
        "message": "CodeInsight backend running"
    }), 200
# ─── Main ──────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    init_db()
    print(f"\n🚀 CodeInsight API running at http://localhost:{PORT}")
    print(f"   Docs: see README.md\n")
    app.run(host="0.0.0.0", port=5000, debug=True)
