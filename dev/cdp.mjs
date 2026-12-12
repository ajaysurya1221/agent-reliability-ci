// Minimal Chrome DevTools Protocol driver: launch a headless browser, open pages,
// drive them with real input events and read back logs. Node built-ins only.
//
//   const browser = await launchChrome();
//   const page = await browser.newPage();
//   await page.setViewport({ width: 1280, height: 800 });
//   await page.goto('http://127.0.0.1:8000/');
//   const title = await page.evaluate('document.title');
//   await browser.close();

import { spawn, execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const CANDIDATES = [
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
];

export const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export function findChrome(explicit) {
  const list = [explicit, process.env.CHROME_PATH, ...CANDIDATES].filter(Boolean);
  const found = list.find((p) => fs.existsSync(p));
  if (!found) throw new Error(`No Chrome or Edge found. Tried: ${list.join(', ')}`);
  return found;
}

// Remove a folder, retrying while Windows still holds files open.
export async function removeDir(dir, attempts = 20) {
  for (let i = 0; i < attempts; i++) {
    try {
      fs.rmSync(dir, { recursive: true, force: true, maxRetries: 3, retryDelay: 100 });
      return true;
    } catch (err) {
      if (!['EBUSY', 'EPERM', 'ENOTEMPTY', 'EACCES'].includes(err.code)) throw err;
      await sleep(250);
    }
  }
  return !fs.existsSync(dir);
}

// Key table: enough fields for native activation (Enter/Space click buttons and summaries).
const KEYS = {
  Tab: { key: 'Tab', code: 'Tab', keyCode: 9 },
  Enter: { key: 'Enter', code: 'Enter', keyCode: 13, text: '\r' },
  Space: { key: ' ', code: 'Space', keyCode: 32, text: ' ' },
  ' ': { key: ' ', code: 'Space', keyCode: 32, text: ' ' },
  Escape: { key: 'Escape', code: 'Escape', keyCode: 27 },
  Backspace: { key: 'Backspace', code: 'Backspace', keyCode: 8 },
  ArrowUp: { key: 'ArrowUp', code: 'ArrowUp', keyCode: 38 },
  ArrowDown: { key: 'ArrowDown', code: 'ArrowDown', keyCode: 40 },
  ArrowLeft: { key: 'ArrowLeft', code: 'ArrowLeft', keyCode: 37 },
  ArrowRight: { key: 'ArrowRight', code: 'ArrowRight', keyCode: 39 },
  Home: { key: 'Home', code: 'Home', keyCode: 36 },
  End: { key: 'End', code: 'End', keyCode: 35 },
  PageDown: { key: 'PageDown', code: 'PageDown', keyCode: 34 },
  PageUp: { key: 'PageUp', code: 'PageUp', keyCode: 33 },
};
const MODIFIERS = {
  Alt: { bit: 1, key: 'Alt', code: 'AltLeft', keyCode: 18 },
  Control: { bit: 2, key: 'Control', code: 'ControlLeft', keyCode: 17 },
  Ctrl: { bit: 2, key: 'Control', code: 'ControlLeft', keyCode: 17 },
  Meta: { bit: 4, key: 'Meta', code: 'MetaLeft', keyCode: 91 },
  Shift: { bit: 8, key: 'Shift', code: 'ShiftLeft', keyCode: 16 },
};

// Turn a function or a function string into a call expression; leave plain expressions alone.
function toExpression(fnOrExpr, args) {
  const looksLikeFn = (s) =>
    /^\s*(async\s+)?(function\b|\([^)]*\)\s*=>|[A-Za-z_$][\w$]*\s*=>)/.test(s);
  const src = typeof fnOrExpr === 'function' ? fnOrExpr.toString() : String(fnOrExpr);
  if (typeof fnOrExpr === 'function' || looksLikeFn(src) || args.length) {
    return `(${src})(...${JSON.stringify(args)})`;
  }
  return src;
}

class Emitter {
  constructor() {
    this.handlers = new Map();
  }
  on(name, fn) {
    if (!this.handlers.has(name)) this.handlers.set(name, new Set());
    this.handlers.get(name).add(fn);
    return () => this.off(name, fn);
  }
  off(name, fn) {
    this.handlers.get(name)?.delete(fn);
  }
  emit(name, params) {
    for (const fn of [...(this.handlers.get(name) ?? [])]) {
      try {
        fn(params);
      } catch (err) {
        console.error(`handler for ${name} threw: ${err.message}`);
      }
    }
    for (const fn of [...(this.handlers.get('*') ?? [])]) fn({ method: name, params });
  }
}

class Page extends Emitter {
  constructor(browser, targetId, sessionId) {
    super();
    this.browser = browser;
    this.targetId = targetId;
    this.sessionId = sessionId;
    this.network = []; // { requestId, url, method, type, status, mimeType, encoding, encodedDataLength, finished, failed }
    this.console = []; // { kind, level, text, url, line }
    this.viewport = { width: 1280, height: 800, dpr: 1, mobile: false };
    this.media = {};
    this.closed = false;
    this._requests = new Map();
    this._wire();
  }

  send(method, params = {}, timeoutMs) {
    return this.browser.send(method, params, this.sessionId, timeoutMs);
  }

  // Resolve with the first event `name` whose params pass `pred`.
  waitForEvent(name, pred = null, timeoutMs = 30000) {
    return this._waiter(name, pred, timeoutMs).promise;
  }

  _waiter(name, pred, timeoutMs) {
    let off;
    let timer;
    let cancel;
    const promise = new Promise((resolve, reject) => {
      off = this.on(name, (params) => {
        if (pred && !pred(params)) return;
        clearTimeout(timer);
        off();
        resolve(params);
      });
      timer = setTimeout(() => {
        off();
        reject(new Error(`Timed out after ${timeoutMs} ms waiting for ${name}`));
      }, timeoutMs);
      cancel = () => {
        clearTimeout(timer);
        off();
        resolve(null);
      };
    });
    return { promise, cancel };
  }

  _wire() {
    this.on('Network.requestWillBeSent', (p) => {
      const entry = {
        requestId: p.requestId,
        url: p.request.url,
        method: p.request.method,
        type: p.type,
        status: null,
        mimeType: null,
        encoding: null,
        encodedDataLength: 0,
        finished: false,
        failed: false,
      };
      this._requests.set(p.requestId, entry);
      this.network.push(entry);
    });
    this.on('Network.responseReceived', (p) => {
      const entry = this._requests.get(p.requestId);
      if (!entry) return;
      entry.status = p.response.status;
      entry.mimeType = p.response.mimeType;
      const headers = Object.fromEntries(
        Object.entries(p.response.headers ?? {}).map(([k, v]) => [k.toLowerCase(), v]),
      );
      entry.encoding = headers['content-encoding'] ?? null;
    });
    this.on('Network.loadingFinished', (p) => {
      const entry = this._requests.get(p.requestId);
      if (!entry) return;
      entry.finished = true;
      entry.encodedDataLength = p.encodedDataLength;
    });
    this.on('Network.loadingFailed', (p) => {
      const entry = this._requests.get(p.requestId);
      if (!entry) return;
      entry.failed = true;
      entry.errorText = p.errorText;
    });
    this.on('Runtime.consoleAPICalled', (p) => {
      const text = (p.args ?? [])
        .map((a) => (a.value !== undefined ? String(a.value) : (a.description ?? a.type)))
        .join(' ');
      const frame = p.stackTrace?.callFrames?.[0];
      const level = p.type === 'warning' ? 'warning' : p.type === 'assert' ? 'error' : p.type;
      this.console.push({ kind: 'console', level, text, url: frame?.url, line: frame?.lineNumber });
    });
    this.on('Runtime.exceptionThrown', (p) => {
      const d = p.exceptionDetails ?? {};
      const text = d.exception?.description ?? d.text ?? 'exception';
      this.console.push({ kind: 'exception', level: 'error', text, url: d.url, line: d.lineNumber });
    });
    this.on('Log.entryAdded', (p) => {
      const e = p.entry;
      this.console.push({ kind: `log:${e.source}`, level: e.level, text: e.text, url: e.url, line: e.lineNumber });
    });
  }

  // Console errors and uncaught exceptions recorded so far.
  consoleErrors() {
    return this.console.filter((c) => c.level === 'error');
  }

  clearLogs() {
    this.network.length = 0;
    this.console.length = 0;
    this._requests.clear();
  }

  async _init() {
    await Promise.all([
      this.send('Page.enable'),
      this.send('Runtime.enable'),
      this.send('Network.enable'),
      this.send('Log.enable'),
      this.send('DOM.enable'),
    ]);
    await this.send('Network.setCacheDisabled', { cacheDisabled: true });
    // Headless windows are never focused; emulate focus so :focus-visible and blur work.
    await this.send('Emulation.setFocusEmulationEnabled', { enabled: true }).catch(() => {});
    await this.setViewport(this.viewport);
  }

  // Navigate and wait for the load event, then two animation frames.
  async goto(url, { timeoutMs = 30000 } = {}) {
    const load = this._waiter('Page.loadEventFired', null, timeoutMs);
    const res = await this.send('Page.navigate', { url });
    if (res.errorText) {
      load.cancel();
      throw new Error(`Navigation to ${url} failed: ${res.errorText}`);
    }
    if (res.loaderId) await load.promise;
    else load.cancel(); // same-document navigation: no load event
    await this.frames(2);
    return res;
  }

  async reload({ timeoutMs = 30000 } = {}) {
    const load = this._waiter('Page.loadEventFired', null, timeoutMs);
    await this.send('Page.reload', { ignoreCache: true });
    await load.promise;
    await this.frames(2);
  }

  // Wait `n` animation frames. With scripts disabled, rAF and timers never fire,
  // so this falls back to a short sleep.
  async frames(n = 2) {
    if (this.javaScriptEnabled === false) {
      await sleep(60 * n);
      return;
    }
    try {
      const res = await this.send(
        'Runtime.evaluate',
        {
          expression: `new Promise(r => { let k = ${n}; const tick = () => (--k > 0 ? requestAnimationFrame(tick) : r(true)); requestAnimationFrame(tick); setTimeout(() => r(false), 1000); })`,
          awaitPromise: true,
          returnByValue: true,
        },
        5000,
      );
      if (res.exceptionDetails) await sleep(50 * n);
    } catch {
      await sleep(50 * n);
    }
  }

  // Evaluate an expression, a function or a function string (called with args).
  // Returns the value by JSON; throws with the page's exception description.
  async evaluate(fnOrExpr, ...args) {
    const expression = toExpression(fnOrExpr, args);
    const res = await this.send('Runtime.evaluate', {
      expression,
      returnByValue: true,
      awaitPromise: true,
      userGesture: true,
    });
    if (res.exceptionDetails) {
      const d = res.exceptionDetails;
      throw new Error(`evaluate failed: ${d.exception?.description ?? d.text}`);
    }
    return res.result?.value;
  }

  // Poll until fnOrExpr returns a truthy value. Returns that value, or throws on timeout.
  async waitFor(fnOrExpr, { timeoutMs = 5000, intervalMs = 50, args = [] } = {}) {
    const end = Date.now() + timeoutMs;
    let last;
    while (Date.now() < end) {
      try {
        last = await this.evaluate(fnOrExpr, ...args);
        if (last) return last;
      } catch (err) {
        last = err.message;
      }
      await sleep(intervalMs);
    }
    throw new Error(`waitFor timed out after ${timeoutMs} ms (last: ${JSON.stringify(last)})`);
  }

  async setViewport({ width, height, dpr = 1, mobile = false }) {
    this.viewport = { width, height, dpr, mobile };
    await this.send('Emulation.setDeviceMetricsOverride', {
      width,
      height,
      deviceScaleFactor: dpr,
      mobile,
    });
  }

  // colorScheme: 'light' | 'dark'; reducedMotion: 'reduce' | 'no-preference'.
  async emulate({ colorScheme, reducedMotion } = {}) {
    if (colorScheme) this.media['prefers-color-scheme'] = colorScheme;
    if (reducedMotion) this.media['prefers-reduced-motion'] = reducedMotion;
    const features = Object.entries(this.media).map(([name, value]) => ({ name, value }));
    await this.send('Emulation.setEmulatedMedia', { features });
  }

  // Must be called before goto() to affect the page's own scripts.
  async setJavaScriptEnabled(enabled) {
    this.javaScriptEnabled = enabled;
    await this.send('Emulation.setScriptExecutionDisabled', { value: !enabled });
  }

  async addInitScript(source) {
    return this.send('Page.addScriptToEvaluateOnNewDocument', { source });
  }

  // Document height in CSS px; works with scripts disabled via layout metrics.
  async documentHeight() {
    try {
      const h = await this.evaluate(
        'Math.ceil(Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 0))',
      );
      if (h) return h;
    } catch {
      /* fall through */
    }
    const m = await this.send('Page.getLayoutMetrics');
    return Math.ceil((m.cssContentSize ?? m.contentSize).height);
  }

  // PNG screenshot. fullPage grows the viewport to the document height, captures, restores.
  async screenshot({ path: file, fullPage = false } = {}) {
    const vp = { ...this.viewport };
    let data;
    try {
      if (fullPage) {
        await this.evaluate('window.scrollTo(0, 0)').catch(() => {});
        let height = await this.documentHeight();
        for (let i = 0; i < 3; i++) {
          await this.send('Emulation.setDeviceMetricsOverride', {
            width: vp.width,
            height,
            deviceScaleFactor: vp.dpr,
            mobile: vp.mobile,
          });
          await this.frames(2);
          const next = await this.documentHeight();
          if (next <= height) break;
          height = next;
        }
      }
      ({ data } = await this.send('Page.captureScreenshot', { format: 'png' }, 60000));
    } finally {
      if (fullPage) await this.setViewport(vp);
    }
    const buf = Buffer.from(data, 'base64');
    if (file) {
      fs.mkdirSync(path.dirname(path.resolve(file)), { recursive: true });
      fs.writeFileSync(file, buf);
    }
    return buf;
  }

  // Dispatch a key press: 'Tab', 'Shift+Tab', 'Enter', 'Space', 'Escape', 'ArrowDown', ...
  async key(combo) {
    const parts = combo === '+' ? ['+'] : combo.split('+');
    const name = parts.pop();
    const def = KEYS[name] ?? (name.length === 1 ? { key: name, code: '', keyCode: name.toUpperCase().charCodeAt(0), text: name } : null);
    if (!def) throw new Error(`key: unknown key ${name}`);
    const mods = parts.map((m) => {
      const mod = MODIFIERS[m];
      if (!mod) throw new Error(`key: unknown modifier ${m}`);
      return mod;
    });
    let modifiers = 0;
    for (const mod of mods) {
      modifiers |= mod.bit;
      await this.send('Input.dispatchKeyEvent', {
        type: 'rawKeyDown',
        key: mod.key,
        code: mod.code,
        windowsVirtualKeyCode: mod.keyCode,
        nativeVirtualKeyCode: mod.keyCode,
        modifiers,
      });
    }
    const text = modifiers & ~8 ? undefined : def.text; // no text when Ctrl/Alt/Meta held
    const base = {
      key: def.key,
      code: def.code,
      windowsVirtualKeyCode: def.keyCode,
      nativeVirtualKeyCode: def.keyCode,
      modifiers,
    };
    await this.send('Input.dispatchKeyEvent', {
      ...base,
      type: text ? 'keyDown' : 'rawKeyDown',
      text,
      unmodifiedText: text,
    });
    await this.send('Input.dispatchKeyEvent', { ...base, type: 'keyUp' });
    for (const mod of mods.reverse()) {
      modifiers &= ~mod.bit;
      await this.send('Input.dispatchKeyEvent', {
        type: 'keyUp',
        key: mod.key,
        code: mod.code,
        windowsVirtualKeyCode: mod.keyCode,
        nativeVirtualKeyCode: mod.keyCode,
        modifiers,
      });
    }
    await this.frames(1);
  }

  // Scroll the element into view and return its centre in viewport CSS px.
  async box(selector) {
    let box = null;
    try {
      box = await this.evaluate((sel) => {
        const el = document.querySelector(sel);
        if (!el) return null;
        el.scrollIntoView({ block: 'center', inline: 'center', behavior: 'instant' });
        const r = el.getBoundingClientRect();
        return { x: r.left + r.width / 2, y: r.top + r.height / 2, width: r.width, height: r.height };
      }, selector);
      if (box) await this.frames(1);
    } catch {
      box = await this._boxViaDom(selector); // scripts disabled
    }
    if (!box) throw new Error(`no element matches ${selector}`);
    if (!(box.width > 0 && box.height > 0)) throw new Error(`element ${selector} has no box`);
    return box;
  }

  async _boxViaDom(selector) {
    const { root } = await this.send('DOM.getDocument', { depth: 0 });
    const { nodeId } = await this.send('DOM.querySelector', { nodeId: root.nodeId, selector });
    if (!nodeId) return null;
    await this.send('DOM.scrollIntoViewIfNeeded', { nodeId }).catch(() => {});
    const { quads } = await this.send('DOM.getContentQuads', { nodeId });
    if (!quads?.length) return { x: 0, y: 0, width: 0, height: 0 };
    const q = quads[0];
    const xs = [q[0], q[2], q[4], q[6]];
    const ys = [q[1], q[3], q[5], q[7]];
    const width = Math.max(...xs) - Math.min(...xs);
    const height = Math.max(...ys) - Math.min(...ys);
    return { x: Math.min(...xs) + width / 2, y: Math.min(...ys) + height / 2, width, height };
  }

  async mouseMove(x, y) {
    await this.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y, button: 'none', buttons: 0 });
  }

  async mouseClick(x, y, { button = 'left', clickCount = 1 } = {}) {
    await this.mouseMove(x, y);
    await this.send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button, buttons: 1, clickCount });
    await this.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button, buttons: 0, clickCount });
    await this.frames(1);
  }

  // Real mouse click at the centre of the first element matching selector.
  async click(selector, options) {
    const { x, y } = await this.box(selector);
    await this.mouseClick(x, y, options);
  }

  async hover(selector) {
    const { x, y } = await this.box(selector);
    await this.mouseMove(x, y);
    await this.frames(1);
  }

  async close() {
    if (this.closed) return;
    this.closed = true;
    await this.browser.send('Target.closeTarget', { targetId: this.targetId }, undefined, 5000).catch(() => {});
    this.browser.pages.delete(this.sessionId);
  }
}

class Browser extends Emitter {
  constructor(proc, ws, userDataDir, executable) {
    super();
    this.process = proc;
    this.ws = ws;
    this.userDataDir = userDataDir;
    this.executable = executable;
    this.pages = new Map(); // sessionId -> Page
    this.pending = new Map(); // id -> { resolve, reject, method, timer }
    this.nextId = 1;
    this.connected = true;
    ws.addEventListener('message', (ev) => this._onMessage(ev.data));
    ws.addEventListener('close', () => this._onDisconnect('WebSocket closed'));
    proc.once('exit', (code) => this._onDisconnect(`browser exited with code ${code}`));
  }

  _onMessage(data) {
    const msg = JSON.parse(typeof data === 'string' ? data : Buffer.from(data).toString('utf8'));
    if (msg.id !== undefined) {
      const call = this.pending.get(msg.id);
      if (!call) return;
      this.pending.delete(msg.id);
      clearTimeout(call.timer);
      if (msg.error) call.reject(new Error(`${call.method}: ${msg.error.message}${msg.error.data ? ` (${msg.error.data})` : ''}`));
      else call.resolve(msg.result ?? {});
      return;
    }
    if (msg.sessionId) this.pages.get(msg.sessionId)?.emit(msg.method, msg.params);
    else this.emit(msg.method, msg.params);
  }

  _onDisconnect(reason) {
    if (!this.connected) return;
    this.connected = false;
    for (const call of this.pending.values()) {
      clearTimeout(call.timer);
      call.reject(new Error(`${call.method}: ${reason}`));
    }
    this.pending.clear();
  }

  send(method, params = {}, sessionId, timeoutMs = 30000) {
    if (!this.connected) return Promise.reject(new Error(`${method}: browser is not connected`));
    const id = this.nextId++;
    const msg = { id, method, params };
    if (sessionId) msg.sessionId = sessionId;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pending.delete(id);
        reject(new Error(`${method}: no reply after ${timeoutMs} ms`));
      }, timeoutMs);
      this.pending.set(id, { resolve, reject, method, timer });
      this.ws.send(JSON.stringify(msg));
    });
  }

  async version() {
    return this.send('Browser.getVersion');
  }

  // Open a blank tab and attach to it with a flat session.
  async newPage() {
    const { targetId } = await this.send('Target.createTarget', { url: 'about:blank' });
    const { sessionId } = await this.send('Target.attachToTarget', { targetId, flatten: true });
    const page = new Page(this, targetId, sessionId);
    this.pages.set(sessionId, page);
    await page._init();
    return page;
  }

  // Close the browser, kill it if needed and remove the profile folder.
  async close() {
    if (this.closing) return this.closing;
    this.closing = (async () => {
      const exited = new Promise((resolve) => {
        if (this.process.exitCode !== null || this.process.signalCode) resolve();
        else this.process.once('exit', resolve);
      });
      if (this.connected) await this.send('Browser.close', {}, undefined, 5000).catch(() => {});
      const done = await Promise.race([exited.then(() => true), sleep(5000).then(() => false)]);
      if (!done) {
        try {
          if (process.platform === 'win32') {
            execFileSync('taskkill', ['/PID', String(this.process.pid), '/T', '/F'], { stdio: 'ignore' });
          } else {
            this.process.kill('SIGKILL');
          }
        } catch {
          /* already gone */
        }
        await Promise.race([exited, sleep(3000)]);
      }
      try {
        this.ws.close();
      } catch {
        /* ignore */
      }
      await removeDir(this.userDataDir);
    })();
    return this.closing;
  }
}

/**
 * Launch Chrome (or Edge) with a fresh profile and connect over the DevTools protocol.
 * Options: headless (default true), chromePath, args (extra flags), timeoutMs.
 */
export async function launchChrome({ headless = true, chromePath, args = [], timeoutMs = 30000 } = {}) {
  const executable = findChrome(chromePath);
  const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'cdp-profile-'));
  const flags = [
    ...(headless ? ['--headless=new'] : []),
    '--remote-debugging-port=0',
    `--user-data-dir=${userDataDir}`,
    '--no-first-run',
    '--no-default-browser-check',
    '--hide-scrollbars',
    '--disable-gpu',
    '--disable-extensions',
    '--disable-background-networking',
    '--disable-component-update',
    '--disable-sync',
    '--mute-audio',
    ...args,
    'about:blank',
  ];
  const proc = spawn(executable, flags, { stdio: ['ignore', 'ignore', 'pipe'] });
  let stderr = '';
  proc.stderr.on('data', (chunk) => {
    stderr = (stderr + chunk).slice(-4000);
  });
  let exitInfo = null;
  proc.once('exit', (code, signal) => {
    exitInfo = { code, signal };
  });
  proc.once('error', (err) => {
    exitInfo = { error: err };
  });

  // Chrome writes the chosen port and browser path to DevToolsActivePort.
  const portFile = path.join(userDataDir, 'DevToolsActivePort');
  const deadline = Date.now() + timeoutMs;
  let lines = null;
  while (Date.now() < deadline) {
    if (exitInfo) break;
    try {
      const text = fs.readFileSync(portFile, 'utf8').trim().split(/\r?\n/);
      if (text.length >= 2 && text[0]) {
        lines = text;
        break;
      }
    } catch {
      /* not written yet */
    }
    await sleep(50);
  }
  if (!lines) {
    try {
      proc.kill();
    } catch {
      /* ignore */
    }
    await removeDir(userDataDir);
    const why = exitInfo ? `browser exited early (${JSON.stringify(exitInfo)})` : 'timed out';
    throw new Error(`Could not start ${executable}: ${why}\n${stderr.trim()}`);
  }

  const wsUrl = `ws://127.0.0.1:${lines[0]}${lines[1]}`;
  const ws = new WebSocket(wsUrl);
  await new Promise((resolve, reject) => {
    ws.addEventListener('open', resolve, { once: true });
    ws.addEventListener('error', () => reject(new Error(`WebSocket to ${wsUrl} failed`)), { once: true });
  });
  const browser = new Browser(proc, ws, userDataDir, executable);
  browser.wsEndpoint = wsUrl;
  return browser;
}
