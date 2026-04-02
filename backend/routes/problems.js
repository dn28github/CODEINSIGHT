const express = require('express');
const router = express.Router();
const path = require('path');
const fs = require('fs');

const problemsPath = path.join(__dirname, '..', 'data', 'problems.json');

router.get('/', (req, res) => {
    const problems = JSON.parse(fs.readFileSync(problemsPath, 'utf8'));
    const simpleProblems = problems.map(p => ({
        id: p.id,
        title: p.title,
        difficulty: p.difficulty,
        acceptance: p.acceptance
    }));
    res.json(simpleProblems);
});

router.get('/:id', (req, res) => {
    const problems = JSON.parse(fs.readFileSync(problemsPath, 'utf8'));
    const problem = problems.find(p => p.id === parseInt(req.params.id));
    
    if (!problem) {
        return res.status(404).json({ error: 'Problem not found' });
    }

    res.json(problem);
});

module.exports = router;
