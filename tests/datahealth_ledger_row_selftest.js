// 源健檢面板：前瞻留存停擺要在燈號與背景任務列看得到；沒有這一列時維持原樣。
'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const code = fs.readFileSync(path.join(__dirname, '..', 'src/alert/datahealth_v3.js'), 'utf8');

async function load(payload) {
  const nodes = {};
  const make = () => ({ style: {}, appendChild() {} });
  nodes['pro-tools'] = make();
  nodes['dh-pill'] = make();
  nodes['dh-panel'] = make();
  const document = { getElementById: id => nodes[id] || null, createElement: make, addEventListener() {} };
  vm.runInNewContext(code, { window: {}, document, setTimeout() {}, setInterval() {},
    fetch: () => Promise.resolve({ json: () => Promise.resolve(payload) }) });
  await new Promise(resolve => setImmediate(resolve));
  return { pill: nodes['dh-pill'].style.background, html: nodes['dh-panel'].innerHTML };
}

(async () => {
  const ok = { healthy: true, okRate: 100, lastOkAgo: 5 };
  const stalled = { running: false, phase: '停擺', alert: true, note: '留存<停擺>' };
  const plain = await load({ sources: { yahoo: ok }, jobs: {} });
  assert.strictEqual(plain.pill, '#2ecc71');

  const alerting = await load({ sources: { yahoo: ok }, jobs: { stock_ledger: stalled } });
  assert.strictEqual(alerting.pill, '#f1c40f');
  assert.ok(alerting.html.includes('前瞻每日留存'));
  assert.ok(/color:#e74c3c">停擺/.test(alerting.html));
  assert.ok(alerting.html.includes('留存&lt;停擺>'));

  const red = await load({ sources: { yahoo: { breakerOpen: true } }, jobs: { stock_ledger: stalled } });
  assert.strictEqual(red.pill, '#e74c3c');

  const normal = await load({ sources: { yahoo: ok }, jobs: { stock_ledger: { running: false, phase: '正常', alert: false } } });
  assert.strictEqual(normal.pill, '#2ecc71');
  assert.ok(/color:#999">正常/.test(normal.html));
  console.log('datahealth ledger row selftest: ok');
})().catch(error => { console.error(error); process.exit(1); });
