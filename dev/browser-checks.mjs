// Browser checks for the calculator page, written against the new page's DOM contract.
//
// Usage: node dev/browser-checks.mjs [--only name,...] [--keep-going]
//          [--root dir] [--index file] [--chrome path] [--headed] [--list]
//
// Prints "PASS name" or "FAIL name: detail" per check (details indented below),
// then a summary. Without --keep-going it stops after the first failing check.
// Exit code 1 on any failure.

import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { startServer, DEFAULT_ROOT } from './serve.mjs';
import { launchChrome, sleep } from './cdp.mjs';

// ---------------------------------------------------------------------------
// Shared fixtures

const STATES = [
  ['default', '/'],
  ['zero', '/?loss=0'],
  ['three', '/?loss=3'],
  ['nocap', '/?tasks=50'],
  ['table', '/?view=table'],
];

const URL_CASES = [
  { q: '?tasks=97&loss=7&foo=1&view=chart', want: '/', note: true },
  { q: '?tasks=50&tasks=200&view=table', want: '/?tasks=50&view=table' },
  { q: '?differ=10&target=80', want: '/' },
  { q: '?loss=0#calculator', want: '/?loss=0#calculator' },
  { q: '#%E0%A4', want: '/', enabled: true },
  {
    q: '?tasks=200&differ=5&loss=10&target=95&view=table',
    want: '/?tasks=200&differ=5&loss=10&target=95&view=table',
  },
  { q: '?tasks=%3Cb%3Ehi%3C%2Fb%3E', want: '/', markup: true },
];

// Values a link note may echo back; anything else must never appear in it.
const SAFE_VALUE = /^[0-9A-Za-z.%-]{1,8}$/;

const MAX_LINES = 50; // detail lines printed per check

// ---------------------------------------------------------------------------
// In-page helper library. Installed once per document as window.__dev.
// Everything here runs inside the browser, so it must not use Node values.

function pageLib() {
  if (window.__dev) return;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 1;
  const ctx = canvas.getContext('2d', { willReadFrequently: true });

  const D = {
    rect(el) {
      const r = el.getBoundingClientRect();
      return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
    },
    fmt(r) {
      return `[x${Math.round(r.left)} y${Math.round(r.top)} ${Math.round(r.width)}x${Math.round(r.height)}]`;
    },
    intersects(a, b, tol = 0.5) {
      return a.left < b.right - tol && b.left < a.right - tol && a.top < b.bottom - tol && b.top < a.bottom - tol;
    },
    // Rendered, not display:none / visibility:hidden / opacity:0, and has a box.
    visible(el) {
      if (!el || !el.isConnected) return false;
      if (!el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return false;
      const r = el.getBoundingClientRect();
      return r.width > 0 && r.height > 0;
    },
    inViewport(el) {
      const r = el.getBoundingClientRect();
      return r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth;
    },
    // Short CSS-ish path for reports.
    path(el, depth = 4) {
      const parts = [];
      for (let e = el; e && e.nodeType === 1 && parts.length < depth; e = e.parentElement) {
        if (e.id) {
          parts.unshift(`${e.localName}#${e.id}`);
          break;
        }
        let p = e.localName;
        const cls = [...e.classList].slice(0, 2);
        if (cls.length) p += `.${cls.join('.')}`;
        const cap = e.getAttribute('data-cap');
        if (cap) p += `[data-cap="${cap}"]`;
        const parent = e.parentElement;
        if (parent && !cls.length && !cap) {
          const same = [...parent.children].filter((c) => c.localName === e.localName);
          if (same.length > 1) p += `:nth-of-type(${same.indexOf(e) + 1})`;
        }
        parts.unshift(p);
      }
      return parts.join(' > ');
    },
    // One-line description of a focus stop.
    describe(el) {
      let s = el.localName + (el.id ? `#${el.id}` : '') + [...el.classList].slice(0, 2).map((c) => `.${c}`).join('');
      if (el.localName === 'input') {
        const v = el.type === 'radio' || el.type === 'checkbox' ? `=${el.value}` : '';
        s += `[${el.type}${el.name ? ` ${el.name}` : ''}${v}]`;
      }
      const raw = el.localName === 'select' || el === document.body ? '' : el.getAttribute('aria-label') || el.innerText || el.textContent || '';
      const text = raw.replace(/\s+/g, ' ').trim().slice(0, 24);
      if (text) s += ` "${text}"`;
      return s;
    },
    // Any CSS colour string to [r, g, b, a] in sRGB 0-255, or null for none/url().
    parseColor(str) {
      if (!str) return null;
      str = String(str).trim();
      if (str === 'transparent') return [0, 0, 0, 0];
      const alpha = (v, pct) => (v === undefined ? 1 : pct ? v / 100 : Number(v));
      let m = str.match(/^rgba?\(\s*([\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)(?:\s*[,/]\s*([\d.]+)(%)?)?\s*\)$/i);
      if (m) return [+m[1], +m[2], +m[3], alpha(m[4], m[5])];
      m = str.match(/^color\(srgb\s+([-\d.e+]+)\s+([-\d.e+]+)\s+([-\d.e+]+)(?:\s*\/\s*([\d.]+)(%)?)?\s*\)$/i);
      if (m) {
        const c = (v) => Math.min(255, Math.max(0, v * 255));
        return [c(+m[1]), c(+m[2]), c(+m[3]), alpha(m[4], m[5])];
      }
      if (/^(url\(|none$|auto$|currentcolor$|context-)/i.test(str)) return null;
      // oklch(), lab(), color-mix() and friends: let canvas convert to sRGB.
      ctx.clearRect(0, 0, 1, 1);
      ctx.fillStyle = 'rgba(0, 0, 0, 0)';
      ctx.fillStyle = str;
      ctx.fillRect(0, 0, 1, 1);
      const d = ctx.getImageData(0, 0, 1, 1).data;
      return [d[0], d[1], d[2], d[3] / 255];
    },
    // Source-over composite of colour a on top of colour b.
    over(a, b) {
      const ao = a[3] + b[3] * (1 - a[3]);
      if (ao === 0) return [0, 0, 0, 0];
      const mix = (i) => (a[i] * a[3] + b[i] * b[3] * (1 - a[3])) / ao;
      return [mix(0), mix(1), mix(2), ao];
    },
    luminance(c) {
      const ch = (v) => {
        v /= 255;
        return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
      };
      return 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2]);
    },
    ratio(a, b) {
      const la = D.luminance(a);
      const lb = D.luminance(b);
      return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
    },
    hex(c) {
      const h = (v) => Math.round(Math.min(255, Math.max(0, v))).toString(16).padStart(2, '0');
      return `#${h(c[0])}${h(c[1])}${h(c[2])}${c[3] < 0.999 ? h(c[3] * 255) : ''}`;
    },
    opacityChain(el) {
      let o = 1;
      for (let e = el; e; e = e.parentElement) o *= parseFloat(getComputedStyle(e).opacity) || 0;
      return o;
    },
    // Visually hidden text (clip-path/clip tricks or a 1px box) is not read by sighted users.
    srOnly(el) {
      for (let e = el; e && e !== document.documentElement; e = e.parentElement) {
        const s = getComputedStyle(e);
        if (/inset\(\s*50%/.test(s.clipPath) || /^rect\((0px,?\s*){3}0px\)$/.test(s.clip)) return true;
        if (s.position === 'absolute' || s.position === 'fixed') {
          const r = e.getBoundingClientRect();
          if (r.width <= 1 && r.height <= 1 && s.overflow !== 'visible') return true;
        }
      }
      return false;
    },
    // The page canvas colour when nothing paints a background.
    canvasColor() {
      const dark = matchMedia('(prefers-color-scheme: dark)').matches;
      const scheme = getComputedStyle(document.documentElement).colorScheme || '';
      return dark && scheme.includes('dark') ? [18, 18, 18, 1] : [255, 255, 255, 1];
    },
    // Composite background-color layers from `start` up to the first opaque one.
    // A background-image on the way makes the result unknown.
    effectiveBg(start) {
      const layers = [];
      for (let el = start; el; el = el.parentElement) {
        const s = getComputedStyle(el);
        if (s.backgroundImage && s.backgroundImage !== 'none') return { unknown: true, by: D.path(el) };
        const c = D.parseColor(s.backgroundColor);
        if (c && c[3] > 0) {
          layers.push(c);
          if (c[3] >= 0.999) break;
        }
      }
      let base = D.canvasColor();
      for (let i = layers.length - 1; i >= 0; i--) base = D.over(layers[i], base);
      return { color: base };
    },
    // Focus ring on el: outline >= 2px or any box-shadow. Visually hidden inputs
    // may draw the ring on a neighbour (label, next sibling or parent).
    ring(el) {
      const test = (e, pseudo) => {
        const s = getComputedStyle(e, pseudo);
        const outline = s.outlineStyle !== 'none' && (parseFloat(s.outlineWidth) || 0) >= 2;
        const shadow = !!s.boxShadow && s.boxShadow !== 'none';
        if (!outline && !shadow) return null;
        return [outline ? `outline ${s.outlineStyle} ${s.outlineWidth}` : '', shadow ? 'box-shadow' : '']
          .filter(Boolean)
          .join(' + ');
      };
      const s = getComputedStyle(el);
      let how = test(el, null);
      if (how) return { ok: true, how };
      for (const pseudo of ['::before', '::after']) {
        const c = getComputedStyle(el, pseudo).content;
        if (c && c !== 'none' && c !== 'normal' && (how = test(el, pseudo))) return { ok: true, how: `${pseudo} ${how}`, proxy: true };
      }
      const r = el.getBoundingClientRect();
      const hiddenish = parseFloat(s.opacity) === 0 || r.width < 2 || r.height < 2 || D.srOnly(el);
      if (hiddenish) {
        const proxies = [el.nextElementSibling, el.closest('label'), el.parentElement].filter(Boolean);
        for (const p of proxies) {
          if ((how = test(p, null))) return { ok: true, how: `${D.describe(p).split(' "')[0]} ${how}`, proxy: true };
        }
      }
      return { ok: false, outline: `${s.outlineStyle} ${s.outlineWidth}`, shadow: s.boxShadow };
    },
    // Row details helpers for #plot.
    openRows() {
      return [...document.querySelectorAll('#plot details[open]')].map((d) => d.closest('li[data-cap]')?.dataset.cap ?? '?');
    },
    closeRows() {
      for (const d of document.querySelectorAll('#plot details[open]')) d.open = false;
    },
    formState() {
      const f = document.getElementById('scenario');
      const pick = (n) => f?.querySelector(`input[name="${n}"]:checked`)?.value ?? null;
      return {
        tasks: document.getElementById('tasks')?.value ?? null,
        differ: pick('differ'),
        loss: pick('loss'),
        target: pick('target'),
      };
    },
  };
  Object.defineProperty(window, '__dev', { value: D, configurable: true });
}

const LIB = `(${pageLib.toString()})();`;

// Run fn(...args) in the page with the helper library available as window.__dev.
function inPage(page, fn, ...args) {
  return page.evaluate(`;(() => { ${LIB} return (${fn.toString()})(...${JSON.stringify(args)}); })()`);
}

// Poll fn in the page until pred(value) holds or time runs out; returns the last value.
async function waitValue(page, fn, pred, timeoutMs = 2000, ...args) {
  const end = Date.now() + timeoutMs;
  let value;
  do {
    value = await inPage(page, fn, ...args);
    if (pred(value)) return value;
    await sleep(50);
  } while (Date.now() < end);
  return value;
}

// Group repeated findings: key -> list of places, printed once per key.
class Grouper {
  constructor() {
    this.map = new Map();
  }
  add(key, where) {
    if (!this.map.has(key)) this.map.set(key, []);
    const list = this.map.get(key);
    if (!list.includes(where)) list.push(where);
  }
  lines(format) {
    return [...this.map].map(([key, where]) => format(key, where));
  }
}

// "a, b, c and 4 more"
function listShort(items, max = 6) {
  return items.length <= max ? items.join(', ') : `${items.slice(0, max).join(', ')} and ${items.length - max} more`;
}

// ---------------------------------------------------------------------------
// Check context: fresh pages and loading

function makeContext(state) {
  const ctx = {
    get origin() {
      return state.origin;
    },
    get browser() {
      return state.browser;
    },
    // The page file on disk, for checks that open it over file://.
    get pageFile() {
      return state.pageFile;
    },
    // Open a fresh page with the given emulation, run fn, always close it.
    async withPage(opts, fn) {
      const {
        width = 1280,
        height = 800,
        dpr = 1,
        mobile = false,
        colorScheme = 'light',
        reducedMotion = 'no-preference',
        js = true,
        init,
      } = opts ?? {};
      const page = await state.browser.newPage();
      try {
        await page.setViewport({ width, height, dpr, mobile });
        await page.emulate({ colorScheme, reducedMotion });
        if (!js) await page.setJavaScriptEnabled(false);
        if (init) await page.addInitScript(init);
        return await fn(page);
      } finally {
        await page.close();
      }
    },
    // Load a path such as "/?loss=0", then wait for fonts and finite animations.
    async load(page, p) {
      const url = state.origin + (p.startsWith('/') ? p : `/${p}`);
      const res = await page.goto(url);
      if (!res.loaderId) await page.reload(); // same-document hop: force a real load
      await page
        .send('Runtime.evaluate', { expression: 'document.fonts.ready.then(() => true)', awaitPromise: true }, 5000)
        .catch(() => {});
      if (page.javaScriptEnabled !== false) await settleAnimations(page);
      await sleep(80);
    },
  };
  return ctx;
}

// Wait (at most 1.5 s) for running finite CSS animations and transitions to end.
async function settleAnimations(page) {
  await page
    .send(
      'Runtime.evaluate',
      {
        expression: `Promise.race([
          Promise.all(document.getAnimations()
            .filter(a => a.effect && a.effect.getComputedTiming().endTime !== Infinity)
            .map(a => a.finished.catch(() => null))),
          new Promise(r => setTimeout(r, 1500))
        ]).then(() => true)`,
        awaitPromise: true,
      },
      5000,
    )
    .catch(() => {});
}

// ---------------------------------------------------------------------------
// a. url-rewrite

async function checkUrlRewrite({ withPage, load, pageFile }) {
  const fails = [];
  const infos = [];
  for (const c of URL_CASES) {
    await withPage({}, async (page) => {
      await load(page, `/${c.q}`);
      await sleep(150);
      const st = await inPage(page, () => {
        const D = window.__dev;
        const note = document.getElementById('linkNote');
        const fieldset = document.getElementById('inputs');
        return {
          at: location.pathname + location.search + location.hash,
          note: note && {
            visible: D.visible(note),
            text: note.textContent.replace(/\s+/g, ' ').trim(),
            markup: /<b>\s*hi/i.test(note.innerHTML),
          },
          inputs: fieldset && { disabled: fieldset.disabled },
        };
      });
      const label = JSON.stringify(c.q);
      if (st.at !== c.want) fails.push(`${label}: address became "${st.at}", want "${c.want}"`);
      const exceptions = page.console.filter((m) => m.kind === 'exception');
      if (exceptions.length) fails.push(`${label}: uncaught exception: ${exceptions[0].text.split('\n')[0]}`);
      if (c.note) {
        if (!st.note) fails.push(`${label}: #linkNote not found`);
        else if (!st.note.visible || !st.note.text) {
          fails.push(`${label}: #linkNote must be visible and non-empty (visible=${st.note.visible}, text="${st.note.text}")`);
        }
      }
      if (c.enabled) {
        if (!st.inputs) fails.push(`${label}: fieldset#inputs not found`);
        else if (st.inputs.disabled) fails.push(`${label}: fieldset#inputs is still disabled`);
      }
      // The note must never repeat values that fail the safe pattern.
      const query = c.q.split('#')[0].replace(/^\?/, '');
      const unsafe = [...new URLSearchParams(query).values()].filter((v) => !SAFE_VALUE.test(v));
      if (st.note) {
        for (const v of unsafe) {
          if (st.note.text.includes(v)) fails.push(`${label}: #linkNote echoes the unsafe value ${JSON.stringify(v)}`);
        }
        if (c.markup) {
          if (st.note.text.includes('<b>') || st.note.text.includes('hi</b>')) {
            fails.push(`${label}: #linkNote text repeats the injected markup: "${st.note.text.slice(0, 120)}"`);
          }
          if (st.note.markup) fails.push(`${label}: #linkNote renders the injected <b> element`);
        }
        if (st.note.visible && st.note.text) infos.push(`${label}: note says "${st.note.text.slice(0, 100)}"`);
      }
    });
  }

  // Changing a radio by clicking its label rewrites the address.
  await withPage({}, async (page) => {
    await load(page, '/');
    const sel = 'label:has(input[name="loss"][value="0"])';
    if (!(await page.evaluate((s) => !!document.querySelector(s), sel))) {
      fails.push('no <label> wraps input[name="loss"][value="0"]');
    } else {
      await page.click(sel);
      const search = await waitValue(page, () => location.search, (v) => v === '?loss=0');
      if (search !== '?loss=0') fails.push(`after clicking the 0 pt label: location.search is "${search}", want "?loss=0"`);
    }
    // popstate keeps the plan shown: plan edits replace the history entry, so an address that
    // differs from the plan shown is rewritten to it instead of being restored.
    const shownTasks = await page.evaluate(() => document.getElementById('tasks')?.value ?? null);
    await page.evaluate(() => {
      history.pushState(null, '', '?tasks=500');
      dispatchEvent(new PopStateEvent('popstate'));
    });
    const kept = await waitValue(
      page,
      () => ({ tasks: document.getElementById('tasks')?.value ?? null, search: location.search }),
      (v) => v.tasks === shownTasks && v.search === '?loss=0',
    );
    if (kept.tasks !== shownTasks) {
      fails.push(`after pushState(?tasks=500) and popstate: select#tasks is ${JSON.stringify(kept.tasks)}, want ${JSON.stringify(shownTasks)} (the plan shown)`);
    }
    if (kept.search !== '?loss=0') {
      fails.push(`after pushState(?tasks=500) and popstate: location.search is "${kept.search}", want "?loss=0" (the plan shown)`);
    }
  });

  // Back across an in-page link: the plan edited after it stays, and so does its address.
  await withPage({}, async (page) => {
    await load(page, '/');
    const link = '#more a[href="#reproduce"]';
    if (!(await page.evaluate((s) => !!document.querySelector(s), link))) {
      fails.push(`back after an in-page link: no ${link}`);
      return;
    }
    await page.click(link);
    const hash = await waitValue(page, () => location.hash, (v) => v === '#reproduce');
    if (hash !== '#reproduce') {
      fails.push(`back after an in-page link: clicking ${link} left location.hash "${hash}", want "#reproduce"`);
      return;
    }
    await page.evaluate(() => {
      const el = document.getElementById('tasks');
      el.value = '200';
      el.dispatchEvent(new Event('change', { bubbles: true }));
    });
    await page.frames(2);
    // Count popstate events so the sample below is taken after the traversal, not before it.
    await page.evaluate(() => {
      window.__pops = 0;
      addEventListener('popstate', () => window.__pops++);
      history.back();
    });
    const popped = await waitValue(page, () => window.__pops, (v) => v > 0);
    await page.frames(2);
    await sleep(250);
    const st = await page.evaluate(() => ({ tasks: document.getElementById('tasks')?.value ?? null, search: location.search, hash: location.hash }));
    const where = 'after clicking the in-page Reproduce link, setting #tasks to 200 and history.back()';
    if (!popped) fails.push(`${where}: no popstate event fired`);
    if (st.tasks !== '200') fails.push(`${where}: select#tasks is ${JSON.stringify(st.tasks)}, want "200"`);
    if (st.search !== '?tasks=200') fails.push(`${where}: location.search is "${st.search}", want "?tasks=200"`);
  });

  // file:// also rewrites the address (replaceState inside try/catch).
  await withPage({}, async (page) => {
    const q = '?tasks=97&differ=7';
    const url = pathToFileURL(pageFile).href + q;
    await page.goto(url);
    await page
      .waitFor("document.documentElement.classList.contains('js') || document.documentElement.classList.contains('boot-failed')", { timeoutMs: 5000 })
      .catch(() => {});
    const st = await waitValue(
      page,
      () => {
        const note = document.getElementById('linkNote');
        return {
          search: location.search,
          note: note ? { visible: window.__dev.visible(note), text: note.textContent.replace(/\s+/g, ' ').trim() } : null,
        };
      },
      (v) => v.search === '' && !!v.note?.visible,
    );
    const label = `file:// ${JSON.stringify(q)}`;
    if (!st.note) fails.push(`${label}: #linkNote not found`);
    else if (!st.note.visible || !st.note.text) {
      fails.push(`${label}: #linkNote must be visible and non-empty (visible=${st.note.visible}, text="${st.note.text}")`);
    }
    if (st.search !== '') {
      // Tell a page that did not rewrite from a browser that refuses to.
      const probe = await page.evaluate(() => {
        try {
          history.replaceState(history.state, '', location.pathname + location.hash);
          return { refused: false, search: location.search };
        } catch (err) {
          return { refused: true, error: `${err.name}: ${err.message}` };
        }
      });
      if (probe.refused) infos.push(`${label}: the browser refuses replaceState on file:// (${probe.error}); address stays "${st.search}"`);
      else fails.push(`${label}: location.search is "${st.search}", want "" (the browser allows replaceState here, so the page did not rewrite)`);
    }
  });
  return { fails, infos };
}

// ---------------------------------------------------------------------------
// b. row-details

const ROW_SUMMARY = (cap) => `#plot li[data-cap="${cap}"] details > summary`;

// Panel geometry for the open row `cap`: no overlap with any summary, later rows below it.
function rowGeometry(cap) {
  const D = window.__dev;
  const rows = [...document.querySelectorAll('#plot li[data-cap]')];
  const li = rows.find((r) => r.dataset.cap === cap);
  const details = li?.querySelector('details');
  const panel = details?.querySelector('.cap-details');
  if (!panel) return { problems: [`row ${cap}: no .cap-details panel inside its details`] };
  const p = D.rect(panel);
  const problems = [];
  if (!(p.width > 0 && p.height > 0)) problems.push(`row ${cap}: open .cap-details has no box ${D.fmt(p)}`);
  const own = details.querySelector('summary');
  if (own && D.intersects(p, D.rect(own))) {
    problems.push(`row ${cap}: panel ${D.fmt(p)} overlaps its own summary ${D.fmt(D.rect(own))}`);
  }
  const at = rows.indexOf(li);
  rows.forEach((row, i) => {
    if (row === li) return;
    const s = row.querySelector('summary');
    if (s && D.intersects(p, D.rect(s))) {
      problems.push(`row ${cap}: panel ${D.fmt(p)} overlaps the summary of row ${row.dataset.cap} ${D.fmt(D.rect(s))}`);
    }
    const top = D.rect(row).top;
    if (i > at && top < p.bottom - 0.5) {
      problems.push(`row ${cap}: later row ${row.dataset.cap} starts at y${top.toFixed(1)}, above the panel bottom y${p.bottom.toFixed(1)}`);
    }
  });
  const next = rows[at + 1];
  const desc = `row ${cap}: panel ${D.fmt(p)} below summary ${own ? D.fmt(D.rect(own)) : '?'}${next ? `, next row at y${Math.round(D.rect(next).top)}` : ''}`;
  return { problems, desc };
}

async function checkRowDetails({ withPage, load }) {
  const fails = [];
  const infos = [];
  const openRows = (page) => inPage(page, () => window.__dev.openRows());
  const closeRows = (page) => inPage(page, () => window.__dev.closeRows());
  const focusRow = (page, cap) =>
    page.evaluate((s) => {
      const el = document.querySelector(s);
      el?.focus({ focusVisible: true });
      return !!el && document.activeElement === el;
    }, ROW_SUMMARY(cap));

  // Check the open row's panel geometry; record a one-line description.
  const geometry = async (page, cap, where) => {
    const g = await inPage(page, rowGeometry, cap);
    for (const p of g.problems) fails.push(`${where}: ${p}`);
    if (g.desc) infos.push(`${where}: ${g.desc}`);
  };

  // Enter on the 30-round row, check geometry, then Escape.
  async function enterEscape(page, where) {
    await closeRows(page);
    if (!(await focusRow(page, '30'))) {
      fails.push(`${where}: could not focus the 30-round summary`);
      return;
    }
    await page.key('Enter');
    await sleep(200);
    const open = await openRows(page);
    if (open.join() !== '30') fails.push(`${where}: Enter on the 30-round summary left open [${open}], want [30]`);
    if (open.includes('30')) await geometry(page, '30', where);
    await page.key('Escape');
    await sleep(200);
    const after = await openRows(page);
    if (after.length) fails.push(`${where}: Escape left open [${after}]`);
    const focused = await page.evaluate((s) => document.activeElement === document.querySelector(s), ROW_SUMMARY('30'));
    if (!focused) {
      const now = await inPage(page, () => (document.activeElement ? window.__dev.describe(document.activeElement) : 'none'));
      fails.push(`${where}: after Escape focus is on ${now}, want the 30-round summary`);
    }
  }

  await withPage({ width: 1280, height: 800 }, async (page) => {
    await load(page, '/');
    const rows = await inPage(page, () =>
      [...document.querySelectorAll('#plot li[data-cap]')].map((li) => {
        const d = li.querySelector('details');
        return {
          cap: li.dataset.cap,
          summary: !!d?.querySelector(':scope > summary'),
          cls: !!d?.classList.contains('cap-row'),
          name: d?.getAttribute('name') ?? null,
          panel: !!d?.querySelector('.cap-details'),
        };
      }),
    );
    const caps = rows.filter((r) => r.summary).map((r) => r.cap);
    if (!caps.length) {
      fails.push('no #plot li[data-cap] > details > summary rows found (contract: details.cap-row name="cap" per row)');
      return;
    }
    const missing = ['3', '5', '10', '20', '30'].filter((c) => !caps.includes(c));
    if (missing.length) fails.push(`rows missing for caps ${missing.join(', ')}`);
    const odd = rows.filter((r) => !r.cls || r.name !== 'cap' || !r.panel).map((r) => r.cap);
    if (odd.length) infos.push(`rows without class cap-row, name="cap" or a .cap-details panel: ${odd.join(', ')}`);

    // Programmatic focus with focusVisible must not open anything.
    for (const cap of caps) {
      await focusRow(page, cap);
      await page.frames(2);
      const open = await openRows(page);
      if (open.length) fails.push(`focus({focusVisible:true}) on row ${cap} opened [${open}]`);
      await closeRows(page);
    }

    // Keyboard focus via Tab must not open anything either.
    await focusRow(page, caps[0]);
    await page.key('Shift+Tab');
    const visited = new Set();
    for (let i = 0; i < 60 && visited.size < caps.length; i++) {
      await page.key('Tab');
      const st = await inPage(page, () => {
        const a = document.activeElement;
        const li = a?.matches?.('#plot summary') ? a.closest('li[data-cap]') : null;
        return { cap: li?.dataset.cap ?? null, open: window.__dev.openRows() };
      });
      if (st.cap) visited.add(st.cap);
      if (st.open.length) {
        fails.push(`Tab focus${st.cap ? ` on row ${st.cap}` : ''} opened [${st.open}]`);
        await closeRows(page);
      }
    }
    const unreached = caps.filter((c) => !visited.has(c));
    if (unreached.length) fails.push(`Tab never reached the summaries of rows ${unreached.join(', ')}`);

    // Hover must not open anything.
    await page.evaluate(() => document.activeElement?.blur());
    for (const cap of caps) {
      await page.hover(ROW_SUMMARY(cap));
      await sleep(200);
      const open = await openRows(page);
      if (open.length) fails.push(`hovering row ${cap} opened [${open}]`);
      await closeRows(page);
    }
    await page.mouseMove(1, 1);

    // Enter opens exactly one row with a panel that pushes later rows down; Escape closes it.
    if (caps.includes('30')) await enterEscape(page, '1280');

    // Clicks: 10 opens, then 20 opens and 10 closes.
    if (caps.includes('10') && caps.includes('20')) {
      await closeRows(page);
      await page.click(ROW_SUMMARY('10'));
      await sleep(200);
      let open = await openRows(page);
      if (open.join() !== '10') fails.push(`click on row 10 left open [${open}], want [10]`);
      if (open.includes('10')) await geometry(page, '10', '1280');
      await page.click(ROW_SUMMARY('20'));
      await sleep(200);
      open = await openRows(page);
      if (open.join() !== '20') fails.push(`click on row 20 after row 10 left open [${open}], want [20]`);
      if (open.includes('20')) await geometry(page, '20', '1280');
    }

    // Space on a closed summary: native behaviour, reported only.
    await closeRows(page);
    const spaceCap = caps.includes('5') ? '5' : caps[0];
    await focusRow(page, spaceCap);
    await page.key('Space');
    await sleep(200);
    const afterSpace = await openRows(page);
    infos.push(`Space on the closed ${spaceCap}-round summary ${afterSpace.includes(spaceCap) ? 'opened it (native)' : 'did not open it'}`);
  });

  // Same Enter / overlap / Escape test on a phone.
  await withPage({ width: 390, height: 844, mobile: true }, async (page) => {
    await load(page, '/');
    if (await page.evaluate((s) => !!document.querySelector(s), ROW_SUMMARY('30'))) await enterEscape(page, '390');
  });
  return { fails, infos };
}

// ---------------------------------------------------------------------------
// c. overflow

function scanOverflow(width) {
  const D = window.__dev;
  const limit = Math.min(innerWidth, width);
  const sw = Math.max(document.documentElement.scrollWidth, document.body?.scrollWidth ?? 0);
  if (sw <= limit) return { ok: true };
  // Ignore boxes cut off by a clipping or scrolling ancestor that itself fits.
  const clipped = (el) => {
    for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
      if (getComputedStyle(a).overflowX !== 'visible' && a.getBoundingClientRect().right <= limit + 0.5) return true;
    }
    return false;
  };
  const over = [];
  for (const el of document.body.querySelectorAll('*')) {
    const r = el.getBoundingClientRect();
    if (!(r.width || r.height)) continue;
    if (r.right > limit + 0.5 && !clipped(el)) over.push({ el, r });
  }
  const fmt = (o) =>
    o ? `${D.path(o.el)} (left ${Math.round(o.r.left)}, width ${Math.round(o.r.width)}, right ${Math.round(o.r.right)})` : 'none found';
  const widest = over.reduce((a, b) => (!a || b.r.width > a.r.width ? b : a), null);
  const furthest = over.reduce(
    (a, b) => (!a || b.r.right > a.r.right + 0.5 || (Math.abs(b.r.right - a.r.right) <= 0.5 && a.el.contains(b.el)) ? b : a),
    null,
  );
  return { ok: false, sw, limit, innerWidth, widest: fmt(widest), furthest: fmt(furthest) };
}

async function checkOverflow({ withPage, load }) {
  const found = new Grouper();
  for (const width of [1280, 390, 350, 320]) {
    await withPage({ width, height: 800, mobile: width < 700, colorScheme: 'light' }, async (page) => {
      for (const [name, p] of STATES) {
        await load(page, p);
        const r = await inPage(page, scanOverflow, width);
        if (!r.ok) {
          found.add(`${width}px: scrollWidth ${r.sw} > ${r.limit}; widest offender ${r.widest}; furthest right ${r.furthest}`, name);
        }
      }
    });
  }
  const fails = found.lines((msg, states) => `${msg} [${states.join(', ')}]`);
  return { fails, infos: [] };
}

// ---------------------------------------------------------------------------
// d. contrast

function contrastScan() {
  const D = window.__dev;
  const out = {
    checked: 0,
    unknownBg: 0,
    unknownBy: [],
    srOnly: 0,
    fails: [],
    closest: [], // passing measurements nearest their threshold
    marks: { checked: 0, decor: 0, unknown: 0, unknownBy: [], underImage: 0, fails: [] },
  };

  // Measure one piece of text drawn in colour `fgStr` by element `el`.
  const measure = (el, text, fgStr) => {
    const s = getComputedStyle(el);
    const fg = D.parseColor(fgStr);
    if (!fg) return;
    fg[3] *= D.opacityChain(el);
    if (fg[3] <= 0) return;
    const bg = D.effectiveBg(el);
    if (bg.unknown) {
      out.unknownBg++;
      if (out.unknownBy.length < 6 && !out.unknownBy.includes(bg.by)) out.unknownBy.push(bg.by);
      return;
    }
    const ink = D.over(fg, bg.color);
    const ratio = D.ratio(ink, bg.color);
    const size = parseFloat(s.fontSize);
    const weight = parseInt(s.fontWeight, 10) || 400;
    const need = size >= 24 || (size >= 18.66 && weight >= 700) ? 3 : 4.5;
    out.checked++;
    if (ratio >= need) {
      out.closest.push({ margin: ratio / need, ratio: Math.floor(ratio * 100) / 100, need, text: text.replace(/\s+/g, ' ').slice(0, 32), path: D.path(el, 3) });
      out.closest.sort((x, y) => x.margin - y.margin);
      out.closest.length = Math.min(out.closest.length, 3);
    } else {
      out.fails.push({
        path: D.path(el),
        text: text.replace(/\s+/g, ' ').slice(0, 48),
        fg: D.hex(fg),
        bg: D.hex(bg.color),
        ratio: Math.floor(ratio * 100) / 100,
        need,
        font: `${size}px/${weight}`,
      });
    }
  };

  // Group visible text nodes by their parent element.
  const byEl = new Map();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const t = n.data.trim();
    const el = n.parentElement;
    if (!t || !el || el.closest('script, style, noscript, template, option')) continue;
    if (!byEl.has(el)) byEl.set(el, { text: '', nodes: [] });
    const e = byEl.get(el);
    e.text += (e.text ? ' ' : '') + t;
    e.nodes.push(n);
  }
  const range = document.createRange();
  for (const [el, { text, nodes }] of byEl) {
    if (!el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
    const hasBox = nodes.some((n) => {
      range.selectNodeContents(n);
      return [...range.getClientRects()].some((b) => b.width > 0 && b.height > 0);
    });
    if (!hasBox) continue;
    if (D.srOnly(el)) {
      out.srOnly++;
      continue;
    }
    const s = getComputedStyle(el);
    const fg = el instanceof SVGElement ? s.fill : s.webkitTextFillColor || s.color;
    measure(el, text, fg);
  }

  // Text drawn by form controls (selected option, values, placeholders).
  for (const el of document.querySelectorAll('select, input, textarea')) {
    if (!D.visible(el) || D.srOnly(el)) continue;
    if (/^(hidden|radio|checkbox|range|color|file|image)$/.test(el.type)) continue;
    if (el.localName === 'select') {
      measure(el, el.selectedOptions[0]?.text ?? '', getComputedStyle(el).color);
    } else if (el.value) {
      measure(el, el.value, getComputedStyle(el).color);
    } else if (el.placeholder) {
      measure(el, `placeholder: ${el.placeholder}`, getComputedStyle(el, '::placeholder').color);
    }
  }

  // Non-text contrast for meaningful marks.
  for (const el of document.querySelectorAll('[data-mark]')) {
    if (el.getAttribute('data-mark') === 'decor') {
      out.marks.decor++;
      continue;
    }
    if (!D.visible(el)) continue;
    const s = getComputedStyle(el);
    let color = null;
    let from = 'background';
    if (el instanceof SVGElement && !(el instanceof SVGSVGElement)) {
      color = D.parseColor(s.fill);
      from = 'fill';
      if (!color || color[3] === 0) {
        color = D.parseColor(s.stroke);
        from = 'stroke';
      }
    } else {
      // The mark's own background-color; a hatch or gradient on top is noted, not decoded.
      color = D.parseColor(s.backgroundColor);
      if (color && color[3] > 0 && s.backgroundImage !== 'none') {
        from = 'background-color under a background-image';
        out.marks.underImage++;
      }
      if ((!color || color[3] === 0) && s.backgroundImage === 'none' && parseFloat(s.borderTopWidth) > 0) {
        color = D.parseColor(s.borderTopColor);
        from = 'border';
      }
    }
    const bg = D.effectiveBg(el.parentElement);
    if (!color || color[3] === 0 || bg.unknown) {
      out.marks.unknown++;
      const why = bg.unknown ? `background-image on ${bg.by}` : 'no colour';
      if (out.marks.unknownBy.length < 4) out.marks.unknownBy.push(`${D.path(el)} (${why})`);
      continue;
    }
    color[3] *= D.opacityChain(el);
    const mark = D.over(color, bg.color);
    const ratio = D.ratio(mark, bg.color);
    out.marks.checked++;
    if (ratio < 3) {
      out.marks.fails.push({
        path: D.path(el),
        mark: el.getAttribute('data-mark'),
        color: D.hex(mark),
        bg: D.hex(bg.color),
        ratio: Math.floor(ratio * 100) / 100,
        from,
      });
    }
  }
  return out;
}

// "light/1280: default, zero; dark/390: table"
function summarizeContexts(list, total) {
  if (new Set(list).size === total) return 'every context';
  const groups = new Map();
  for (const c of list) {
    const [theme, width, state] = c.split('/');
    const k = `${theme}/${width}`;
    if (!groups.has(k)) groups.set(k, []);
    if (!groups.get(k).includes(state)) groups.get(k).push(state);
  }
  return [...groups].map(([k, v]) => `${k}: ${v.join(', ')}`).join('; ');
}

async function checkContrast({ withPage, load }) {
  const states = [['default', '/'], ['zero', '/?loss=0'], ['nocap', '/?tasks=50'], ['table', '/?view=table'], ['row-open', '/']];
  const textFails = new Map();
  const markFails = new Map();
  const infos = [];
  let contexts = 0;
  let checked = 0;
  let unknown = 0;
  let srOnly = 0;
  let marks = 0;
  let decor = 0;
  let marksUnknown = 0;
  let marksUnderImage = 0;
  const unknownBy = new Set();
  const marksUnknownBy = new Set();
  const closest = new Map(); // key -> { ratio, need, text, path, margin, where }
  for (const theme of ['light', 'dark']) {
    for (const width of [1280, 390]) {
      const mobile = width < 700;
      await withPage({ width, height: mobile ? 844 : 800, mobile, colorScheme: theme }, async (page) => {
        for (const [name, p] of states) {
          await load(page, p);
          if (name === 'row-open') {
            const opened = await page.evaluate(() => {
              const d = document.querySelector('#plot li[data-cap="30"] details') ?? document.querySelector('#plot details');
              if (d) d.open = true;
              return !!d;
            });
            if (!opened) {
              if (theme === 'light' && width === 1280) infos.push('row-open state skipped: no #plot details found');
              continue;
            }
            await page.frames(2);
            await settleAnimations(page);
          }
          const r = await inPage(page, contrastScan);
          const where = `${theme}/${width}/${name}`;
          contexts++;
          checked += r.checked;
          unknown += r.unknownBg;
          srOnly += r.srOnly;
          marks += r.marks.checked;
          decor += r.marks.decor;
          marksUnknown += r.marks.unknown;
          marksUnderImage += r.marks.underImage;
          r.unknownBy.forEach((b) => unknownBy.add(b));
          r.marks.unknownBy.forEach((b) => marksUnknownBy.add(b));
          for (const c of r.closest) {
            const key = `${c.path}|${c.text}|${c.ratio}`;
            if (!closest.has(key)) closest.set(key, { ...c, where });
          }
          for (const f of r.fails) {
            const key = `${f.path}|${f.text}|${f.fg}|${f.bg}`;
            if (!textFails.has(key)) textFails.set(key, { ...f, where: [] });
            textFails.get(key).where.push(where);
          }
          for (const f of r.marks.fails) {
            const key = `${f.path}|${f.color}|${f.bg}`;
            if (!markFails.has(key)) markFails.set(key, { ...f, where: [] });
            markFails.get(key).where.push(where);
          }
        }
      });
    }
  }
  const fails = [];
  for (const f of [...textFails.values()].sort((a, b) => a.ratio - b.ratio)) {
    fails.push(
      `text ${f.ratio}:1 < ${f.need} "${f.text}" at ${f.path}; fg ${f.fg} on ${f.bg}, ${f.font} [${summarizeContexts(f.where, contexts)}]`,
    );
  }
  for (const f of [...markFails.values()].sort((a, b) => a.ratio - b.ratio)) {
    fails.push(
      `mark ${f.ratio}:1 < 3 data-mark="${f.mark}" at ${f.path}; ${f.from} ${f.color} on ${f.bg} [${summarizeContexts(f.where, contexts)}]`,
    );
  }
  infos.push(`${contexts} contexts, ${checked} text measurements, ${srOnly} visually hidden skipped`);
  infos.push(`${unknown} text nodes skipped as unknown-bg (background-image)${unknownBy.size ? `, e.g. under ${[...unknownBy].slice(0, 4).join(', ')}` : ''}`);
  infos.push(
    `[data-mark]: ${marks} measured (${marksUnderImage} by base colour under a hatch/gradient), ${decor} decor skipped, ` +
      `${marksUnknown} without a measurable colour${marksUnknownBy.size ? `, e.g. ${[...marksUnknownBy].slice(0, 3).join('; ')}` : ''}`,
  );
  const near = [...closest.values()].sort((a, b) => a.margin - b.margin).slice(0, 4);
  if (near.length) {
    infos.push(`closest passes: ${near.map((c) => `${c.ratio}:1 (needs ${c.need}) "${c.text}" ${c.path} [${c.where}]`).join('; ')}`);
  }
  return { fails, infos };
}

// ---------------------------------------------------------------------------
// e. focus-ring

async function tabWalk(page, max) {
  const stops = [];
  for (let i = 0; i < max; i++) {
    await page.key('Tab');
    const info = await inPage(
      page,
      (n) => {
        const el = document.activeElement;
        if (!el || el === document.body || el === document.documentElement) return { end: true };
        if (el.__devStop !== undefined) return { repeat: el.__devStop };
        el.__devStop = n; // expando, invisible to the DOM
        return { label: window.__dev.describe(el), ring: window.__dev.ring(el), skip: el.matches('a.skip') };
      },
      i,
    );
    if (info.end || info.repeat !== undefined) break;
    stops.push(info);
  }
  return stops;
}

async function checkFocusRing({ withPage, load }) {
  const fails = [];
  const infos = [];
  let lightLabels = null;
  for (const theme of ['light', 'dark']) {
    await withPage({ width: 1280, height: 800, colorScheme: theme }, async (page) => {
      await load(page, '/');
      const stops = await tabWalk(page, 120);
      if (!stops.length) {
        fails.push(`${theme}: Tab reached no element`);
        return;
      }
      if (!stops[0].skip) fails.push(`${theme}: first Tab stop is ${stops[0].label}, want a.skip`);
      for (const s of stops) {
        if (!s.ring.ok) fails.push(`${theme}: no focus ring on ${s.label} (outline ${s.ring.outline}; box-shadow ${s.ring.shadow})`);
      }
      const labels = stops.map((s) => s.label + (s.ring.proxy ? ` {ring: ${s.ring.how}}` : ''));
      if (theme === 'light') {
        lightLabels = labels.join(' | ');
        infos.push(`light: ${stops.length} stops: ${lightLabels}`);
      } else if (labels.join(' | ') === lightLabels) {
        infos.push(`dark: same ${stops.length} stops`);
      } else {
        infos.push(`dark: ${stops.length} stops: ${labels.join(' | ')}`);
      }
    });
  }

  // Enter on the skip link moves focus into section#calculator.
  await withPage({ width: 1280, height: 800 }, async (page) => {
    await load(page, '/');
    await page.key('Tab');
    const onSkip = await page.evaluate(() => {
      if (document.activeElement?.matches('a.skip')) return true;
      const a = document.querySelector('a.skip');
      a?.focus();
      return a ? 'focused' : false;
    });
    if (!onSkip) {
      fails.push('no a.skip link, so Enter on it cannot be tested');
      return;
    }
    await page.key('Enter');
    const st = await waitValue(
      page,
      () => ({
        hash: location.hash,
        inside: !!document.activeElement?.closest?.('section#calculator'),
        active: document.activeElement ? window.__dev.describe(document.activeElement) : 'none',
      }),
      (v) => v.hash === '#calculator' && v.inside,
      1500,
    );
    if (st.hash !== '#calculator') fails.push(`Enter on a.skip: location.hash is "${st.hash}", want "#calculator"`);
    if (!st.inside) fails.push(`Enter on a.skip: focus is on ${st.active}, want section#calculator or inside it`);
  });
  return { fails, infos };
}

// ---------------------------------------------------------------------------
// f. reduced-motion

function motionScan() {
  const D = window.__dev;
  const secs = (v) =>
    String(v)
      .split(',')
      .map((x) => {
        x = x.trim();
        const n = parseFloat(x);
        if (Number.isNaN(n)) return 0; // "auto" and friends
        return x.endsWith('ms') ? n / 1000 : n;
      });
  const out = { total: 0, transitions: 0, animations: 0, offenders: [] };
  for (const el of document.querySelectorAll('*')) {
    for (const pseudo of [null, '::before', '::after']) {
      const s = getComputedStyle(el, pseudo);
      if (pseudo && (s.content === 'none' || s.content === 'normal')) continue;
      out.total++;
      const t = secs(s.transitionDuration).some((d) => d > 0);
      const a = secs(s.animationDuration).some((d) => d > 0);
      if (t) out.transitions++;
      if (a) out.animations++;
      if ((t || a) && out.offenders.length < 40) {
        const what = [
          t ? `transition-duration ${s.transitionDuration} (${s.transitionProperty})` : '',
          a ? `animation-duration ${s.animationDuration} (${s.animationName})` : '',
        ].filter(Boolean);
        out.offenders.push(`${D.path(el)}${pseudo ?? ''}: ${what.join('; ')}`);
      }
    }
  }
  return out;
}

async function checkReducedMotion({ withPage, load }) {
  const fails = [];
  const infos = [];
  for (const [width, height, mobile] of [[1280, 800, false], [390, 844, true]]) {
    await withPage({ width, height, mobile, reducedMotion: 'reduce' }, async (page) => {
      await load(page, '/');
      await page.evaluate(() => document.querySelector('#plot li[data-cap="30"] details')?.setAttribute('open', ''));
      const r = await inPage(page, motionScan);
      const counts = new Map();
      for (const o of r.offenders) counts.set(o, (counts.get(o) ?? 0) + 1);
      for (const [o, n] of counts) fails.push(`${width}px reduce: ${o}${n > 1 ? ` (x${n})` : ''}`);
      if (r.transitions + r.animations > r.offenders.length) {
        fails.push(`${width}px reduce: ${r.transitions + r.animations - r.offenders.length} more not listed`);
      }
      if (width === 1280) infos.push(`reduce: scanned ${r.total} elements and pseudo-elements`);
    });
  }
  await withPage({ width: 1280, height: 800, reducedMotion: 'no-preference' }, async (page) => {
    await load(page, '/');
    const r = await inPage(page, motionScan);
    infos.push(`no-preference: ${r.transitions} elements with transitions, ${r.animations} with animations`);
  });
  return { fails, infos };
}

// ---------------------------------------------------------------------------
// g. no-js

// Collect [data-render] nodes by id, raw and normalised (allowed differences removed).
function collectRendered() {
  const D = window.__dev;
  const jsOnly = new Set();
  for (const el of document.querySelectorAll('[data-js-only]')) {
    jsOnly.add(el);
    for (const id of (el.getAttribute('data-js-only') || '').split(/[\s,]+/).filter(Boolean)) {
      const t = document.getElementById(id);
      if (t) jsOnly.add(t);
    }
  }
  const normalise = (el) => {
    const clone = el.cloneNode(true);
    const originals = [el, ...el.querySelectorAll('*')];
    const copies = [clone, ...clone.querySelectorAll('*')];
    originals.forEach((o, i) => {
      const c = copies[i];
      if (o.localName === 'fieldset' && o.id === 'inputs') c.removeAttribute('disabled');
      if (o.localName === 'details') c.removeAttribute('open');
      if (jsOnly.has(o)) c.removeAttribute('hidden');
    });
    return clone.outerHTML;
  };
  const nodes = {};
  const noId = [];
  const dupes = [];
  for (const el of document.querySelectorAll('[data-render]')) {
    if (!el.id) {
      noId.push(D.path(el));
      continue;
    }
    if (nodes[el.id]) dupes.push(el.id);
    nodes[el.id] = { raw: el.outerHTML, norm: normalise(el) };
  }
  const text = (id) => document.getElementById(id)?.textContent.replace(/\s+/g, ' ').trim() ?? null;
  const table = document.getElementById('dataTable');
  const fieldset = document.getElementById('inputs');
  return {
    nodes,
    noId,
    dupes,
    cap: text('capValue'),
    chance: text('chanceValue'),
    tableVisible: table ? D.visible(table) : null,
    fieldsetDisabled: fieldset ? fieldset.disabled : null,
  };
}

function firstDiff(a, b) {
  let i = 0;
  while (i < a.length && i < b.length && a[i] === b[i]) i++;
  return i;
}

async function checkNoJs({ withPage, load }) {
  const fails = [];
  const infos = [];
  const nojs = await withPage({ width: 1280, height: 800, js: false }, async (page) => {
    await load(page, '/');
    return inPage(page, collectRendered);
  });
  const js = await withPage({ width: 1280, height: 800 }, async (page) => {
    await load(page, '/');
    return inPage(page, collectRendered);
  });

  if (nojs.cap !== '30') fails.push(`no-JS #capValue is ${JSON.stringify(nojs.cap)}, want "30"`);
  if (nojs.chance !== '94.3%') fails.push(`no-JS #chanceValue is ${JSON.stringify(nojs.chance)}, want "94.3%"`);
  if (nojs.tableVisible === null) fails.push('no-JS page has no #dataTable');
  else if (!nojs.tableVisible) fails.push('#dataTable is not visible without JS');
  if (nojs.fieldsetDisabled === false) infos.push('no-JS fieldset#inputs is not disabled (contract: static HTML has disabled)');

  const a = Object.keys(nojs.nodes);
  const b = Object.keys(js.nodes);
  if (!a.length || !b.length) fails.push(`no [data-render] nodes found (no-JS ${a.length}, JS ${b.length})`);
  for (const p of new Set([...nojs.noId, ...js.noId])) fails.push(`[data-render] node without an id: ${p}`);
  for (const id of new Set([...nojs.dupes, ...js.dupes])) fails.push(`duplicate [data-render] id: ${id}`);
  const onlyNoJs = a.filter((id) => !js.nodes[id]);
  const onlyJs = b.filter((id) => !nojs.nodes[id]);
  if (onlyNoJs.length) infos.push(`only in the no-JS page: ${onlyNoJs.join(', ')}`);
  if (onlyJs.length) infos.push(`only in the JS page: ${onlyJs.join(', ')}`);

  let same = 0;
  for (const id of a.filter((k) => js.nodes[k])) {
    const x = nojs.nodes[id].norm;
    const y = js.nodes[id].norm;
    if (x === y) {
      same++;
      continue;
    }
    const at = firstDiff(x, y);
    const from = Math.max(0, at - 40);
    fails.push(
      `#${id} differs at char ${at}:\n      no-JS: ${JSON.stringify(x.slice(from, from + 300))}\n      JS:    ${JSON.stringify(y.slice(from, from + 300))}`,
    );
  }
  infos.push(`${same} of ${a.filter((k) => js.nodes[k]).length} shared [data-render] nodes identical`);
  return { fails, infos };
}

// ---------------------------------------------------------------------------
// h. network

async function checkNetwork({ withPage, load, origin }) {
  const fails = [];
  const infos = [];
  const allowed = (url) => url.startsWith(`${origin}/`) || url.startsWith('data:');
  const foreign = new Grouper();
  const failed = new Set();

  await withPage({ width: 1280, height: 800 }, async (page) => {
    await load(page, '/');
    await sleep(400);
    const reqs = page.network.slice();
    const doc = reqs.find((r) => r.type === 'Document');
    const real = reqs.filter((r) => !r.url.startsWith('data:'));
    const total = real.reduce((s, r) => s + (r.encodedDataLength || 0), 0);
    infos.push(
      `"/" load: document ${doc?.encodedDataLength ?? '?'} bytes (content-encoding ${doc?.encoding ?? 'none'}), ` +
        `${real.length} network request(s) totalling ${total} bytes, ${reqs.length - real.length} data: URL(s)`,
    );
    if (total >= 150000) fails.push(`"/" load transferred ${total} bytes; the limit is under 150000`);
    for (const r of reqs) if (!allowed(r.url)) foreign.add(r.url, '/');
  });

  const paths = [...STATES.map(([, p]) => p), ...URL_CASES.map((c) => `/${c.q}`)];
  await withPage({ width: 1280, height: 800 }, async (page) => {
    for (const p of paths) {
      page.clearLogs();
      await load(page, p);
      await sleep(250);
      for (const r of page.network) {
        if (!allowed(r.url)) foreign.add(r.url, p);
        if (r.failed || r.status >= 400) failed.add(`${r.url.slice(0, 80)} ${r.status ?? r.errorText}`);
      }
    }
  });
  fails.push(...foreign.lines((u, where) => `request outside the server origin: ${u.slice(0, 160)} [on ${where.length} load(s): ${listShort(where)}]`));
  if (failed.size) infos.push(`failed requests: ${[...failed].join('; ')}`);
  infos.push(`${paths.length + 1} loads checked`);
  return { fails, infos };
}

// ---------------------------------------------------------------------------
// i. console

async function checkConsole({ withPage, load }) {
  const found = new Grouper();
  const paths = [...STATES.map(([, p]) => p), ...URL_CASES.map((c) => `/${c.q}`)];
  for (const theme of ['light', 'dark']) {
    await withPage({ width: 1280, height: 800, colorScheme: theme }, async (page) => {
      for (const p of paths) {
        page.clearLogs();
        await load(page, p);
        await sleep(250);
        for (const m of page.consoleErrors()) {
          const src = m.url ? ` (${m.url.replace(/[?#].*$/, '').slice(0, 60)}${m.line != null ? `:${m.line}` : ''})` : '';
          found.add(`${m.kind} ${m.text.split('\n')[0].slice(0, 200)}${src}`, `${theme} ${p}`);
        }
      }
    });
  }
  const fails = found.lines((msg, where) => `${msg} [on ${where.length} load(s): ${listShort(where)}]`);
  return { fails, infos: [`${paths.length * 2} loads checked`] };
}

// ---------------------------------------------------------------------------
// j. echo (phones and tablets)

function echoSample() {
  const D = window.__dev;
  const echo = document.getElementById('echo');
  // The echo stands in for the result's numbers row, so that row decides whether it is needed.
  const display = document.querySelector('#display .numbers') || document.getElementById('display');
  return {
    y: Math.round(scrollY),
    echo: !!echo && D.visible(echo) && D.inViewport(echo),
    display: !!display && D.inViewport(display),
    form: !!document.getElementById('scenario') && D.inViewport(document.getElementById('scenario')),
  };
}

async function checkEcho({ withPage, load }) {
  const fails = [];
  const infos = [];
  await withPage({ width: 390, height: 844, mobile: true }, async (page) => {
    await load(page, '/');
    const has = await page.evaluate(() => ({ echo: !!document.getElementById('echo'), display: !!document.getElementById('display') }));
    if (!has.echo) {
      infos.push('#echo not found; nothing to test');
      return;
    }
    const settle = async () => {
      await page.frames(2);
      await sleep(250);
    };
    const samples = [];
    // 1. #display on screen: echo should be hidden.
    if (has.display) {
      await page.evaluate(() => document.getElementById('display').scrollIntoView({ block: 'start', behavior: 'instant' }));
      await settle();
      const s = await inPage(page, echoSample);
      samples.push(s);
      infos.push(`with #display on screen (y=${s.y}): #echo ${s.echo ? 'VISIBLE' : 'hidden'}`);
    } else {
      infos.push('#display not found');
    }
    // 2. Last field of #scenario on screen: echo should show.
    const scrolled = await page.evaluate(() => {
      const fields = [...document.querySelectorAll('#scenario input, #scenario select, #scenario textarea')].filter(
        (f) => f.type !== 'hidden' && f.getClientRects().length,
      );
      const last = fields.at(-1);
      last?.scrollIntoView({ block: 'center', behavior: 'instant' });
      return last ? last.id || last.name || last.localName : null;
    });
    if (scrolled) {
      await settle();
      const s = await inPage(page, echoSample);
      samples.push(s);
      infos.push(`with the last field (${scrolled}) on screen (y=${s.y}): #echo ${s.echo ? 'visible' : 'HIDDEN'}${s.display ? ', #display also on screen' : ''}`);
    }
    // 3. Sweep the page top to bottom.
    const height = await page.evaluate('document.documentElement.scrollHeight');
    for (let y = 0; y < height; y += 320) {
      await page.evaluate((v) => window.scrollTo({ top: v, behavior: 'instant' }), y);
      await settle();
      samples.push(await inPage(page, echoSample));
    }
    // It should hide where #display is on screen, and show where only the form is.
    const shouldHide = samples.filter((s) => s.display);
    const shouldShow = samples.filter((s) => !s.display && s.form);
    const hid = shouldHide.filter((s) => !s.echo).length;
    const showed = shouldShow.filter((s) => s.echo).length;
    if (shouldHide.length && !hid) fails.push(`#echo never hides: visible at all ${shouldHide.length} positions with #display on screen`);
    if (shouldShow.length && !showed) fails.push(`#echo never shows: hidden at all ${shouldShow.length} positions with only the form on screen`);
    if (!shouldHide.length) infos.push('no sampled position had #display on screen');
    if (!shouldShow.length) infos.push('no sampled position had the form on screen without #display');
    infos.push(
      `${samples.length} positions: hidden at ${hid}/${shouldHide.length} with #display on screen, ` +
        `shown at ${showed}/${shouldShow.length} with only the form on screen`,
    );
    const clash = shouldHide.filter((s) => s.echo).map((s) => s.y);
    if (clash.length) fails.push(`echo visible while the numbers row is on screen at y=${clash.join(', ')}`);
    const missing = shouldShow.filter((s) => !s.echo).map((s) => s.y);
    if (missing.length) fails.push(`echo hidden while only the form is on screen at y=${missing.join(', ')}`);
  });
  // 768 px (below 960, so the echo is in use): render() replaces #display's content, so the
  // echo must follow the new numbers row after every control change, not only the first one.
  await withPage({ width: 768, height: 1024, mobile: false }, async (page) => {
    const at = '768x1024';
    await load(page, '/');
    const has = await page.evaluate(() => ({
      echo: !!document.getElementById('echo'),
      numbers: !!document.querySelector('#display .numbers'),
      tasks: !!document.getElementById('tasks'),
    }));
    if (!has.echo) {
      infos.push(`${at}: #echo not found; nothing to test`);
      return;
    }
    if (!has.numbers || !has.tasks) {
      fails.push(`${at}: missing parts: #display .numbers ${has.numbers}, #tasks ${has.tasks}`);
      return;
    }
    const settle = async () => {
      await page.frames(2);
      await sleep(250);
    };
    // Scroll so the numbers row and the first form field (#tasks) are both on screen.
    const fitBoth = () =>
      page.evaluate(() => {
        const n = document.querySelector('#display .numbers').getBoundingClientRect();
        const t = document.getElementById('tasks').getBoundingClientRect();
        const top = Math.min(n.top, t.top) + scrollY;
        const span = Math.max(n.bottom, t.bottom) + scrollY - top;
        if (span > innerHeight) return { ok: false, span: Math.round(span), height: innerHeight };
        window.scrollTo({ top: Math.max(0, top - (innerHeight - span) / 2), behavior: 'instant' });
        return { ok: true };
      });
    const fit = await fitBoth();
    if (!fit.ok) {
      fails.push(`${at}: the numbers row and #tasks span ${fit.span}px, more than the ${fit.height}px viewport, so both cannot be on screen`);
      return;
    }
    await settle();
    for (const v of ['200', '96']) {
      await page.evaluate((value) => {
        const el = document.getElementById('tasks');
        el.value = value;
        el.dispatchEvent(new Event('change', { bubbles: true }));
      }, v);
      await page.frames(2);
    }
    await settle();
    const where = `${at}, after #tasks 200 then 96`;
    let s = await inPage(page, echoSample);
    if (!s.display) {
      // The change moved the page; put both back on screen before judging.
      infos.push(`${where}: numbers row went off screen (y=${s.y}); scrolled back`);
      await fitBoth();
      await settle();
      s = await inPage(page, echoSample);
    }
    if (!s.display) fails.push(`${where}: could not get the numbers row on screen (y=${s.y}) to test the echo`);
    else if (s.echo) fails.push(`${where}: #echo is visible at y=${s.y} while the numbers row is on screen, want hidden`);
    else infos.push(`${where}: #echo hidden at y=${s.y} with the numbers row on screen`);
    // Now only the form: the numbers row off screen, some of #scenario on screen.
    const spots = await page.evaluate(() => {
      const n = document.querySelector('#display .numbers').getBoundingClientRect();
      const fields = [...document.querySelectorAll('#scenario input, #scenario select, #scenario textarea')].filter(
        (f) => f.type !== 'hidden' && f.getClientRects().length,
      );
      const last = fields.at(-1)?.getBoundingClientRect();
      const ys = [n.bottom + scrollY + 8, n.top + scrollY - innerHeight - 8];
      if (last) ys.push(last.top + scrollY + last.height / 2 - innerHeight / 2);
      return ys.map((y) => Math.max(0, Math.round(y)));
    });
    let formOnly = null;
    for (const y of spots) {
      await page.evaluate((v) => window.scrollTo({ top: v, behavior: 'instant' }), y);
      await settle();
      const t = await inPage(page, echoSample);
      if (!t.display && t.form) {
        formOnly = t;
        break;
      }
    }
    if (!formOnly) fails.push(`${where}: found no scroll position with only the form on screen (tried y=${spots.join(', ')})`);
    else if (!formOnly.echo) fails.push(`${where}: #echo is hidden at y=${formOnly.y} with only the form on screen (numbers row off screen), want visible`);
    else infos.push(`${where}: #echo visible at y=${formOnly.y} with only the form on screen`);
  });
  // Desktop: the echo should stay hidden at 960px and up (reported only).
  await withPage({ width: 1280, height: 800 }, async (page) => {
    await load(page, '/');
    const vis = await inPage(page, () => {
      const e = document.getElementById('echo');
      return e ? window.__dev.visible(e) : null;
    });
    if (vis) infos.push('#echo is visible at 1280px (contract: hidden at >= 960px)');
  });
  return { fails, infos };
}

// ---------------------------------------------------------------------------
// k. modes

async function checkModes({ withPage, load }) {
  const fails = [];
  const infos = [];
  const read = (page) =>
    inPage(page, () => {
      const d = document.getElementById('display');
      if (!d) return null;
      const n = document.getElementById('nextSteps');
      return {
        mode: d.getAttribute('data-mode'),
        band: d.getAttribute('data-band'),
        met: d.getAttribute('data-met'),
        next: n ? { visible: window.__dev.visible(n), items: n.querySelectorAll('li').length } : null,
      };
    });
  const expect = [
    ['/?loss=0', (s) => s.mode === 'pass', 'data-mode="pass"'],
    ['/', (s) => s.mode === 'drop', 'data-mode="drop"'],
    ['/', (s) => !s.band, 'data-band="" (not 3)'],
    ['/?loss=3', (s) => s.band === '3', 'data-band="3"'],
    ['/?tasks=50', (s) => s.met === 'false', 'data-met="false"'],
    ['/?tasks=50', (s) => s.next?.visible && s.next.items > 0, '#nextSteps visible with at least one li'],
  ];
  const cache = new Map();
  for (const [p, ok, want] of expect) {
    if (!cache.has(p)) {
      cache.set(
        p,
        await withPage({}, async (page) => {
          await load(page, p);
          return read(page);
        }),
      );
    }
    const s = cache.get(p);
    if (!s) {
      const msg = `${p}: #display not found`;
      if (!fails.includes(msg)) fails.push(msg);
      continue;
    }
    if (!ok(s)) {
      fails.push(`${p}: want ${want}; got data-mode=${JSON.stringify(s.mode)} data-band=${JSON.stringify(s.band)} data-met=${JSON.stringify(s.met)} nextSteps=${JSON.stringify(s.next)}`);
    }
  }

  // The first next step changes the form and moves focus to #result.
  await withPage({}, async (page) => {
    await load(page, '/?tasks=50');
    const btn = await page.evaluate(() => {
      const b = document.querySelector('#nextSteps button');
      return b ? { apply: b.getAttribute('data-apply'), text: b.textContent.replace(/\s+/g, ' ').trim().slice(0, 60) } : null;
    });
    if (!btn) {
      fails.push('/?tasks=50: no button inside #nextSteps');
      return;
    }
    const before = await inPage(page, () => window.__dev.formState());
    await page.click('#nextSteps button');
    await sleep(300);
    const after = await inPage(page, () => ({
      form: window.__dev.formState(),
      active: document.activeElement?.id ?? '',
      activeLabel: document.activeElement ? window.__dev.describe(document.activeElement) : 'none',
    }));
    const changed = Object.keys(before).filter((k) => before[k] !== after.form[k]);
    if (!changed.length) fails.push(`first next step (data-apply=${JSON.stringify(btn.apply)}) did not change the form: ${JSON.stringify(before)}`);
    else infos.push(`first next step "${btn.text}" (data-apply=${btn.apply}) changed ${changed.map((k) => `${k} ${before[k]}->${after.form[k]}`).join(', ')}`);
    if (after.active !== 'result') fails.push(`after the next step focus is on ${after.activeLabel}, want #result`);
  });
  return { fails, infos };
}

// ---------------------------------------------------------------------------
// l. copy-fallback

// Runs before page scripts: make every clipboard write fail.
const BLOCK_CLIPBOARD = `(() => {
  const reject = function () { return Promise.reject(new DOMException('Clipboard blocked for this check', 'NotAllowedError')); };
  try { Object.defineProperty(Clipboard.prototype, 'writeText', { value: reject, configurable: true, writable: true }); } catch {}
  try { if (navigator.clipboard) Object.defineProperty(navigator.clipboard, 'writeText', { value: reject, configurable: true, writable: true }); } catch {}
})();`;

async function checkCopyFallback({ withPage, load }) {
  const fails = [];
  const infos = [];
  await withPage({ width: 1280, height: 800, init: BLOCK_CLIPBOARD }, async (page) => {
    await load(page, '/');
    // Patch again after load in case the page replaced navigator.clipboard.
    await page.evaluate(() => {
      const reject = () => Promise.reject(new DOMException('Clipboard blocked for this check', 'NotAllowedError'));
      if (!navigator.clipboard) Object.defineProperty(navigator, 'clipboard', { value: { writeText: reject }, configurable: true });
      else Object.defineProperty(navigator.clipboard, 'writeText', { value: reject, configurable: true, writable: true });
    });
    const has = await page.evaluate(() => ({
      copy: !!document.getElementById('copy'),
      cmd: !!document.getElementById('cmd'),
      dialog: document.getElementById('manual')?.localName ?? null,
    }));
    if (!has.copy || !has.cmd || has.dialog !== 'dialog') {
      fails.push(`missing parts: button#copy ${has.copy}, code#cmd ${has.cmd}, dialog#manual ${has.dialog}`);
      return;
    }
    await page.click('#copy');
    const st = await waitValue(
      page,
      () => {
        const d = document.getElementById('manual');
        const area = d.querySelector('textarea');
        return {
          open: d.open,
          value: area?.value ?? null,
          cmd: document.getElementById('cmd').textContent.trim().replace(/\s+/g, ' '),
        };
      },
      (v) => v.open,
      3000,
    );
    if (!st.open) {
      fails.push('dialog#manual did not open after a rejected clipboard write');
      return;
    }
    if (st.value === null) fails.push('dialog#manual has no textarea');
    else if (st.value !== st.cmd) {
      fails.push(`textarea value differs from #cmd:\n      textarea: ${JSON.stringify(st.value.slice(0, 200))}\n      #cmd:     ${JSON.stringify(st.cmd.slice(0, 200))}`);
    } else infos.push(`textarea holds "${st.value.slice(0, 80)}${st.value.length > 80 ? '...' : ''}"`);
    await page.key('Escape');
    const open = await waitValue(page, () => document.getElementById('manual').open, (v) => !v, 1500);
    if (open) fails.push('dialog#manual is still open after Escape');
  });
  return { fails, infos };
}

// ---------------------------------------------------------------------------
// m. cost

// The optional cost per task run: debounced live line, refused input, one live channel,
// and never part of the address or the Share link.
async function checkCost({ withPage, load }) {
  const fails = [];
  const infos = [];
  await withPage({ width: 1280, height: 800 }, async (page) => {
    await load(page, '/');
    const has = await page.evaluate(() => ({
      cost: document.getElementById('cost')?.localName ?? null,
      live: !!document.getElementById('costLive'),
      announce: !!document.getElementById('announce'),
      share: typeof planURL === 'function' && typeof readPlan === 'function',
    }));
    if (has.cost !== 'input' || !has.live || !has.announce || !has.share) {
      fails.push(
        `missing parts: input#cost ${has.cost === 'input'}, #costLive ${has.live}, #announce ${has.announce}, global planURL and readPlan ${has.share}`,
      );
      return;
    }
    // #announce is the page's one polite live region; #costLive must not be a second one.
    const attrs = await page.evaluate(() => {
      const el = document.getElementById('costLive');
      return { role: el.getAttribute('role'), live: el.getAttribute('aria-live') };
    });
    if (attrs.role !== null) fails.push(`#costLive has role="${attrs.role}", want no role (#announce is the one live region)`);
    if (attrs.live !== null) fails.push(`#costLive has aria-live="${attrs.live}", want none (#announce is the one live region)`);

    const type = (value) =>
      page.evaluate((v) => {
        const el = document.getElementById('cost');
        el.value = v;
        el.dispatchEvent(new Event('input', { bubbles: true }));
      }, value);
    const read = () => {
      const clean = (s) => (s ?? '').replace(/\s+/g, ' ').trim();
      const el = document.getElementById('cost');
      const live = document.getElementById('costLive');
      let share;
      try {
        share = planURL(readPlan(), true);
      } catch (err) {
        share = `planURL threw: ${err.message}`;
      }
      return {
        invalid: el.getAttribute('aria-invalid'),
        live: clean(live.textContent),
        liveVisible: window.__dev.visible(live),
        announce: clean(document.getElementById('announce').textContent),
        href: location.href,
        share,
      };
    };
    const seen = (s) => `#costLive ${s.liveVisible ? 'visible' : 'hidden'} with "${s.live.slice(0, 120)}"`;
    const notInUrl = (s, label) => {
      if (/cost/i.test(s.href)) fails.push(`${label}: location.href is "${s.href}", want no "cost" in it`);
      if (/cost/i.test(s.share)) fails.push(`${label}: the Share link is "${s.share}", want no "cost" in it`);
    };

    // 1. A comma decimal is read as 0.02: 0.02 x 3,365 average task runs = 67.30.
    await type('0,02');
    let s = await waitValue(page, read, (v) => v.liveVisible && v.live.includes('67.30'), 2500);
    if (!s.liveVisible || !s.live.includes('67.30')) fails.push(`after typing "0,02": ${seen(s)}, want a visible line containing "67.30"`);
    else infos.push(`"0,02": #costLive says "${s.live.slice(0, 100)}"`);
    if (s.invalid === 'true') fails.push('after typing "0,02": #cost has aria-invalid="true", want no aria-invalid');
    notInUrl(s, 'after typing "0,02"');

    // Without a typed currency symbol the output says so.
    if (!s.live.includes('in your currency')) fails.push(`after typing "0,02": ${seen(s)}, want it to say "in your currency"`);

    // 2. A thousands separator is refused on purpose, in the field, the line under it and #announce.
    const ERR = 'Enter a number like 0.02. Use a dot or a comma for decimals and no thousands separators.';
    for (const bad of ['1,000', '0.0.2']) {
      await type(bad);
      const refused = (v) => v.invalid === 'true' && v.liveVisible && v.live === ERR && v.announce === ERR;
      s = await waitValue(page, read, refused, 2500);
      if (s.invalid !== 'true') fails.push(`after typing "${bad}": #cost aria-invalid is ${JSON.stringify(s.invalid)}, want "true"`);
      if (!s.liveVisible || s.live !== ERR) fails.push(`after typing "${bad}": ${seen(s)}, want the visible message "${ERR}"`);
      if (s.announce !== ERR) fails.push(`after typing "${bad}": #announce says "${s.announce.slice(0, 120)}", want "${ERR}"`);
    }
    // The message sits under the field, inside the cost field.
    const place = await page.evaluate(() => {
      const input = document.getElementById('cost').getBoundingClientRect();
      const live = document.getElementById('costLive');
      const r = live.getBoundingClientRect();
      return { below: r.top >= input.bottom - 0.5, inField: !!live.closest('.cost-field'), gap: Math.round(r.top - input.bottom) };
    });
    if (!place.below || !place.inField) fails.push(`the cost message is not under the field (below ${place.below}, in .cost-field ${place.inField})`);

    // 3. A leading dollar sign is accepted and kept in the output.
    await type('$0.02');
    s = await waitValue(page, read, (v) => v.invalid !== 'true' && v.liveVisible && v.live.includes('$67.30'), 2500);
    if (s.invalid === 'true') fails.push('after typing "$0.02": #cost has aria-invalid="true", want no aria-invalid');
    if (!s.liveVisible || !s.live.includes('$67.30')) fails.push(`after typing "$0.02": ${seen(s)}, want a visible line containing "$67.30"`);
    notInUrl(s, 'after typing "$0.02"');
    const out = await page.evaluate(() => document.getElementById('costOut').textContent);
    if (!out.includes('$67.30')) fails.push(`after typing "$0.02": #costOut says "${out.slice(0, 120)}", want "$67.30" in it`);

    // 4. A trailing euro sign is kept after the number.
    await type('0,02 €');
    s = await waitValue(page, read, (v) => v.liveVisible && v.live.includes('67.30 €'), 2500);
    if (!s.live.includes('67.30 €')) fails.push(`after typing "0,02 €": ${seen(s)}, want a visible line containing "67.30 €"`);

    const ph = await page.evaluate(() => document.getElementById('cost').getAttribute('placeholder'));
    if (ph !== 'e.g. 0.02') fails.push(`#cost placeholder is ${JSON.stringify(ph)}, want "e.g. 0.02"`);
  });
  return { fails, infos };
}


// ---------------------------------------------------------------------------
// n. recommend

// The recommendation rule for a 5- or 10-point drop: the smallest listed cap that reaches the
// target and goes red on at most 1,000 of 20,000 unchanged campaigns (5%). Worked out here from
// forecast() alone and compared with the page's recommend() for every listed scenario, then
// checked on screen for the scenarios below.
const REC_CASES = [
  { q: '/', cap: '30', title: 'Recommended cap', score: '94.3%', red: '0%', met: 'true' },
  { q: '/?loss=10', cap: '10', title: 'Recommended cap', score: '99.9%', red: '1.9%', met: 'true', noisy: ['5'] },
  { q: '/?tasks=200&differ=20&loss=10', cap: '10', title: 'Recommended cap', score: '>99.9%', red: '0.9%', met: 'true', noisy: ['3', '5'] },
  { q: '/?tasks=50&differ=20&loss=10', cap: '30', title: 'Recommended cap', score: '99.9%', red: '4.0%', met: 'true', noisy: ['20'] },
  { q: '/?tasks=50&differ=20', cap: '30', title: 'Closest cap', score: '44.5%', red: '4.0%', met: 'false', noisy: [] },
];
const REC_DEF = 'Recommended means: the smallest listed cap that reaches your target and keeps CI green on at least 95% of unchanged PRs.';

async function checkRecommend({ withPage, load }) {
  const fails = [];
  const infos = [];
  await withPage({ width: 1280, height: 800 }, async (page) => {
    await load(page, '/');
    const r = await page.evaluate(() => {
      if (typeof forecast !== 'function' || typeof recommend !== 'function') return { missing: true };
      const out = { checked: 0, changed: 0, diffs: [] };
      for (const tasks of [50, 96, 200, 500]) for (const differ of [5, 10, 20]) for (const loss of [5, 10]) for (const target of [80, 90, 95]) {
        const plan = { tasks, differ, loss, target };
        const f = forecast(plan);
        const same = forecast({ ...plan, loss: 0 }).rows;
        const reach = f.rows.map((row, i) => ({ row, red: same[i].fail })).filter((x) => x.row.score >= target * 200);
        const quiet = reach.find((x) => x.red <= 1000);
        const noisy = reach.filter((x) => x.red > 1000);
        const want = quiet ? quiet.row.cap : noisy.length ? noisy.reduce((a, b) => (b.red < a.red ? b : a)).row.cap : f.pick.cap;
        const got = recommend(plan);
        out.checked++;
        if (want !== f.pick.cap) out.changed++;
        if (got.pick.cap !== want || got.met !== Boolean(quiet)) out.diffs.push(`${tasks}/${differ}/${loss}/${target}: recommend() ${got.pick.cap} met=${got.met}, want ${want} met=${Boolean(quiet)}`);
      }
      // 0 pt and 3 pt keep forecast()'s own pick.
      for (const loss of [0, 3]) for (const tasks of [50, 96, 200, 500]) {
        const plan = { tasks, differ: 10, loss, target: 80 };
        if (recommend(plan).pick.cap !== forecast(plan).pick.cap) out.diffs.push(`${tasks}/10/${loss}/80: recommend() differs from forecast() at ${loss} pt`);
      }
      return out;
    });
    if (r.missing) {
      fails.push('global forecast() or recommend() not found');
      return;
    }
    fails.push(...r.diffs);
    infos.push(`${r.checked} detection scenarios agree with the rule; ${r.changed} pick a longer cap than forecast() alone`);
  });

  for (const c of REC_CASES) {
    await withPage({ width: 1280, height: 800 }, async (page) => {
      await load(page, c.q);
      const s = await page.evaluate(() => {
        const text = (el) => (el ? el.textContent.replace(/\s+/g, ' ').trim() : null);
        const rows = [...document.querySelectorAll('#plot li[data-cap]')].map((li) => ({
          cap: li.dataset.cap,
          best: li.classList.contains('best'),
          badge: text(li.querySelector('.c-cap .badge')),
          noisy: !!li.querySelector('.c-same.noisy'),
        }));
        const trs = [...document.querySelectorAll('#outcomes tr[data-cap]')].map((tr) => ({
          cap: tr.dataset.cap,
          badge: text(tr.querySelector('th .badge')),
          noisy: !!tr.querySelector('td.noisy'),
        }));
        return {
          cap: text(document.getElementById('capValue')),
          title: text(document.getElementById('capTitle')),
          score: text(document.getElementById('chanceValue')),
          red: text(document.querySelector('#redSame b')),
          met: document.getElementById('display').getAttribute('data-met'),
          badge: text(document.getElementById('quietBadge')),
          def: text(document.getElementById('recDef')),
          rows,
          trs,
        };
      });
      const where = c.q;
      for (const k of ['cap', 'title', 'score', 'red', 'met']) {
        if (s[k] !== c[k]) fails.push(`${where}: ${k} is ${JSON.stringify(s[k])}, want ${JSON.stringify(c[k])}`);
      }
      const wantBadge = c.met === 'true' ? 'Meets target · quiet if unchanged' : null;
      if (s.badge !== wantBadge) fails.push(`${where}: #quietBadge is ${JSON.stringify(s.badge)}, want ${JSON.stringify(wantBadge)}`);
      if (s.def !== REC_DEF) fails.push(`${where}: #recDef is ${JSON.stringify(s.def)}, want ${JSON.stringify(REC_DEF)}`);
      const best = s.rows.filter((r) => r.best).map((r) => r.cap);
      if (best.join() !== (c.met === 'true' ? c.cap : '')) fails.push(`${where}: chart row marked best is [${best}], want [${c.met === 'true' ? c.cap : ''}]`);
      for (const r of s.rows) {
        const wantRowBadge = c.met === 'true' && r.cap === c.cap ? 'Recommended' : (c.noisy ?? []).includes(r.cap) ? 'Meets target · noisy' : c.met === 'false' && r.cap === c.cap ? 'Closest' : null;
        if (r.badge !== wantRowBadge) fails.push(`${where}: chart row ${r.cap} badge is ${JSON.stringify(r.badge)}, want ${JSON.stringify(wantRowBadge)}`);
        if ((c.noisy ?? []).includes(r.cap) && !r.noisy) fails.push(`${where}: chart row ${r.cap} reaches the target but its red-if-unchanged value is not marked noisy`);
      }
      for (const r of s.trs) {
        if ((c.noisy ?? []).includes(r.cap) && (r.badge !== 'Meets target · noisy' || !r.noisy)) {
          fails.push(`${where}: table row ${r.cap} badge ${JSON.stringify(r.badge)}, noisy cell ${r.noisy}; want "Meets target · noisy" and a noisy cell`);
        }
      }
      infos.push(`${where}: ${s.title} ${s.cap}, ${s.score}, red if unchanged ${s.red}`);
    });
  }

  // 0 pt: no quiet badge and no definition line; the pick is forecast()'s.
  await withPage({ width: 1280, height: 800 }, async (page) => {
    await load(page, '/?loss=0');
    const s = await page.evaluate(() => ({ badge: !!document.getElementById('quietBadge'), def: !!document.getElementById('recDef'), cap: document.getElementById('capValue')?.textContent }));
    if (s.badge || s.def) fails.push(`/?loss=0: quiet badge ${s.badge}, definition ${s.def}; want neither at 0 pt`);
    if (s.cap !== '10') fails.push(`/?loss=0: cap is ${JSON.stringify(s.cap)}, want "10" (unchanged pass-chance pick)`);
  });

  // A rounded "<0.1%" is spelt out inside a sentence.
  for (const q of ['/?tasks=50&differ=5&target=90', '/?tasks=50&differ=5&loss=3&target=90']) {
    await withPage({ width: 1280, height: 800 }, async (page) => {
      await load(page, q);
      const steps = await page.evaluate(() => [...document.querySelectorAll('#nextSteps li, #band3 li')].map((li) => li.textContent.replace(/\s+/g, ' ').trim()));
      const drop = steps.find((t) => /10-point drop/.test(t));
      if (!drop || !drop.includes('CI goes red on under 0.1% of unchanged PRs')) fails.push(`${q}: the 10-pt step says ${JSON.stringify(drop ?? null)}, want "CI goes red on under 0.1% of unchanged PRs"`);
      const symbol = steps.find((t) => t.includes('<0.1%'));
      if (symbol) fails.push(`${q}: a next step writes "<0.1%" inside a sentence: ${JSON.stringify(symbol.slice(0, 160))}`);
    });
  }

  // Next steps follow the same rule and say when the plan stays green.
  await withPage({ width: 1280, height: 800 }, async (page) => {
    await load(page, '/?tasks=50&differ=20');
    const steps = await page.evaluate(() => [...document.querySelectorAll('#nextSteps li')].map((li) => li.textContent.replace(/\s+/g, ' ').trim()));
    const tasks = steps.find((s) => s.startsWith('More tasks'));
    const loss = steps.find((s) => s.startsWith('A larger drop'));
    if (!tasks || !tasks.includes('with 200 tasks, 20 rounds reach it (89.8%) and stay green when nothing changed')) {
      fails.push(`/?tasks=50&differ=20: the more-tasks step says ${JSON.stringify(tasks ?? null)}, want "with 200 tasks, 20 rounds reach it (89.8%) and stay green when nothing changed"`);
    }
    if (!loss || !loss.includes('at 30 rounds') || !loss.includes('(99.9%)') || !loss.includes('CI goes red on 4.0% of unchanged PRs')) {
      fails.push(`/?tasks=50&differ=20: the larger-drop step says ${JSON.stringify(loss ?? null)}, want 30 rounds, 99.9% and "CI goes red on 4.0% of unchanged PRs"`);
    }
  });
  return { fails, infos };
}

// ---------------------------------------------------------------------------
// o. noisy-callout

// When a smaller cap reaches the target but is noisy, the readout says so with live numbers.
async function checkNoisyCallout({ withPage, load }) {
  const fails = [];
  const infos = [];
  const cases = [
    {
      q: '/?tasks=200&differ=20&loss=10',
      want: [
        '3 rounds also reaches your target (83.4%), but it is noisy.',
        'On an unchanged agent, CI would go red on 47.2% of pull requests, almost all INCONCLUSIVE: the cap runs out before the rule can decide.',
        'With allow-inconclusive: true those stay green, and only BLOCK fails (under 0.1%).',
      ],
    },
    { q: '/?tasks=200&differ=20&loss=10', want: ['5 rounds is noisy too: it reaches 97.9%, and CI goes red on 18.7% of unchanged PRs.'] },
    {
      q: '/?differ=5&loss=10',
      want: [
        '3 rounds also reaches your target (83.3%), but it is noisy.',
        'CI would go red on 35.4% of pull requests',
        '5 rounds is noisy too: it reaches 97.9%, and CI goes red on 6.9% of unchanged PRs.',
      ],
    },
    { q: '/?loss=10', want: ['5 rounds also reaches your target (91.9%), but it is noisy.', 'CI would go red on 26.7% of pull requests'], not: ['noisy too'] },
    { q: '/?tasks=50&differ=20&loss=10', want: ['20 rounds also reaches your target (98.2%), but it is noisy.', 'CI would go red on 15.8% of pull requests'] },
    { q: '/', want: null },
    { q: '/?tasks=50&differ=20', want: null },
  ];
  for (const c of cases) {
    await withPage({ width: 1280, height: 800 }, async (page) => {
      await load(page, c.q);
      const s = await inPage(page, () => {
        const n = document.getElementById('noiseNote');
        return n ? { visible: window.__dev.visible(n), text: n.textContent.replace(/\s+/g, ' ').trim(), inDisplay: !!n.closest('#display') } : null;
      });
      if (!c.want) {
        if (s) fails.push(`${c.q}: #noiseNote is shown ("${s.text.slice(0, 80)}"), want none`);
        return;
      }
      if (!s) {
        fails.push(`${c.q}: no #noiseNote`);
        return;
      }
      if (!s.visible || !s.inDisplay) fails.push(`${c.q}: #noiseNote visible ${s.visible}, inside #display ${s.inDisplay}; want both`);
      for (const w of c.want) if (!s.text.includes(w)) fails.push(`${c.q}: #noiseNote lacks "${w}"; it says "${s.text.slice(0, 240)}"`);
      for (const w of c.not ?? []) if (s.text.includes(w)) fails.push(`${c.q}: #noiseNote says "${w}", want it only when another smaller cap is noisy`);
      infos.push(`${c.q}: "${s.text.slice(0, 90)}..."`);
    });
  }
  return { fails, infos };
}

// ---------------------------------------------------------------------------
// p. honest-caption

// The real-drop card must not ask for "red high" when most red is INCONCLUSIVE.
async function checkHonestCaption({ withPage, load }) {
  const fails = [];
  const infos = [];
  const read = (page) =>
    page.evaluate(() => {
      const text = (el) => (el ? el.textContent.replace(/\s+/g, ' ').trim() : null);
      return {
        drop: text(document.getElementById('redDrop')),
        dropFoot: text(document.querySelector('#redDropCell .cell-foot span')),
        sameFoot: text(document.querySelector('#redSameCell .cell-foot span')),
      };
    });
  await withPage({ width: 1280, height: 800 }, async (page) => {
    await load(page, '/?tasks=50&differ=20');
    const s = await read(page);
    const want = 'CI goes red 98.7% of the time, but most of that is INCONCLUSIVE (54.2%): the cap runs out before the rule decides. Only 44.5% is a caught drop.';
    if (!s.drop?.includes(want)) fails.push(`/?tasks=50&differ=20: #redDrop says ${JSON.stringify(s.drop)}, want it to contain "${want}"`);
    if (/red high/.test(s.dropFoot ?? '')) fails.push(`/?tasks=50&differ=20: the real-drop caption still says ${JSON.stringify(s.dropFoot)}`);
    if (s.sameFoot !== 'you want this low · at most 5% to be recommended') fails.push(`/?tasks=50&differ=20: the unchanged caption is ${JSON.stringify(s.sameFoot)}`);
    infos.push(`/?tasks=50&differ=20: "${s.dropFoot}"`);
  });
  await withPage({ width: 1280, height: 800 }, async (page) => {
    await load(page, '/');
    const s = await read(page);
    if (s.dropFoot !== 'you want this high · mostly BLOCK') fails.push(`/: the real-drop caption is ${JSON.stringify(s.dropFoot)}, want "you want this high · mostly BLOCK"`);
    if (s.sameFoot !== 'you want this low · at most 5% to be recommended') fails.push(`/: the unchanged caption is ${JSON.stringify(s.sameFoot)}, want "you want this low · at most 5% to be recommended"`);
    if (/most of that is INCONCLUSIVE/.test(s.drop ?? '')) fails.push('/: #redDrop uses the INCONCLUSIVE caption although BLOCK is the larger share');
  });
  return { fails, infos };
}

// ---------------------------------------------------------------------------
// q. phone-jump

// On a phone the readout links to the controls, the sticky bar has an Edit link, focus follows
// both, and the one-sentence description of ARCI is visible.
async function checkPhoneJump({ withPage, load }) {
  const fails = [];
  const infos = [];
  // Runs in the page (through waitValue).
  const state = () => {
    const D = window.__dev;
    const form = document.getElementById('scenario').getBoundingClientRect();
    const a = document.activeElement;
    return {
      formTop: Math.round(form.top),
      active: a ? D.describe(a) : 'none',
      inForm: !!a?.closest?.('#scenario'),
      onResult: a?.id === 'result',
      y: Math.round(scrollY),
    };
  };
  await withPage({ width: 390, height: 844, mobile: true, reducedMotion: 'reduce' }, async (page) => {
    await load(page, '/');
    const top = await inPage(page, () => {
      const D = window.__dev;
      const link = document.querySelector('#display a.to-scenario');
      const numbers = document.querySelector('#display .numbers');
      const lede = document.querySelector('.lede');
      return {
        link: link ? { visible: D.visible(link), text: link.textContent.trim(), before: !!(numbers && link.compareDocumentPosition(numbers) & Node.DOCUMENT_POSITION_FOLLOWING) } : null,
        lede: lede ? { visible: D.visible(lede), text: lede.innerText.replace(/\s+/g, ' ').trim() } : null,
      };
    });
    if (!top.lede?.visible || !/ARCI runs your own tests/.test(top.lede.text)) fails.push(`390: the sentence on what ARCI does is not visible (${JSON.stringify(top.lede)})`);
    if (!top.link) {
      fails.push('390: no a.to-scenario in #display');
      return;
    }
    if (!top.link.visible || !top.link.before || !top.link.text.startsWith('Change the scenario')) {
      fails.push(`390: a.to-scenario visible ${top.link.visible}, above the numbers ${top.link.before}, text ${JSON.stringify(top.link.text)}`);
    }
    await page.click('#display a.to-scenario');
    let s = await waitValue(page, state, (v) => v.inForm && Math.abs(v.formTop) < 60, 2500);
    if (Math.abs(s.formTop) >= 60) fails.push(`390: after "Change the scenario" the form starts at y=${s.formTop}, want it at the top of the screen`);
    if (!s.inForm) fails.push(`390: after "Change the scenario" focus is on ${s.active}, want #scenario or inside it`);
    else infos.push(`390: "Change the scenario" scrolled to the form and focused ${s.active}`);

    // Scroll to the compare chart: the sticky bar shows with an Edit link.
    await page.evaluate(() => document.getElementById('compare').scrollIntoView({ block: 'start', behavior: 'instant' }));
    await page.frames(2);
    await sleep(250);
    const bar = await inPage(page, () => {
      const D = window.__dev;
      const edit = document.querySelector('#echo a.echo-edit');
      return edit ? { visible: D.visible(edit) && D.inViewport(edit), text: edit.textContent.replace(/\s+/g, ' ').trim() } : null;
    });
    if (!bar?.visible) {
      fails.push(`390: with the compare chart on screen the sticky bar's Edit link is not visible (${JSON.stringify(bar)})`);
      return;
    }
    await page.click('#echo a.echo-edit');
    s = await waitValue(page, state, (v) => v.inForm && Math.abs(v.formTop) < 60, 2500);
    if (Math.abs(s.formTop) >= 60 || !s.inForm) fails.push(`390: after Edit the form starts at y=${s.formTop} and focus is on ${s.active}; want the form at the top and focus in it`);
    else infos.push(`390: Edit in the sticky bar scrolled to the form and focused ${s.active}`);

    // See result goes back to the result heading.
    const result = await page.evaluate(() => !!document.querySelector('#echo a.echo-result'));
    if (result) {
      await page.evaluate(() => document.querySelector('#echo a.echo-result').click());
      s = await waitValue(page, state, (v) => v.onResult, 2500);
      if (!s.onResult) fails.push(`390: after "See result" focus is on ${s.active}, want #result`);
    }
  });
  // At 1280 the controls sit beside the result, so the jump link is not shown.
  await withPage({ width: 1280, height: 800 }, async (page) => {
    await load(page, '/');
    const shown = await inPage(page, () => {
      const l = document.querySelector('#display a.to-scenario');
      return l ? window.__dev.visible(l) : null;
    });
    if (shown) fails.push('1280: a.to-scenario is visible, want it hidden where the controls sit beside the result');
  });
  return { fails, infos };
}

// ---------------------------------------------------------------------------
// r. chart-rows

// At 1280 px every compare row has the same height, badges stay on the cap's line, and the
// task-runs cell shows "avg" over "max" with no word left alone on a line.
async function checkChartRows({ withPage, load }) {
  const fails = [];
  const infos = [];
  const states = ['/', '/?loss=10', '/?tasks=200&differ=20&loss=10', '/?tasks=50', '/?loss=0', '/?loss=3'];
  await withPage({ width: 1280, height: 800 }, async (page) => {
    for (const q of states) {
      await load(page, q);
      const rows = await page.evaluate(() =>
        [...document.querySelectorAll('#plot li[data-cap]')].map((li) => {
          const box = (el) => el?.getBoundingClientRect();
          const line = (el) => {
            const r = document.createRange();
            r.selectNodeContents(el);
            return new Set([...r.getClientRects()].filter((b) => b.width > 0).map((b) => Math.round(b.top))).size;
          };
          const cap = li.querySelector('.c-cap');
          const badge = cap.querySelector('.badge');
          const avg = li.querySelector('.r-avg');
          const max = li.querySelector('.r-max');
          return {
            cap: li.dataset.cap,
            height: Math.round(box(li.querySelector('.row')).height),
            badgeBelow: badge ? box(badge).top > box(cap).top + 6 : false,
            avgLines: avg ? line(avg) : 0,
            maxLines: max ? line(max) : 0,
            stacked: avg && max ? box(max).top > box(avg).top + 4 : false,
          };
        }),
      );
      const heights = [...new Set(rows.map((r) => r.height))];
      if (heights.length !== 1) fails.push(`${q}: compare rows have heights ${rows.map((r) => `${r.cap}:${r.height}`).join(', ')}, want one height`);
      for (const r of rows) {
        if (r.badgeBelow) fails.push(`${q}: the badge in row ${r.cap} wraps below the cap`);
        if (r.avgLines !== 1 || r.maxLines !== 1 || !r.stacked) fails.push(`${q}: row ${r.cap} task runs: avg ${r.avgLines} line(s), max ${r.maxLines} line(s), max below avg ${r.stacked}; want one line each, max below avg`);
      }
      infos.push(`${q}: ${rows.length} rows of ${heights.join('/')} px`);
    }
  });
  return { fails, infos };
}

// ---------------------------------------------------------------------------
// s. readout-fit

// The readout card holds no empty band on desktop, the answer is on a phone's first screen,
// badges do not break after their middle dot, noisy values carry a mark besides colour, and
// the small links in the controls work.
async function checkReadoutFit({ withPage, load }) {
  const fails = [];
  const infos = [];
  // Desktop: the Share plan row follows "Where the task runs go".
  await withPage({ width: 1280, height: 900 }, async (page) => {
    for (const q of ['/', '/?loss=0', '/?loss=10', '/?tasks=50&differ=20&loss=10']) {
      await load(page, q);
      const s = await page.evaluate(() => {
        const b = (sel) => document.querySelector(sel).getBoundingClientRect();
        const ranges = document.getElementById('differRanges');
        return { gap: Math.round(b('#more .actions').top - b('#ledgerText').bottom), ranges: ranges.open };
      });
      if (s.gap >= 60) fails.push(`1280 ${q}: ${s.gap} px between the ledger text and the Share plan row, want under 60`);
      if (s.ranges) fails.push(`1280 ${q}: the Same-1 ranges start open, want them closed`);
      infos.push(`1280 ${q}: ledger to Share plan ${s.gap} px`);
    }
  });
  // Phone: the cap and the catch rate end on the first screen.
  await withPage({ width: 390, height: 844, dpr: 2, mobile: true }, async (page) => {
    await load(page, '/');
    const s = await inPage(page, () => {
      const D = window.__dev;
      const bottom = (id) => Math.round(document.getElementById(id).getBoundingClientRect().bottom);
      const badge = document.getElementById('quietBadge');
      return {
        cap: bottom('capValue'),
        chance: bottom('chanceValue'),
        tagline: D.visible(document.querySelector('.tagline')),
        parts: badge ? [...badge.children].filter((c) => !c.classList.contains('sr')).map((c) => c.textContent) : null,
      };
    });
    // The sticky bar shows once the numbers scroll away.
    await page.evaluate(() => document.getElementById('compare').scrollIntoView({ block: 'start', behavior: 'instant' }));
    await page.frames(2);
    await sleep(250);
    s.result = await inPage(page, () => {
      const label = document.querySelector('#echo .echo-result');
      return label && window.__dev.visible(label) ? label.innerText.replace(/\s+/g, ' ').trim() : null;
    });
    for (const k of ['cap', 'chance']) if (s[k] > 844) fails.push(`390x844: #${k}Value ends at y=${s[k]}, want it on the first screen (844)`);
    if (s.tagline) fails.push('390x844: the tagline shows above the one-sentence description, want only the sentence (Phone.dc.html)');
    if (JSON.stringify(s.parts) !== JSON.stringify(['Meets target', 'quiet if unchanged'])) fails.push(`390x844: #quietBadge shows ${JSON.stringify(s.parts)}, want two lines "Meets target" and "quiet if unchanged"`);
    if (s.result !== 'Result') fails.push(`390x844: the sticky bar's result link reads ${JSON.stringify(s.result)}, want a visible "Result"`);
    infos.push(`390x844: cap ends at ${s.cap}, catch rate at ${s.chance}`);
  });
  // Noisy values: a visible mark, and badges that wrap as a whole.
  for (const vp of [{ width: 1280, height: 800 }, { width: 390, height: 844, dpr: 2, mobile: true }]) {
    await withPage(vp, async (page) => {
      await load(page, '/?differ=5&loss=10');
      const s = await inPage(page, () => {
        const D = window.__dev;
        const lines = (el) => {
          const r = document.createRange();
          r.selectNodeContents(el);
          return new Set([...r.getClientRects()].filter((b) => b.width > 0).map((b) => Math.round(b.top))).size;
        };
        return {
          chart: [...document.querySelectorAll('#plot .c-same.noisy')].map((c) => D.visible(c.querySelector('.warn-mark'))),
          table: [...document.querySelectorAll('#outcomes td.noisy')].map((c) => !!c.querySelector('.warn-mark')),
          quiet: document.querySelectorAll('#plot .c-same:not(.noisy) .warn-mark, #outcomes td:not(.noisy) .warn-mark').length,
          badges: [...document.querySelectorAll('#plot .c-cap .badge')].map((b) => [b.textContent, lines(b)]),
        };
      });
      const where = `${vp.width} /?differ=5&loss=10`;
      if (s.chart.length !== 2 || !s.chart.every(Boolean)) fails.push(`${where}: noisy chart values with a visible mark: ${JSON.stringify(s.chart)}, want two, both marked`);
      if (s.table.length !== 2 || !s.table.every(Boolean)) fails.push(`${where}: noisy table values with a mark: ${JSON.stringify(s.table)}, want two, both marked`);
      if (s.quiet) fails.push(`${where}: ${s.quiet} quiet value(s) carry the noisy mark`);
      for (const [text, n] of s.badges) if (n !== 1) fails.push(`${where}: the chart badge "${text}" breaks over ${n} lines`);
    });
  }
  // The Same-1 summary is one text item, and the command links in the controls move focus to the command.
  await withPage({ width: 390, height: 844, dpr: 2, mobile: true, reducedMotion: 'reduce' }, async (page) => {
    await load(page, '/');
    const summary = await page.evaluate(() => {
      const s = document.querySelector('#differRanges summary');
      return { text: [...s.childNodes].filter((n) => n.nodeType === 3 && n.textContent.trim()).length, spans: s.querySelectorAll(':scope > span').length };
    });
    if (summary.text || summary.spans !== 1) fails.push(`390: the Same-1 summary has ${summary.text} loose text node(s) and ${summary.spans} span(s), want its label in one span`);
    for (const id of ['otherSize', 'otherDiffer']) {
      const ok = await page.evaluate((i) => {
        const a = document.getElementById(i);
        if (!a || a.getAttribute('href') !== '#reproduce') return false;
        a.click();
        return document.activeElement?.id === 'cmd';
      }, id);
      if (!ok) fails.push(`390: #${id} does not link to #reproduce and focus the command`);
    }
  });
  return { fails, infos };
}

// ---------------------------------------------------------------------------
// Runner

const CHECKS = [
  ['url-rewrite', checkUrlRewrite],
  ['row-details', checkRowDetails],
  ['overflow', checkOverflow],
  ['contrast', checkContrast, 400000],
  ['focus-ring', checkFocusRing],
  ['reduced-motion', checkReducedMotion],
  ['no-js', checkNoJs],
  ['network', checkNetwork],
  ['console', checkConsole],
  ['echo', checkEcho],
  ['modes', checkModes],
  ['copy-fallback', checkCopyFallback],
  ['cost', checkCost],
  ['recommend', checkRecommend],
  ['noisy-callout', checkNoisyCallout],
  ['honest-caption', checkHonestCaption],
  ['phone-jump', checkPhoneJump],
  ['chart-rows', checkChartRows],
  ['readout-fit', checkReadoutFit],
];

function parseArgs(argv) {
  const opts = { only: null, keepGoing: false, root: DEFAULT_ROOT, index: 'index.html', chrome: undefined, headed: false, list: false };
  for (let i = 0; i < argv.length; i++) {
    const [flag, inline] = argv[i].split(/=(.*)/s);
    const value = () => inline ?? argv[++i];
    if (flag === '--only') opts.only = value().split(',').map((s) => s.trim()).filter(Boolean);
    else if (flag === '--keep-going') opts.keepGoing = true;
    else if (flag === '--root') opts.root = value();
    else if (flag === '--index') opts.index = value();
    else if (flag === '--chrome') opts.chrome = value();
    else if (flag === '--headed') opts.headed = true;
    else if (flag === '--list') opts.list = true;
    else throw new Error(`unknown argument ${argv[i]}`);
  }
  return opts;
}

function printResult(name, res) {
  const lines = [];
  if (res.fails.length) {
    const first = res.fails[0].split('\n')[0];
    const more = res.fails.length > 1 ? ` (${res.fails.length} issues)` : '';
    lines.push(`FAIL ${name}: ${first}${more}`);
    if (res.fails.length > 1 || res.fails[0].includes('\n')) {
      for (const f of res.fails.slice(0, MAX_LINES)) lines.push(`  - ${f}`);
      if (res.fails.length > MAX_LINES) lines.push(`  - ... and ${res.fails.length - MAX_LINES} more`);
    }
  } else {
    lines.push(`PASS ${name}`);
  }
  for (const i of res.infos ?? []) lines.push(`  info: ${i}`);
  console.log(lines.join('\n'));
}

function withTimeout(promise, ms, what) {
  let timer;
  return Promise.race([
    promise,
    new Promise((_, reject) => {
      timer = setTimeout(() => reject(new Error(`${what} timed out after ${ms / 1000}s`)), ms);
    }),
  ]).finally(() => clearTimeout(timer));
}

async function main() {
  let opts;
  try {
    opts = parseArgs(process.argv.slice(2));
  } catch (err) {
    console.error(err.message);
    process.exit(1);
  }
  if (opts.list) {
    console.log(CHECKS.map(([n]) => n).join('\n'));
    return 0;
  }
  const names = CHECKS.map(([n]) => n);
  const unknown = (opts.only ?? []).filter((n) => !names.includes(n));
  if (unknown.length) {
    console.error(`unknown check(s): ${unknown.join(', ')}. Known: ${names.join(', ')}`);
    return 1;
  }
  const selected = CHECKS.filter(([n]) => !opts.only || opts.only.includes(n));

  const started = Date.now();
  const state = { origin: null, browser: null, pageFile: path.resolve(opts.root, opts.index) };
  let server;
  const results = [];
  const notRun = [];
  try {
    server = await startServer({ root: opts.root, index: opts.index, gzip: true });
    state.origin = server.url.replace(/\/$/, '');
    const launch = () => launchChrome({ headless: !opts.headed, chromePath: opts.chrome });
    state.browser = await launch();
    const version = (await state.browser.version()).product;
    console.log(`Checking ${opts.root} (${opts.index}) at ${server.url} with ${version}`);
    const ctx = makeContext(state);
    for (let i = 0; i < selected.length; i++) {
      const [name, fn, timeoutMs = 180000] = selected[i];
      if (!state.browser.connected) {
        await state.browser.close().catch(() => {});
        state.browser = await launch(); // the previous check crashed the browser
      }
      let res;
      try {
        res = await withTimeout(fn(ctx), timeoutMs, name);
      } catch (err) {
        res = { fails: [`error: ${err.message.split('\n')[0]}`], infos: [] };
      }
      printResult(name, res);
      results.push([name, res.fails.length === 0]);
      if (res.fails.length && !opts.keepGoing) {
        notRun.push(...selected.slice(i + 1).map(([n]) => n));
        break;
      }
    }
  } catch (err) {
    console.log(`FAIL setup: ${err.message}`);
    results.push(['setup', false]);
  } finally {
    await state.browser?.close().catch(() => {});
    await server?.close();
  }
  const failed = results.filter(([, ok]) => !ok).map(([n]) => n);
  const passed = results.length - failed.length;
  const secs = ((Date.now() - started) / 1000).toFixed(1);
  let summary = `Summary: ${passed} passed, ${failed.length} failed${failed.length ? ` (${failed.join(', ')})` : ''}`;
  if (notRun.length) summary += `; not run: ${notRun.join(', ')} (use --keep-going)`;
  console.log(`${summary} in ${secs}s`);
  return failed.length ? 1 : 0;
}

process.exitCode = await main();
