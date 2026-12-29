/* WaveDeck — Wave AI bridge UI + ST (:18432) macro APIs */
(function () {
  'use strict';

  var ST = (typeof window.ST_URL === 'string' && window.ST_URL)
    ? String(window.ST_URL).replace(/\/?$/, '')
    : 'http://127.0.0.1:18432';

  var state = null;
  var stCtx = {
    styleHint: null, delever: false, note: '', score: null,
    advRatio: null, rotation: null, spilloverProb: null, hotStage: null, leaders: []
  };
  var toastTimer = null;
  var _lastReportAt = 0;
  var REPORT_MIN_MS = 12000;
  var pendingManifest = null;
  var registeredManifest = null;
  var overnightDirty = false;

  function $(id) { return document.getElementById(id); }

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

  function toast(msg) {
    var el = $('toast');
    if (!el) return;
    el.textContent = msg;
    el.classList.add('on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.classList.remove('on'); }, 2400);
  }

  function fmtPct(x) {
    var n = Number(x);
    if (!isFinite(n)) return '—';
    return Math.round(n * 100) + '%';
  }

  function money(n) {
    /* 未知權益（null）顯示「—」，不以 0 冒充實際數字 */
    if (n === null || n === undefined || n === '') return '—';
    var v = Number(n);
    if (!isFinite(v)) return '—';
    return v.toLocaleString('en-US');
  }

  function scrubFailSafeText(s) {
    return String(s || '')
      .replace(/〔Fail-safe：[^\]]*〕(?:\s*風格→保守、降載、收緊失效。?)*/g, '')
      .replace(/(?:風格→保守、降載、收緊失效。?\s*)+/g, '')
      .replace(/\s{2,}/g, ' ')
      .trim();
  }

  async function api(path, opts) {
    var r = await fetch(path, Object.assign({
      headers: { 'Content-Type': 'application/json' },
      cache: 'no-store'
    }, opts || {}));
    var j = await r.json();
    if (!r.ok || j.ok === false) throw new Error((j && j.error) || r.statusText);
    return j;
  }

  function jget(url) {
    return fetch(url, { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .catch(function () { return null; });
  }

  function lightClass(v) {
    if (v === 'ok' || v === 'run' || v === 'off' || v === 'idle') return '';
    if (v === 'warn' || v === 'stop') return 'warn';
    if (v === 'bad' || v === 'halt' || v === 'on') return 'bad';
    return '';
  }

  function lightLabel(v) {
    var map = {
      ok: '正常', run: '運行', off: '未啟用', on: '已啟用',
      idle: '待命', warn: '注意', bad: '異常', halt: '停止', stop: '停止'
    };
    return map[v] || String(v);
  }

  /** Push WD runtime → ST reverse bus (POST /bridge/wavedeck). */
  function reportToSt(s) {
    if (!s) return;
    var now = Date.now();
    if (now - _lastReportAt < REPORT_MIN_MS) return;
    _lastReportAt = now;
    var ai = s.ai || {};
    var body = {
      fsm: s.fsm,
      mode: s.mode,
      style: s.style,
      symbol: s.symbol,
      kill_switch: !!s.kill_switch,
      ai: {
        action: ai.action,
        action_label: ai.action_label,
        confidence: ai.confidence,
        provider: ai.provider
      },
      positions: s.positions || {},
      costs: s.costs || {},
      st_overlay: s.st_overlay || {},
      source: 'wavedeck-console'
    };
    fetch(ST + '/bridge/wavedeck', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      cache: 'no-store',
      mode: 'cors'
    }).catch(function () { /* ST 未開則靜默 */ });
  }

  /** Align with WaveDeckBridge.styleFromScore (rotation + spillover). */
  function styleFromScore(score, advRatio, opts) {
    opts = opts || {};
    var s = Number(score);
    var adv = Number(advRatio);
    if (!isFinite(s)) s = 50;
    var hint = 50;
    if (s >= 70) hint = 65;
    else if (s >= 55) hint = 55;
    else if (s >= 45) hint = 50;
    else if (s >= 30) hint = 40;
    else hint = 35;
    if (isFinite(adv)) {
      if (adv < 0.35) hint = Math.min(hint, 40);
      if (adv > 0.65) hint = Math.max(hint, 55);
    }
    var rot = opts.rotationHealth || opts.rotation || null;
    if (rot === 'broad') hint = Math.min(90, hint + 5);
    if (rot === 'narrow') hint = Math.max(20, hint - 5);
    var spill = Number(opts.spilloverProb);
    if (isFinite(spill)) {
      if (spill < 0.35) hint = Math.min(hint, 40);
      else if (spill > 0.65) hint = Math.max(hint, Math.min(65, hint + 5));
    }
    return Math.max(20, Math.min(90, Math.round(hint)));
  }

  function paintSpillMeter(ov) {
    ov = ov || {};
    var meter = $('spillMeter');
    var pctEl = $('stSpillPct');
    var bar = $('stSpillBar');
    var rotEl = $('stSpillRot');
    var hotEl = $('stSpillHot');
    if (!meter || !pctEl) return;
    var spill = ov.spillover_prob;
    if (spill == null && stCtx.spilloverProb != null) spill = stCtx.spilloverProb;
    var n = Number(spill);
    if (!isFinite(n)) {
      pctEl.textContent = '—';
      if (bar) bar.style.width = '0%';
      meter.classList.remove('low', 'mid', 'high');
    } else {
      var pct = Math.round(n * 100);
      pctEl.textContent = pct + '%';
      if (bar) bar.style.width = Math.max(0, Math.min(100, pct)) + '%';
      meter.classList.remove('low', 'mid', 'high');
      meter.classList.add(n < 0.30 ? 'low' : (n > 0.65 ? 'high' : 'mid'));
    }
    if (rotEl) rotEl.textContent = '輪動 ' + (ov.rotation || stCtx.rotation || '—');
    if (hotEl) hotEl.textContent = '最強段 ' + (ov.hot_stage || stCtx.hotStage || '—');
  }

  function syncStylePresets(style) {
    var n = Number(style);
    document.querySelectorAll('.preset').forEach(function (btn) {
      btn.classList.toggle('on', Number(btn.getAttribute('data-style')) === n);
    });
  }

  function render(s) {
    state = s;
    $('clock').textContent = s.updated_at || '—';
    $('fsm').textContent = s.fsm || '—';
    $('mode').textContent = s.mode || 'paper';
    $('lastTv').textContent = (s.transport && s.transport.last_tv_event) || '—';
    $('webhookStatus').textContent = (s.transport && s.transport.last_webhook_status) || '待命';
    $('transport').textContent = ((s.transport && s.transport.tunnel) || 'local') + ' · ' + ((s.transport && s.transport.domain) || '');

    var L = s.lights || {};
    $('healthChips').innerHTML = [
      ['系統', L.system],
      ['券商 API', L.broker_api],
      ['部位同步', L.position_sync],
      ['緊急停止', L.kill_switch]
    ].map(function (pair) {
      var cls = 'chip ' + (pair[1] === 'ok' || pair[1] === 'run' || pair[1] === 'off' ? 'ok' : (pair[1] === 'on' || pair[1] === 'halt' ? 'bad' : 'warn'));
      return '<span class="' + cls + '"><i class="dot"></i>' + esc(pair[0]) + ' · ' + esc(lightLabel(pair[1])) + '</span>';
    }).join('');

    var ov = s.st_overlay || {};
    var link = s.st_link || {};
    var fsOn = !!(ov.fail_safe || link.fail_safe);
    // Fail-safe sticky: force warn lamps in UI even if a stale ok leaked into state
    if (fsOn) {
      L = Object.assign({}, L, {
        st_bridge: (link.status === 'down' || link.fail_safe_kind === 'heartbeat') ? 'bad' : 'warn',
        risk_watchdog: 'warn'
      });
      s = Object.assign({}, s, { lights: L });
    }
    var fsBadge = $('fsBadge');
    if (fsBadge) {
      if (fsOn) {
        fsBadge.hidden = false;
        fsBadge.className = 'alert-badge' + (link.fail_safe_kind === 'heartbeat' ? ' bad' : '');
        fsBadge.textContent = 'Fail-safe · ' + (ov.fail_safe_reason || link.fail_safe_reason || 'ST 連線異常') +
          ' · 風格鎖 ≤35／降載／禁新單';
      } else {
        fsBadge.hidden = true;
        fsBadge.textContent = '';
      }
    }
    $('stDelever').textContent = (ov.delever || fsOn) ? '是' : (stCtx.delever ? '建議是' : '否');
    $('stStyle').textContent = (ov.aggressiveness != null)
      ? ov.aggressiveness
      : (stCtx.styleHint != null ? ('建議 ' + stCtx.styleHint) : '—');
    paintSpillMeter(ov);
    if (fsOn) {
      $('stNote').textContent = '⚠ Fail-safe：' + (ov.fail_safe_reason || link.fail_safe_reason || 'ST 連線異常') +
        ' · 風格已鎖定保守／降載／失效收緊（禁止調高風格）';
    } else if (ov.note) {
      $('stNote').textContent = ov.note;
    } else if (stCtx.note) {
      $('stNote').textContent = stCtx.note;
    }

    var p = s.positions || {};
    $('posKv').innerHTML = [
      ['AI 建議', p.ai_suggested],
      ['TXT 目標', p.txt_target],
      ['策略', p.strategy],
      ['帳戶', p.account]
    ].map(function (row) {
      return '<div class="kv-row"><span class="lab">' + esc(row[0]) + '</span><span class="val">' + esc(row[1]) + '</span></div>';
    }).join('');

    var style = Number(s.style || 50);
    $('styleRange').value = String(style);
    $('styleVal').textContent = String(style);
    syncStylePresets(style);
    // Lock aggressiveness controls while fail-safe is sticky
    if ($('styleRange')) $('styleRange').disabled = fsOn;
    document.querySelectorAll('.preset').forEach(function (btn) {
      btn.disabled = fsOn;
      btn.classList.toggle('locked', fsOn);
    });

    var no = s.no_overnight || {};
    $('overnightHeading').textContent = '不留倉保護 · ' + (no.enabled ? '啟用' : '關閉');
    $('overnightSummary').textContent = '截止前 ' + (no.block_new_before_close_min == null ? 15 : no.block_new_before_close_min) +
      ' 分鐘禁新單；' + (no.force_flat_time || '13:40') + ' 強制平倉。' + (no.note ? ' ' + no.note : '');
    if (!overnightDirty) {
      $('overnightEnabled').checked = !!no.enabled;
      $('overnightTime').value = no.force_flat_time || '13:40';
      $('overnightMinutes').value = no.block_new_before_close_min == null ? 15 : no.block_new_before_close_min;
    }
    var enforcement = s.overnight_enforcement || {};
    var overnightLabels = { pending: '平倉尚未完成', confirmed: '平倉倉位已核對', blocked: '平倉受阻', failed: '平倉失敗' };
    $('overnightProgress').textContent = enforcement.status
      ? (overnightLabels[enforcement.status] || '平倉狀態：' + enforcement.status) + (enforcement.message ? ' · ' + enforcement.message : '')
      : '尚未觸發截止平倉';
    renderStrategyState(s);

    var ai = s.ai || {};
    var proc = ai.process || {};
    $('aiLabel').textContent = ai.action_label || ai.action || '—';
    $('aiConf').textContent = fmtPct(ai.confidence);
    if ($('aiEvent')) $('aiEvent').textContent = ai.event || '—';
    if ($('aiUpdated')) $('aiUpdated').textContent = ai.updated_at || '—';

    var bl = Number(ai.bias_long);
    var bs = Number(ai.bias_short);
    if (!isFinite(bl)) bl = 0;
    if (!isFinite(bs)) bs = 0;
    $('biasLong').textContent = fmtPct(ai.bias_long);
    $('biasShort').textContent = fmtPct(ai.bias_short);
    if ($('biasLongBar')) $('biasLongBar').style.width = Math.max(0, Math.min(100, bl * 100)) + '%';
    if ($('biasShortBar')) $('biasShortBar').style.width = Math.max(0, Math.min(100, bs * 100)) + '%';

    var cleanSum = scrubFailSafeText(ai.summary);
    var mStat = scrubFailSafeText(ai.market_status || '');
    var mReason = scrubFailSafeText(ai.reasoning || '');
    if ($('aiMarketStatus')) {
      $('aiMarketStatus').textContent = mStat || cleanSum || '等待決策敘事…';
    }
    if ($('aiReasoning')) {
      $('aiReasoning').textContent = mReason || (mStat ? '（判斷理由待敘事層補齊）' : (cleanSum || '—'));
    }

    var invText = scrubFailSafeText(ai.invalidation_text || '');
    if (!invText && ai.invalidation && ai.invalidation.price != null) {
      invText = (ai.invalidation.side === 'below' ? '價格有效跌破 ' : '價格有效突破 ') +
        ai.invalidation.price + '，將使當前結構理由失效。';
    }
    if ($('aiInvalidation')) $('aiInvalidation').textContent = invText || '—';

    var tags = [];
    (ai.next_watch || []).forEach(function (t) {
      tags.push('<span class="tag">' + esc(t) + '</span>');
    });
    if (!tags.length && ai.invalidation) {
      tags.push('<span class="tag warn">INVALIDATION_' +
        (ai.invalidation.side === 'below' ? 'BELOW' : 'ABOVE') + '_' + esc(ai.invalidation.price) + '</span>');
    }
    if ($('aiTags')) $('aiTags').innerHTML = tags.join('') || '<span class="tag">—</span>';

    /* C5 三層處理 — 對齊 Wave AI 透明資訊 */
    var chaseMap = { low: '低', medium: '中', high: '高' };
    var chase = String(proc.chase_risk || 'medium');
    var gateName = proc.gate || '—';
    var gatePass = /allow|pass|ok|通過/i.test(String(gateName));
    if ($('lyAiAction')) {
      $('lyAiAction').textContent = (ai.action_label || ai.action || '—') +
        (ai.action ? '（' + ai.action + '）' : '');
    }
    if ($('lyReadiness')) $('lyReadiness').textContent = chaseMap[chase] || chase;
    if ($('lyRouter')) $('lyRouter').textContent = proc.route || (ai.event || '—');
    if ($('lyGate')) $('lyGate').textContent = gateName + (gatePass ? ' · PASS' : '');
    if ($('lyFinal')) {
      var finalTxt = gatePass
        ? ((ai.action_label || ai.action || '—') + ' · 依閘門執行')
        : ((ai.action_label || ai.action || '—') + ' · 閘門擋下');
      if ((proc.gate_reasons || []).length) {
        finalTxt += '（' + proc.gate_reasons.slice(0, 2).join('／') + '）';
      }
      $('lyFinal').textContent = finalTxt;
      $('lyFinal').title = finalTxt;
    }
    if ($('lyMiss')) $('lyMiss').textContent = chaseMap[chase] || chase;

    var em = ai.exec_md || {};
    if ($('execMdMeta')) {
      $('execMdMeta').textContent = em.file
        ? ('執行細節 MD：' + em.file + (em.trigger ? ' · ' + em.trigger : '') +
          (ai.narrative_source ? ' · 敘事 ' + ai.narrative_source : ''))
        : ('執行細節 MD：待重大節點寫入' + (ai.narrative_source ? ' · 敘事 ' + ai.narrative_source : ''));
    }

    var lightNames = {
      webhook: 'Webhook 接收',
      openai_or_local: '決策引擎',
      email_monitor: 'Email 監控',
      order_signal_file: '下單訊號檔',
      st_bridge: 'ST 橋接',
      risk_watchdog: '風控看門狗',
      audit_db: '稽核資料庫',
      ui_push: 'UI 推送',
      broker_api: '券商 API',
      position_sync: '部位同步',
      system: '系統核心',
      kill_switch: '緊急停止'
    };
    $('lights').innerHTML = Object.keys(lightNames).map(function (k) {
      var v = (s.lights || {})[k] || 'ok';
      if (k === 'st_bridge' && fsOn) {
        v = (link.status === 'down' || link.fail_safe_kind === 'heartbeat') ? 'bad' : 'warn';
      }
      if (k === 'risk_watchdog' && fsOn) v = 'warn';
      return '<div class="light ' + lightClass(v) + '"><i></i><span class="name">' + esc(lightNames[k]) + '</span><span class="st">' + esc(lightLabel(v)) + '</span></div>';
    }).join('');

    var a = s.account || {};
    var chg = Number(a.equity_change || 0);
    var yb = Number(a.yesterday_balance || 0);
    var eq = Number(a.equity || 0);
    var ddPct = (a.daily_dd_pct != null && isFinite(Number(a.daily_dd_pct)))
      ? Number(a.daily_dd_pct)
      : (yb > 0 ? Math.max(0, (yb - eq) / yb * 100) : 0);
    var ddLim = (a.daily_dd_limit_pct != null) ? Number(a.daily_dd_limit_pct) : 5;
    /* 種子／參考 Wave AI 權益數：僅攻能驗證，勿當成使用者實盤持倉 */
    var src = String(a.source || a.ref || 'wave_ai_ref');
    var isRef = src === 'wave_ai_ref' || src === 'reference' || src === 'demo' || a.reference === true;
    /* 參考帳戶的回撤不是實盤數字，後端不以它鎖定；畫面也不重算成真實回撤 */
    var ddUnknown = String(a.daily_dd_status || '').indexOf('unknown') === 0;
    var ddUnknownText = a.daily_dd_status === 'unknown_reference' ? '未知（參考帳戶）'
      : a.daily_dd_status === 'unknown_ledger_mismatch' ? '未知（帳本與部位不一致）' : '未知（缺價格）';
    var isPaperSim = src === 'paper_sim';
    var ddCls = ddUnknown ? '' : (ddPct >= ddLim ? 'down' : (ddPct >= ddLim * 0.6 ? 'down' : ''));
    var noteEl = $('acctNote');
    if (noteEl) {
      noteEl.textContent = isRef
        ? 'Wave AI 參考 · 攻能驗證 · 非實盤'
        : isPaperSim ? ('紙上模擬權益 · 起始 ' + money(a.starting_equity) + ' · 每點 ' + (a.point_value || 200) + ' 元 · 未計費稅')
        : ('帳戶來源：' + src);
      noteEl.title = isRef
        ? '數值來自參考 Wave AI，僅供攻能驗證，非本機實盤持倉／權益。'
        : ('帳戶來源：' + src);
      noteEl.className = 'acct-note' + (isRef ? '' : ' live');
    }
    /* 一頁密度：六格內完成；參考性質改由 pill／acct-note 標示，不再另開 wide 列 */
    $('acct').innerHTML =
      '<div class="a"><div class="k">昨日餘額' + (isRef ? '（參考）' : '') + '</div><div class="v">' + esc(money(a.yesterday_balance)) + '</div></div>' +
      '<div class="a"><div class="k">當前權益' + (isRef ? '（參考）' : '') + '</div><div class="v">' + esc(money(a.equity)) + '</div></div>' +
      '<div class="a"><div class="k">權益變動</div><div class="v ' + (chg < 0 ? 'down' : 'up') + '">' + esc(money(a.equity_change)) + '</div></div>' +
      '<div class="a"><div class="k">單日回撤</div><div class="v ' + ddCls + '">' +
        esc(ddUnknown ? (ddUnknownText + ' / ' + ddLim + '%') : ddPct ? (ddPct.toFixed(2) + '% / ' + ddLim + '%') : ('0% / ' + ddLim + '%')) + '</div></div>' +
      '<div class="a"><div class="k">券商連線</div><div class="v">' + esc(a.broker_api || '—') + '</div></div>' +
      '<div class="a"><div class="k">Email 監控</div><div class="v">' +
        esc(((s.lights || {}).email_monitor === 'ok') ? '正常' : lightLabel((s.lights || {}).email_monitor || '—')) +
      '</div></div>';

    var ex = s.exec || {};
    $('execKv').innerHTML = [
      ['AI 動作', ex.last_ai_action],
      ['下單', ex.last_order_action],
      ['價格', ex.price],
      ['口數', ex.lots]
    ].map(function (row) {
      return '<div class="kv-row"><span class="lab">' + esc(row[0]) + '</span><span class="val">' + esc(row[1]) + '</span></div>';
    }).join('');

    var c = s.costs || {};
    var stc = window.__stCostMeter || null;
    var combined = stc && stc.costs ? stc.costs.combined_usd_est : null;
    var prov = String(c.provider || ai.provider || 'heuristic');
    var dayUsd = Number(c.day_usd || 0);
    // 付費請求的單一持久化來源是費用帳本（costs.budget）。只要帳本有紀錄就顯示它，不看供應者名稱：
    // 付費請求失敗後會退回規則引擎（provider 變 heuristic），不能因此顯示「API 費用 $0」。
    // 這裡只放數字與固定文字；帳本的日期先濾成日期字元。
    var budget = c.budget && typeof c.budget === 'object' ? c.budget : null;
    // 名稱刻意不用 money／amount：render 之外已有 money()，函式內再 var 同名會因提升而蓋掉它，面板之前的呼叫就壞了。
    var costAmount = function (v) { var n = Number(v); return v == null || !isFinite(n) ? '未知' : n; };
    var costUsd = function (v) { var n = costAmount(v); return n === '未知' ? n : '$' + n; };
    var budgetPills = '';
    if (budget) {
      var cap = budget.limit_usd != null ? Number(budget.limit_usd) : null;
      var committed = budget.committed_usd != null ? Number(budget.committed_usd) : null;
      var budgetCls = budget.blocked ? 'bad' : (cap && committed != null && committed >= cap * 0.7 ? 'warn' : '');
      var budgetDay = String(budget.day || '').replace(/[^0-9-]/g, '').slice(0, 10);
      var why = budget.limit_breached ? '供應者回報超出已配置成本限制，付費呼叫已停止，需人工處理'
        : (budget.status === 'unavailable' ? '費用帳本無法驗證，付費呼叫已阻擋'
        : (budget.pricing_configured === false ? '未配置雲端價目，付費呼叫已阻擋'
        : (budget.blocked ? '已達每日上限，付費呼叫已阻擋' : '')));
      var unknownN = Math.max(0, parseInt(budget.unknown_requests, 10) || 0);
      budgetPills =
        '<span class="pill ' + budgetCls + '">帳本 ' + budgetDay + '：已用及預留 ' + costUsd(committed) + ' / 上限 ' + costUsd(cap) + '</span>' +
        (why ? '<span class="pill bad">' + why + '</span>' : '') +
        (unknownN ? '<span class="pill warn">未知費用 ' + unknownN + ' 筆（已保留預留）</span>' : '');
    }
    var modeLabel = prov === 'openai' ? 'OpenAI 雲端' : (prov === 'ollama' ? 'Ollama 本機' : 'Heuristic 規則');
    $('costKv').innerHTML =
      '<div class="cost-mode"><span class="pill">' + esc(modeLabel) + '</span>' +
        (budget
          ? budgetPills
          : (prov === 'openai'
            ? '<span class="pill">今日 $' + esc(dayUsd) + '（尚無費用帳本紀錄）</span>'
            : '<span class="pill">API 費用 $0（非雲端）</span>')) +
      '</div>' +
      '<div class="a"><div class="k">本次 USD</div><div class="v">' + esc(c.session_usd != null ? c.session_usd : 0) + '</div></div>' +
      '<div class="a"><div class="k">今日 USD</div><div class="v">' + esc(c.day_usd != null ? c.day_usd : 0) + '</div></div>' +
      '<div class="a"><div class="k">本月 USD</div><div class="v">' + esc(c.month_usd != null ? c.month_usd : 0) + '</div></div>' +
      '<div class="a"><div class="k">提供者</div><div class="v">' + esc(c.provider || '—') + '</div></div>' +
      '<div class="a"><div class="k">本機／雲端次</div><div class="v">' +
        esc(c.local_calls || 0) + '/' + esc(c.cloud_calls || 0) + '</div></div>' +
      (budget
        ? '<div class="a"><div class="k">預留 USD</div><div class="v">' + esc(costAmount(budget.reserved_usd)) + '</div></div>' +
          '<div class="a"><div class="k">可用 USD</div><div class="v">' + esc(costAmount(budget.available_usd)) + '</div></div>'
        : '') +
      (combined != null
        ? '<div class="a"><div class="k">ST+WD 合計</div><div class="v">' + esc(combined) + '</div></div>'
        : '') +
      (stc && stc.costs
        ? '<div class="a"><div class="k">ST 本機次</div><div class="v">' + esc(stc.costs.st_local_calls || 0) + '</div></div>'
        : '');

    var prov = (c.provider || 'heuristic').toLowerCase();
    if (prov !== 'heuristic' && prov !== 'ollama' && prov !== 'openai') prov = 'heuristic';
    if ($('providerSelect') && $('providerSelect').value !== prov) $('providerSelect').value = prov;

    var mode = (s.mode || 'paper').toLowerCase();
    $('btnModePaper').classList.toggle('cyan', mode === 'paper');
    $('btnModeLive').classList.toggle('cyan', mode === 'live');

    var t = s.transport || {};
    $('transportKv').innerHTML = [
      ['Webhook', t.webhook],
      ['Tunnel', t.tunnel],
      ['Domain', t.domain],
      ['解析錯', t.parse_errors]
    ].map(function (row) {
      var raw = row[1] == null ? '' : String(row[1]);
      var v = row[1] == null ? '—' : raw;
      if (v.length > 28) v = v.slice(0, 26) + '…';
      return '<div class="kv-row" title="' + esc(raw) +
        '"><span class="lab">' + esc(row[0]) + '</span><span class="val">' + esc(v) + '</span></div>';
    }).join('');
  }

  function renderStrategyState(s) {
    var active = s.strategy_execution || {};
    $('strategyMode').textContent = '目前模式：' + (active.mode === 'rules' ? '固定規則' : 'AI 自主判斷');
    $('strategyActive').textContent = active.strategy_id
      ? '策略 ' + active.strategy_id + ' · 版本 ' + (active.version || '未提供') : '尚未啟用固定策略版本';
    var receipt = s.execution || {};
    var labels = { sent: '已送出，尚未取得成交確認', pending: '等待委託確認', filled: '已取得成交確認', failed: '委託失敗', blocked: '委託受阻', rejected: '委託遭拒', unknown: '委託結果待確認' };
    var status = receipt.position_confirmed ? '倉位已核對；未取得成交明細'
      : (receipt.status ? (labels[receipt.status] || '回報狀態：' + receipt.status) : '尚無委託回報');
    $('executionReceipt').textContent = (receipt.simulated ? '紙上模擬 · ' : '') + status +
      (receipt.evidence_kind ? ' · 依據：' + receipt.evidence_kind : '');
  }

  function previewManifest(manifest) {
    var context = manifest.context || {};
    var execution = manifest.execution || {};
    var rows = [
      ['商品／資產', (context.symbol || '未提供') + ' / ' + (context.asset_type || '未提供')],
      ['K 線週期', execution.timeframe || '未提供'],
      ['策略識別碼', manifest.strategy_id], ['完整版本雜湊', manifest.version],
      ['規則類型', (manifest.definition || {}).kind || '未提供'],
      ['持有上限', execution.maxBars === 0 ? '未設定 K 棒上限' : String(execution.maxBars) + ' 根 K 棒'],
      ['成本假設', '進場 ' + execution.entryFeeBps + '、出場 ' + execution.exitFeeBps + '、滑價 ' + execution.slippageBps + ' 基點']
    ];
    var list = $('strategyPreview');
    list.replaceChildren();
    rows.forEach(function (row) {
      var term = document.createElement('dt');
      var value = document.createElement('dd');
      term.textContent = row[0];
      value.textContent = row[1] == null ? '未提供' : String(row[1]);
      list.append(term, value);
    });
    $('strategyWebhook').value = JSON.stringify({
      event: 'STRATEGY_SIGNAL', source: 'external_rules', strategy_id: manifest.strategy_id,
      version: manifest.version, symbol: context.symbol, timeframe: execution.timeframe,
      signal_id: 'replace-with-unique-id', action: 'HOLD',
      bar_close_time: new Date().toISOString(), price: null, lots: 1
    }, null, 2);
    $('btnCopyWebhook').disabled = false;
  }

  async function strategyRequest(button, statusId, operation) {
    if (button.disabled) return;
    var message = $(statusId);
    var strategyControls = statusId === 'strategyMessage';
    if (strategyControls) {
      ['strategyFile', 'btnRegisterStrategy', 'btnActivateStrategy', 'btnDiscretionary'].forEach(function (id) { $(id).disabled = true; });
    }
    button.disabled = true;
    button.setAttribute('aria-busy', 'true');
    message.textContent = '處理中…';
    try { await operation(); }
    catch (error) { message.textContent = '未完成：' + String(error.message || error); }
    finally {
      button.disabled = false;
      button.removeAttribute('aria-busy');
      if (strategyControls) {
        $('strategyFile').disabled = false;
        $('btnRegisterStrategy').disabled = !pendingManifest;
        $('btnActivateStrategy').disabled = !registeredManifest;
        $('btnDiscretionary').disabled = false;
      }
    }
  }

  function bindStrategyControls() {
    $('strategyFile').addEventListener('change', async function () {
      pendingManifest = null;
      registeredManifest = null;
      $('btnRegisterStrategy').disabled = true;
      $('btnActivateStrategy').disabled = true;
      $('btnCopyWebhook').disabled = true;
      $('strategyPreview').replaceChildren();
      $('strategyWebhook').value = '';
      var file = this.files[0];
      if (!file) { $('strategyMessage').textContent = '尚未選擇策略檔案'; return; }
      try {
        if (file.size > 1048576) throw new Error('策略檔案超過 1 MB，請選擇匯出的策略 JSON');
        var manifest = JSON.parse(await file.text());
        if (!manifest || manifest.schema !== 'st.strategy/v1' || !manifest.strategy_id ||
            !/^[a-f0-9]{64}$/i.test(manifest.version || '') || !manifest.context || !manifest.execution || !manifest.definition) {
          throw new Error('缺少固定策略欄位，請重新從 ST 匯出策略版本');
        }
        pendingManifest = manifest;
        previewManifest(manifest);
        $('btnRegisterStrategy').disabled = false;
        $('strategyMessage').textContent = '已預覽；請匯入此版本，伺服器將核對內容與雜湊。';
      } catch (error) { $('strategyMessage').textContent = '檔案無法匯入：' + String(error.message || error); }
    });
    $('btnRegisterStrategy').addEventListener('click', function () {
      strategyRequest(this, 'strategyMessage', async function () {
        var manifest = pendingManifest;
        var response = await api('/api/strategy/register', { method: 'POST', body: JSON.stringify({ manifest: manifest }) });
        if (manifest !== pendingManifest) return;
        registeredManifest = response.manifest || manifest;
        previewManifest(registeredManifest);
        $('btnActivateStrategy').disabled = false;
        $('strategyMessage').textContent = '版本已匯入，尚未啟用。請確認商品及週期後明確啟用。';
      });
    });
    $('btnActivateStrategy').addEventListener('click', function () {
      strategyRequest(this, 'strategyMessage', async function () {
        if (!registeredManifest) throw new Error('請先匯入策略版本');
        var response = await api('/api/strategy/activate', { method: 'POST', body: JSON.stringify({
          strategy_id: registeredManifest.strategy_id, version: registeredManifest.version,
          mode: 'rules', max_signal_age_sec: 300
        }) });
        render(response.state);
        $('strategyMessage').textContent = '已啟用固定規則；等待相符的外部策略訊號。';
      });
    });
    $('btnDiscretionary').addEventListener('click', function () {
      strategyRequest(this, 'strategyMessage', async function () {
        var response = await api('/api/strategy/mode', { method: 'POST', body: JSON.stringify({ mode: 'discretionary' }) });
        render(response.state);
        $('strategyMessage').textContent = '已切回 AI 自主判斷；券商與紙上／實盤模式維持原設定。';
      });
    });
    $('btnCopyWebhook').addEventListener('click', async function () {
      try {
        await navigator.clipboard.writeText($('strategyWebhook').value);
        $('strategyMessage').textContent = '已複製範本；請填入實際訊號資料，此操作沒有送單。';
      } catch (error) {
        $('strategyWebhook').focus();
        $('strategyWebhook').select();
        $('strategyMessage').textContent = '瀏覽器未允許自動複製，已選取範本，請按 Ctrl+C 複製。';
      }
    });
    $('overnightForm').addEventListener('input', function () { overnightDirty = true; });
    $('overnightForm').addEventListener('submit', function (event) {
      event.preventDefault();
      strategyRequest($('btnSaveOvernight'), 'overnightMessage', async function () {
        var response = await api('/api/no_overnight', { method: 'POST', body: JSON.stringify({
          enabled: $('overnightEnabled').checked, force_flat_time: $('overnightTime').value,
          block_new_before_close_min: Number($('overnightMinutes').value)
        }) });
        overnightDirty = false;
        render(response.state);
        $('overnightMessage').textContent = '不留倉設定已儲存。';
      });
    });
  }

  async function setStyle(n) {
    var fs = state && ((state.st_overlay && state.st_overlay.fail_safe) || (state.st_link && state.st_link.fail_safe));
    if (fs && Number(n) > 35) {
      toast('Fail-safe 中：風格鎖定 ≤ 35');
      n = 35;
    }
    var j = await api('/api/style', { method: 'POST', body: JSON.stringify({ style: Number(n) }) });
    render(j.state);
    toast('進場風格 → ' + n);
  }

  async function refreshWd() {
    var j = await api('/api/state');
    render(j.state);
    if ($('wdSyncTxt')) $('wdSyncTxt').textContent = 'OK';
    reportToSt(j.state);
  }

  async function refreshStCost() {
    var meter = await jget(ST + '/api/cost-meter');
    if (meter && meter.ok) {
      window.__stCostMeter = meter;
      if (state) {
        var c = state.costs || {};
        var combined = meter.costs && meter.costs.combined_usd_est;
        if ($('costKv') && combined != null) {
          // light refresh of cost strip without full re-render
          var el = $('costKv');
          if (el && el.innerHTML.indexOf('ST+WD 合計') < 0) {
            el.innerHTML +=
              '<div class="a"><div class="k">ST+WD 合計</div><div class="v">' + esc(combined) + '</div></div>' +
              '<div class="a"><div class="k">ST 本機次</div><div class="v">' +
              esc((meter.costs && meter.costs.st_local_calls) || 0) + '</div></div>';
          }
        }
      }
    }
  }

  async function refreshSt() {
    // `/health` 刻意不開放跨來源 CORS；改用明確授權的 WaveDeck bridge，
    // 避免 WaveDeck 使用備援埠時把正常連線誤顯示為 ST OFF。
    var bridge = await jget(ST + '/bridge/wavedeck');
    if (!bridge || !bridge.ok) {
      if ($('stSyncTxt')) $('stSyncTxt').textContent = 'ST OFF';
      if ($('stNote') && !(state && state.st_overlay && state.st_overlay.note)) {
        $('stNote').textContent = 'ST :18432 未連線（可先開 Stock Terminal）';
      }
      return;
    }
    var link = (state && state.st_link) || {};
    if ($('stSyncTxt')) {
      if (link.fail_safe) $('stSyncTxt').textContent = 'FS';
      else if (link.status === 'down') $('stSyncTxt').textContent = 'ST ↓';
      else if (link.status === 'warn') $('stSyncTxt').textContent = 'ST ?';
      else $('stSyncTxt').textContent = 'ST OK';
    }
    refreshStCost().catch(function () {});

    var pack = await Promise.all([
      jget(ST + '/twindex'),
      jget(ST + '/breadth'),
      jget(ST + '/fundamental/^TWII')
    ]);
    var tw = pack[0] || {};
    var br = pack[1] || {};
    var fund = pack[2] || {};

    var t00 = (tw.indices && (tw.indices.t00 || tw.indices.T00)) || {};
    var px = t00.price;
    var chg = t00.changePct;
    var twEl = $('stTwii');
    if (twEl) {
      twEl.textContent = (px != null && isFinite(px)) ? Number(px).toLocaleString('en-US', { maximumFractionDigits: 2 }) : '—';
      twEl.classList.remove('up', 'dn');
      if (chg > 0) twEl.classList.add('up');
      if (chg < 0) twEl.classList.add('dn');
    }
    $('stTwiiPct').textContent = (chg == null || !isFinite(chg)) ? '—' : ((chg >= 0 ? '+' : '') + Number(chg).toFixed(2) + '%');

    var stocks = br.stocks || {};
    var adv = stocks.advRatio;
    $('stAdv').textContent = (adv != null && isFinite(adv)) ? (Math.round(adv * 100) + '%') : '—';
    $('stBreadth').textContent = (stocks.up != null || stocks.down != null)
      ? ('漲' + (stocks.up || 0) + '／跌' + (stocks.down || 0))
      : (br.date || '—');

    var score = fund.score != null ? fund.score : br.score;
    stCtx.score = score;
    stCtx.advRatio = adv;
    $('stScore').textContent = (score != null && isFinite(score)) ? Math.round(Number(score)) : '—';
    $('stScoreLbl').textContent = fund.label || br.label || '—';

    // Prefer spillover/rotation already on WD overlay (from Pulse); else breadth-only
    var ov = (state && state.st_overlay) || {};
    stCtx.rotation = ov.rotation || stCtx.rotation;
    stCtx.spilloverProb = ov.spillover_prob != null ? ov.spillover_prob : stCtx.spilloverProb;
    stCtx.hotStage = ov.hot_stage || stCtx.hotStage;
    stCtx.leaders = ov.leaders || stCtx.leaders;

    var hint = styleFromScore(score, adv, {
      rotation: stCtx.rotation,
      spilloverProb: stCtx.spilloverProb
    });
    stCtx.styleHint = hint;
    stCtx.delever = (isFinite(score) && Number(score) < 35) ||
      (stCtx.spilloverProb != null && Number(stCtx.spilloverProb) < 0.30);
    var summary = fund.plainSummary || fund.summary || br.summary || '';
    stCtx.note = 'ST 體質 ' + (score != null ? Math.round(Number(score)) : '—') +
      ' · 建議風格 ' + hint +
      (stCtx.delever ? ' · 建議降載' : '') +
      (stCtx.spilloverProb != null ? (' · 外溢 ' + Math.round(Number(stCtx.spilloverProb) * 100) + '%') : '') +
      (summary ? (' · ' + String(summary).slice(0, 56)) : '');

    // Never overwrite Fail-safe banner with soft ST hint text
    if (!(ov && (ov.fail_safe || ov.note))) $('stNote').textContent = stCtx.note;
    if (!(ov && ov.aggressiveness != null)) {
      $('stStyle').textContent = '建議 ' + hint;
    }
    $('stDelever').textContent = (ov && ov.delever) ? '是' : (stCtx.delever ? '建議是' : '否');
    paintSpillMeter(ov);
  }

  async function applyStHint() {
    if (stCtx.styleHint == null) await refreshSt();
    if (stCtx.styleHint == null) throw new Error('尚無 ST 建議（確認 :18432）');
    var fs = state && ((state.st_overlay && state.st_overlay.fail_safe) || (state.st_link && state.st_link.fail_safe));
    if (fs) {
      toast('Fail-safe 中：套用 ST 會刷新宏觀覆寫並解除 Fail-safe（風格仍先鎖 ≤35）');
    }
    var body = {
      style: stCtx.styleHint,
      delever: !!stCtx.delever,
      note: stCtx.note || ('ST 建議風格 ' + stCtx.styleHint),
      meta: {
        score: stCtx.score,
        advRatio: stCtx.advRatio,
        source: 'wavedeck-console',
        rotation: stCtx.rotation || null,
        spillover_prob: stCtx.spilloverProb != null ? Number(stCtx.spilloverProb) : null,
        hot_stage: stCtx.hotStage || null,
        leaders: stCtx.leaders || []
      }
    };
    await api('/bridge/st', { method: 'POST', body: JSON.stringify(body) });
    var j2 = await api('/api/style', { method: 'POST', body: JSON.stringify({ style: stCtx.styleHint }) });
    render(j2.state);
    toast('已套用 ST 建議風格 → ' + stCtx.styleHint);
  }

  async function boot() {
    bindStrategyControls();
    try {
      await refreshWd();
    } catch (e) {
      if ($('wdSyncTxt')) $('wdSyncTxt').textContent = 'ERR';
      throw e;
    }
    refreshSt().catch(function () {});

    setInterval(function () {
      refreshWd().catch(function () { if ($('wdSyncTxt')) $('wdSyncTxt').textContent = 'ERR'; });
    }, 2000);
    setInterval(function () {
      refreshSt().catch(function () { if ($('stSyncTxt')) $('stSyncTxt').textContent = 'ST OFF'; });
    }, 15000);

    $('styleRange').addEventListener('input', function () {
      $('styleVal').textContent = this.value;
      syncStylePresets(this.value);
    });
    $('styleRange').addEventListener('change', function () {
      setStyle(this.value).catch(function (e) { toast(String(e.message || e)); });
    });
    document.querySelectorAll('.preset').forEach(function (btn) {
      btn.addEventListener('click', function () {
        setStyle(btn.getAttribute('data-style')).catch(function (e) { toast(String(e.message || e)); });
      });
    });

    document.querySelectorAll('[data-cmd]').forEach(function (btn) {
      btn.addEventListener('click', async function () {
        try {
          var j = await api('/api/control', { method: 'POST', body: JSON.stringify({ cmd: btn.getAttribute('data-cmd') }) });
          render(j.state);
          toast('控制：' + btn.getAttribute('data-cmd'));
        } catch (e) { toast(String(e.message || e)); }
      });
    });

    $('btnDemo').addEventListener('click', async function () {
      if (state && (state.strategy_execution || {}).mode === 'rules') {
        toast('固定規則模式需要完整策略訊號；請使用右欄的 Webhook 範本。');
        return;
      }
      try {
        var j = await api('/api/demo_tick', { method: 'POST', body: '{}' });
        render(j.state);
        toast('已模擬 TIMED_MARKET_REVIEW');
      } catch (e) { toast(String(e.message || e)); }
    });

    $('providerSelect').addEventListener('change', async function () {
      try {
        var j = await api('/api/provider', { method: 'POST', body: JSON.stringify({ provider: this.value }) });
        render(j.state);
        toast('決策源 → ' + j.provider);
      } catch (e) { toast(String(e.message || e)); }
    });

    $('btnModePaper').addEventListener('click', async function () {
      try {
        var j = await api('/api/mode', { method: 'POST', body: JSON.stringify({ mode: 'paper' }) });
        render(j.state);
        toast('模式 → paper');
      } catch (e) { toast(String(e.message || e)); }
    });
    $('btnModeLive').addEventListener('click', async function () {
      try {
        var j = await api('/api/mode', { method: 'POST', body: JSON.stringify({ mode: 'live' }) });
        render(j.state);
        toast('模式 → live／TXT');
      } catch (e) { toast(String(e.message || e)); }
    });
    $('btnSyncTxt').addEventListener('click', async function () {
      try {
        var j = await api('/api/sync_txt', { method: 'POST', body: '{}' });
        render(j.state);
        toast('已同步 TXT（' + (j.broker || '') + '）');
      } catch (e) { toast(String(e.message || e)); }
    });

    $('btnKill').addEventListener('click', async function () {
      try {
        var j = await api('/api/kill', { method: 'POST', body: JSON.stringify({ on: true }) });
        render(j.state);
        toast('已暫停新單（部位保留）');
      } catch (e) { toast(String(e.message || e)); }
    });
    if ($('btnPanic')) {
      $('btnPanic').addEventListener('click', async function () {
        if (!window.confirm('【二次確認】急停並全平？\n將暫停新單，並寫入目標部位 0（EXIT）給下單大師。')) return;
        if (!window.confirm('最後確認：立即市價全平訊號？此操作無法從此處撤銷。')) return;
        try {
          var j = await api('/api/panic', { method: 'POST', body: '{}' });
          render(j.state);
          toast('急停並全平已送出');
        } catch (e) { toast(String(e.message || e)); }
      });
    }
    $('btnKillOff').addEventListener('click', async function () {
      try {
        var j = await api('/api/kill', { method: 'POST', body: JSON.stringify({ on: false }) });
        render(j.state);
        toast('緊急停止已解除');
      } catch (e) { toast(String(e.message || e)); }
    });

    $('btnAudit').addEventListener('click', async function () {
      var j = await api('/api/audit?limit=12');
      var lines = (j.items || []).map(function (it) { return '#' + it.id + ' ' + it.ts + ' ' + it.kind; });
      toast(lines[0] ? lines.slice(0, 3).join(' · ') : '尚無稽核');
      console.log('[WaveDeck audit]', j.items);
    });

    if ($('btnExecMd')) {
      $('btnExecMd').addEventListener('click', async function () {
        try {
          var j = await api('/api/exec_md/latest');
          var md = j.markdown || '';
          if (!md) { toast('尚無執行細節 MD'); return; }
          var w = window.open('', '_blank', 'noopener');
          if (!w) { console.log(md); toast('已輸出至 console（彈窗被擋）'); return; }
          w.document.write(
            '<!doctype html><meta charset="utf-8"><title>' + esc(j.file || 'exec.md') + '</title>' +
            '<body style="margin:0;background:#0b111a;color:#d5deea">' +
            '<pre style="margin:0;padding:16px;font:12px/1.45 ui-monospace,monospace;white-space:pre-wrap">' +
            esc(md) + '</pre></body>'
          );
          w.document.close();
          toast('執行細節：' + (j.file || 'latest.md'));
        } catch (e) {
          toast(String(e.message || e) || '尚無執行細節 MD — 先按模擬 TV');
        }
      });
    }

    $('btnOpenST').addEventListener('click', function () {
      window.open(ST + '/#pulse', '_blank', 'noopener');
    });
    $('btnPullSt').addEventListener('click', async function () {
      try { await applyStHint(); } catch (e) { toast(String(e.message || e)); }
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () {
      boot().catch(function (e) { toast(String(e.message || e)); });
    });
  } else {
    boot().catch(function (e) { toast(String(e.message || e)); });
  }
})();
