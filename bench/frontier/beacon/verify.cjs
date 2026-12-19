// Standalone offline verifier for the two historical PR #95 beacon records.
// Pass the directory of a disposable install. No project JavaScript dependencies.
'use strict';
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { readFileSync } = require('node:fs');
const { resolve } = require('node:path');

assert([3, 5].includes(process.argv.length), 'usage: node verify.cjs TEMP_VALIDATOR [ROUND RESPONSE.json]');
const modules = resolve(process.argv[2], 'node_modules/@noble');
for (const [name, version] of [['curves', '1.9.7'], ['hashes', '1.8.0']]) {
  assert.equal(require(resolve(modules, name, 'package.json')).version, version);
}
const { bls12_381: bls } = require(resolve(modules, 'curves/bls12-381.js'));
const read = file => JSON.parse(readFileSync(resolve(__dirname, file), 'utf8'));
const sha = bytes => createHash('sha256').update(bytes).digest();
function bytes(value, size) {
  assert.equal(typeof value, 'string');
  assert.equal(value.length, 2 * size);
  assert.match(value, /^[0-9a-f]+$/);
  return Buffer.from(value, 'hex');
}
function u64(value) {
  assert(Number.isSafeInteger(value) && value > 0);
  const buf = Buffer.alloc(8);
  buf.writeBigUInt64BE(BigInt(value));
  return buf;
}

// Published default-chain pins in https://github.com/drand/drand-client#readme
const chain = '8990e7a9aaed2ffed73dbd7092123d6f289930540d7651336225dc172e51b2ce';
const key = bytes('868f005eb8e6e4ca0a47c8a77ceaa5309a47978a7c71bc5cce96366b5d7a569937c529eeda66c7293784a9402801af31', 48);
const { drand, stages } = read('../activity.json');
const proof = read('proof.json');
assert.equal(drand.hash, chain);
assert.equal(drand.schemeID, 'pedersen-bls-chained');
assert.equal(drand.period, 30);
const header = Buffer.concat([
  u64(drand.period).subarray(4), u64(drand.genesis_time), key, bytes(proof.groupHash, 32),
]);
assert.equal(sha(header).toString('hex'), chain);

function verify(record, round) {
  assert.equal(record.round, round);
  const signature = bytes(record.signature, 96);
  const previous = bytes(record.previous_signature, 96);
  const message = (prev, r) => sha(Buffer.concat([prev, u64(r)]));
  assert.equal(sha(signature).toString('hex'), record.randomness);
  assert(bls.verify(signature, message(previous, round), key), 'invalid BLS signature');
  // Negative controls change the signed message while keeping a valid point.
  assert(!bls.verify(signature, message(previous, round + 1), key));
  const changed = Buffer.from(previous);
  changed[0] ^= 1;
  assert(!bls.verify(signature, message(changed, round), key));
  console.log(round, 'BLS verified, both altered messages rejected');
}

if (process.argv.length === 5) {
  // The caller must obtain the expected round from an independent registration.
  const [expected, path] = process.argv.slice(3);
  assert.match(expected, /^[1-9][0-9]*$/);
  verify(JSON.parse(readFileSync(path === '-' ? 0 : path, 'utf8')), Number(expected));
  process.exitCode = 0;
} else {
  for (const [stage, prefix, round] of [
    ['selection', 'low_selection', 6735523],
    ['confirmation', 'low', 6735536],
  ]) {
    const event = stages[stage];
    const record = read('../../' + prefix + '_beacon.json');
    const lock = read('../../' + prefix + '_registration.json');
    assert.equal(event.round, round);
    assert.equal(lock.protocol.round, round);
    assert.equal(lock.protocol.stage, stage);
    assert.equal(record.registration, lock.registration);
    assert.equal(record.registration, event.registration);
    const scheduled = (drand.genesis_time + (round - 1) * drand.period) * 1000;
    assert.equal(Date.parse(event.scheduled_round_utc), scheduled);
    assert(Date.parse(event.registration_event.timestamp) < scheduled);
    assert(Date.parse(event.beacon_event.timestamp) > scheduled);
    assert.equal(record.randomness, event.randomness);
    verify({ ...record, previous_signature: proof.previous_signatures[round] }, round);
  }
}
