#!/usr/bin/env node
// node sum_usage.mjs usage/usage.jsonl   what the calls in a usage log have cost, by model and version
import fs from 'node:fs';

const lines = fs.readFileSync(process.argv[2], 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l));
const total = {};
for (const l of lines) {
    for (const key of [`${l.model} ${l.version}`, l.model, 'all']) {
        total[key] ??= { runs: 0, answers: 0, errors: 0, retried: 0, passed: 0, input: 0, write: 0, read: 0, output: 0, usd: 0, seconds: 0 };
        const t = total[key];
        t.runs += 1;
        if (l.tries > 1) t.retried += 1;
        if (l.error) t.errors += 1;
        // An answer that could not be graded was paid for as well. Without an answer there is nothing to count.
        if (l.output_tokens === undefined) continue;
        t.answers += 1;
        t.passed += l.passed ? 1 : 0;
        t.input += l.input_tokens;
        t.write += l.cache_creation_input_tokens;
        t.read += l.cache_read_input_tokens;
        t.output += l.output_tokens;
        t.usd += l.usd;
        t.seconds += l.seconds;
    }
}
for (const [key, t] of Object.entries(total)) {
    const n = Math.max(1, t.answers);
    const each = (x) => Math.round(x / n);
    console.log(`${key}: ${t.runs} tasks run, ${t.passed} passed, ${t.runs - t.passed - t.errors} failed, ${t.errors} errors; ${t.retried} needed more than one try`);
    console.log(`  tokens an answer: input ${each(t.input)}, cache write ${each(t.write)}, cache read ${each(t.read)}, output ${each(t.output)}`);
    console.log(`  ${(t.seconds / n).toFixed(1)} s and $${(t.usd / n).toFixed(6)} an answer, $${t.usd.toFixed(4)} in all`);
}
