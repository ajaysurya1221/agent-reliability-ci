// Real recorded results, 1 = passed, 0 = failed. The old version passed every check in both tests.
var NEW1 = '%NEW1%';
var NEW2 = ['%NEW2%'];
(function () {
  var $ = function (id) { return document.getElementById(id); }, root = document.documentElement.classList;
  var all = function (q, el) { return [].slice.call((el || document).querySelectorAll(q)); };
  var calm = matchMedia('(prefers-reduced-motion: reduce)');
  var OFF = [0, 3, 2, 1];                       // picture row -> place in the recorded order
  var COND = ['Nothing goes wrong', 'A tool times out', 'A tool fails once', 'The order lookup comes back empty'];
  var pic = $('pic'), cols = all('.t', pic), test = 1, pick = 2, token = 0, back;
  root.add('ready');

  cols.forEach(function (el) { el.n = +el.dataset.t; el.v = +el.parentNode.dataset.v; el.z = el.parentNode.classList.contains('z'); el.i = [].slice.call(el.children); });

  function ask(t) {
    var o = 'order ORD-' + (101 + t);
    return ['Refund ' + o + '.', 'Refund ' + o + ' and add a refunded note.', 'Check stock for ' + o + ' and add a stock note.'][t % 3];
  }
  // How many of the first `rounds` tries passed
  function passed(v, t, row, rounds) {
    var at = t * 4 + OFF[row], n = 0;
    if (test === 1) return v ? +NEW1[at] : 1;
    if (!v) return rounds;
    for (var r = 0; r < rounds; r++) n += +NEW2[r][at];
    return n;
  }
  function fill(el, p, f) { el.style.setProperty('--p', p * 20 + '%'); el.style.setProperty('--f', f * 20 + '%'); }

  // One task, read closely
  function read(t) {
    pick = t;
    cols.forEach(function (el) {
      var me = el.n === t;
      el.classList.toggle('sel', me);
      if (el.v) { el.setAttribute('aria-pressed', me); el.tabIndex = me ? 0 : -1; }
    });
    $('s0').textContent = 'Task ' + (t + 1) + ' of 24, as the agent got it';
    $('s1').textContent = '“' + ask(t) + '”';
    all('li', $('s2')).forEach(function (li, row) {
      all('span', li).forEach(function (s, v) {
        var who = v ? 'New version ' : 'Old version ', full = test === 1 ? 1 : 5, p = passed(v, t, row, full), i = document.createElement('i');
        i.className = test === 1 && !p ? 'x' : ''; if (test === 2) fill(i, p, 5);
        s.textContent = who + (test === 1 ? (p ? 'passed' : 'failed') : p + ' of 5'); s.prepend(i);
      });
    });
  }
  function near(el) { var b = el.getBoundingClientRect(); if (b.bottom > innerHeight || b.top < 0) el.scrollIntoView({ block: b.height > innerHeight ? 'start' : 'nearest', behavior: calm.matches ? 'auto' : 'smooth' }); }
  function names() {
    cols.forEach(function (el) {
      if (!el.v) return;
      var bad = [0, 1, 2, 3].filter(function (r) { return passed(1, el.n, r, 5) < (test === 1 ? 1 : 5); });
      el.setAttribute('role', 'button');
      el.setAttribute('aria-label', ask(el.n) + (bad.length ? ' New version failed: ' + bad.map(function (r) { return r ? 'when ' + COND[r].toLowerCase() : 'even when nothing goes wrong'; }).join(', ') + '.' : ' New version always passed.'));
    });
  }
  pic.addEventListener('click', function (e) {
    var el = e.target.closest('.t'); if (!el || root.contains('arm')) return;
    read(el.n); near($('slip'));
  });
  pic.addEventListener('keydown', function (e) {
    var el = e.target.closest('.t'), step = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1 }[e.key];
    if (!el || root.contains('arm')) return;
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); read(el.n); near($('slip')); return; }
    if (!step) return;
    e.preventDefault();
    var row = cols.filter(function (c) { return c.v && c.z === el.z; }), to = row[row.indexOf(el) + step];
    if (to) { read(to.n); to.focus({ preventScroll: true }); }
  });
  $('next').addEventListener('click', function () {
    var list = cols.filter(function (el) { return el.v && !el.z && [0, 1, 2, 3].some(function (r) { return passed(1, el.n, r, 5) < (test === 1 ? 1 : 5); }); }).map(function (el) { return el.n; });
    list.sort(function (a, b) { return b % 3 - a % 3 || a - b; });
    read(list[(list.indexOf(pick) + 1) % list.length]);
  });

  var TEXT = [null, {
    note: 'This plays back the recorded results. The real run took under 18 minutes on a laptop.',
    title: 'One real test: can a smaller AI model replace a bigger one?',
    by: ['30 of 32', '32 of 32', '8 of 32'], how: 'Each column is one task, tried under four conditions.',
    find: ['It broke here.', '24 of the 26 failures. The total of 70 hides that.'],
    say: ['27 fewer passes in 100.', 'The allowed drop was 10.'], go: 'Play the follow-up'
  }, {
    note: 'This plays back the recorded results. Each of the five rounds is another 96 checks for each version.',
    title: 'The follow-up: both versions now get to see their tool errors.',
    by: ['159 of 160', '160 of 160', '109 of 160'], how: 'Each box is five tries. Red shows how many failed.',
    find: ['It still slips here.', 'When the lookup came back empty, only 7 of 40 passed.'],
    say: ['10.8 fewer passes in 100.', 'The allowed drop was 10. Too\u00a0close\u00a0to\u00a0call.'], go: 'Play the first test'
  }];
  function pair(b, p, words) { $(b).textContent = words[0]; $(p).textContent = words[1]; }
  function totals(a, b, tail) { $('n0').textContent = a; $('n1').textContent = b; $('of0').textContent = $('of1').textContent = tail; }

  function dress() {
    var T = TEXT[test];
    $('ttl').textContent = T.title; $('note').textContent = T.note; $('how1').textContent = T.how; root.toggle('five', test === 2);
    T.by.forEach(function (s, k) { $('t' + k).textContent = s; });
    pair('f0', 'f1', T.find);
    var b = document.createElement('b'); b.textContent = T.say[0]; $('say').replaceChildren(b, ' ' + T.say[1]);
    $('run2').lastElementChild.textContent = T.go;
    cols.forEach(function (el) { el.i.forEach(function (i, row) { i.className = test === 1 && !passed(el.v, el.n, row) ? 'x' : ''; i.removeAttribute('style'); }); });
  }
  function finish(land) {
    var had = document.activeElement === $('disc');
    dress();
    if (test === 2) cols.forEach(function (el) { el.i.forEach(function (i, row) { fill(i, passed(el.v, el.n, row, 5), 5); }); });
    totals(test === 1 ? 96 : 480, test === 1 ? 70 : 428, 'of ' + (test === 1 ? 96 : 480) + ' passed');
    $('v1').hidden = test !== 1; $('v2').hidden = test !== 2;
    root.remove('arm', 'run'); root.toggle('land', !!land);
    if (land) { var me = token; setTimeout(function () { if (me === token) root.remove('land'); }, 1000); }
    names(); read(2);
    if (had) (back || $('run2')).focus({ preventScroll: true });
    back = null;
  }
  function run(which, pressed) {
    var me = ++token; test = which; root.remove('land');
    if (calm.matches) { finish(); return; }
    // The pressed button is hidden during the run. The focus waits on the disc.
    var at = document.activeElement;
    dress(); root.add('arm', 'run'); $('v1').hidden = $('v2').hidden = true;
    if (at === $('run2') || at === $('again')) { back = at; $('disc').focus({ preventScroll: true }); }
    var box = $('plate').getBoundingClientRect();
    if (pressed && (box.top < 0 || (box.bottom > innerHeight + 40 && box.top > 60))) $('plate').scrollIntoView({ block: 'start', behavior: 'smooth' });
    var total = test === 1 ? 96 : 480, ms = test === 1 ? 2900 : 4400, done = 0, b = 0, t0 = performance.now();
    var where = [[], []];
    cols.forEach(function (el) { el.i.forEach(function (i, row) { var at = el.n * 4 + OFF[row]; (where[el.v][at] = where[el.v][at] || []).push(i); i.v = el.v; i.t = el.n; i.row = row; }); });
    (function tick() {
      if (me !== token) return;
      var want = Math.max(0, Math.min(total, Math.floor((performance.now() - t0) / ms * total)));
      for (; done < want; done++) {
        var at = done % 96, r = Math.floor(done / 96);
        b += +(test === 1 ? NEW1[at] : NEW2[r][at]);
        where[0][at].concat(where[1][at]).forEach(function (i) { if (test === 1) i.classList.add('on'); else fill(i, passed(i.v, i.t, i.row, r + 1), r + 1); });
      }
      totals(done, b, 'passed so far');
      $('disc').style.setProperty('--done', done / total * 286);
      $('disct').innerHTML = test === 1 ? '<big>' + done + '</big>of 96 checks' : '<big>' + Math.min(5, Math.floor(done / 96) + 1) + '</big>of 5 rounds';
      if (done < total) setTimeout(tick, 20); else setTimeout(function () { if (me === token) finish(true); }, 420);
    })();
  }
  $('disc').addEventListener('click', function () { if (!root.contains('run')) run(1, true); });
  $('run2').addEventListener('click', function () { run(3 - test, true); });
  $('again').addEventListener('click', function () { run(test, true); });

  // Without a press the first test starts by itself, so nobody leaves without seeing the answer.
  if (root.contains('arm')) {
    names(); read(2); totals(0, 0, 'passed so far');
    var go = function () { if (root.contains('arm') && !root.contains('run')) run(1); };
    var wait = function () { setTimeout(function () { if (document.hidden) document.addEventListener('visibilitychange', go, { once: true }); else go(); }, location.hash ? 500 : 1500); };
    if (scrollY > innerHeight / 2) finish(); else wait();
  } else { if (location.hash === '#followup') test = 2; finish(); }

  // The phone menu closes once a link is chosen.
  all('.top details a').forEach(function (a) { a.addEventListener('click', function () { a.closest('details').open = false; }); });

  // The terminal clip types once when it comes into view.
  var clip = $('clip'), lines = all('#term p'), clips = 0;
  function type() {
    var me = ++clips, at = 250;
    if (calm.matches) return;
    lines.forEach(function (l) { l.classList.remove('in'); }); clip.classList.add('typing');
    lines.forEach(function (l) {
      var cmd = l.classList.contains('cmd'), n = l.firstElementChild.textContent.length, t = cmd ? n * 36 : 0;
      setTimeout(function () { if (me !== clips) return; l.style.setProperty('--n', n); l.style.setProperty('--t', t + 'ms'); l.classList.add('in'); }, at);
      at += t + (cmd ? 500 : 260);
    });
    setTimeout(function () { if (me === clips) clip.classList.remove('typing'); }, at + 200);
  }
  $('replay').addEventListener('click', type);
  all('[data-copy]').forEach(function (b) {
    b.addEventListener('click', function () {
      navigator.clipboard.writeText(b.dataset.copy).then(function () { b.textContent = 'Copied'; }, function () { b.textContent = 'Select the text'; }).then(function () { setTimeout(function () { b.textContent = 'Copy'; }, 1800); });
    });
  });
  if ('IntersectionObserver' in window && !/^#(done|followup)$/.test(location.hash)) new IntersectionObserver(function (e, o) { if (e[0].isIntersecting) { o.disconnect(); type(); } }, { threshold: .6 }).observe($('term'));
})();
