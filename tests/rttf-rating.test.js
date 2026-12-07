// node tests/rttf-rating.test.js — проверка формулы на турнире 256481 от 07.12.2026
const R = require('../rttf-rating.js');
const assert = require('assert');
const near = (a, b, eps, msg) => assert.ok(Math.abs(a - b) <= eps, `${msg}: ${a.toFixed(3)} != ${b}`);
// 352 vs 351, 0:3, первая встреча → сайт −6,1
near(R.gameDelta(352, 351, '0:3', { pairMeetings: 0 }), -6.06, 0.01, '352 vs 351 0:3');
// победитель не теряет, проигравший не получает
assert.strictEqual(R.gameDelta(266, 400, '3:2', {}) >= 0, true);
assert.strictEqual(R.gameDelta(400, 266, '2:3', {}) <= 0, true);
// 3:0 над Саверским 266 при 5 прошлых встречах → сайт +0,8
near(R.gameDelta(352, 266, '3:0', { pairMeetings: 5 }), 0.77, 0.03, 'Saverskiy');
// фаворит O>=0.8 теряет 60 %
const full = 12 * (0.3 - R.expected(352, 266)) * R.weight(0);
near(R.gameDelta(352, 266, '2:3', { pairMeetings: 0 }), full * 0.6, 1e-9, 'favorite 60%');
// итог не хуже −20
assert.strictEqual(R.tournamentTotal(352, [-15, -10]), -20);
console.log('OK', R.forecast(352, 348, { pairMeetings: 0 }).map((x) => x.score + ' ' + x.delta.toFixed(1)).join(', '));
