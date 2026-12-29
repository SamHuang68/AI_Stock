// ============================================================
// chart_registry_v3.js — 與 server/chart_registry.py 對齊（H0）
// 格上報價／主序列選擇：绝不可 fallback 到右軸指數
// ============================================================
(function () {
  'use strict';

  const CHART_PRIMARY_KEYS = {
    '__TW_RATES__': 'discount',
    '__TW_MARGIN_MIX__': 'yoy',
    '__TW_MARGIN_CYCLE__': 'margin_ratio',
    '__US_RATES_CREDIT__': 'fedfunds',
    '__US_CPI_FIN__': 'us_cpi_yoy',
    '__MARGIN_RATIO__': 'margin_ratio',
  };
  const HOLDERS_PRIMARY_KEY = 'major_pct';
  const MACRO_TRACK_IDS = [
    '__TW_RATES__', '__TW_MARGIN_MIX__', '__TW_MARGIN_CYCLE__',
    '__US_RATES_CREDIT__', '__US_CPI_FIN__',
  ];

  function normalize(id) {
    return String(id || '').trim().toUpperCase();
  }

  function isHoldersChart(id) {
    const c = normalize(id);
    return c.indexOf('__HOLDERS_') === 0 && c.slice(-2) === '__';
  }

  function primaryKeyFor(chartId) {
    const cid = normalize(chartId);
    if (Object.prototype.hasOwnProperty.call(CHART_PRIMARY_KEYS, cid)) {
      return CHART_PRIMARY_KEYS[cid];
    }
    if (isHoldersChart(cid)) return HOLDERS_PRIMARY_KEY;
    return null;
  }

  function pickPrimarySeries(series, chartId) {
    const list = series || [];
    const want = primaryKeyFor(chartId);
    if (want) {
      const hit = list.find(s => s && s.key === want && s.points && s.points.length);
      if (hit) return hit;
    }
    return list.find(s => s && s.scale === 'left' && s.points && s.points.length) || null;
  }

  /**
   * Creates a lightweight, deterministic priority-ordered registry with
   * idempotent re-registration by entry id.
   * @param {string} kind Registry label for diagnostic errors.
   * @return {!Object} Registry instance with register/unregister/get/has/list/clear.
   */
  function createOrderedRegistry(kind) {
    const entries = Object.create(null);
    let seqCounter = 0;

    /**
     * Normalizes and validates a registry entry id.
     * @param {string} id Raw entry identifier.
     * @return {string} Trimmed identifier.
     */
    function normalizeEntryId(id) {
      const clean = String(id == null ? '' : id).trim();
      if (!clean) {
        throw new TypeError(kind + ': id must be a non-empty string');
      }
      return clean;
    }

    /**
     * Registers or idempotently overrides a handler by id.
     * Lower priority numbers execute earlier; equal priorities preserve
     * initial registration order.
     * @param {string} id Unique entry identifier.
     * @param {!Function} fn Handler function.
     * @param {?Object=} opts Optional configuration ({ priority, meta }).
     * @return {!Object} Snapshot of the registered entry.
     */
    function register(id, fn, opts) {
      const key = normalizeEntryId(id);
      if (typeof fn !== 'function') {
        throw new TypeError(kind + ': handler for "' + key + '" must be a function');
      }
      const config = opts || {};
      const rawPriority = config.priority;
      const priority = rawPriority != null && Number.isFinite(Number(rawPriority))
        ? Number(rawPriority)
        : 0;
      const existing = entries[key];
      const seq = existing ? existing.seq : ++seqCounter;
      const record = {
        id: key,
        fn: fn,
        priority: priority,
        meta: config.meta ? Object.assign({}, config.meta) : {},
        seq: seq,
      };
      entries[key] = record;
      return {
        id: record.id,
        fn: record.fn,
        priority: record.priority,
        meta: Object.assign({}, record.meta),
      };
    }

    /**
     * Unregisters an entry by id.
     * @param {string} id Entry identifier.
     * @return {boolean} True when an existing entry was removed.
     */
    function unregister(id) {
      const clean = String(id == null ? '' : id).trim();
      if (!clean || !Object.prototype.hasOwnProperty.call(entries, clean)) {
        return false;
      }
      delete entries[clean];
      return true;
    }

    /**
     * Looks up a registered entry by id.
     * @param {string} id Entry identifier.
     * @return {?Object} Entry snapshot or null when not registered.
     */
    function get(id) {
      const clean = String(id == null ? '' : id).trim();
      if (!clean || !Object.prototype.hasOwnProperty.call(entries, clean)) {
        return null;
      }
      const record = entries[clean];
      return {
        id: record.id,
        fn: record.fn,
        priority: record.priority,
        meta: Object.assign({}, record.meta),
      };
    }

    /**
     * Checks whether an id is currently registered.
     * @param {string} id Entry identifier.
     * @return {boolean} True when registered.
     */
    function has(id) {
      const clean = String(id == null ? '' : id).trim();
      return !!clean && Object.prototype.hasOwnProperty.call(entries, clean);
    }

    /**
     * Lists all registered entries in deterministic priority order.
     * @return {!Array<!Object>} Sorted array of entry snapshots.
     */
    function list() {
      return Object.keys(entries)
        .map(k => entries[k])
        .sort((a, b) => (a.priority - b.priority) || (a.seq - b.seq))
        .map(record => ({
          id: record.id,
          fn: record.fn,
          priority: record.priority,
          meta: Object.assign({}, record.meta),
        }));
    }

    /**
     * Clears all registered entries and resets sequence numbering.
     */
    function clear() {
      Object.keys(entries).forEach(k => { delete entries[k]; });
      seqCounter = 0;
    }

    return { register, unregister, get, has, list, clear };
  }

  const chartRendererCore = createOrderedRegistry('ChartRendererRegistry');
  const rpanelTabCore = createOrderedRegistry('RpanelTabRegistry');

  /**
   * Registers or overrides a chart renderer plugin by id.
   * @param {string} id Unique renderer identifier.
   * @param {!Function} fn Renderer callback receiving render context.
   * @param {?Object=} opts Optional configuration ({ priority, meta }).
   * @return {!Object} Registered entry snapshot.
   */
  function registerChartRenderer(id, fn, opts) {
    return chartRendererCore.register(id, fn, opts);
  }

  /**
   * Unregisters a chart renderer plugin by id.
   * @param {string} id Renderer identifier.
   * @return {boolean} True if removed.
   */
  function unregisterChartRenderer(id) {
    return chartRendererCore.unregister(id);
  }

  /**
   * Executes all registered chart renderers in deterministic priority order.
   * @param {*=} ctx Render context passed to each renderer.
   * @return {!Array<{id: string, result: *}>} Per-renderer execution results.
   */
  function runChartRenderers(ctx) {
    return chartRendererCore.list().map(entry => ({
      id: entry.id,
      result: entry.fn(ctx),
    }));
  }

  /**
   * Registers or overrides a right-panel tab renderer by id.
   * @param {string} id Unique tab identifier.
   * @param {!Function} fn Tab renderer callback receiving tab context.
   * @param {?Object=} opts Optional configuration ({ priority, meta }).
   * @return {!Object} Registered entry snapshot.
   */
  function registerRpanelTab(id, fn, opts) {
    return rpanelTabCore.register(id, fn, opts);
  }

  /**
   * Unregisters a right-panel tab renderer by id.
   * @param {string} id Tab identifier.
   * @return {boolean} True if removed.
   */
  function unregisterRpanelTab(id) {
    return rpanelTabCore.unregister(id);
  }

  /**
   * Renders a registered right-panel tab by id.
   * @param {string} id Tab identifier.
   * @param {*=} ctx Context passed to the tab renderer.
   * @return {*} Renderer return value, or null when the tab id is not registered.
   */
  function renderRpanelTab(id, ctx) {
    const entry = rpanelTabCore.get(id);
    if (!entry) return null;
    return entry.fn(ctx);
  }

  const ChartRendererRegistry = Object.freeze({
    register: registerChartRenderer,
    unregister: unregisterChartRenderer,
    get: chartRendererCore.get,
    has: chartRendererCore.has,
    list: chartRendererCore.list,
    clear: chartRendererCore.clear,
    run: runChartRenderers,
  });

  const RpanelTabRegistry = Object.freeze({
    register: registerRpanelTab,
    unregister: unregisterRpanelTab,
    get: rpanelTabCore.get,
    has: rpanelTabCore.has,
    list: rpanelTabCore.list,
    clear: rpanelTabCore.clear,
    render: renderRpanelTab,
  });

  window.ChartRendererRegistry = ChartRendererRegistry;
  window.RpanelTabRegistry = RpanelTabRegistry;

  window.ChartRegistry = {
    CHART_PRIMARY_KEYS,
    HOLDERS_PRIMARY_KEY,
    MACRO_TRACK_IDS,
    primaryKeyFor,
    pickPrimarySeries,
    isHoldersChart,
    normalize,
    ChartRendererRegistry,
    RpanelTabRegistry,
    registerChartRenderer,
    unregisterChartRenderer,
    runChartRenderers,
    registerRpanelTab,
    unregisterRpanelTab,
    renderRpanelTab,
  };
})();
