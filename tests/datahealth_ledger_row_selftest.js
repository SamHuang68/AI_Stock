// 源健檢面板：前瞻留存停擺要在燈號與背景任務列看得到；沒有這一列時維持原樣。
'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const code = fs.readFileSync(path.join(__dirname, '..', 'src/alert/datahealth_v3.js'), 'utf8');

async function load(payload, overview) {
  const nodes = {};
  const make = () => ({ style: {}, appendChild() {} });
  nodes['pro-tools'] = make();
  nodes['dh-pill'] = make();
  nodes['dh-panel'] = make();
  if (overview) nodes['pl-ledger-alert'] = overview;
  const document = { getElementById: id => nodes[id] || null, createElement: make, addEventListener() {} };
  const window = {};
  vm.runInNewContext(code, { window, document, setTimeout() {}, setInterval() {},
    fetch: () => Promise.resolve({ json: () => Promise.resolve(payload) }) });
  await new Promise(resolve => setImmediate(resolve));
  return { pill: nodes['dh-pill'].style.background, html: nodes['dh-panel'].innerHTML, window, nodes };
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

  // 總覽頁橫幅：停擺時不必打開選單就看得到完整說明，恢復後收起。
  const note = '留存停擺：最近兩個交易日都是 0 檔。' + '說明'.repeat(80);
  const banner = { hidden: true, textContent: '' };
  await load({ sources: { yahoo: ok }, jobs: { stock_ledger: { ...stalled, note } } }, banner);
  assert.strictEqual(banner.hidden, false);
  assert.ok(banner.textContent.includes('前瞻每日留存') && banner.textContent.includes('停擺'));
  assert.ok(banner.textContent.includes(note), '橫幅不截斷說明');
  await load({ sources: { yahoo: ok }, jobs: { stock_ledger: { phase: '正常', alert: false, note: 'x' } } }, banner);
  assert.strictEqual(banner.hidden, true);
  assert.strictEqual(banner.textContent, '');
  await load({ sources: { yahoo: ok }, jobs: { error: 'x' } }, banner);
  assert.strictEqual(banner.hidden, true);

  // 總覽頁比第一次輪詢晚建立：建立後立即補上，不等下一輪。
  const late = await load({ sources: { yahoo: ok }, jobs: { stock_ledger: stalled } });
  late.nodes['pl-ledger-alert'] = { hidden: true, textContent: '' };
  late.window.paintLedgerAlert();
  assert.strictEqual(late.nodes['pl-ledger-alert'].hidden, false);
  const pulse = fs.readFileSync(path.join(__dirname, '..', 'src/ui/pulse_v5.js'), 'utf8');
  assert.ok(/id="pl-ledger-alert" role="alert" hidden/.test(pulse));
  assert.ok(/window\.paintLedgerAlert\(\)/.test(pulse));
  console.log('datahealth ledger row selftest: ok');
})().catch(error => { console.error(error); process.exit(1); });
