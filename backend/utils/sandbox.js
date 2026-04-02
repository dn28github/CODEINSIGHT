const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');
const os = require('os');

const TIME_LIMIT = parseInt(process.env.TIME_LIMIT) || 5000;

async function executeCode(code, input, functionSignature) {
    return new Promise((resolve, reject) => {
        const tempDir = os.tmpdir();
        const fileName = 'codeinsight_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9) + '.py';
        const filePath = path.join(tempDir, fileName);

        let inputCode = '';
        
        if (functionSignature.includes('two_sum')) {
            inputCode = [
                "lines = input_data.split('\\n')",
                "nums = eval(lines[0])",
                "target = int(lines[1])",
                "result = two_sum(nums, target)",
                "print(result)"
            ].join('\n');
        } else if (functionSignature.includes('is_valid')) {
            inputCode = "result = is_valid(input_data)\nprint(result)";
        } else if (functionSignature.includes('max_subarray')) {
            inputCode = "nums = eval(input_data)\nresult = max_subarray(nums)\nprint(result)";
        } else if (functionSignature.includes('merge')) {
            inputCode = "intervals = eval(input_data)\nresult = merge(intervals)\nprint(result)";
        } else if (functionSignature.includes('longest_consecutive')) {
            inputCode = "nums = eval(input_data) if input_data else []\nresult = longest_consecutive(nums)\nprint(result)";
        } else if (functionSignature.includes('product_except_self')) {
            inputCode = "nums = eval(input_data)\nresult = product_except_self(nums)\nprint(result)";
        } else {
            inputCode = 'print("FUNCTION NOT SUPPORTED: ' + functionSignature + '")';
        }

        const fullCode = [
            'import sys',
            '',
            code,
            '',
            'def main():',
            '    try:',
            '        input_data = sys.stdin.read()',
            '        input_data = input_data.replace("\\r", "")',
            '        ' + inputCode.replace(/\n/g, '\n        '),
            '    except Exception as e:',
            '        print("RTE_ERROR: " + type(e).__name__ + ": " + str(e), file=sys.stderr)',
            '        sys.exit(1)',
            '',
            'if __name__ == "__main__":',
            '    main()'
        ].join('\n');

        fs.writeFileSync(filePath, fullCode, 'utf8');

        const proc = spawn('python', [filePath], {
            cwd: tempDir,
            env: { ...process.env },
            windowsHide: true
        });

        let stdout = '';
        let stderr = '';
        let killed = false;

        const timer = setTimeout(() => {
            killed = true;
            proc.kill('SIGTERM');
        }, TIME_LIMIT);

        proc.stdout.on('data', (data) => { stdout += data.toString(); });
        proc.stderr.on('data', (data) => { stderr += data.toString(); });

        proc.on('close', (code) => {
            clearTimeout(timer);
            try { fs.unlinkSync(filePath); } catch (e) {}

            if (killed) {
                reject({ type: 'TLE', message: 'Time Limit Exceeded' });
                return;
            }

            if (code !== 0 || stderr.includes('RTE_ERROR:')) {
                let errorMsg = stderr;
                if (stderr.includes('RTE_ERROR:')) {
                    errorMsg = stderr.split('RTE_ERROR:')[1].split('\n')[0].trim();
                }
                reject({ type: 'RTE', message: errorMsg });
                return;
            }

            resolve(stdout.trim());
        });

        proc.on('error', (err) => {
            clearTimeout(timer);
            try { if (fs.existsSync(filePath)) fs.unlinkSync(filePath); } catch (e) {}
            reject({ type: 'RTE', message: err.message });
        });

        proc.stdin.write(input);
        proc.stdin.end();
    });
}

function analyzeComplexity(code) {
    const issues = [];
    const hasNestedLoop = /for\s+\w+\s+in\s+range\s*\(.*\):/.test(code);
    const hasDoubleNested = /for\s+\w+\s+in.*:\s*[\s\S]*?for\s+\w+\s+in.*:/.test(code);
    const hasSort = /\.(?:sort|sorted)\(/.test(code);
    const hasSlice = /\[[\w:]+\]/.test(code);
    const hasRecursion = /def\s+\w+\([^)]*\):\s*[\s\S]*?\1\(/.test(code);

    if (hasDoubleNested) {
        issues.push({
            type: 'critical',
            time: 'O(n²) or worse',
            msg: 'Nested loops detected - consider using hash map or two-pointer technique'
        });
    } else if (hasNestedLoop && hasSlice) {
        issues.push({
            type: 'critical',
            time: 'O(n²)',
            msg: 'Loop with slicing creates quadratic complexity'
        });
    } else if (hasSort) {
        issues.push({
            type: 'warning',
            time: 'O(n log n)',
            msg: 'Sort operation - may not meet O(n) requirement'
        });
    }

    if (hasRecursion) {
        issues.push({
            type: 'warning',
            time: 'Potential O(n)',
            msg: 'Recursion detected - ensure proper base case to avoid stack overflow'
        });
    }

    return issues;
}

function estimateComplexity(code) {
    const hasDoubleNested = /for\s+\w+\s+in.*:\s*[\s\S]*?for\s+\w+\s+in.*:/.test(code);
    const hasNestedLoop = /for\s+\w+\s+in\s+range\s*\(.*\):/.test(code);
    const hasSort = /\.(?:sort|sorted)\(/.test(code);
    const hasSet = /set\(/.test(code);

    let timeComplexity = 'O(n)';
    let spaceComplexity = 'O(1)';

    if (hasDoubleNested) {
        timeComplexity = 'O(n²)';
    } else if (hasNestedLoop && hasSort) {
        timeComplexity = 'O(n²)';
    } else if (hasNestedLoop) {
        timeComplexity = 'O(n²)';
    } else if (hasSort) {
        timeComplexity = 'O(n log n)';
    }

    if (hasSet) {
        spaceComplexity = 'O(n)';
    }

    return { timeComplexity, spaceComplexity };
}

module.exports = { executeCode, analyzeComplexity, estimateComplexity };
