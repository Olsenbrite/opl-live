// Self-check: node push/app.test.mjs  (the app's own date-range scoring, read out of site/index.html, against a league worked out by hand)
import {readFileSync} from 'node:fs';
import assert from 'node:assert';
const src = readFileSync(new URL('../site/index.html', import.meta.url), 'utf8');
const part = (a, b) => { const i = src.indexOf(a), j = src.indexOf(b, i); assert.ok(i > 0 && j > i, 'not found in index.html: ' + a); return src.slice(i, j) };
const {dayStats, points} = new Function('DY', part('const dn =', 'let rng') + part('const res =', ';') + ';' + part('const DIG =', 'const digs') + part('const avg =', 'const merge') + 'return {dayStats, points}')({
  from: '2026-01-01', minShifts: 4, due: {sbo: ['2026-01', '2026-02'], qbo: ['2026-01'], tag: [], kz: [], am: ['2026-01']},
  // [day, rows, score, OEE, target, uptime, speed, speed rows]
  ops: {A: {d: [[0, 2, 200, 1.6, 1.4, 20, .9, 1], [1, 1, 40, .4, .7, 8, 0, 0], [40, 1, 100, .8, .7, 10, 1, 1]], h: {sbo: ['2026-01'], qbo: [], am: ['2026-01']}}, B: {d: [[0, 1, 100, .8, .7, 10, 1, 1]], h: {}}},
  teams: {all: {ALL: [[0, 3, 0, 0, 0, 0], [1, 1, 0, 0, 0, 0], [40, 1, 0, 0, 0, 0]]}}});
const a = dayStats(['2026-01-01', '2026-01-02']);
assert.equal(a.A.pts, 73.3);                                     // score 240/3 = 80; SBO 1, QBO 0, AM 1 due in January: .5*80 + 50*2/3
assert.deepEqual([a.A.sbo, a.A.tag], [[1, 1, 1], [0, 0, null]]); // Tag is not due, not 0%
assert.equal(a.A.spdPct, .9); assert.equal(a.B.low, true);       // two match days: two shifts needed, B has one
assert.equal(dayStats(['2026-01-01', '2026-01-01']).B.low, false); // one match day: one shift is enough
assert.equal(dayStats(['2026-01-01', '2026-02-28']).A.sbo[2], .5);
assert.equal(points(80, []), 80);                                // nothing due: OEE alone
// days.json stops on 1 December, the standings on the 15th
const T = (per, rng) => new Function('DY', 'D', 'per', 'rng', 'CUS', part('const win =', 'const firstDay') + 'return [win().join(), late()]')({to: '2026-12-01'}, {from: '2026-01-01', asOf: '2026-12-15', periods: [['2026-12-01', '2026-12-15'], ['2026-11-01', '2026-11-30']]}, per, rng, 9);
assert.deepEqual(T(9, ['2026-11-16', '2026-12-14']), ['2026-11-16,2026-12-01', false]);   // own dates are cut to the days that are here
assert.deepEqual(T(9, ['2026-12-02', '2026-12-14']), ['2026-12-02,2026-12-14', true]);    // none of them are here
assert.deepEqual([T(0)[1], T(1)[1]], [true, false]);                                      // a ready window is not filled from part of its days
console.log('app self-check OK');
