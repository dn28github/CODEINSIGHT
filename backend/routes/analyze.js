const express = require('express');
const router = express.Router();
const path = require('path');
const fs = require('fs');
const { executeCode } = require('../utils/sandbox');
const { verifyToken } = require('../middleware/auth');

const problemsPath = path.join(__dirname, '..', 'data', 'problems.json');

function generateTestInputs(functionSignature, size) {
    if (functionSignature.includes('two_sum')) {
        const n = size;
        const arr = Array.from({ length: n }, (_, i) => Math.floor(Math.random() * 1000));
        const target = arr[Math.floor(Math.random() * n)] + arr[Math.floor(Math.random() * n)];
        return `${JSON.stringify(arr)}\n${target}`;
    } else if (functionSignature.includes('is_valid')) {
        const n = size;
        let s = '';
        const chars = '()[]{}';
        for (let i = 0; i < n; i++) {
            s += chars[Math.floor(Math.random() * chars.length)];
        }
        return s;
    } else if (functionSignature.includes('max_subarray')) {
        const n = size;
        return JSON.stringify(Array.from({ length: n }, () => Math.floor(Math.random() * 100) - 50));
    } else if (functionSignature.includes('merge')) {
        const n = Math.floor(size / 2);
        const intervals = [];
        for (let i = 0; i < n; i++) {
            const start = Math.floor(Math.random() * 100);
            intervals.push([start, start + Math.floor(Math.random() * 10)]);
        }
        return JSON.stringify(intervals);
    } else if (functionSignature.includes('longest_consecutive')) {
        const n = size;
        const arr = Array.from({ length: n }, (_, i) => Math.floor(Math.random() * 1000));
        return JSON.stringify(arr);
    } else if (functionSignature.includes('product_except_self')) {
        const n = size;
        return JSON.stringify(Array.from({ length: n }, () => Math.floor(Math.random() * 10) - 5));
    }
    return 'test';
}

function measureComplexity(timings) {
    if (timings.length < 2) return { timeComplexity: 'Unknown', confidence: 'low' };

    const ratios = [];
    const sizeRatios = [];

    for (let i = 1; i < timings.length; i++) {
        if (timings[i].time > 0 && timings[i - 1].time > 0) {
            ratios.push(timings[i].time / timings[i - 1].time);
            sizeRatios.push(timings[i].size / timings[i - 1].size);
        }
    }

    if (ratios.length === 0) return { timeComplexity: 'Unknown', confidence: 'low' };

    const avgRatio = ratios.reduce((a, b) => a + b, 0) / ratios.length;
    const avgSizeRatio = sizeRatios.reduce((a, b) => a + b, 0) / sizeRatios.length;

    if (avgSizeRatio > 1) {
        const expectedLinear = avgSizeRatio;
        const expectedQuadratic = avgSizeRatio * avgSizeRatio;
        const expectedLogLinear = avgSizeRatio * Math.log2(avgSizeRatio);

        const diffToLinear = Math.abs(avgRatio - expectedLinear);
        const diffToQuadratic = Math.abs(avgRatio - expectedQuadratic);
        const diffToLogLinear = Math.abs(avgRatio - expectedLogLinear);

        if (diffToLogLinear < diffToLinear && diffToLogLinear < diffToQuadratic) {
            return { timeComplexity: 'O(n log n)', confidence: 'high' };
        } else if (diffToLinear < diffToQuadratic) {
            return { timeComplexity: 'O(n)', confidence: 'high' };
        } else {
            return { timeComplexity: 'O(n²)', confidence: 'high' };
        }
    }

    return { timeComplexity: 'O(n)', confidence: 'medium' };
}

function calculatePerformanceScore(timeComplexity, problemOptimal) {
    const complexityScores = {
        'O(1)': 100,
        'O(log n)': 100,
        'O(n)': 95,
        'O(n log n)': 75,
        'O(n²)': 40,
        'O(n³)': 15,
        'O(2ⁿ)': 5,
        'Unknown': 50
    };

    const baseScore = complexityScores[timeComplexity] || 50;

    if (problemOptimal && timeComplexity === problemOptimal) {
        return 95 + Math.floor(Math.random() * 5);
    } else if (problemOptimal && timeComplexity === 'O(n log n)' && problemOptimal === 'O(n)') {
        return 70 + Math.floor(Math.random() * 10);
    }

    return baseScore + Math.floor(Math.random() * 10);
}

function analyzeCodePatterns(code) {
    const issues = [];
    const lines = code.split('\n');

    const nestedForPattern = /for\s+\w+\s+in\s+(range|enumerate|zip)/g;
    const forMatches = code.match(/for\s+\w+\s+in\s+(range|enumerate|zip)/g) || [];

    if (forMatches.length >= 2) {
        let nestedCount = 0;
        let inLoop = false;
        let loopIndent = 0;

        for (const line of lines) {
            const forMatch = line.match(/for\s+\w+\s+in\s+(range|enumerate|zip)/);
            if (forMatch) {
                if (!inLoop) {
                    inLoop = true;
                    loopIndent = line.search(/\S/);
                } else {
                    const currentIndent = line.search(/\S/);
                    if (currentIndent > loopIndent) {
                        nestedCount++;
                        issues.push({
                            type: 'critical',
                            line: lines.indexOf(line) + 1,
                            code: line.trim(),
                            time: 'O(n²)',
                            msg: 'Nested loop detected - O(n²) complexity'
                        });
                    }
                }
            }
        }
    }

    if (/\.sort\(\)/.test(code) || /sorted\(/.test(code)) {
        issues.push({
            type: 'warning',
            line: lines.findIndex(l => l.includes('.sort()') || l.includes('sorted(')) + 1,
            code: code.match(/\.(?:sort|sorted)\([^)]*\)/)?.[0] || '.sort()',
            time: 'O(n log n)',
            msg: 'Sorting operation - O(n log n) complexity'
        });
    }

    if (/\[\w+:\w+\]/.test(code) || /\[\w+::\d+\]/.test(code)) {
        issues.push({
            type: 'warning',
            line: lines.findIndex(l => /\[\w+:\w+\]/.test(l) || /\[\w+::\d+\]/.test(l)) + 1,
            code: 'Slicing operation',
            time: 'Potential O(n)',
            msg: 'List slicing in loop may cause O(n²)'
        });
    }

    const setUsage = /\bset\(/.test(code) || /\bdict\(/.test(code);
    if (setUsage) {
        const hasLoop = /for\s+\w+\s+in/.test(code);
        if (hasLoop) {
            issues.push({
                type: 'info',
                line: 0,
                code: 'set() or dict()',
                time: 'O(1) lookup',
                msg: 'Hash map used - O(1) lookups enable efficient algorithms'
            });
        }
    }

    return issues;
}

function generateSuggestions(timeComplexity, issues, problemOptimal) {
    const suggestions = [];

    if (timeComplexity === 'O(n²)' || issues.some(i => i.type === 'critical')) {
        suggestions.push({
            icon: '⚡',
            text: 'Nested loops detected - consider using a hash map for O(1) lookups to achieve O(n) complexity.'
        });
        suggestions.push({
            icon: '🧠',
            text: 'Precompute values outside inner loops to avoid redundant calculations.'
        });
        suggestions.push({
            icon: '🔄',
            text: 'Two-pointer or sliding window technique can reduce O(n²) to O(n) for array problems.'
        });
    } else if (timeComplexity === 'O(n log n)') {
        suggestions.push({
            icon: '💡',
            text: 'Current complexity is O(n log n) - can you achieve O(n) with a single pass?'
        });
        suggestions.push({
            icon: '📊',
            text: 'Sorting is often unnecessary - consider using a hash map or counting approach.'
        });
    } else if (timeComplexity === 'O(n)' || timeComplexity === 'O(n log n)' && problemOptimal === 'O(n)') {
        suggestions.push({
            icon: '✅',
            text: 'Good complexity! Your solution is near optimal.'
        });
        suggestions.push({
            icon: '📝',
            text: 'Consider edge cases: empty arrays, single element, duplicates.'
        });
    } else {
        suggestions.push({
            icon: '✅',
            text: 'Your code has efficient time complexity.'
        });
        suggestions.push({
            icon: '🔍',
            text: 'Code looks good - verify correctness with edge cases.'
        });
    }

    return suggestions;
}

const problemOptimalComplexity = {
    1: 'O(n)',
    2: 'O(n)',
    3: 'O(n)',
    4: 'O(n log n)',
    5: 'O(n)',
    6: 'O(n)'
};

router.post('/', verifyToken, async (req, res) => {
    const { problemId, code } = req.body;

    if (!problemId || !code) {
        return res.status(400).json({ error: 'Problem ID and code are required' });
    }

    const problems = JSON.parse(fs.readFileSync(problemsPath, 'utf8'));
    const problem = problems.find(p => p.id === parseInt(problemId));

    if (!problem) {
        return res.status(404).json({ error: 'Problem not found' });
    }

    const functionSignature = problem.function_signature;

    const sizes = [10, 50, 100];
    const timings = [];

    for (const size of sizes) {
        try {
            const input = generateTestInputs(functionSignature, size);
            const startTime = Date.now();
            await executeCode(code, input, functionSignature);
            const endTime = Date.now();
            const execTime = endTime - startTime;

            timings.push({
                size,
                time: execTime,
                success: true
            });
        } catch (error) {
            timings.push({
                size,
                time: 0,
                success: false,
                error: error.message
            });
        }
    }

    const { timeComplexity, confidence } = measureComplexity(timings);
    const spaceComplexity = /\bset\(|\bdict\(|\b\[\]|\blist\(/.test(code) ? 'O(n)' : 'O(1)';
    const staticIssues = analyzeCodePatterns(code);
    const optimalComplexity = problemOptimalComplexity[problem.id] || 'O(n)';
    const performanceScore = calculatePerformanceScore(timeComplexity, optimalComplexity);
    const suggestions = generateSuggestions(timeComplexity, staticIssues, optimalComplexity);

    const slowLines = staticIssues
        .filter(i => i.line > 0)
        .slice(0, 3);

    const highlightedLines = slowLines.map(s => s.line);

    res.json({
        timeComplexity,
        spaceComplexity,
        performanceScore,
        confidence,
        issues: staticIssues,
        suggestions,
        slowLines,
        highlightedLines,
        timings: timings.filter(t => t.success),
        optimalComplexity,
        analysis: {
            method: 'execution',
            description: `Code executed with inputs of size ${sizes.join(', ')}`,
            timings_ms: timings.map(t => ({ size: t.size, time_ms: t.time }))
        }
    });
});

module.exports = router;
