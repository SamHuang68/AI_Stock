/* Stock Terminal application boundary: API deadlines, request de-duplication and panel lifecycle. */
(function () {
  'use strict';
  var inflight = Object.create(null);
  var panels = Object.create(null);
  var activePanel = null;

  function base() { return window.SERVER || location.origin || 'http://localhost:18432'; }
  function traceId() {
    if (window.crypto && typeof window.crypto.randomUUID === 'function') {
      return window.crypto.randomUUID().replace(/-/g, '').slice(0, 20);
    }
    return 'st' + Date.now().toString(36) + Math.random().toString(36).slice(2, 9);
  }
  /**
   * Clones a Fetch Response when the runtime supports Response.prototype.clone.
   * @param {!Response} response Raw fetch response.
   * @return {!Response} Cloned response or original when clone is unavailable.
   */
  function copyResponse(response) {
    return typeof response.clone === 'function' ? response.clone() : response;
  }

  /**
   * Returns either the original parsed result (single waiter) or an isolated
   * copy (multiple concurrent deduplicated waiters) to avoid redundant deep
   * cloning on the common single-caller path.
   * @param {*} value Resolved JSON payload or Response object.
   * @param {boolean} readJson Whether the request parsed JSON.
   * @param {number} waiters Number of callers sharing the in-flight request.
   * @return {*} Original value or isolated clone.
   */
  function isolateResult(value, readJson, waiters) {
    if (waiters <= 1) return value;
    if (!readJson) return copyResponse(value);
    return value === undefined ? value : JSON.parse(JSON.stringify(value));
  }

  /**
   * Executes a bounded HTTP request with optional GET in-flight deduplication.
   * @param {string} path Relative API path.
   * @param {?Object=} options Fetch options plus optional timeoutMs.
   * @param {boolean=} readJson Whether to parse the response body as JSON.
   * @return {!Promise<*>} Resolved payload or Response.
   */
  function request(path, options, readJson) {
    options = options || {};
    var method = String(options.method || 'GET').toUpperCase();
    // A caller-owned deadline must not inherit another request's signal.
    var key = method === 'GET' && !options.signal ? (readJson ? 'JSON:' : '') + method + ':' + path : null;
    if (key && inflight[key]) {
      var sharedEntry = inflight[key];
      sharedEntry.waiters += 1;
      return sharedEntry.promise.then(function (value) {
        return isolateResult(value, !!readJson, sharedEntry.waiters);
      });
    }
    var controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
    var timeoutMs = Math.max(250, Number(options.timeoutMs || 15000));
    var headers = Object.assign({ 'X-ST-Trace-ID': traceId() }, options.headers || {});
    var callerSignal = options.signal;
    var requestSignal = controller ? controller.signal : callerSignal;
    if (controller && callerSignal) {
      if (typeof AbortSignal !== 'undefined' && typeof AbortSignal.any === 'function') {
        requestSignal = AbortSignal.any([controller.signal, callerSignal]);
      } else {
        // Keep forwarding through response-body consumption; both signals are
        // request-scoped and collectable after their owners release them.
        var abortFromCaller = function () { controller.abort(); };
        if (callerSignal.aborted) abortFromCaller();
        else callerSignal.addEventListener('abort', abortFromCaller, { once: true });
      }
    }
    var timedOut = false;
    var timer = controller ? setTimeout(function () {
      timedOut = true;
      controller.abort();
      if (abortFromCaller) callerSignal.removeEventListener('abort', abortFromCaller);
    }, timeoutMs) : null;
    var fetchOptions = Object.assign({}, options, {
      method: method, headers: headers, cache: options.cache || 'no-store'
    });
    delete fetchOptions.timeoutMs;
    if (requestSignal) fetchOptions.signal = requestSignal;
    var entry = key ? { promise: null, waiters: 1 } : null;
    var promise = fetch(base() + path, fetchOptions).then(function (response) {
      if (!response.ok) {
        var error = new Error('HTTP ' + response.status + ' for ' + path);
        error.status = response.status;
        error.traceId = response.headers.get('X-ST-Trace-ID') || null;
        throw error;
      }
      // JSON 的截止時間涵蓋完整回應本文；原始回應保留串流及呼叫端取消權。
      return readJson ? response.json() : response;
    }).catch(function (error) {
      if (timedOut) {
        var timeout = new Error('讀取逾時，請重試');
        timeout.name = 'TimeoutError';
        throw timeout;
      }
      throw error;
    }).finally(function () {
      if (timer) clearTimeout(timer);
      if (readJson && abortFromCaller) callerSignal.removeEventListener('abort', abortFromCaller);
      if (key && inflight[key] === entry) delete inflight[key];
    });
    if (key) {
      entry.promise = promise;
      inflight[key] = entry;
      return promise.then(function (value) {
        return isolateResult(value, !!readJson, entry.waiters);
      });
    }
    return promise;
  }
  function getJson(path, options) {
    return request(path, options, true);
  }
  function postJson(path, value, options) {
    options = options || {};
    options.method = 'POST';
    options.headers = Object.assign({ 'Content-Type': 'application/json' }, options.headers || {});
    options.body = JSON.stringify(value == null ? {} : value);
    return request(path, options, true);
  }
  function registerPanel(id, lifecycle) {
    if (!id || !lifecycle) return;
    panels[id] = lifecycle;
  }
  function activatePanel(id, context) {
    if (activePanel && activePanel !== id && panels[activePanel] && panels[activePanel].deactivate) {
      panels[activePanel].deactivate();
    }
    activePanel = id;
    if (panels[id] && panels[id].activate) return panels[id].activate(context || {});
  }
  function disposePanel(id) {
    if (panels[id] && panels[id].dispose) panels[id].dispose();
    delete panels[id];
    if (activePanel === id) activePanel = null;
  }

  /**
   * Escape HTML special characters for safe interpolation into text or attributes.
   * @param {*} v Value to escape; null and undefined become empty strings.
   * @returns {string} HTML-escaped string.
   */
  function esc(v) {
    if (v === null || v === undefined) return '';
    return String(v).replace(/[&<>"']/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch];
    });
  }

  window.AppKernel = Object.freeze({
    api: Object.freeze({ request: request, getJson: getJson, postJson: postJson }),
    panels: Object.freeze({ register: registerPanel, activate: activatePanel, dispose: disposePanel }),
    esc: esc,
    status: function () { return { activePanel: activePanel, registeredPanels: Object.keys(panels).sort() }; }
  });
}());
