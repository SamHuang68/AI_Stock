/**
 * wave3_frontend_arch_selftest.js — Wave 3 Track D targeted frontend tests:
 * 1) AppKernel.api waiter-aware GET deduplication (no deep clone for single caller,
 *    isolated clones for concurrent callers).
 * 2) ChartRendererRegistry & RpanelTabRegistry deterministic priority ordering,
 *    idempotent override by id, and clean unregister/lookup.
 *
 * Usage: node tests/wave3_frontend_arch_selftest.js
 */
'use strict';

const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const root = path.join(__dirname, '..');
const appKernelSrc = fs.readFileSync(path.join(root, 'src/core/app_kernel_v5.js'), 'utf8');
const chartRegistrySrc = fs.readFileSync(path.join(root, 'src/core/chart_registry_v3.js'), 'utf8');

let failed = 0;

/**
 * Records a pass/fail assertion with readable output.
 * @param {boolean} cond Condition expected to be truthy.
 * @param {string} msg Human-readable check description.
 */
function ok(cond, msg) {
  if (!cond) {
    console.error('FAIL:', msg);
    failed++;
  } else {
    console.log('OK  ', msg);
  }
}

/**
 * Builds an isolated VM sandbox for testing AppKernel.api with a controlled
 * fetch stub and a JSON.stringify spy.
 * @param {!Function} fetchImpl Stubbed fetch implementation.
 * @return {!Object} Sandbox handle exposing window, stringifyCount, and resetSpy.
 */
function createAppKernelSandbox(fetchImpl) {
  let stringifyCalls = 0;
  const spiedJson = {
    parse: JSON.parse,
    stringify: function () {
      stringifyCalls += 1;
      return JSON.stringify.apply(JSON, arguments);
    },
  };
  const win = { SERVER: 'http://127.0.0.1:18432' };
  const sandbox = {
    window: win,
    location: { origin: 'http://127.0.0.1:18432' },
    fetch: fetchImpl,
    AbortController: typeof AbortController !== 'undefined' ? AbortController : undefined,
    AbortSignal: typeof AbortSignal !== 'undefined' ? AbortSignal : undefined,
    setTimeout: setTimeout,
    clearTimeout: clearTimeout,
    JSON: spiedJson,
    Object: Object,
    Error: Error,
    Number: Number,
    Math: Math,
    String: String,
    Date: Date,
    Promise: Promise,
    console: console,
  };
  vm.runInNewContext(appKernelSrc, sandbox, { filename: 'app_kernel_v5.js' });
  return {
    window: win,
    getStringifyCalls: function () { return stringifyCalls; },
    resetStringifyCalls: function () { stringifyCalls = 0; },
  };
}

/**
 * Tests AppKernel.api single-caller zero-clone fast path and concurrent
 * deduplicated caller isolation.
 * @return {!Promise<void>}
 */
async function testAppKernelApi() {
  let fetchCount = 0;
  const pendingResolvers = [];

  const env = createAppKernelSandbox(function (url) {
    fetchCount += 1;
    return new Promise(function (resolve) {
      pendingResolvers.push(function (payload) {
        resolve({
          ok: true,
          status: 200,
          headers: { get: function () { return 'trace-test-1'; } },
          json: function () { return Promise.resolve(payload); },
        });
      });
    });
  });

  const api = env.window.AppKernel.api;

  // 1. Single-caller GET must skip JSON.stringify deep clone.
  const singlePayload = { ticker: '2330', nested: { price: 950 } };
  const pSingle = api.getJson('/quote?sym=2330');
  assert.strictEqual(pendingResolvers.length, 1);
  pendingResolvers.shift()(singlePayload);
  const singleResult = await pSingle;

  ok(singleResult === singlePayload,
    'AppKernel.api single-caller GET returns parsed object directly without deep clone');
  ok(env.getStringifyCalls() === 0,
    'AppKernel.api single-caller GET makes 0 JSON.stringify calls (actual=' + env.getStringifyCalls() + ')');
  ok(fetchCount === 1, 'AppKernel.api single-caller GET invokes fetch once');

  // 2. Subsequent sequential single-caller GET also skips JSON.stringify (inflight cleaned).
  const secondPayload = { ticker: '2330', nested: { price: 955 } };
  const pSeq = api.getJson('/quote?sym=2330');
  assert.strictEqual(pendingResolvers.length, 1);
  pendingResolvers.shift()(secondPayload);
  const seqResult = await pSeq;

  ok(seqResult === secondPayload && env.getStringifyCalls() === 0 && fetchCount === 2,
    'AppKernel.api cleans inflight entry and keeps sequential single-caller GET clone-free');

  // 3. Concurrent 2-caller deduplicated GET shares 1 fetch and returns isolated clones.
  env.resetStringifyCalls();
  const sharedPayload = { ticker: '2454', nested: { val: 'orig', items: [1, 2, 3] } };
  const pA = api.getJson('/quote?sym=2454');
  const pB = api.getJson('/quote?sym=2454');

  ok(fetchCount === 3 && pendingResolvers.length === 1,
    'AppKernel.api deduplicates concurrent 2-caller GET into a single fetch');

  pendingResolvers.shift()(sharedPayload);
  const [resA, resB] = await Promise.all([pA, pB]);

  ok(resA !== resB, 'concurrent deduplicated GET returns distinct object instances');
  ok(env.getStringifyCalls() >= 2,
    'concurrent deduplicated GET clones for caller isolation (stringifyCalls=' + env.getStringifyCalls() + ')');

  resA.nested.val = 'mutated-by-caller-1';
  resA.nested.items.push(999);

  ok(resB.nested.val === 'orig' && resB.nested.items.length === 3,
    'mutating caller 1 result does NOT mutate caller 2 result');
}

/**
 * Tests ChartRendererRegistry, RpanelTabRegistry, and backward compatibility
 * of existing ChartRegistry exports.
 */
function testChartAndRpanelRegistries() {
  const win = {};
  const sandbox = {
    window: win,
    Object: Object,
    String: String,
    Number: Number,
    TypeError: TypeError,
    console: console,
  };
  vm.runInNewContext(chartRegistrySrc, sandbox, { filename: 'chart_registry_v3.js' });

  const CR = win.ChartRegistry;
  const chartReg = win.ChartRendererRegistry;
  const tabReg = win.RpanelTabRegistry;

  // Existing exports preserved.
  ok(CR && typeof CR.primaryKeyFor === 'function' && typeof CR.pickPrimarySeries === 'function' &&
    typeof CR.isHoldersChart === 'function' && typeof CR.normalize === 'function' &&
    CR.primaryKeyFor('__TW_RATES__') === 'discount' &&
    CR.primaryKeyFor('__HOLDERS_2330__') === 'major_pct',
  'ChartRegistry preserves all existing primary-key/series exports');

  ok(CR.ChartRendererRegistry === chartReg && CR.RpanelTabRegistry === tabReg,
    'ChartRendererRegistry and RpanelTabRegistry exposed on both window and ChartRegistry');

  // --- ChartRendererRegistry ---
  const order = [];
  CR.registerChartRenderer('overlay-late', function (ctx) {
    order.push('overlay-late:' + ctx.sym);
    return 'late';
  }, { priority: 20 });
  CR.registerChartRenderer('base-candles', function (ctx) {
    order.push('base-candles:' + ctx.sym);
    return 'candles';
  }, { priority: 10 });
  CR.registerChartRenderer('volume-bars', function (ctx) {
    order.push('volume-bars:' + ctx.sym);
    return 'volume';
  }, { priority: 10 });
  CR.registerChartRenderer('grid-bg', function (ctx) {
    order.push('grid-bg:' + ctx.sym);
    return 'grid';
  }, { priority: -5 });

  const run1 = CR.runChartRenderers({ sym: '2330' });
  ok(JSON.stringify(order) === JSON.stringify([
    'grid-bg:2330', 'base-candles:2330', 'volume-bars:2330', 'overlay-late:2330',
  ]), 'ChartRendererRegistry runs in deterministic priority + insertion order');
  ok(run1.length === 4 && run1[0].id === 'grid-bg' && run1[0].result === 'grid',
    'runChartRenderers returns per-renderer { id, result } entries');

  // Idempotent override by id (replaces handler and updates priority without duplicating).
  order.length = 0;
  CR.registerChartRenderer('overlay-late', function (ctx) {
    order.push('overlay-promoted:' + ctx.sym);
    return 'promoted';
  }, { priority: 0, meta: { version: 2 } });

  ok(chartReg.list().length === 4 && chartReg.get('overlay-late').meta.version === 2,
    'ChartRendererRegistry idempotent override replaces in-place without duplicates');

  CR.runChartRenderers({ sym: '2454' });
  ok(JSON.stringify(order) === JSON.stringify([
    'grid-bg:2454', 'overlay-promoted:2454', 'base-candles:2454', 'volume-bars:2454',
  ]), 'ChartRendererRegistry re-sorts deterministically after priority override');

  // Unregister & lookup.
  ok(chartReg.has('volume-bars') === true && chartReg.get('volume-bars') !== null,
    'ChartRendererRegistry lookup finds registered id');
  ok(CR.unregisterChartRenderer('volume-bars') === true &&
    CR.unregisterChartRenderer('volume-bars') === false &&
    chartReg.has('volume-bars') === false && chartReg.get('volume-bars') === null,
  'ChartRendererRegistry unregister removes entry cleanly and is idempotent');

  // --- RpanelTabRegistry ---
  CR.registerRpanelTab('flow', function (ctx) { return 'flow:' + ctx.sym; }, { priority: 30, meta: { label: '籌碼' } });
  CR.registerRpanelTab('overview', function (ctx) { return 'overview:' + ctx.sym; }, { priority: 10, meta: { label: '總覽' } });
  CR.registerRpanelTab('tech', function (ctx) { return 'tech:' + ctx.sym; }, { priority: 20, meta: { label: '技術' } });

  const tabIds = tabReg.list().map(function (t) { return t.id; });
  ok(JSON.stringify(tabIds) === JSON.stringify(['overview', 'tech', 'flow']),
    'RpanelTabRegistry lists tabs in deterministic priority order');
  ok(CR.renderRpanelTab('tech', { sym: '2330' }) === 'tech:2330',
    'renderRpanelTab invokes matching tab renderer');

  // Idempotent override by id.
  CR.registerRpanelTab('tech', function (ctx) { return 'tech-v2:' + ctx.sym; }, { priority: 5 });
  ok(tabReg.list().length === 3 &&
    tabReg.list()[0].id === 'tech' &&
    CR.renderRpanelTab('tech', { sym: '2330' }) === 'tech-v2:2330',
  'RpanelTabRegistry idempotent override updates handler and priority without duplicates');

  // Unregister & missing lookup.
  ok(tabReg.has('flow') === true && CR.unregisterRpanelTab('flow') === true &&
    tabReg.has('flow') === false && CR.renderRpanelTab('flow', { sym: '2330' }) === null &&
    CR.renderRpanelTab('nonexistent', { sym: '2330' }) === null,
  'RpanelTabRegistry unregister and unknown-tab render return null cleanly');

  // Input validation.
  let badIdThrew = false;
  let badFnThrew = false;
  try { CR.registerChartRenderer('   ', function () {}); } catch (e) { badIdThrew = e instanceof TypeError; }
  try { CR.registerRpanelTab('bad', null); } catch (e) { badFnThrew = e instanceof TypeError; }
  ok(badIdThrew && badFnThrew, 'registries reject empty id and non-function handler with TypeError');
}

(async function main() {
  try {
    await testAppKernelApi();
    testChartAndRpanelRegistries();
  } catch (err) {
    console.error('UNCAUGHT ERROR:', err);
    failed++;
  }
  if (failed) {
    console.error('\n' + failed + ' failure(s)');
    process.exit(1);
  }
  console.log('\nwave3_frontend_arch_selftest PASSED');
}());
