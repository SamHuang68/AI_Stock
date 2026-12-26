"""研究品質與維護工作；持久狀態、共用佇列、離線每日留存。"""
import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

import datastore
import job_queue
import signal_stats_pool as pool
import stock_signals as ss
from atomic_store import atomic_write_json, load_json
from log_once import log_once
import 每日個股留存 as daily
from 台股交易參考 import session, instrument

ROOT = Path(__file__).resolve().parents[1]
import data_paths
JOB = 'stock-research-maintenance'
REPORT_JOB = 'stock-evidence-report'
# 佇列預設 300 秒，但每日來源更新（官方日檔、還原快照 120 秒預算、全市場重算與證據報告）實測約 330～1540 秒；
# 期限是合作式的，超過只會把完成的工作標成 timed_out 並丟棄回傳值，所以放寬到實際上限之上。
SOURCES_TIMEOUT_SECONDS = 1800
_thread = None


def schedule_status():
    data = Path(datastore.DB_PATH).parent
    config = load_json(str(data / 'stock_daily_schedule.json'), default={}, expected_type=dict)
    return {'enabled': config.get('enabled') is True, 'consentAt': config.get('consentAt'),
            'times': ['18:30', '19:30', '20:30'], 'scope': 'TWSE／TPEx 官方批次日線及法人、Yahoo 大盤日線及個股還原快照、既有官方研究續補（最多前月與當月原始收據及公司行動）',
            'lastSources': load_json(str(data / 'stock_daily_sources.json'), default={}, expected_type=dict),
            'lastGapCatchUp': load_json(str(data / 'stock_daily_gap_catchup.json'), default={}, expected_type=dict)}


def configure_schedule(enabled):
    if not isinstance(enabled, bool):
        raise ValueError('每日來源更新設定必須是布林值')
    data = Path(datastore.DB_PATH).parent
    config = {'enabled': enabled, 'consentAt': datetime.now(ss._TZ['TW']).isoformat(),
              'scope': schedule_status()['scope'], 'source': '擁有者明確設定',
              'paidModelCalls': False, 'uploadLedger': False}
    atomic_write_json(str(data / 'stock_daily_schedule.json'), config, backup=True)
    if enabled:
        daily.enable(paths()[1])
        start_daemon()
    return schedule_status()


def scheduled_update(day):
    # 已排隊但使用者隨後停用的工作不再外送。
    if not schedule_status()['enabled']:
        return {'status': 'disabled'}
    import 個股每日資料 as sources
    try:
        result = sources.run(day)
        # 來源更新可能剛寫入臨時休市的官方收據；清掉一小時快取，留存與檢查才會立刻看到。
        # 該檔屬前瞻留存引擎版本的雜湊範圍，所以由這裡清除（同 calendar_tick）。
        import 台股交易參考 as reference
        reference._db_calendar_cache.clear()
        observed = capture()
    except Exception as exc:
        try:
            check_evidence(recalculate=True, errors=['每日來源更新或留存失敗：' + type(exc).__name__])
        except Exception:
            import logging
            logging.getLogger(__name__).exception('來源失敗後的證據回報已失敗')
        raise
    # 來源部分完成也產生報告；重算只讀本機，不增加來源或模型呼叫。
    check_evidence(recalculate=True)
    return {'sources': result, 'observations': observed}


def schedule_tick(current):
    """持久的每日三次時段；重新啟動也不重複無界外送。"""
    config = schedule_status()
    if not config['enabled']:
        return False
    today = session(current.date())
    if today['status'] != 'scheduled':
        if today['status'] == 'unknown':
            # 未知不是休市：每日更新停在這裡時畫面只顯示等待，留下記錄才查得到原因。
            log_once('stock-daily-calendar-unknown',
                     '今日交易日曆未知，每日來源更新不執行：' + str(today.get('reason')), interval=3600)
        return False
    if current.hour >= 21:
        return False
    minutes = current.hour * 60 + current.minute
    slots = [value for value in (18 * 60 + 30, 19 * 60 + 30, 20 * 60 + 30) if value <= minutes]
    if not slots:
        return False
    if config['lastSources'].get('sessionDate') == current.date().isoformat() and config['lastSources'].get('status') == 'completed':
        return False
    key = current.date().isoformat() + '/' + str(slots[-1])
    filename = Path(datastore.DB_PATH).parent / 'stock_daily_attempts.json'
    attempts = load_json(str(filename), default={}, expected_type=dict)
    if key in attempts:
        return False
    # 先留下時段收據再交佇列，避免工作已外送、程序重啟卻還沒有收據。
    attempts[key] = {'queuedAt': current.isoformat(), 'run': 'stock-daily-sources', 'status': 'reserved'}
    atomic_write_json(str(filename), attempts, backup=True)
    submitted = job_queue.submit('stock-daily-sources', lambda: scheduled_update(current.date().isoformat()),
                                 meta={'sessionDate': current.date().isoformat(), 'consentAt': config['consentAt']},
                                 timeout=SOURCES_TIMEOUT_SECONDS)
    if submitted.get('queued'):
        attempts[key]['status'] = 'queued'
        atomic_write_json(str(filename), attempts, backup=True)
        return True
    return False


GAP_JOB = 'stock-daily-gap-catchup'


def gap_catch_up_job(current):
    """補回最近 31 日內全市場日線偏低的交易日（官方 TWSE／TPEX 指定日期，沿用 台股日線.run_update）。"""
    import 全市場日線缺口 as gap
    result = gap.catch_up(Path(datastore.DB_PATH), current)
    atomic_write_json(str(Path(datastore.DB_PATH).parent / 'stock_daily_gap_catchup.json'), result, backup=True)
    return result


def catch_up_tick(current):
    """每個日曆日最多提交一次缺口追補。刻意不受平日 14:00～21:00 的排程窗口限制：
    服務在窗口內沒跑，隔天、週末或重啟後也要能補。與每日來源更新同一個擁有者設定與同一批官方來源。"""
    if not schedule_status()['enabled']:
        return False
    key = 'gap/' + current.date().isoformat()
    filename = Path(datastore.DB_PATH).parent / 'stock_daily_attempts.json'
    attempts = load_json(str(filename), default={}, expected_type=dict)
    if key in attempts:
        return False
    # 先留下收據再交佇列，避免工作已外送、程序重啟卻還沒有收據。
    attempts[key] = {'queuedAt': current.isoformat(), 'run': GAP_JOB, 'status': 'reserved'}
    atomic_write_json(str(filename), attempts, backup=True)
    submitted = job_queue.submit(GAP_JOB, lambda: gap_catch_up_job(current),
                                 meta={'sessionDate': current.date().isoformat(), 'externalCalls': '官方 TWSE／TPEX 指定日期日線'},
                                 timeout=SOURCES_TIMEOUT_SECONDS)
    if submitted.get('queued'):
        attempts[key]['status'] = 'queued'
        atomic_write_json(str(filename), attempts, backup=True)
        return True
    return False


CALENDAR_RETRY_SECONDS = 3600
NEXT_YEAR_RETRY_SECONDS = 6 * 3600


def _recording(fetch, failures):
    """包住來源函式：留下每個失敗來源的例外型別後照常拋出。

    台股日線.calendar 會吞掉主端點的失敗改走備援，備援只列一個年度；不留下這一筆，
    收據上的「年度不足」就分不出是主端點失敗還是官方尚未公布。"""
    def call(url):
        try:
            return fetch(url)
        except Exception as exc:
            failures.append({'source': url.split('?')[0], 'error': type(exc).__name__})
            raise
    return call


def calendar_tick(current, *, fetch=None):
    """每個日曆日向 TWSE 核對一次年度開休市日曆：當年度，12 月起加上下一年度。

    刻意不受交易日判斷限制，也不沿用 stored_calendar 的七日快取：
    - schedule_tick 先確認今天是表定交易日才執行，而會自動寫入年度日曆的官方日線流程都排在那道檢查後面；
      跨年後新年度沒有日曆，每日更新就無聲停擺，而且不會自己恢復。
    - 台股交易參考.json 人工核對年度之後的年度，datastore.completed_daily_cutoff 只接受七日內核對過的年度
      日曆；超過七日，當天的日線會被當成尚未完成而排除。每日核對才能讓它一直有效。
    與每日來源更新同一個擁有者設定、同一個官方來源（台股日線.calendar／save_calendar）。
    沒取得時當年度每小時重試（今天的日線匯入要靠它），下一年度每六小時重試（官方可能尚未公布）。"""
    if not schedule_status()['enabled']:
        return False
    import 台股日線 as official
    import 台股交易參考 as reference
    database = Path(datastore.DB_PATH)
    filename = database.parent / 'stock_daily_calendar.json'
    today = current.date().isoformat()
    years = [current.year] + ([current.year + 1] if current.month == 12 else [])
    stored = load_json(str(filename), default={}, expected_type=dict)
    receipt = {str(year): stored[str(year)] for year in years if isinstance(stored.get(str(year)), dict)}
    refreshed = False
    for year in years:
        last = receipt.get(str(year), {})
        # 重試間隔只在同一個日曆日內計算；換日後第一輪一律重新核對。
        if last.get('day') == today:
            if last.get('status') == 'completed':
                continue
            wait = CALENDAR_RETRY_SECONDS if year == current.year else NEXT_YEAR_RETRY_SECONDS
            try:
                elapsed = (current - datetime.fromisoformat(last['attemptedAt'])).total_seconds()
            except (KeyError, TypeError, ValueError):
                elapsed = wait
            if 0 <= elapsed < wait:
                continue
        # 抓取當年度期間被停用，就不再替下一年度外送。
        if year != current.year and not schedule_status()['enabled']:
            break
        # 先留下收據再外送：程序在抓取途中重啟，同一個日曆日內也不會在冷卻時間內重複請求。
        entry = receipt[str(year)] = {'day': today, 'attemptedAt': current.isoformat(), 'status': 'reserved'}
        atomic_write_json(str(filename), receipt, backup=True)
        failures = []
        try:
            closed, opened = official.calendar(year, _recording(fetch or official.get_json, failures))
            # 這兩種回應不拿來覆寫既有日曆：同一天既休市又交易，台股交易參考 與 completed_daily_cutoff 會整年拒用
            # （交易日變成未知、當日日線不認定完成）；空的休市清單只有 completed_daily_cutoff 拒用，
            # 其他讀取端會把假日當成交易日。
            if not closed:
                raise ValueError('官方年度休市清單是空的，保留既有日曆')
            if closed & opened:
                raise ValueError('官方年度開休市清單有同一天互相矛盾，保留既有日曆')
            official.save_calendar(database, year, closed, opened)
        except Exception as exc:
            entry.update(status='failed', error=type(exc).__name__, reason=str(exc)[:200], sourceErrors=failures)
            log_once('stock-daily-calendar-' + str(year), str(year) + ' 年官方開休市日曆未取得，'
                     + ('一小時後再試' if year == current.year else '六小時後再試'), exc=exc)
        else:
            entry.update(status='completed', closed=len(closed), opened=len(opened))
            # 台股交易參考 把「該年度沒有日曆」也快取一小時；清掉才不會在日曆到位後還判成未知。
            # 該檔屬前瞻留存引擎版本的雜湊範圍，改它會切出新的觀察版本，所以由這裡清除。
            reference._db_calendar_cache.pop(year, None)
            refreshed = True
        atomic_write_json(str(filename), receipt, backup=True)
    return refreshed


def paths():
    data = Path(datastore.DB_PATH).parent
    return data / 'stock_research_maintenance.json', data / 'stock_daily_observations.sqlite3'


def inventory():
    with datastore.read_snapshot() as conn:
        bulk = datastore.get_bars_bulk(['^TWII'], connection=conn)
        benchmark = ss.normalize_bars(bulk.get('^TWII') or [])
        rows = conn.execute("SELECT symbol,max(ts) FROM bars WHERE market='TW' GROUP BY symbol").fetchall()
    latest = benchmark[-1]['date'] if benchmark else None
    eligible = [(s, ss.bar_date(ts)) for s, ts in rows if pool._TICKER_RE['TW'].match(s)]
    today = datetime.now(ss._TZ['TW']).date().isoformat()
    known = [{**instrument(s, today), 'localAsOf': day,
              'sourceDateConflict': day >= instrument(s, today)['stopDate']}
             for s, day in eligible if instrument(s, today)]
    return {'benchmarkAsOf': latest, 'symbols': len(eligible),
            'alignedSymbols': sum(day == latest for _, day in eligible) if latest else 0,
            'olderSymbols': sum(day < latest for _, day in eligible) if latest else None,
            'calendar': session(today), 'knownInactive': known,
            'note': '對齊數保留全部本機股票；已知終止交易另列，不當成一般資料延遲。日曆僅涵蓋已核對的年度與臨時休市。'}


def report_path():
    return Path(datastore.DB_PATH).parent / 'stock_evidence_reports.sqlite3'


def status(report_before=None):
    from 台股交易參考 import references
    state_path, ledger = paths()
    state = load_json(str(state_path), default={}, expected_type=dict)
    busy = job_queue.is_busy(JOB)
    if state.get('status') in ('queued', 'running') and not busy:
        state = {**state, 'status': 'interrupted', 'message': '上次工作未正常完成，可重新執行；原始資料保留。'}
    import 證據限制回報 as reports
    report = reports.read_reports(report_path(), report_before)
    report.update(running=job_queue.is_busy(REPORT_JOB), dailyTime='20:40',
                  note='來源更新後檢查；每日20:40起於下一次背景檢查結報（約10分鐘內，工作繁忙時依序排隊），需主機運行。歷史報告完整保留。')
    if report_before is not None:
        return {'evidenceReports': report}  # 載入較早報告只讀報告，不重驗整本前瞻帳本。
    from 前瞻成熟診斷 import read_diagnostics
    observations = daily.status(ledger)
    observations['diagnostics'] = read_diagnostics(ledger)
    return {'running': busy, 'job': state, 'observations': observations, 'evidenceReports': report,
            'schedule': schedule_status(), 'sourceRevisions': datastore.source_revision_status(),
            'sourceReviews': references().get('sourceReviews'),
            'inventory': inventory(), 'externalCallsOnRefresh': 0}


def run(*, enable_daily=False, download_sources=False, now=None):
    state_path, ledger = paths()
    injected_now = now
    now = now or datetime.now(ss._TZ['TW'])
    run_id = uuid.uuid4().hex
    state = {'runId': run_id, 'status': 'running', 'startedAt': now.isoformat(), 'steps': [], 'externalCalls': 0}
    trace_path = data_paths.log_path('stock_research_maintenance.jsonl', code_root=state_path.parent.parent)
    trace_path.parent.mkdir(parents=True, exist_ok=True)

    def save(event, **details):
        state['updatedAt'] = datetime.now(ss._TZ['TW']).isoformat()
        atomic_write_json(str(state_path), state, backup=True)
        with trace_path.open('a', encoding='utf-8') as handle:
            handle.write(json.dumps({'at': state['updatedAt'], 'runId': run_id, 'event': event, **details}, ensure_ascii=False) + '\n')

    def step(name, action):
        item = {'label': name, 'status': 'running'}
        state['steps'].append(item)
        save('步驟開始', step=name)
        start = time.monotonic()
        try:
            detail = action()
        except Exception as exc:
            item.update(status='failed', error=type(exc).__name__)
            save('步驟失敗', step=name, error=type(exc).__name__)
            raise
        item.update(status='partial' if detail and detail.get('status') == 'partial' else 'completed',
                    elapsedSec=round(time.monotonic() - start, 2), detail=detail)
        save('步驟完成', step=name)
        return detail

    save('工作開始')
    try:
        if download_sources:
            state['externalCalls'] = '使用者同意本次 Yahoo／TWSE 來源更新'
            def sources():
                data = Path(datastore.DB_PATH).parent
                covered = load_json(str(data / 'stock_research_coverage.json'), default={}, expected_type=dict)
                latest = max(covered, default=None)
                start = datetime.strptime(latest, '%Y%m%d').date() if latest else (now - timedelta(days=14)).date()
                start = max(start, (now - timedelta(days=365)).date())
                logfile = trace_path.parent / ('stock_research_source_' + run_id + '.log')
                command = [sys.executable, '-B', str(ROOT / 'scripts/個股研究資料更新.py'),
                           '--start', str(start), '--end', str(now.date()), '--data-dir', str(data), '--adjustments']
                with logfile.open('w', encoding='utf-8') as handle:
                    done = subprocess.run(command, stdout=handle, stderr=subprocess.STDOUT, timeout=10800,
                        env={**os.environ, 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1', 'ST_RESEARCH_PARENT_RUN': run_id})
                if done.returncode not in (0, 1):
                    raise RuntimeError('資料補齊程序未正常結束')
                return {'status': 'completed' if done.returncode == 0 else 'partial',
                        'reason': '來源補齊完成' if done.returncode == 0 else '部分來源未取得，保留缺漏並繼續檢查覆蓋'}
            step('補齊既有大盤、上市籌碼與還原來源', sources)
        step('檢查本機資料覆蓋', inventory)
        if enable_daily:
            step('啟用本機每日事件留存', lambda: daily.enable(ledger, injected_now))
        def recalculate():
            value = pool.refresh('TW')
            import stock_signals_routes
            stock_signals_routes.clear_cache()
            return {'symbols': value['symbols'], 'dataThrough': value['window']['to'],
                    'generatedAt': value['generatedAt'], 'selection': value['research']['selection'],
                    'adjustedSymbols': value.get('priceSensitivity', {}).get('coveredSymbols', 0)}
        step('重算歷史統計與還原成本研究', recalculate)
        step('追加當日觀察及成熟結果', lambda: capture(injected_now))
        step('驗證三項證據限制並留下報告', lambda: check_evidence(now=injected_now))
        partial = any(s['status'] == 'partial' for s in state['steps'])
        state.update(status='partial' if partial else 'completed',
                     message='部分來源仍缺資料；已完成本機重算，請核對覆蓋。' if partial else
                     '本機重算完成；請核對資料截止日，重算不代表外部資料已補齊。')
        save('工作完成')
        if enable_daily:
            start_daemon()
        return state
    except Exception as exc:
        state.update(status='failed', message='研究維護失敗；已完成步驟與既有結果保留。', error=type(exc).__name__)
        save('工作失敗', error=type(exc).__name__)
        raise


def submit(enable_daily=False, download_sources=False):
    return job_queue.submit(JOB, lambda: run(enable_daily=enable_daily, download_sources=download_sources),
                            meta={'scope': '本機研究', 'downloadSources': download_sources})


def capture(now=None):
    _, ledger = paths()
    if not ledger.exists():
        return {'status': 'disabled', 'reason': '尚未啟用每日留存'}
    chips = pool._load_all_chips(str(Path(datastore.DB_PATH).parent / 'chip_history'))
    # 七十根僅限制新增訊號；既有事件仍須取得目前可用行情核對成熟度。
    with closing(sqlite3.connect(ledger.resolve().as_uri() + '?mode=ro', uri=True, timeout=1)) as ledger_conn:
        ledger_conn.execute('PRAGMA query_only=ON')
        ledger_conn.execute('BEGIN')
        pending = {row[0] for row in ledger_conn.execute(
            'SELECT DISTINCT e.symbol FROM daily_events e WHERE '
            '(SELECT count(*) FROM daily_outcomes o WHERE o.event_id=e.id)<2')}
    with datastore.read_snapshot() as conn:
        benchmark = ss.normalize_bars(datastore.get_bars_bulk(['^TWII'], connection=conn).get('^TWII') or [])
        codes = sorted(set(datastore.list_symbols('TW', ss.MIN_BARS, connection=conn)) | pending)
        series = pool.iter_datastore('TW', symbols=codes, connection=conn) if codes else ()
        return daily.capture(ledger, series, benchmark, chips, now=now)


def ledger_health_path():
    return Path(datastore.DB_PATH).parent / 'stock_ledger_health.json'


def _record_ledger_health(health, now, notify):
    """保存留存狀態供 /health 顯示；停擺只在每日結報時通知，同一原因與交易日一次。

    手動「重算並檢查」與來源更新後的檢查只更新狀態，不傳送通知。"""
    path = str(ledger_health_path())
    last = load_json(path, default={}, expected_type=dict).get('lastAlert')
    state = {**health, 'checkedAt': now.isoformat(), 'lastAlert': last}
    atomic_write_json(path, state, backup=True)
    if not notify or health['state'] != 'stalled' or (last or {}).get('key') == health['alertKey']:
        return
    import alert_daemon
    config = alert_daemon.load_config()
    # 失敗的通道由既有待送匣重試；推播總開關關閉時只在畫面標示。
    delivery = (alert_daemon.deliver(config, '⚠️ ' + health['summary'], subject='前瞻留存停擺', source='stock_ledger')
                if config.get('enabled') else {'status': 'disabled'})
    state['lastAlert'] = {'key': health['alertKey'], 'at': now.isoformat(), 'status': delivery['status']}
    atomic_write_json(path, state, backup=True)


def ledger_health_job(now=None):
    """/health 背景任務列：只讀上次檢查留下的狀態，不重驗帳本。"""
    state = load_json(str(ledger_health_path()), default={}, expected_type=dict)
    if not state:
        return {'running': False, 'phase': '尚未檢查', 'alert': False, 'note': '每日 20:40 結報後顯示。'}
    now = now or datetime.now(ss._TZ['TW'])
    # 每天（含休市）都會結報；超過一天沒檢查，代表背景檢查本身停了。
    late = now - datetime.fromisoformat(state['checkedAt']) > timedelta(hours=26) and state['state'] != 'disabled'
    phase = {'stalled': '停擺', 'missed': '最近一日缺漏', 'gaps': '有缺口', 'ok': '正常',
             'accumulating': '累積中', 'disabled': '未啟用'}[state['state']]
    return {'running': False, 'phase': '逾時未檢查' if late else phase, 'alert': late or state['state'] == 'stalled',
            'note': ('最近檢查 ' + state['checkedAt'][:16].replace('T', ' ') + '；' if late else '') + state['summary'],
            'checkedAt': state['checkedAt'], 'lastAlert': state.get('lastAlert')}


def check_evidence(*, recalculate=False, nightly_day=None, now=None, errors=None):
    """同一佇列內執行，報告失敗會留存；不啟動外部擷取。"""
    import 證據限制回報 as reports
    now = now or datetime.now(ss._TZ['TW'])
    if now.tzinfo is None:
        raise ValueError('回報時間須含時區')
    now = now.astimezone(ss._TZ['TW'])
    errors = list(errors or [])
    cache_file = str(Path(datastore.DB_PATH).parent / 'stock_signal_pooled_stats.json')
    try:
        if recalculate:
            pool.refresh('TW', chip_dir=str(Path(datastore.DB_PATH).parent / 'chip_history'), cache_file=cache_file)
            import stock_signals_routes
            stock_signals_routes.clear_cache()
    except Exception as exc:
        errors.append('本機研究重算失敗：' + type(exc).__name__ + '；保留上次結果並標示此次失敗。')
    cached = pool.load_cached('TW', cache_file=cache_file)
    sources = schedule_status()['lastSources']
    health = None
    try:
        with datastore.read_snapshot() as conn:
            inv, sessions = reports.collect_inventory(conn, now)
        health = reports.ledger_health(paths()[1], sources, now)
        observations = reports.forward_status(paths()[1], sessions)
        revisions = datastore.source_revision_status()
    except Exception as exc:
        errors.append('本機證據讀取失敗：' + type(exc).__name__)
        inv, observations, revisions = {}, {}, {}
    report = reports.build_report(cached, inv, observations, sources, revisions,
                                  now=now, errors=errors, ledger=health)
    if nightly_day:
        report['scheduledDay'] = nightly_day
    report_id = reports.save_report(report_path(), report, nightly_day=nightly_day)
    if health:
        try:
            _record_ledger_health(health, now, notify=bool(nightly_day))
        except Exception:
            # 報告已留存；狀態或通知失敗要看得到，下次結報再試。
            import logging
            logging.getLogger(__name__).exception('留存狀態或停擺通知未完成')
    if report['execution'] == 'failed':
        raise RuntimeError('證據檢查未通過，失敗原因已留存在報告 ' + str(report_id))
    return {'status': 'completed', 'reportId': report_id, 'externalCalls': 0}


def submit_evidence():
    return job_queue.submit(REPORT_JOB, lambda: check_evidence(recalculate=True), meta={'externalCalls': 0},
                            timeout=SOURCES_TIMEOUT_SECONDS)


def report_tick(current):
    """每日本機結報，休市照常報告；中斷未留下結報時，下次檢查可補執行。"""
    import 證據限制回報 as reports
    if (current.hour, current.minute) < reports.NIGHTLY_AT:
        return False
    last = reports.read_reports(report_path())
    if last.get('nightlyDay') == current.date().isoformat():
        return False
    return job_queue.submit(REPORT_JOB, lambda: check_evidence(nightly_day=current.date().isoformat()),
                            meta={'externalCalls': 0, 'sessionDate': current.date().isoformat()},
                            timeout=SOURCES_TIMEOUT_SECONDS).get('queued', False)


def observation_tick(current):
    """當日留存還沒完成時補執行一次；排程啟用時，來源沒有新變動就不重跑，每天只留一筆等待收據。"""
    last = daily.status(paths()[1]).get('lastRun') or {}
    today = current.date().isoformat()
    if last.get('sessionDate') == today and last.get('status') in ('completed', 'closed'):
        return False
    config = schedule_status()
    if config['enabled']:
        if job_queue.is_busy('stock-daily-sources'):
            return False  # 來源更新結束時會自己留存。
        if last.get('sessionDate') == today:
            attempts = load_json(str(Path(datastore.DB_PATH).parent / 'stock_daily_attempts.json'), default={}, expected_type=dict)
            # 時段收據也算變動：來源更新中途失敗時沒有執行留存，要靠這裡補一次。
            changes = [item['queuedAt'] for key, item in attempts.items() if key.startswith(today + '/')]
            if config['lastSources'].get('updatedAt'):
                changes.append(config['lastSources']['updatedAt'])
            captured = datetime.fromisoformat(last['asOf'])
            if not any(datetime.fromisoformat(value) > captured for value in changes):
                return False
    return job_queue.submit('stock-daily-observation', capture, meta={'externalCalls': 0},
                            timeout=SOURCES_TIMEOUT_SECONDS).get('queued', False)


def start_daemon():
    global _thread
    if not paths()[1].exists() or (_thread and _thread.is_alive()):
        return
    def loop():
        while True:
            current = datetime.now(ss._TZ['TW'])
            # 年度日曆排最前面：缺口追補與每日排程都要先有日曆才判斷得出交易日。
            try:
                calendar_tick(current)
            except Exception:
                import logging
                logging.getLogger(__name__).exception('官方年度開休市日曆檢查失敗')
            try:
                report_tick(current)
            except Exception:
                import logging
                logging.getLogger(__name__).exception('每日證據結報檢查失敗')
            try:
                catch_up_tick(current)
            except Exception:
                import logging
                logging.getLogger(__name__).exception('全市場日線缺口追補檢查失敗')
            if current.weekday() < 5 and 14 <= current.hour < 21:
                try:
                    schedule_tick(current)
                    observation_tick(current)
                except Exception:
                    # 保留排程階段失敗；不能因背景 thread 無輸出就誤判仍正常。
                    import logging
                    logging.getLogger(__name__).exception('每日個股排程檢查失敗')
            time.sleep(600)
    _thread = threading.Thread(target=loop, name='stock-daily-observation', daemon=True)
    _thread.start()
