'use strict';

/**
 * Targeted Wave 1 Frontend & WaveDeck XSS hardening selftest.
 * Exercises AppKernel.esc and the actual rendering paths of:
 *   - src/core/app_kernel_v5.js
 *   - src/alert/alert_push_v3.js
 *   - src/screener/wizard_v3.js
 *   - src/core/position_v2.js
 *   - wavedeck/web/js/deck.js
 */

const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const ROOT = path.resolve(__dirname, '..');
const IMG_XSS = '<img src=x onerror=alert(1)>';
const ATTR_XSS = "' onmouseover='alert(1)";
const DQUOTE_XSS = '" onfocus="alert(1)';

function readSrc(relPath) {
  return fs.readFileSync(path.join(ROOT, relPath), 'utf8');
}

/**
 * Minimal DOM element stub for Node.js VM selftests.
 */
class StubElement {
  constructor(tag, id) {
    this.tagName = String(tag || 'div').toUpperCase();
    this.id = id || '';
    this.innerHTML = '';
    this.textContent = '';
    this.value = '';
    this.checked = false;
    this.disabled = false;
    this.hidden = false;
    this.title = '';
    this.className = '';
    this.style = { cssText: '' };
    this.dataset = {};
    this.children = [];
    this.files = [];
    this._listeners = Object.create(null);
    this._attrs = Object.create(null);
    this.classList = {
      _set: new Set(),
      add: (...cls) => cls.forEach(c => this.classList._set.add(c)),
      remove: (...cls) => cls.forEach(c => this.classList._set.delete(c)),
      toggle: (c, force) => {
        if (force === undefined) {
          if (this.classList._set.has(c)) this.classList._set.delete(c);
          else this.classList._set.add(c);
        } else if (force) {
          this.classList._set.add(c);
        } else {
          this.classList._set.delete(c);
        }
      },
    };
  }
  appendChild(child) { this.children.push(child); return child; }
  append(...nodes) { nodes.forEach(n => this.children.push(n)); }
  replaceChildren() { this.children = []; }
  remove() { this._removed = true; }
  setAttribute(k, v) { this._attrs[k] = String(v); }
  getAttribute(k) { return this._attrs[k] || null; }
  removeAttribute(k) { delete this._attrs[k]; }
  addEventListener(type, fn) {
    if (!this._listeners[type]) this._listeners[type] = [];
    this._listeners[type].push(fn);
  }
  async dispatch(type, ev) {
    const list = this._listeners[type] || [];
    for (const fn of list) {
      await fn.call(this, ev || { preventDefault() {}, target: this });
    }
  }
  querySelector(sel) {
    if (sel && sel.startsWith('#')) {
      const id = sel.slice(1);
      if (!this._subById) this._subById = Object.create(null);
      if (!this._subById[id]) this._subById[id] = new StubElement('div', id);
      return this._subById[id];
    }
    return new StubElement('div');
  }
  querySelectorAll() { return []; }
  contains() { return false; }
  focus() {}
  select() {}
  blur() {}
}

function createStubDocument() {
  const byId = Object.create(null);
  const head = new StubElement('head');
  const body = new StubElement('body');
  return {
    readyState: 'complete',
    head,
    body,
    activeElement: null,
    _byId: byId,
    createElement(tag) {
      return new StubElement(tag);
    },
    getElementById(id) {
      if (!byId[id]) byId[id] = new StubElement('div', id);
      return byId[id];
    },
    querySelectorAll() { return []; },
    addEventListener() {},
  };
}

function assertEscapedHtml(html, label) {
  assert.ok(!html.includes('<img '), `${label}: raw <img tag must not appear`);
  assert.ok(!html.includes("' onmouseover='"), `${label}: raw single-quote attribute breakout must not appear`);
  assert.ok(!html.includes('" onfocus="'), `${label}: raw double-quote attribute breakout must not appear`);
}

function loadAppKernel(sandbox) {
  vm.runInContext(readSrc('src/core/app_kernel_v5.js'), sandbox, { filename: 'app_kernel_v5.js' });
  return sandbox.window.AppKernel;
}

// 1. Test AppKernel.esc
function testAppKernelEsc() {
  const ctx = vm.createContext({
    window: {},
    location: { origin: 'http://localhost:18432' },
    fetch: () => Promise.reject(new Error('unused')),
    setTimeout,
    clearTimeout,
  });
  const kernel = loadAppKernel(ctx);
  assert.strictEqual(typeof kernel.esc, 'function', 'AppKernel.esc must be exposed');
  assert.strictEqual(kernel.esc(null), '', 'null -> empty string');
  assert.strictEqual(kernel.esc(undefined), '', 'undefined -> empty string');
  assert.strictEqual(kernel.esc(12345), '12345', 'number -> string');
  assert.strictEqual(kernel.esc(false), 'false', 'boolean -> string');
  assert.strictEqual(
    kernel.esc('&<>"\''),
    '&amp;&lt;&gt;&quot;&#39;',
    'escapes all 5 HTML metacharacters'
  );
  assert.strictEqual(
    kernel.esc(IMG_XSS),
    '&lt;img src=x onerror=alert(1)&gt;',
    'escapes <img onerror> payload'
  );
  assert.strictEqual(
    kernel.esc(ATTR_XSS),
    '&#39; onmouseover=&#39;alert(1)',
    'escapes single-quote attribute payload'
  );
}

// 2. Test src/alert/alert_push_v3.js (both with AppKernel and standalone)
async function testAlertPush(withKernel) {
  const doc = createStubDocument();
  const apBody = new StubElement('div', 'ap-body');
  doc._byId['ap-body'] = apBody;
  const apModal = new StubElement('div', 'ap-modal');
  doc._byId['ap-modal'] = apModal;

  const win = { SERVER: 'http://localhost:18432' };
  const sandbox = vm.createContext({
    window: win,
    location: { origin: 'http://localhost:18432' },
    document: doc,
    alert: () => {},
    setTimeout,
    clearTimeout,
    fetch: async (url) => {
      if (url.endsWith('/alert/config')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            enabled: true,
            running: true,
            poll_seconds: 60,
            telegram: { enabled: true, chat_id: DQUOTE_XSS },
            email: {
              enabled: true,
              smtp_host: IMG_XSS,
              smtp_port: 587,
              user: ATTR_XSS,
              to: DQUOTE_XSS,
            },
            webhook: { enabled: true, url: `https://example.test/${DQUOTE_XSS}` },
          }),
        };
      }
      if (url.endsWith('/alert/rules')) {
        return {
          ok: true,
          status: 200,
          json: async () => ([
            {
              type: 'composite',
              sym: IMG_XSS,
              combine: ATTR_XSS,
              conditions: [{ left: IMG_XSS, op: IMG_XSS, right: ATTR_XSS }],
            },
            {
              type: 'cross_up',
              sym: ATTR_XSS,
              market: IMG_XSS,
              price: 100,
              note: IMG_XSS,
            },
          ]),
        };
      }
      throw new Error('unexpected url: ' + url);
    },
  });

  if (withKernel) loadAppKernel(sandbox);
  vm.runInContext(readSrc('src/alert/alert_push_v3.js'), sandbox, { filename: 'alert_push_v3.js' });
  win.alertPushOpen();
  await new Promise(r => setTimeout(r, 25));

  const html = apBody.innerHTML;
  assert.ok(html.length > 0, 'alert_push_v3 rendered HTML');
  assertEscapedHtml(html, `alert_push_v3(withKernel=${withKernel})`);
  assert.ok(html.includes('&lt;img src=x onerror=alert(1)&gt;'), 'alert_push_v3 escaped <img>');
  assert.ok(html.includes('&quot; onfocus=&quot;alert(1)'), 'alert_push_v3 escaped attribute quotes');
  assert.ok(html.includes('&#39; onmouseover=&#39;alert(1)'), 'alert_push_v3 escaped single quotes');
}

// 3. Test src/screener/wizard_v3.js
async function testWizard() {
  const doc = createStubDocument();
  const wzBody = new StubElement('div', 'wz-body');
  const wzModal = new StubElement('div', 'wz-modal');
  const wzSym = new StubElement('span', 'wz-sym');
  const wzMsg = new StubElement('div', 'wz-msg');
  doc._byId['wz-body'] = wzBody;
  doc._byId['wz-modal'] = wzModal;
  doc._byId['wz-sym'] = wzSym;
  doc._byId['wz-msg'] = wzMsg;

  const lsData = {
    wizard_templates: JSON.stringify({ [IMG_XSS]: { use: 'watch' } }),
  };
  const localStorage = {
    getItem: k => (k in lsData ? lsData[k] : null),
    setItem: (k, v) => { lsData[k] = String(v); },
  };

  const candles = [];
  for (let i = 0; i < 70; i++) {
    candles.push({ time: 1700000000 + i * 86400, open: 100, high: 105, low: 95, close: 100 + (i % 5), volume: 1000 });
  }

  let renderWlCalled = false;
  const win = {
    SERVER: 'http://localhost:18432',
    StratLib: {
      sma: arr => arr.map(() => 100),
      rsi: arr => arr.map(() => 50),
    },
    Backtest: {
      scanStrategies: () => [{ key: 'sma20_pullback', name: 'SMA20', count: 5, winRate: 60, limitations: [] }],
      describe: () => 'ok',
      describeSignalIssues: () => '',
    },
    renderWl: () => { renderWlCalled = true; },
  };

  const S = {
    sym: '2330',
    mkt: 'TW',
    aiKeySet: true,
    tzOffset: 0,
    data: { candles },
    wl: [{ t: '2330', m: 'TW' }],
  };

  const sandbox = vm.createContext({
    window: win,
    location: { origin: 'http://localhost:18432' },
    document: doc,
    localStorage,
    S,
    alert: () => {},
    confirm: () => true,
    prompt: () => null,
    setTimeout: (fn) => { return 0; },
    clearTimeout: () => {},
    fetch: async (url) => {
      if (url.endsWith('/ai-note')) {
        return {
          ok: true,
          json: async () => ({ text: `第一行 ${IMG_XSS}\n第二行 ${ATTR_XSS}` }),
        };
      }
      return { ok: true, json: async () => ({}) };
    },
  });

  loadAppKernel(sandbox);
  vm.runInContext(readSrc('src/screener/wizard_v3.js'), sandbox, { filename: 'wizard_v3.js' });

  // Render questions and check template option escaping
  win.wizardOpen('2330', 'TW');
  assertEscapedHtml(wzBody.innerHTML, 'wizard_v3 questions/tplOptions');
  assert.ok(wzBody.innerHTML.includes('&lt;img src=x onerror=alert(1)&gt;'), 'tplOptions escaped <img>');

  // Switch conclusion mode to AI and run analyze
  // Call internal onclick handlers wired on wzBody.querySelector('#wz-go')
  // First set conclMode via a simulated toggle button if needed, or trigger onAnalyze after setting conclMode
  // Actually let's test AI conclusion by triggering the conclMode='ai' toggle via template load!
  lsData.wizard_templates = JSON.stringify({
    aiTpl: { use: 'watch', period: 'swing', risk: 'mid', capital: 0, slMode: 'atr', conclMode: 'ai' },
  });
  win.wizardOpen('2330', 'TW');
  const tplSel = wzBody.querySelector('#wz-tpl');
  tplSel.onchange({ target: { value: 'aiTpl' } });
  const goBtn = wzBody.querySelector('#wz-go');
  await goBtn.onclick();

  assertEscapedHtml(wzBody.innerHTML, 'wizard_v3 summary AI conclusion');
  assert.ok(
    wzBody.innerHTML.includes('第一行 &lt;img src=x onerror=alert(1)&gt;<br>第二行 &#39; onmouseover=&#39;alert(1)'),
    'wizard_v3 must escape AI response BEFORE converting \\n to <br>'
  );

  // Test showToast escaping via patched renderWl
  win.renderWl(); // baseline
  assert.ok(renderWlCalled, 'renderWl called');
  S.wl.push({ t: IMG_XSS, m: 'TW' });
  win.renderWl();
  const toastEl = doc.body.children.find(el => el.id === 'wz-toast');
  assert.ok(toastEl, 'wizard toast created');
  assertEscapedHtml(toastEl.innerHTML, 'wizard_v3 showToast');
  assert.ok(toastEl.innerHTML.includes('&lt;img src=x onerror=alert(1)&gt;'), 'showToast escaped sym');
}

// 4. Test src/core/position_v2.js
function testPositionV2() {
  const doc = createStubDocument();
  const rpanel = new StubElement('div', 'rpanel');
  doc._byId['rpanel'] = rpanel;

  const lsData = {};
  const win = {
    addEventListener() {},
  };
  const S = {
    sym: IMG_XSS,
    mkt: ATTR_XSS,
    tab: 'position',
    data: { candles: [{ close: 100 }, { close: 105 }] },
    dataIdentity: { sym: IMG_XSS, mkt: ATTR_XSS, loadSeq: undefined },
    positions: {},
  };

  const sandbox = vm.createContext({
    window: win,
    location: { origin: 'http://localhost:18432' },
    document: doc,
    localStorage: {
      getItem: k => lsData[k] || null,
      setItem: (k, v) => { lsData[k] = String(v); },
    },
    S,
    console: { log() {}, warn() {}, error() {} },
    setTimeout: () => 0,
    setInterval: () => 0,
    clearTimeout: () => {},
  });

  loadAppKernel(sandbox);
  vm.runInContext(readSrc('src/core/position_v2.js'), sandbox, { filename: 'position_v2.js' });

  S.positions = {
    [IMG_XSS]: { entry: 100, shares: 1000, mkt: DQUOTE_XSS, notes: IMG_XSS, lastPrice: 105 },
    [ATTR_XSS]: { entry: 50, shares: 2000, mkt: ATTR_XSS, notes: ATTR_XSS, lastPrice: 55 },
  };

  const html = win.renderPosition();
  assertEscapedHtml(html, 'position_v2 renderPosition');
  assert.ok(html.includes('data-sym="&lt;img src=x onerror=alert(1)&gt;"'), 'data-sym escaped <img>');
  assert.ok(html.includes('data-sym="&#39; onmouseover=&#39;alert(1)"'), 'data-sym escaped single quotes');
  assert.ok(html.includes('data-mkt="&quot; onfocus=&quot;alert(1)"'), 'data-mkt escaped double quotes');

  // Test error path in renderPositionPanel()
  S.positions = {
    broken: {
      get entry() { throw new Error(IMG_XSS); },
      shares: 1000,
    },
  };
  win.renderPositionPanel();
  assertEscapedHtml(rpanel.innerHTML, 'position_v2 renderPositionPanel error');
  assert.ok(rpanel.innerHTML.includes('&lt;img src=x onerror=alert(1)&gt;'), 'render error message escaped');
}

// 5. Test wavedeck/web/js/deck.js
async function testWaveDeck() {
  const doc = createStubDocument();
  let writtenDoc = '';
  const win = {
    ST_URL: 'http://127.0.0.1:18432',
    confirm: () => true,
    open: () => ({
      document: {
        write(s) { writtenDoc += s; },
        close() {},
      },
    }),
  };

  const maliciousState = {
    updated_at: '2026-12-29',
    fsm: 'RUN',
    mode: 'paper',
    style: 50,
    lights: {
      system: IMG_XSS,
      broker_api: ATTR_XSS,
      position_sync: 'ok',
      kill_switch: 'off',
      email_monitor: IMG_XSS,
    },
    positions: {
      ai_suggested: IMG_XSS,
      txt_target: ATTR_XSS,
      strategy: DQUOTE_XSS,
      account: IMG_XSS,
    },
    ai: {
      action: 'HOLD',
      next_watch: [IMG_XSS, ATTR_XSS],
      invalidation: { side: 'below', price: IMG_XSS },
    },
    account: {
      yesterday_balance: 100000,
      equity: 101000,
      equity_change: 1000,
      broker_api: IMG_XSS,
    },
    exec: {
      last_ai_action: IMG_XSS,
      last_order_action: ATTR_XSS,
      price: DQUOTE_XSS,
      lots: IMG_XSS,
    },
    costs: {
      provider: IMG_XSS,
      session_usd: 0,
      day_usd: 0,
      month_usd: 0,
      local_calls: 1,
      cloud_calls: 0,
    },
    transport: {
      webhook: IMG_XSS,
      tunnel: ATTR_XSS,
      domain: DQUOTE_XSS,
      parse_errors: 0,
    },
  };

  const sandbox = vm.createContext({
    window: win,
    document: doc,
    navigator: { clipboard: { writeText: async () => {} } },
    console: { log() {}, warn() {}, error() {} },
    setTimeout: () => 0,
    setInterval: () => 0,
    clearTimeout: () => {},
    fetch: async (url) => {
      if (url === '/api/state') {
        return { ok: true, json: async () => ({ ok: true, state: maliciousState }) };
      }
      if (url === '/api/exec_md/latest') {
        return { ok: true, json: async () => ({ ok: true, file: IMG_XSS, markdown: `md ${IMG_XSS} ${ATTR_XSS}` }) };
      }
      return { ok: false, statusText: 'offline', json: async () => ({ ok: false }) };
    },
  });

  vm.runInContext(readSrc('wavedeck/web/js/deck.js'), sandbox, { filename: 'deck.js' });
  await new Promise(r => setTimeout(r, 30));

  for (const id of ['healthChips', 'posKv', 'aiTags', 'lights', 'acct', 'execKv', 'costKv', 'transportKv']) {
    const html = doc.getElementById(id).innerHTML;
    assert.ok(html.length > 0, `deck.js rendered #${id}`);
    assertEscapedHtml(html, `deck.js #${id}`);
  }
  assert.ok(doc.getElementById('posKv').innerHTML.includes('&lt;img src=x onerror=alert(1)&gt;'), 'deck.js posKv escaped <img>');
  assert.ok(doc.getElementById('aiTags').innerHTML.includes('&lt;img src=x onerror=alert(1)&gt;'), 'deck.js aiTags escaped <img>');
  assert.ok(doc.getElementById('transportKv').innerHTML.includes('title="&quot; onfocus=&quot;alert(1)"'), 'deck.js transportKv title escaped quotes');

  // Test btnExecMd document.write escaping
  await doc.getElementById('btnExecMd').dispatch('click');
  assert.ok(writtenDoc.length > 0, 'deck.js btnExecMd wrote popup document');
  assertEscapedHtml(writtenDoc, 'deck.js btnExecMd document.write');
  assert.ok(writtenDoc.includes('<title>&lt;img src=x onerror=alert(1)&gt;</title>'), 'deck.js exec_md title escaped');
}

(async function main() {
  testAppKernelEsc();
  await testAlertPush(true);
  await testAlertPush(false);
  await testWizard();
  testPositionV2();
  await testWaveDeck();
  console.log('PASS: wave1_xss_selftest (all 6 suites passed)');
})().catch(err => {
  console.error('FAIL:', err);
  process.exit(1);
});
