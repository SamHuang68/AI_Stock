#!/usr/bin/env python3
"""Stock Terminal local server — ThreadingHTTPServer + worker pool + LRU cache."""
import os, json, math, urllib.request, urllib.error, socketserver, glob, time, subprocess, sys, csv, io, uuid
from http.server import HTTPServer, SimpleHTTPRequestHandler
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import OrderedDict
from urllib.parse import urlparse, parse_qs, unquote, quote
import threading

# Compatibility for legacy test and launcher paths that place ``server/`` at
# the front of ``sys.path`` and then import this file as top-level ``server``.
# Without a package search path that one import poisons ``sys.modules`` and
# later, valid imports such as ``server.deadline`` fail during full-suite
# discovery.  Keep the single-file HTTP entrypoint working while exposing its
# sibling modules through one stable package identity.
if __name__ == 'server' and not globals().get('__path__'):
    __path__ = [os.path.dirname(os.path.abspath(__file__))]

try:
    import alert_daemon
except Exception as _e:
    alert_daemon = None
    print('[alert] daemon import failed:', _e)
try:
    import etf_report
except Exception as _e:
    etf_report = None
    print('[etf-report] etf_report unavailable — using etf_report_lite (no pandas)')
try:
    import watch_daemon
except Exception as _e:
    watch_daemon = None
    print('[watch] daemon import failed:', _e)
try:
    import ai_local
except Exception as _e:
    ai_local = None
    print('[ai-local] module import failed:', _e)

from ai_api import (
    anthropic_messages as _anthropic_messages,
    load_ai_key as _load_ai_key,
)
from ai_routes import AiRoutesMixin
from 研究工作流路由 import ResearchWorkflowRoutesMixin
from 研究整合路由 import ResearchIntegrationRoutesMixin
from etf_api import (
    etf_history_status,
    find_etf_dir,
    list_etf_files,
)
from etf_routes import EtfRoutesMixin
from conditional_expectation_routes import ConditionalExpectationRoutesMixin
from peak_observation_routes import PeakObservationRoutesMixin
from peak_observation_100d_routes import PeakObservation100dRoutesMixin
from touxin_5d_routes import Touxin5dRoutesMixin
from stock_signals_routes import StockSignalsRoutesMixin
from shadow_multifactor_routes import ShadowMultifactorRoutesMixin
from decision_routes import DecisionRoutesMixin
from features_routes import FeaturesRoutesMixin
from overnight_intraday_routes import OvernightIntradayRoutesMixin
from options_routes import OptionsRoutesMixin
from pulse_routes import PulseRoutesMixin
from pulse_updates import PulseUpdates
from quote_api import (
    VALID_INTERVALS,
    VALID_RANGES,
    normalize_symbol,
    validate_interval,
    validate_range,
)
from 更新路由 import UpdateRoutesMixin, configure_updates, coordinator as _update_coordinator
from pulse_layout import pulse_layout_probe
from pulse_runtime import pulse_extras_pool as _pulse_extras_pool, pulse_side_pool as _pulse_side_pool, pulse_quote_pool as _pulse_quote_pool
import breadth_build as _breadth_build
import pulse_global as _pulse_global
import pulse_orchestration as _pulse_orchestration
from lru_cache import LRUCache
from source_health import (
    HEALTH as _SRC_HEALTH,
    CB_THRESHOLD as _SRC_CB_THRESHOLD,
    SourceBreakerOpen,
    breaker_open as _src_breaker_open,
    fetch_json as _src_fetch_json,
    record as _src_record,
    snapshot as _src_snapshot,
)
from market_contract import attach_quote_contract, cumulative_volume_contract
from log_once import log_once
from exchange_source_dates import marketflow_payload, marketflow_cache_key, taipei_today, txf_timestamp, txf_timestamp_check
from market_routes import market_snapshot, twse_mis_observation, twse_mis_stock_quote, quote_observation, guard_tw_quote
from http_boundary import BodyReadError, close_rejected_body, is_local_host_header, is_same_local_origin, read_json_body
from atomic_store import StoreCorruptError, atomic_write_json, load_json
from runtime_revision import RUNTIME_COMMIT
import atomic_store as _atomic_store
from deadline import BoundedExecutor, collect_named
from focus_cache import FocusScanCache
from keystats_resolution import should_retry_tw_keystats_as_otc as _should_retry_tw_keystats_as_otc

HOST = os.environ.get('ST_HOST', '127.0.0.1').strip() or '127.0.0.1'
try:
    PORT = int(os.environ.get('ST_PORT', '18432'))
except (TypeError, ValueError):
    PORT = 18432
# External data requests are I/O-bound, so use a modestly oversubscribed pool.
MAX_WORKERS = max(32, (os.cpu_count() or 16) * 2)
LRU_MAX = 20000

ARCHIFY_DOCUMENT_PREFIX = '/assets/docs/archify/'
ARCHIFY_DOCUMENT_CSP = (
    "default-src 'none'; "
    "script-src 'unsafe-inline'; "
    "style-src 'unsafe-inline'; "
    "img-src data: blob:; "
    "media-src blob:; "
    "font-src 'self' data:; "
    "connect-src 'none'; "
    "worker-src 'none'; "
    "frame-src 'none'; "
    "object-src 'none'; "
    "base-uri 'none'; "
    "form-action 'none'; "
    "frame-ancestors 'none'"
)


def _is_archify_document_path(value):
    """Match only the delivered standalone Archify HTML documents."""
    try:
        path = unquote(urlparse(str(value or '')).path).replace('\\', '/')
    except Exception:
        return False
    return path.startswith(ARCHIFY_DOCUMENT_PREFIX) and path.lower().endswith('.html')

# ── 專案根目錄 ──
# 凍結成 .exe(PyInstaller)時用 exe 所在資料夾;一般執行(server/ 下)時用其上一層。
if getattr(sys, 'frozen', False):
    _BASE = os.path.dirname(sys.executable)
else:
    _BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import data_paths


def _breadth_trace(event, **fields):
    _breadth_build.breadth_trace(_BASE, event, **fields)


def _keystats_trace(event, **fields):
    """Persist sanitized market-cap acquisition transitions for one symbol."""
    try:
        path = str(data_paths.log_path('keystats_trace.jsonl', code_root=_BASE))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        allowed = (
            'correlationId', 'symbol', 'cache', 'source', 'hasPrice',
            'hasShares', 'hasMarketCap', 'resolved', 'error', 'elapsedMs',
        )
        row = {'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'event': event}
        row.update({k: fields.get(k) for k in allowed if k in fields})
        from jsonl_trace import append_jsonl
        append_jsonl(path, row, max_bytes=128 * 1024, tail_lines=300)
    except Exception:
        pass


def _fundamental_trace(event, **fields):
    """Persist a bounded trace for market classification and model resolution."""
    try:
        path = str(data_paths.log_path('fundamental_trace.jsonl', code_root=_BASE))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        allowed = (
            'correlationId', 'symbol', 'market', 'kind', 'model', 'source',
            'cache', 'score', 'sampleCount', 'hasRevenue', 'hasIncome',
            'stateBefore', 'stateAfter', 'error', 'elapsedMs',
            'dataset', 'url', 'finalUrl', 'method', 'httpStatus', 'contentType', 'bytes',
        )
        row = {'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'event': event}
        row.update({k: fields.get(k) for k in allowed if k in fields})
        from jsonl_trace import append_jsonl
        append_jsonl(path, row, max_bytes=128 * 1024, tail_lines=300)
    except Exception:
        pass


def _ui_route_trace(row):
    """Persist sanitized UI route transitions for click-to-panel debugging."""
    try:
        allowed = (
            'ts', 'event', 'correlationId', 'from', 'to', 'renderedRoute', 'label',
            'current', 'ceiling', 'floor', 'currentSource', 'levelsSource', 'state',
            'elapsedMs',
        )
        clean = {k: str((row or {}).get(k) or '')[:120] for k in allowed}
        clean['serverTs'] = time.strftime('%Y-%m-%dT%H:%M:%S')
        path = str(data_paths.log_path('ui_route_trace.jsonl', code_root=_BASE))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        from jsonl_trace import append_jsonl
        append_jsonl(path, clean, max_bytes=128 * 1024, tail_lines=300)
    except Exception:
        pass


def _is_tooling_python(exe_path=None):
    """Heuristic: interpreter lives under an agent/tooling venv (not a ban list).

    Launchers must pin an absolute Stock Python path; server does NOT refuse to
    start for Hermes/etc. — that was treating a script bug as a product ban.
    /health still reports the flag for diagnostics.
    """
    p = (exe_path or sys.executable or '').replace('/', '\\').lower()
    needles = (
        'hermes',
        'hermes-agent',
        '\\cursor\\agent',
        'antigravity',
    )
    return any(n in p for n in needles)


def _is_blocked_python(exe_path=None):
    """Deprecated alias — kept for /health clients; never used to exit."""
    return _is_tooling_python(exe_path)


def _pulse_layout_probe():
    """Boot/health helper: tip layout probe rooted at repo _BASE."""
    return pulse_layout_probe(_BASE)



def _boot_trace(msg):
    """Always-on boot breadcrumb — survives blank Hermes consoles (no stdout)."""
    line = time.strftime('%Y-%m-%d %H:%M:%S') + ' | ' + str(msg)
    try:
        log_dir = str(data_paths.log_path(code_root=_BASE))
        os.makedirs(log_dir, exist_ok=True)
        with open(os.path.join(log_dir, 'SERVER_BOOT.txt'), 'a', encoding='utf-8') as fh:
            fh.write(line + '\n')
            fh.flush()
    except Exception:
        pass
    try:
        print(line, flush=True)
    except Exception:
        pass


# ── Chip history (v3.8): 每日法人籌碼快照，用於連續買賣超天數 ──
CHIP_HISTORY_PATH = str(data_paths.data_path('chip_history', code_root=_BASE))

# v3.9 P3: 畫線雲端記憶 — 存 draw_store.json {sym: [obj,...]}（gitignore）
DRAW_STORE_FILE = str(data_paths.data_path('draw_store.json', code_root=_BASE))
_draw_lock = threading.Lock()
def _load_draw_store():
    try:
        return load_json(DRAW_STORE_FILE, default={}, expected_type=dict)
    except StoreCorruptError as exc:
        print('[draw-store] unavailable:', type(exc).__name__)
        return {}
def _save_draw_store(d):
    atomic_write_json(DRAW_STORE_FILE, d, backup=True, private=True, indent=None)

# v3.9 P4: 總經數據 — FRED 優先；台灣家用／雲端常連不上 → Yahoo／BLS／NY Fed／本地 seed 備援。
_macro_cache = {}   # {series_key: payload_bytes}


def _macro_cache_invalidate(series_key=None):
    """清掉 _macro_cache：指定序列（鍵為 '<series>:<years>:<yyyymmdd>'）或全部。"""
    if series_key is None:
        _macro_cache.clear()
        return
    prefix = f'{series_key}:'
    for key in [k for k in list(_macro_cache) if k.startswith(prefix)]:
        _macro_cache.pop(key, None)
_macro_fail_until = {}  # series_key -> unix ts；失敗後短暫跳過，避免 /pulse 反覆卡死
# seed/fallback/symbol 對齊 macro_track._resolve_series_points
MACRO_SERIES = {
    'us10y':            {'p': 'fred', 'id': 'DGS10', 'label': '美國10年期公債殖利率', 'unit': '%',
                         'seed': 'us10y.csv', 'fallback': 'h15_10y', 'symbol': '^TNX',
                         'canonical': 'yahoo', 'seedSource': 'Yahoo ^TNX', 'maxBusinessDays': 2},
    'us2y':             {'p': 'fred', 'id': 'DGS2', 'label': '美國2年期公債殖利率', 'unit': '%',
                         'seed': 'us2y.csv', 'canonical': 'fred', 'seedSource': 'FRED DGS2'},
    'us5y':             {'p': 'yahoo', 'id': '^FVX', 'label': '美國5年期公債殖利率', 'unit': '%',
                         'seed': 'us5y.csv', 'symbol': '^FVX', 'adjOptional': True, 'canonical': 'yahoo_adj', 'seedSource': 'Yahoo ^FVX adj'},
    'us30y':            {'p': 'yahoo', 'id': '^TYX', 'label': '美國30年期公債殖利率', 'unit': '%',
                         'seed': 'us30y.csv', 'symbol': '^TYX', 'adjOptional': True, 'canonical': 'yahoo_adj', 'seedSource': 'Yahoo ^TYX adj'},
    'us_tbill_3m':      {'p': 'yahoo', 'id': '^IRX', 'label': '美國3個月國庫券殖利率', 'unit': '%',
                         'seed': 'us_tbill_3m.csv', 'symbol': '^IRX', 'adjOptional': True, 'canonical': 'yahoo_adj', 'seedSource': 'Yahoo ^IRX adj'},
    'spread10y2y':      {'p': 'fred', 'id': 'T10Y2Y', 'label': '美10Y-2Y利差(倒掛<0)', 'unit': '%',
                         'seed': 'spread10y2y.csv', 'canonical': 'fred', 'seedSource': 'FRED T10Y2Y'},
    'us_cpi':           {'p': 'fred', 'id': 'CPIAUCSL', 'label': '美國CPI指數', 'unit': '',
                         'cadence': 'monthly', 'maxCalendarDays': 75},
    'us_cpi_yoy':       {'p': 'fred', 'id': 'CPALTT01USM659N', 'label': '美國CPI年增率(YoY)', 'unit': '%',
                         'seed': 'us_cpi_yoy.csv', 'fallback': 'bls_cpi_yoy',
                         'canonical': 'bls_cpi_yoy', 'seedSource': 'BLS CPI-U NSA YoY',
                         'cadence': 'monthly', 'maxCalendarDays': 75},
    'fedfunds':         {'p': 'fred', 'id': 'FEDFUNDS', 'label': '美國聯邦基金利率', 'unit': '%',
                         'seed': 'fedfunds.csv', 'fallback': 'nyfed_effr',
                         'canonical': 'nyfed_effr', 'seedSource': 'NY Fed EFFR', 'maxBusinessDays': 3},
    'unrate':           {'p': 'fred', 'id': 'UNRATE', 'label': '美國失業率', 'unit': '%',
                         'seed': 'unrate.csv', 'fallback': 'bls_unrate',
                         'canonical': 'bls_unrate', 'seedSource': 'BLS UNRATE',
                         'cadence': 'monthly', 'maxCalendarDays': 75},
    'move':             {'p': 'yahoo', 'id': '^MOVE', 'label': 'MOVE 美債波動指數', 'unit': '',
                         'seed': 'move.csv', 'symbol': '^MOVE', 'adjOptional': True, 'canonical': 'yahoo_adj', 'seedSource': 'Yahoo ^MOVE adj'},
    'vix':              {'p': 'yahoo', 'id': '^VIX', 'label': 'VIX 恐慌指數', 'unit': '',
                         'seed': 'vix.csv', 'symbol': '^VIX', 'adjOptional': True, 'canonical': 'yahoo_adj', 'seedSource': 'Yahoo ^VIX adj'},
    'dxy':              {'p': 'yahoo', 'id': 'DX-Y.NYB', 'label': '美元指數 DXY', 'unit': '',
                         'seed': 'dxy.csv', 'symbol': 'DX-Y.NYB', 'adjOptional': True, 'canonical': 'yahoo_adj', 'seedSource': 'Yahoo DXY adj'},
    'wti':              {'p': 'yahoo', 'id': 'CL=F', 'label': 'WTI 原油', 'unit': 'USD',
                         'seed': 'wti.csv', 'symbol': 'CL=F', 'adjOptional': True, 'canonical': 'yahoo_adj', 'seedSource': 'Yahoo CL=F adj'},
    'gold':             {'p': 'yahoo', 'id': 'GC=F', 'label': '黃金期貨', 'unit': 'USD',
                         'seed': 'gold.csv', 'symbol': 'GC=F', 'adjOptional': True, 'canonical': 'yahoo_adj', 'seedSource': 'Yahoo GC=F adj'},
    'copper':           {'p': 'yahoo', 'id': 'HG=F', 'label': '銅期貨', 'unit': 'USD',
                         'seed': 'copper.csv', 'symbol': 'HG=F', 'adjOptional': True, 'canonical': 'yahoo_adj', 'seedSource': 'Yahoo HG=F adj'},
    'btc':              {'p': 'yahoo', 'id': 'BTC-USD', 'label': '比特幣', 'unit': 'USD',
                         'seed': 'btc.csv', 'symbol': 'BTC-USD', 'adjOptional': True, 'canonical': 'yahoo_adj', 'seedSource': 'Yahoo BTC-USD adj'},
    'baml_ig':          {'p': 'fred', 'id': 'BAMLCC0A0CMTRIV', 'label': 'LQD 投資級債 ETF 還原收盤', 'unit': 'USD',
                         'seed': 'baml_ig.csv', 'fallback': 'yahoo_adj', 'symbol': 'LQD',
                         'canonical': 'yahoo_adj', 'seedSource': 'Yahoo LQD adj', 'maxBusinessDays': 2},
    'baml_hy':          {'p': 'fred', 'id': 'BAMLHY0A0HYMTRIV', 'label': 'HYG 高收益債 ETF 還原收盤', 'unit': 'USD',
                         'seed': 'baml_hy.csv', 'fallback': 'yahoo_adj', 'symbol': 'HYG',
                         'canonical': 'yahoo_adj', 'seedSource': 'Yahoo HYG adj', 'maxBusinessDays': 2},
    'tw_discount_rate': {'p': 'fred', 'id': 'INTDSRTWM193N', 'label': '台灣央行重貼現率', 'unit': '%'},
    # CBC 利率走廊（種子／官網；FRED INTDSRTWM193N 已 404）
    # 央行政策利率是階梯函數（理監事會一季一次），資料列是「最後一次抓取日」向前填補。
    # 以每日序列的 2 個營業日判斷，利率沒變也會在抓取後第 3 個營業日被標成過期；改以約一季為準。
    'tw_discount':      {'p': 'cbc',  'id': 'discount', 'label': '台灣重貼現率', 'unit': '%',
                         'cadence': 'monthly', 'maxCalendarDays': 100},
    'tw_secured_rate':  {'p': 'cbc',  'id': 'secured', 'label': '台灣擔保放款融通利率', 'unit': '%',
                         'cadence': 'monthly', 'maxCalendarDays': 100},
    'tw_short_rate':    {'p': 'cbc',  'id': 'short', 'label': '台灣短期融通利率', 'unit': '%',
                         'cadence': 'monthly', 'maxCalendarDays': 100},
    'tw_cpi':           {'p': 'twcpi', 'label': '台灣CPI指數', 'unit': '', 'cadence': 'monthly', 'maxCalendarDays': 75},
    # 資料列標在當月 1 日、約於次月 27 日公布：下一期公布前一天，最新一列已距今約 88 天（31＋27＋30），75 天會每月誤報約 12 天
    'tw_light':         {'p': 'ndc', 'label': '台灣景氣對策信號(分數)', 'unit': '分', 'cadence': 'monthly', 'maxCalendarDays': 100},
}

# 國際頁「經濟指標」預設清單（順序即顯示順序）
MACRO_ECONOMY_KEYS = (
    'fedfunds', 'us10y', 'us5y', 'us30y', 'us_tbill_3m',
    'unrate', 'us_cpi_yoy', 'vix', 'move', 'dxy',
    'wti', 'gold', 'copper', 'btc',
    'baml_hy', 'tw_discount',
)

def _fetch_fred_csv(series_id, cosd, timeout=8, retries=1):
    """FRED 免 key CSV：https://fred.stlouisfed.org/graph/fredgraph.csv?id=ID&cosd=YYYY-MM-DD
       回 [{date, value}]；缺值以 '.' 表示，略過。
       timeout/retries 可調：/pulse 路徑用短逾時，避免單源拖垮總覽刷新。
       若 macro_track 已熔斷 FRED，直接跳過避免空等。"""
    try:
        import macro_track as _mt
        if _mt.fred_circuit_open():
            return []
    except Exception:
        pass
    url = f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}&cosd={cosd}'
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'text/csv'})
    text = None
    last_err = None
    attempts = max(1, int(retries or 1))
    to = max(2.0, float(timeout or 8))
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=to) as resp:
                text = resp.read().decode('utf-8', 'replace')
            break
        except Exception as e:
            last_err = e
            if attempt + 1 < attempts:
                time.sleep(0.35 * (attempt + 1))
    if text is None:
        # 通知 macro_track 熔斷，後續改走備援
        try:
            import macro_track as _mt
            _mt._FRED_CIRCUIT_OPEN = True
            _mt._FRED_CIRCUIT_REASON = f'{type(last_err).__name__}: {last_err}'
        except Exception:
            pass
        raise last_err if last_err else RuntimeError('fred fetch failed')
    pts = []
    for ln in text.splitlines()[1:]:           # 跳過表頭
        parts = ln.split(',')
        if len(parts) < 2:
            continue
        d, v = parts[0].strip(), parts[1].strip()
        if not d or v in ('.', ''):
            continue
        try:
            pts.append({'date': d, 'value': float(v)})
        except Exception:
            pass
    return pts


def _macro_today():
    # /macro/<series>、_macro_latest 都先呼叫這個；macro_track 匯入失敗時，tw_cpi／tw_light 這些
    # 根本不需要 macro_track 的序列也會跟著 500。匯入失敗就用共用的台北日。
    try:
        from macro_track import _taipei_today
        return _taipei_today()
    except Exception:
        return taipei_today()


def _macro_resolve_points(series_key, years=10, force_live=False):
    """統一解析 MACRO_SERIES：FRED／Yahoo／CBC／種子／BLS／NY Fed 備援。
       回 (points, source_note)。"""
    spec = MACRO_SERIES.get(series_key)
    if not spec:
        return [], 'unknown'
    years = max(1, min(30, int(years or 10)))
    prov = spec.get('p')
    try:
        import macro_track as mt
    except Exception as e:
        mt = None
        print('[macro] import macro_track', e)

    if spec.get('canonical') and mt is None:
        return [], f'canonical:{spec["canonical"]} · 指定來源解析器不可用'

    # Yahoo 直連（含 seed 合併）
    if prov == 'yahoo' and mt is not None:
        symbol = spec.get('symbol') or spec.get('id')
        s = {
            'source': 'yahoo',
            'symbol': symbol,
            'seed': spec.get('seed'),
            'fallback': spec.get('fallback') or 'yahoo',
            'canonical': spec.get('canonical'),
            'seedSource': spec.get('seedSource') or f'Yahoo {symbol}',
            'cadence': spec.get('cadence', 'daily'),
            'maxBusinessDays': spec.get('maxBusinessDays', 2),
            'maxCalendarDays': spec.get('maxCalendarDays'),
        }
        pts, note = mt._resolve_series_points(s, years, force_live=force_live)
        return mt._filter_years(pts, years), note or f"Yahoo {s.get('symbol')}"

    # FRED + seed/fallback（macro_track 路徑：種子秒開，force_live 才打網）
    if prov == 'fred' and mt is not None and (spec.get('seed') or spec.get('fallback') or spec.get('symbol')):
        s = {
            'source': 'fred',
            'fred': spec.get('id'),
            'seed': spec.get('seed'),
            'fallback': spec.get('fallback'),
            'symbol': spec.get('symbol'),
            'canonical': spec.get('canonical'),
            'seedSource': spec.get('seedSource'),
            'cadence': spec.get('cadence', 'daily'),
            'maxBusinessDays': spec.get('maxBusinessDays', 2),
            'maxCalendarDays': spec.get('maxCalendarDays'),
        }
        pts, note = mt._resolve_series_points(s, years, force_live=force_live)
        if pts:
            return mt._filter_years(pts, years), note
        # 只有未指定 canonical 的舊序列可走同量尺 Yahoo 後備；
        # 固定來源序列若不可用，必須保留 unavailable，不得改抓未還原收盤。
        if spec.get('symbol') and not spec.get('canonical'):
            ypts = mt._yahoo_closes(spec['symbol'], years=years)
            if ypts:
                return mt._filter_years(ypts, years), f"Yahoo {spec['symbol']}"
        return [], note or 'empty'

    # 既有專屬來源
    if prov == 'twcpi':
        pts = _fetch_tw_cpi(max(12, years * 12))
        return pts, ('主計總處 PXWeb' if pts else 'twcpi-empty')
    if prov == 'ndc':
        pts = _fetch_tw_light()
        return pts, ('國發會 NDC' if pts else 'ndc-empty')
    if prov == 'cbc':
        if mt is None:
            return [], 'cbc-no-mt'
        cbc = mt.load_cbc_daily()
        key = spec.get('id') or series_key
        pts = cbc.get(key, [])
        if mt:
            pts = mt._filter_years(pts, years)
        return pts, ('CBC' if pts else 'cbc-empty')

    # 純 FRED（無 seed）
    if prov == 'fred':
        from datetime import date as _date, timedelta as _td
        cosd = (taipei_today() - _td(days=years * 366)).strftime('%Y-%m-%d')
        try:
            pts = _fetch_fred_csv(spec['id'], cosd, timeout=3, retries=1)
            return pts, (f'FRED {spec["id"]}' if pts else 'fred-empty')
        except Exception as e:
            return [], f'fred-fail:{e}'
    return [], 'unsupported'


def _macro_payload(series_key, years=10, force_live=False):
    spec = MACRO_SERIES.get(series_key) or {}
    pts, note = _macro_resolve_points(series_key, years=years, force_live=force_live)
    if force_live:
        # 更新可能已改寫／驗證種子：先前以「未驗證／過期」快取的 payload 不能再被讀到
        # （否則同步成功後，要等台北日換日才會看到新狀態）。
        _macro_cache_invalidate(series_key)
    last_date = pts[-1].get('date') if pts else None
    freshness = {'freshness': 'unknown', 'age': None, 'maxAge': None}
    if pts:
        try:
            import macro_track as mt
            freshness = mt.series_freshness(last_date, spec)
            if 'unverified' in str(note):
                freshness['freshness'] = 'unknown'
        except Exception:
            pass
    out = {
        'series': series_key,
        'label': spec.get('label') or series_key,
        'unit': spec.get('unit') or '',
        'points': pts,
        'source': note if pts and not str(note).startswith('seed:') else (note if pts else None),
        'note': None if pts else (note or '無資料'),
        'lastDate': last_date,
        'refreshError': note if force_live and (
            str(note).startswith(('refresh-', 'seed:', 'canonical:')) or note == 'invalid-live'
        ) else None,
        **freshness,
    }
    if pts and str(note).startswith('seed:'):
        out['source'] = note
        out['note'] = '目前使用本機種子／快取；按同步可嘗試線上更新'
        if 'unverified' in str(note):
            out['note'] = '種子來源未驗證；按同步以指定來源重建，未驗證前不視為可發布快照'
    if out.get('freshness') == 'stale':
        age_unit = '個平日' if out.get('ageUnit') == 'business_day' else '個日曆日'
        out['note'] = (
            f'資料已過期：資料日 {last_date}，'
            f'已相隔 {out.get("age")} {age_unit}'
        )
    elif out.get('freshness') == 'invalid_future':
        out['note'] = f'資料日異常：{last_date} 晚於台北今日'
    return out


def _macro_economy_snapshot(years=5, force_live=False):
    """國際頁經濟指標一次回傳最新值。"""
    items = []
    for key in MACRO_ECONOMY_KEYS:
        if key not in MACRO_SERIES:
            continue
        payload = _macro_payload(key, years=years, force_live=force_live)
        pts = payload.get('points') or []
        last = pts[-1] if pts else None
        prev = pts[-2] if len(pts) >= 2 else None
        chg = None
        if last and prev and prev.get('value') is not None:
            try:
                chg = float(last['value']) - float(prev['value'])
            except Exception:
                chg = None
        items.append({
            'key': key,
            'label': payload.get('label'),
            'unit': payload.get('unit') or '',
            'value': None if not last else last.get('value'),
            'date': None if not last else last.get('date'),
            'prevValue': None if not prev else prev.get('value'),
            'change': None if chg is None else round(chg, 4),
            'source': payload.get('source'),
            'ok': bool(
                last and last.get('value') is not None
                and payload.get('freshness') == 'fresh'
                and not (force_live and payload.get('refreshError'))
            ),
            'note': payload.get('note'),
            'refreshError': payload.get('refreshError'),
            'freshness': payload.get('freshness'),
            'age': payload.get('age'),
            'ageUnit': payload.get('ageUnit'),
            'maxAge': payload.get('maxAge'),
        })
    ok_n = sum(1 for x in items if x.get('ok'))
    refresh_errors = [x['key'] + ': ' + x['refreshError'] for x in items if x.get('refreshError')]
    return {
        'ok': ok_n > 0 and not (force_live and refresh_errors),
        'refreshErrors': refresh_errors,
        'years': years,
        'updatedAt': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'counts': {'total': len(items), 'ok': ok_n},
        'items': items,
        'hint': 'FRED 不通時自動改 Yahoo／BLS／NY Fed／本機種子',
    }

_macro_debug = {}   # 解析失敗時放樣本，供前端 note 顯示給使用者

def _norm_ym(s):
    """把各種年月格式正規化成 'YYYY-MM-01'。支援 2025M05 / 114M05 / 202505 / 11405(民國) / 114年05月。"""
    s = str(s).strip()
    up = s.upper()
    if 'M' in up:
        try:
            a, b = up.split('M'); y = int(a)
            if y < 1911: y += 1911
            return f'{y:04d}-{int(b):02d}-01'
        except Exception:
            pass
    digits = ''.join(ch for ch in s if ch.isdigit())
    try:
        if len(digits) == 6:                       # YYYYMM
            return f'{int(digits[:4]):04d}-{int(digits[4:6]):02d}-01'
        if len(digits) == 5:                       # 民國 YYYMM (例 11405)
            return f'{1911 + int(digits[:3]):04d}-{int(digits[3:5]):02d}-01'
        if len(digits) == 7:                       # 民國 YYYMMM? 取前3年後2月
            return f'{1911 + int(digits[:3]):04d}-{int(digits[3:5]):02d}-01'
    except Exception:
        return None
    return None

def _http_json(url, timeout=15):
    """對外 JSON：走統一 http_client（連線池／Keep-Alive／退避）。"""
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
        'Accept': 'application/json,text/plain,*/*',
        'Accept-Language': 'zh-TW,zh;q=0.9',
    }
    try:
        import http_client as _hc
    except Exception:
        _hc = None
    if _hc is not None:
        return _hc.fetch_json(url, timeout=timeout, retries=1, headers=headers)
    # 備援：僅在 http_client 無法載入時走舊路徑
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode('utf-8-sig', 'replace'))

def _http_text(url, timeout=15):
    """抓原始文字。政府 CSV 常為 Big5，依序試多種編碼。"""
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
        'Accept': 'text/csv,application/json,text/plain,*/*',
        'Accept-Language': 'zh-TW,zh;q=0.9',
    }
    try:
        import http_client as _hc
    except Exception:
        _hc = None
    if _hc is not None:
        raw = _hc.fetch_bytes(url, timeout=timeout, retries=1, headers=headers)
    else:
        raw = None
        last_err = None
        for attempt in range(2):
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    raw = resp.read()
                break
            except Exception as e:
                last_err = e
                time.sleep(1.2)
        if raw is None:
            raise last_err if last_err else RuntimeError('http_text failed')
    for enc in ('utf-8-sig', 'utf-8', 'big5', 'cp950'):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode('utf-8', 'replace')

def _rows_from_text(text):
    """格式自動偵測：開頭是 [ 或 { → JSON；否則當 CSV(含表頭) 解析成 dict 陣列。"""
    if not text:
        return []
    t = text.lstrip('﻿').strip()
    if t[:1] in '[{':
        try:
            return _flatten_rows(json.loads(t))
        except Exception:
            pass
    try:
        rdr = csv.DictReader(io.StringIO(text))
        return [dict(r) for r in rdr if any((v or '').strip() for v in r.values())]
    except Exception:
        return []

def _flatten_rows(data):
    """把 data.gov.tw / 各式 JSON 攤平成 dict 陣列。"""
    if isinstance(data, list):
        return [r for r in data if isinstance(r, dict)]
    if isinstance(data, dict):
        # 常見包裝：{result:{records:[...]}} / {data:[...]} / {records:[...]}
        for path in (('result', 'records'), ('result', 'distribution'), ('data',), ('records',), ('rows',)):
            cur = data
            ok = True
            for p in path:
                if isinstance(cur, dict) and p in cur:
                    cur = cur[p]
                else:
                    ok = False; break
            if ok and isinstance(cur, list):
                return [r for r in cur if isinstance(r, dict)]
        # 退而求其次：第一個 list 值
        for v in data.values():
            if isinstance(v, list):
                return [r for r in v if isinstance(r, dict)]
        return [data]
    return []

def _pick_field(row, prefer_substrs):
    """回傳第一個 key 含 prefer_substrs 任一子字串的 key。"""
    for sub in prefer_substrs:
        for k in row:
            if sub.lower() in str(k).lower():
                return k
    return None

_DATEK = ('年月', '日期', '時間', '月份', '期間', 'date', 'period', 'yyyymm', 'ym')

def _parse_macro_rows(rows, valkeys, months=0):
    """共用：rows(dict陣列) → [{date,value}]。valkeys=值欄位優先子字串清單(可多組)。"""
    if not rows:
        return [], None
    dk = _pick_field(rows[0], _DATEK)
    vk = None
    for group in valkeys:
        vk = _pick_field(rows[0], group)
        if vk:
            break
    if not dk or not vk:
        return [], f'keys={list(rows[0].keys())[:14]}'
    pts = []
    for r in rows:
        d = _norm_ym(r.get(dk))
        try:
            v = float(str(r.get(vk)).replace(',', '').strip())
        except Exception:
            continue
        if d:
            pts.append({'date': d, 'value': v})
    pts.sort(key=lambda x: x['date'])
    if months and len(pts) > months:
        pts = pts[-months:]
    return pts, (None if pts else f'keys={list(rows[0].keys())[:14]} sample={str(rows[0])[:240]}')

def _fetch_tw_cpi(months=120):
    """台灣 CPI — 政府資料開放平台固定轉導 (GET，格式自動偵測 JSON/CSV)。
       值優先總指數/指數，否則年增率。"""
    urls = ['https://quality.data.gov.tw/dq_download_json.php?nid=8001&md5_url=6b895696ff0a7f14b3017a048a1ad39c',
            'https://quality.data.gov.tw/dq_download_csv.php?nid=8001&md5_url=6b895696ff0a7f14b3017a048a1ad39c']
    last = None
    for url in urls:
        try:
            rows = _rows_from_text(_http_text(url))
            pts, dbg = _parse_macro_rows(rows, [('總指數', 'CPI', '指數'), ('年增率', '漲跌', 'value')], months)
            if pts:
                return pts
            last = dbg or 'empty'
        except Exception as e:
            last = 'ERR ' + str(e)
    _macro_debug['tw_cpi'] = last or '(無回應)'
    return []

def _fetch_tw_light():
    """台灣景氣對策信號(分數) — 國發會開放資料專區 (GET CSV/JSON，格式自動偵測)。
       主：wd.ndc.gov.tw/ndc/opendata/ndc0101.csv；備援：.json、data.gov.tw dataset 6334。"""
    candidates = ['https://wd.ndc.gov.tw/ndc/opendata/ndc0101.csv',
                  'https://wd.ndc.gov.tw/ndc/opendata/ndc0101.json']
    valkeys = [('對策信號分數', '景氣對策信號', '綜合分數', '分數', 'score', 'light')]
    last = None

    def try_urls(urls):
        nonlocal last
        for url in urls:
            try:
                rows = _rows_from_text(_http_text(url))
                pts, dbg = _parse_macro_rows(rows, valkeys)
                if pts:
                    return pts
                last = dbg or 'empty'
            except Exception as e:
                last = 'ERR ' + str(e)
        return None

    # 主來源可用時不再先查中繼資料 API（過去每次都多等一次最長 12 秒）。
    pts = try_urls(candidates)
    if pts:
        return pts
    # 動態備援：data.gov.tw dataset 6334 當前資源
    extra = []
    try:
        meta = _http_json('https://data.gov.tw/api/v2/rest/dataset/6334', timeout=12)
        res = (meta.get('result') if isinstance(meta, dict) else None) or {}
        for d in (res.get('distribution') or res.get('resources') or []):
            u = d.get('resourceDownloadUrl') or d.get('downloadUrl') or d.get('url') or ''
            if u and u not in candidates:
                extra.append(u)
    except Exception:
        pass
    pts = try_urls(extra)
    if pts:
        return pts
    _macro_debug['tw_light'] = last or '(無回應)'
    return []

def _chip_history_record(clean_code, chip_out):
    """逐檔查詢與全市場快照共用來源日契約。"""
    from chip_history_tracker import record_snapshot
    record_snapshot(clean_code, chip_out, CHIP_HISTORY_PATH)


_openapi_ds = {}   # 資料集清單共用快取；成功資料才更新日期
_openapi_meta = {}
_openapi_locks = {}
_openapi_state_lock = threading.Lock()
_REVENUE_DATASETS = ('t187ap05_L', 'tpex:mopsfin_t187ap05_O')

# ── 全台股普通股代號宇集（上市 TWSE + 上櫃 TPEx），當日快取 ──
import re as _re
def _round_px(p):
    """台股價格進位:< NT$50 保留 2 位小數(tick 0.01/0.05),>= 50 進到 1 位
       (高價 tick 較大,自然顯示為整數);順便去除浮點雜訊。"""
    try:
        p = float(p)
    except (TypeError, ValueError):
        return p
    return round(p, 2 if p < 50 else 1)


def _db_screener_arrays(code):
    """v4.0:從本機時序 DB(datastore)取該檔 (closes,highs,lows,vols) 供選股用。
       無資料或不足 70 根 → 回 None,讓呼叫端退回 Yahoo(DB 空時零行為差異)。"""
    try:
        import datastore
        rows = datastore.get_bars(str(code))
    except Exception as exc:
        log_once('screener-db', f'bars for {code} unavailable, falling back to Yahoo:', exc=exc)
        return None
    if not rows or len(rows) < 70:
        return None
    # 缺值切斷指標暖機，不把開高低補成收盤，也不把未知量補成零。
    for i in range(len(rows) - 1, -1, -1):
        if not all(isinstance(v, (int, float)) and math.isfinite(v) and v > 0 for v in rows[i][1:5]) or rows[i][5] is None:
            rows = rows[i + 1:]
            break
    if len(rows) < 70:
        return None
    closes, highs, lows, vols = ([r[k] for r in rows] for k in (4, 2, 3, 5))
    return closes, highs, lows, vols


_TW_UNIVERSE = {'date': None, 'codes': []}
_CODE4 = _re.compile(r'^[1-9]\d{3}$')   # 4 位數普通股；排除 ETF(00xxx)/權證(6 位)


def _extract_tw_stock_codes(rows):
    """只接受交易所具名代號欄位；不從成交價、筆數或日期猜股票代號。"""
    fields = ('Code', 'SecuritiesCompanyCode', '證券代號', '股票代號')
    out = set()
    for row in rows if isinstance(rows, list) else ():
        if not isinstance(row, dict):
            continue
        code = next((str(row[k]).strip() for k in fields if row.get(k)), '')
        if _CODE4.match(code):
            out.add(code)
    return out


def _get_tw_universe():
    from datetime import date as _date
    today = taipei_today().strftime('%Y%m%d')
    if _TW_UNIVERSE['date'] == today and _TW_UNIVERSE['codes']:
        return _TW_UNIVERSE['codes']
    codes = set()

    def _scan(url):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=20) as r:
                arr = json.loads(r.read())
            codes.update(_extract_tw_stock_codes(arr))
        except Exception as e:
            print(f'[universe] scan failed {url}: {e}')

    # 上市（TWSE）所有個股當日行情 → 取代號
    _scan('https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL')
    # 上櫃（TPEx）主板當日收盤
    _scan('https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes')

    out = sorted(codes)
    if out:
        _TW_UNIVERSE['date'] = today
        _TW_UNIVERSE['codes'] = out
    return out

# ── 台股 code → 中文名 對照(快取一天)。Yahoo shortName 多為英文，改顯示中文簡稱 ──
_TW_NAMES = {'date': None, 'map': {}}


def _extract_tw_name_pairs(rows, code_keys, name_keys):
    """只從具名代號／名稱欄位擷取台股名稱，禁止把價格等四位數值誤認成股票代號。"""
    out = {}
    for row in rows if isinstance(rows, list) else ():
        if not isinstance(row, dict):
            continue
        code = next((str(row[k]).strip() for k in code_keys if row.get(k)), '')
        if not _CODE4.match(code):
            continue
        name = next((str(row[k]).strip() for k in name_keys if row.get(k)), '')
        if name and any('一' <= ch <= '鿿' for ch in name):
            out[code] = name
    return out


def _get_tw_names():
    from datetime import date as _date
    today = taipei_today().strftime('%Y%m%d')
    if _TW_NAMES['date'] == today and _TW_NAMES['map']:
        return _TW_NAMES['map']
    
    m = {}
    # ── 本地備份讀取防線 ────────────────────────────────────
    # 優先載入上次成功儲存的名稱對照表，確保即使 OpenAPI 斷連或限流，依然有完整的股票代號可用
    data_dir = str(data_paths.data_root(code_root=_BASE))
    backup_path = os.path.join(data_dir, 'tw_names_backup.json')
    if os.path.exists(backup_path):
        try:
            with open(backup_path, 'r', encoding='utf-8') as f:
                m = json.load(f)
        except Exception:
            pass

    complete = True
    def scan(ds, code_keys, name_keys):
        nonlocal complete
        arr = _openapi_lookup_list(ds)
        complete = complete and _openapi_meta.get(_openapi_dataset(ds), {}).get('status') == 'ok'
        for code, name in _extract_tw_name_pairs(arr, code_keys, name_keys).items():
            if code not in m:
                m[code] = name

    scan('exchangeReport/STOCK_DAY_ALL', ('Code',), ('Name', '名稱', '證券名稱'))
    scan('tpex:tpex_mainboard_daily_close_quotes',
         ('SecuritiesCompanyCode', 'Code', 'CompanyCode', '公司代號'),
         ('CompanyName', 'SecuritiesCompanyName', '公司名稱', '公司簡稱', 'Name', '名稱'))
    for ds in _REVENUE_DATASETS:
        scan(ds, ('公司代號', 'Code'), ('公司名稱', '公司簡稱', 'Name'))

    if m:
        # ── 「只增不減」安全覆寫 ──────────────────────────────
        # 只有在新掃描後的資料總數大於等於舊備份時才寫入，防範部分 API 失敗導致備份檔萎縮
        try:
            old_count = 0
            if os.path.exists(backup_path):
                with open(backup_path, 'r', encoding='utf-8') as f:
                    old_count = len(json.load(f))
            if len(m) >= old_count:
                os.makedirs(data_dir, exist_ok=True)
                atomic_write_json(backup_path, m, backup=True, indent=2)
        except Exception as e:
            print('[names] backup save failed:', e)
            
        _TW_NAMES['date'] = today if complete else None; _TW_NAMES['map'] = m
    return m


def _safe_sym(s: str) -> bool:
    """驗證股票／指數／合成圖代號是否符合單次解碼後的嚴格白名單。"""
    return normalize_symbol(s) is not None


_TXF_STAMP_LOG = {}   # 'night:future' -> 最近一次記錄的 monotonic 秒數


def _txf_note_unverified_stamp(session, stamp, reason, now=None):
    """MIS 報價的 CDate/CTime 驗證失敗時留下原始值與原因（同一場次＋原因每 10 分鐘最多一行）。
    以前這種情況整筆報價被無聲丟掉，從畫面完全看不出是來源格式、日期語意還是時鐘的問題。"""
    key = f'{session}:{reason}'
    now = time.monotonic() if now is None else now
    last = _TXF_STAMP_LOG.get(key)
    if last is not None and now - last < 600:
        return False
    _TXF_STAMP_LOG[key] = now
    print(f"[txf] {session} quote time unverified ({reason}): CDate={stamp.get('CDate')!r} CTime={stamp.get('CTime')!r}"
          ' — price kept, asOf left unknown')
    return True


# ── 個股期貨(含夜盤) 整批載入 (v3.9)：CID='' 一次抓全部，避免每檔打 MIS 被限流(520) ──
#   日盤 MarketType=0(期貨 -F/現貨 -S)、夜盤 MarketType=1(期貨 -M)。快取 45 秒。
_MIS_FUT = {'ts': 0, 'map': {}, 'failTs': 0}
# MIS 失效時不可讓每個請求各自重試：同一時間只抓一次，整批失敗後 60 秒內直接回空。
_MIS_FUT_LOCK = threading.Lock()
_MIS_FUT_FAIL_TTL = 60
_MIS_FUT_ATTEMPTS = 2
def _mis_load_futures():
    with _MIS_FUT_LOCK:
        return _mis_load_futures_locked()
def _mis_load_futures_locked():
    now = time.time()
    if _MIS_FUT['map'] and (now - _MIS_FUT['ts'] < 45):
        return _MIS_FUT['map']
    if now - _MIS_FUT['failTs'] < _MIS_FUT_FAIL_TTL:
        return {}
    def all_rows(mt):
        payload = json.dumps({'MarketType': mt, 'SymbolType': 'F', 'KindID': '4', 'CID': '',
                              'ExpireMonth': '', 'RowSize': '全部', 'PageNo': '', 'SortColumn': '', 'AscDesc': 'A'}).encode('utf-8')
        last = None
        for attempt in range(_MIS_FUT_ATTEMPTS):
            if attempt:
                time.sleep(1.2)
            try:
                req = urllib.request.Request('https://mis.taifex.com.tw/futures/api/getQuoteList', data=payload, method='POST',
                    headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0',
                             'Origin': 'https://mis.taifex.com.tw', 'Referer': 'https://mis.taifex.com.tw/futures/'})
                with urllib.request.urlopen(req, timeout=12) as resp:
                    return (json.loads(resp.read()).get('RtData') or {}).get('QuoteList') or []
            except Exception as e:
                last = e
        print(f'[stockfut] MIS load mt={mt} failed: {last}')
        return []
    day = all_rows('0'); night = all_rows('1')
    m = {}
    def sid(r): return str(r.get('SymbolID') or '')
    def ens(c): return m.setdefault(c, {})
    for r in day:
        s = sid(r)
        if s.endswith('-S'): ens(s[:-2])['daySpot'] = r          # 現貨 = CID-S
        elif s.endswith('-F'):
            c = s.split('-')[0][:-2]                              # 期貨 = CID+月年+-F → 去尾2碼=CID
            d = ens(c)
            if 'dayFut' not in d: d['dayFut'] = r                 # 第一筆=近月
    for r in night:
        s = sid(r)
        if s.endswith('-M'):
            c = s.split('-')[0][:-2]
            d = ens(c)
            if 'nightFut' not in d: d['nightFut'] = r
    if m:
        _MIS_FUT['ts'] = now; _MIS_FUT['map'] = m; _MIS_FUT['failTs'] = 0
    else:
        _MIS_FUT['failTs'] = time.time()
    return m

# ── 產業別對照（code → 產業別），用月營收資料集(含上市櫃)的「產業別」欄 ──
_TW_SECTORS = {'date': None, 'map': {}}
# 科技電子整合群（macro）：涵蓋常見電子相關產業別
_TECH_SECTORS = {'半導體業', '電腦及週邊設備業', '光電業', '通信網路業',
                 '電子零組件業', '電子通路業', '其他電子業', '資訊服務業'}

def _get_tw_sectors(*, deadline=None):
    from datetime import date as _date
    today = taipei_today().strftime('%Y%m%d')
    if _TW_SECTORS['date'] == today and _TW_SECTORS['map']:
        return _TW_SECTORS['map']
    m = dict(_TW_SECTORS['map'])
    complete = True
    def incomplete(error):
        # 失敗仍揭露來源狀態；已取得與先前快取的分類可供這次快照使用。
        _TW_SECTORS['date'] = None
        _TW_SECTORS['map'] = dict(m)
        error.partial_sectors = dict(m)
        raise error
    for ds in _REVENUE_DATASETS:
        if deadline is not None and time.monotonic() >= deadline:
            incomplete(TimeoutError('產業分類來源超過整體期限'))
        try:
            arr = _openapi_lookup_list(ds, deadline=deadline)
        except TimeoutError as error:
            incomplete(error)
        complete = complete and _openapi_meta.get(ds, {}).get('status') == 'ok'
        for row in arr:
            code = str(row.get('公司代號') or '').strip()
            ind = str(row.get('產業別') or '').strip()
            if code and ind:
                m[code] = ind
    if m:
        _TW_SECTORS['date'] = today if complete else None
        _TW_SECTORS['map'] = m
    if deadline is not None and not complete:
        incomplete(RuntimeError('產業分類來源未完成；保留既有快取供後續重試'))
    return m


def _pick_num(row, includes, excludes=()):
    """從 row 找第一個 key 同時包含 includes 全部子字串、且不含任何 excludes 的值 → float。
       用來吸收 TWSE OpenAPI 欄位的前綴(營業收入-)與全形/半形括號差異。"""
    for k, v in row.items():
        if all(s in k for s in includes) and not any(e in k for e in excludes):
            try:
                return float(str(v).replace(',', '').strip())
            except Exception:
                return None
    return None

def _openapi_dataset(dataset_name):
    """舊上櫃名稱只作相容別名，實際一律使用 TPEx 官方資料集。"""
    ds = str(dataset_name)
    return 'tpex:mopsfin_t187ap05_O' if ds == 't187ap05_O' else ds


def _openapi_url(dataset_name):
    ds = _openapi_dataset(dataset_name)
    if ds.startswith('tpex:'):
        return f'https://www.tpex.org.tw/openapi/v1/{ds[5:]}'
    return 'https://openapi.twse.com.tw/v1/' + (ds if '/' in ds else 'opendata/' + ds)


def _openapi_lookup(dataset_names, clean_code):
    """單股與整表查詢共用同一份已驗證資料，不另建請求與失敗快取。"""
    for ds in dataset_names:
        for row in _openapi_lookup_list(ds):
            code = str(row.get('公司代號') or row.get('證券代號') or row.get('Code') or
                       row.get('SecuritiesCompanyCode') or row.get('股票代號') or '').strip()
            if code == clean_code:
                return row
    return None


def _openapi_lookup_list(dataset_name, *, deadline=None):
    """成功整表快取一天；失敗保留舊快取、短暫退避，不能偽裝成當日空資料。"""
    from datetime import date as _date
    ds = _openapi_dataset(dataset_name)
    with _openapi_state_lock:
        lock = _openapi_locks.setdefault(ds, threading.Lock())
    if deadline is None:
        lock.acquire()
    elif not lock.acquire(timeout=max(0, deadline - time.monotonic())):
        raise TimeoutError('官方資料快取鎖超過整體期限')
    try:
        today = taipei_today().strftime('%Y%m%d')
        key = '__list__' + ds
        cached = _openapi_ds.get(key)
        if cached and cached[0] == today:
            return cached[1]
        if time.monotonic() < _openapi_meta.get(ds, {}).get('retryAt', 0):
            return []
        started = time.monotonic()
        url = _openapi_url(ds)
        trace = {'correlationId': uuid.uuid4().hex, 'dataset': ds, 'url': url, 'method': 'GET'}
        _fundamental_trace('openapi_fetch_start', **trace)
        import http_client as _hc
        try:
            fetch_url = url
            origin = urllib.parse.urlsplit(url)
            for redirects in range(4):
                resp = _hc.request('GET', fetch_url,
                                   headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json', 'Accept-Encoding': 'gzip'},
                                   timeout=15, retries=1, deadline=deadline)
                if not 300 <= resp.status < 400:
                    break
                location = next((v for k, v in resp.headers.items() if k.lower() == 'location'), None)
                if resp.status not in (301, 302, 303, 307, 308) or not location or redirects == 3:
                    raise _hc.HttpError('官方端點轉址缺少目標或超過三次限制', status=resp.status, url=resp.url)
                target_url = urllib.parse.urljoin(fetch_url, location)
                target = urllib.parse.urlsplit(target_url)
                if (target.scheme, target.netloc.lower()) != (origin.scheme, origin.netloc.lower()) or target.username:
                    raise _hc.HttpError('官方端點轉址不是同來源網址', status=resp.status, url=resp.url)
                fetch_url = target_url
            body = resp.body
            trace.update(httpStatus=resp.status, finalUrl=resp.url,
                         contentType=next((v for k, v in resp.headers.items() if k.lower() == 'content-type'), ''),
                         bytes=len(body))
            if 'text/html' in trace['contentType'].lower() or body.lstrip().startswith(b'<'):
                raise ValueError('官方端點回傳 HTML，未取得 JSON 資料')
            arr = json.loads(body)
            if not isinstance(arr, list) or any(not isinstance(row, dict) for row in arr):
                raise ValueError('官方資料格式應為物件清單')
            _openapi_ds[key] = (today, arr)
            _openapi_meta[ds] = {'status': 'ok', 'url': url, 'rows': len(arr),
                                 'fetchedAt': time.strftime('%Y-%m-%dT%H:%M:%S%z')}
            _fundamental_trace('openapi_fetch_complete', **trace, sampleCount=len(arr),
                               elapsedMs=round((time.monotonic() - started) * 1000))
            return arr
        except Exception as e:
            if (isinstance(e, _hc.HttpError) and e.status is None and
                    isinstance(e.cause, _hc.RequestDeadlineExceeded)):
                # 呼叫端預算耗盡不是共用來源故障，不能封鎖其他讀取者。
                _fundamental_trace('openapi_fetch_failed', **trace, error=str(e),
                                   elapsedMs=round((time.monotonic() - started) * 1000))
                raise e.cause
            if isinstance(e, _hc.HttpError):
                trace.update(httpStatus=e.status, finalUrl=e.url)
            if isinstance(e, urllib.error.HTTPError):
                trace.update(httpStatus=e.code, finalUrl=e.url,
                             contentType=e.headers.get('Content-Type', ''))
            _openapi_meta[ds] = {'status': 'unavailable', 'url': url, 'error': str(e),
                                 'retryAt': time.monotonic() + 60}
            _fundamental_trace('openapi_fetch_failed', **trace, error=str(e),
                               elapsedMs=round((time.monotonic() - started) * 1000))
            print(f'[官方資料] {ds} 取得失敗：{e}；60 秒後可重試')
            return []
    finally:
        lock.release()


def _revenue_deadline(today):
    from datetime import timedelta
    due = today.replace(day=10) if today.day <= 10 else (today.replace(day=28) + timedelta(days=10)).replace(day=10)
    return {'nextPublishBy': due.isoformat(),
            'forMonth': (due.replace(day=1) - timedelta(days=1)).strftime('%Y-%m'),
            'daysAway': (due - today).days}


def _ex_dividend_rows(rows, code=''):
    """只採官方除權息欄位；停止過戶與暫停交易日期不能當成除權息日。"""
    from datetime import date as _date
    result = []
    for row in rows:
        rc = str(row.get('Code') or '').strip()
        raw_date = str(row.get('Date') or '').strip()
        if not rc or (code and rc != code):
            continue
        digits = _re.sub(r'[^0-9]', '', raw_date)
        try:
            if len(digits) not in (7, 8):
                continue
            year = int(digits[:-4]) + (1911 if len(digits) == 7 else 0)
            day = _date(year, int(digits[-4:-2]), int(digits[-2:])).isoformat()
        except ValueError:
            continue
        result.append({'code': rc, 'name': str(row.get('Name') or '').strip(),
                       'date': day, 'type': str(row.get('Exdividend') or '').strip()})
    return sorted(result, key=lambda row: (row['date'], row['code']))


# ── MOPS 公開資訊觀測站 月營收(補上櫃:官方 OpenAPI 無 per-company 上櫃端點) ──
_mops_rev_cache = {}   # (市場, 年, 月, 國內／外國公司) -> (失效時刻, 逐股資料)
_mops_rev_lock = threading.RLock()
_mops_key_locks = {}   # 快取鍵 -> 該月份專用鎖（由 _mops_rev_lock 保護建立）
_MOPS_TR = _re.compile(r'<tr[^>]*>(.*?)</tr>', _re.I | _re.S)
_MOPS_TD = _re.compile(r'<td[^>]*>(.*?)</td>', _re.I | _re.S)
_MOPS_TAG = _re.compile(r'<[^>]+>')


def _mops_cell(s):
    s = _MOPS_TAG.sub('', s or '')
    return s.replace('&nbsp;', '').replace('　', '').replace('\xa0', '').strip()


def _parse_mops_t21sc03(html, expected_period=None):
    """解析 MOPS 月營收彙總表(t21sc03)。資料列以 4 碼代號開頭;數字欄為 ASCII,
    即使 Big5 解碼把中文名弄亂,代號與數值仍可靠。
    欄序:0代號 1名稱 2當月營收 3上月營收 4去年當月 5上月增減% 6去年同月增減%
          7當月累計 8去年累計 9前期比較增減% 10備註(千元)。"""
    if expected_period is not None:
        heading = _re.search(r'(\d{2,3})年\s*(\d{1,2})月份', html)
        if not heading or f'{int(heading[1])}{int(heading[2]):02d}' != expected_period or '千元' not in html:
            raise ValueError('月營收來源期別或單位不符')
    out = {}
    for tr in _MOPS_TR.findall(html):
        cells = [_mops_cell(c) for c in _MOPS_TD.findall(tr)]
        if len(cells) < 10:
            continue
        code = cells[0]
        if not _re.match(r'^\d{4}$', code):
            continue

        def gn(i):
            if i >= len(cells):
                return None
            t = cells[i].replace(',', '').replace('%', '').strip()
            if t in ('', '--', '---', 'N/A', '不適用'):
                return None
            try:
                return float(t)
            except Exception:
                return None
        out[code] = {'monthRev': gn(2), 'momPct': gn(5), 'yoyPct': gn(6),
                     'cumRev': gn(7), 'cumYoyPct': gn(9)}
    return out


def _mops_monthly_revenue(market, clean_code):
    """按公司尋找最近四個完整月份；其他公司已有新期不代表本股也有。"""
    from exchange_source_dates import taipei_today
    if market not in ('sii', 'otc') or not _re.fullmatch(r'[1-9]\d{3}', clean_code):
        return None
    today = taipei_today()
    for back in range(1, 5):
        month_index = today.year * 12 + today.month - 1 - back
        yy, month_zero = divmod(month_index, 12)
        mm = month_zero + 1
        # 國內公司與外國公司分表；不可漏掉 KY 股票。
        for category in (0, 1):
            key = (market, yy, mm, category)
            # 全域鎖只保護鎖表；網路呼叫只持有該月份自己的鎖，避免一個慢月份擋住所有股票。
            with _mops_rev_lock:
                key_lock = _mops_key_locks.setdefault(key, threading.Lock())
            with key_lock:
                with _mops_rev_lock:
                    cached = _mops_rev_cache.get(key)
                if cached and cached[0] > time.monotonic():
                    row = cached[1].get(clean_code)
                    if row:
                        return dict(row)
                    continue
                idx = {}
                rocy = yy - 1911
                for host in ('https://mopsov.twse.com.tw', 'https://mops.twse.com.tw'):
                    url = f'{host}/nas/t21/{market}/t21sc03_{rocy}_{mm}_{category}.html'
                    try:
                        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                        with urllib.request.urlopen(req, timeout=20) as resp:
                            raw = resp.read()
                            rows = _parse_mops_t21sc03(raw.decode('big5', 'replace'), f'{rocy}{mm:02d}')
                        if rows:
                            idx = {code: {**row, 'period': f'{rocy}{mm:02d}', 'source': 'MOPS:' + market}
                                   for code, row in rows.items()}
                            break
                    except Exception:
                        continue
                # 成功五分鐘、失敗一分鐘；逐月共用且允許同一期後補申報。
                with _mops_rev_lock:
                    _mops_rev_cache[key] = (time.monotonic() + (300 if idx else 60), idx)
                if clean_code in idx:
                    return dict(idx[clean_code])
    return None

def _fundamental_score(out):
    """0~100 基本面分數：成長性 50% + 獲利性 50%。

    成長性：單月 YoY、累計 YoY — 用 tanh 軟飽和（避免 YoY 55% 直接頂到 100）。
      0%→50、±20%≈73/27、±50%≈88/12
    獲利性：營業利益率、稅後淨利率（可選毛利率）— margin%×3，約 33%→100。
    """
    import math
    rev = out.get('revenue') or {}
    inc = out.get('income') or {}

    def soft_growth(pct):
        try:
            return max(0.0, min(100.0, 50.0 + 50.0 * math.tanh(float(pct) / 40.0)))
        except Exception:
            return None

    def margin_score(m):
        try:
            return max(0.0, min(100.0, float(m) * 3.0))
        except Exception:
            return None

    growth = []
    if rev.get('yoyPct') is not None:
        g = soft_growth(rev['yoyPct'])
        if g is not None:
            growth.append(g)
    if rev.get('cumYoyPct') is not None:
        g = soft_growth(rev['cumYoyPct'])
        if g is not None:
            growth.append(g)

    profit = []
    for key in ('opMargin', 'netMargin', 'grossMargin'):
        if inc.get(key) is not None:
            m = margin_score(inc[key])
            if m is not None:
                profit.append(m)

    if not growth and not profit:
        return None
    if growth and profit:
        return round(0.5 * (sum(growth) / len(growth)) + 0.5 * (sum(profit) / len(profit)))
    parts = growth or profit
    return round(sum(parts) / len(parts))


def _is_index_sym(sym: str) -> bool:
    """任一市場指數代號（^ 開頭或常見別名）。"""
    s = (sym or '').strip().upper()
    return s.startswith('^') or s in ('TWII', 'TWOII', 'TAIEX')


def _is_tw_index_sym(sym: str) -> bool:
    """台股大盤指數（可走大盤體質評分）。美股 ^GSPC 等不可誤套。"""
    s = (sym or '').strip().upper().removesuffix('.TWO').removesuffix('.TW')
    return s in ('^TWII', '^TWOII', 'TWII', 'TWOII', 'TAIEX', '^TAIEX')


def _is_macro_sym(sym: str) -> bool:
    s = (sym or '').strip().upper()
    return s.startswith('__') and s.endswith('__')


def _is_tw_market_fund_sym(sym: str) -> bool:
    """可計算「大盤體質」的代號：台指／融資維持／台股合成序列。
       融資週期（__TW_MARGIN_CYCLE__）為獨立指標，不含在內。"""
    s = (sym or '').strip().upper().removesuffix('.TWO').removesuffix('.TW')
    if s in ('__TW_MARGIN_CYCLE__', '__MARGIN_CYCLE__'):
        return False
    if _is_tw_index_sym(s):
        return True
    if s in ('__MARGIN_RATIO__', '__MARGIN__'):
        return True
    if s.startswith('__TW_') and s.endswith('__'):
        return True
    return False


def _universe_median_pe():
    """從 data/universe.json twmeta 算上市櫃本益比中位數（濾掉異常）。"""
    path = str(data_paths.data_path('universe.json', code_root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        pes = []
        for _code, m in (data.get('twmeta') or {}).items():
            if not isinstance(m, dict):
                continue
            pe = m.get('pe')
            try:
                pe = float(pe)
            except Exception:
                continue
            if 3 <= pe <= 80:
                pes.append(pe)
        if not pes:
            return None
        pes.sort()
        return round(pes[len(pes) // 2], 2)
    except Exception as e:
        print('[market-fund] median PE failed:', e)
        return None


try:
    from turnover_quant import volume_score_yi as _volume_score_yi
    from turnover_quant import turnover_quant as _turnover_quant
except Exception:
    def _volume_score_yi(yi: float) -> float:
        import math
        return max(0.0, min(100.0, 50.0 + 50.0 * math.tanh((float(yi) - 8000.0) / 4000.0)))

    def _turnover_quant(turns, latest_yi=None, latest_date=None):
        return {'yi': None, 'chgPct': None, 'ma5Yi': None, 'vsMa5Pct': None,
                'z20': None, 'volumeScore': None, 'streak': None,
                'trend': None, 'level': None, 'n': 0}


try:
    from trend_quant import price_series_quant as _price_series_quant
except Exception:
    def _price_series_quant(closes, latest=None, quote_change_pct=None, dates=None, latest_date=None):
        return {
            'close': None, 'chgPct': None, 'ma5': None, 'vsMa5Pct': None,
            'z20': None, 'momScore': None, 'streak': None,
            'trend': None, 'level': None, 'n': 0, 'spark': [],
        }


def _fmtqik_index_closes(turns, dated=False) -> list:
    """FMTQIK 列中的加權指數收盤序列（舊→新）。"""
    out = []
    for t in turns or []:
        try:
            if t.get('index') is not None:
                v = float(t['index'])
                if v > 0:
                    out.append({'date': t.get('sourceDate') or t.get('date'), 'close': v} if dated else v)
        except Exception:
            continue
    return out


def _tw_index_closes(symbol: str, n: int = 30, dated=False) -> list:
    """櫃買／台指期近 n 日收盤；CSV 過期超過 5 日才允許網路補齊。"""
    try:
        import tw_index_charts as _tic
        from datetime import date as _date, datetime as _dt, timedelta as _td
        allow_net = False
        sym_u = (symbol or '').upper()
        path = _tic.TWOII_CSV if 'TWO' in sym_u else _tic.TXF_CSV
        rows = _tic._read_csv(path)
        if rows:
            try:
                last = _dt.strptime(rows[-1][0], '%Y-%m-%d').date()
                allow_net = (taipei_today() - last) > _td(days=5)
            except Exception:
                allow_net = True
        else:
            allow_net = True
        if dated:
            return list(_tic.recent_rows(symbol, n=n, allow_network=allow_net) or [])
        return list(_tic.recent_closes(symbol, n=n, allow_network=allow_net) or [])
    except Exception as e:
        print('[pulse] tw_index_closes', symbol, e)
        return []


def _fmtqik_turnover(min_n: int = 12) -> list:
    """TWSE FMTQIK 近月（必要時補上月）日成交金額列：[{date, amount, index?, chg?}]。
       供 /pulse 量能量化；快取 30 分。失敗回 []。"""
    from datetime import date as _date, timedelta
    today = taipei_today()
    key = f'fmtqik:v1:{today.strftime("%Y%m%d")}'
    c = _cache.get(key)
    if c is not None:
        try:
            return json.loads(c.decode('utf-8') if isinstance(c, (bytes, bytearray)) else c)
        except Exception:
            pass

    def _month(ym1: str):
        url = f'https://www.twse.com.tw/rwd/zh/afterTrading/FMTQIK?date={ym1}&response=json'
        try:
            import http_client as _hc
            d = _hc.fetch_json(url, timeout=12, retries=1, headers=YF_HEADERS)
        except Exception:
            req = urllib.request.Request(url, headers=YF_HEADERS)
            with urllib.request.urlopen(req, timeout=12) as resp:
                d = json.loads(resp.read())
        if d.get('stat') not in ('OK', 'ok'):
            return []
        fields = d.get('fields') or []
        rows = d.get('data') or []
        i_date = next((i for i, f in enumerate(fields) if '日期' in f), 0)
        i_amt = next((i for i, f in enumerate(fields) if '成交金額' in f), 1)
        i_idx = next((i for i, f in enumerate(fields) if '指數' in f), None)
        i_chg = next((i for i, f in enumerate(fields) if '漲跌點數' in f), None)
        out = []
        for row in rows:
            try:
                amt = float(str(row[i_amt]).replace(',', ''))
            except Exception:
                continue
            rec = {'date': str(row[i_date]).strip(), 'amount': amt}
            if i_idx is not None:
                try:
                    rec['index'] = float(str(row[i_idx]).replace(',', ''))
                except Exception:
                    pass
            if i_chg is not None:
                try:
                    rec['chg'] = float(str(row[i_chg]).replace(',', ''))
                except Exception:
                    pass
            out.append(rec)
        return out

    rows = _month(today.strftime('%Y%m01'))
    if len(rows) < min_n:
        first = today.replace(day=1)
        prev_last = first - timedelta(days=1)
        rows = _month(prev_last.strftime('%Y%m01')) + rows
    # 去重保序
    seen = set()
    uniq = []
    for r in rows:
        k = r.get('date')
        if not k or k in seen:
            continue
        seen.add(k)
        uniq.append(r)
    try:
        _cache.set(key, json.dumps(uniq, ensure_ascii=False).encode(), ttl=1800)
    except Exception:
        pass
    return uniq


def _score_tw_market(mf: dict, margin_meta: dict, median_pe) -> tuple:
    """大盤體質 0~100：量能 25% + 法人 25% + 融資安全 25% + 估值 25%。"""
    import math
    parts = []
    detail = {}

    # 量能：成交金額（元）— 8000億中性、1.2兆偏熱
    turns = (mf or {}).get('turnover') or []
    amt = turns[-1]['amount'] if turns else None
    if amt is not None:
        yi = float(amt) / 1e8  # 億
        vol_sc = _volume_score_yi(yi)
        parts.append(vol_sc)
        detail['turnoverYi'] = round(yi, 1)
        detail['volumeScore'] = round(vol_sc, 1)

    # 法人：外資+投信+自營 買賣差（元）— 以 ±300億 作軟飽和
    inst = (mf or {}).get('inst') or {}
    net = 0.0
    n_have = 0
    for k in ('foreign', 'trust', 'dealer'):
        if inst.get(k) is not None:
            net += float(inst[k])
            n_have += 1
    if n_have:
        yi_net = net / 1e8
        inst_sc = max(0.0, min(100.0, 50.0 + 50.0 * math.tanh(yi_net / 300.0)))
        parts.append(inst_sc)
        detail['instNetYi'] = round(yi_net, 1)
        detail['instScore'] = round(inst_sc, 1)

    # 融資維持率：越高越安全（相對 166% 中性；130% 危險）
    cur = (margin_meta or {}).get('current')
    if cur is not None:
        # 130→~15、150→~35、166→50、180→~65、200→~80
        m_sc = max(0.0, min(100.0, 50.0 + 50.0 * math.tanh((float(cur) - 166.0) / 30.0)))
        parts.append(m_sc)
        detail['marginRatio'] = round(float(cur), 2)
        detail['marginScore'] = round(m_sc, 1)
        rz = (margin_meta or {}).get('riskZone')
        if rz:
            detail['riskZone'] = rz.get('label')

    # 估值：全市場本益比中位數 — 越低越好（12→高分、25→中、40→低）
    if median_pe is not None:
        pe_sc = max(0.0, min(100.0, 50.0 - 50.0 * math.tanh((float(median_pe) - 18.0) / 12.0)))
        parts.append(pe_sc)
        detail['medianPE'] = median_pe
        detail['valuationScore'] = round(pe_sc, 1)

    if not parts:
        return None, detail
    return round(sum(parts) / len(parts)), detail


def _canonical_marketflow():
    today = taipei_today()
    key = marketflow_cache_key(today)
    cached = _cache.get(key)
    if cached is not None:
        return json.loads(cached)
    def fetch(url):
        with urllib.request.urlopen(urllib.request.Request(url, headers=YF_HEADERS), timeout=12) as resp:
            return json.loads(resp.read())
    out = marketflow_payload(fetch, today)
    try:
        out['turnoverQuant'] = _turnover_quant(out['turnover'])
    except Exception:
        out['turnoverQuant'] = None
    # 四個畫面（/marketflow、基本面、Pulse、廣度）共用這一份：上游整批失敗（被限流／回 HTML）時，
    # 若照樣快取 30 分鐘，等於 TWSE 恢復後仍整整半小時四處都沒資料。全空只留 60 秒（仍擋住連續請求的重複抓取）。
    ttl = 1800 if (out['turnover'] or out['inst']) else 60
    _cache.set(key, json.dumps(out, ensure_ascii=False).encode(), ttl=ttl)
    return out


def _build_tw_market_fundamental(sym: str) -> dict:
    """^TWII / ^TWOII / __MARGIN_RATIO__ 大盤體質評分 payload。"""
    today = taipei_today().strftime('%Y%m%d')   # 台北日，不用主機本地日（主機非 UTC+8 時日界會錯）
    clean = (sym or '').removesuffix('.TWO').removesuffix('.TW').strip().upper()
    out = {
        'symbol': sym,
        'code': clean,
        'date': today,
        'market': 'TW',
        'kind': 'market',
        'title': '大盤體質',
        'revenue': None,
        'income': None,
        'score': None,
        'pillars': None,
        '_source': 'TWSE marketflow + margin + universe PE',
    }
    mf = _canonical_marketflow()

    margin_meta = {}
    try:
        import margin_ratio as mr
        margin_meta = mr.meta_summary() or {}
    except Exception as e:
        print('[market-fund] margin meta', e)

    median_pe = _universe_median_pe()
    score, detail = _score_tw_market(mf, margin_meta, median_pe)
    out['score'] = score
    out['pillars'] = detail
    # 給前端類似 revenue/income 的可讀列（不走個股三率）
    out['marketRows'] = []
    if detail.get('turnoverYi') is not None:
        out['marketRows'].append({'k': '成交金額', 'v': f"{detail['turnoverYi']:.0f} 億", 'score': detail.get('volumeScore')})
    if detail.get('instNetYi') is not None:
        sign = '+' if detail['instNetYi'] >= 0 else ''
        out['marketRows'].append({'k': '三大法人合計', 'v': f"{sign}{detail['instNetYi']:.1f} 億", 'score': detail.get('instScore')})
    if detail.get('marginRatio') is not None:
        out['marketRows'].append({
            'k': '融資維持率',
            'v': f"{detail['marginRatio']:.2f}%" + (f"（{detail['riskZone']}）" if detail.get('riskZone') else ''),
            'score': detail.get('marginScore'),
        })
    if detail.get('medianPE') is not None:
        out['marketRows'].append({'k': '全市場本益比中位', 'v': f"{detail['medianPE']:.1f}x", 'score': detail.get('valuationScore')})
    try:
        import market_risk as mr
        out = mr.enrich_tw_market_fundamental(out)
    except Exception as e:
        print('[market-fund] enrich failed:', e)
        out.setdefault('direction', 'health')
        out.setdefault('summary', f"大盤體質 {score}" if score is not None else '大盤體質 —')
    return out


def _chip_streak(clean_code):
    """從 chip_history 反向算外資/投信/自營商連續買(>0)賣(<0)超天數。

    與個股訊號引擎共用同一個讀檔／計算實作（stock_signals.load_chip_series／chip_streaks），
    避免兩套口徑。
    """
    if not os.path.isdir(CHIP_HISTORY_PATH):
        return None
    import stock_signals as _ss
    return _ss.chip_streaks(_ss.load_chip_series(clean_code, CHIP_HISTORY_PATH, 60))

# ── LRU cache with TTL ──────────────────────────────────────────
# v3.6 加 TTL（預設 60 秒）：原本沒 TTL 造成的「stale price 隨機重現」根因 ——
# 若 server 啟動後第一次 Yahoo 查到時資料正在 query1/query2 同步落差期間，
# 整份回應（含 regularMarketPrice、整個 K 線陣列）會被永久 cache，後續任何
# loadSym / heatmap / sectors 全都吃這份過時快照。TTL 後最久 60 秒過期，
# 下一次抓會重新打 Yahoo，自然吃到最新狀態。
# 短 TTL（60s）對效能影響可忽略：同一張線型 60s 內被反覆點仍走 cache；
# 而每分鐘整批數十 symbol 的 Screener 也只多抓一次。
_cache = LRUCache(LRU_MAX, ttl_seconds=60)
_TXF_MIS_LOCKS = {'0': threading.Lock(), '1': threading.Lock()}
# 類股熱力圖「前一交易日」官方漲跌：{資料日: (取得時刻, 結果)}。找到後該資料日不再重抓
# （過去交易日的官方數字不會再變）；失敗或查無時 10 分鐘後才重試，避免每分鐘多打證交所。
_SECTORS_PREV_SESSION: dict = {}
_SECTORS_PREV_RETRY_SECONDS = 600


def _tw_sectors_body_complete(obj, day):
    """sectors:{資料日} 快取能直接沿用的條件：同一資料日、官方來源、帶前一交易日欄位的完整 /sectors 回應。

    Pulse 曾把只有類股列的精簡版寫進同一個鍵（沒有資料日、前一交易日、資金流向、產業營收），
    /sectors 照單回傳，這些欄位就從畫面消失；不完整的內容一律當作未命中、重新計算。"""
    return (isinstance(obj, dict) and bool(obj.get('sectors')) and obj.get('date') == day
            and obj.get('source') == 'TWSE MI_INDEX IND' and 'prevSession' in obj)
# Dedicated bounded pools: isolate low-latency quote fetches from heavy full-market scans.
_QUOTE_WORKERS = max(16, MAX_WORKERS // 2)
_QUOTE_MAX_IN_FLIGHT = max(256, _QUOTE_WORKERS * 16)
_SCAN_WORKERS = max(8, MAX_WORKERS // 2)
_SCAN_MAX_IN_FLIGHT = max(64, _SCAN_WORKERS * 4)
_quote_pool = BoundedExecutor(_QUOTE_WORKERS, _QUOTE_MAX_IN_FLIGHT, prefix='yf-quote')
_scan_pool = BoundedExecutor(_SCAN_WORKERS, _SCAN_MAX_IN_FLIGHT, prefix='yf-scan')
# Keep _pool as an alias to the low-latency quote pool for backwards compatibility.
_pool = _quote_pool
# Pulse bounded executors live in pulse_runtime.py (imported as _pulse_*_pool).
_fundamental_pool = BoundedExecutor(5, 10, prefix='fundamental')

YF_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'application/json,*/*',
    'Accept-Language': 'en-US,en;q=0.9',
    'Referer': 'https://finance.yahoo.com/',
}

# Yahoo v10 quoteSummary 需 crumb；無 yfinance 時用 cookie jar 自取（進程內快取）
_yf_crumb_lock = threading.Lock()
_yf_crumb = {'value': None, 'ts': 0.0, 'opener': None}

# Yahoo keystats 死號負向快取：404/空 info 的代號 1 小時內不再 cascade
_YF_DEAD_LOCK = threading.Lock()
_YF_DEAD = {}  # sym -> expire_ts

def _yf_mark_dead(sym, ttl=3600):
    if not sym:
        return
    with _YF_DEAD_LOCK:
        _YF_DEAD[sym] = time.time() + ttl

def _yf_is_dead(sym):
    with _YF_DEAD_LOCK:
        exp = _YF_DEAD.get(sym)
        if not exp:
            return False
        if exp <= time.time():
            _YF_DEAD.pop(sym, None)
            return False
        return True


def _yahoo_crumb_opener(force=False):
    """回傳 (opener, crumb)。失敗回 (None, None)。"""
    import http.cookiejar
    global _yf_crumb
    now = time.time()
    with _yf_crumb_lock:
        if (not force and _yf_crumb['value'] and _yf_crumb['opener']
                and (now - _yf_crumb['ts']) < 3600):
            return _yf_crumb['opener'], _yf_crumb['value']
        cj = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
        try:
            # 觸發 cookie（404 也沒關係，重點是 Set-Cookie）
            try:
                opener.open(urllib.request.Request('https://fc.yahoo.com', headers=YF_HEADERS), timeout=10)
            except Exception:
                pass
            try:
                opener.open(urllib.request.Request('https://finance.yahoo.com/', headers=YF_HEADERS), timeout=12)
            except Exception:
                pass
            resp = opener.open(
                urllib.request.Request('https://query1.finance.yahoo.com/v1/test/getcrumb', headers=YF_HEADERS),
                timeout=10,
            )
            crumb = resp.read().decode('utf-8', 'replace').strip()
            if not crumb or '<' in crumb or len(crumb) > 80:
                print('[yahoo-crumb] invalid crumb payload')
                return None, None
            _yf_crumb = {'value': crumb, 'ts': now, 'opener': opener}
            return opener, crumb
        except Exception as e:
            print('[yahoo-crumb] failed:', type(e).__name__, e)
            return None, None


def _yahoo_quote_summary(sym, modules='summaryDetail,defaultKeyStatistics,price,financialData'):
    """帶 crumb 打 v10 quoteSummary；回 result[0] dict 或 None。"""
    if _yf_is_dead(sym):
        return None
    opener, crumb = _yahoo_crumb_opener()
    if not opener or not crumb:
        return None
    url = (
        f'https://query1.finance.yahoo.com/v10/finance/quoteSummary/{quote(sym)}'
        f'?modules={modules}&crumb={quote(crumb)}'
    )
    try:
        with opener.open(urllib.request.Request(url, headers=YF_HEADERS), timeout=8) as resp:
            data = json.loads(resp.read().decode('utf-8', 'replace'))
        qs = data.get('quoteSummary') or {}
        result = qs.get('result') or []
        if result:
            return result[0]
        # crumb 過期 → 強制重取再試一次
        err = qs.get('error') or {}
        if err:
            opener, crumb = _yahoo_crumb_opener(force=True)
            if not opener or not crumb:
                return None
            url = (
                f'https://query1.finance.yahoo.com/v10/finance/quoteSummary/{quote(sym)}'
                f'?modules={modules}&crumb={quote(crumb)}'
            )
            with opener.open(urllib.request.Request(url, headers=YF_HEADERS), timeout=8) as resp:
                data = json.loads(resp.read().decode('utf-8', 'replace'))
            result = ((data.get('quoteSummary') or {}).get('result') or [])
            return result[0] if result else None
    except urllib.error.HTTPError as e:
        if e.code in (401, 404):
            _yf_mark_dead(sym)
        # 降噪：同代號死號只記 TrustedDataLayer，不逐檔 print
        _src_record('yahoo-keystats', False, 0, f'{e.code}')
    except Exception as e:
        _src_record('yahoo-keystats', False, 0, e)
    return None


YF_RANGE = os.environ.get('YF_RANGE', '5y')   # 5y 約 1250 K 線；可設 max / 10y / 2y
YF_INTERVAL = os.environ.get('YF_INTERVAL', '1d')

def get_margin_ratio_chart_json(rng=None):
    """相容轉發 → quote_api。"""
    import quote_api as qa
    return qa.get_margin_ratio_chart_json(rng)

def get_macro_track_chart_json(sym, rng=None):
    """相容轉發 → quote_api → macro_api。"""
    import quote_api as qa
    return qa.get_macro_track_chart_json(sym, rng)

try:
    import chart_registry as _cr
    _MACRO_TRACK_IDS = _cr.MACRO_TRACK_IDS
except Exception:
    _MACRO_TRACK_IDS = (
        '__TW_RATES__', '__TW_MARGIN_MIX__', '__TW_MARGIN_CYCLE__',
        '__US_RATES_CREDIT__', '__US_CPI_FIN__',
    )

def fetch_one(sym, rng=None, interval=None, nocache=False):
    """相容轉發 → quote_api.fetch_one（configure 後才有 cache／src_record）。"""
    import quote_api as qa
    return qa.fetch_one(sym, rng=rng, interval=interval, nocache=nocache)


# ════════════════════════════════════════════════════════════════════════════
# TrustedDataLayer (v3.9 Phase-0) — see server/source_health.py
# ════════════════════════════════════════════════════════════════════════════

# H2：注入 quote_api 依賴（須在 _cache / _src_record 就緒後）
try:
    import quote_api as _quote_api
    _quote_api.configure(
        cache=_cache,
        src_record=_src_record,
        yf_headers=YF_HEADERS,
        yf_range=YF_RANGE,
        yf_interval=YF_INTERVAL,
    )
except Exception as _qa_err:
    print('[server] quote_api.configure failed:', _qa_err)

try:
    import chip_api as _chip_api
    _chip_api.configure(
        yf_headers=YF_HEADERS,
        src_fetch_json=_src_fetch_json,
        source_breaker_open=SourceBreakerOpen,
        chip_streak=_chip_streak,
        chip_history_record=_chip_history_record,
    )
except Exception as _ca_err:
    print('[server] chip_api.configure failed:', _ca_err)

try:
    import postmarket_report as _postmarket_report
    # 盤後日報只沿用既有管線；產業別沿用 TWSE OpenAPI 快取（_get_tw_sectors）。
    _postmarket_report.configure(sectors_fn=_get_tw_sectors)
except Exception as _pr_err:
    print('[server] postmarket_report.configure failed:', _pr_err)


def _yf_prevclose(meta, allow_chart_prev=True):
    """單一可信昨收口徑 — 全站共用,避免各端點優先序不一造成漲幅亂跳。
       優先 regularMarketPreviousClose(真昨收) > previousClose > chartPreviousClose (限 allow_chart_prev=True)。"""
    if not meta:
        return None
    val = (meta.get('regularMarketPreviousClose')
           or meta.get('previousClose'))
    if val is not None:
        return val
    return meta.get('chartPreviousClose') if allow_chart_prev else None


def _anom_quote(price, prev, chg, kind='stock'):
    """報價值合理性驗證 — 攔 ^TWOII 419/+56% 這類假數字。
       回 (suspect:bool, reason:str|None)。kind='index' 對 price/prev 比值較寬鬆。
       kind='foreign'（非台股：美股、加密、商品、外匯、海外指數）不套台股漲跌停門檻，
       只保留價格與昨收比值的資料合理性檢查（審查 QB-05）。"""
    if price is None or price <= 0:
        return True, 'price<=0/None'
    if prev is not None and prev > 0:
        ratio = price / prev
        if ratio > 1.5 or ratio < 0.5:
            return True, f'price/prev={ratio:.2f} 離譜'
    if kind == 'foreign':
        return False, None
    lim = 12.0 if kind == 'index' else 11.0   # 台股個股漲跌停±10%;指數日內極少>12%
    if chg is not None and abs(chg) > lim:
        return True, f'changePct={chg:.1f}% 超出 ±{lim:g}%'
    return False, None


def _anom_quote_kind(sym):
    """Yahoo 路徑的異常門檻種類：只有台股指數（^TWII、^TWOII）適用台股門檻；
       台股個股代號在 _handle_quote 開頭已轉 /twquote，不會走到這裡。"""
    return 'index' if str(sym or '').upper() in _BAD_YF else 'foreign'


# Yahoo 不可信標的 → 改走 TWSE MIS。 sym -> (ex_ch, code, kind)
# 櫃買:Yahoo 三端點三值,只信 MIS。
# 加權:Yahoo 的昨收曾與官方不同(2026-10-14 chartPreviousClose=49302.0,官方 48341.31,
#       頂部標頭 -676 而底部總體列 +285),/quote 與 /quote-batch 與 /twindex 須同一個昨收。
_BAD_YF = {'^TWOII': ('otc_o00.tw', 'o00', 'index'),
           '^TWII': ('tse_t00.tw', 't00', 'index')}


def _twse_mis_stock_quotes(codes):
    """所有台股報價入口共用官方成交解析，涵蓋上市、上櫃及 ETF。"""
    codes = list(dict.fromkeys(str(c).upper() for c in codes if _re.fullmatch(r'\d{4,6}[A-Z]?', str(c).upper())))[:100]
    exs = [f'{exchange}_{code}.tw' for code in codes for exchange in ('tse', 'otc')]
    out = {}
    for offset in range(0, len(exs), 50):
        chunk = '|'.join(exs[offset:offset + 50])
        url = ('https://mis.twse.com.tw/stock/api/getStockInfo.jsp'
               '?ex_ch=%s&json=1&delay=0&_=%d' % (chunk, int(time.time() * 1000)))
        try:
            payload = _src_fetch_json('twse-mis', url, headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
                'Accept': 'application/json', 'Accept-Language': 'zh-TW,zh;q=0.9',
                'Referer': 'https://mis.twse.com.tw/stock/index.jsp',
            }, timeout=8)
            for row in payload.get('msgArray') or []:
                code = str(row.get('c') or '')
                parsed = twse_mis_stock_quote(row)
                if not parsed and code in codes:
                    parsed = {'ok': False, 'code': code, 'price': None, 'source': 'twse-mis',
                              **quote_observation(row.get('tlong')),
                              **cumulative_volume_contract(row.get('v'), source_unit='lot',
                                                           source='twse-mis', timestamp_ms=row.get('tlong'))}
                if code in codes and parsed:
                    previous = out.get(code)
                    if not previous or (bool(parsed.get('ok')), parsed.get('timestampMs') or 0) > (bool(previous.get('ok')), previous.get('timestampMs') or 0):
                        out[code] = guard_tw_quote(parsed)
        except SourceBreakerOpen:
            break
        except Exception as error:
            print('[台股報價] MIS 請求失敗：', type(error).__name__)
    return out


# 警報的盤中條件（漲跌幅、預估量比）沿用同一個官方報價入口，不在警報模組另建抓取。
if alert_daemon is not None:
    alert_daemon.configure(tw_quote=lambda code: _twse_mis_stock_quotes([code]).get(code))


def _twse_mis_index(ex_ch):
    """ex_ch('tse_t00.tw' 或 'tse_t00.tw|otc_o00.tw') →
       {code:{price,prevClose,changePct,name,open,high,low,asOf,tradeDate}}。
       走共用 _src_fetch_json('twse-mis'),享節流/熔斷/健檢。"""
    ms = int(time.time() * 1000)
    url = ('https://mis.twse.com.tw/stock/api/getStockInfo.jsp'
           f'?ex_ch={ex_ch}&json=1&delay=0&_={ms}')
    data = _src_fetch_json('twse-mis', url, headers={
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
        'Accept': 'application/json', 'Accept-Language': 'zh-TW,zh;q=0.9',
        'Referer': 'https://mis.twse.com.tw/stock/index.jsp',
    }, timeout=10)

    def fnum(v):
        if v in (None, '', '-'):
            return None
        try:
            return float(str(v).replace(',', ''))
        except Exception:
            return None
    out = {}
    for it in (data.get('msgArray') or []):
        ch = it.get('ch') or ''
        code = 't00' if 't00' in ch else ('o00' if 'o00' in ch else ch)
        price = fnum(it.get('z'))
        if price is None:
            price = fnum(it.get('o'))      # 早盤尚無成交退開盤
        prev = fnum(it.get('y'))
        chg_pct = ((price - prev) / prev * 100) if (price is not None and prev) else None
        chg_pts = (price - prev) if (price is not None and prev is not None) else None
        observation = twse_mis_observation(it)
        out[code] = {
            'price': price, 'prevClose': prev, 'change': chg_pts, 'changePct': chg_pct,
            'name': it.get('n'), 'source': 'twse-mis', 'session': 'regular',
            'open': fnum(it.get('o')), 'high': fnum(it.get('h')), 'low': fnum(it.get('l')),
            **observation,
        }
    return out


# 熱力圖美股產業（SPDR Select Sector ETF）；熱力圖與類股成員共用同一份對照。
_US_SECTOR_ETFS = (
    ('XLE',  '能源 Energy'),
    ('XLF',  '金融 Financials'),
    ('XLK',  '科技 Technology'),
    ('XLV',  '醫療 Healthcare'),
    ('XLY',  '非必需消費 Cons. Discr.'),
    ('XLP',  '必需消費 Cons. Staples'),
    ('XLI',  '工業 Industrials'),
    ('XLB',  '原物料 Materials'),
    ('XLU',  '公用事業 Utilities'),
    ('XLRE', '不動產 Real Estate'),
    ('XLC',  '通訊 Communication'),
)


def _fetch_day_movers(n=8, target_date=None, include_rows=False):
    """輕量漲跌幅排行：TWSE STOCK_DAY_ALL + TPEx 上櫃日收盤。
       回 {ok,date,gainers:[{code,name,price,change,changePct,value}], losers:[...], source}。
       供 Overview 儀表板；不需逐檔抓 K 線。"""
    from datetime import date as _date

    def fnum(v):
        if isinstance(v, bool) or v in (None, '', '-', '—'):
            return None
        try:
            number = float(str(v).replace(',', '').replace('+', '').strip())
            return number if math.isfinite(number) else None
        except (TypeError, ValueError, OverflowError):
            return None

    rows = []
    member_rows = []
    date_s = None
    tpex_date_s = None

    def ingest_twse(arr):
        nonlocal date_s
        for r in arr or []:
            if not isinstance(r, dict):
                continue
            code = str(r.get('Code') or '').strip()
            name = str(r.get('Name') or '').strip()
            if not code or not name:
                continue
            # 排除權證／牛熊（名稱含購售，或非四碼證券／00 開頭 ETF）
            if any(k in name for k in ('購', '售', '牛證', '熊證', '認購', '認售')):
                continue
            is_stock = bool(_CODE4.match(code))
            is_etf = code.startswith('00') and len(code) <= 6
            if not (is_stock or is_etf):
                continue
            date_s = date_s or str(r.get('Date') or '').strip() or None
            close = fnum(r.get('ClosingPrice'))
            chg = fnum(r.get('Change'))
            if is_stock:
                previous = close - chg if close is not None and chg is not None else None
                member_rows.append({
                    'code': code, 'name': name, 'price': close, 'change': chg,
                    'changePct': round(chg / previous * 100.0, 2) if previous else None,
                    'mkt': 'TW', 'ex': 'TWSE', 'asOf': r.get('Date'), 'value': fnum(r.get('TradeValue')),
                })
            if close is None or chg is None:
                continue
            prev = close - chg
            if not prev:
                continue
            pct = chg / prev * 100.0
            # 權證漏網：單日 ±30% 以上且非槓桿 ETF 代號 → 略過
            if abs(pct) > 30 and not code.endswith(('L', 'R')):
                continue
            val = fnum(r.get('TradeValue'))
            date_s = date_s or str(r.get('Date') or '').strip() or None
            rows.append({
                'code': code, 'name': name, 'price': close, 'change': chg,
                'changePct': round(pct, 2), 'value': val, 'mkt': 'TW', 'ex': 'TWSE',
            })

    def ingest_tpex(arr):
        nonlocal tpex_date_s
        seen_codes = {x['code'] for x in rows}
        for r in arr or []:
            if not isinstance(r, dict):
                continue
            code = str(r.get('SecuritiesCompanyCode') or r.get('Code') or r.get('公司代號') or '').strip()
            name = str(r.get('CompanyName') or r.get('Name') or r.get('公司簡稱') or '').strip()
            if any(k in name for k in ('購', '售', '牛證', '熊證', '認購', '認售')):
                continue
            tpex_date_s = tpex_date_s or str(r.get('Date') or '').strip() or None
            if not (_CODE4.match(code) or (code.startswith('00') and len(code) <= 6)):
                continue
            close = fnum(r.get('Close') or r.get('ClosingPrice') or r.get('收盤'))
            # TPEx 常見：Change / 漲跌
            chg = fnum(r.get('Change') if r.get('Change') is not None else r.get('漲跌'))
            if close is None:
                continue
            if chg is None:
                # 有些欄位是百分比
                pct = fnum(r.get('ChangePercent') or r.get('漲跌幅'))
                if pct is None:
                    continue
            else:
                prev = close - chg
                if not prev:
                    continue
                pct = chg / prev * 100.0
            if abs(pct) > 30 and not code.endswith(('L', 'R')):
                continue
            if code in seen_codes:
                continue
            seen_codes.add(code)
            rows.append({
                'code': code, 'name': name or code, 'price': close,
                'change': chg, 'changePct': round(pct, 2),
                'value': fnum(r.get('TradeValue') or r.get('TransactionAmount') or r.get('成交金額')),
                'mkt': 'TW', 'ex': 'TPEx',
            })

    source_deadline = time.monotonic() + 8.5

    def _get_json(url, timeout=8):
        # TPEx 約 5 MB 的批次檔曾在後端日誌累積數百次連線重設／IncompleteRead；沿用 http_client
        # 的暫態重試與 gzip。呼叫端 join 上限 9 秒，故只重試一次。
        import http_client as _hc
        return _hc.fetch_json(
            url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json', 'Accept-Encoding': 'gzip'},
            timeout=timeout, retries=1, deadline=source_deadline)

    # TWSE + TPEx 並行（本函式可能在 thread pool 內執行，用獨立短線程避免巢狀死鎖）
    source_results = {"TWSE": (None, None), "TPEx": (None, None)}

    def _twse():
        twse_rows = None
        try:
            if target_date:
                import sector_flow as _dated_sector_flow
                day = _dated_sector_flow.normalize_session_date(target_date)
                payload = _get_json(
                    'https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?date=' +
                    str(day or target_date) + '&type=ALLBUT0999&response=json', timeout=8)
                twse_rows = _dated_sector_flow.parse_twse_daily_stock_table(payload)
                if not twse_rows:
                    raise ValueError('dated MI_INDEX stock table unavailable')
            else:
                twse_rows = _get_json(
                    'https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL', timeout=8)
            source_results["TWSE"] = (twse_rows, None)
        except Exception as e:
            source_results["TWSE"] = (None, e)

    def _tpex():
        tpex_rows = None
        try:
            tpex_rows = _get_json(
                'https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes', timeout=8)
            source_results["TPEx"] = (tpex_rows, None)
        except Exception as e:
            source_results["TPEx"] = (None, e)

    t1 = threading.Thread(target=_twse, daemon=True)
    t2 = threading.Thread(target=_tpex, daemon=True)
    sector_result = ({}, None)
    def _sectors():
        nonlocal sector_result
        try:
            sector_result = (_get_tw_sectors(deadline=source_deadline) or {}, None)
        except Exception as error:
            sector_result = (dict(getattr(error, 'partial_sectors', {})), error)
    t3 = threading.Thread(target=_sectors, daemon=True)
    t1.start(); t2.start(); t3.start()
    t1.join(max(0, source_deadline - time.monotonic()))
    t2.join(max(0, source_deadline - time.monotonic()))
    t3.join(max(0, source_deadline - time.monotonic()))
    smap, sector_error = ({}, TimeoutError('產業分類來源超過整體期限')) if t3.is_alive() else sector_result
    # 主執行緒只使用完成後的快照；晚到 worker 不會改寫這些區域變數。
    twse_rows, err_twse = (None, TimeoutError('TWSE 來源超過整體期限')) if t1.is_alive() else source_results['TWSE']
    tpex_rows, err_tpex = (None, TimeoutError('TPEx 來源超過整體期限')) if t2.is_alive() else source_results['TPEx']
    source_used = {'TWSE': False, 'TPEx': False}
    if twse_rows is not None:
        before_rows, before_members, before_date = len(rows), len(member_rows), date_s
        try:
            ingest_twse(twse_rows)
            if len(rows) == before_rows and len(member_rows) == before_members:
                raise ValueError('TWSE 未取得可用資料')
            source_used['TWSE'] = True
        except Exception as e:
            del rows[before_rows:]; del member_rows[before_members:]
            date_s = before_date
            err_twse = e
            print('[movers] TWSE ingest', e)
    elif err_twse:
        print('[movers] TWSE', err_twse)
    if tpex_rows is not None:
        before_rows, before_date = len(rows), tpex_date_s
        try:
            if target_date:
                import sector_flow as _session_sector_flow
                _target_day = _session_sector_flow.normalize_session_date(target_date)
                _tpex_day = _session_sector_flow.normalize_session_date(
                    (tpex_rows[0] if tpex_rows else {}).get('Date'))
                if _target_day and _tpex_day != _target_day:
                    raise ValueError('TPEx 資料日與目標交易日不一致')
            ingest_tpex(tpex_rows)
            if len(rows) == before_rows:
                raise ValueError('TPEx 未取得可用資料')
            source_used['TPEx'] = True
        except Exception as e:
            del rows[before_rows:]
            tpex_date_s = before_date
            err_tpex = e
            print('[movers] TPEx ingest', e)
    elif err_tpex:
        print('[movers] TPEx', err_tpex)
    source_errors = {name: str(error) for name, error in (('TWSE', err_twse), ('TPEx', err_tpex)) if error}
    if sector_error:
        source_errors['sectors'] = str(sector_error)

    if not rows and not (include_rows and member_rows):
        return {'ok': False, 'date': date_s, 'gainers': [], 'losers': [], 'source': None, 'error': 'no rows', 'sourceErrors': source_errors}

    rows.sort(key=lambda x: x['changePct'], reverse=True)
    n = max(1, min(int(n or 8), 30))
    # 近漲跌停近似清單：上市（TWSE）四碼證券含存託憑證、|漲跌|≥9.9%。
    # 家數仍可能 ≠ 證交所 MI_INDEX「股票」欄括號（官方含特殊漲跌幅／撮合判定）。
    NEAR_LIMIT = 9.9

    def _near_twse_eq(r, side):
        code = str(r.get('code') or '')
        if r.get('ex') != 'TWSE' or not _CODE4.match(code):
            return False
        pct = r.get('changePct')
        if pct is None:
            return False
        return (pct >= NEAR_LIMIT) if side == 'up' else (pct <= -NEAR_LIMIT)

    limit_up = [r for r in rows if _near_twse_eq(r, 'up')][:40]
    limit_down = [r for r in reversed(rows) if _near_twse_eq(r, 'down')][:40]

    # 產業別（OpenAPI 月營收「產業別」）— 供總覽近漲跌停標籤／與類股輪動聯動

    def _tag_industry(lst):
        for r in lst or []:
            code = str(r.get('code') or '')
            ind = smap.get(code)
            if ind:
                r['industry'] = ind
                # 短標：去掉尾「業」以對齊 MI_INDEX 類股簡稱（半導體業→半導體）
                r['industryShort'] = ind[:-1] if ind.endswith('業') and len(ind) > 2 else ind
        return lst

    _tag_industry(rows)
    _tag_industry(member_rows)
    _tag_industry(limit_up)
    _tag_industry(limit_down)
    classification_rows = member_rows
    classification_codes = {str(r.get('code') or '') for r in classification_rows
                            if r.get('ex') == 'TWSE' and _CODE4.fullmatch(str(r.get('code') or ''))}
    classified_codes = {str(r.get('code') or '') for r in classification_rows
                        if str(r.get('code') or '') in classification_codes and r.get('industry')
                        and r.get('ex') == 'TWSE'}
    classification_coverage = (100.0 * len(classified_codes) / len(classification_codes)
                               if classification_codes else 0.0)
    # 同日上市四碼證券含存託憑證；已分類成交額為分子，所有有效成交額（含未分類）為分母。
    # ETF／權證／上櫃不混入；分類不完整時保留資料並禁止宣稱完整資金流。
    industry_turnover_ntd = {}
    industry_stock_count = {}
    total_turnover_ntd = 0.0
    has_turnover = False
    try:
        import sector_flow as _sector_turnover_flow
        for r in member_rows:
            code = str(r.get('code') or '')
            value = r.get('value')
            industry = r.get('industry')
            if r.get('ex') != 'TWSE' or not _CODE4.fullmatch(code) or value is None:
                continue
            value = float(value)
            if not math.isfinite(value) or value < 0:
                continue
            total_turnover_ntd += value
            has_turnover = True
            if not industry:
                continue
            key_ind = _sector_turnover_flow.normalize_sector_name(industry)
            industry_turnover_ntd[key_ind] = industry_turnover_ntd.get(key_ind, 0.0) + float(value)
            industry_stock_count[key_ind] = industry_stock_count.get(key_ind, 0) + 1
    except Exception as e:
        print('[movers] industry turnover aggregate', e)
        industry_turnover_ntd = {}
        industry_stock_count = {}
        has_turnover = False
    industry_turnover_yi = {k: round(v / 1e8, 3) for k, v in industry_turnover_ntd.items()}
    industry_turnover_total_yi = round(total_turnover_ntd / 1e8, 3) if has_turnover else None
    gainers = _tag_industry(rows[:n])
    losers = _tag_industry(list(reversed(rows[-n:])))

    return {
        'ok': True,
        'date': date_s,
        'gainers': gainers,
        'losers': losers,
        'limitUp': limit_up,
        'limitDown': limit_down,
        'limitThreshold': NEAR_LIMIT,
        'limitNote': '近漲跌停近似：上市四碼證券（含存託憑證）|漲跌|≥9.9%，不含 ETF／櫃買；家數≠證交所官方括號',
        'source': ' + '.join(name for name, used in (('TWSE STOCK_DAY_ALL', source_used['TWSE']), ('TPEx daily', source_used['TPEx'])) if used),
        'sourceErrors': source_errors,
        'partial': bool(source_errors),
        'count': len(rows),
        'industryTurnoverYi': industry_turnover_yi,
        'industryTurnoverTotalYi': industry_turnover_total_yi,
        'industryTurnoverStockCount': industry_stock_count,
        'classificationCount': len(classified_codes),
        'classificationTotal': len(classification_codes),
        'classificationCoveragePct': round(classification_coverage, 2),
        'classificationComplete': not sector_error and bool(classification_codes) and classified_codes == classification_codes,
        'industryTurnoverDate': date_s,
        'tpexDate': tpex_date_s,
        'industryTurnoverSource': (
            'TWSE MI_INDEX ALLBUT0999 dated TradeValue + issuer industry classification'
            if target_date else
            'TWSE STOCK_DAY_ALL TradeValue + issuer industry classification'),
        **({'rows': member_rows, 'twseAvailable': source_used['TWSE']} if include_rows else {}),
    }


def _macro_latest(series_key, years=10, timeout=8, retries=1, allow_fetch=True):
    """讀 MACRO_SERIES 最後一點（走 _macro_cache／種子／備援，與 /macro/<key> 同源）。失敗回 None。
       /pulse 請用 timeout<=4、retries=1，避免 FRED 不通時拖垮總覽。"""
    from datetime import date as _date
    spec = MACRO_SERIES.get(series_key)
    if not spec:
        return None
    today = _macro_today()
    ckey = f'{series_key}:{years}:{today.strftime("%Y%m%d")}'
    cached = _macro_cache.get(ckey)
    d = None
    if cached:
        try:
            d = json.loads(cached.decode('utf-8') if isinstance(cached, (bytes, bytearray)) else cached)
        except Exception:
            d = None
    if d is None and allow_fetch:
        until = _macro_fail_until.get(ckey) or 0
        if until > time.time():
            # 冷卻期間仍嘗試種子秒開（force_live=False）
            try:
                d = _macro_payload(series_key, years=years, force_live=False)
                if not (d.get('points') or []):
                    return None
            except Exception:
                return None
        else:
            try:
                # pulse 路徑不 force_live：有種子秒回；無種子才走 Yahoo／BLS
                d = _macro_payload(series_key, years=years, force_live=False)
            except Exception as e:
                _macro_fail_until[ckey] = time.time() + 300
                print('[macro] latest', series_key, e)
                return None
            if d.get('points'):
                body = json.dumps(d, ensure_ascii=False).encode()
                _macro_cache[ckey] = body
                _macro_fail_until.pop(ckey, None)
            else:
                _macro_fail_until[ckey] = time.time() + 300
                return None
    pts = (d or {}).get('points') or []
    if not pts:
        return None
    last = pts[-1]
    return {
        'key': series_key,
        'label': d.get('label') or series_key,
        'unit': d.get('unit') or '',
        'date': last.get('date'),
        'value': last.get('value'),
        'source': d.get('source'),
        # 過去只回最後一點：Pulse／總覽拿到的過期、未驗證或日期異常的值，看起來和正常值一樣。
        # 新增欄位（只加不改），讓畫面能標示；判定與 /macro/<key> 同源。
        'freshness': d.get('freshness'),
        'age': d.get('age'),
        'ageUnit': d.get('ageUnit'),
        'maxAge': d.get('maxAge'),
    }


def _yf_mktbar_day_change(res):
    """與前端 polish_v3.refreshMktBar（圖表→市場）完全一致的日漲跌口徑。

    輸入：Yahoo chart.result[0]（建議 range=5d&interval=1d，與 mkt-bar 同源）。
    公式：
      cur  = regularMarketPrice（有效）否則最後一根日線收盤
      prev = regularMarketPreviousClose（有效）
           否則倒數第二根日線收盤
           否則 chartPreviousClose || previousClose
      chgPct = (cur - prev) / prev * 100
    回 {price, prevClose, changePct} 或 None。
    """
    if not res:
        return None
    meta = res.get('meta') or {}
    ts_arr = res.get('timestamp') or []
    raw_closes = ((res.get('indicators') or {}).get('quote') or [{}])[0].get('close') or []
    valid = []
    n = min(len(ts_arr), len(raw_closes))
    for i in range(n):
        c, t = raw_closes[i], ts_arr[i]
        if c is None or t is None:
            continue
        try:
            cf = float(c)
        except (TypeError, ValueError):
            continue
        if cf != cf:  # NaN
            continue
        valid.append((t, cf))
    if len(valid) < 1:
        return None
    last_c = valid[-1][1]
    prev_bar = valid[-2][1] if len(valid) >= 2 else None

    def _pos(v):
        if v is None:
            return None
        try:
            f = float(v)
        except (TypeError, ValueError):
            return None
        if f != f or f <= 0:
            return None
        return f

    rmp = _pos(meta.get('regularMarketPrice'))
    rmpc = _pos(meta.get('regularMarketPreviousClose'))
    cur = rmp if rmp is not None else last_c
    if rmpc is not None:
        prev = rmpc
    elif prev_bar is not None:
        prev = prev_bar
    else:
        prev = _pos(meta.get('chartPreviousClose')) or _pos(meta.get('previousClose'))
    if cur is None or prev is None or prev <= 0:
        return None
    try:
        cur_f = float(cur)
        prev_f = float(prev)
    except (TypeError, ValueError):
        return None
    if cur_f != cur_f or prev_f != prev_f or prev_f <= 0:
        return None
    return {
        'price': cur_f,
        'prevClose': prev_f,
        'changePct': (cur_f - prev_f) / prev_f * 100.0,
    }



def _trusted_quote_override(sym):
    """sym 若為 Yahoo 不可信標的 → 回 {price,prevClose,changePct,source} 否則 None。
       MIS 抓取/熔斷失敗時回 None,讓呼叫端走原 Yahoo 流程(不會比現況更糟)。"""
    spec = _BAD_YF.get(sym)
    if not spec:
        return None
    ex_ch, code, _kind = spec
    try:
        idx = _twse_mis_index(ex_ch).get(code) or {}
        if idx.get('price') is None:
            return None
        return {'price': idx['price'], 'prevClose': idx['prevClose'],
                'changePct': idx['changePct'], 'source': 'twse-mis',
                'open': idx.get('open'), 'high': idx.get('high'), 'low': idx.get('low')}
    except Exception:
        return None


def _trusted_prev_close(sym):
    """Yahoo 不可信標的（^TWII、^TWOII）的官方昨收；MIS 抓取失敗或沒有昨收時回 None。

    MIS 在盤前沒有成交價與開盤價時，`_trusted_quote_override` 回 None，報價改走 Yahoo；但 MIS 仍帶官方昨收 `y`。
    Yahoo 的 chartPreviousClose 曾與官方差 1%（2026-10-14：49302 對 48341.31），用 Yahoo 價配官方昨收才不會重現（審查 QB-12）。"""
    spec = _BAD_YF.get(sym)
    if not spec:
        return None
    ex_ch, code, _kind = spec
    try:
        prev = (_twse_mis_index(ex_ch).get(code) or {}).get('prevClose')
    except Exception as exc:
        log_once('trusted-prev-close', f'{sym} 官方昨收無法取得，沿用 Yahoo 昨收：', exc=exc)
        return None
    if isinstance(prev, (int, float)) and not isinstance(prev, bool) and math.isfinite(prev) and prev > 0:
        return float(prev)
    return None


def _run_selftests():
    """資料完整性核心函式單元測試(瀏覽器 /selftest 觸發,真函式真執行)。
       涵蓋:昨收口徑優先序、報價異常驗證、源熔斷狀態機。回 {passed,total,allPass,cases}。
       這幾處正是過去反覆踩 bug 的地方(漲幅亂跳/櫃買/520),有迴歸測試後改動不會悄悄壞掉。"""
    cases = []

    def ck(name, got, exp):
        cases.append({'name': name, 'pass': got == exp, 'got': got, 'exp': exp})

    # _yf_prevclose 昨收口徑優先序
    ck('prevclose:rmpc優先', _yf_prevclose({'regularMarketPreviousClose': 100, 'previousClose': 99, 'chartPreviousClose': 50}), 100)
    ck('prevclose:退previousClose', _yf_prevclose({'previousClose': 99, 'chartPreviousClose': 50}), 99)
    ck('prevclose:退chartPrev', _yf_prevclose({'chartPreviousClose': 50}), 50)
    ck('prevclose:空meta回None', _yf_prevclose({}), None)
    ck('prevclose:None回None', _yf_prevclose(None), None)

    # _yf_mktbar_day_change：與圖表→市場 refreshMktBar 同源公式
    _mkt_res = {
        'meta': {'regularMarketPrice': 110.0, 'regularMarketPreviousClose': 100.0,
                 'chartPreviousClose': 80.0, 'previousClose': 90.0},
        'timestamp': [1, 2, 3],
        'indicators': {'quote': [{'close': [95.0, 100.0, 108.0]}]},
    }
    _mkt_q = _yf_mktbar_day_change(_mkt_res)
    ck('mktbar:rmpc優先', round(_mkt_q['changePct'], 4) if _mkt_q else None, 10.0)
    ck('mktbar:price用rmp', _mkt_q['price'] if _mkt_q else None, 110.0)
    _mkt_res2 = {
        'meta': {'regularMarketPrice': 108.0, 'chartPreviousClose': 50.0},
        'timestamp': [1, 2, 3],
        'indicators': {'quote': [{'close': [95.0, 100.0, 108.0]}]},
    }
    _mkt_q2 = _yf_mktbar_day_change(_mkt_res2)
    # 無 RMPC → 用倒數第二根日線 100，而非誤用 chartPreviousClose 50
    ck('mktbar:無rmpc用日線昨收', round(_mkt_q2['changePct'], 4) if _mkt_q2 else None, 8.0)
    ck('mktbar:無rmpc prev=100', _mkt_q2['prevClose'] if _mkt_q2 else None, 100.0)

    # _anom_quote 報價異常驗證
    ck('anom:正常指數不suspect', _anom_quote(430, 429, 0.2, 'index')[0], False)
    ck('anom:櫃買419/267離譜', _anom_quote(419, 267, 56.9, 'index')[0], True)
    ck('anom:櫃買105過低', _anom_quote(105, 267, -60.7, 'index')[0], True)
    ck('anom:price<=0', _anom_quote(0, 100, 0, 'stock')[0], True)
    ck('anom:個股+10%正常', _anom_quote(110, 100, 10, 'stock')[0], False)
    ck('anom:個股+30%超漲停', _anom_quote(130, 100, 30, 'stock')[0], True)
    ck('anom:海外+30%正常', _anom_quote(130, 100, 30, 'foreign')[0], False)
    ck('anom:海外比值離譜仍攔', _anom_quote(300, 100, 200, 'foreign')[0], True)
    ck('anom:種類台指', _anom_quote_kind('^TWII'), 'index')
    ck('anom:種類VIX', _anom_quote_kind('^VIX'), 'foreign')

    # _src 熔斷狀態機(用 __test__ 源,測完清掉不污染真源)
    try:
        _SRC_HEALTH.pop('__test__', None)
        for _ in range(_SRC_CB_THRESHOLD):
            _src_record('__test__', False, 5, 'x')
        ck('breaker:連敗後開啟', _src_breaker_open('__test__'), True)
        _src_record('__test__', True, 5)
        ck('breaker:成功後關閉', _src_breaker_open('__test__'), False)
    finally:
        _SRC_HEALTH.pop('__test__', None)

    passed = sum(1 for c in cases if c['pass'])
    return {'passed': passed, 'total': len(cases), 'allPass': passed == len(cases), 'cases': cases}

# ── Threading HTTP server ──────────────────────────────────────
def _build_breadth_payload(force=False):
    return _breadth_build.build_breadth_payload(
        _cache,
        force=force,
        base_dir=_BASE,
        yf_headers=YF_HEADERS,
        twse_mis_index=_twse_mis_index,
        build_tw_market_fundamental=_build_tw_market_fundamental,
    )




def _configure_pulse_modules():
    _pulse_global.configure(
        quote_pool=_pulse_quote_pool,
        trusted_quote_override=_trusted_quote_override,
        fetch_one=fetch_one,
        yf_mktbar_day_change=_yf_mktbar_day_change,
    )
    _pulse_orchestration.configure(
        cache=_cache,
        pulse_extras_pool=_pulse_extras_pool,
        pulse_side_pool=_pulse_side_pool,
        build_breadth_payload=_build_breadth_payload,
        build_tw_market_fundamental=_build_tw_market_fundamental,
        twse_mis_index=_twse_mis_index,
        yf_batch_quotes=_pulse_global.yf_batch_quotes,
        macro_latest=_macro_latest,
        fetch_day_movers=_fetch_day_movers,
        fmtqik_turnover=_fmtqik_turnover,
        fmtqik_index_closes=_fmtqik_index_closes,
        tw_index_closes=_tw_index_closes,
        turnover_quant=_turnover_quant,
        price_series_quant=_price_series_quant,
        fetch_one=fetch_one,
    )


_configure_pulse_modules()

try:
    import industry_revenue as _industry_revenue_module
    _industry_revenue_module.configure(_openapi_lookup_list)
except Exception as _ir_cfg_exc:
    print('[industry_revenue] configure failed:', _ir_cfg_exc)

class ThreadingHTTPServer(socketserver.ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 64

class Handler(ResearchIntegrationRoutesMixin, ResearchWorkflowRoutesMixin, UpdateRoutesMixin, StockSignalsRoutesMixin, FeaturesRoutesMixin, DecisionRoutesMixin, OvernightIntradayRoutesMixin, ConditionalExpectationRoutesMixin, PeakObservationRoutesMixin, PeakObservation100dRoutesMixin, Touxin5dRoutesMixin, ShadowMultifactorRoutesMixin, OptionsRoutesMixin, PulseRoutesMixin, AiRoutesMixin, EtfRoutesMixin, SimpleHTTPRequestHandler):
    _BASE = _BASE
    protocol_version = 'HTTP/1.1'   # enables keep-alive

    def parse_request(self):
        # parser 可能在賦值 headers 前拒絕；不能保留上一個請求的標頭。
        self.headers = self.MessageClass()
        if not super().parse_request():
            return False
        # 後端只綁 loopback，但瀏覽器仍可能經 DNS rebinding 以外部網域連進來並讀取 GET 回應。
        # 以實際綁定的埠比對（測試伺服器使用隨機埠）；正式站閘道轉發時會把 Host 改寫成 127.0.0.1:<後端埠>。
        bound_port = (getattr(self.server, 'server_address', None) or (None, PORT))[1]
        if not is_local_host_header(self.headers.get('Host'), bound_port):
            self.send_error(403, 'host not allowed')
            return False
        return True

    def send_error(self, code, message=None, explain=None):
        if getattr(self, 'headers', None) is None:
            self.headers = self.MessageClass()
        if self._rejected_body_present():
            close_rejected_body(self)
        return super().send_error(code, message, explain)

    def _research_runtime(self):
        """研究僅注入既有快取；不把具有抓取副作用的函式傳入研究層。"""
        with _openapi_state_lock:
            official = dict(_openapi_ds)
        return {'official': official, 'names': dict(_TW_NAMES.get('map') or {}),
                'sectors': dict(_TW_SECTORS.get('map') or {}),
                'technologySectors': set(_TECH_SECTORS), 'chipHistory': CHIP_HISTORY_PATH}

    def _handle_index(self):
        """tip UX only：一律送 tip 建置產物；缺 shell_v5／pulse_v5 視為壞樹。"""
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        fn_v2 = os.path.join(base_dir, 'stock_terminal_v2.html')
        fn_v1 = os.path.join(base_dir, 'stock_terminal.html')
        fn = fn_v2 if os.path.exists(fn_v2) else fn_v1
        if not os.path.exists(fn):
            self._err('tip UX HTML missing — run: python build_v2.py', 500)
            return
        try:
            with open(fn, 'rb') as f:
                content = f.read()
            # 契約：tip 建置必須注入 shell_v5 + pulse_v5；否則使用者會看到舊圖表殼
            low = content[: min(len(content), 2_000_000)].lower()
            if b'shell_v5.js' not in low or b'pulse_v5.js' not in low:
                self._err(
                    'HTML is not tip UX (missing shell_v5/pulse_v5). '
                    'Stay on TIP_BRANCH and run: python build_v2.py && .\\scripts\\go.bat',
                    500,
                )
                return
            # 無 hash 時由頁首腳本導向 #pulse（見 build_v2 tip-boot）；回應加 tip 標記
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
            self.send_header('Pragma', 'no-cache')
            self.send_header('Expires', '0')
            self.send_header('X-Stock-Terminal-UX', 'tip')
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        except Exception as e:
            self._err('failed to read index HTML: ' + str(e), 500)

    _MUTATING_GET_KEYS = ('refresh', 'nocache', 'action')
    _MUTATING_HOLDERS = ('refresh', 'update', 'backfill', 'archive')

    def _mutating_get(self):
        """GET 但會觸發抓取、回補或快取失效的請求（舊前端契約保留 GET，故以來源檢查補強）。"""
        parts = urlparse(self.path)
        # 與 _handle_holders 同樣先解碼一次；空白與斜線一併去掉（%20refresh、backfill%2F 也算）。
        if parts.path.startswith('/holders/') and unquote(parts.path[9:]).strip(' \t\r\n/').lower() in self._MUTATING_HOLDERS:
            return True
        qs = parse_qs(parts.query)
        return any((qs.get(k) or [''])[0].strip().lower() in ('1', 'true', 'yes', 'backfill', 'refresh')
                   for k in self._MUTATING_GET_KEYS)

    def _cross_site_get(self):
        """瀏覽器明示的跨站請求（<img>、<script>、導覽）或來源不是本站／WaveDeck。非瀏覽器呼叫沒有這些標頭，放行。"""
        if (self.headers.get('Sec-Fetch-Site') or '').lower() == 'cross-site':
            return True
        return not self._origin_ok()

    def do_GET(self):
        self._ensure_trace_id()
        if self._mutating_get() and self._cross_site_get():
            self._err('forbidden (cross-origin)', 403); return
        p = self.path
        if p in ('/', '/index.html', '/stock_terminal.html', '/stock_terminal_v2.html') or p.startswith('/stock_terminal'):
            self._handle_index()
            return
        elif p.startswith('/yf/batch'):
            self._handle_batch()
        elif p.startswith('/yf/'):
            sym = normalize_symbol(p[4:].split('?')[0])
            if not sym: self._err('bad symbol', 400); return
            self._handle_single(sym)
        elif p.startswith('/etf-delta'):
            self._handle_etf_delta()
        elif p == '/etf-catalog' or p.startswith('/etf-catalog?'):
            self._handle_etf_catalog_get()
        elif p == '/etf-tracker/status' or p.startswith('/etf-tracker/status?'):
            self._handle_tracker_status()
        elif p == '/quote-batch' or p.startswith('/quote-batch?'):
            self._handle_quote_batch()
        elif p.startswith('/quote/'):
            sym = normalize_symbol(p[7:].split('?')[0])
            if not sym: self._err('bad symbol', 400); return
            self._handle_quote(sym)
        elif p.split('?')[0] in ('/daily-cache/refresh', '/daily-cache/cancel'):
            self._method_not_allowed('POST')
        elif p == '/daily-cache/status' or p.startswith('/daily-cache/status?'):
            import daily_cache_jobs
            self._ok(json.dumps(daily_cache_jobs.status(), ensure_ascii=False).encode())
        elif p == '/kline-events' or p.startswith('/kline-events?'):
            self._handle_kline_events()
        elif p.split('?')[0] in ('/research/workflow', '/research/subject', '/research/validation', '/research/portfolio'):
            method = {'/research/workflow': self._handle_research_workflow,
                      '/research/subject': self._handle_research_subject,
                      '/research/validation': self._handle_research_validation,
                      '/research/portfolio': self._handle_research_portfolio}
            method[p.split('?')[0]]()
        elif p.startswith('/valuation-research/'):
            self._handle_valuation_research()
        elif p.split('?')[0] in ('/breakout-research', '/breakout-shadow'):
            self._handle_breakout_research()
        elif p == '/txf-intraday' or p.startswith('/txf-intraday?'):
            import txf_intraday
            self._ok(json.dumps(txf_intraday.get(), ensure_ascii=False).encode())
        elif p == '/bars' or p.startswith('/bars?'):
            self._handle_bars()
        elif p == '/universe' or p.startswith('/universe?'):
            self._handle_universe()
        elif p == '/datasources' or p.startswith('/datasources?'):
            self._handle_datasources()
        elif p.startswith('/chip/'):
            sym = unquote(p[6:].split('?')[0])
            self._handle_chip(sym)
        elif p.startswith('/holders/'):
            rest = unquote(p[9:].split('?')[0]).strip('/')
            self._handle_holders(rest)
        elif p.startswith('/keystats/'):
            sym = normalize_symbol(p[10:].split('?')[0])
            if not sym: self._err('bad symbol', 400); return
            self._handle_keystats(sym)
        elif p.startswith('/fundamental/'):
            sym = normalize_symbol(p[13:].split('?')[0])
            if not sym: self._err('bad symbol', 400); return
            self._handle_fundamental(sym)
        elif p.startswith('/valuation/'):
            sym = normalize_symbol(p[11:].split('?')[0])
            if not sym: self._err('bad symbol', 400); return
            self._handle_valuation(sym)
        elif p == '/marketflow' or p.startswith('/marketflow?'):
            self._handle_marketflow()
        elif p == '/breadth' or p.startswith('/breadth?'):
            self._handle_breadth()
        elif p in ('/updates', '/updates/archive') or p.startswith('/updates?'):
            self._handle_updates_get()
        elif p == '/pulse/update-status' or p.startswith('/pulse/update-status?'):
            self._handle_pulse_update_status()
        elif p == '/pulse' or p.startswith('/pulse?'):
            self._handle_pulse()
        elif p == '/pulse/history' or p.startswith('/pulse/history?'):
            self._handle_pulse_history()
        elif p == '/decision/context' or p.startswith('/decision/context?'):
            self._handle_decision_context()
        elif p == '/decision/history' or p.startswith('/decision/history?'):
            self._handle_decision_history()
        elif p == '/signals/active' or p.startswith('/signals/active?'):
            self._handle_signal_active()
        elif p == '/signals/history' or p.startswith('/signals/history?'):
            self._handle_signal_history()
        elif p == '/signals/performance' or p.startswith('/signals/performance?'):
            self._handle_signal_performance()
        elif p == '/stock-signals' or p.startswith('/stock-signals?'):
            self._handle_stock_signals()
        elif p == '/stock-signals/batch' or p.startswith('/stock-signals/batch?'):
            self._handle_stock_signals_batch()
        elif p == '/stock-signals/catalog' or p.startswith('/stock-signals/catalog?'):
            self._handle_stock_signals_catalog()
        elif p == '/stock-signals/push-config' or p.startswith('/stock-signals/push-config?'):
            self._handle_stock_signals_push_config_get()
        elif p == '/stock-signals/digest/preview' or p.startswith('/stock-signals/digest/preview?'):
            self._handle_stock_signals_digest_preview()
        elif p == '/stock-signals/research/status' or p.startswith('/stock-signals/research/status?'):
            self._handle_stock_research_status()
        elif p == '/stock-signals/pooled' or p.startswith('/stock-signals/pooled?'):
            self._handle_stock_signals_pooled()
        elif p == '/research/overnight-intraday' or p.startswith('/research/overnight-intraday?'):
            self._handle_overnight_intraday()
        elif p == '/research/conditional-expectation/p1' or p.startswith('/research/conditional-expectation/p1?'):
            self._handle_conditional_expectation_p1()
        elif p == '/research/conditional-expectation' or p.startswith('/research/conditional-expectation?'):
            self._handle_conditional_expectation()
        elif p == '/research/peak-observation' or p.startswith('/research/peak-observation?'):
            self._handle_peak_observation()
        elif p == '/research/peak-observation-100d' or p.startswith('/research/peak-observation-100d?'):
            self._handle_peak_observation_100d()
        elif p == '/research/touxin-5d-netbuy' or p.startswith('/research/touxin-5d-netbuy?'):
            self._handle_touxin_5d_netbuy()
        elif p == '/research/shadow-multifactor' or p.startswith('/research/shadow-multifactor?'):
            self._handle_shadow_multifactor()
        elif p == '/research/promotion-gate' or p.startswith('/research/promotion-gate?'):
            self._handle_promotion_gate()
        elif p == '/options/txo/structure' or p.startswith('/options/txo/structure?'):
            self._handle_options_structure()
        elif p == '/options/txo/history' or p.startswith('/options/txo/history?'):
            self._handle_options_history()
        elif p == '/key-levels' or p.startswith('/key-levels?'):
            self._handle_key_levels()
        elif p == '/sync' or p.startswith('/sync?'):
            self._method_not_allowed('POST')
        elif p == '/sync/status' or p.startswith('/sync/status?'):
            self._handle_sync_status()
        elif p == '/movers' or p.startswith('/movers?'):
            self._handle_movers()
        elif p == '/inst-rank' or p.startswith('/inst-rank?'):
            self._handle_inst_rank()
        elif p == '/events' or p.startswith('/events?'):
            self._handle_events()
        elif p == '/flash' or p.startswith('/flash?'):
            self._handle_flash()
        elif p == '/sector-members' or p.startswith('/sector-members?'):
            self._handle_sector_members()
        elif p == '/sectors' or p.startswith('/sectors?'):
            self._handle_sectors()
        elif p == '/ai/local/status' or p.startswith('/ai/local/status?'):
            self._handle_ai_local_status()
        elif p == '/screener' or p.startswith('/screener?'):
            self._handle_screener_get()
        elif p == '/focus' or p.startswith('/focus?'):
            self._handle_focus()
        elif p == '/alert/status' or p.startswith('/alert/status?'):
            self._alert_status()
        elif p == '/alert/rules' or p.startswith('/alert/rules?'):
            self._alert_get_rules()
        elif p == '/alert/config' or p.startswith('/alert/config?'):
            self._alert_get_config()
        elif p == '/watch/status' or p.startswith('/watch/status?'):
            self._watch_status()
        elif p == '/txf' or p.startswith('/txf?'):
            self._handle_txf()
        elif p == '/stockfut' or p.startswith('/stockfut?'):
            self._handle_stockfut()
        elif p == '/twindex' or p.startswith('/twindex?'):
            self._handle_twindex()
        elif p == '/market/snapshot' or p.startswith('/market/snapshot?'):
            self._handle_market_snapshot()
        elif p == '/margin_ratio' or p.startswith('/margin_ratio?'):
            self._handle_margin_ratio()
        elif p == '/search' or p.startswith('/search?'):
            self._handle_search()
        elif p == '/ai-key/status':
            self._handle_ai_key_status()
        elif p == '/ai-model' or p.startswith('/ai-model?'):
            self._handle_ai_model()
        elif p == '/twquote-batch' or p.startswith('/twquote-batch?'):
            self._handle_twquote_batch()
        elif p == '/twquote' or p.startswith('/twquote?'):
            self._handle_twquote()
        elif p == '/selftest' or p.startswith('/selftest?'):
            self._ok(json.dumps(_run_selftests(), ensure_ascii=False).encode())
        elif p.startswith('/draw/'):
            self._handle_draw_get(p[len('/draw/'):].split('?')[0])
        elif p == '/macro' or p.startswith('/macro?'):
            self._handle_macro('')
        elif p.startswith('/macro/'):
            self._handle_macro(p[len('/macro/'):].split('?')[0])
        elif p == '/features' or p.startswith('/features?'):
            self._handle_features()
        elif p == '/health/live':
            # Lightweight process-liveness contract for local supervisors.
            # Keep this free of database, provider, WaveDeck and decision-engine
            # reads so startup probes cannot create a self-amplifying timeout.
            self._ok(json.dumps({
                'ok': True,
                'status': 'ok',
                'liveness': True,
                'runtimeCommit': RUNTIME_COMMIT,
                'bind': HOST,
                'port': PORT,
            }, ensure_ascii=False).encode())
        elif p == '/health':
            d = find_etf_dir()
            files = list_etf_files()
            etf_health = etf_history_status()
            jobs = {}
            try:
                import quote_api as qa
                jobs = qa.jobs_snapshot()
            except Exception as e:
                jobs = {'error': str(e)}
            wd_bus = None
            try:
                import wavedeck_bus as wdb
                snap = wdb.snapshot()
                wd_bus = snap.get('wavedeck') or {
                    'report_at': snap.get('report_at'),
                    'age_sec': snap.get('age_sec'),
                    'fresh': snap.get('fresh'),
                    'combined_usd_est': (snap.get('costs') or {}).get('combined_usd_est'),
                }
            except Exception as e:
                wd_bus = {'error': str(e)}
            http_stats = None
            try:
                import http_client as _hc
                http_stats = _hc.client_stats()
            except Exception:
                http_stats = None
            decision_status = None
            try:
                import decision_context as _dc_health
                decision_status = _dc_health.engine_status()
            except Exception as e:
                decision_status = {'error': str(e)}
            deadline_pools = {
                'pulseExtrasParent': _pulse_extras_pool.status(),
                'pulseOverview': _pulse_side_pool.status(),
                'pulseQuotes': _pulse_quote_pool.status(),
                'fundamental': _fundamental_pool.status(),
                'quote': _quote_pool.status(),
                'scan': _scan_pool.status(),
            }
            try:
                import pulse_extras as _pe_health
                deadline_pools.update(_pe_health.executor_status())
            except Exception:
                pass
            tip_branch = None
            st_ver = '5.0'
            try:
                _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                _tb = os.path.join(_root, 'TIP_BRANCH')
                if os.path.isfile(_tb):
                    with open(_tb, 'r', encoding='utf-8') as _tf:
                        tip_branch = (_tf.read() or '').strip() or None
                _vf = os.path.join(_root, 'VERSION')
                if os.path.isfile(_vf):
                    with open(_vf, 'r', encoding='utf-8') as _vfh:
                        for _ln in _vfh:
                            _v = _ln.strip()
                            if _v and not _v.startswith('#'):
                                st_ver = _v
                                break
            except Exception:
                pass
            _probe = pulse_layout_probe(_BASE)
            self._ok(json.dumps({
                'status': 'ok',
                'ux': 'tip',
                'tipUx': True,
                'version': st_ver,
                'runtimeCommit': RUNTIME_COMMIT,
                'tipBranch': tip_branch,
                'openUrl': f'http://{HOST}:{PORT}/#pulse',
                'bind': HOST,
                'port': PORT,
                'baseDir': _BASE,
                'pythonExe': sys.executable,
                'pythonBlocked': _is_blocked_python(),
                'pulseLayout': _probe,
                'workers': MAX_WORKERS,
                'cpu_count': os.cpu_count(),
                'cache_used': len(_cache),
                'cache_max': LRU_MAX,
                'cache_ttl_seconds': getattr(_cache, '_ttl', None),
                'etf_delta_path': d or 'not found',
                'etf_history_files': len(files),
                'etfHistory': etf_health,
                'sources': _src_snapshot(),
                'jobs': jobs,  # H4：回補／刷新進度
                'wavedeck': wd_bus,
                'httpClient': http_stats,  # 連線池／重試統計
                'decisionEngine': decision_status,
                'atomicStore': _atomic_store.status(),
                'deadlinePools': deadline_pools,
            }, ensure_ascii=False, default=str).encode())
        elif p == '/bridge/wavedeck/stream' or p.startswith('/bridge/wavedeck/stream?'):
            self._handle_wavedeck_sse()
        elif p == '/bridge/wavedeck' or p.startswith('/bridge/wavedeck?'):
            self._handle_wavedeck_bridge_get()
        elif p == '/api/cost-meter' or p.startswith('/api/cost-meter?'):
            self._handle_wavedeck_bridge_get()
        elif p == '/api/override-alpha' or p.startswith('/api/override-alpha?'):
            self._handle_override_alpha_get()
        elif p == '/api/llm-gate' or p.startswith('/api/llm-gate?'):
            self._handle_llm_gate_get()
        elif p == '/api/ai/postmarket-daily/latest' or p.startswith('/api/ai/postmarket-daily/latest?'):
            self._handle_ai_postmarket_latest()
        else:
            # 安全(v3.9 review):SimpleHTTPRequestHandler 預設會把工作目錄所有檔當靜態檔服務。
            # 阻擋敏感檔被下載:金鑰設定(alert_config 含 telegram token/gmail 密碼)、原始碼(.py)、
            # 批次檔(.bat)、使用者資料(chip/etf 歷史、backups)、log。本機工具只需服務 UI 資產。
            # Allow-list public UI files; never serve runtime data, code, logs,
            # Git metadata, or future credentials from the repository root.
            _pl = unquote(p.split('?', 1)[0]).replace('\\', '/').lstrip('/')
            _allowed_root = ('src/', 'assets/')
            _allowed_file = ('favicon.ico', 'manifest.json', 'robots.txt')
            if ('..' in _pl or not _pl or
                    not (_pl.startswith(_allowed_root) or _pl in _allowed_file)):
                self._err('forbidden', 403); return
            super().do_GET()

    @staticmethod
    def _bridge_cors_path(path):
        return path in {
            '/bridge/wavedeck', '/bridge/wavedeck/stream', '/api/cost-meter',
            '/api/override-alpha', '/api/override-alpha/review', '/api/llm-gate',
        }

    @staticmethod
    def _wavedeck_read_cors_path(path):
        # 沿用 WD 已使用的市場 API；只開放加權指數，保留路由的單次解碼契約。
        return path in {'/twindex', '/breadth'} or (
            path.startswith('/fundamental/') and unquote(path[13:]) == '^TWII')

    def _wavedeck_origin_ok(self, origin):
        if not self._bridge_cors_path(self.path.split('?')[0]):
            return False
        try:
            import wavedeck_bus as wdb
            return bool(wdb.is_wavedeck_origin(origin))
        except Exception:
            return False

    def _origin_ok(self):
        # CSRF 防護(v3.9 review):瀏覽器跨來源寫入會帶 Origin/Referer;非本站一律拒。
        # 同源 fetch 或非瀏覽器本機呼叫可能不帶 → 放行(本機單人工具)。
        # WaveDeck 反向繁線：允許 loopback WD 埠寫入 /bridge/wavedeck。
        o = self.headers.get('Origin') or self.headers.get('Referer') or ''
        if not o:
            return True
        if is_same_local_origin(o, PORT):
            return True
        return self._wavedeck_origin_ok(o)

    def _cors_origin(self):
        """橋接與唯讀市場查詢分開授權，不擴張 POST 的來源白名單。"""
        origin = self.headers.get('Origin') or ''
        if not origin:
            return None
        if self._wavedeck_origin_ok(origin):
            return origin
        if not self._wavedeck_read_cors_path(self.path.split('?', 1)[0]):
            return None
        method = getattr(self, 'command', '')
        if method == 'OPTIONS':
            method = self.headers.get('Access-Control-Request-Method', 'GET')
        if method != 'GET':
            return None
        import wavedeck_bus as wdb
        # 沿用既有 WD 埠清單；精確比對瀏覽器 Origin，不接受帳密、路徑或非 HTTP。
        allowed = {f'http://{host}:{port}'
                   for host in ('127.0.0.1', 'localhost') for port in wdb.WD_PORTS}
        return origin if origin in allowed else None

    def _method_not_allowed(self, allow):
        rejecting_body = self._rejected_body_present()
        if rejecting_body:
            close_rejected_body(self)
        body = json.dumps({'error': 'method not allowed', 'traceId': self._ensure_trace_id()}, ensure_ascii=False).encode('utf-8')
        self.send_response(405)
        self.send_header('Allow', allow)
        if rejecting_body:
            self.send_header('Connection', 'close')
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        self._ensure_trace_id()
        p = self.path.split('?')[0]
        if not self._origin_ok():
            self._err('forbidden (cross-origin)', 403); return
        if p == '/diagnostics/ui-route':
            try:
                body = read_json_body(self, max_bytes=4096)
            except BodyReadError as exc:
                self._err(str(exc), exc.status); return
            _ui_route_trace(body)
            self._ok(json.dumps({'ok': True}).encode())
        elif p in ('/daily-cache/refresh', '/daily-cache/cancel'):
            try:
                body = read_json_body(self, max_bytes=4096)
                import daily_cache_jobs
                result = daily_cache_jobs.cancel(body.get('jobId')) if p.endswith('/cancel') else daily_cache_jobs.submit(body)
                self._respond_daily_cache_result(result)
            except BodyReadError as exc:
                self._err(str(exc), exc.status)
            except ValueError as exc:
                self._err(str(exc), 400)
        elif p == '/ai-key':
            self._handle_ai_key_set()
        elif p == '/etf-catalog':
            self._handle_etf_catalog_post()
        elif p == '/etf-tracker/run':
            self._handle_tracker_run()
        elif p == '/screen3':
            self._handle_screen3()
        elif p == '/breakout-shadow':
            self._handle_breakout_freeze()
        elif p == '/portfolio':
            self._handle_portfolio()
        elif p in ('/updates', '/updates/retry'):
            self._handle_updates_post()
        elif p == '/pulse/refresh':
            self._handle_pulse_refresh()
        elif p == '/decision/context':
            self._handle_decision_context_post()
        elif p == '/stock-signals/watchlist':
            self._handle_stock_signals_watchlist_post()
        elif p == '/stock-signals/push-config':
            self._handle_stock_signals_push_config_post()
        elif p == '/stock-signals/research/refresh':
            self._handle_stock_research_refresh()
        elif p == '/stock-signals/pooled/refresh':
            self._handle_stock_signals_pooled_refresh()
        elif p == '/stock-signals/explain':
            self._handle_stock_signals_explain()
        elif p == '/research/overnight-intraday/refresh':
            self._handle_overnight_intraday_refresh()
        elif p == '/options/txo/refresh':
            self._handle_options_refresh()
        elif p == '/sync':
            self._handle_sync()
        elif p == '/chain-momentum':
            self._handle_chain_momentum()
        elif p == '/ai/local':
            self._handle_ai_local()
        elif p == '/ai/deep':
            self._handle_ai_deep()
        elif p == '/bridge/wavedeck':
            self._handle_wavedeck_bridge_post()
        elif p == '/api/override-alpha':
            self._handle_override_alpha_post()
        elif p == '/api/override-alpha/review':
            self._handle_override_alpha_review()
        elif p == '/api/llm-gate':
            self._handle_llm_gate_post()
        elif p == '/notify':
            self._handle_notify()
        elif p == '/universe/refresh':
            self._handle_universe_refresh()
        elif p == '/datasource/refresh':
            self._handle_datasource_refresh()
        elif p in ('/macro/backfill-mix', '/macro/track/backfill-mix'):
            self._handle_macro_backfill()
        elif p == '/macro/refresh' or p.startswith('/macro/refresh/'):
            # UI 一鍵更新追蹤圖（POST body 可帶 {id, dense, density, step, years}）
            try:
                body = read_json_body(self, max_bytes=16 * 1024)
            except BodyReadError as exc:
                self._err(str(exc), exc.status); return
            qs = parse_qs(urlparse(self.path).query)
            cid = (body.get('id') or (qs.get('id', [None])[0]) or 'ALL')
            if p.startswith('/macro/refresh/'):
                cid = p.split('/macro/refresh/', 1)[1].split('?')[0] or cid
            dense = body.get('dense', qs.get('dense', [True])[0])
            if isinstance(dense, str):
                dense = dense.lower() in ('1', 'true', 'yes')
            density = body.get('density') or (qs.get('density', [None])[0])
            step = body.get('step', qs.get('step', [None])[0])
            years = body.get('years', qs.get('years', [None])[0])
            try:
                step = int(step) if step not in (None, '') else None
            except Exception:
                step = None
            try:
                years = int(years) if years not in (None, '') else None
            except Exception:
                years = None
            try:
                import macro_track as mt
                data = mt.refresh_chart(
                    str(cid), dense=bool(dense), density=density, step=step, years=years,
                )
                _macro_cache_invalidate()
                self._ok(json.dumps(data, ensure_ascii=False).encode())
            except Exception as e:
                self._err('macro refresh failed: ' + str(e), 500)
        elif p == '/margin_ratio/backfill':
            self._handle_margin_ratio_backfill()
        elif p == '/margin_ratio/refresh':
            self._handle_margin_ratio_refresh()
        elif p == '/api/ai/postmarket-daily':
            self._handle_ai_postmarket_daily()
        elif p == '/api/ai/postmarket-daily/abort':
            self._handle_ai_postmarket_abort()
        elif p == '/etf-reason':
            self._handle_etf_reason()
        elif p == '/ai-note':
            self._handle_ai_note()
        elif p == '/alert/rules':
            self._alert_post_rules()
        elif p == '/alert/config':
            self._alert_post_config()
        elif p == '/alert/test':
            self._alert_test()
        elif p == '/etf-report/email':
            self._etf_report_email()
        elif p == '/watch/rules':
            self._watch_post_rules()
        elif p == '/watch/config':
            self._watch_post_config()
        elif p.startswith('/draw/'):
            self._handle_draw_post(p[len('/draw/'):])
        else:
            self._err('not found', 404)

    def do_OPTIONS(self):
        self._ensure_trace_id()
        origin = self._cors_origin()
        if not origin:
            self._err('forbidden (cross-origin)', 403)
            return
        declared_body = self._rejected_body_present()
        if declared_body:
            close_rejected_body(self)
        self.send_response(204)
        if declared_body:
            self.send_header('Connection', 'close')
        methods = ('GET, OPTIONS' if self._wavedeck_read_cors_path(self.path.split('?', 1)[0])
                   else 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Methods', methods)
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization, X-ST-Trace-ID, If-Match')
        self.end_headers()

    def _ensure_trace_id(self):
        existing = getattr(self, '_trace_id', None)
        if existing:
            return existing
        candidate = str(self.headers.get('X-ST-Trace-ID') or '').strip()
        if not candidate or len(candidate) > 64 or not all(
                ch.isalnum() or ch in '._:-' for ch in candidate):
            candidate = uuid.uuid4().hex[:20]
        self._trace_id = candidate
        return candidate

    def end_headers(self):
        # HTML／JS 開發期禁止快取，避免 shell/pulse 修好後仍載到舊殼層
        p = getattr(self, 'path', '') or ''
        path_only = p.split('?', 1)[0]
        if path_only.endswith(('.html', '.js', '.css')):
            self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
            self.send_header('Pragma', 'no-cache')
            self.send_header('Expires', '0')
        if _is_archify_document_path(path_only):
            # Archify deliverables are static, standalone explanations.  Keep
            # their inline viewer/export code, but prohibit runtime APIs,
            # framing, forms and network connections.  In particular, this
            # blocks the optional Google-font links while served by ST.
            self.send_header('Content-Security-Policy', ARCHIFY_DOCUMENT_CSP)
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Frame-Options', 'DENY')
            self.send_header('Referrer-Policy', 'no-referrer')
        origin = self._cors_origin()
        if origin:
            self.send_header('Access-Control-Allow-Origin', origin)
            self.send_header('Vary', 'Origin')
        self.send_header('X-ST-Trace-ID', self._ensure_trace_id())
        self.send_header('Access-Control-Expose-Headers', 'X-ST-Trace-ID, ETag')
        super().end_headers()

    def _ok(self, body, ct='application/json', status=200, headers=None):
        if isinstance(body, str):
            body = body.encode('utf-8')
        self.send_response(status)
        if ct.startswith('application/json'):
            ct = ct + '; charset=utf-8'
            self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Type', ct)
        self.send_header('Content-Length', str(len(body)))
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _err(self, msg, code=404):
        rejecting_body = self._rejected_body_present()
        if rejecting_body:
            close_rejected_body(self)
        body = json.dumps({'error': msg, 'traceId': self._ensure_trace_id()}, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        if rejecting_body:
            self.send_header('Connection', 'close')
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _rejected_body_present(self):
        # GET 也可能宣告本文；拒絕時不能讓其殘留在 HTTP/1.1 parser。
        lengths = self.headers.get_all('Content-Length')
        return (getattr(self, 'command', '') in ('POST', 'PUT', 'PATCH', 'DELETE')
                or bool(self.headers.get('Transfer-Encoding'))
                or bool(lengths and (len(lengths) != 1 or lengths[0] != '0')))

    def _handle_wavedeck_bridge_get(self):
        """WD 回報／共享成本計數器（GET /bridge/wavedeck 或 /api/cost-meter）。"""
        try:
            import wavedeck_bus as wdb
            self._ok(json.dumps(wdb.snapshot(), ensure_ascii=False).encode())
        except Exception as e:
            self._err('wavedeck bus: ' + str(e), 500)

    def _handle_wavedeck_sse(self):
        """ST → Browser SSE：FULL_SYNC 後推播 POSITION_STATE_CHANGE（取代輪詢）。"""
        import queue as _queue
        try:
            import wavedeck_bus as wdb
        except Exception as e:
            self._err('wavedeck bus: ' + str(e), 500)
            return
        q = wdb.subscribe()
        try:
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream; charset=utf-8')
            self.send_header('Cache-Control', 'no-cache, no-transform')
            self.send_header('Connection', 'keep-alive')
            self.send_header('X-Accel-Buffering', 'no')
            self.end_headers()

            def _write_event(evt: dict) -> None:
                et = str(evt.get('event_type') or 'message')
                payload = json.dumps(evt, ensure_ascii=False, default=str)
                chunk = ('event: %s\ndata: %s\n\n' % (et, payload)).encode('utf-8')
                self.wfile.write(chunk)
                self.wfile.flush()

            # Reconnect handshake: full chip snapshot
            _write_event(wdb.full_sync_event())
            while True:
                try:
                    evt = q.get(timeout=15.0)
                except _queue.Empty:
                    # keep-alive comment (EventSource auto-reconnect on drop)
                    try:
                        self.wfile.write(b': ping\n\n')
                        self.wfile.flush()
                    except (BrokenPipeError, ConnectionResetError, OSError):
                        break
                    continue
                if not isinstance(evt, dict):
                    continue
                try:
                    _write_event(evt)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    break
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        except Exception as e:
            try:
                sys.stderr.write('[st] wavedeck sse: %s\n' % e)
            except Exception:
                pass
        finally:
            try:
                wdb.unsubscribe(q)
            except Exception:
                pass

    def _handle_wavedeck_bridge_post(self):
        """WaveDeck → ST 反向繁線：收 FSM／部位／成本。"""
        try:
            body = read_json_body(self, max_bytes=256 * 1024)
        except BodyReadError as exc:
            self._err(str(exc), exc.status); return
        try:
            import wavedeck_bus as wdb
            snap = wdb.accept_report(body if isinstance(body, dict) else {})
            self._ok(json.dumps(snap, ensure_ascii=False).encode())
        except Exception as e:
            self._err('wavedeck bus: ' + str(e), 500)

    def _handle_override_alpha_get(self):
        try:
            import override_alpha as oa
            qs = parse_qs(urlparse(self.path).query)
            lim = int((qs.get('limit') or ['40'])[0])
            self._ok(json.dumps({'ok': True, 'items': oa.recent(lim)}, ensure_ascii=False).encode())
        except Exception as e:
            self._err('override-alpha: ' + str(e), 500)

    def _handle_override_alpha_post(self):
        try:
            body = read_json_body(self, max_bytes=64 * 1024)
        except BodyReadError as exc:
            self._err(str(exc), exc.status); return
        try:
            import override_alpha as oa
            self._ok(json.dumps(oa.log_event(body if isinstance(body, dict) else {}), ensure_ascii=False).encode())
        except Exception as e:
            self._err('override-alpha: ' + str(e), 500)

    def _handle_override_alpha_review(self):
        """盤後：用本機 LLM 回顧覆寫 log（低優先；WD 忙碌則 defer）。"""
        try:
            import override_alpha as oa
            import llm_gate as lg
            if lg.wd_busy():
                self._err('WD 推論優先中，請稍後再跑覆寫回顧', 503)
                return
            if not lg.wait_or_defer('st', wait_sec=1.0, ttl_sec=120):
                self._err('LLM gate busy', 503)
                return
            try:
                ctx = oa.summary_for_review(30)
                import ai_local as al
                prompt = (
                    '你是台股宏觀風控研究員。根據「ST Override Alpha Log」評估：'
                    '1) 降載／保守覆寫是否及時 2) 是否有過度降載 3) 建議調整的體質／外溢閾值。'
                    '只根據提供的 log，勿編造。結尾加「⚠ 非投資建議」。'
                )
                out = al.chat(prompt, context=ctx)
                self._ok(json.dumps({'ok': True, 'review': out, 'log_preview': ctx[:1500]}, ensure_ascii=False).encode())
            finally:
                lg.release('st')
        except Exception as e:
            self._err('override-alpha review: ' + str(e), 500)

    def _handle_llm_gate_get(self):
        try:
            import llm_gate as lg
            self._ok(json.dumps(lg.status(), ensure_ascii=False).encode())
        except Exception as e:
            self._err('llm-gate: ' + str(e), 500)

    def _handle_llm_gate_post(self):
        try:
            body = read_json_body(self, max_bytes=16 * 1024)
        except BodyReadError as exc:
            self._err(str(exc), exc.status); return
        try:
            import llm_gate as lg
            op = str(body.get('op') or 'status')
            owner = str(body.get('owner') or 'st')
            if op == 'acquire':
                ok = lg.acquire(owner, float(body.get('ttl_sec') or 90))
                self._ok(json.dumps({'ok': ok, **lg.status()}, ensure_ascii=False).encode())
            elif op == 'release':
                lg.release(owner)
                self._ok(json.dumps(lg.status(), ensure_ascii=False).encode())
            else:
                self._ok(json.dumps(lg.status(), ensure_ascii=False).encode())
        except Exception as e:
            self._err('llm-gate: ' + str(e), 500)

    def _handle_single(self, sym: str) -> None:
        """處理單一標的歷史 K 線查詢，驗證代號、range 與 interval 白名單。"""
        clean_sym = normalize_symbol(sym)
        if not clean_sym:
            self._err('bad symbol', 400)
            return
        qs = parse_qs(urlparse(self.path).query)
        try:
            rng = validate_range(qs.get('range', [None])[0])
            interval = validate_interval(qs.get('interval', [None])[0])
        except ValueError as exc:
            self._err(str(exc), 400)
            return
        _, data, _ = fetch_one(clean_sym, rng, interval)
        if data:
            self._ok(data)
        else:
            self._err('fetch failed', 502)

    def _handle_batch(self) -> None:
        """處理多標的批次歷史 K 線查詢，驗證所有代號、range 與 interval 白名單。"""
        qs = parse_qs(urlparse(self.path).query)
        raw_syms = [s.strip() for s in qs.get('syms', [''])[0].split(',') if s.strip()]
        try:
            rng = validate_range(qs.get('range', [None])[0])
            interval = validate_interval(qs.get('interval', [None])[0])
        except ValueError as exc:
            self._err(str(exc), 400)
            return
        # nocache=1 → bypass LRU. Used by wl_live_v3.js so watchlist polling
        # always gets fresh Yahoo data (LRUCache has no TTL).
        nocache = qs.get('nocache', ['0'])[0] == '1'
        if not raw_syms:
            self._ok(b'{}')
            return
        syms: list[str] = []
        for raw_s in raw_syms:
            norm_s = normalize_symbol(raw_s)
            if not norm_s:
                self._err(f'bad symbol: {raw_s[:32]}', 400)
                return
            syms.append(norm_s)
        results = {}
        futures = {}
        for s in syms:
            fut = _pool.submit(fetch_one, s, rng, interval, nocache)
            if fut is not None:
                futures[fut] = s
        for fut in as_completed(futures):
            req_sym = futures[fut]
            _ret_sym, data, _ = fut.result()
            if data:
                try:
                    # 以請求代號為 key（覆寫路徑可能回傳 canonical id）
                    results[req_sym] = json.loads(data)
                except Exception:
                    pass
        self._ok(json.dumps(results).encode())

    def _handle_twquote(self, code=None):
        """台股個股『即時』報價 (v3.9) — TWSE MIS getStockInfo,真即時。
           解 Yahoo 免費台股分K 延遲~20min 的問題:盤中即時看盤用此源更新最新K棒。
           ?code=2330。volume 保持累計張數；volumeShares 為跨來源權威累計股數。"""
        from datetime import datetime, timezone, timedelta
        qs = parse_qs(urlparse(self.path).query)
        quote_alias = code is not None
        code = (code or qs.get('code', [''])[0] or '').strip().upper().removesuffix('.TWO').removesuffix('.TW')
        if not _re.fullmatch(r'\d{4,6}[A-Z]?', code):
            self._ok(b'{"ok":false}'); return

        def fnum(v):
            if v in (None, '', '-'):
                return None
            try:
                number = float(str(v).replace(',', ''))
                return number if math.isfinite(number) and number > 0 else None
            except (TypeError, ValueError, OverflowError):
                return None
        out = _twse_mis_stock_quotes([code]).get(code) or {'ok': False, 'code': code}
        mis_volume = {k: v for k, v in out.items() if k.startswith('volume')} if out.get('volumeShares') is not None else None
        # 官方無可用成交才使用 Yahoo；保留原成交時間及過期狀態。
        if not out.get('ok'):
            for candidate in (code + '.TW', code + '.TWO'):
                try:
                    _, raw, _ = fetch_one(candidate, '1d', '1d', True)
                    if not raw:
                        continue
                    result = ((json.loads(raw).get('chart') or {}).get('result') or [])
                    if not result:
                        continue
                    r0 = result[0]
                    meta = r0.get('meta') or {}
                    quote = ((r0.get('indicators') or {}).get('quote') or [{}])[0]
                    closes = quote.get('close') or []
                    price = fnum(meta.get('regularMarketPrice'))
                    if price is None:
                        continue  # 不以未對齊日期的日線收盤冒充最新成交
                    prev = fnum(_yf_prevclose(meta))
                    if price is None or prev is None:
                        continue
                    yahoo_ts_ms = (int(meta.get('regularMarketTime')) * 1000
                                   if meta.get('regularMarketTime') else None)
                    yahoo_volume = cumulative_volume_contract(
                        meta.get('regularMarketVolume'), source_unit='share',
                        source='yahoo-v8-chart', timestamp_ms=yahoo_ts_ms)
                    out = {
                        'ok': True, 'code': code,
                        'name': meta.get('shortName') or meta.get('longName') or code,
                        'price': price, 'prevClose': prev,
                        'open': fnum(meta.get('regularMarketOpen')),
                        'high': fnum(meta.get('regularMarketDayHigh')),
                        'low': fnum(meta.get('regularMarketDayLow')),
                        'time': (datetime.fromtimestamp(yahoo_ts_ms / 1000, timezone(timedelta(hours=8))).strftime('%H:%M:%S')
                                 if yahoo_ts_ms else None),
                        'timestampMs': yahoo_ts_ms,
                        'source': 'yahoo-v8-chart · MIS備援',
                        'priceRealtime': False,
                        **quote_observation(yahoo_ts_ms),
                    }
                    out.update(mis_volume or yahoo_volume)
                    break
                except Exception as e:
                    out['fallbackError'] = str(e)
        out = guard_tw_quote(out)
        if quote_alias:
            out['symbol'] = code
            out['volume'] = out.get('volumeShares')
            out['volumeUnit'] = 'share'
            out['change'] = out['price'] - out['prevClose'] if out.get('price') and out.get('prevClose') else None
        self._ok(json.dumps(out, ensure_ascii=False).encode())

    def _handle_twquote_batch(self):
        """台股批次『即時』報價 (v3.9) — TWSE MIS 一次查多檔(自選股即時化用)。
           ?codes=2330,00631L,...。回 {code:{price,prevClose,changePct}}。
           每檔同送 tse_ 與 otc_ 兩 ex_ch(MIS 只回存在的);分塊避免過長。"""
        qs = parse_qs(urlparse(self.path).query)
        codes = [c.strip().upper().removesuffix('.TWO').removesuffix('.TW')
                 for c in (qs.get('codes', [''])[0]).split(',') if c.strip()]
        if not codes:
            self._ok(b'{}'); return

        out = _twse_mis_stock_quotes(codes)
        self._ok(json.dumps(out, ensure_ascii=False).encode())





    def _handle_search(self):
        """台股名稱/代號搜尋 (v3.9) — 像 Yahoo 股市打公司名找股票。
           q 可為中文名(子字串)或代號(前綴)。回 {results:[{t,name,m}]}。
           資料源:_get_tw_names()(TWSE+櫃買+opendata,每日快取)。"""
        qs = parse_qs(urlparse(self.path).query)
        q = (qs.get('q', [''])[0] or '').strip()
        if not q:
            self._ok(b'{"results":[]}'); return
        if q.upper() in ('__MARGIN_RATIO__', '融資維持率', '大盤融資維持率'):
            self._ok(json.dumps({'results': [{'t': '__MARGIN_RATIO__', 'name': '大盤融資維持率', 'm': 'TW'}]}, ensure_ascii=False).encode())
            return
        # 籌碼集中度：集中2330 / holders:2330 / __HOLDERS_2330__
        import re as _re
        _hm = _re.match(r'^(?:集中|holders[:/]?|__HOLDERS_)(\d{4,6})(?:__)?$', q, _re.I)
        if _hm:
            code = _hm.group(1)
            tid = f'__HOLDERS_{code}__'
            self._ok(json.dumps({'results': [{'t': tid, 'name': f'{code} 籌碼集中度', 'm': 'TW'}]}, ensure_ascii=False).encode())
            return
        _macro_q = {
            '__TW_RATES__': ('台灣指標利率', 'TW'),
            '台利率': ('台灣指標利率', 'TW'),
            '重貼現率': ('台灣指標利率', 'TW'),
            '__TW_MARGIN_MIX__': ('上櫃／上市融資張數比年增', 'TW'),
            '融資比': ('上櫃／上市融資張數比年增', 'TW'),
            '__TW_MARGIN_CYCLE__': ('融資週期（槓桿臨界）', 'TW'),
            '融資週期': ('融資週期（槓桿臨界）', 'TW'),
            '槓桿臨界': ('融資週期（槓桿臨界）', 'TW'),
            '__US_RATES_CREDIT__': ('美國利率 vs 公司債 ETF 代理', 'US'),
            '美利率債': ('美國利率 vs 公司債 ETF 代理', 'US'),
            '__US_CPI_FIN__': ('美國CPI＆基準利率 vs 金融股', 'US'),
            'CPI金融': ('美國CPI＆基準利率 vs 金融股', 'US'),
        }
        if q.upper() in _macro_q or q in _macro_q:
            key = q.upper() if q.upper() in _macro_q else q
            # map alias to canonical id
            _alias_to_id = {
                '台利率': '__TW_RATES__', '重貼現率': '__TW_RATES__',
                '融資比': '__TW_MARGIN_MIX__',
                '融資週期': '__TW_MARGIN_CYCLE__', '槓桿臨界': '__TW_MARGIN_CYCLE__',
                '美利率債': '__US_RATES_CREDIT__', 'CPI金融': '__US_CPI_FIN__',
            }
            tid = key if key.startswith('__') else _alias_to_id.get(q, key)
            name, mkt = _macro_q.get(key) or _macro_q.get(q) or (tid, 'TW')
            if not tid.startswith('__'):
                tid = _alias_to_id.get(q, tid)
            self._ok(json.dumps({'results': [{'t': tid, 'name': name, 'm': mkt}]}, ensure_ascii=False).encode())
            return
        try:
            names = _get_tw_names()           # {code: name}
        except Exception:
            names = {}
        ql = q.lower()
        scored = []
        for code, name in names.items():
            if code == q:
                rank = 0                      # 代號完全相符
            elif code.startswith(q):
                rank = 1                      # 代號前綴
            elif name.startswith(q):
                rank = 2                      # 名稱開頭
            elif q in name:
                rank = 3                      # 名稱含
            elif ql in code.lower():
                rank = 4
            else:
                continue
            scored.append((rank, len(name), code, name))
        scored.sort(key=lambda x: (x[0], x[1], x[2]))
        out = [{'t': c, 'name': n, 'm': 'TW'} for _, _, c, n in scored[:25]]
        self._ok(json.dumps({'results': out}, ensure_ascii=False).encode())

    def _handle_quote_batch(self):
        """批次輕量報價 (v3.9) — 給自選股列用，取代 wl_live 的 5d batch。
           每檔用 range=1d(meta.chartPreviousClose=真昨收，避開 5d 日線 null 缺口
           導致抓到更舊一根當昨收的亂跳問題)。.TW 抓不到回退 .TWO。並發。
           回 {sym:{price, prevClose, changePct}}。"""
        qs = parse_qs(urlparse(self.path).query)
        syms = list(dict.fromkeys(s.strip().upper() for s in qs.get('syms', [''])[0].split(',') if s.strip()))[:100]
        if not syms:
            self._ok(b'{}'); return
        tw_codes = [s.rsplit('.', 1)[0] for s in syms if s.endswith(('.TW', '.TWO'))]
        official = _twse_mis_stock_quotes(tw_codes) if tw_codes else {}
        def one(sym):
            if sym.endswith(('.TW', '.TWO')):
                found = official.get(sym.rsplit('.', 1)[0])
                if found and found.get('ok'):
                    return sym, found
            ov = _trusted_quote_override(sym)   # ^TWOII 等 → 改走 TWSE MIS
            if ov:
                return sym, ov
            cands = [sym]
            if sym.endswith('.TW') and not sym.endswith('.TWO'):
                cands.append(sym[:-3] + '.TWO')
            elif sym.endswith('.TWO'):
                cands.append(sym[:-4] + '.TW')
            for cand in cands:
                try:
                    _, data, _ = fetch_one(cand, '1d', '1d', True)
                    if not data:
                        continue
                    res = (json.loads(data).get('chart') or {}).get('result') or []
                    if not res:
                        continue
                    m = res[0].get('meta') or {}
                    cur = m.get('regularMarketPrice')
                    if cur is None:
                        continue  # 缺成交價時不以未對齊的日線代替
                    official_prev = _trusted_prev_close(sym)
                    prev = official_prev or _yf_prevclose(m)
                    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0 for v in (cur, prev)):
                        continue
                    result = {'ok': True, 'price': cur, 'prevClose': prev, 'changePct': (cur - prev) / prev * 100,
                              'source': 'yahoo-v8-chart+twse-mis-prev' if official_prev else 'yahoo-v8-chart', 'priceRealtime': False,
                              **quote_observation(float(m.get('regularMarketTime') or 0) * 1000)}
                    # 台股盤中日期防線不能套用到不同交易時區的美股。
                    return sym, guard_tw_quote(result) if sym.endswith(('.TW', '.TWO')) else {**result, 'stale': False}
                except Exception as exc:
                    log_once('quote-batch', f'{cand} failed, trying the next candidate:', exc=exc)
                    continue
            return sym, None
        out = {}
        futs = {}
        for s in syms:
            fut = _pool.submit(one, s)
            if fut is not None:
                futs[fut] = s
        for f in as_completed(futs):
            try:
                k, v = f.result()
                if v: out[k] = v
            except Exception as exc:
                log_once('quote-batch-worker', 'worker raised:', exc=exc)
        self._ok(json.dumps(out, ensure_ascii=False).encode())

    def _handle_quote(self, sym):
        """Lightweight near-real-time quote.
        Yahoo's v7 /finance/quote (which had bid/ask) is gated behind crumb cookie auth
        since 2024 — unauthenticated requests get 401. We use v8 /finance/chart with
        range=1d&interval=1m and extract price/high/low/vol from meta + last bar.
        bid/ask are not available free; would need broker API.
        """
        # 路由層（do_GET）已解碼一次並通過 _safe_sym；此處不可再解碼，
        # 否則 %252F 之類的雙重編碼會在白名單之後變成 / 或 ?。
        if '%' in sym or '/' in sym or '?' in sym:
            self._err('bad symbol', 400); return
        if _re.fullmatch(r'\d{4,6}[A-Z]?(?:\.TW|\.TWO)?', sym.upper()):
            self._handle_twquote(sym)
            return
        ov = _trusted_quote_override(sym)   # ^TWOII 等 Yahoo 壞標的 → TWSE MIS
        if ov:
            self._ok(json.dumps({
                'symbol': sym, 'price': ov['price'], 'prevClose': ov['prevClose'],
                'change': (ov['price'] - ov['prevClose']) if ov['prevClose'] else None,
                'changePct': ov['changePct'], 'source': ov['source'],
                'open': ov.get('open'), 'high': ov.get('high'), 'low': ov.get('low'),
                'serverTime': int(time.time()), 'suspect': False,
            }, ensure_ascii=False).encode('utf-8'))
            return
        candidates = []
        if sym.endswith('.TW') and not sym.endswith('.TWO'):
            candidates = [sym, sym[:-3]+'.TWO']
        elif sym.endswith('.TWO'):
            candidates = [sym, sym[:-4]+'.TW']
        else:
            candidates = [sym]
        for candidate in candidates:
            for base in ('query1', 'query2'):
                url = f'https://{base}.finance.yahoo.com/v8/finance/chart/{candidate}?interval=1m&range=1d&includePrePost=true'
                try:
                    req = urllib.request.Request(url, headers=YF_HEADERS)
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        raw = resp.read()
                    parsed = json.loads(raw)
                    res = parsed.get('chart', {}).get('result')
                    if not res: continue
                    r0 = res[0]
                    meta = r0.get('meta', {})
                    # Extract last available 1m bar values
                    quotes = (r0.get('indicators', {}).get('quote') or [{}])[0]
                    ts = r0.get('timestamp') or []
                    # find last non-null close
                    closes = quotes.get('close') or []
                    highs  = quotes.get('high')  or []
                    lows   = quotes.get('low')   or []
                    vols   = quotes.get('volume') or []
                    last_idx = None
                    for i in range(len(closes) - 1, -1, -1):
                        if closes[i] is not None:
                            last_idx = i
                            break
                    last_close = closes[last_idx] if last_idx is not None else meta.get('regularMarketPrice')
                    # day high/low from meta (more reliable) or compute from intraday
                    day_high = meta.get('regularMarketDayHigh')
                    day_low  = meta.get('regularMarketDayLow')
                    if day_high is None and highs:
                        day_high = max([h for h in highs if h is not None] or [None])
                    if day_low is None and lows:
                        day_low = min([l for l in lows if l is not None] or [None])
                    official_prev = _trusted_prev_close(sym)
                    prev_close = official_prev or _yf_prevclose(meta)
                    change = (last_close - prev_close) if (last_close is not None and prev_close) else None
                    change_pct = (change / prev_close * 100) if (change is not None and prev_close) else None
                    # cumulative volume from meta or sum of intraday
                    day_vol = meta.get('regularMarketVolume')
                    if day_vol is None and vols:
                        day_vol = sum(v for v in vols if v is not None)
                    out = {
                        'symbol':       meta.get('symbol', sym),
                        'price':        last_close,
                        'change':       change,
                        'changePct':    change_pct,
                        'open':         meta.get('regularMarketOpen'),
                        'high':         day_high,
                        'low':          day_low,
                        'prevClose':    prev_close,
                        'volume':       day_vol,
                        'bid':          None,                 # Yahoo v7 closed; needs broker API
                        'ask':          None,
                        'bidSize':      None,
                        'askSize':      None,
                        'marketState':  meta.get('marketState'),  # PRE/REGULAR/POST/POSTPOST/CLOSED
                        # v3.8: 盤後/盤前延伸交易 (主要美股；台股個股無真實盤後波動)
                        'postMarketPrice':     meta.get('postMarketPrice'),
                        'postMarketChangePct': meta.get('postMarketChangePercent'),
                        'preMarketPrice':      meta.get('preMarketPrice'),
                        'preMarketChangePct':  meta.get('preMarketChangePercent'),
                        'currency':     meta.get('currency'),
                        'serverTime':   int(time.time()),
                        'lastBarTime':  ts[last_idx] if last_idx is not None else None,
                        'source':       'yahoo-v8-chart+twse-mis-prev' if official_prev else 'yahoo-v8-chart',
                    }
                    _susp, _why = _anom_quote(last_close, prev_close, change_pct, _anom_quote_kind(sym))
                    out['suspect'] = _susp
                    if _susp:
                        out['suspectReason'] = _why
                    self._ok(json.dumps(out, ensure_ascii=False).encode('utf-8'))
                    return
                except urllib.error.HTTPError as e:
                    if e.code == 404: break
                    continue
                except Exception as e:
                    print(f'[quote] {candidate} via {base} error: {e}')
                    continue
        self._err('quote fetch failed for ' + sym, 502)






    def _handle_keystats(self, sym):
        trace_qs = parse_qs(urlparse(self.path).query)
        trace_id = str(
            self.headers.get('X-ST-Trace-ID')
            or (trace_qs.get('traceId') or [None])[0]
            or ('ks-' + str(int(time.time() * 1000)))
        )[:80]
        trace_started = time.perf_counter()
        _keystats_trace('request_received', correlationId=trace_id, symbol=sym)
        raw_sym = (sym or '').strip()
        base_sym = raw_sym.replace('.TWO', '').replace('.TW', '')
        if base_sym == '__MARGIN_RATIO__' or raw_sym.startswith('__MARGIN_RATIO__'):
            try:
                import margin_ratio as mr
                m = mr.meta_summary()
                res = {
                    'shortName': m.get('name') or '大盤融資維持率',
                    'longName': m.get('longName') or '大盤融資維持率 (Margin Maintenance Ratio)',
                    'currency': 'TWD',
                    'regularMarketPrice': m.get('current'),
                    'regularMarketPreviousClose': m.get('previous'),
                    'fiftyTwoWeekHigh': m.get('max'),
                    'fiftyTwoWeekLow': m.get('min'),
                    'marketCap': None,
                    'marginMeta': {
                        'count': m.get('count'),
                        'firstDate': m.get('firstDate'),
                        'lastDate': m.get('lastDate'),
                        'avg': m.get('avg'),
                        'delta': m.get('delta'),
                        'deltaPct': m.get('deltaPct'),
                        'riskZone': m.get('riskZone'),
                        'riskZones': m.get('riskZones'),
                        'formula': m.get('formula'),
                        'source': m.get('source'),
                        'reference': m.get('reference'),
                    },
                }
                self._ok(json.dumps(res, ensure_ascii=False).encode('utf-8'))
            except Exception as e:
                self._err('margin keystats failed: ' + str(e), 500)
            return
        # 台股大盤指數：回「市場摘要」而非個股本益比（Yahoo ^TWII.TW 會 404）
        if _is_tw_index_sym(base_sym) or _is_tw_market_fund_sym(base_sym):
            try:
                fund = _build_tw_market_fundamental(base_sym)
                pillars = fund.get('pillars') or {}
                import margin_ratio as mr
                m = mr.meta_summary() or {}
                res = {
                    'shortName': '加權指數' if 'TWII' in base_sym.upper() and 'TWO' not in base_sym.upper()
                                 else ('櫃買指數' if 'TWOII' in base_sym.upper() else '大盤'),
                    'currency': 'TWD',
                    'marketCap': None,
                    'trailingPE': pillars.get('medianPE'),
                    'priceToBook': None,
                    'dividendYield': None,
                    'eps': None,
                    'kind': 'market',
                    'marketMeta': {
                        'score': fund.get('score'),
                        'title': fund.get('title') or '大盤體質',
                        'rows': fund.get('marketRows') or [],
                        'pillars': pillars,
                        'marginRatio': m.get('current'),
                        'riskZone': (m.get('riskZone') or {}).get('label') if isinstance(m.get('riskZone'), dict) else m.get('riskZone'),
                    },
                    '_source': fund.get('_source') or 'TWSE marketflow + margin + universe PE',
                }
                self._ok(json.dumps(res, ensure_ascii=False).encode('utf-8'))
            except Exception as e:
                self._err('market keystats failed: ' + str(e), 500)
            return
        # 美／日主要指數：和基本面面板共用同一市場體質代理模型。
        try:
            import international_fundamental as _intl_ks
            intl_definition = _intl_ks.index_definition(base_sym)
        except Exception:
            intl_definition = None
        if intl_definition:
            try:
                fund = self._build_international_market_fundamental(base_sym)
                pillars = (fund or {}).get('pillars') or {}
                res = {
                    'shortName': (fund or {}).get('title') or base_sym,
                    'currency': 'JPY' if intl_definition.get('market') == 'JP' else 'USD',
                    'marketCap': None,
                    'trailingPE': None,
                    'priceToBook': None,
                    'dividendYield': None,
                    'eps': None,
                    'kind': 'market',
                    'marketMeta': {
                        'score': (fund or {}).get('score'),
                        'title': (fund or {}).get('title'),
                        'rows': (fund or {}).get('marketRows') or [],
                        'pillars': pillars,
                        'confidence': (fund or {}).get('confidence'),
                        'model': (fund or {}).get('model'),
                        'note': (fund or {}).get('_note'),
                    },
                    '_source': (fund or {}).get('_source'),
                }
                self._ok(json.dumps(res, ensure_ascii=False).encode('utf-8'))
            except Exception as e:
                self._err('international market keystats failed: ' + str(e), 502)
            return

        # 其他指數／合成序列：明確空估值（避免 ^GSPC.TW / __US_*.TW）
        if _is_index_sym(base_sym) or _is_macro_sym(base_sym):
            res = {
                'shortName': base_sym,
                'marketCap': None, 'trailingPE': None, 'priceToBook': None,
                'dividendYield': None, 'eps': None,
                'kind': 'index' if _is_index_sym(base_sym) else 'macro',
                '_note': '指數／總經序列無個股估值欄位',
                '_source': 'n/a',
            }
            self._ok(json.dumps(res, ensure_ascii=False).encode('utf-8'))
            return
        """Fetch market cap / P/E / EPS / PEG / growth.
        v3.5 strategy (because Yahoo v10 quoteSummary now requires crumb auth):
          1) yfinance.Ticker(sym).info  — handles cookie/crumb internally (PRIMARY)
          2) Yahoo v10 quoteSummary direct (fallback, may fail without crumb)
          3) Yahoo Finance HTML scrape  (last resort)
        For TW (.TW) symbols that miss, retry with .TWO (OTC / 興櫃).
        Cache 1 hour per symbol.
        """
        key = f'keystats:{sym}:{int(time.time() // 3600)}'
        c = _cache.get(key)
        if c is not None:
            _keystats_trace('cache_hit', correlationId=trace_id, symbol=sym, cache=True,
                            elapsedMs=round((time.perf_counter() - trace_started) * 1000))
            self._ok(c); return

        def _merge(dst, src, keys, tag=None):
            for k in keys:
                if dst.get(k) is None and src.get(k) is not None:
                    dst[k] = src[k]
            if tag and (src.get('trailingPE') is not None or src.get('marketCap') is not None
                        or src.get('regularMarketPrice') is not None):
                dst['_source'] = (dst.get('_source', '') + '+' + tag).strip('+')

        def _apply_bwibbu(res_out, clean):
            """台股官方估值 — 優先於 Yahoo cascade（ETF／上櫃也適用）。"""
            if not clean or not clean[0].isdigit():
                return
            if not (res_out.get('trailingPE') is None or res_out.get('priceToBook') is None
                    or res_out.get('dividendYield') is None):
                return
            row = _openapi_lookup(['exchangeReport/BWIBBU_ALL', 'BWIBBU_ALL'], clean)
            src = 'TWSE BWIBBU'
            if not row:
                row = _openapi_lookup(['tpex:tpex_mainboard_peratio_analysis'], clean)
                src = 'TPEx peratio'
            if not row:
                return
            pe = (_pick_num(row, ['本益比']) or _pick_num(row, ['PEratio'])
                  or _pick_num(row, ['PriceEarningRatio']))
            pb = (_pick_num(row, ['股價淨值比']) or _pick_num(row, ['PBratio'])
                  or _pick_num(row, ['PriceBookRatio']))
            yld = _pick_num(row, ['殖利率']) or _pick_num(row, ['Yield'])
            if res_out.get('trailingPE') is None and pe is not None:
                res_out['trailingPE'] = pe
            if res_out.get('priceToBook') is None and pb is not None:
                res_out['priceToBook'] = pb
            if res_out.get('dividendYield') is None and yld is not None:
                res_out['dividendYield'] = yld
            if not res_out.get('shortName'):
                res_out['shortName'] = row.get('Name') or row.get('證券名稱')
            res_out['currency'] = res_out.get('currency') or 'TWD'
            res_out['_source'] = (res_out.get('_source', '') + '+' + src).strip('+')
            if res_out.get('eps') is None and pe and res_out.get('regularMarketPrice'):
                try:
                    res_out['eps'] = round(float(res_out['regularMarketPrice']) / float(pe), 2)
                except Exception:
                    pass

        def _fetch_all(s, allow_yahoo_heavy=True):
            """allow_yahoo_heavy=False：跳過 v10/html（已知死號或 ETF 已有官方估值）。"""
            clean = s.replace('.TWO', '').replace('.TW', '').strip().upper()
            is_tw = s.endswith('.TW') or s.endswith('.TWO') or (clean[:1].isdigit() and len(clean) <= 6)
            res_out = {'symbol': s, '_source': ''}

            # 台股：官方估值先填，減少 Yahoo 401/404 cascade
            if is_tw:
                _apply_bwibbu(res_out, clean)

            if _yf_is_dead(s):
                # 死號：只補 chart 價／名（若也死則跳過）
                allow_yahoo_heavy = False

            if allow_yahoo_heavy and not _yf_is_dead(s):
                yf = self._fetch_keystats_yfinance(s)
                _merge(res_out, yf,
                       ('trailingPE','forwardPE','eps','forwardEps','pegRatio','marketCap',
                        'priceToBook','dividendYield','shortName','longName','currency',
                        'earningsQuarterlyGrowth','revenueGrowth','earningsGrowth',
                        'regularMarketPrice','grossMargin','opMargin','netMargin','roe',
                        'sharesOutstanding'),
                       tag=(yf.get('_source') or 'yfinance') if not yf.get('_error') else None)
                if yf.get('_error') and 'empty' in str(yf.get('_error')):
                    _yf_mark_dead(s, ttl=1800)

            need_more = (res_out.get('trailingPE') is None or res_out.get('marketCap') is None
                         or res_out.get('eps') is None or res_out.get('priceToBook') is None)
            # 槓桿／反向 ETF 通常無 PE：有價+名即可，不再打 v10/html
            is_lev_etf = bool(clean.startswith('00') and clean[-1:] in ('L', 'R', 'U', 'S'))
            if need_more and allow_yahoo_heavy and not _yf_is_dead(s) and not is_lev_etf:
                v10 = self._fetch_keystats_v10(s)
                _merge(res_out, v10,
                       ('trailingPE','forwardPE','eps','forwardEps','pegRatio','marketCap',
                        'priceToBook','dividendYield','shortName','longName','currency',
                        'earningsQuarterlyGrowth','revenueGrowth','earningsGrowth',
                        'regularMarketPrice','grossMargin','opMargin','netMargin','roe',
                        'sharesOutstanding'),
                       tag=v10.get('_source') or 'v10')

            need_more = (res_out.get('trailingPE') is None or res_out.get('marketCap') is None
                         or res_out.get('eps') is None)
            if need_more and allow_yahoo_heavy and not _yf_is_dead(s) and not is_lev_etf:
                html_out = self._fetch_keystats_html(s)
                _merge(res_out, html_out,
                       ('trailingPE','eps','marketCap','priceToBook','dividendYield',
                        'shortName','currency','regularMarketPrice'),
                       tag='html')

            # chart meta（價／名）— 404 → mark dead
            if res_out.get('regularMarketPrice') is None or res_out.get('shortName') is None:
                if not _yf_is_dead(s):
                    try:
                        u = f'https://query1.finance.yahoo.com/v8/finance/chart/{quote(s)}?range=5d&interval=1d'
                        req = urllib.request.Request(u, headers=YF_HEADERS)
                        with urllib.request.urlopen(req, timeout=6) as resp:
                            jj = json.loads(resp.read().decode('utf-8', 'replace'))
                        meta = ((jj.get('chart') or {}).get('result') or [{}])[0].get('meta') or {}
                        if res_out.get('regularMarketPrice') is None and meta.get('regularMarketPrice') is not None:
                            res_out['regularMarketPrice'] = meta.get('regularMarketPrice')
                        if res_out.get('shortName') is None:
                            res_out['shortName'] = meta.get('shortName') or meta.get('longName')
                        if res_out.get('longName') is None:
                            res_out['longName'] = meta.get('longName')
                        if res_out.get('currency') is None:
                            res_out['currency'] = meta.get('currency')
                        if (res_out.get('eps') is None and res_out.get('trailingPE')
                                and res_out.get('regularMarketPrice')):
                            try:
                                res_out['eps'] = round(
                                    float(res_out['regularMarketPrice']) / float(res_out['trailingPE']), 2)
                            except Exception:
                                pass
                        res_out['_source'] = (res_out.get('_source', '') + '+chart').strip('+')
                    except urllib.error.HTTPError as e:
                        if e.code in (401, 404):
                            _yf_mark_dead(s)
                        _src_record('yahoo-keystats', False, 0, f'chart {e.code}')
                    except Exception:
                        _src_record('yahoo-keystats', False, 0, 'chart')

            # 市值推算
            if res_out.get('marketCap') is None:
                px = res_out.get('regularMarketPrice')
                shares = res_out.get('sharesOutstanding')
                if shares and px:
                    try:
                        res_out['marketCap'] = float(shares) * float(px)
                        res_out['_source'] = (res_out.get('_source', '') + '+shares*px').strip('+')
                    except Exception:
                        pass
            if res_out.get('marketCap') is None and clean[:1].isdigit():
                px = res_out.get('regularMarketPrice')
                try:
                    crow = _openapi_lookup(['opendata/t187ap03_L', 't187ap03_L'], clean)
                    if not crow:
                        crow = _openapi_lookup(['tpex:mopsfin_t187ap03_O'], clean)
                    if crow:
                        capital = _pick_num(crow, ['實收資本額'])
                        face_raw = crow.get('普通股每股面額') or crow.get('每股面額') or '10'
                        face = 10.0
                        try:
                            import re as _re2
                            mface = _re2.search(r'([\d.]+)', str(face_raw).replace(',', ''))
                            if mface:
                                face = float(mface.group(1)) or 10.0
                        except Exception:
                            face = 10.0
                        if capital and face > 0:
                            if px is None:
                                srow = _openapi_lookup(['exchangeReport/STOCK_DAY_ALL'], clean)
                                if srow:
                                    px = _pick_num(srow, ['ClosingPrice']) or _pick_num(srow, ['收盤'])
                                    if px is not None:
                                        res_out['regularMarketPrice'] = px
                            if px:
                                shares = float(capital) / float(face)
                                res_out['marketCap'] = shares * float(px)
                                res_out['sharesOutstanding'] = shares
                                res_out['currency'] = res_out.get('currency') or 'TWD'
                                res_out['_source'] = (res_out.get('_source', '') + '+TWSE資本額').strip('+')
                except Exception:
                    pass
            if res_out.get('marketCap') is None and res_out.get('sharesOutstanding') and res_out.get('regularMarketPrice'):
                try:
                    res_out['marketCap'] = float(res_out['sharesOutstanding']) * float(res_out['regularMarketPrice'])
                    res_out['_source'] = (res_out.get('_source', '') + '+shares*px').strip('+')
                except Exception:
                    pass
            # 台股再補一次官方估值（Yahoo 可能補了價）
            if is_tw:
                _apply_bwibbu(res_out, clean)
            return res_out

        _keystats_trace('fetch_start', correlationId=trace_id, symbol=sym, cache=False)
        out = _fetch_all(sym)

        # .TW miss → .TWO：僅在「尚無估值／市值」且 .TWO 未列死號時試一次（不再整串 cascade 兩輪）
        if _should_retry_tw_keystats_as_otc(sym, out):
            otc = sym[:-3] + '.TWO'
            if not _yf_is_dead(otc):
                otc_out = _fetch_all(otc, allow_yahoo_heavy=True)
                if (otc_out.get('trailingPE') is not None or otc_out.get('eps') is not None
                    or otc_out.get('marketCap') is not None or otc_out.get('regularMarketPrice') is not None):
                    out = otc_out
                    out['_resolved'] = otc

        body = json.dumps(out, ensure_ascii=False).encode()
        _cache.set(key, body)
        _keystats_trace(
            'fetch_terminal', correlationId=trace_id, symbol=sym, cache=False,
            source=out.get('_source'), hasPrice=out.get('regularMarketPrice') is not None,
            hasShares=out.get('sharesOutstanding') is not None,
            hasMarketCap=out.get('marketCap') is not None, resolved=out.get('_resolved'),
            error=out.get('_error'), elapsedMs=round((time.perf_counter() - trace_started) * 1000))
        self._ok(body)

    def _fetch_keystats_yfinance(self, sym):
        """yfinance handles Yahoo's crumb/cookie auth — most reliable in 2026."""
        out = {'symbol': sym, '_source': 'yfinance'}
        try:
            import yfinance as yf
        except ImportError:
            out['_error'] = 'yfinance not installed (run: pip install yfinance)'
            return out
        try:
            t = yf.Ticker(sym)
            info = t.info or {}
            if not info or (info.get('regularMarketPrice') is None
                            and info.get('previousClose') is None):
                out['_error'] = 'yfinance returned empty info'
                return out
            out['trailingPE']        = info.get('trailingPE')
            out['forwardPE']         = info.get('forwardPE')
            out['priceToBook']       = info.get('priceToBook')
            out['eps']               = (info.get('trailingEps')
                                        or info.get('epsTrailingTwelveMonths'))
            out['forwardEps']        = info.get('forwardEps')
            # yfinance has both 'pegRatio' (legacy) and 'trailingPegRatio' (newer)
            out['pegRatio']          = (info.get('trailingPegRatio')
                                        or info.get('pegRatio'))
            out['marketCap']         = info.get('marketCap')
            out['sharesOutstanding'] = (
                info.get('sharesOutstanding') or info.get('impliedSharesOutstanding')
            )
            # 殖利率:yfinance 的 dividendYield 在不同版本是小數(0.025)或百分比(2.5),
            # 舊的「<1 就×100」會把真實低於 1% 的殖利率(如台達電 0.59%)誤放大成 59%。
            # 改:優先用「每股配息 ÷ 價格」無歧義計算;無配息率才退回 dividendYield(僅極小值當比例×100)
            # 並夾合理範圍(離譜值視為資料異常→不顯示,避免誤導)。
            _price = info.get('regularMarketPrice') or info.get('currentPrice') or info.get('previousClose')
            _drate = info.get('trailingAnnualDividendRate') or info.get('dividendRate')
            _yld = None
            if isinstance(_drate, (int, float)) and isinstance(_price, (int, float)) and _price > 0:
                _yld = _drate / _price * 100.0
            else:
                dy = info.get('dividendYield')
                if isinstance(dy, (int, float)):
                    _yld = dy * 100.0 if dy < 0.3 else dy
            if isinstance(_yld, (int, float)) and (_yld < 0 or _yld > 40):
                _yld = None
            out['dividendYield'] = _yld
            out['currency']          = info.get('currency')
            # Prefer longName (英文全名) for non-TW; for TW use shortName if it's Chinese
            sn = info.get('shortName')
            ln = info.get('longName')
            out['shortName']         = sn or ln
            out['longName']          = ln
            out['regularMarketPrice']= (info.get('regularMarketPrice')
                                        or info.get('currentPrice'))
            qg = info.get('earningsQuarterlyGrowth')
            out['earningsQuarterlyGrowth'] = (qg * 100) if qg is not None else None
            rg = info.get('revenueGrowth')
            out['revenueGrowth']     = (rg * 100) if rg is not None else None
            eg = info.get('earningsGrowth')
            out['earningsGrowth']    = (eg * 100) if eg is not None else None
            # 三率：yfinance 多為 0~1 小數 → 轉成百分比，供 /fundamental 美股評分
            def _margin_pct(v):
                if v is None:
                    return None
                try:
                    x = float(v)
                except Exception:
                    return None
                if abs(x) <= 1.5:
                    x *= 100.0
                return round(x, 2)
            out['grossMargin'] = _margin_pct(info.get('grossMargins'))
            out['opMargin']    = _margin_pct(info.get('operatingMargins'))
            out['netMargin']   = _margin_pct(info.get('profitMargins'))
            roe = info.get('returnOnEquity')
            out['roe'] = _margin_pct(roe)
        except Exception as e:
            print(f'[keystats-yf] {sym} failed: {e}')
            out['_error'] = str(e)
        return out

    def _fetch_keystats_v10(self, sym):
        """Yahoo v10 quoteSummary — 只走 crumb；死號／401／404 負向快取，不再打無 crumb（必 401）。"""
        out = {'symbol': sym, '_source': 'yahoo-v10'}
        if _yf_is_dead(sym):
            out['_error'] = 'dead-cached'
            return out
        try:
            r0 = _yahoo_quote_summary(sym)
            if not r0:
                out['_error'] = 'no result'
                return out
            out['_source'] = 'yahoo-v10-crumb'
            sd = r0.get('summaryDetail') or {}
            ks = r0.get('defaultKeyStatistics') or {}
            pr = r0.get('price') or {}
            fd = r0.get('financialData') or {}
            def raw(d, k):
                v = d.get(k)
                if isinstance(v, dict): return v.get('raw')
                return v
            out['trailingPE']    = raw(sd, 'trailingPE')
            out['forwardPE']     = raw(sd, 'forwardPE') or raw(ks, 'forwardPE')
            out['priceToBook']   = raw(ks, 'priceToBook') or raw(sd, 'priceToBook')
            out['eps']           = raw(ks, 'trailingEps')
            out['forwardEps']    = raw(ks, 'forwardEps')
            out['pegRatio']      = raw(ks, 'pegRatio')
            out['marketCap']     = raw(sd, 'marketCap') or raw(pr, 'marketCap')
            out['sharesOutstanding'] = (
                raw(ks, 'sharesOutstanding') or raw(pr, 'sharesOutstanding')
                or raw(fd, 'sharesOutstanding')
            )
            dy = raw(sd, 'dividendYield')
            out['dividendYield'] = (dy * 100) if dy is not None else None
            out['currency']      = pr.get('currency') or sd.get('currency')
            out['shortName']     = pr.get('shortName')
            out['longName']      = pr.get('longName')
            out['regularMarketPrice'] = raw(pr, 'regularMarketPrice')
            qg = raw(fd, 'earningsQuarterlyGrowth')
            out['earningsQuarterlyGrowth'] = (qg * 100) if qg is not None else None
            rg = raw(fd, 'revenueGrowth')
            out['revenueGrowth'] = (rg * 100) if rg is not None else None
            eg = raw(fd, 'earningsGrowth')
            out['earningsGrowth'] = (eg * 100) if eg is not None else None
            def _margin_pct(v):
                if v is None:
                    return None
                try:
                    x = float(v)
                except Exception:
                    return None
                if abs(x) <= 1.5:
                    x *= 100.0
                return round(x, 2)
            out['grossMargin'] = _margin_pct(raw(fd, 'grossMargins'))
            out['opMargin']    = _margin_pct(raw(fd, 'operatingMargins'))
            out['netMargin']   = _margin_pct(raw(fd, 'profitMargins'))
            out['roe']         = _margin_pct(raw(fd, 'returnOnEquity'))
        except urllib.error.HTTPError as e:
            if e.code in (401, 404):
                _yf_mark_dead(sym)
            out['_error'] = str(e.code)
        except Exception as e:
            out['_error'] = str(e)
        return out

    def _fetch_keystats_html(self, sym):
        """Legacy HTML scrape fallback (regex on Yahoo Finance quote page)."""
        out = {'symbol': sym, '_source': 'yahoo-html'}
        try:
            url = f'https://finance.yahoo.com/quote/{quote(sym, safe="")}'
            req = urllib.request.Request(url, headers=YF_HEADERS)
            with urllib.request.urlopen(req, timeout=12) as resp:
                html = resp.read().decode('utf-8', 'replace')
            import re as _re
            # Anchor: find a JSON region that contains the exact symbol to avoid
            # cross-symbol contamination ("Bitcoin USD" leaking into 3529 search etc.)
            sym_quoted = '"symbol":"' + sym + '"'
            anchor = html.find(sym_quoted)
            search_region = html[anchor:anchor+50000] if anchor >= 0 else html
            patterns = {
                'marketCap':       r'"marketCap":\s*\{[^}]*"raw":\s*([\d.eE+-]+)',
                'trailingPE':      r'"trailingPE":\s*\{[^}]*"raw":\s*([\d.eE+-]+)',
                'priceToBook':     r'"priceToBook":\s*\{[^}]*"raw":\s*([\d.eE+-]+)',
                'dividendYield':   r'"trailingAnnualDividendYield":\s*\{[^}]*"raw":\s*([\d.eE+-]+)',
                'eps':             r'"epsTrailingTwelveMonths":\s*\{[^}]*"raw":\s*([\d.eE+-]+)',
                'currency':        r'"currency":\s*"([A-Z]+)"',
                'shortName':       r'"shortName":\s*"([^"]+)"',
            }
            for k, pat in patterns.items():
                m = _re.search(pat, search_region)
                if m:
                    val = m.group(1)
                    if k in ('currency','shortName'):
                        out[k] = val
                    else:
                        try: out[k] = float(val)
                        except ValueError: pass
            if out.get('dividendYield') is not None:
                out['dividendYield'] *= 100
        except urllib.error.HTTPError as e:
            if e.code in (401, 404):
                _yf_mark_dead(sym)
            out['_error'] = str(e.code)
        except Exception as e:
            out['_error'] = str(e)
        return out

    def _handle_holders(self, rest):
        """籌碼集中度（TDCC 集保股權分散）。
           /holders/2330 — 快照+評分
           /holders/chart/2330 — 多序列圖
           /holders/refresh — 更新當週
           /holders/backfill?weeks=104 — 背景回補
        """
        try:
            import tdcc_holders as th
        except Exception as e:
            self._err('tdcc_holders import failed: ' + str(e), 500); return
        rest = (rest or '').strip()
        qs = parse_qs(urlparse(self.path).query)
        if rest in ('refresh', 'update'):
            try:
                data = th.refresh_latest()
                self._ok(json.dumps(data, ensure_ascii=False).encode()); return
            except Exception as e:
                self._err('holders refresh failed: ' + str(e), 500); return
        if rest in ('backfill', 'archive'):
            try:
                weeks = int(qs.get('weeks', ['104'])[0] or 104)
            except ValueError:
                self._err('weeks 必須是整數', 400); return
            if not 1 <= weeks <= 520:
                self._err('weeks 必須介於 1 到 520', 400); return
            th.start_background_backfill(weeks=weeks)
            self._ok(json.dumps({'ok': True, 'started': True, 'weeks': weeks}, ensure_ascii=False).encode()); return
        if rest.startswith('chart/'):
            code = rest.split('/', 1)[1].strip()
            if not code:
                self._err('missing code', 400); return
            try:
                data = th.get_chart(code, ensure=True)
                self._ok(json.dumps(data, ensure_ascii=False).encode()); return
            except Exception as e:
                self._err('holders chart failed: ' + str(e), 500); return
        # snapshot
        code = rest.split('/')[0].strip()
        if not code:
            self._err('missing code', 400); return
        try:
            data = th.stock_snapshot(code)
            self._ok(json.dumps(data, ensure_ascii=False).encode()); return
        except Exception as e:
            self._err('holders failed: ' + str(e), 500); return

    def _handle_chip(self, sym):
        """法人籌碼面板 — 委派 chip_api（全市場快照 + 熔斷 + 非個股短路）。"""
        import chip_api as ca
        clean = sym.removesuffix('.TWO').removesuffix('.TW').strip().upper()
        from datetime import date as _date
        today = taipei_today().strftime('%Y%m%d')
        # 個股短快取（全市場表另有 30 分快照）
        key = f'chip:{clean}:{today}'
        c = _cache.get(key)
        if c is not None:
            self._ok(c); return
        out = ca.build_chip(sym)
        body = json.dumps(out, ensure_ascii=False).encode()
        # 非個股也 cache，避免指數切來切去重打
        _cache.set(key, body, ttl=120)
        self._ok(body)

    def _build_international_market_fundamental(self, sym):
        """Build/cache the disclosed large-cap proxy model for US/JP indices."""
        import international_fundamental as intl
        from datetime import date as _date

        symbol = str(sym or '').strip().upper()
        definition = intl.index_definition(symbol)
        if not definition:
            return None
        cache_key = f'intl-fund:v1:{symbol}:{taipei_today().isoformat()}'
        cached = _cache.get(cache_key)
        if cached is not None:
            try:
                return json.loads(cached.decode('utf-8') if isinstance(cached, bytes) else cached)
            except Exception:
                pass

        members = list(definition.get('members') or [])

        def fetch_member(ticker):
            stats = self._fetch_keystats_yfinance(ticker)
            need_more = not any(stats.get(k) is not None for k in (
                'revenueGrowth', 'earningsGrowth', 'earningsQuarterlyGrowth',
                'opMargin', 'netMargin', 'roe', 'forwardPE', 'trailingPE',
            ))
            if need_more:
                fallback = self._fetch_keystats_v10(ticker)
                for key in (
                    'revenueGrowth', 'earningsGrowth', 'earningsQuarterlyGrowth',
                    'grossMargin', 'opMargin', 'netMargin', 'roe', 'forwardPE',
                    'trailingPE', 'eps', '_source',
                ):
                    if stats.get(key) is None and fallback.get(key) is not None:
                        stats[key] = fallback[key]
            return ticker, stats

        member_stats = {}
        jobs = {ticker: _fundamental_pool.submit(fetch_member, ticker) for ticker in members}
        values, outcomes = collect_named(jobs, timeout=20.0, executor=_fundamental_pool)
        for ticker, result in values.items():
            result_ticker, stats = result
            member_stats[result_ticker or ticker] = stats
        if any(value != 'ok' for value in outcomes.values()):
            print('[fundamental] bounded outcomes', outcomes)
        out = intl.build_index_fundamental(symbol, member_stats, as_of=taipei_today().isoformat())
        _cache.set(cache_key, json.dumps(out, ensure_ascii=False).encode('utf-8'), ttl=21600)
        return out

    def _handle_fundamental(self, sym):
        """基本面：成長 + 獲利三率 + 評分 0~100。
           TW 個股：TWSE OpenAPI；US 個股：Yahoo keystats
           大盤指數（^TWII/^TWOII）／融資維持率：大盤體質（量能+法人+融資+估值）"""
        from datetime import date as _date
        import international_fundamental as intl
        trace_qs = parse_qs(urlparse(self.path).query)
        trace_id = str(
            self.headers.get('X-ST-Trace-ID')
            or (trace_qs.get('traceId') or [None])[0]
            or ('fund-' + str(int(time.time() * 1000)))
        )[:80]
        trace_started = time.perf_counter()
        _fundamental_trace('request_received', correlationId=trace_id, symbol=sym,
                           stateBefore='unclassified')
        today = taipei_today().strftime('%Y%m%d')
        clean = sym.removesuffix('.TWO').removesuffix('.TW').strip().upper()
        # 籌碼集中度圖（__HOLDERS_2330__）
        try:
            import tdcc_holders as th
            if th.is_holders_sym(clean) or th.parse_holders_sym(clean):
                key = f'fund:HOLD:{clean}:{today}'
                c = _cache.get(key)
                if c is not None:
                    self._ok(c); return
                out = th.fundamental_payload(clean)
                body = json.dumps(out, ensure_ascii=False).encode()
                _cache.set(key, body)
                self._ok(body)
                return
        except Exception as e:
            print('[fundamental] holders failed:', e)
        # 融資週期（槓桿臨界）— 獨立指標，不走大盤體質
        if clean in ('__TW_MARGIN_CYCLE__', '__MARGIN_CYCLE__'):
            key = f'fund:MCYCLE:{today}'
            c = _cache.get(key)
            if c is not None:
                self._ok(c); return
            try:
                import margin_cycle as mc
                out = mc.fundamental_payload(sym)
                body = json.dumps(out, ensure_ascii=False).encode()
                _cache.set(key, body)
                self._ok(body)
            except Exception as e:
                print('[fundamental] margin cycle failed:', e)
                self._ok(json.dumps({
                    'symbol': sym, 'code': clean, 'date': today,
                    'market': 'TW', 'kind': 'margin_cycle', 'title': '融資週期',
                    'revenue': None, 'income': None, 'score': None,
                    '_note': '融資週期計算失敗：' + str(e),
                }, ensure_ascii=False).encode())
            return
        # 台股大盤／融資維持／台合成序列 → 大盤體質（非個股財報）
        if _is_tw_market_fund_sym(clean):
            key = f'fund:MKT:{clean}:{today}'
            c = _cache.get(key)
            if c is not None:
                self._ok(c); return
            out = _build_tw_market_fundamental(sym)
            body = json.dumps(out, ensure_ascii=False).encode()
            _cache.set(key, body)
            self._ok(body)
            return
        # 美總經追蹤圖：市場風險評分（非公司財報）
        if clean in ('__US_RATES_CREDIT__', '__US_CPI_FIN__'):
            key = f'fund:RISK:{clean}:{today}'
            c = _cache.get(key)
            if c is not None:
                self._ok(c); return
            try:
                import macro_track as mt
                import market_risk as mr
                chart = mt.get_chart(clean)
                risk = (chart.get('risk') if isinstance(chart, dict) else None) or {}
                if not risk:
                    risk = (mr.build_us_rates_credit_risk(chart.get('series') or [])
                            if clean == '__US_RATES_CREDIT__'
                            else mr.build_us_cpi_fin_risk(chart.get('series') or []))
                out = {
                    'symbol': sym, 'code': clean, 'date': today,
                    'market': 'US',
                    'kind': 'market_risk',
                    'title': risk.get('title') or '市場風險',
                    'direction': 'alert',
                    'revenue': None, 'income': None,
                    'score': risk.get('score'),
                    'label': risk.get('label'),
                    'summary': risk.get('summary'),
                    'plainSummary': risk.get('plainSummary'),
                    'pillars': risk.get('pillars'),
                    'marketRows': risk.get('marketRows') or [],
                    'algo': risk.get('algo'),
                    '_source': risk.get('_source') or 'macro_track + market_risk',
                }
                body = json.dumps(out, ensure_ascii=False).encode()
                _cache.set(key, body)
                self._ok(body)
            except Exception as e:
                print('[fundamental] US market risk failed:', e)
                self._ok(json.dumps({
                    'symbol': sym, 'code': clean, 'date': today,
                    'market': 'US', 'kind': 'market_risk', 'title': '市場風險',
                    'revenue': None, 'income': None, 'score': None,
                    '_note': '市場風險計算失敗：' + str(e),
                }, ensure_ascii=False).encode())
            return
        # 美／日主要指數：用大型權值股代理樣本估算市場體質。
        # payload 明示並非完整成分股加權，不與公司財報分數混用。
        intl_definition = intl.index_definition(clean)
        if intl_definition:
            _fundamental_trace(
                'classified', correlationId=trace_id, symbol=sym,
                market=intl_definition.get('market'), kind='market',
                model='LARGE_CAP_PROXY_V1', stateBefore='unclassified',
                stateAfter='international_index_proxy')
            try:
                out = self._build_international_market_fundamental(clean)
                _fundamental_trace(
                    'terminal', correlationId=trace_id, symbol=sym,
                    market=(out or {}).get('market'), kind=(out or {}).get('kind'),
                    model=(out or {}).get('model'), source=(out or {}).get('_source'),
                    score=(out or {}).get('score'),
                    sampleCount=len((out or {}).get('sampleMembers') or []),
                    stateAfter='renderable',
                    elapsedMs=round((time.perf_counter() - trace_started) * 1000))
                self._ok(json.dumps(out, ensure_ascii=False).encode())
            except Exception as e:
                _fundamental_trace(
                    'terminal_error', correlationId=trace_id, symbol=sym,
                    market=intl_definition.get('market'), kind='market',
                    model='LARGE_CAP_PROXY_V1', error=str(e)[:180],
                    stateAfter='error',
                    elapsedMs=round((time.perf_counter() - trace_started) * 1000))
                self._err('international fundamental failed: ' + str(e), 502)
            return

        # 美總經／其他指數／合成序列：無公司財報，回明確空狀態（勿誤走 Yahoo 公司）
        if _is_macro_sym(clean) or _is_index_sym(clean):
            market = intl.market_of_symbol(clean)
            out = {
                'symbol': sym, 'code': clean, 'date': today,
                'market': market,
                'kind': 'macro' if _is_macro_sym(clean) else 'index',
                'title': '總經序列' if _is_macro_sym(clean) else '指數',
                'revenue': None, 'income': None, 'score': None,
                '_note': ('總經追蹤圖無個股基本面評分' if _is_macro_sym(clean)
                          else '非台股大盤指數，無大盤體質／公司財報評分'),
            }
            _fundamental_trace(
                'terminal', correlationId=trace_id, symbol=sym, market=market,
                kind=out.get('kind'), score=None, stateAfter='unsupported_index',
                elapsedMs=round((time.perf_counter() - trace_started) * 1000))
            self._ok(json.dumps(out, ensure_ascii=False).encode()); return

        market = intl.market_of_symbol(sym)
        is_tw = market == 'TW'
        _fundamental_trace(
            'classified', correlationId=trace_id, symbol=sym, market=market,
            kind='stock', stateBefore='unclassified', stateAfter='stock_fetch')
        key = f'fund:{market}:{clean}:{today}'
        c = _cache.get(key)
        if c is not None:
            _fundamental_trace(
                'cache_hit', correlationId=trace_id, symbol=sym, market=market,
                kind='stock', cache=True,
                elapsedMs=round((time.perf_counter() - trace_started) * 1000))
            self._ok(c); return

        out = {
            'symbol': sym, 'code': clean, 'date': today,
            'market': market,
            'revenue': None, 'income': None, 'score': None,
        }

        if not is_tw:
            _fundamental_trace(
                'external_fetch_start', correlationId=trace_id, symbol=sym,
                market=market, kind='stock', source='Yahoo Finance',
                stateBefore='stock_fetch', stateAfter='fetching')
            # 美／日股：共用 Yahoo keystats，對齊成長／三率後走同一套評分。
            ks = self._fetch_keystats_yfinance(clean)
            need = (
                ks.get('revenueGrowth') is None
                and ks.get('earningsGrowth') is None
                and ks.get('grossMargin') is None
                and ks.get('opMargin') is None
                and ks.get('netMargin') is None
                and ks.get('eps') is None
            )
            if need or (
                ks.get('grossMargin') is None and ks.get('opMargin') is None
                and ks.get('revenueGrowth') is None
            ):
                v10 = self._fetch_keystats_v10(clean)
                for k in ('revenueGrowth', 'earningsGrowth', 'earningsQuarterlyGrowth',
                          'grossMargin', 'opMargin', 'netMargin', 'roe', 'eps',
                          'regularMarketPrice', '_source'):
                    if ks.get(k) is None and v10.get(k) is not None:
                        ks[k] = v10[k]
            # 成長：營收 YoY + 盈餘成長（季／年；有哪個用哪個）
            yoy = ks.get('revenueGrowth')
            earn = ks.get('earningsGrowth')
            if earn is None:
                earn = ks.get('earningsQuarterlyGrowth')
            if yoy is not None or earn is not None:
                out['revenue'] = {
                    'period': 'Yahoo TTM',
                    'monthRev': None,
                    'yoyPct': yoy,
                    'momPct': None,
                    'cumRev': None,
                    'cumYoyPct': earn,
                    'label': '營收／盈餘成長',
                }
            if (ks.get('grossMargin') is not None or ks.get('opMargin') is not None
                    or ks.get('netMargin') is not None or ks.get('eps') is not None):
                out['income'] = {
                    'period': 'Yahoo TTM',
                    'sales': None,
                    'eps': ks.get('eps'),
                    'grossMargin': ks.get('grossMargin'),
                    'opMargin': ks.get('opMargin'),
                    'netMargin': ks.get('netMargin'),
                    'roe': ks.get('roe'),
                }
            out['_source'] = ks.get('_source') or 'yahoo-keystats'
            if ks.get('_error') and not out['revenue'] and not out['income']:
                out['_error'] = ks.get('_error')
            out['score'] = _fundamental_score(out)
            body = json.dumps(out, ensure_ascii=False).encode()
            _cache.set(key, body)
            _fundamental_trace(
                'terminal', correlationId=trace_id, symbol=sym, market=market,
                kind='stock', source=out.get('_source'), score=out.get('score'),
                hasRevenue=out.get('revenue') is not None,
                hasIncome=out.get('income') is not None,
                stateAfter='renderable' if (out.get('revenue') or out.get('income')) else 'empty',
                error=out.get('_error'),
                elapsedMs=round((time.perf_counter() - trace_started) * 1000))
            self._ok(body)
            return

        # 台股共用來源：一般業維持原公式，金融業不套用一般三率。
        from 台股基本面 import load_income, load_revenue
        out['revenue'] = load_revenue(clean, _openapi_lookup, _mops_monthly_revenue)
        out['income'] = load_income(clean, _openapi_lookup)
        income = out['income'] or {}
        applicable = income.get('industryCode') == 'ci'
        out['score'] = _fundamental_score(out) if applicable else None
        out['scoreNote'] = (None if applicable else income.get('marginNote') or
                            '財報暫缺，尚無法確認業別與一般業評分適用性。')
        out['calculationVersion'] = 'tw-fundamental-2'
        out['cacheTtlSeconds'] = 300 if out['revenue'] and out['income'] else 60
        out['limitations'] = ['最新公開財報與營收，未提供歷史時點可得資料。']
        body = json.dumps(out, ensure_ascii=False, allow_nan=False).encode()
        _cache.set(key, body)
        _fundamental_trace('terminal', correlationId=trace_id, symbol=sym, market=market,
                           score=out['score'], hasRevenue=out['revenue'] is not None,
                           hasIncome=out['income'] is not None,
                           elapsedMs=round((time.perf_counter() - trace_started) * 1000))
        self._ok(body)

    def _handle_valuation(self, sym):
        """長線估值錨 (v3.8 #2 本益比河流)：當前 PER/PBR/殖利率 + EPS_ttm。
           TW: TWSE OpenAPI BWIBBU_ALL（上市個股本益比/殖利率/股價淨值比）。
           US: 走 /keystats 的 trailingPE / priceToBook（Yahoo）。
           前端用此 EPS_ttm × 倍數 + 歷史股價算河流帶與便宜/昂貴百分位。"""
        from datetime import date as _date
        import international_fundamental as intl
        today = taipei_today().strftime('%Y%m%d')
        clean = sym.removesuffix('.TWO').removesuffix('.TW').strip().upper()
        market = intl.market_of_symbol(sym)
        is_tw = market == 'TW'
        key = f'val:{clean}:{today}'
        c = _cache.get(key)
        if c is not None:
            self._ok(c); return
        out = {'symbol': sym, 'code': clean, 'date': today, 'market': market,
               'per': None, 'pbr': None, 'yieldPct': None, 'epsTtm': None, 'price': None}
        if is_tw:
            # v3.8.1：BWIBBU_ALL 正確路徑是 exchangeReport/（舊 opendata/ 404），
            # 且該資料集是英文欄位(Code/PEratio/PBratio/DividendYield)、無收盤價。
            # 上櫃股 TWSE 查不到 → 退 TPEx peratio 資料集。
            row = _openapi_lookup(['exchangeReport/BWIBBU_ALL', 'BWIBBU_ALL'], clean)
            out['_source'] = 'TWSE BWIBBU_ALL'
            if not row:
                row = _openapi_lookup(['tpex:tpex_mainboard_peratio_analysis'], clean)
                out['_source'] = 'TPEx peratio'
            if row:
                out['per']      = (_pick_num(row, ['本益比']) or _pick_num(row, ['PEratio'])
                                   or _pick_num(row, ['PriceEarningRatio']))
                out['pbr']      = (_pick_num(row, ['股價淨值比']) or _pick_num(row, ['PBratio'])
                                   or _pick_num(row, ['PriceBookRatio']))
                out['yieldPct'] = _pick_num(row, ['殖利率']) or _pick_num(row, ['Yield'])
                out['price']    = _pick_num(row, ['收盤']) or _pick_num(row, ['ClosingPrice'])
            else:
                out['_source'] = None
                print(f'[valuation] {clean}: not in BWIBBU_ALL / TPEx peratio')
            # 收盤價備援 1：TWSE 全市場日收盤
            if out['price'] is None:
                srow = _openapi_lookup(['exchangeReport/STOCK_DAY_ALL'], clean)
                if srow:
                    out['price'] = _pick_num(srow, ['ClosingPrice']) or _pick_num(srow, ['收盤'])
            # 收盤價備援 2：Yahoo 即時（.TW 再試 .TWO）
            if out['price'] is None:
                for suf in ('.TW', '.TWO'):
                    try:
                        u = f'https://query1.finance.yahoo.com/v8/finance/chart/{clean}{suf}?range=1d&interval=1d'
                        req = urllib.request.Request(u, headers=YF_HEADERS)
                        with urllib.request.urlopen(req, timeout=10) as resp:
                            jj = json.loads(resp.read())
                        p = ((jj.get('chart', {}).get('result') or [{}])[0].get('meta') or {}).get('regularMarketPrice')
                        if p:
                            out['price'] = p
                            break
                    except Exception:
                        pass
            if out['per'] and out['price']:
                out['epsTtm'] = round(out['price'] / out['per'], 2)
        else:
            # 美／日股：直打 v10 quoteSummary 需 crumb 常 401 → 全 None。
            # 改共用 /keystats 的取得鏈：yfinance(內建 cookie/crumb) → v10 → HTML scrape。
            # 三個 helper 已統一鍵名：trailingPE/priceToBook/dividendYield(%)/eps/regularMarketPrice。
            ks = self._fetch_keystats_yfinance(clean)
            if ks.get('trailingPE') is None and ks.get('eps') is None and ks.get('marketCap') is None:
                v10 = self._fetch_keystats_v10(clean)
                for k in ('trailingPE', 'priceToBook', 'dividendYield', 'eps', 'regularMarketPrice'):
                    if ks.get(k) is None and v10.get(k) is not None:
                        ks[k] = v10[k]
                if v10.get('trailingPE') is not None:
                    ks['_source'] = 'yahoo-v10'
            if ks.get('trailingPE') is None and ks.get('eps') is None:
                h = self._fetch_keystats_html(clean)
                for k in ('trailingPE', 'priceToBook', 'dividendYield', 'eps', 'regularMarketPrice'):
                    if ks.get(k) is None and h.get(k) is not None:
                        ks[k] = h[k]
                if h.get('trailingPE') is not None:
                    ks['_source'] = 'yahoo-html'
            out['_source']  = ks.get('_source')
            out['per']      = ks.get('trailingPE')
            out['pbr']      = ks.get('priceToBook')
            out['yieldPct'] = ks.get('dividendYield')   # helper 已轉成 %
            out['epsTtm']   = ks.get('eps')
            out['price']    = ks.get('regularMarketPrice')
            # EPS 缺但有 PER+價 → 反推；PER 缺但有 EPS+價 → 反推
            if out['epsTtm'] is None and out['per'] and out['price']:
                out['epsTtm'] = round(out['price'] / out['per'], 2)
            if out['per'] is None and out['epsTtm'] and out['price'] and out['epsTtm'] > 0:
                out['per'] = round(out['price'] / out['epsTtm'], 2)
            if out['per'] is None and out['epsTtm'] is None:
                print(f'[valuation] US {clean}: yfinance/v10/html 全失敗 ({ks.get("_error")})')
        body = json.dumps(out, ensure_ascii=False).encode()
        _cache.set(key, body, ttl=1800)
        self._ok(body)

    def _pulse_service(self):
        return _pulse_updates

    def _handle_marketflow(self):
        self._ok(json.dumps(_canonical_marketflow(), ensure_ascii=False).encode())

    def _handle_movers(self):
        """輕量漲跌幅排行 GET /movers?n=8 — TWSE+TPEx 日收盤，供 Overview。"""
        from datetime import date as _date
        qs = parse_qs(urlparse(self.path).query)
        n = qs.get('n', ['8'])[0]
        try:
            n = int(n)
        except Exception:
            n = 8
        force = (qs.get('refresh', ['0'])[0] or '0') in ('1', 'true', 'yes')
        key = f'movers:v4:{taipei_today().strftime("%Y%m%d")}'
        if not force:
            c = _cache.get(key)
            if c is not None:
                self._ok(c); return
        out = _fetch_day_movers(n)
        body = json.dumps(out, ensure_ascii=False).encode()
        if out.get('ok'):
            _cache.set(key, body, ttl=30 if out.get('partial') or out.get('sourceErrors') else 300)
        self._ok(body)

    def _handle_breadth(self):
        """大盤廣度 (v5.0 S2)：TWSE MI_INDEX type=MS 漲跌家數 + 即時指數 + 體質摘要。
           GET /breadth → {
             ok, date, source,
             stocks:{up,limitUp,down,limitDown,unchanged,unmatched,n/a,traded,advRatio,net},
             market:{...同欄位，整體市場含權證 ETF},
             turnover:{stockAmt,totalAmt,stockShares,stockTrades},
             indices:{t00,o00}, score, pillars, marketRows, inst, summary
           }
           盤中若當日尚無 MS，往前找最近交易日（最多 12 天）。快取 120s。"""
        qs = parse_qs(urlparse(self.path).query)
        force = (qs.get('refresh', ['0'])[0] or '0') in ('1', 'true', 'yes')
        out = _build_breadth_payload(force=force)
        self._ok(json.dumps(out, ensure_ascii=False).encode())

    def _handle_inst_rank(self):
        """外資/投信/自營商買賣超排行榜：T86 全表排序 + chip_history 連續天數。
           ?who=foreign|trust|dealer ?side=buy|sell ?n=30"""
        from datetime import date as _date, timedelta
        qs = parse_qs(urlparse(self.path).query)
        who  = (qs.get('who',  ['foreign'])[0]).lower()
        if who not in ('foreign', 'trust', 'dealer'):
            who = 'foreign'
        side = (qs.get('side', ['buy'])[0]).lower()
        n    = min(int(qs.get('n', ['30'])[0] or 30), 100)
        today = taipei_today()
        # v2：快取列含 dealer；舊 v1 無自營商欄不可再用
        key = f'instrank:v2:{today.strftime("%Y%m%d")}'
        cached = _cache.get(key)
        rows_data = None
        if cached is not None:
            rows_data = json.loads(cached)
        else:
            # 往前找最近有資料的交易日；欄位對齊 chip_api（避免外資自營商誤中）
            import chip_api as _ca
            _rank_deadline = time.monotonic() + 45.0   # 逐日往前試探的總預算
            for back in range(0, 7):
                if time.monotonic() >= _rank_deadline:
                    print('[inst-rank] T86 probing budget exhausted')
                    break
                dd = (today - timedelta(days=back)).strftime('%Y%m%d')
                try:
                    url = f'https://www.twse.com.tw/rwd/zh/fund/T86?date={dd}&selectType=ALLBUT0999&response=json'
                    req = urllib.request.Request(url, headers=YF_HEADERS)
                    with urllib.request.urlopen(req, timeout=8) as resp:
                        d = json.loads(resp.read())
                    if d.get('stat') not in ('OK', 'ok'):
                        continue
                    fields = d.get('fields') or []
                    raw = d.get('data') or []
                    i_code = next((i for i, f in enumerate(fields) if '證券代號' in f), 0)
                    i_name = next((i for i, f in enumerate(fields) if '證券名稱' in f), 1)
                    parsed = []
                    for r in raw:
                        code = str(r[i_code]).strip()
                        if not code:
                            continue
                        parsed.append({
                            'code': code,
                            'name': str(r[i_name]).strip(),
                            'foreign': _ca._col(fields, r,
                                                '外陸資買賣超股數(不含外資自營商)',
                                                '外陸資買賣超股數', '外陸資'),
                            'trust':   _ca._col(fields, r, '投信買賣超股數', '投信'),
                            'dealer':  _ca._t86_dealer(fields, r),
                        })
                    rows_data = {'date': dd, 'rows': parsed}
                    _cache.set(key, json.dumps(rows_data, ensure_ascii=False).encode(), ttl=1800)
                    break
                except Exception as e:
                    print(f'[inst-rank] T86 {dd} failed: {e}')
        if not rows_data:
            self._ok(json.dumps({'who': who, 'side': side, 'date': '', 'list': [], '_msg': 'T86 unavailable'}, ensure_ascii=False).encode())
            return
        field = who
        items = [x for x in rows_data['rows'] if x.get(field) is not None]
        items.sort(key=lambda x: x[field], reverse=(side == 'buy'))
        top = items[:n]
        # 連續天數；lots 單位：張（股/1000）
        for x in top:
            try:
                st = _chip_streak(x['code'])
                x['streak'] = st.get(field) if st else None
            except Exception:
                x['streak'] = None
            if x.get(field) is not None:
                x['lots'] = round(x[field] / 1000)
        self._ok(json.dumps({'who': who, 'side': side, 'date': rows_data['date'], 'list': top}, ensure_ascii=False).encode())

    def _handle_flash(self):
        """GET /flash?n=24&refresh=0 — 台／美公司重大訊息（上市櫃重訊＋美股新聞／8-K）。"""
        qs = parse_qs(urlparse(self.path).query)
        try:
            n = int((qs.get('n') or ['24'])[0])
        except Exception:
            n = 24
        force = (qs.get('refresh') or ['0'])[0] in ('1', 'true', 'yes')
        try:
            import market_flash as _mf
            out = _mf.build_flash(n=n, force=force)
        except Exception as e:
            print('[flash] handle', e)
            out = {'ok': False, 'error': str(e), 'items': []}
        self._ok(json.dumps(out, ensure_ascii=False).encode())

    def _handle_events(self):
        """事件行事曆 (v3.8 #1)：
           • 月營收：規則制——每月 10 日前公布上月營收（永遠可算）
           • 除權除息預告：TWSE 官方 TWT48U_ALL（上市）
           • 法說會：TWSE OpenAPI 法說會一覽（best-effort）
           ?code=2330 可只看單檔除權息。"""
        from datetime import date as _date, timedelta
        qs = parse_qs(urlparse(self.path).query)
        code = (qs.get('code', [''])[0]).removesuffix('.TWO').removesuffix('.TW').strip().upper()
        today = taipei_today()
        key = f'events:{today.strftime("%Y%m%d")}:{code}'
        c = _cache.get(key)
        if c is not None:
            self._ok(c); return
        out = {'date': today.strftime('%Y-%m-%d'), 'revenue': None, 'exDividend': [], 'conference': []}
        out['revenue'] = _revenue_deadline(today)
        ds = 'exchangeReport/TWT48U_ALL'
        arr = _openapi_lookup_list(ds)
        out['exDividend'] = _ex_dividend_rows(arr, code)
        meta = _openapi_meta.get(ds, {})
        out['exDividendSource'] = {'dataset': ds, 'url': _openapi_url(ds), 'scope': '上市',
                                  'status': meta.get('status', 'unavailable'),
                                  'fetchedAt': meta.get('fetchedAt'), 'sourceRows': len(arr)}
        body = json.dumps(out, ensure_ascii=False).encode()
        _cache.set(key, body, ttl=3600 if meta.get('status') == 'ok' else 60)
        self._ok(body)

    def _handle_sector_members(self):
        """官方上市產業分類成員，保留未成交、缺值與來源日。"""
        from datetime import datetime, timezone, timedelta
        from 類股成員 import build_tw_members, empty_payload
        qs = parse_qs(urlparse(self.path).query)
        market = (qs.get('market', qs.get('mkt', ['TW']))[0] or 'TW').strip().upper()
        sector = (qs.get('sector', [''])[0] or '').strip()
        if market not in ('TW', 'US'):
            self._err('市場僅支援 TW 或 US。', 400); return
        if not sector or len(sector) > 160:
            self._err('請提供有效的類股名稱。', 400); return
        if market == 'US':
            # 熱力圖的美股格子是 SPDR 產業 ETF；成員取 State Street 官方每日持股，行情沿用 Pulse 的批次報價。
            known = {symbol for symbol, _ in _US_SECTOR_ETFS}
            by_name = {name: symbol for symbol, name in _US_SECTOR_ETFS}
            by_name.update({name.split(' ')[0]: symbol for symbol, name in _US_SECTOR_ETFS})
            etf = sector.upper() if sector.upper() in known else by_name.get(sector)
            if not etf:
                out = empty_payload('US', sector, '尚無可核對的完整美股產業成員來源。')
                self._ok(json.dumps(out, ensure_ascii=False).encode()); return
            try:
                from 美股類股成員 import get_members
                from pulse_global import yf_batch_quotes
                out = dict(get_members(etf, yf_batch_quotes))
                out['sector'] = sector
            except Exception as error:
                print('[美股類股成員] 來源不可用：', type(error).__name__)
                out = empty_payload('US', sector, '美股產業 ETF 持股與報價暫時無法取得，請稍後重新整理。', ok=False)
            self._ok(json.dumps(out, ensure_ascii=False).encode()); return
        refresh = qs.get('refresh', qs.get('nocache', ['0']))[0] in ('1', 'true', 'yes')
        key = 'sector-members-source:v2:' + datetime.now(timezone(timedelta(hours=8))).strftime('%Y%m%d')
        try:
            raw = None if refresh else _cache.get(key)
            snapshot = json.loads(raw) if raw is not None else _fetch_day_movers(include_rows=True)
            if raw is None and snapshot.get('twseAvailable') and snapshot.get('classificationCount'):
                _cache.set(key, json.dumps(snapshot, ensure_ascii=False).encode(),
                           ttl=30 if snapshot.get('partial') or snapshot.get('sourceErrors') else 300)
            out = build_tw_members(snapshot, sector)
        except Exception as error:
            print('[類股成員] 來源不可用：', type(error).__name__)
            out = empty_payload('TW', sector, '類股個股資料暫時無法取得，請稍後重新整理。', ok=False)
        self._ok(json.dumps(out, ensure_ascii=False).encode())

    def _handle_sectors(self):
        """產業熱力圖：依市場切換資料來源
        v3.2 改版：
          • mkt=US → 11 個 SPDR Select Sector ETFs (XLE/XLF/XLK/XLV/XLY/XLP/XLI/XLB/XLU/XLRE/XLC)
          • mkt=TW → 先試 TWSE MI_INDEX；失敗時用 24 個代表性個股按類股分組（Yahoo 後備）
          • ?nocache=1 強制重抓
        """
        qs = parse_qs(urlparse(self.path).query)
        mkt = (qs.get('mkt', ['TW'])[0] or 'TW').upper()
        nocache = qs.get('nocache', ['0'])[0] == '1'

        if mkt == 'US':
            return self._handle_sectors_us(nocache=nocache)
        return self._handle_sectors_tw(nocache=nocache)

    # ── US: SPDR Select Sector ETFs（11 大產業）─────────────────
    def _handle_sectors_us(self, nocache=False):
        from datetime import date as _date
        key = f'sectors:US:{taipei_today().strftime("%Y%m%d")}'
        if not nocache:
            cached = _cache.get(key)
            if cached is not None:
                self._ok(cached); return
        sectors = []
        for sym, name in _US_SECTOR_ETFS:
            try:
                # 改 range=5d：用多根 K 線交叉驗證 Yahoo 落後狀況。
                # 原本 range=1d + chartPreviousClose 在 Yahoo 雙伺服器資料不同步時
                # 會把上上日 close 當「昨天」，算出錯誤 %。
                _, raw, _ = fetch_one(sym, rng='5d', interval='1d', nocache=nocache)
                d = json.loads(raw)
                res = (d.get('chart') or {}).get('result') or []
                if not res: continue
                r0 = res[0]
                meta = r0.get('meta') or {}
                ts = r0.get('timestamp') or []
                raw_closes = (r0.get('indicators',{}).get('quote') or [{}])[0].get('close') or []
                valid = [(ts[i], raw_closes[i]) for i in range(min(len(ts), len(raw_closes)))
                         if raw_closes[i] is not None and ts[i] is not None]
                if not valid: continue
                last_t, last_c = valid[-1]
                rmt = meta.get('regularMarketTime')
                rmp = meta.get('regularMarketPrice')
                # Yahoo 日線落後修正：rmt 比 last K 晚 > 20h → rmp 是今天、last_c 是昨天
                if (rmt and rmp is not None and isinstance(rmp,(int,float)) and rmp > 0
                        and rmt - last_t > 20 * 3600):
                    cur, prev = float(rmp), float(last_c)
                else:
                    cur = float(last_c)
                    prev = float(valid[-2][1]) if len(valid) >= 2 else (meta.get('chartPreviousClose') or meta.get('previousClose'))
                if cur is None or prev is None or prev == 0: continue
                chg = cur - prev
                pct = chg / prev * 100
                sectors.append({'name': name, 'close': float(cur), 'change': float(chg), 'changePct': float(pct), 'symbol': sym})
            except Exception as e:
                print(f'[sectors-us] {sym} failed: {e}')
        if sectors:
            try:
                import sector_flow as _sf_us
                flow = _sf_us.build_sector_flow(
                    sectors, market_scope='US_SECTOR_ETF_PROXY', source='Yahoo SPDR sector ETFs',
                    as_of=taipei_today().strftime('%Y-%m-%d'), proxy_basket=True)
                sectors = flow.get('rows') or sectors
            except Exception:
                flow = None
            body = json.dumps({'date': taipei_today().strftime('%Y-%m-%d'), 'market': 'US',
                               'source': 'Yahoo SPDR sector ETFs', 'sectorFlow': flow,
                               'sectors': sectors}, ensure_ascii=False).encode()
            _cache.set(key, body)
            self._ok(body)
        else:
            self._ok(json.dumps({'date': '', 'market': 'US', 'sectors': [], '_msg': 'SPDR ETFs all failed'}, ensure_ascii=False).encode())

    # ── TW: TWSE MI_INDEX → Yahoo 代理股後備 ───────────────────
    def _tw_sectors_prev_session(self, date_str, parse_rows, url_templates):
        """前一交易日的官方類股漲跌（TWSE MI_INDEX IND，與當日同一來源與解析）。

        快取優先；官方回覆「無資料」才視為非交易日往前找，抓取或解析失敗就停止，不往前猜。
        結果依資料日記住：找到後不再重抓，失敗或查無時 10 分鐘後才重試。"""
        import sector_flow as _sf
        now = time.time()
        memo = _SECTORS_PREV_SESSION.get(date_str)
        if memo and (memo[1].get('status') == 'found' or now - memo[0] < _SECTORS_PREV_RETRY_SECONDS):
            return memo[1]

        def fetch_day(day):
            cached = _cache.get(f'sectors:{day}')
            if cached is not None:
                obj = json.loads(cached)
                if _tw_sectors_body_complete(obj, day):
                    return obj['sectors']
            last_error = None
            for tmpl in url_templates:
                try:
                    req = urllib.request.Request(tmpl.format(date=day), headers=YF_HEADERS)
                    with urllib.request.urlopen(req, timeout=4) as resp:
                        payload = json.loads(resp.read())
                except (OSError, ValueError) as exc:
                    last_error = exc
                    continue
                rows = parse_rows(payload) if isinstance(payload, dict) else []
                if rows:
                    return rows
                stat = str((payload or {}).get('stat') or '') if isinstance(payload, dict) else ''
                if stat and stat.upper() != 'OK':
                    return []  # 官方確認當日無資料（非交易日）
                last_error = ValueError(f'無法解析 {day} 的類股表（stat={stat or "空"}）')
            raise last_error or ValueError(f'{day} 沒有可用回應')

        result = _sf.find_prev_session(date_str, fetch_day, max_calendar_days=7, budget_seconds=8.0)
        if result['status'] != 'found':
            log_once(f'sectors-prev-session-{date_str}',
                     f'[sectors] 前一交易日類股漲跌不可用（{result["status"]}）：{result.get("error") or "七日內查無交易日"}')
        _SECTORS_PREV_SESSION[date_str] = (now, result)
        while len(_SECTORS_PREV_SESSION) > 16:
            _SECTORS_PREV_SESSION.pop(next(iter(_SECTORS_PREV_SESSION)))
        return result

    def _handle_sectors_tw(self, nocache=False):
        from datetime import date as _date, timedelta
        qs = parse_qs(urlparse(self.path).query)
        nocache = qs.get('nocache', ['0'])[0] == '1'

        def parse_twse_indices(raw_json):
            """從 TWSE MI_INDEX 回應抓出類股指數 list。
            傳回 [{name, close, change, changePct, industry}, ...]，找不到回 []。"""
            import sector_flow as _sf_parse
            try:
                data = json.loads(raw_json) if isinstance(raw_json, (bytes, bytearray, str)) else raw_json
            except Exception:
                return []
            tables = data.get('tables') or []
            for t in tables:
                title = t.get('title', '') or ''
                fields = t.get('fields', []) or []
                rows = t.get('data', []) or []

                # 1) title 嚴格比對：類 + (指數|漲跌)
                strict_match = ('類' in title) and ('指數' in title or '漲跌' in title)
                # 2) 寬鬆比對：≥ 20 行 + 首欄文字含「類」或「指數」(典型 ~30 個 TWSE 類股)
                loose_match = False
                if not strict_match and len(rows) >= 20 and rows:
                    first = rows[0]
                    if isinstance(first, list) and first:
                        cell = str(first[0] or '')
                        if '類' in cell or '指數' in cell:
                            loose_match = True
                # 3) fields 比對：必須有「收盤」與「漲跌」欄
                fields_ok = (
                    any('收盤' in f for f in fields) and
                    any('漲跌' in f for f in fields)
                )
                if not (strict_match or loose_match) or not fields_ok:
                    continue

                idx_name = 0
                idx_close = next((i for i,f in enumerate(fields) if '收盤' in f), 1)
                idx_chg   = next((i for i,f in enumerate(fields) if ('漲跌' in f) and ('幅' not in f) and ('%' not in f)), 2)
                idx_pct   = next((i for i,f in enumerate(fields) if '%' in f or '幅' in f), 3)
                out_list = []
                for row in rows:
                    try:
                        name = (row[idx_name] or '').strip()
                    except Exception:
                        continue
                    if not name:
                        continue
                    # 過濾：必須是類股指數（非單一股票）。判斷：名稱含「類」或「指數」
                    if '類' not in name and '指數' not in name:
                        continue
                    try:
                        close = float(str(row[idx_close]).replace(',','').replace(' ','').replace('--',''))
                    except Exception:
                        continue
                    try:
                        chg = float(str(row[idx_chg]).replace(',','').replace(' ','').replace('--','0'))
                    except Exception:
                        chg = 0.0
                    try:
                        pct_raw = str(row[idx_pct]).replace(',','').replace('%','').replace(' ','').replace('--','0')
                        # TWSE 偶有 "+1.23" 帶正號 / 或 "(1.23)" 表負，都吃掉
                        pct_raw = pct_raw.lstrip('+').strip('()')
                        pct = float(pct_raw) if pct_raw else 0.0
                    except Exception:
                        pct = 0.0
                    if close is None:
                        continue
                    out_list.append({
                        'name': name.replace('類指數', '').replace('指數', '').strip(),
                        'close': close,
                        'change': chg,
                        'changePct': pct,
                        # 大盤、主題、槓桿反向與合併類標 False：畫面與計分只用單一產業，列本身保留給類股歷史的 RS20 基準。
                        'industry': _sf_parse.is_twse_industry_index(name),
                    })
                if out_list:
                    return out_list
            return []

        urls_template = [
            'https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?date={date}&type=IND&response=json',
            'https://www.twse.com.tw/exchangeReport/MI_INDEX?date={date}&type=IND&response=json',
        ]

        for back in range(7):
            d = taipei_today() - timedelta(days=back)
            date_str = d.strftime('%Y%m%d')
            key = f'sectors:{date_str}'

            if not nocache:
                cached = _cache.get(key)
                if cached is not None:
                    try:
                        obj = json.loads(cached)
                        if _tw_sectors_body_complete(obj, date_str):
                            self._ok(cached); return
                    except Exception:
                        pass

            sectors = []
            last_err = None
            for tmpl in urls_template:
                try:
                    url = tmpl.format(date=date_str)
                    req = urllib.request.Request(url, headers=YF_HEADERS)
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        raw = resp.read()
                    sectors = parse_twse_indices(raw)
                    if sectors:
                        print(f'[sectors] OK date={date_str} via {tmpl.split("?")[0][-20:]} -> {len(sectors)} sectors')
                        break
                except Exception as e:
                    last_err = str(e)
                    continue
            if not sectors and last_err:
                print(f'[sectors] {date_str} all endpoints failed: {last_err}')

            if sectors:
                try:
                    import sector_flow as _sf_tw
                    flow = _sf_tw.build_sector_flow(
                        sectors, market_scope='TWSE', source='TWSE MI_INDEX IND',
                        as_of=f'{date_str[:4]}-{date_str[4:6]}-{date_str[6:]}')
                    sectors = flow.get('rows') or sectors
                except Exception:
                    flow = None
                industry_rev_pack = None
                try:
                    import industry_revenue as _ir_sectors
                    _ir_agg = _ir_sectors.get_aggregate()
                    sectors = _ir_sectors.attach_sector_revenue(sectors, _ir_agg)
                    if _ir_agg.get('ok'):
                        industry_rev_pack = {
                            'periodLabel': _ir_agg.get('periodLabel'),
                            'market': _ir_agg.get('market'),
                            'yoyLeaders': _ir_agg.get('yoyLeaders'),
                            'yoyLaggards': _ir_agg.get('yoyLaggards'),
                            'note': _ir_agg.get('note'),
                            'sourceCoverage': _ir_agg.get('sourceCoverage'),
                            'coverageLabel': _ir_agg.get('coverageLabel'),
                            'source': _ir_agg.get('source'),
                        }
                except Exception as _ir_sec_exc:
                    print('[sectors] industry revenue', _ir_sec_exc)
                prev_session = self._tw_sectors_prev_session(date_str, parse_twse_indices, urls_template)
                if prev_session.get('status') == 'found':
                    import sector_flow as _sf_prev
                    sectors = _sf_prev.attach_prev_session_change(
                        sectors, prev_session.get('rows'), prev_session_date=prev_session.get('date'))
                out = {'date': date_str, 'source': 'TWSE MI_INDEX IND',
                       'sectorFlow': flow, 'sectors': sectors,
                       'industryRevenue': industry_rev_pack,
                       'prevSession': {'date': prev_session.get('date') if prev_session.get('status') == 'found' else None,
                                       'status': prev_session.get('status'),
                                       'source': 'TWSE MI_INDEX IND'}}
                body = json.dumps(out, ensure_ascii=False).encode()
                _cache.set(key, body)
                self._ok(body)
                return

        # ── TWSE 7 天都失敗 → Yahoo 後備：用代表性個股按類股分組算平均 ──
        print('[sectors-tw] TWSE failed for 7 days, falling back to Yahoo proxy stocks')
        try:
            yahoo_sectors = self._fetch_tw_sectors_via_yahoo(nocache=nocache)
            if yahoo_sectors:
                from datetime import date as _date
                try:
                    import sector_flow as _sf_proxy
                    flow = _sf_proxy.build_sector_flow(
                        yahoo_sectors, market_scope='TW_PROXY_BASKET', source='yahoo-proxy',
                        as_of=taipei_today().strftime('%Y-%m-%d'), proxy_basket=True)
                    yahoo_sectors = flow.get('rows') or yahoo_sectors
                except Exception:
                    flow = None
                out = {
                    'date': taipei_today().strftime('%Y-%m-%d'),
                    'market': 'TW',
                    'sectors': yahoo_sectors,
                    'sectorFlow': flow,
                    '_source': 'yahoo-proxy',
                }
                body = json.dumps(out, ensure_ascii=False).encode()
                _cache.set(f'sectors:TW:yahoo:{taipei_today().strftime("%Y%m%d")}', body)
                self._ok(body)
                return
        except Exception as e:
            print(f'[sectors-tw] Yahoo fallback also failed: {e}')

        body = json.dumps({'date': '', 'market': 'TW', 'sectors': [], '_msg': 'TWSE + Yahoo both failed'}, ensure_ascii=False).encode()
        self._ok(body)

    # ── Yahoo 後備：24 個代表性個股按類股分組 ─────────────────────
    # 每個類股取 2~3 檔代表股，等權平均當作該類漲跌
    TW_SECTOR_PROXIES = {
        '半導體':     ['2330', '2454', '2303'],     # 台積電 / 聯發科 / 聯電
        '電子下游':   ['2317', '2382', '2308'],     # 鴻海 / 廣達 / 台達電
        '金融':       ['2882', '2891', '2884'],     # 國泰金 / 中信金 / 玉山金
        '食品':       ['1216', '1227'],             # 統一 / 佳格
        '塑膠':       ['1301', '1303', '1326'],     # 台塑 / 南亞 / 台化
        '鋼鐵':       ['2002', '2027'],             # 中鋼 / 大成鋼
        '紡織纖維':   ['1402', '1476'],             # 遠東新 / 儒鴻
        '電機機械':   ['1503', '1504'],             # 士電 / 東元
        '化學':       ['1722', '1707'],             # 台肥 / 葡萄王
        '生技醫療':   ['1795', '6446', '1762'],     # 美時 / 藥華藥 / 中化生
        '航運':       ['2603', '2609', '2615'],     # 長榮 / 陽明 / 萬海
        '汽車':       ['2207', '2204'],             # 和泰車 / 中華
        '營建':       ['2548', '2545'],             # 華固 / 皇翔
        '觀光':       ['2727', '2731'],             # 王品 / 雄獅
        '電信':       ['2412', '3045'],             # 中華電 / 台灣大
        '油電燃氣':   ['6505', '9918', '9926'],     # 台塑化 / 欣天然 / 新海
        '玻璃陶瓷':   ['1802', '1815'],             # 台玻 / 富喬
        '造紙':       ['1903', '1904'],             # 士紙 / 正隆
        '橡膠':       ['2105', '2104'],             # 正新 / 中橡
        '貿易百貨':   ['2912', '2915'],             # 統一超 / 潤泰全
    }

    def _fetch_tw_sectors_via_yahoo(self, nocache=False):
        """用 Yahoo Finance 抓代表性個股，按類股分組算等權平均漲跌 %。
        失敗的代表股自動跳過；類股至少要有 1 檔成功才回傳。"""
        out_sectors = []
        for sector_name, codes in self.TW_SECTOR_PROXIES.items():
            pct_list = []
            close_sum = 0.0; close_n = 0
            for code in codes:
                sym = code + '.TW'
                try:
                    # 改 range=5d 並用 last K vs rmt 對齊判斷（同 sectors-us 修法）
                    _, raw, _ = fetch_one(sym, rng='5d', interval='1d', nocache=nocache)
                    d = json.loads(raw)
                    res = (d.get('chart') or {}).get('result') or []
                    if not res: continue
                    r0 = res[0]
                    meta = r0.get('meta') or {}
                    ts = r0.get('timestamp') or []
                    raw_closes = (r0.get('indicators',{}).get('quote') or [{}])[0].get('close') or []
                    valid = [(ts[i], raw_closes[i]) for i in range(min(len(ts), len(raw_closes)))
                             if raw_closes[i] is not None and ts[i] is not None]
                    if not valid: continue
                    last_t, last_c = valid[-1]
                    rmt = meta.get('regularMarketTime')
                    rmp = meta.get('regularMarketPrice')
                    if (rmt and rmp is not None and isinstance(rmp,(int,float)) and rmp > 0
                            and rmt - last_t > 20 * 3600):
                        cur, prev = float(rmp), float(last_c)
                    else:
                        cur = float(last_c)
                        prev = float(valid[-2][1]) if len(valid) >= 2 else (meta.get('chartPreviousClose') or meta.get('previousClose'))
                    if cur is None or prev is None or prev == 0: continue
                    pct_list.append((cur - prev) / prev * 100)
                    close_sum += float(cur); close_n += 1
                except Exception as e:
                    print(f'[sectors-tw/yahoo] {sym} fail: {e}')
                    continue
            if pct_list:
                avg_pct = sum(pct_list) / len(pct_list)
                avg_close = close_sum / close_n if close_n else 0
                out_sectors.append({
                    'name': sector_name,
                    'close': round(avg_close, 2),
                    'change': round(avg_close * avg_pct / 100, 2),
                    'changePct': round(avg_pct, 2),
                    'proxies': codes,
                })
        return out_sectors

    # ── Screener: built-in TW Top-200 + filter on candles ─────
    _TW_TOP200 = [
        # Top 50 weighted
        '2330','2317','2454','2308','2382','2412','2881','6505','1303','2882','2891','2002','3711','1301',
        '2886','2884','2885','5871','3045','2887','2890','2912','1216','2603','2618','5876','3034','5880',
        '2880','2207','2883','1101','1102','2892','9910','2379','2474','1326','2105','2357','1402','2395',
        '6669','2615','1605','3008','2227','2345','2049','2027',
        # Top 51-150 popular
        '6770','3231','3037','2376','2376','3036','3231','6781','5269','5283','2049','2891','8046','3653',
        '6488','6679','3661','3037','6770','2376','3035','8210','6770','3023','6789','2049','2376',
        # Add common ETFs to scan too
        '0050','0056','00878','00919','00929','00939','00940','00713','00891','00892','006208',
    ]

    def _handle_screener_get(self):
        """GET /screener — 產業清單 + 宇集檔數（掃描頁／焦點掃描的產業下拉）。"""
        try:
            _uni = _get_tw_universe()
        except Exception:
            _uni = []
        try:
            _sec = sorted(set(_get_tw_sectors().values()))
        except Exception:
            _sec = []
        out = {'symbolCount': len(_uni) or len(set(self._TW_TOP200)), 'sectors': _sec}
        self._ok(json.dumps(out, ensure_ascii=False).encode())

    def _focus_score(self, i):
        """多訊號組合 → (買分, 買訊號[], 空分, 空訊號[])。焦點掃描用:綜合趨勢/動能/量價/RSI。"""
        c = i.get('close'); chg = i.get('changePct') or 0
        s5, s20, s60 = i.get('sma5'), i.get('sma20'), i.get('sma60')
        s20p, s60p = i.get('sma20_prev'), i.get('sma60_prev')
        rsi = i.get('rsi14'); vr = i.get('volRatio') or 0
        h20, l20 = i.get('high20'), i.get('low20')
        buy, short, bs, ss = [], [], 0.0, 0.0
        if s5 and s20 and s60 and s5 > s20 > s60: bs += 2; buy.append('多頭排列')
        if s60 and c > s60: bs += 1; buy.append('站上季線')
        if s20 and s60 and s20p and s60p and s20p <= s60p and s20 > s60: bs += 2; buy.append('20/60金叉')
        if h20 and c > h20 and vr > 1.3: bs += 2; buy.append('帶量突破月高')
        if vr > 1.5 and chg > 0: bs += 1.5; buy.append('帶量上漲')
        if rsi and 50 <= rsi <= 70: bs += 1; buy.append('RSI轉強')
        if rsi and rsi < 35 and s60 and c > s60: bs += 1; buy.append('超賣反彈')
        if s60 and s60p and abs(c - s60) / s60 < 0.025 and s60 > s60p: bs += 1; buy.append('回測季線撐')
        if s5 and s20 and s60 and s5 < s20 < s60: ss += 2; short.append('空頭排列')
        if s60 and c < s60: ss += 1; short.append('跌破季線')
        if s20 and s60 and s20p and s60p and s20p >= s60p and s20 < s60: ss += 2; short.append('20/60死叉')
        if l20 and c < l20 and vr > 1.3: ss += 2; short.append('帶量破月低')
        if vr > 1.5 and chg < 0: ss += 1.5; short.append('帶量下跌')
        if rsi and rsi > 72 and chg < 0: ss += 1.5; short.append('過熱回落')
        return bs, buy, ss, short

    # 美股焦點掃描流動池（約 180 檔：權值／各產業龍頭；全市場 5k+ 不適合即時 Yahoo 全掃）
    _US_FOCUS_UNIVERSE = [
        'AAPL', 'MSFT', 'NVDA', 'AMZN', 'GOOGL', 'GOOG', 'META', 'TSLA', 'AVGO', 'BRK-B',
        'JPM', 'V', 'MA', 'UNH', 'XOM', 'LLY', 'JNJ', 'WMT', 'PG', 'HD',
        'ORCL', 'COST', 'ABBV', 'BAC', 'KO', 'MRK', 'CVX', 'PEP', 'CRM', 'AMD',
        'TMO', 'CSCO', 'ACN', 'LIN', 'MCD', 'ABT', 'WFC', 'IBM', 'GE', 'PM',
        'CAT', 'TXN', 'NOW', 'INTU', 'QCOM', 'VZ', 'AMAT', 'ISRG', 'DIS', 'SPGI',
        'BKNG', 'UBER', 'GS', 'AXP', 'MS', 'BLK', 'ADP', 'PGR', 'SYK', 'TJX',
        'NEE', 'LOW', 'HON', 'UNP', 'PFE', 'RTX', 'CMCSA', 'T', 'SCHW', 'BA',
        'PLD', 'ETN', 'C', 'PANW', 'BMY', 'DE', 'ADI', 'LRCX', 'MDT', 'SBUX',
        'GILD', 'CB', 'MMC', 'SO', 'VRTX', 'FI', 'REGN', 'AMT', 'BSX', 'DUK',
        'EQIX', 'SHW', 'KLAC', 'CI', 'MO', 'CME', 'WM', 'CDNS', 'SNPS', 'MCK',
        'PH', 'ICE', 'ZTS', 'ITW', 'EOG', 'CL', 'BDX', 'CSX', 'SLB', 'USB',
        'EQT', 'APD', 'MSI', 'WELL', 'HCA', 'EMR', 'NOC', 'FCX', 'PNC', 'MAR',
        'CTAS', 'ORLY', 'AJG', 'AON', 'NXPI', 'FDX', 'GM', 'F', 'NKE', 'ROP',
        'CARR', 'PCAR', 'PSX', 'AFL', 'TRV', 'COF', 'DHI', 'LEN', 'OXY', 'MPC',
        'VLO', 'DAL', 'UAL', 'LMT', 'GD', 'CRWD', 'SNOW', 'SHOP', 'SQ', 'PYPL',
        'COIN', 'HOOD', 'RBLX', 'ABNB', 'DKNG', 'ROKU', 'ZM', 'DOCU', 'NET', 'DDOG',
        'MU', 'INTC', 'SMCI', 'ARM', 'PLTR', 'ANET', 'DELL', 'HPE', 'HPQ', 'NTAP',
        'XLE', 'XLF', 'XLK', 'XLV', 'XLY', 'XLP', 'XLI', 'XLB', 'XLU', 'XLRE', 'XLC',
        'SPY', 'QQQ', 'IWM', 'DIA', 'ARKK',
    ]

    _FOCUS_TTL_SEC = 180
    _FOCUS_CACHE = FocusScanCache(ttl_sec=_FOCUS_TTL_SEC)

    def _us_focus_name_map(self):
        try:
            import universe as _uni
            data = _uni.load() or {}
            return data.get('us') or {}
        except Exception:
            return {}

    def _focus_scan_pool(self, yf_by_code, mkt, name_map):
        """平行抓 Yahoo K 線 → _calc_ind + _focus_score；使用獨立掃描池避免排擠即時報價。"""
        buy, short, scanned = [], [], 0
        items = list(yf_by_code.items())
        chunk_size = max(
            1, getattr(_scan_pool, 'status', lambda: {})().get('maxInFlight', len(items) or 1)
        )
        for start_idx in range(0, len(items), chunk_size):
            futures = {}
            for code, yf in items[start_idx:start_idx + chunk_size]:
                fut = _scan_pool.submit(fetch_one, yf)
                if fut is not None:
                    futures[fut] = code
            for fut in as_completed(futures):
                code = futures[fut]
                try:
                    sym, data, _ = fut.result()
                except Exception:
                    continue
                if not data:
                    continue
                try:
                    res = (json.loads(data).get('chart', {}).get('result', [{}])[0])
                    ts = res.get('timestamp') or []
                    q = (res.get('indicators', {}).get('quote') or [{}])[0]
                    meta = res.get('meta', {})
                    if len(ts) < 70:
                        continue
                    rc = q.get('close') or []; rh = q.get('high') or []; rl = q.get('low') or []; rv = q.get('volume') or []
                    closes, highs, lows, vols, tv = [], [], [], [], []
                    for k in range(min(len(ts), len(rc))):
                        cc = rc[k]
                        if cc is None:
                            continue
                        closes.append(cc)
                        highs.append(rh[k] if k < len(rh) and rh[k] is not None else cc)
                        lows.append(rl[k] if k < len(rl) and rl[k] is not None else cc)
                        vols.append(rv[k] if k < len(rv) and rv[k] is not None else 0)
                        tv.append(ts[k])
                    if len(closes) < 70:
                        continue
                    rmt = meta.get('regularMarketTime'); rmp = meta.get('regularMarketPrice')
                    if rmt and isinstance(rmp, (int, float)) and rmp > 0 and tv and rmt - tv[-1] > 20 * 3600:
                        sv = sum(vols[-5:]) / 5 if len(vols) >= 5 else 0
                        closes.append(float(rmp)); highs.append(float(rmp)); lows.append(float(rmp)); vols.append(sv)
                    scanned += 1
                    ind = self._calc_ind(closes, highs, lows, vols)
                    bscore, bsig, sscore, ssig = self._focus_score(ind)
                    clean = str(code).removesuffix('.TWO').removesuffix('.TW')
                    name = (name_map.get(clean)
                            or meta.get('shortName')
                            or meta.get('symbol')
                            or clean)
                    base = {
                        'sym': clean,
                        'name': name,
                        'mkt': mkt,
                        'close': round(ind['close'], 2),
                        'changePct': round(ind['changePct'], 2),
                        'rsi14': round(ind['rsi14'], 1) if ind['rsi14'] else None,
                    }
                    if bscore >= 3 and bscore > sscore:
                        r = dict(base); r['score'] = round(bscore, 1); r['signals'] = bsig; buy.append(r)
                    elif sscore >= 3 and sscore > bscore:
                        r = dict(base); r['score'] = round(sscore, 1); r['signals'] = ssig; short.append(r)
                except Exception:
                    continue
        buy.sort(key=lambda x: (-x['score'], -(x['changePct'] or 0)))
        short.sort(key=lambda x: (-x['score'], (x['changePct'] or 0)))
        return buy, short, scanned

    def _handle_focus(self):
        """GET /focus?mkt=TW|US[&sector=…][&refresh=1]
           自動焦點掃描：同套 RSI/SMA 訊號組合，回最強做多／做空。
           TW=全台股普通股；US=流動權值／產業龍頭池（含 SPDR）。
           回 {ok, mkt, scanned, universe, buy:[…], short:[…]}。"""
        qs = parse_qs(urlparse(self.path).query)
        mkt = (qs.get('mkt', ['TW'])[0] or 'TW').strip().upper()
        if mkt not in ('TW', 'US'):
            mkt = 'TW'
        sector = (qs.get('sector', [''])[0] or '').strip()
        refresh = (qs.get('refresh', [''])[0] or '').strip() in ('1', 'true', 'yes')
        if mkt == 'US' or sector in ('全部', 'all'):
            sector = ''
        cache_only = (qs.get('cacheOnly', [''])[0] or '').strip() in ('1', 'true', 'yes')
        if cache_only:
            payload = Handler._FOCUS_CACHE.peek((mkt, sector))
            if payload is None:
                payload = {'ok': True, 'mkt': mkt, 'buy': [], 'short': [], 'scan': None,
                           'available': False, 'reason': '尚無有效的已完成掃描', 'cacheOnly': True}
            else:
                payload.update(available=True, cacheOnly=True)
            self._ok(json.dumps(payload, ensure_ascii=False).encode())
            return
        try:
            payload = Handler._FOCUS_CACHE.get_or_scan(
                (mkt, sector), lambda: self._build_focus(mkt, sector), force=refresh)
        except TimeoutError:
            self._err('同範圍焦點掃描仍在進行，請稍後重試。', 503)
            return
        except Exception as exc:
            print('[焦點掃描] 未完成：', type(exc).__name__)
            self._err('焦點掃描暫時無法完成，請稍後重試。', 503)
            return
        self._ok(json.dumps(payload, ensure_ascii=False).encode())

    def _build_focus(self, mkt, sector):
        """共用現有來源及評分；快取只在完整工作完成後發布。"""
        if mkt == 'US':
            codes = list(dict.fromkeys(self._US_FOCUS_UNIVERSE))
            yf_by_code = {c: c for c in codes}
            name_map = self._us_focus_name_map()
            universe_label = 'us_liquid'
        else:
            try:
                _uni = _get_tw_universe()
            except Exception:
                _uni = []
            codes = list(set(_uni or self._TW_TOP200))
            if sector and sector not in ('全部', 'all', ''):
                try:
                    smap = _get_tw_sectors()
                    want = _TECH_SECTORS if sector == '__TECH__' else {sector}
                    codes = [s for s in codes
                             if smap.get(str(s).removesuffix('.TWO').removesuffix('.TW')) in want]
                except Exception:
                    pass
            yf_by_code = {}
            for s in codes:
                c = str(s).removesuffix('.TWO').removesuffix('.TW')
                yf_by_code[c] = c + '.TW' if not str(s).endswith(('.TW', '.TWO')) else str(s)
            try:
                name_map = _get_tw_names()
            except Exception:
                name_map = {}
            universe_label = 'tw_all'

        buy, short, scanned = self._focus_scan_pool(yf_by_code, mkt, name_map)
        payload = {
            'ok': True,
            'mkt': mkt,
            'scanned': scanned,
            'universe': universe_label,
            'poolSize': len(yf_by_code),
            'buy': buy[:20],
            'short': short[:20],
        }
        return payload

    def _handle_bars(self):
        """只讀指定市場日線；補抓由選定標的更新流程明示觸發。"""
        try:
            qs = parse_qs(urlparse(self.path).query)
            sym = qs.get('sym', [''])[0].strip()
            market = qs.get('market', ['TW'])[0].strip()
            if not _re.fullmatch(r'[A-Za-z0-9^.=\-]{1,24}', sym) or market not in ('TW', 'US'):
                self._err('股票代號或市場無效', 400); return
            code = sym.removesuffix('.TW').removesuffix('.TWO') if market == 'TW' else sym
            import datastore
            from K線事件 import freshness
            with datastore.read_snapshot() as conn:
                rows = datastore.get_bars_bulk([code], market=market, connection=conn)[code]
                status = freshness(conn, code) if market == 'TW' else {'status': '未核對最新交易日', 'fresh': False}
            candles = [dict(zip(('time','open','high','low','close','volume'), row)) for row in rows]
            self._ok(json.dumps({'sym': code, 'market': market, 'candles': candles, 'freshness': status,
                                 'cacheOnly': True, 'missing': [] if rows else ['daily_bars']}, ensure_ascii=False, allow_nan=False).encode())
        except Exception as exc:
            self._err('本機日線讀取失敗：' + type(exc).__name__, 503)

    def _handle_kline_events(self):
        try:
            qs = parse_qs(urlparse(self.path).query)
            code = qs.get('sym', ['2330'])[0].strip().removesuffix('.TW').removesuffix('.TWO')
            if not _re.fullmatch(r'[0-9A-Z]{4,7}', code):
                self._err('台股代號無效', 400); return
            import datastore
            from K線事件 import report
            result = report(datastore.DB_PATH, code, qs.get('asOf', [None])[0],
                            period=qs.get('range', ['3y'])[0], start_date=qs.get('start', [None])[0])
            self._ok(json.dumps(result, ensure_ascii=False, allow_nan=False).encode())
        except ValueError as exc:
            self._err(str(exc), 400)
        except Exception as exc:
            print('[kline-events] 研究讀取失敗：', type(exc).__name__)
            self._err('事件資料尚未完整建立，請檢查日線品質狀態', 503)

    def _handle_universe(self):
        """GET /universe → 全台股+美股 code↔name lookup(權威判市場 / 補名 / 驗存在)。讀快取,缺則建。"""
        try:
            import universe
            self._ok(json.dumps(universe.load(), ensure_ascii=False).encode())
        except Exception as e:
            self._err('universe failed: ' + str(e), 500)

    def _handle_universe_refresh(self):
        """POST /universe/refresh → 重抓 TWSE/TPEx/ETF + NASDAQ directory,更新快取。回 counts(新上市即時收錄)。"""
        try:
            import universe
            data = universe.build()
            self._ok(json.dumps({'ok': True, 'updated': data.get('updated'),
                                 'counts': data.get('counts')}, ensure_ascii=False).encode())
        except Exception as e:
            self._err('universe refresh failed: ' + str(e), 500)

    def _handle_datasources(self):
        """GET /datasources → 資料源管理表(每源:提供者/可靠度/最後更新/筆數)。"""
        try:
            import datasources
            self._ok(json.dumps(datasources.list_sources(), ensure_ascii=False).encode())
        except Exception as e:
            self._err('datasources failed: ' + str(e), 500)

    def _handle_datasource_refresh(self):
        """POST /datasource/refresh body:{id, density?, dense?, step?, years?} → 一鍵更新該來源。"""
        try:
            body = read_json_body(self, max_bytes=16 * 1024)
            import datasources
            step = body.get('step')
            years = body.get('years')
            try:
                step = int(step) if step not in (None, '') else None
            except Exception:
                step = None
            try:
                years = int(years) if years not in (None, '') else None
            except Exception:
                years = None
            source_id = (body.get('id') or '').strip()
            result = datasources.refresh(
                source_id,
                density=body.get('density'),
                dense=body.get('dense'),
                step=step,
                years=years,
                symbols=body.get('symbols'),
            )
            if source_id == 'db':
                self._respond_daily_cache_result(result)
            else:
                self._ok(json.dumps(result, ensure_ascii=False).encode())
        except BodyReadError as e:
            self._err(str(e), e.status)
        except ValueError as e:
            self._err(str(e), 400)
        except Exception as e:
            self._err('datasource refresh failed: ' + str(e), 500)

    def _respond_daily_cache_result(self, result):
        """新舊日線入口共用佇列接受／拒收契約。"""
        if not result.get('ok'):
            message = result.get('error') or ('已有日線更新進行中，請等待完成或取消'
                                             if result.get('reason') == 'busy' else '日線更新未接受')
            self._err(message, 503 if result.get('reason') in ('queue_full', 'queue_error') else 409)
            return
        self._ok(json.dumps(result, ensure_ascii=False).encode())

    def _handle_notify(self):
        """v4.0: POST /notify  body:{text, subject?} → 用 alert_config 的 Telegram/Email 寄出
           (把 AI 副駕分析等留存,不會關掉就消失)。回 {ok, results}。"""
        try:
            body = read_json_body(self, max_bytes=64 * 1024)
        except BodyReadError as e:
            self._err(str(e), e.status); return
        if not alert_daemon:
            self._err('alert 模組未載入', 500); return
        text = (body.get('text') or '').strip()
        if not text:
            self._err('text 為空', 400); return
        try:
            cfg = alert_daemon.load_config()
            ok, results = alert_daemon.notify(cfg, text, body.get('subject') or 'Stock Terminal AI 副駕')
            self._ok(json.dumps({'ok': ok, 'results': results}, ensure_ascii=False).encode())
        except Exception as e:
            self._err('notify failed: ' + str(e), 500)



    def _handle_chain_momentum(self):
        """v4.0: POST /chain-momentum  body:{stages:[{stage,codes:[...]}]}
           → 每段 5/20/60 日動能(讀本機 DB)+ 領漲成分股。台股紅漲綠跌。"""
        try:
            body = read_json_body(self, max_bytes=256 * 1024)
        except BodyReadError as e:
            self._err(str(e), e.status); return
        stages = body.get('stages') or []
        if not stages:
            self._err('no stages', 400); return
        import datastore
        allcodes = []
        for st in stages:
            allcodes += [str(c) for c in (st.get('codes') or [])]
        bulk = datastore.get_bars_bulk(list(set(allcodes)))
        names = _get_tw_names()

        def ret(rows, n):
            if not rows or len(rows) <= n:
                return None
            c0 = rows[-1 - n][4]; c1 = rows[-1][4]
            return (c1 / c0 - 1) * 100 if c0 else None

        out = []
        for st in stages:
            codes = [str(c) for c in (st.get('codes') or [])]
            per = []
            for c in codes:
                rows = bulk.get(c)
                r20 = ret(rows, 20)
                if r20 is not None:
                    per.append((c, ret(rows, 5), r20, ret(rows, 60)))
            if not per:
                out.append({'stage': st.get('stage'), 'n': 0}); continue

            def avg(i):
                vals = [p[i] for p in per if p[i] is not None]
                return round(sum(vals) / len(vals), 2) if vals else None
            leaders = sorted(per, key=lambda p: p[2], reverse=True)[:2]
            out.append({
                'stage': st.get('stage'), 'n': len(per),
                'mom5': avg(1), 'mom20': avg(2), 'mom60': avg(3),
                'leaders': [{'code': l[0], 'name': names.get(l[0]) or l[0], 'ret20': round(l[2], 2)} for l in leaders],
            })
        # 近 8 週輪動軌跡:每週各段平均報酬 → 當週領漲段(資金輪動到哪一段)
        rotation = []
        for w in range(7, -1, -1):                 # 由最舊(前7週)到本週
            start = -(w + 1) * 5
            end = (-w * 5) if w > 0 else None
            best, bestret = None, None
            for st in stages:
                rs = []
                for c in [str(x) for x in (st.get('codes') or [])]:
                    rows = bulk.get(c)
                    if not rows or len(rows) < (w + 1) * 5 + 1:
                        continue
                    seg = rows[start:end] if end is not None else rows[start:]
                    if len(seg) < 2 or not seg[0][4]:
                        continue
                    rs.append((seg[-1][4] / seg[0][4] - 1) * 100)
                if rs:
                    m = sum(rs) / len(rs)
                    if bestret is None or m > bestret:
                        bestret, best = m, st.get('stage')
            rotation.append({'week': '本週' if w == 0 else ('前%d週' % w),
                             'stage': best, 'ret': round(bestret, 1) if bestret is not None else None})
        self._ok(json.dumps({'stages': out, 'rotation': rotation}, ensure_ascii=False).encode())

    def _handle_portfolio(self):
        """計算三種來源的投組風險；手動情境只使用既有保存行情。"""
        try:
            body = read_json_body(self, max_bytes=128 * 1024)
        except BodyReadError as e:
            self._err(str(e), e.status); return
        holdings = body.get('holdings')
        if holdings is None:
            if body.get('portfolioKind') == 'simulation':
                self._err('手動情境必須提供完整標的與權重，不能由代號清單推定等權', 400); return
            symbols = body.get('symbols') or []
            if not isinstance(symbols, list):
                self._err('標的清單必須為陣列', 400); return
            holdings = [{'sym': s, 'weight': 1} for s in symbols]
        payload, error = self._decision_payload({
            'holdings': holdings, 'portfolioKind': body.get('portfolioKind'),
        })
        if error:
            self._err(error, 400); return
        holdings = payload['holdings']
        portfolio_kind = payload['portfolioKind']
        if not holdings:
            self._err('投組輸入沒有完整標的與權重', 400); return
        try:
            import portfolio, datastore
            codes = [str(h.get('sym', '')).removesuffix('.TWO').removesuffix('.TW') for h in holdings]
            refresh_codes = [] if portfolio_kind == 'simulation' else [x for x in codes if x] + ['^TWII']
            for c in refresh_codes:   # 保留既有實際持倉／觀察池回補行為；情境不新增來源請求。
                try:
                    r = datastore.get_bars(c)
                    if not r or len(r) < 80:
                        receipt = {}
                        f = datastore.fetch_yahoo_daily(c, 'TW', '5y', receipt_out=receipt)
                        if f:
                            datastore.upsert_bars(c, 'TW', f, source='Yahoo Finance', ingest_receipt=receipt)
                except Exception:
                    pass
            sectors = self._decision_saved_sector_map() if portfolio_kind == 'simulation' else _get_tw_sectors()
            names = dict(_TW_NAMES.get('map') or {}) if portfolio_kind == 'simulation' else _get_tw_names()
            out = portfolio.compute(holdings, sectors_map=sectors, names_map=names)
            out.update(kind=portfolio_kind, viewScope='personal', persistence='ephemeral',
                       label={'actual': '實際持倉', 'observation_pool': '觀察池',
                              'simulation': '情境模擬（手動權重，非實際持倉）'}[portfolio_kind])
            if portfolio_kind == 'simulation':
                out['premise'] = '依使用者手動假設與既有歷史資料計算；缺少行情不自動回補'
            self._ok(json.dumps(out, ensure_ascii=False).encode())
        except Exception as e:
            self._err('portfolio failed: ' + str(e), 500)

    def _decision_saved_sector_map(self):
        """手動情境沿用已載入的分類；沒有分類時不觸發來源更新。"""
        return dict(_TW_SECTORS.get('map') or {})

    def _decision_sector_map(self):
        """DecisionRoutesMixin hook：沿用既有 code→產業單一來源。"""
        return _get_tw_sectors()

    def _calc_ind(self, closes, highs, lows, vols):
        n = len(closes)
        import indicators as _ind

        def sma(p, idx):
            return _ind.sma(closes, p, idx)
        rsi = _ind.rsi_wilders(closes, 14)
        # Vol ratio
        v5 = sum(vols[-5:]) / 5 if len(vols) >= 5 else 0
        v20 = sum(vols[-20:]) / 20 if len(vols) >= 20 else 0
        volRatio = v5/v20 if v20 > 0 else 0
        return {
            'close': _round_px(closes[-1]), 'prev': closes[-2] if n >= 2 else None,
            'changePct': (closes[-1] - closes[-2])/closes[-2]*100 if n >= 2 else 0,
            'sma5': sma(5, n-1), 'sma20': sma(20, n-1), 'sma60': sma(60, n-1),
            'sma5_prev': sma(5, n-2), 'sma60_prev': sma(60, n-2),
            'sma20_prev': sma(20, n-2), 'rsi14': rsi, 'volRatio': volRatio,
            'high20': max(highs[-21:-1]) if len(highs) >= 21 else None,
            'high60': max(highs[-61:-1]) if len(highs) >= 61 else None,
            'low20': min(lows[-21:-1]) if len(lows) >= 21 else None,
            'low60': min(lows[-61:-1]) if len(lows) >= 61 else None,
        }

    def _handle_etf_reason(self):
        """POST /etf-reason — ETF 異動 AI 一句話原因推導 (v3.9 P5)。
           body: {apiKey, code, name, etfs:[...], action, sharesDelta, weightDelta}
           伺服器補基本面(月營收YoY/三率)做上下文，呼叫 Anthropic 回一句話。"""
        try:
            body = read_json_body(self, max_bytes=64 * 1024)
        except BodyReadError as e:
            self._err(str(e), e.status); return
        api_key = (body.get('apiKey') or '').strip() or _load_ai_key()
        if not api_key:
            self._err('apiKey required', 400); return
        code = (body.get('code') or '').strip().upper()
        etfs = body.get('etfs') or []
        action = body.get('action') or '加碼'
        # 補基本面
        fund_txt = ''
        try:
            from 台股基本面 import load_revenue, load_income
            rev = load_revenue(code, _openapi_lookup, _mops_monthly_revenue) or {}
            inc = load_income(code, _openapi_lookup) or {}
            yoy, gm, nm = rev.get('yoyPct'), inc.get('grossMargin'), inc.get('netMargin')
            parts = []
            if rev:
                parts.append(f'月營收期別 {rev.get("periodLabel") or rev.get("period") or "未知"}；'
                             f'來源 {rev.get("sourceName") or rev.get("source") or "未知"}；'
                             f'出表日 {rev.get("sourceDate") or "未附"}；'
                             f'較舊期 {"是" if rev.get("priorPeriod") else "否"}')
            if yoy is not None: parts.append(f'該月營收YoY {yoy}%')
            if inc:
                parts.append(f'財報期別 {inc.get("period") or "未知"}；'
                             f'來源 {inc.get("sourceName") or inc.get("source") or "未知"}；'
                             f'出表日 {inc.get("sourceDate") or "未附"}')
            if gm is not None: parts.append(f'該期毛利率 {gm}%')
            if nm is not None: parts.append(f'該期淨利率 {nm}%')
            fund_txt = '、'.join(parts) if parts else '(基本面資料暫缺)'
        except Exception:
            fund_txt = '(基本面資料暫缺)'
        prompt = (
            f'你是台股研究分析師。請用「一句話」(繁體中文、40字內、有觀點)解讀為何近期有主動型 ETF '
            f'{action} 個股 {code}。\n'
            f'相關 ETF：{("、".join(map(str, etfs)) or "多檔主動ETF")}\n'
            f'{code} 目前取得的公開基本面：{fund_txt}\n'
            f'資料限制：最新公開資料，未保留歷史當時可得版本；不同期別不得當成同日證據，缺值不得推估。\n'
            f'{action}幅度：約 {body.get("sharesDelta", "?")} 股 / 權重變化 {body.get("weightDelta", "?")}%\n'
            f'要求：以代號為準，若不確定公司名稱就只用代號，嚴禁臆測；'
            f'僅描述有資料支持的可能線索，不可推定 ETF 的實際動機；只回一句話，不要前綴。'
        )
        try:
            text, _ = _anthropic_messages(
                api_key, [{'role': 'user', 'content': prompt}], max_tokens=300,
            )
            self._ok(json.dumps({'ok': True, 'reason': text, 'fund': fund_txt}, ensure_ascii=False).encode())
        except urllib.error.HTTPError as e:
            self._err(f'Anthropic HTTP {e.code}: ' + e.read().decode('utf-8', 'replace')[:300], 502)
        except Exception as e:
            self._err('etf-reason failed: ' + str(e), 500)


    def _read_json_body(self, max_bytes=256 * 1024, expected_type=dict):
        return read_json_body(self, max_bytes=max_bytes, expected_type=expected_type)

    def _alert_status(self):
        if not alert_daemon:
            self._err('alert daemon unavailable', 503); return
        self._ok(json.dumps(alert_daemon.status(), ensure_ascii=False).encode())

    def _alert_get_rules(self):
        if not alert_daemon:
            self._err('alert daemon unavailable', 503); return
        try:
            rules, revision = alert_daemon.rules_snapshot()
            self._ok(json.dumps(rules, ensure_ascii=False).encode(), headers={'ETag': revision})
        except (alert_daemon.StoreCorruptError, ValueError, OSError) as exc:
            self._err('警報規則讀取失敗：' + type(exc).__name__, 503)

    def _alert_post_rules(self):
        if not alert_daemon:
            self._err('alert daemon unavailable', 503); return
        try:
            rules = self._read_json_body(max_bytes=1024 * 1024, expected_type=list)
            if not isinstance(rules, list):
                self._err('rules must be a list', 400); return
            revision = alert_daemon.save_rules(rules, expected_revision=self.headers.get('If-Match'))
            self._ok(json.dumps({'ok': True, 'count': len(rules)}).encode(), headers={'ETag': revision})
        except BodyReadError as e:
            self._err(str(e), e.status)
        except alert_daemon.RulesConflictError as e:
            self._err(str(e), 409)
        except ValueError as e:
            self._err(str(e), 400)
        except Exception as e:
            self._err('save rules failed: ' + str(e), 500)

    def _alert_get_config(self):
        if not alert_daemon:
            self._err('alert daemon unavailable', 503); return
        try:
            cfg = alert_daemon.load_config(strict=True)
        except (alert_daemon.StoreCorruptError, ValueError, OSError) as exc:
            self._err('警報設定讀取失敗：' + type(exc).__name__, 503)
            return
        # 遮蔽敏感欄位
        safe = json.loads(json.dumps(cfg))
        if safe.get('telegram', {}).get('bot_token'):
            safe['telegram']['bot_token'] = '***set***'
        if safe.get('email', {}).get('app_password'):
            safe['email']['app_password'] = '***set***'
        self._ok(json.dumps(safe, ensure_ascii=False).encode())

    def _alert_post_config(self):
        if not alert_daemon:
            self._err('alert daemon unavailable', 503); return
        try:
            incoming = self._read_json_body()
            cur = alert_daemon.update_config(incoming)
            if cur.get('enabled') and alert_daemon:
                alert_daemon.start()
            self._ok(json.dumps({'ok': True}).encode())
        except BodyReadError as e:
            self._err(str(e), e.status)
        except Exception as e:
            self._err('save config failed: ' + str(e), 500)

    def _alert_test(self):
        if not alert_daemon:
            self._err('alert daemon unavailable', 503); return
        try:
            cfg = alert_daemon.load_config()
            ok, results = alert_daemon.notify(cfg, '✅ Stock Terminal 測試推播 — 設定成功', '測試')
            self._ok(json.dumps({'ok': ok, 'results': results}, ensure_ascii=False).encode())
        except Exception as e:
            self._err('test push failed: ' + str(e), 500)

    def _etf_report_email(self):
        """POST /etf-report/email — 伺服器自建富文字 HTML 報表並用已設定 Email 寄出"""
        if not alert_daemon:
            self._err('alert daemon unavailable', 503); return
        try:
            mode = (self._read_json_body(max_bytes=4096) or {}).get('mode', 'full')
            # 自抓 /etf-delta
            # 直接呼叫 /etf-delta 背後的同一個計算函式，不再自我發 HTTP 佔用兩條伺服器執行緒。
            import etf_api
            etf_files = etf_api.list_etf_files()
            if len(etf_files) < 2:
                self._err(f'etf-delta error: need ≥2 history files; found {len(etf_files)}', 502); return
            delta = etf_api.compute_etf_delta(etf_files, None)
            if not delta or delta.get('error'):
                self._err('etf-delta error: ' + str((delta or {}).get('error') or 'delta compute failed'), 502); return
            delta['meta'] = {'history': etf_api.etf_history_status()}
            subject = html = text = None
            if etf_report:
                try:
                    subject, html = etf_report.build_report_html(delta, mode)
                    text = etf_report.build_report_text(delta)
                except Exception:
                    html = None
            if not html:
                # etf_report 不可用(打包已排除 pandas/matplotlib / dev 未裝)→ 純 stdlib 報表。
                # 絕不再寄原始 JSON。
                import etf_report_lite
                subject, html, text = etf_report_lite.build(delta, mode)
            cfg = alert_daemon.load_config()
            ok, msg = alert_daemon.push_email(cfg, subject, text, html=html)
            if ok:
                alert_daemon._log('ETF report emailed: ' + subject)
            self._ok(json.dumps({'ok': ok, 'results': {'email': msg}}, ensure_ascii=False).encode())
        except BodyReadError as e:
            self._err(str(e), e.status)
        except Exception as e:
            self._err('email report failed: ' + str(e), 500)

    def _txf_fnum(self, d, *keys):
        for k in keys:
            v = (d or {}).get(k)
            if v not in (None, '', '-'):
                try:
                    return float(str(v).replace(',', '').replace('%', ''))
                except Exception:
                    pass
        return None

    def _txf_mis_session(self, market_type):
        """TAIFEX MIS 台指期近月：MarketType 0=日盤、1=夜盤。
           近月以成交量最大列為準（夜盤 QuoteList 常缺 CMonth）。"""
        url = 'https://mis.taifex.com.tw/futures/api/getQuoteList'
        payload = json.dumps({
            'MarketType': str(market_type), 'SymbolType': 'F', 'KindID': '1', 'CID': 'TXF',
            'ExpireMonth': '', 'RowSize': '全部', 'PageNo': '', 'SortColumn': '', 'AscDesc': 'A',
        }).encode('utf-8')
        req = urllib.request.Request(url, data=payload, method='POST', headers={
            'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0',
            'Origin': 'https://mis.taifex.com.tw', 'Referer': 'https://mis.taifex.com.tw/futures/',
        })
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
        rows = (data.get('RtData') or {}).get('QuoteList') or []
        if not rows:
            return None
        best, best_vol = None, -1.0
        for row in rows:
            last = self._txf_fnum(row, 'CLastPrice', 'CLast', 'LastPrice')
            if last is None:
                continue
            vol = self._txf_fnum(row, 'CTotalVolume') or 0.0
            if vol > best_vol:
                best, best_vol = row, vol
        if best is None:
            best = rows[0]
        price = self._txf_fnum(best, 'CLastPrice', 'CLast', 'LastPrice')
        prev = self._txf_fnum(best, 'CRefPrice', 'CYDClose', 'RefPrice')
        high = self._txf_fnum(best, 'CHighPrice')
        low = self._txf_fnum(best, 'CLowPrice')
        opn = self._txf_fnum(best, 'COpenPrice')
        amp = self._txf_fnum(best, 'CAmpRate')
        vol = self._txf_fnum(best, 'CTotalVolume')
        chg = self._txf_fnum(best, 'CDiffRate', 'DiffRate')
        if chg is None and price is not None and prev:
            chg = (price - prev) / prev * 100.0
        if amp is None and high is not None and low is not None and prev:
            amp = (high - low) / prev * 100.0
        change = None
        if price is not None and prev is not None:
            change = price - prev
        sess = 'night' if str(market_type) == '1' else 'day'
        as_of, reason = txf_timestamp_check(best.get('CDate'), best.get('CTime'), session=sess)
        stamp = {'CDate': best.get('CDate'), 'CTime': best.get('CTime')}
        if as_of is None:
            if price is None:
                return None
            # 價格有、時間戳驗證不過：不能把整筆報價丟掉（過去的做法會讓 Pulse／決策中心完全看不到
            # 夜盤台指期，而且沒有任何記錄）。保留價格，asOf 明確設為未知（不拿本機時間或請求日冒充），
            # 並標記 timeUnverified、留下原始 CDate/CTime 與原因。決策中心會因 asOf 未知而不採用它。
            _txf_note_unverified_stamp(sess, stamp, reason)
        return {
            'asOf': as_of, 'sourceDate': (as_of[:10] if as_of else None),
            'timeUnverified': as_of is None,
            'timeCheck': {'verified': as_of is not None, 'reason': reason, **stamp},
            'price': price, 'prevClose': prev, 'change': change,
            'changePct': (round(chg, 4) if chg is not None else None),
            'open': opn, 'high': high, 'low': low,
            'ampRate': (round(amp, 4) if amp is not None else None),
            'volume': vol, 'time': best.get('CTime') or '',
            'session': sess, 'sessionLabel': '夜盤' if sess == 'night' else '日盤',
            'name': best.get('DispCName') or best.get('CName') or '台指期近一',
            'source': 'taifex-mis-' + sess,
        }

    def _txf_yahoo_quote(self):
        """Yahoo TW 期貨頁 WTX&：成交/昨收/開高低 + 漲跌%。"""
        import re as _re2
        url = 'https://tw.stock.yahoo.com/quote/WTX%26'
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
            'Accept-Language': 'zh-TW,zh;q=0.9',
        })
        with urllib.request.urlopen(req, timeout=12) as resp:
            html = resp.read().decode('utf-8', 'replace')

        def span_num(label):
            m = _re2.search(
                label + r'</span>\s*<span[^>]*>\s*([0-9,]+\.?[0-9]*)\s*</span>',
                html,
            )
            if m:
                try:
                    return float(m.group(1).replace(',', ''))
                except Exception:
                    return None
            # 去標籤備援
            txt = _re2.sub(r'<[^>]+>', ' ', html).replace('\xa0', ' ')
            m2 = _re2.search(label + r'[^\d\-]{0,12}([\d,]+\.\d{2})', txt)
            if m2:
                try:
                    return float(m2.group(1).replace(',', ''))
                except Exception:
                    return None
            return None

        price = span_num('成交')
        prev = span_num('昨收')
        opn = span_num('開盤')
        high = span_num('最高')
        low = span_num('最低')
        txt = _re2.sub(r'<[^>]+>', ' ', html).replace('\xa0', ' ')
        mpct = _re2.search(r'漲幅[^\d\-]{0,12}([\d.]+)\s*%', txt)
        pctmag = float(mpct.group(1)) if mpct else None
        chg = None
        if price is not None and prev:
            chg = (price - prev) / prev * 100.0
        elif pctmag is not None and price is not None and prev:
            chg = pctmag * (1 if price >= prev else -1)
        if price is None:
            return None, {
                'price_label_hit': price, 'prev_label_hit': prev,
                'has_成交': '成交' in txt, 'has_昨收': '昨收' in txt,
            }
        amp = None
        if high is not None and low is not None and prev:
            amp = (high - low) / prev * 100.0
        change = (price - prev) if (price is not None and prev is not None) else None
        return {
            'price': price, 'prevClose': prev, 'change': change,
            'changePct': (round(chg, 4) if chg is not None else None),
            'open': opn, 'high': high, 'low': low,
            'ampRate': (round(amp, 4) if amp is not None else None),
            'volume': None, 'time': '',
            'session': None, 'sessionLabel': None,
            'name': '台指期近一', 'source': 'yahoo-tw',
        }, None

    def _txf_is_night_hours(self):
        """台指期夜盤時段（台北）：15:00–05:00。"""
        try:
            from datetime import datetime, timezone, timedelta
            tw = datetime.now(timezone(timedelta(hours=8)))
            hm = tw.hour * 100 + tw.minute
            return hm >= 1500 or hm < 500
        except Exception:
            return False

    def _txf_now(self):
        from datetime import datetime, timezone, timedelta
        return datetime.now(timezone(timedelta(hours=8)))

    def _txf_mis_cached(self, market_type):
        """_txf_mis_session 的短暫快取（成功 15 秒、失敗 5 秒），供 /market/snapshot 使用。

        snapshot 每次請求都連線 TAIFEX MIS 兩次且沒有熔斷；/txf 有 20 秒快取、/twindex 有 15 秒快取（審查 QB-08）。
        失敗也快取，來源異常時才不會每次請求都等滿 10 秒逾時。"""
        key = f'txfmis:{market_type}'

        def cached():
            hit = _cache.get(key)
            if hit is None:
                return False, None
            error, value = hit
            if error:
                raise RuntimeError(error)
            return True, value

        found, value = cached()
        if found:
            return value
        # 同一場次同時未命中時只讓一個請求連線，其餘等它的結果（成功或失敗）；否則冷啟動或快取到期時
        # 每個請求都各連一次，來源逾時時每個請求都等滿 10 秒。
        with _TXF_MIS_LOCKS[str(market_type)]:
            found, value = cached()
            if found:
                return value
            try:
                value = self._txf_mis_session(market_type)
            except Exception as exc:
                _cache.set(key, (str(exc) or type(exc).__name__, None), ttl=5)
                raise
            _cache.set(key, (None, value), ttl=15)
            return value

    @staticmethod
    def _txf_fill_from_yahoo(primary, yahoo):
        """MIS 缺欄時以 Yahoo 補開高低與振幅；昨收也缺時補昨收，並用 MIS 價格重算漲跌。

        Yahoo 的漲跌是它自己的價格減昨收，與 MIS 價格不同步；不能直接搬進以 MIS 價格為主的報價（審查 QB-04）。"""
        if not yahoo:
            return
        for k in ('open', 'high', 'low', 'ampRate'):
            if primary.get(k) is None and yahoo.get(k) is not None:
                primary[k] = yahoo[k]
        if primary.get('prevClose') is None and yahoo.get('prevClose'):
            primary['prevClose'] = yahoo['prevClose']
            primary['referenceSource'] = 'yahoo'   # 昨收不是 MIS 的結算價，標示要跟著改（審查 QB-02）
            if primary.get('price') is not None:
                primary['change'] = primary['price'] - primary['prevClose']
                primary['changePct'] = round(primary['change'] / primary['prevClose'] * 100.0, 4)
        if primary.get('source') and yahoo.get('source'):
            primary['source'] = yahoo['source'] + '+' + primary['source']

    def _handle_txf(self):
        """台指期近一(含夜盤波動) — Yahoo TW + TAIFEX MIS 日/夜盤。
           回 {ok, price, prevClose, change, changePct, open, high, low, ampRate,
               volume, session, sessionLabel, time, name, source, night:{...}}。
           night 永遠附夜盤近月 OHLC/振幅，供夜盤面板「台指期夜盤波動」。"""
        key = f'txf:{int(time.time() // 20)}'   # 20s 快取
        c = _cache.get(key)
        if c is not None:
            self._ok(c); return

        debug = {}
        yahoo = None
        try:
            yahoo, ydbg = self._txf_yahoo_quote()
            if ydbg:
                debug['yahoo'] = ydbg
        except Exception as e:
            debug['yahoo_error'] = str(e)

        night = None
        day = None
        try:
            night = self._txf_mis_session(1)
        except Exception as e:
            debug['taifex_night_error'] = str(e)
        try:
            day = self._txf_mis_session(0)
        except Exception as e:
            debug['taifex_day_error'] = str(e)

        # 主報價：與 /market/snapshot 同一個場次選擇（依已核實的時間戳取較新者；時間無法比較時夜盤時段用夜盤）。
        # 過去以「Yahoo 價≈夜盤收盤 ±0.05%」判定夜盤，日盤開盤附近會選到過期夜盤（審查 D-02）。
        night_ok = bool(night and night.get('price') is not None)
        day_ok = bool(day and day.get('price') is not None)
        chosen = _pulse_orchestration.txf_for_snapshot(
            {'ok': True, **day} if day_ok else None, night if night_ok else None, self._txf_now())
        primary = None
        if night_ok and (not day_ok or chosen is night):
            primary = dict(night)
            self._txf_fill_from_yahoo(primary, yahoo)
        elif day_ok:
            primary = dict(day)
            self._txf_fill_from_yahoo(primary, yahoo)
        elif yahoo and yahoo.get('price') is not None:
            primary = dict(yahoo)
            primary['session'] = 'night' if self._txf_is_night_hours() else 'day'
            primary['sessionLabel'] = '夜盤' if primary['session'] == 'night' else '日盤'

        if primary is None:
            self._ok(json.dumps(
                {'ok': False, 'error': '兩來源皆無法解析', 'debug': debug},
                ensure_ascii=False,
            ).encode())
            return

        # 夜盤波動區塊：優先 MIS 夜盤；若無則主報價已是夜盤時複用
        night_block = None
        src_night = night if (night and night.get('price') is not None) else None
        if src_night is None and primary.get('session') == 'night':
            src_night = primary
        if src_night is not None:
            night_block = {
                'price': src_night.get('price'),
                'prevClose': src_night.get('prevClose'),
                'change': src_night.get('change'),
                'changePct': src_night.get('changePct'),
                'open': src_night.get('open'),
                'high': src_night.get('high'),
                'low': src_night.get('low'),
                'ampRate': src_night.get('ampRate'),
                'volume': src_night.get('volume'),
                'time': src_night.get('time') or '',
                'asOf': src_night.get('asOf'), 'sourceDate': src_night.get('sourceDate'),
                'timeUnverified': bool(src_night.get('timeUnverified')),
                'timeCheck': src_night.get('timeCheck'),
                'session': 'night',
                'sessionLabel': '夜盤',
                'source': src_night.get('source') or 'taifex-mis-night',
            }

        out = {
            'ok': True,
            'price': primary.get('price'),
            'prevClose': primary.get('prevClose'),
            'change': primary.get('change'),
            'changePct': primary.get('changePct'),
            'open': primary.get('open'),
            'high': primary.get('high'),
            'low': primary.get('low'),
            'ampRate': primary.get('ampRate'),
            'volume': primary.get('volume'),
            'time': primary.get('time') or '',
            'asOf': primary.get('asOf'), 'sourceDate': primary.get('sourceDate'),
            'timeUnverified': bool(primary.get('timeUnverified')),
            'timeCheck': primary.get('timeCheck'),
            'session': primary.get('session') or ('night' if self._txf_is_night_hours() else 'day'),
            'sessionLabel': primary.get('sessionLabel') or (
                '夜盤' if (primary.get('session') or '') == 'night' else '日盤'
            ),
            'name': primary.get('name') or '台指期近一',
            'source': primary.get('source') or 'unknown',
            'night': night_block,
        }
        # MIS 的參考價是結算價；昨收若由 Yahoo 補入或主報價只來自 Yahoo，就不是結算價（審查 QB-02）。
        from_mis = 'taifex-mis' in str(out.get('source') or '') and primary.get('referenceSource') != 'yahoo'
        out = attach_quote_contract(
            out, symbol='__TXF__', market='TW', session=out.get('session'),
            source=out.get('source'), reference_type='settlement' if from_mis else 'previous_close')
        body = json.dumps(out, ensure_ascii=False).encode()
        _cache.set(key, body)
        self._ok(body)

    def _stockfut_one(self, cid, m):
        """從整批快取 m 算單一個股期 {ok,price,changePct,現%,領先,session...}。"""
        def fnum(d, *keys):
            for k in keys:
                v = (d or {}).get(k)
                if v not in (None, '', '-'):
                    try: return float(str(v).replace(',', '').replace('%', ''))
                    except Exception: pass
            return None
        e = m.get(cid) or {}
        day_fut, day_spot, night_fut = e.get('dayFut'), e.get('daySpot'), e.get('nightFut')
        spot_prev = fnum(day_spot, 'CRefPrice', 'CYDClose')
        spot_last = fnum(day_spot, 'CLastPrice', 'CLast')
        spot_chg = fnum(day_spot, 'CDiffRate')
        if spot_chg is None and spot_last is not None and spot_prev:
            spot_chg = (spot_last - spot_prev) / spot_prev * 100
        nf_last = fnum(night_fut, 'CLastPrice', 'CLast')
        df_last = fnum(day_fut, 'CLastPrice', 'CLast')
        if nf_last is not None:
            fut_last, sess, frow = nf_last, 'night', night_fut
        elif df_last is not None:
            fut_last, sess, frow = df_last, 'day', day_fut
        else:
            fut_last, sess, frow = None, None, (day_fut or night_fut)
        fut_pct = None
        if fut_last is not None and spot_prev:
            fut_pct = (fut_last - spot_prev) / spot_prev * 100
        elif frow:
            fut_pct = fnum(frow, 'CDiffRate')
        lead = None if (fut_pct is None or spot_chg is None) else round(fut_pct - spot_chg, 2)
        return {'ok': fut_last is not None, 'cid': cid, 'price': fut_last,
                'prevClose': spot_prev, 'changePct': (round(fut_pct, 2) if fut_pct is not None else None),
                'name': (frow.get('DispCName') if frow else cid),
                'contract': str((frow or {}).get('SymbolID') or ''), 'session': sess,
                'spotPrice': spot_last, 'spotChangePct': (round(spot_chg, 2) if spot_chg is not None else None),
                'lead': lead, 'source': 'taifex-mis'}

    def _handle_stockfut(self):
        """個股期貨(含夜盤)即時報價 — TAIFEX MIS 整批(避免限流 520)。
           ?cid=CDF 回單一；?cids=CDF,DHF,... 回 {results:[...]}。
           日夜合併(夜盤近月-M 有成交→夜盤,否則日盤-F)，期%/現% 同昨收基準，領先=期%−現%。"""
        qs = parse_qs(urlparse(self.path).query)
        cids_raw = (qs.get('cids', [''])[0]).strip()
        cid = (qs.get('cid', [''])[0] or qs.get('code', [''])[0]).strip().upper()
        m = _mis_load_futures()
        if cids_raw:
            cids = [x.strip().upper() for x in cids_raw.split(',') if x.strip()]
            results = [self._stockfut_one(c, m) for c in cids]
            body = json.dumps({'ok': any(r['ok'] for r in results), 'results': results,
                               'loaded': len(m)}, ensure_ascii=False).encode()
            self._ok(body); return
        if not cid:
            self._err('cid or cids required (e.g. ?cid=CDF)', 400); return
        out = self._stockfut_one(cid, m)
        if not out.get('ok'):
            out['debug'] = {'loaded': len(m), 'hasCid': cid in m}
        self._ok(json.dumps(out, ensure_ascii=False).encode())

    def _handle_twindex(self):
        """台股大盤即時指數 (v3.8 修 Yahoo ^TWII 早盤落後一日 bug)：
           TWSE MIS 即時——加權 tse_t00.tw、櫃買 otc_o00.tw。
           回 {ok, indices:{t00:{price,prevClose,changePct}, o00:{...}}, source}。
           盤前/休市 z 可能為 '-' → price 回 None，前端就保留 Yahoo 值不覆寫。"""
        import re as _re3
        key = f'twindex:{int(time.time() // 15)}'   # 15s 快取
        c = _cache.get(key)
        if c is not None:
            self._ok(c); return
        out = {'ok': False, 'indices': {}, 'source': None}
        try:
            # 走共用 TrustedDataLayer(節流/熔斷/健檢) — 同 ^TWOII 改路由用的源
            out['indices'] = _twse_mis_index('tse_t00.tw|otc_o00.tw')
            out['ok'] = any(v.get('price') is not None for v in out['indices'].values())
            out['source'] = 'twse-mis'
            out['indices'] = {
                key: attach_quote_contract(
                    value, symbol=('^TWII' if key == 't00' else '^TWOII'),
                    market='TW', source=value.get('source') or out['source'])
                for key, value in out['indices'].items() if isinstance(value, dict)
            }
        except SourceBreakerOpen:
            out['error'] = 'twse-mis breaker open'
        except Exception as e:
            out['error'] = str(e)
        body = json.dumps(out, ensure_ascii=False).encode()
        if out['ok']:
            _cache.set(key, body)
        self._ok(body)

    def _handle_market_snapshot(self):
        """Single canonical source for the market headline surfaces."""
        key = f'market-snapshot:{int(time.time() // 10)}'   # 10 秒快取，避免每個畫面各打一次 MIS
        cached = _cache.get(key)
        if cached is not None:
            self._ok(cached); return
        try:
            indices = _twse_mis_index('tse_t00.tw|otc_o00.tw')
        except Exception:
            indices = {}
        night = day = None
        try:
            night = self._txf_mis_cached(1)
        except Exception as exc:
            log_once('market-snapshot-txf-night', '台指期夜盤查詢失敗：', exc=exc)
        try:
            day = self._txf_mis_cached(0)
        except Exception as exc:
            log_once('market-snapshot-txf-day', '台指期日盤查詢失敗：', exc=exc)
        # 與 /txf、Pulse 同一個場次選擇。過去夜盤清單有值就不查日盤，日盤時段 08:45–13:45 會給出前一晚的夜盤收盤。
        txf = _pulse_orchestration.txf_for_snapshot(
            {'ok': True, **day} if day and day.get('price') is not None else None,
            night if night and night.get('price') is not None else None, self._txf_now())
        out = market_snapshot(indices, txf)
        body = json.dumps(out, ensure_ascii=False).encode()
        if out.get('ok'):
            _cache.set(key, body, ttl=10)
        self._ok(body)

    def _handle_margin_ratio_backfill(self):
        """POST /margin_ratio/backfill — 背景回補歷史（full=1 從 2001 起）。"""
        try:
            body = read_json_body(self, max_bytes=4096)
        except BodyReadError as exc:
            self._err(str(exc), exc.status)
            return
        qs = parse_qs(urlparse(self.path).query)
        full = bool(body.get('full')) or (qs.get('full', ['0'])[0] in ('1', 'true'))
        max_days = body.get('max') or (qs.get('max', [None])[0])
        md = int(max_days) if max_days else None
        try:
            import margin_ratio as mr
            started = mr.start_background_backfill(full=full, max_days=md)
            m = mr.meta_summary()
            m['backfillStarted'] = bool(started)
            self._ok(json.dumps(m, ensure_ascii=False).encode('utf-8'))
        except Exception as e:
            self._err('margin backfill failed: ' + str(e), 500)

    def _handle_margin_ratio_refresh(self):
        """POST /margin_ratio/refresh — refresh the latest session only."""
        try:
            read_json_body(self, max_bytes=1024)
            import margin_ratio as mr
            mr.refresh_today(force=True)
            self._ok(json.dumps(mr.meta_summary(), ensure_ascii=False).encode('utf-8'))
        except BodyReadError as exc:
            self._err(str(exc), exc.status)
        except Exception as exc:
            self._err('margin refresh failed: ' + str(exc), 500)

    def _handle_margin_ratio(self):
        """GET /margin_ratio — read-only margin-maintenance metadata."""
        qs = parse_qs(urlparse(self.path).query)
        action = (qs.get('action', [''])[0] or '').strip().lower()
        if action:
            self._method_not_allowed('POST')
            return
        try:
            import margin_ratio as mr
            self._ok(json.dumps(mr.meta_summary(), ensure_ascii=False).encode('utf-8'))
        except Exception as e:
            self._err('margin_ratio failed: ' + str(e), 500)

    # ── 總經數據 (v3.9 P4) + MacroMicro 追蹤圖 (v4.1) ─────────
    def _handle_macro_backfill(self):
        """透過背景任務佇列（coalesce）排程融資比回補，避免重複啟動裸執行緒。"""
        from datetime import date
        import job_queue
        try:
            body = self._read_json_body(max_bytes=16 * 1024)
            qs = parse_qs(urlparse(self.path).query)
            start = str(body.get('start') or qs.get('start', ['2018-01-01'])[0])
            start_date = date.fromisoformat(start)
            step = max(1, int(body.get('step', qs.get('step', ['14'])[0])))
        except BodyReadError as exc:
            self._err(str(exc), exc.status)
            return
        except (TypeError, ValueError):
            self._err('回補起日須為 YYYY-MM-DD，步長須為整數。', 400)
            return

        def _run() -> dict:
            import macro_track as mt
            count = mt.backfill_margin_mix(start_date, step_days=step)
            _macro_cache_invalidate()
            print('[macro_track] 融資比回補完成', count)
            return {'count': count, 'start': start, 'step': step}

        try:
            queued = job_queue.submit(
                'macro-backfill-mix',
                _run,
                coalesce=True,
                meta={'start': start, 'step': step},
                timeout=600,
            )
        except job_queue.QueueFull as exc:
            self._err(str(exc), 429)
            return

        coalesced = bool(queued.get('skipped') or queued.get('coalesced'))
        payload = {
            'ok': True,
            'started': not coalesced,
            'queued': not coalesced,
            'coalesced': coalesced,
            'start': start,
            'step': step,
        }
        if coalesced:
            payload['reason'] = queued.get('reason') or 'running'
        job_info = queued.get('job')
        if isinstance(job_info, dict) and job_info.get('jobId'):
            payload['jobId'] = job_info['jobId']
        self._ok(json.dumps(payload, ensure_ascii=False).encode('utf-8'))

    def _handle_macro(self, series):
        from datetime import date as _date, timedelta as _td
        series = (series or '').strip()
        if series in ('refresh', 'backfill-mix', 'track/backfill-mix') or series.startswith('refresh/'):
            self._method_not_allowed('POST')
            return
        # /macro/charts — 多序列追蹤圖目錄
        if series in ('charts', 'track', 'track/list'):
            try:
                import macro_track as mt
                self._ok(json.dumps({'charts': mt.list_charts()}, ensure_ascii=False).encode()); return
            except Exception as e:
                self._err('macro charts list failed: ' + str(e), 500); return
        # /macro/chart/<ID> — 完整多序列
        if series.startswith('chart/') or series.startswith('track/'):
            cid = series.split('/', 1)[1].strip()
            qs = parse_qs(urlparse(self.path).query)
            yrs = qs.get('years', ['25'])[0]
            try:
                yrs = max(1, min(40, int(yrs)))
            except Exception:
                yrs = 25
            try:
                import macro_track as mt
                data = mt.get_chart(cid, years=yrs)
                self._ok(json.dumps(data, ensure_ascii=False).encode()); return
            except KeyError:
                self._err('unknown macro chart: ' + cid, 404); return
            except Exception as e:
                self._err('macro chart failed: ' + str(e), 500); return
        qs = parse_qs(urlparse(self.path).query)
        if series == '' or series == 'list':
            cat = [{'key': k, 'label': v['label'], 'unit': v.get('unit', ''), 'provider': v['p']}
                   for k, v in MACRO_SERIES.items()]
            try:
                import macro_track as mt
                charts = mt.list_charts()
            except Exception:
                charts = []
            self._ok(json.dumps({'series': cat, 'charts': charts,
                                 'economyKeys': list(MACRO_ECONOMY_KEYS)}, ensure_ascii=False).encode()); return
        if series == 'economy':
            yrs = qs.get('years', ['5'])[0]
            try:
                yrs = max(1, min(30, int(yrs)))
            except Exception:
                yrs = 5
            force = (qs.get('refresh') or ['0'])[0] in ('1', 'true', 'yes')
            try:
                snap = _macro_economy_snapshot(years=yrs, force_live=force)
            except Exception as e:
                print('[macro] economy', e)
                snap = {'ok': False, 'error': str(e), 'items': []}
            self._ok(json.dumps(snap, ensure_ascii=False).encode()); return
        spec = MACRO_SERIES.get(series)
        if not spec:
            self._err('unknown macro series: ' + series, 404); return
        yrs = qs.get('years', ['10'])[0]
        try:
            yrs = max(1, min(30, int(yrs)))
        except Exception:
            yrs = 10
        force = (qs.get('refresh') or ['0'])[0] in ('1', 'true', 'yes')
        today = _macro_today()
        ckey = f'{series}:{yrs}:{today.strftime("%Y%m%d")}'
        if not force:
            cached = _macro_cache.get(ckey)
            if cached:
                self._ok(cached); return
        try:
            out = _macro_payload(series, years=yrs, force_live=force)
            if not out.get('points') and spec.get('p') == 'twcpi':
                out['note'] = '主計總處 CPI 解析失敗。樣本：' + (_macro_debug.get('tw_cpi', '(無回應)'))
            if not out.get('points') and spec.get('p') == 'ndc':
                out['note'] = '國發會景氣信號解析失敗。樣本：' + (_macro_debug.get('tw_light', '(無回應)'))
        except Exception as e:
            out = {'series': series, 'label': spec['label'], 'unit': spec.get('unit', ''),
                   'points': [], 'source': None, 'note': '抓取失敗：' + str(e)}
        body = json.dumps(out, ensure_ascii=False).encode()
        if out.get('points') and not out.get('refreshError'):
            _macro_cache[ckey] = body       # 失敗的強制更新不可被後續一般請求當成「目前狀態」讀到
        self._ok(body)

    # ── 三合一選股 技術+基本面+籌碼 (v3.9 P4) ───────────────
    def _handle_screen3(self):
        try:
            body = read_json_body(self, max_bytes=512 * 1024)
        except BodyReadError as e:
            self._err(str(e), e.status); return
        if not isinstance(body, dict):
            self._err('選股條件必須是物件', 400); return
        research = body.get('research')
        if research is not None and not isinstance(research, dict):
            self._err('研究條件必須是物件', 400); return
        if research and 'enabled' in research and not isinstance(research['enabled'], bool):
            self._err('研究啟用欄位必須是布林值', 400); return
        if research and research.get('enabled'):
            self._handle_research_screen(body)
            return
        tech = body.get('tech') or {}
        fund = body.get('fund') or {}
        chip = body.get('chip') or {}
        try:
            _uni = _get_tw_universe()
        except Exception:
            _uni = []
        syms = list(set(body.get('symbols') or _uni or self._TW_TOP200))
        sector = (body.get('sector') or '').strip()
        if sector and sector not in ('全部', 'all', ''):
            try:
                smap = _get_tw_sectors()
                want = _TECH_SECTORS if sector == '__TECH__' else {sector}
                syms = [s for s in syms if smap.get(str(s).removesuffix('.TWO').removesuffix('.TW')) in want]
            except Exception as e:
                print('[screen3] sector filter failed:', e)

        def fnum(x):
            try: return float(x)
            except Exception: return None

        # ── 1) 技術面：平行抓 K 線 + _calc_ind，先篩出 survivors（使用獨立掃描池避免排擠即時報價）──
        survivors = []
        scan_pool = globals().get('_scan_pool', _pool)
        chunk_size = max(
            1, getattr(scan_pool, 'status', lambda: {})().get('maxInFlight', len(syms) or 1)
        )
        for start_idx in range(0, len(syms), chunk_size):
            futures = {}
            for s in syms[start_idx:start_idx + chunk_size]:
                fut = scan_pool.submit(fetch_one, s if s.endswith(('.TW', '.TWO')) else s + '.TW')
                if fut is not None:
                    futures[fut] = s
            for fut in as_completed(futures):
                sym, data, _ = fut.result()
                if not data:
                    continue
                try:
                    parsed = json.loads(data)
                    res = parsed.get('chart', {}).get('result', [{}])[0]
                    ts = res.get('timestamp') or []
                    q = (res.get('indicators', {}).get('quote') or [{}])[0]
                    meta = res.get('meta', {})
                    raw_c = q.get('close') or []
                    if len(ts) < 70:
                        continue
                    closes, highs, lows, vols = [], [], [], []
                    rh, rl, rv = q.get('high') or [], q.get('low') or [], q.get('volume') or []
                    for i in range(min(len(ts), len(raw_c))):
                        c = raw_c[i]
                        if c is None: continue
                        closes.append(c)
                        highs.append(rh[i] if i < len(rh) and rh[i] is not None else c)
                        lows.append(rl[i] if i < len(rl) and rl[i] is not None else c)
                        vols.append(rv[i] if i < len(rv) and rv[i] is not None else 0)
                    if len(closes) < 70:
                        continue
                    ind = self._calc_ind(closes, highs, lows, vols)
                    # 漲跌% 同樣改以官方昨收為基準(避免資料缺口/除權息造成離譜值)
                    _pc = _yf_prevclose(meta, allow_chart_prev=False)
                    if _pc and _pc > 0:
                        ind['changePct'] = round((closes[-1] - _pc) / _pc * 100, 2)
                    if not self._screen3_tech(tech, ind):
                        continue
                    survivors.append({
                        'sym': sym.removesuffix('.TWO').removesuffix('.TW'),
                        'name': _get_tw_names().get(sym.removesuffix('.TWO').removesuffix('.TW')) or meta.get('shortName') or meta.get('symbol') or sym,
                        'ind': ind,
                    })
                except Exception:
                    continue

        # 欄位補齊不由篩選是否啟用決定；缺值保留，篩選另行套用。
        from 三合一選股 import enrich_results
        records = []
        for row in survivors:
            ind = row['ind']
            records.append({'sym': row['sym'], 'name': row['name'], 'close': ind['close'],
                            'changePct': round(ind['changePct'], 2) if ind['changePct'] is not None else None,
                            'rsi14': round(ind['rsi14'], 1) if ind['rsi14'] is not None else None,
                            'volRatio': round(ind['volRatio'], 2) if ind['volRatio'] is not None else None})
        results = enrich_results(records, fund, chip, lookup=_openapi_lookup,
                                 monthly_revenue=_mops_monthly_revenue,
                                 database=str(data_paths.data_path('market.db', code_root=_BASE)),
                                 chip_history_path=CHIP_HISTORY_PATH,
                                 trace_path=str(data_paths.log_path('screen3.jsonl', code_root=_BASE)),
                                 trace_id=__import__('uuid').uuid4().hex)
        results.sort(key=lambda x: (x.get('changePct') is None, -(x.get('changePct') or 0), x['sym']))
        self._ok(json.dumps({'results': results[:80], 'scanned': len(syms),
                             'techPass': len(survivors), 'matched': len(results),
                             'calculationVersion': 'screen3-fields-2',
                             'scope': '排序僅作用目前顯示結果；財報為最新公開資料，並非歷史時點回測。'},
                            ensure_ascii=False, allow_nan=False).encode())

    def _screen3_tech(self, tech, i):
        """技術面條件 (全部需成立)。空條件 → 直接通過。"""
        if not i.get('close'):
            return False
        c = i['close']
        def has(k): return tech.get(k) not in (None, '', False)
        try:
            if tech.get('aboveSma20') and not (i.get('sma20') and c > i['sma20']): return False
            if tech.get('aboveSma60') and not (i.get('sma60') and c > i['sma60']): return False
            if tech.get('bullishAlign') and not (i.get('sma5') and i.get('sma20') and i.get('sma60')
                                                 and i['sma5'] > i['sma20'] > i['sma60']): return False
            if has('rsiMin') and not (i.get('rsi14') is not None and i['rsi14'] >= float(tech['rsiMin'])): return False
            if has('rsiMax') and not (i.get('rsi14') is not None and i['rsi14'] <= float(tech['rsiMax'])): return False
            if has('volRatioMin') and not (i.get('volRatio') and i['volRatio'] >= float(tech['volRatioMin'])): return False
            if tech.get('newHigh20') and not (i.get('high20') and c >= i['high20']): return False
        except Exception:
            return False
        return True

    # ── 畫線雲端記憶 (v3.9 P3) ─────────────────────────────
    def _handle_draw_get(self, sym):
        sym = unquote(sym or '')
        store = _load_draw_store()
        self._ok(json.dumps({'sym': sym, 'objects': store.get(sym, [])}, ensure_ascii=False).encode())

    def _handle_draw_post(self, sym):
        sym = unquote(sym or '')
        if not sym:
            self._err('missing sym', 400); return
        try:
            body = self._read_json_body(max_bytes=2 * 1024 * 1024, expected_type=(dict, list))
            objs = body.get('objects') if isinstance(body, dict) else body
            if not isinstance(objs, list):
                self._err('objects must be a list', 400); return
            with _draw_lock:
                store = _load_draw_store()
                if objs:
                    store[sym] = objs
                else:
                    store.pop(sym, None)
                _save_draw_store(store)
            self._ok(json.dumps({'ok': True, 'sym': sym, 'count': len(objs)}).encode())
        except BodyReadError as e:
            self._err(str(e), e.status)
        except Exception as e:
            self._err('save draw failed: ' + str(e), 500)

    # ── WATCH 後端偵測端點 (v3.8) ──────────────────────────
    def _watch_status(self):
        if not watch_daemon:
            self._err('watch daemon unavailable', 503); return
        self._ok(json.dumps(watch_daemon.status(), ensure_ascii=False).encode())

    def _watch_post_rules(self):
        if not watch_daemon:
            self._err('watch daemon unavailable', 503); return
        try:
            rules = self._read_json_body(max_bytes=1024 * 1024)
            if not isinstance(rules, dict):
                self._err('rules must be an object', 400); return
            watch_daemon.save_rules(rules)
            self._ok(json.dumps({'ok': True, 'count': len(rules)}).encode())
        except BodyReadError as e:
            self._err(str(e), e.status)
        except Exception as e:
            self._err('save watch rules failed: ' + str(e), 500)

    def _watch_post_config(self):
        if not (watch_daemon and alert_daemon):
            self._err('watch/alert daemon unavailable', 503); return
        try:
            inc = self._read_json_body(max_bytes=16 * 1024)
            update = {}
            if 'enabled' in inc:
                update['watch_enabled'] = bool(inc['enabled'])
            if 'poll_seconds' in inc:
                update['watch_poll_seconds'] = int(inc['poll_seconds'])
            cur = alert_daemon.update_config(update)
            if cur.get('watch_enabled'):
                watch_daemon.start()
            self._ok(json.dumps({'ok': True, 'watch_enabled': cur.get('watch_enabled')}).encode())
        except BodyReadError as e:
            self._err(str(e), e.status)
        except Exception as e:
            self._err('save watch config failed: ' + str(e), 500)

    def log_message(self, fmt, *args):
        pass  # silent

_pulse_updates = PulseUpdates()


def _build_pulse_update(job_id: str, guard) -> dict:
    """背景唯一發布者；重用既有 Pulse 編排與來源，不建立 HTTP 請求。"""
    adapter = Handler.__new__(Handler)
    raw = _pulse_orchestration.build_pulse_payload(adapter, '/pulse?refresh=1',
        job_id=job_id, publication_guard=guard)
    return json.loads(raw)


if __name__ == '__main__':
    os.chdir(_BASE)
    _boot_trace('boot begin exe=%s base=%s' % (sys.executable, _BASE))
    # 啟動服務前完成新增表格與升級備份，避免唯讀路徑依賴背景工作的執行先後。
    import datastore as _daily_store
    _daily_store.init_db()
    # Do NOT exit for tooling pythons — launchers pin absolute path instead.
    # Soft warn only so a mis-resolved PATH never becomes a hard product ban.
    if _is_tooling_python():
        _boot_trace('WARN tooling python (prefer pinned Stock Python via go.ps1): %s' % sys.executable)
        sys.stderr.write(
            '[warn] Running under tooling/agent python:\n'
            '       %s\n'
            '       Prefer: scripts\\go.ps1 (pins absolute Stock Python).\n'
            '       Server will still start.\n' % sys.executable
        )
        sys.stderr.flush()
    _probe0 = _pulse_layout_probe()
    _boot_trace('pulseLayout=%s' % json.dumps(_probe0, ensure_ascii=False))
    if _probe0.get('hasFourColPriority') or not _probe0.get('layoutAnchor'):
        _boot_trace('WARN pulse_v5.js is not tip 5col anchor — wrong tree / not pulled')
    try:
        import slog as _slog
        _slog.setup('INFO')
        _log = _slog.get_logger('server')
    except Exception:
        _log = None
    d = find_etf_dir()
    files = list_etf_files()
    # v5.0：脈動歷史庫 init + 背景增量同步（只 merge 新日）
    try:
        import pulse_history as _ph
        _ph.init_db()
        _ph.start_background_sync(days=40, force_full=False)
        _ph.start_daily_sync()
        _ph_msg = f'Pulse history DB: {_ph.DB_PATH} (background merge sync started)'
    except Exception as _phe:
        _ph_msg = f'Pulse history unavailable: {_phe}'
    _msg = (
        f'Stock Terminal v5.0 tip UX: http://{HOST}:{PORT}/#pulse\n'
        f'Python: {sys.executable}\n'
        f'Layout: {_probe0.get("layoutAnchor")} / {_probe0.get("layoutContract")}\n'
        f'Workers: {MAX_WORKERS}  |  LRU cache: {LRU_MAX} symbols (ttl={getattr(_cache, "_ttl", "?")}s)\n'
        f'ETF delta path: {d or "NOT FOUND — set ETF_DELTA_PATH in server.py"}\n'
        f'ETF history files: {len(files)}\n'
        f'{_ph_msg}\n'
        f'Bind: {HOST}:{PORT} (loopback only — housekeeping)'
    )
    if _log:
        for line in _msg.split('\n'):
            _log.info(line)
    else:
        print(_msg)
    if alert_daemon:
        try:
            _ac = alert_daemon.load_config()
            if _ac.get('enabled'):
                alert_daemon.start()
                print('[alert] daemon started (poll %ss)' % _ac.get('poll_seconds', 60))
            else:
                print('[alert] daemon idle (enable in alert_config.json or UI)')
            if watch_daemon and _ac.get('watch_enabled'):
                watch_daemon.start()
                print('[watch] daemon started (poll %ss)' % _ac.get('watch_poll_seconds', 300))
            if _ac.get('stock_signal_push') in ('digest', 'realtime'):
                import signal_digest as _sd
                _sd.start()
                print('[stock-signal] push daemon started (%s)' % _ac.get('stock_signal_push'))
        except Exception as _e:
            print('[alert] start failed:', _e)
    if getattr(sys, 'frozen', False):
        # 打包成 app 時:啟動後自動開 tip 總覽（#pulse）；絕不開無 hash 舊圖表殼
        try:
            import webbrowser
            threading.Timer(1.4, lambda: webbrowser.open(f'http://{HOST}:{PORT}/#pulse')).start()
        except Exception:
            pass
    # H0：只聽 loopback，避免 18432 暴露到區網／公網
    if HOST not in ('127.0.0.1', 'localhost', '::1'):
        raise RuntimeError('ST_HOST must remain loopback; expose ST through the private web gateway')
    import decision_context as _pulse_decision
    _http_server = ThreadingHTTPServer((HOST, PORT), Handler)
    try:
        if not _pulse_updates.start(_build_pulse_update, _pulse_decision.latest_pulse,
                                    _pulse_decision.committed_pulse_for_job):
            raise RuntimeError('無法取得唯一 Pulse 更新工作者，停止啟動以避免快照分歧')
        configure_updates(_pulse_updates)
        # 每日個股留存會在交易日 14:00-21:00 一啟動就排工作；必須等持久佇列接線後才能啟動，
        # 否則舊佇列已有工作時 configure_updates 會拒絕並使服務啟動失敗。
        try:
            import 個股研究維護 as _research_maintenance
            _research_maintenance.start_daemon()
        except Exception as _e:
            print('每日個股留存啟動失敗：', type(_e).__name__)
        try:
            import options_schedule as _options_schedule
            _options_schedule.start_daemon(_update_coordinator().submit)
        except Exception as _e:
            print('選擇權每日更新排程啟動失敗：', type(_e).__name__)
        _http_server.serve_forever()
    finally:
        try:
            _update_coordinator().queue.stop(timeout=2.0)
        except RuntimeError:
            pass
        _pulse_updates.stop(timeout=2.0)
        _http_server.server_close()

