const express = require('express');
const router = express.Router();
const path = require('path');
const fs = require('fs');
const { v4: uuidv4 } = require('uuid');
const { executeCode, analyzeComplexity, estimateComplexity } = require('../utils/sandbox');
const { verifyToken } = require('../middleware/auth');

const problemsPath = path.join(__dirname, '..', 'data', 'problems.json');
const submissionsPath = path.join(__dirname, '..', 'data', 'submissions.json');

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

    const allTestCases = problem.testCases;

    const results = [];
    let verdict = 'accepted';
    let tleDetected = false;

    for (const testCase of allTestCases) {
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

            if (!passed) verdict = 'wrong_answer';
        } catch (error) {
            if (error.type === 'TLE') {
                verdict = 'time_limit_exceeded';
                tleDetected = true;
            } else {
                verdict = 'runtime_error';
            }

            results.push({
                testCaseId: testCase.id,
                input: testCase.input,
                expected: testCase.expected,
                actual: error.message,
                passed: false,
                error: true,
                errorType: error.type
            });
        }
    }

    const submission = {
        id: uuidv4(),
        userId: req.user.id,
        username: req.user.username,
        problemId: parseInt(problemId),
        verdict,
        code,
        results,
        submittedAt: new Date().toISOString()
    };

    const submissions = JSON.parse(fs.readFileSync(submissionsPath, 'utf8'));
    submissions.push(submission);
    fs.writeFileSync(submissionsPath, JSON.stringify(submissions, null, 2));

    const visibleResults = results.filter(r => !r.hidden);

    res.json({
        verdict,
        total: allTestCases.length,
        passedCount: results.filter(r => r.passed).length,
        results: visibleResults,
        allPassed: verdict === 'accepted',
        analysis: tleDetected ? {
            timeComplexity: estimateComplexity(code).timeComplexity,
            issues: analyzeComplexity(code)
        } : null
    });
});

module.exports = router;
