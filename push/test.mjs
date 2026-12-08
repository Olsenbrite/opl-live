// Self-check: node push/test.mjs  (signs a VAPID token with a throwaway key and verifies it; checks the "moved" rule)
import {webcrypto, generateKeyPairSync, createPublicKey, verify} from 'node:crypto';
import assert from 'node:assert';
globalThis.crypto ??= webcrypto;
const {vapid, moved} = await import('./worker.js');
const {privateKey} = generateKeyPairSync('ec', {namedCurve: 'prime256v1'});
const jwk = privateKey.export({format: 'jwk'});
const t = await vapid('https://fcm.googleapis.com', jwk), [h, c, s] = t.split('.');
assert.equal(JSON.parse(Buffer.from(c, 'base64url')).aud, 'https://fcm.googleapis.com');
const ok = verify('sha256', Buffer.from(`${h}.${c}`), {key: createPublicKey({key: jwk, format: 'jwk'}), dsaEncoding: 'ieee-p1363'}, Buffer.from(s, 'base64url'));
assert.ok(ok, 'VAPID signature does not verify');
const d = {ops: [{n: 'A', rank: 1}, {n: 'B', rank: 2}], prevRanks: {A: 2, B: 2}};
assert.equal(moved(['A'], d), true); assert.equal(moved(['B'], d), false); assert.equal(moved(['Z'], d), false);
console.log('push self-check OK');
