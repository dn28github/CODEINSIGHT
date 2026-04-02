const express = require('express');
const router = express.Router();
const path = require('path');
const fs = require('fs');

const usersPath = path.join(__dirname, '..', 'data', 'users.json');
const submissionsPath = path.join(__dirname, '..', 'data', 'submissions.json');

router.get('/', (req, res) => {
    const users = JSON.parse(fs.readFileSync(usersPath, 'utf8'));
    const submissions = JSON.parse(fs.readFileSync(submissionsPath, 'utf8'));

    const scores = {};
    users.forEach(user => {
        const userSubs = submissions.filter(s => s.userId === user.id && s.verdict === 'accepted');
        const solvedProblems = new Set(userSubs.map(s => s.problemId));
        scores[user.id] = solvedProblems.size * 100;
    });

    const leaderboard = users
        .map(user => ({
            userId: user.id,
            username: user.username,
            score: scores[user.id] || 0
        }))
        .sort((a, b) => b.score - a.score)
        .slice(0, 10);

    res.json(leaderboard);
});

module.exports = router;
