/* Формула рейтинга RTTF с 01.12.2026 (https://rttf.ru/articles/2).
 * Δ = K × (Р − О) × В. Используется для прогноза на 6 счетов и для дельты по играм,
 * если API её не отдаёт. Работает и в браузере (window.RttfRating), и в Node (module.exports). */
(function (root) {
  'use strict';

  // Р — результат по счёту
  var RESULT = { '3:0': 1, '3:1': 0.85, '3:2': 0.7, '2:3': 0.3, '1:3': 0.15, '0:3': 0 };
  var SCORES = ['3:0', '3:1', '3:2', '2:3', '1:3', '0:3'];

  // О — ожидаемый результат; рейтинги берутся на начало турнира
  function expected(r1, r2) {
    return 1 / (1 + Math.pow(10, -(r1 - r2) / 120));
  }

  // В — вес встречи: n — ПРЕДЫДУЩИЕ встречи этой пары за 90 дней (учитываются до 8 последних).
  // Сверено с сайтом на турнире 256481: первая встреча → В = 1; 5 прошлых встреч → В = 0,4.
  function weight(n) {
    var m = Math.max(0, Math.min(8, n || 0));
    return 1 / (1 + 0.3 * m);
  }

  // K для победы / поражения
  // opts.meetings — встреч до турнира (опытный: 200+);
  // opts.afterBreak — встреч после возвращения, если был перерыв > 180 дней (иначе undefined)
  function kFactor(win, opts) {
    opts = opts || {};
    var meetings = opts.meetings == null ? 200 : opts.meetings;
    if (meetings < 200) {
      var h = 1 - meetings / 200;
      return win ? 12 * (1 + 1.25 * h) : 12 * (1 + h);
    }
    if (opts.afterBreak != null && opts.afterBreak < 30 && win) {
      var p = 1 - opts.afterBreak / 30;
      return 12 * (1 + 0.75 * p);
    }
    return 12;
  }

  // Дельта одной игры для игрока с рейтингом r1 против r2.
  // opts: { meetings, afterBreak, pairMeetings (предыдущие встречи пары за 90 дней), outOfBracket (вес 0,5) }
  function gameDelta(r1, r2, score, opts) {
    opts = opts || {};
    if (!(score in RESULT)) throw new Error('Неизвестный счёт: ' + score);
    var res = RESULT[score];
    var win = score.charAt(0) === '3';
    var o = expected(r1, r2);
    var w = weight(opts.pairMeetings) * (opts.outOfBracket ? 0.5 : 1);
    var d = kFactor(win, opts) * (res - o) * w;
    if (win && d < 0) d = 0;          // победитель не теряет
    if (!win && d > 0) d = 0;         // проигравший не получает
    var experienced = (opts.meetings == null ? 200 : opts.meetings) >= 200;
    if (!win && experienced && o >= 0.8) d *= 0.6; // опытный фаворит теряет 60 %
    return d;
  }

  // Прогноз на все 6 счетов
  function forecast(r1, r2, opts) {
    return SCORES.map(function (s) { return { score: s, delta: gameDelta(r1, r2, s, opts) }; });
  }

  // Итог турнира: сумма дельт, опытный теряет не больше 20, рейтинг не ниже 1
  function tournamentTotal(rating, deltas, opts) {
    opts = opts || {};
    var sum = deltas.reduce(function (a, b) { return a + b; }, 0);
    var experienced = (opts.meetings == null ? 200 : opts.meetings) >= 200;
    if (experienced && sum < -20) sum = -20;
    if (rating + sum < 1) sum = 1 - rating;
    return sum;
  }

  var api = { RESULT: RESULT, SCORES: SCORES, expected: expected, weight: weight, kFactor: kFactor,
    gameDelta: gameDelta, forecast: forecast, tournamentTotal: tournamentTotal };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.RttfRating = api;
})(this);
