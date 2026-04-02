require('dotenv').config();
const express = require('express');
const cors = require('cors');
const path = require('path');

const authRoutes = require('./routes/auth');
const problemsRoutes = require('./routes/problems');
const executeRoutes = require('./routes/execute');
const submitRoutes = require('./routes/submit');
const analyzeRoutes = require('./routes/analyze');
const leaderboardRoutes = require('./routes/leaderboard');

const app = express();
const PORT = process.env.PORT || 3001;

app.use(cors());
app.use(express.json({ limit: '1mb' }));

app.use('/api/auth', authRoutes);
app.use('/api/problems', problemsRoutes);
app.use('/api/execute', executeRoutes);
app.use('/api/submit', submitRoutes);
app.use('/api/analyze', analyzeRoutes);
app.use('/api/leaderboard', leaderboardRoutes);

app.use(express.static(path.join(__dirname, '..')));

app.get('/', (req, res) => {
    res.sendFile(path.join(__dirname, '..', 'codeinsight.html'));
});

app.get('/api/me', require('./middleware/auth').verifyToken, async (req, res) => {
    const fs = require('fs');
    const users = JSON.parse(fs.readFileSync(path.join(__dirname, 'data', 'users.json'), 'utf8'));
    const user = users.find(u => u.id === req.user.id);
    if (!user) return res.status(404).json({ error: 'User not found' });

    const submissions = JSON.parse(fs.readFileSync(path.join(__dirname, 'data', 'submissions.json'), 'utf8'));
    const userSubs = submissions.filter(s => s.userId === req.user.id);

    const solved = new Set(userSubs.filter(s => s.verdict === 'accepted').map(s => s.problemId));
    const attempted = new Set(userSubs.map(s => s.problemId));

    const byDifficulty = { easy: { solved: 0, total: 2 }, medium: { solved: 0, total: 2 }, hard: { solved: 0, total: 2 } };
    const problems = JSON.parse(fs.readFileSync(path.join(__dirname, 'data', 'problems.json'), 'utf8'));
    problems.forEach(p => {
        if (byDifficulty[p.difficulty]) byDifficulty[p.difficulty].total++;
    });

    userSubs.forEach(s => {
        const prob = problems.find(p => p.id === s.problemId);
        if (prob && byDifficulty[prob.difficulty]) {
            if (s.verdict === 'accepted') byDifficulty[prob.difficulty].solved++;
        }
    });

    const progress = {};
    solved.forEach(id => progress[id] = 'solved');
    attempted.forEach(id => { if (!progress[id]) progress[id] = 'attempted'; });

    res.json({
        id: user.id,
        username: user.username,
        solved: solved.size,
        attempted: attempted.size,
        progress,
        byDifficulty
    });
});

app.listen(PORT, () => {
    console.log(`CodeInsight server running on http://localhost:${PORT}`);
});
