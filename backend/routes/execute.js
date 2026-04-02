const express = require('express');
const router = express.Router();
const path = require('path');
const fs = require('fs');
const { executeCode } = require('../utils/sandbox');
const { verifyToken } = require('../middleware/auth');

const problemsPath = path.join(__dirname, '..', 'data', 'problems.json');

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

    const visibleTestCases = problem.testCases.filter(tc => !tc.hidden);

    const results = [];
    let allPassed = true;

    for (const testCase of visibleTestCases) {
        try {
            const cleanInput = testCase.input.trim().replace(/\r\n/g, '\n').replace(/\r/g, '\n');
            const actualOutput = await executeCode(code, cleanInput, problem.function_signature);
            const normalizedExpected = testCase.expected.replace(/\s/g, '').toLowerCase();
            const normalizedActual = actualOutput.replace(/\s/g, '').toLowerCase();
            const passed = normalizedExpected === normalizedActual;

            results.push({
                testCaseId: testCase.id,
                input: testCase.input,
                expected: testCase.expected,
                actual: actualOutput,
                passed,
                hidden: testCase.hidden
            });

            if (!passed) allPassed = false;
        } catch (error) {
            results.push({
                testCaseId: testCase.id,
                input: testCase.input,
                expected: testCase.expected,
                actual: error.message,
                passed: false,
                error: true,
                errorType: error.type
            });
            allPassed = false;
        }
    }

    res.json({
        passed: allPassed,
        total: visibleTestCases.length,
        passedCount: results.filter(r => r.passed).length,
        results
    });
});

module.exports = router;
