// 個股體檢卡（stock_health_v5）：三種閱讀深度、統計閘門、跳脫與用詞紅線。
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const root = path.resolve(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'src/ui/stock_health_v5.js'), 'utf8');
const store = {};
const sandbox = {
  window: {},
  document: { getElementById() { return null; }, createElement() { return {}; }, head: { appendChild() {} } },
  localStorage: { getItem(k) { return store[k] || null; }, setItem(k, v) { store[k] = String(v); } },
  location: { origin: 'http://127.0.0.1:18432' },
  console,
};
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(source.replace('renderInto: renderInto,', 'aiHtmlForTest: aiHtml, renderInto: renderInto,'), sandbox);
const H = sandbox.StockHealthV5;
const authTemplate = { source: 'template', sentences: [{ text: '原有規則證據仍保留。', evidenceIds: ['health.summary'] }],
  note: 'AI 呼叫失敗（HTTP 401），改用規則模板' };
const authMarkup = H.aiHtmlForTest(authTemplate);
if (!authMarkup.includes('原有規則證據仍保留') || !authMarkup.includes('HTTP 401') ||
    !authMarkup.includes('更新有效的 Anthropic 金鑰') || !authMarkup.includes('role="alert"')) {
  throw new Error('驗證失敗須保留規則內容並提供金鑰修復提示');
}
if (H.aiHtmlForTest({ ...authTemplate, recovery: '<script>不可信內容</script>' }).includes('<script>')) {
  throw new Error('金鑰修復提示必須安全跳脫');
}
if (H.aiHtmlForTest({ ...authTemplate, note: 'AI 呼叫失敗（HTTP 529），改用規則模板' }).includes('更新有效的 Anthropic 金鑰')) {
  throw new Error('供應商忙碌不可誤判為金鑰無效');
}

const qualityMarkup = H.qualityHtml({ label: '資料需留意', referenceSession: '2026-09-24',
  items: [{ label: '籌碼', status: 'missing', impact: '只影響籌碼<script>' },
    { label: '統計', status: 'stale', asOf: '2026-09-10', lagSessions: 8, generatedAt: '2026-09-27' }], notes: [] }, 'pro');
if (!qualityMarkup.includes('缺資料') || !qualityMarkup.includes('待更新') || qualityMarkup.includes('<script>')) throw new Error('品質提示或跳脫錯誤');
const maintenanceMarkup = H.maintenanceHtml({ running: false, job: {status:'failed', steps:[{label:'重算',status:'failed'}]},
  observations: {enabled:true,events:0,outcomes:0}, inventory: {symbols:100,alignedSymbols:80} });
if (!maintenanceMarkup.includes('失敗') || !maintenanceMarkup.includes('80／100') || !maintenanceMarkup.includes('0 個事件')) throw new Error('維護失敗或真實空狀態錯誤');
const forwardMarkup = H.maintenanceHtml({observations:{enabled:true,events:534,outcomes:0,
  forward:{note:'由事件次一實際交易日收盤起算',horizons:[{horizon:5,resolved:0,pending:534}]},
  lastRun:{outcomeProgress:{byHorizon:{'5':{missing_stock_sessions:2,awaiting_observed_sessions:532}},
    samples:[{symbol:'<script>',missingPriceDates:['2026-10-01']}]}}}});
if (!forwardMarkup.includes('待核對／成熟 534') || !forwardMarkup.includes('個股觀察期缺日 2') ||
    !forwardMarkup.includes('2026-10-01') || forwardMarkup.includes('<script>')) throw new Error('前瞻成熟理由必須明示且安全跳脫');
const legacyForwardMarkup = H.maintenanceHtml({observations:{enabled:true,events:1,outcomes:0}});
if (!legacyForwardMarkup.includes('尚無逐期等待原因收據') || !legacyForwardMarkup.includes('不代表零報酬')) throw new Error('舊帳本無診斷收據不能推定成功或零績效');
const diagnosed = { version:'st-forward-diagnostics/v1',enabled:true,checkedAt:'2026-10-07T18:00:00+08:00',
  benchmarkAsOf:'2026-10-07',sampleLimit:12,note:'未成熟不是零報酬；滿20筆不證明策略有效',
  traceNote:'時間僅顯示原有欄位，未留存即為缺值',horizons:[{horizon:5,requiredFollowingSessions:6,
    reasons:{ready_unrecorded:1,missing_stock_sessions:2,invalid_evidence:1}}],
  samples:[{symbol:'2330<script>',eventDate:'2026-09-29',horizon:5,status:'ready_unrecorded',
    eventFirstRecordedAt:'2026-09-29T18:31:02+08:00',inputFirstRecordedAt:null,observedFollowingSessions:6,
    requiredFollowingSessions:6,expectedSessions:['2026-09-30'],observedPriceDates:['2026-09-30'],
    eventId:'事件指紋',inputId:'輸入指紋',rulesDigest:'規則指紋',currentRules:false}] };
const diagnosedMarkup = H.maintenanceHtml({observations:{enabled:true,events:4,outcomes:0,diagnostics:diagnosed}});
if (!diagnosedMarkup.includes('到期資料齊全，尚未留存結果 1 筆') || !diagnosedMarkup.includes('事件或結果證據無效 1 筆') ||
    !diagnosedMarkup.includes('首次輸入留存：未留存') || !diagnosedMarkup.includes('事件指紋') ||
    !diagnosedMarkup.includes('2026-09-29T18:31:02+08:00') || diagnosedMarkup.includes('<script>') ||
    diagnosedMarkup.includes('需等下一次本機留存檢查')) throw new Error('即時追溯不可依賴舊留存收據或捏造時間');
const diagnosedComparison = H.comparisonHtml({enabled:true,groups:[],diagnostics:diagnosed});
if (!diagnosedComparison.includes('前瞻即時唯讀診斷') || !diagnosedComparison.includes('滿20筆不證明策略有效'))
  throw new Error('比較頁必須共用唯讀成熟診斷與真實限制');
const adjustmentMarkup = H.sensitivityHtml({status:'missing',coveredSymbols:0,totalSymbols:100,limitations:[]});
const closedMarkup = H.maintenanceHtml({job:{},observations:{enabled:true,lastRun:{asOf:'2026-09-28',reason:'官方公告休市：教師節'}},
  inventory:{calendar:{reason:'官方公告休市：教師節'},knownInactive:[{symbol:'5371',label:'股份轉換<script>',stopDate:'2026-08-24',
    localAsOf:'2026-09-03',sourceDateConflict:true,source:'https://www.tpex.org.tw/'}]}});
if (!closedMarkup.includes('教師節') || !closedMarkup.includes('未納入還原比較') || closedMarkup.includes('<script>')) throw new Error('休市與終止交易必須可見且安全跳脫');
const reconciledMarkup = H.sensitivityHtml({status:'missing',snapshotSymbols:100,reconciledSymbols:72,limitations:[]});
if (!reconciledMarkup.includes('72 檔經明示分割') || !reconciledMarkup.includes('原始行情與差異證據保留')) throw new Error('價格基準轉換必須揭露');
if (!adjustmentMarkup.includes('缺值不當成無除權息') || !adjustmentMarkup.includes('0／100')) throw new Error('缺還原資料必須明示');
const mismatchMarkup = H.sensitivityHtml({status:'missing',coveredSymbols:0,totalSymbols:1,snapshotSymbols:1,
  limitations:[],missingSymbols:['2330'],missingDetails:[{symbol:'2330',label:'原價不一致<script>',priceMismatches:[{date:'2024-03-29'}]}]});
if (!mismatchMarkup.includes('已取得來源快照 1 檔') || !mismatchMarkup.includes('2024-03-29') || mismatchMarkup.includes('<script>')) throw new Error('來源已取得但未接納的原因不可隱藏');

function ok(value, message) {
  if (!value) throw new Error('FAIL: ' + message);
  console.log('OK  ', message);
}

const light = (key, label, state, tag) => ({ key, label, state, tag, plain: label + '說明', values: {}, evidenceId: 'light.' + key });
const fixture = {
  ok: true, symbol: '2330', market: 'TW', asOf: '2026-09-25', engine: 'st-stock-signals/v1', bars: 900,
  session: { provisional: false }, dataSource: 'local-db', staleDays: 0, generatedAt: '2026-09-25T15:00:00+08:00',
  disclaimer: '不是買賣建議', evidence: { 'ind.close': {} },
  indicators: { close: 1000, chgPct: 1.2, sma5: 990, sma20: 980, sma60: 950, rsi14: 72.3, macd: 1, macdSignal: 0.5,
    macdHist: 0.5, bbUpper: 1010, bbLower: 950, atr14: 20, volVs20d: 1.1, vol5vs20: 0.9, high20: 1005, low20: 940 },
  health: {
    lights: [light('trend', '趨勢', 'bull', '上升'), light('momentum', '動能', 'caution', '過熱'),
      light('volume', '量能', 'neutral', '正常'), light('chip', '籌碼', 'bear', '法人賣'), light('risk', '風險', 'unknown', '資料不足')],
    summary: { sentence: '中期上升趨勢未變，但短線漲多過熱<script>', overall: 'mixed' },
    invalidation: { text: '收盤跌破季線 950.00（距今 -5.0%）代表中期上升趨勢轉弱' },
  },
  events: [
    { signalId: 'mom_rsi_fade', label: 'RSI 過熱回落', direction: 'bear', directionLabel: '偏空', date: '2026-09-25',
      barsAgo: 0, status: 'new', statusLabel: '今日新訊號', provisional: false, detail: 'RSI 由 74 跌回 70 以下',
      plain: '買氣過熱後開始降溫', invalidation: { text: '收盤再創近 10 日新高', level: 1012.5 }, evidenceId: 'event.mom_rsi_fade',
      stats: { minSample: 20, method: '只用當根以前資料', horizons: [
        { horizon: 5, n: 34, gate: 'ok', upRatio: 0.41, baseUpRatio: 0.52, medianRet: -0.004, medianAdverse: 0.03, edgePts: -11 },
        { horizon: 20, n: 33, gate: 'ok', upRatio: 0.48, baseUpRatio: 0.55, medianRet: 0.01, medianAdverse: 0.06, edgePts: -7 }] } },
    { signalId: 'vol_breakout_20d', label: '帶量突破 20 日高', direction: 'bull', directionLabel: '偏多', date: '2026-09-20',
      barsAgo: 3, status: 'invalidated', statusLabel: '已失效', provisional: false, detail: '突破',
      plain: '突破近一個月高點', invalidation: { text: '收盤跌回突破點之下', level: 990 }, evidenceId: 'event.vol_breakout_20d',
      stats: { minSample: 20, horizons: [{ horizon: 5, n: 7, gate: 'insufficient', upRatio: null }] } },
  ],
};

const beginner = H.cardHtml(fixture, 'beginner', { mode: 'off', channels: [], symbols: 3 });
ok(beginner.includes('中期上升趨勢未變') && !beginner.includes('<script>'), 'summary rendered and HTML-escaped');
ok(beginner.includes('什麼情況代表判斷錯了'), 'beginner card shows invalidation line');
ok(beginner.includes('RSI 過熱回落') && !beginner.includes('帶量突破 20 日高'), 'beginner hides invalidated events');
ok(beginner.includes('上漲 41%') && beginner.includes('本檔全期間 52%'), 'gated stats show ratio with base rate');
ok(!beginner.includes('報酬中位數'), 'beginner keeps stats to one line');
ok(!beginner.includes('SMA5 / 20 / 60'), 'beginner has no indicator table');

const advanced = H.cardHtml(fixture, 'advanced', null);
ok(advanced.includes('帶量突破 20 日高') && advanced.includes('不顯示比例'), 'advanced shows invalidated event and n<20 gate text');
ok(advanced.includes('報酬中位數'), 'advanced shows median and adverse move');

const pro = H.cardHtml(fixture, 'pro', null);
ok(pro.includes('SMA5 / 20 / 60') && pro.includes('方法：'), 'pro shows indicators and stats method');
ok(pro.includes('專業檢視：事件、分布與證據') && pro.includes('原始證據表') && !advanced.includes('原始證據表'), '專業模式具有進階模式沒有的證據檢視');
ok(pro.includes('aria-pressed="true"') && pro.includes('觸發前後數值'), '閱讀深度按鈕具有選取語意且表格可捲動');
fixture.events[0].stats.horizons[0].distribution = { p10: -.03, p50: -.004, p90: .06, worst: -.08 };
ok(H.cardHtml(fixture, 'pro').includes('第 10／50／90 百分位'), '專業模式呈現後端分布');
fixture.events[0].stats.horizons[0].gate = 'insufficient';
ok(!H.cardHtml(fixture, 'pro').includes('第 10／50／90 百分位'), '不足樣本即使有數值也不得顯示分布');
fixture.events[0].stats.horizons[0].gate = 'ok';

for (const html of [beginner, advanced, pro]) {
  ok(!/買進|賣出|保證獲利/.test(html), 'no buy/sell directives in rendered card');
}

const failed = H.cardHtml({ ok: false, symbol: '1234', message: '日線不足 70 根' }, 'beginner', null);
ok(failed.includes('日線不足 70 根'), 'fail-closed message surfaces');

const board = H.boardHtml({ items: [
  { ok: true, symbol: '2330', market: 'TW', close: 1000, chgPct: 1.2, lights: fixture.health.lights,
    summary: fixture.health.summary, events: [{ label: 'RSI 過熱回落', direction: 'bear', barsAgo: 0, provisional: true }] },
  { ok: false, symbol: '1234', market: 'TW', message: '尚無資料' }] });
ok(board.includes('data-code="2330"') && board.includes('RSI 過熱回落（暫定）'), 'board lists today events with provisional flag');
ok(board.includes('尚無資料'), 'board keeps failed rows visible');

const noiseEv = { stats: { minSample: 20, horizons: [{ horizon: 5, n: 60, gate: 'ok', upRatio: 0.55, baseUpRatio: 0.52,
  ci95Pts: 12.6, edgePts: 3, edgeVerdict: 'noise' }] } };
ok(/誤差範圍內/.test(H.statsLine(noiseEv, 'beginner')) && /±12.6/.test(H.statsLine(noiseEv, 'beginner')),
  'stats line tells beginners when the edge is within noise');
ok(/尚未計算/.test(H.scoreboardHtml({ available: false })), 'scoreboard explains missing pooled stats');
const sb = H.scoreboardHtml({ available: true, symbols: 1800, minSample: 100, minSymbols: 5, window: { from: '2021-01-04', to: '2026-09-25' },
  generatedAt: '2026-09-25T15:00:00+08:00', method: '逐檔同規則', caveats: ['存活者偏差'],
  scoreboard: [{ label: '帶量突破 20 日高', familyLabel: '量價', directionLabel: '偏多', horizons: [
    { horizon: 5, n: 4200, symbols: 900, gate: 'ok', upRatio: 0.58, baseUpRatio: 0.51, ci95Pts: 1.5, edgePts: 7, edgeVerdict: 'above',
      stability: { olderUpRatio: 0.6, recentUpRatio: 0.56 } },
    { horizon: 20, n: 4100, gate: 'insufficient' }] }] });
ok(sb.includes('高於基準') && sb.includes('60% → 56%') && sb.includes('存活者偏差'), 'scoreboard shows verdict, stability and caveats');

const described = { stats: { minSample: 20, horizons: [{ horizon: 5, n: 60, gate: 'ok', upRatio: 0.9,
  baseUpRatio: 0.5, ci95Pts: 8.2, edgePts: 40, edgeVerdict: 'descriptive' }] } };
ok(H.statsLine(described, 'beginner').includes('尚未驗證優勢'), '描述差距不冒稱統計優勢');
const researched = H.scoreboardHtml({ available: true, symbols: 20, scoreboard: [{
  label: '測試訊號', familyLabel: '量價', directionLabel: '偏多', horizons: [{ horizon: 5, n: 100, gate: 'ok',
    upRatio: .6, baseUpRatio: .5, edgePts: 10, edgeVerdict: 'descriptive' }],
  research: { horizons: [{ horizon: 5, all: { n: 100, quarters: 10, meanDeltaRet: .9, blockMeanDeltaRet: .01, deltaRetCI95: [-.01, .02] } }] }
}], research: { selection: { reason: '沒有候選 <script>' } } });
ok(researched.includes('100 次／10 季') && researched.includes('季度差距區間'), '研究顯示有效時間區塊及差距區間');
ok(researched.includes('季度等權差距 1.00%') && !researched.includes('90.00%'), '區間與平均使用相同季度權重');
ok(researched.includes('沒有候選 &lt;script&gt;') && researched.includes('未校正多重比較'), '空候選與探索限制保持可見並跳脫文字');

H.setMode('pro');
ok(H.getMode() === 'pro', 'mode persists');

const maint = H.maintenanceHtml({ schedule: { enabled: false }, observations: { enabled: true,
  lastRun: { priceInputs: 3, chipChannelsComplete: 4, chipChannelsExpected: 6, missingPriceSymbols: ['2317'], missingChipInputs: [] } } });
ok(maint.includes('持續授權盤後自動更新') && !maint.includes('id="sh5-schedule-enable" checked'), '每日外部更新預設未勾選');
ok(maint.includes('首次價量輸入 3') && maint.includes('4／6') && maint.includes('2317'), '價量與籌碼缺漏分開呈現');
ok(H.maintenanceHtml({ schedule: { enabled: true } }).includes('id="sh5-schedule-enable" checked'), '已授權的排程狀態可核對並停用');
const partialView = H.sensitivityHtml({ status: 'available', coveredSymbols: 1054, totalSymbols: 1083, signals: [],
  partial: { status: 'available', coveredSymbols: 26, totalSymbols: 26, windowCount: 38, coveredBars: 27000, signals: [] } });
ok(partialView.includes('完整覆蓋 1054／1083') && partialView.includes('部分歷史區段：38 段、27000 根日線（26／26'), '部分歷史與完整股票覆蓋分開呈現');

const reportView = H.evidenceReportHtml({ total: 21, nextBefore: 2, lastCheckedAt: '2026-09-29T20:40:00+08:00', latest: {
  execution: 'completed', sessionDate: '2026-09-29', metrics: { researchThrough: '2026-09-29' },
  constraints: [{ label: '研究優勢', state: 'unproven', summary: 'no_candidate <script>', next: '繼續觀察' }],
  checks: [{ label: '來源', state: 'waiting', detail: '<img src=x>' }],
  observations: { horizons: [{ horizon: 5, mature: 1, waiting: 4, due: 2 }] }
}, history: [{ sessionDate: '2026-09-29', checkedAt: '20:40', execution: 'completed', changes: [{ label: '事件數', before: 1, after: 3 }] }] });
ok(reportView.includes('尚未驗證優勢') && reportView.includes('no_candidate &lt;script&gt;'), '檢查完成不等於投資證據達標，來源文字跳脫');
ok(reportView.includes('期數尚不足或證據待核對 4') && reportView.includes('仍待結算 2'), '期數不足或待核對與到期未結算分開呈現');
ok(reportView.includes('data-before="2"') && reportView.includes('1 → 3') && reportView.includes('&lt;img src=x&gt;'), '完整歷史分頁、變化與跳脫文字可見');
ok(H.evidenceReportHtml({}).includes('尚無驗證報告'), '沒有報告不冒稱完成');
ok(H.evidenceReportHtml({ latest: { execution: 'failed' } }).includes('最近檢查失敗'), '程序失敗明確保留');
ok(H.evidenceReportHtml({ history: [{ execution: 'failed', checks: [{ detail: '舊報告特定失敗原因 <script>' }] }] })
  .includes('舊報告特定失敗原因 &lt;script&gt;'), '新報告完成後仍可回查舊失敗的完整原因');
// 以公開渲染所用的真實事件綁定驗證：穩定輪詢不可重建閱讀中的 DOM。
const review = H.eventReviewHtml([{ ...fixture, lights: fixture.health.lights, eventReview: fixture.events,
  dataQuality: { status: 'attention', label: '籌碼日期待確認', items: [{ label: '籌碼', status: 'stale', asOf: '2026-09-24' }] } }]);
ok(review.includes('已失效') && review.includes('收盤跌回突破點之下') && review.includes('2026-09-24'), '事件清單保留失效條件、資料不足及證據日期');
ok(review.includes('data-review-etf="2330"') && review.includes('data-review-open="2330"'), '事件可開啟既有體檢與 ETF 明細');
const usNotApplicable = { ...fixture, symbol: 'NVDA', market: 'US', lights: [light('chip', '籌碼', 'unknown', '不適用')],
  eventReview: [], dataQuality: {status:'aligned',label:'與已知交易日對齊',items:[]} };
const notApplicableReview = H.eventReviewHtml([usNotApplicable]);
ok(notApplicableReview.includes('資料不足 · 0 筆') && notApplicableReview.includes('不適用項目 · 1 筆') &&
  notApplicableReview.includes('美股不適用臺灣三大法人') && notApplicableReview.includes('data-review-open="NVDA"'), '不適用項目完整保留，與可重試缺漏分開');
const usStaleReview = H.eventReviewHtml([{ ...usNotApplicable, dataQuality: {status:'attention',label:'日線待更新',items:[]} }]);
ok(usStaleReview.includes('資料不足 · 1 筆') && usStaleReview.includes('不適用項目 · 1 筆'), '美股若同時有日線缺漏，仍保留重試項目');
const twMissingReview = H.eventReviewHtml([{ ...usNotApplicable, symbol:'2330',market:'TW',lights:[light('chip','籌碼','unknown','無資料')] }]);
ok(twMissingReview.includes('資料不足 · 1 筆') && twMissingReview.includes('籌碼：無資料') && twMissingReview.includes('不適用項目 · 0 筆'), '台股籌碼缺漏仍須提示並可重試');
const movingLevel = H.eventReviewHtml([{ ...fixture, lights: fixture.health.lights, close: 105,
  eventReview: [{ label: '季線事件', status: 'invalidated', date: '2026-09-01', statusDate: '2026-09-30',
    invalidation: { text: '跌回當日季線', level: 100 } }] }]);
ok(movingLevel.includes('成立日參考值 100.00（2026-09-01）') && !movingLevel.includes('收盤相對門檻'), '成立日均線參考值不誤當目前失效距離');
const forwardRow = { n: 19, gate: 'insufficient', medianRet: .9988, medianAdverse: -.9911, costScenarios: [] };
const compare = H.comparisonHtml({ minSample: 20, historicalVerified: false, groups: [{ currentRules: true, rulesDigest: 'test', signals: [
  { label: '測試事件<script>', horizons: [{ horizon: 5, observed: 22, mature: 19, waiting: 2, unverified: 1,
    forward: forwardRow, historical: { n: 30, gate: 'unverified_version' }, reference: { ...forwardRow, missing: 5 } }] }] }], limitations: ['測試限制'] });
ok(compare.includes('待成熟／核對 2') && compare.includes('未核實 1') && compare.includes('版本未核實') && compare.includes('&lt;script&gt;'), '前瞻區分待核對、未核實及版本限制，來源文字跳脫');
ok(!compare.includes('99.88%') && !compare.includes('-99.11%'), '未滿 20 筆的前瞻比例與幅度不顯示');

async function researchErrorsStayWithTheirCard() {
  const flush = () => new Promise(resolve => setImmediate(resolve));
  function harness(fallbackStatus) {
    const requests = [];
    let current, timers = 0;
    const scope = { ...sandbox, setTimeout() { timers++; }, clearTimeout() {} };
    if (fallbackStatus) scope.fetch = async () => ({ ok:false, status:fallbackStatus });
    else scope.AppKernel = { api: { getJson(path, options) {
      return new Promise((resolve, reject) => requests.push({path, options, resolve, reject}));
    } } };
    scope.window = scope;
    vm.createContext(scope);
    vm.runInContext(source.replace('renderInto: renderInto,', 'bindCardForTest: bindCard, renderInto: renderInto,'), scope);
    const el = { querySelector(key) { return key === '#sh5-research' ? current.box : key === '#sh5-research-body' ? current.body : null; },
      querySelectorAll() { return []; } };
    function mount() {
      const buttons = {};
      const body = { writes:0, markup:'尚未讀取', querySelector(key) { return buttons[key] || (buttons[key] = {}); },
        set innerHTML(value) { this.writes++; this.markup = value; } };
      const box = { isConnected:true, open:true,
        querySelector(key) { return key === '#sh5-research-body' ? body : null; },
        addEventListener(type, fn) { this.toggle = fn; } };
      current = {body, box, buttons};
      scope.StockHealthV5.bindCardForTest(el, {});
      return current;
    }
    return {mount, requests, timerCount:() => timers};
  }

  const swapped = harness(), a = swapped.mount();
  a.box.toggle();
  a.box.isConnected = false;
  const b = swapped.mount(); b.box.toggle();
  swapped.requests[1].resolve({}); await flush();
  const currentMarkup = b.body.markup, currentWrites = b.body.writes;
  swapped.requests[0].reject(Object.assign(new Error('舊卡片的請求已中止'), {name:'AbortError'})); await flush();
  ok(a.body.writes === 0 && b.body.writes === currentWrites && b.body.markup === currentMarkup,
    '卡片 A 已移除時，A 的遲到錯誤不得覆寫已成功顯示的卡片 B');

  const closed = harness(), collapsed = closed.mount();
  collapsed.box.toggle(); collapsed.box.open = false;
  closed.requests[0].reject(new Error('收合後的遲到錯誤')); await flush();
  ok(collapsed.body.writes === 0, '研究區收合後不寫入遲到錯誤');

  const cases = [
    {error:Object.assign(new Error('HTTP 401'), {status:401}), permission:true, text:'HTTP 401'},
    {error:Object.assign(new Error('HTTP 403'), {status:403}), permission:true, text:'HTTP 403'},
    {error:Object.assign(new Error('signal is aborted without reason'), {name:'AbortError'}), text:'讀取逾時或已中止'},
    {error:Object.assign(new Error('HTTP 500 <script>'), {status:500}), text:'HTTP 500 &lt;script&gt;'},
    {error:new TypeError('網路連線失敗'), text:'網路連線失敗'},
    {error:new Error(), text:'連線錯誤'}
  ];
  for (const value of cases) {
    const state = harness(), card = state.mount();
    card.box.toggle(); state.requests[0].reject(value.error); await flush();
    ok(card.body.markup.includes('研究維護狀態無法讀取') && card.body.markup.includes(value.text) && !card.body.markup.includes('<script>') &&
      card.body.markup.includes('需擁有者權限') === !!value.permission &&
      typeof card.buttons['#sh5-research-retry'].onclick === 'function',
      '目前研究卡片正確分類並保留重試：' + (value.error.message || '空白錯誤'));
    ok(state.requests.length === 1 && state.timerCount() === 0 && state.requests[0].options.timeoutMs === 45000,
      '錯誤不自動重試且維持原請求期限：' + (value.error.message || '空白錯誤'));
    const retry = card.buttons['#sh5-research-retry'].onclick({type:'click'});
    state.requests[1].resolve({}); await retry;
    ok(state.requests.length === 2 && card.body.markup.includes('尚未執行') && !card.body.markup.includes('sh5-research-retry'),
      '使用者明確重試成功後替換錯誤內容：' + (value.error.message || '空白錯誤'));
  }
  for (const status of [401, 403]) {
    const fallback = harness(status), card = fallback.mount();
    card.box.toggle(); await flush();
    ok(card.body.markup.includes('需擁有者權限') && card.body.markup.includes('HTTP ' + status),
      '未載入 AppKernel 時仍保留 HTTP 權限狀態：' + status);
  }
}

// 對照讀取失敗時，只有 401／403 才說是權限問題；逾時要讓使用者看得出是逾時。
async function comparisonErrorsSayWhatHappened() {
  const flush = () => new Promise(resolve => setImmediate(resolve));
  for (const value of [
    {error:Object.assign(new Error('HTTP 403'), {status:403}), text:'對照讀取失敗（需擁有者權限）：HTTP 403'},
    {error:Object.assign(new Error('讀取逾時，請重試'), {name:'TimeoutError'}), text:'對照讀取失敗：讀取逾時，請重試'},
    {error:Object.assign(new Error('aborted'), {name:'AbortError'}), text:'對照讀取失敗（讀取逾時或已中止）：aborted'},
    {error:Object.assign(new Error('HTTP 500'), {status:500}), text:'對照讀取失敗：HTTP 500'}
  ]) {
    const children = [];
    const host = { appendChild(node) { children.push(node); },
      querySelector(key) { return children.find(node => key.includes(node.key)) || null; } };
    const scope = { ...sandbox, AppKernel: { api: { getJson: () => Promise.reject(value.error) } },
      document: { ...sandbox.document, createElement: () => ({ setAttribute(key) { this.key = key; } }) } };
    scope.window = scope;
    vm.createContext(scope);
    vm.runInContext(source.replace('renderInto: renderInto,', 'bindCardForTest: bindCard, renderInto: renderInto,'), scope);
    const box = { isConnected:true, open:true, querySelector: () => host, addEventListener(type, fn) { this.toggle = fn; } };
    scope.StockHealthV5.bindCardForTest({ querySelector: key => key === '#sh5-comparison' ? box : null, querySelectorAll: () => [] }, {});
    box.toggle(); await flush();
    ok(children[0].textContent === value.text && typeof children[1].onclick === 'function' && children[1].disabled === false,
      '對照錯誤分類正確並保留重試：' + value.text);
  }
}

(async function pollingKeepsReadingState() {
  let poll, toggle, writes = 0;
  let status = { evidenceReports: { running: true }, observations:{diagnostics:diagnosed}, sourceRevisions: {count:1790, symbols:13},
    sourceReviews: { verifiedAt:'2026-10-01', scope:'只核對本輪差異，完整歷史仍保留',
      findings:[{label:'緯穎舊基準<script>', detail:'仍排除不相容列', source:'https://www.twse.com.tw/'}] } };
  const buttons = {};
  const body = { querySelector(key) { return buttons[key] || (buttons[key] = {}); },
    set innerHTML(value) { writes++; this.markup = value; this.readingState = null; } };
  const box = { isConnected: true, open: true, addEventListener(type, fn) { toggle = fn; } };
  const el = { querySelector(key) { return key === '#sh5-research' ? box : key === '#sh5-research-body' ? body : null; },
    querySelectorAll() { return []; } };
  const scope = { ...sandbox, AppKernel: { api: { getJson: async () => status } },
    setTimeout(fn) { poll = fn; }, clearTimeout() {} };
  scope.window = scope;
  vm.createContext(scope);
  vm.runInContext(source.replace('renderInto: renderInto,', 'bindCardForTest: bindCard, renderInto: renderInto,'), scope);
  scope.StockHealthV5.bindCardForTest(el, {});
  toggle();
  await new Promise(resolve => setImmediate(resolve));
  ok(writes === 1, '首次研究狀態正常渲染');
  ok(body.markup.includes('來源修訂 1790 筆') && body.markup.includes('仍排除不相容列') &&
    body.markup.includes('只核對本輪差異') && body.markup.includes('&lt;script&gt;'), '來源核對另列範圍與限制，保留全部修訂警示及文字跳脫');
  body.readingState = '展開歷史第二頁並保留鍵盤焦點';
  status.observations.diagnostics = {...diagnosed, checkedAt:'2026-10-07T18:00:03+08:00'};
  await poll();
  ok(writes === 1 && body.readingState, '相同輪詢不重建閱讀中的報告與分頁');
  status = { evidenceReports: { running: false, total: 2 } };
  await poll();
  ok(writes === 2 && body.markup.includes('共2份'), '完成後的新報告仍會即時呈現');
  await buttons['#sh5-research-status'].onclick({ type: 'click' });
  ok(writes === 3, '使用者明確更新狀態仍會重新渲染');
  await researchErrorsStayWithTheirCard();
  await comparisonErrorsSayWhatHappened();
  console.log('\nstock_health_v5_selftest PASSED');
})().catch(error => { console.error(error); process.exitCode = 1; });
