# -*- coding: utf-8 -*-
"""pulse_history.py — TW Pulse 歷史庫（SQLite）+ 增量 merge 同步

策略：
  1) 首次／缺口：回補最近 N 個交易日（預設 40）
  2) 日常：只抓「DB 最大日期之後」的新日 → merge upsert
  3) 資料集：breadth / institutional / index(^TWII/^TWOII) / pulse_score

路徑：data/pulse_history.db（不進 git 敏感區；可分享空殼）
CLI：
  python server/pulse_history.py sync
  python server/pulse_history.py status
"""
from __future__ import annotations

import json
import logging
import math
import os
import sqlite3
import sys
import threading
import time
import urllib.request
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from exchange_source_dates import official_date

if getattr(sys, 'frozen', False):
    _BASE = os.path.dirname(sys.executable)
else:
    _BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

import data_paths
DB_PATH = str(data_paths.data_path('pulse_history.db', code_root=_BASE))
_lock = threading.Lock()
_sync_lock = threading.Lock()
_initialized = {}
_sync_state = {
    'running': False,
    'lastStart': None,
    'lastEnd': None,
    'lastOk': None,
    'lastError': None,
    'lastResult': None,
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS breadth_daily(
  d TEXT PRIMARY KEY,
  up INTEGER, down INTEGER, flat INTEGER,
  limit_up INTEGER, limit_down INTEGER,
  adv_ratio REAL, net INTEGER,
  source TEXT, updated_at INTEGER
);
CREATE TABLE IF NOT EXISTS inst_daily(
  d TEXT PRIMARY KEY,
  foreign_net REAL, trust_net REAL, dealer_net REAL, total_net REAL,
  source TEXT, updated_at INTEGER
);
CREATE TABLE IF NOT EXISTS index_daily(
  symbol TEXT NOT NULL, d TEXT NOT NULL,
  open REAL, high REAL, low REAL, close REAL, change_pct REAL, volume REAL,
  source TEXT, updated_at INTEGER,
  PRIMARY KEY(symbol, d)
);
CREATE TABLE IF NOT EXISTS pulse_score_daily(
  d TEXT PRIMARY KEY,
  health REAL, risk REAL, total REAL, completeness REAL,
  status_text TEXT, tone TEXT, payload TEXT,
  updated_at INTEGER
);
CREATE TABLE IF NOT EXISTS sync_meta(
  dataset TEXT PRIMARY KEY,
  data_date TEXT,
  last_success INTEGER,
  status TEXT,
  note TEXT,
  rows INTEGER
);
"""

_UA = {'User-Agent': 'Mozilla/5.0 (compatible; StockTerminal/5.0; +local)', 'Accept': 'application/json'}


TZ_TPE = timezone(timedelta(hours=8))
# 13:30 收盤，最後撮合與來源延遲後才視為定稿；在這之前取得的當天列仍是盤中暫存值。
CLOSE_AT = (13, 30)
CLOSE_FINAL_AT = (14, 30)
# 證交所當晚會修訂法人買賣超；在這之前取得的只是初值，之後要再抓一次。
INST_FINAL_AT = (20, 30)
# 每日同步時段：收盤定稿後開始，未完成就每輪重試，21:00 停止。
DAILY_SYNC_FROM = (14, 40)
DAILY_SYNC_UNTIL = (21, 0)
DAILY_SYNC_POLL_SECONDS = 600
_daily_thread = None
TWOII_SOURCE = 'TPEx st41 / TWSE MIS'


def _taipei_today():
    return datetime.now(TZ_TPE).date()


def fetch_index_series(symbol, rng='3mo'):
    if symbol != '^TWOII':
        return fetch_index_yahoo(symbol, rng), 'yahoo'
    import tw_index_charts
    raw = tw_index_charts.recent_rows(symbol, n=120, allow_network=True)
    rows = []
    previous = None
    for row in raw:
        d = date.fromisoformat(str(row['date']))
        values = [float(row[k]) for k in ('open', 'high', 'low', 'close')]
        vol = float(row.get('volume') or 0)
        if d > _taipei_today() or any(not math.isfinite(v) or v <= 0 for v in values) or not math.isfinite(vol) or vol < 0:
            raise ValueError('invalid official index row')
        if rows and d.isoformat() <= rows[-1][0]:
            raise ValueError('official index dates must strictly increase')
        pct = (values[3] / previous - 1) * 100 if previous else None
        rows.append((d.isoformat(), *values, pct, vol))
        previous = values[3]
    return rows, TWOII_SOURCE


def _at(day, hour_minute):
    return datetime.fromisoformat(day).replace(hour=hour_minute[0], minute=hour_minute[1], tzinfo=TZ_TPE)


def _inst_final(day, updated_at):
    return (updated_at or 0) >= _at(day, INST_FINAL_AT).timestamp()


def _index_provenance(day, source, updated_at):
    """每列的來源與時間：定稿後取得才標收盤時間，盤中取得就標實際取得時間；缺取得時間時不推定。"""
    if not updated_at:
        return {'source': source, 'asOf': None, 'observedAt': None}
    observed = datetime.fromtimestamp(updated_at, TZ_TPE)
    as_of = _at(day, CLOSE_AT) if observed >= _at(day, CLOSE_FINAL_AT) else observed
    return {'source': source, 'asOf': as_of.isoformat(), 'observedAt': observed.isoformat()}


def _upsert_index_rows(conn, sym, rows, source, now):
    """寫入指數日線。視窗最舊的一列沒有「前一日收盤」可算漲跌幅（pct=None）；
    若用 INSERT OR REPLACE，該列先前同步時已算好的 change_pct 會被洗成 NULL，
    久了每一列滑出視窗後都變 NULL。故 pct 為空時保留既有值。"""
    n = 0
    for d, o, h, l, c, pct, vol in rows:
        conn.execute(
            'INSERT INTO index_daily(symbol,d,open,high,low,close,change_pct,volume,source,updated_at) '
            'VALUES(?,?,?,?,?,?,?,?,?,?) '
            'ON CONFLICT(symbol,d) DO UPDATE SET open=excluded.open, high=excluded.high, low=excluded.low, '
            'close=excluded.close, change_pct=COALESCE(excluded.change_pct, index_daily.change_pct), '
            'volume=excluded.volume, source=excluded.source, updated_at=excluded.updated_at',
            (sym, d, o, h, l, c, pct, vol, source, now))
        n += 1
    return n


def _archive_legacy_twoii(conn):
    conn.execute('CREATE TABLE IF NOT EXISTS index_daily_legacy AS SELECT * FROM index_daily WHERE 0')
    conn.execute("INSERT INTO index_daily_legacy SELECT * FROM index_daily WHERE symbol='^TWOII' AND (source IS NULL OR source != ?)", (TWOII_SOURCE,))
    conn.execute("DELETE FROM index_daily WHERE symbol='^TWOII' AND (source IS NULL OR source != ?)", (TWOII_SOURCE,))


def _institutional_meta(latest_inst, latest_market, merged):
    if latest_market and (not latest_inst or latest_inst < latest_market):
        return '等待當日發布', f'official institutional date {latest_inst}; market date {latest_market}'
    return ('同步完成' if latest_inst else '部分資料可用'), f'merged {merged} days'


def _conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    c = sqlite3.connect(DB_PATH, timeout=30)
    c.execute('PRAGMA journal_mode=WAL')
    c.execute('PRAGMA synchronous=NORMAL')
    return c


def init_db():
    path = os.path.abspath(DB_PATH)
    try:
        identity = (os.stat(path).st_dev, os.stat(path).st_ino)
    except FileNotFoundError:
        identity = None
    if identity is not None and _initialized.get(path) == identity:
        return
    with _lock:
        with closing(_conn()) as conn, conn:
            conn.executescript(SCHEMA)
        stat = os.stat(path)
        _initialized[path] = (stat.st_dev, stat.st_ino)


def _read_conn():
    from pathlib import Path
    return sqlite3.connect(Path(DB_PATH).resolve().as_uri() + '?mode=ro', uri=True, timeout=3)


def _set_meta(conn, dataset: str, data_date: Optional[str], status: str, note: str = '', rows: int = 0):
    conn.execute(
        'INSERT OR REPLACE INTO sync_meta(dataset,data_date,last_success,status,note,rows) VALUES(?,?,?,?,?,?)',
        (dataset, data_date, int(time.time()) if status in ('同步完成', '部分資料可用') else None,
         status, note, rows),
    )


def _max_date(conn, table: str, col: str = 'd') -> Optional[str]:
    row = conn.execute(f'SELECT MAX({col}) FROM {table}').fetchone()
    return row[0] if row and row[0] else None


def _http_json(url: str, timeout: int = 18):
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode('utf-8', 'replace'))


def _fnum(v):
    if v in (None, '', '-', '—'):
        return None
    try:
        return float(str(v).replace(',', '').replace('+', '').strip())
    except Exception:
        return None


# ── fetchers ─────────────────────────────────────────────────

def _fetch_twse_index_month(yyyymm: str) -> List[dict]:
    """MI_INDEX type=IND 當月加權／櫃買列 → [{d,t00_close,o00_close,...}] 簡化：用 Yahoo for OHLC."""
    return []


def fetch_index_yahoo(symbol: str, rng: str = '3mo') -> List[Tuple]:
    """回 [(d,o,h,l,c,pct,vol)] ISO date。"""
    ysym = symbol if symbol.startswith('^') else symbol
    last = None
    for host in ('query1', 'query2'):
        url = f'https://{host}.finance.yahoo.com/v8/finance/chart/{ysym}?range={rng}&interval=1d'
        try:
            j = _http_json(url, timeout=20)
            res = (j.get('chart') or {}).get('result') or []
            if not res:
                continue
            r0 = res[0]
            ts = r0.get('timestamp') or []
            q = ((r0.get('indicators') or {}).get('quote') or [{}])[0]
            out = []
            prev = None
            for i, t in enumerate(ts):
                cl = (q.get('close') or [None])[i] if i < len(q.get('close') or []) else None
                if cl is None:
                    continue
                op = (q.get('open') or [None])[i]
                hi = (q.get('high') or [None])[i]
                lo = (q.get('low') or [None])[i]
                vol = (q.get('volume') or [None])[i]
                if op is None:
                    op = cl
                if hi is None:
                    hi = cl
                if lo is None:
                    lo = cl
                d = datetime.utcfromtimestamp(t).strftime('%Y-%m-%d')
                pct = ((cl - prev) / prev * 100.0) if prev else None
                out.append((d, float(op), float(hi), float(lo), float(cl), pct, float(vol or 0)))
                prev = cl
            return out
        except Exception as e:
            last = e
    if last:
        raise RuntimeError(str(last))
    return []


def fetch_breadth_day(yyyymmdd: str) -> Optional[dict]:
    """單日 TWSE MI_INDEX MS 漲跌家數。"""
    import re
    for url in (
        f'https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?date={yyyymmdd}&type=MS&response=json',
        f'https://www.twse.com.tw/exchangeReport/MI_INDEX?date={yyyymmdd}&type=MS&response=json',
    ):
        try:
            d = _http_json(url, timeout=14)
            if d.get('stat') not in ('OK', 'ok'):
                continue
            # 回應自己說是另一天（或未來日）→ 不能存成請求日的廣度。沒帶 date 欄不擋（同 chip 區塊的寬鬆政策）。
            observed = official_date(d.get('date'))
            if observed is not None and (observed.strftime('%Y%m%d') != yyyymmdd or observed > _taipei_today()):
                continue
            tables = d.get('tables') or []
            rows = None
            for t in tables:
                title = str(t.get('title') or '')
                if '漲跌' in title or '證券' in title:
                    rows = t.get('data') or []
                    if rows:
                        break
            if not rows and tables:
                rows = tables[0].get('data') or []
            ad = {'up': None, 'down': None, 'flat': None, 'limit_up': None, 'limit_down': None}

            def pair(cell):
                t = str(cell or '').replace(',', '').strip()
                m = re.match(r'^([0-9.]+)\((\d+)\)$', t)
                if m:
                    return int(float(m.group(1))), int(m.group(2))
                n = _fnum(t)
                return (int(n), None) if n is not None else (None, None)

            for row in rows or []:
                if not row:
                    continue
                label = str(row[0])
                # 股票欄通常 col=2；整體 col=1 — 優先股票
                cell = row[2] if len(row) > 2 else (row[1] if len(row) > 1 else None)
                if '上漲' in label:
                    ad['up'], ad['limit_up'] = pair(cell)
                elif '下跌' in label:
                    ad['down'], ad['limit_down'] = pair(cell)
                elif '持平' in label:
                    ad['flat'], _ = pair(cell)
            if ad['up'] is None and ad['down'] is None:
                return None
            u, dn = ad['up'] or 0, ad['down'] or 0
            den = u + dn
            return {
                'd': f'{yyyymmdd[:4]}-{yyyymmdd[4:6]}-{yyyymmdd[6:8]}',
                'up': ad['up'], 'down': ad['down'], 'flat': ad['flat'],
                'limit_up': ad['limit_up'], 'limit_down': ad['limit_down'],
                'adv_ratio': round(u / den, 4) if den else None,
                'net': (u - dn) if ad['up'] is not None and ad['down'] is not None else None,
                'source': 'TWSE MI_INDEX MS',
            }
        except Exception:
            continue
    return None


def fetch_inst_day(yyyymmdd: str) -> Optional[dict]:
    """BFI82U 三大法人合計（元）。"""
    url = f'https://www.twse.com.tw/rwd/zh/fund/BFI82U?dayDate={yyyymmdd}&type=day&response=json'
    try:
        d = _http_json(url, timeout=14)
        if d.get('stat') not in ('OK', 'ok'):
            return None
        observed = official_date(d.get('date'))
        if observed is None or observed.strftime('%Y%m%d') != yyyymmdd or observed > _taipei_today():
            return None
        fields = d.get('fields') or []
        rows = d.get('data') or []
        i_name = next((i for i, f in enumerate(fields) if '單位名稱' in f or '買賣別' in f), 0)
        i_net = next((i for i, f in enumerate(fields) if '買賣差' in f or '買賣超' in f), len(fields) - 1)
        foreign = trust = dealer = None
        for row in rows:
            nm = str(row[i_name])
            try:
                net = float(str(row[i_net]).replace(',', ''))
            except Exception:
                continue
            if '外' in nm:
                foreign = (foreign or 0) + net
            elif '投信' in nm:
                trust = net
            elif '自營' in nm:
                dealer = (dealer or 0) + net
        if foreign is None and trust is None and dealer is None:
            return None
        total = (foreign or 0) + (trust or 0) + (dealer or 0)
        return {
            'd': f'{yyyymmdd[:4]}-{yyyymmdd[4:6]}-{yyyymmdd[6:8]}',
            'foreign_net': foreign, 'trust_net': trust, 'dealer_net': dealer,
            'total_net': total, 'source': 'TWSE BFI82U',
        }
    except Exception:
        return None


# ── merge sync ───────────────────────────────────────────────

def sync(days: int = 40, force_full: bool = False) -> Dict[str, Any]:
    """來源取得不持資料庫鎖；每批資料以短交易合併，查詢仍可讀已提交版本。"""
    init_db()
    if not _sync_lock.acquire(blocking=False):
        return {'ok': False, 'error': 'sync already running', 'state': status()}
    _sync_state.update(running=True, lastStart=time.strftime('%Y-%m-%dT%H:%M:%S'), lastError=None)
    result = {'ok': True, 'breadth': 0, 'inst': 0, 'index': 0, 'skipped': 0,
              'datasets': [], 'mode': 'full' if force_full else 'merge'}
    try:
        today = _taipei_today()
        for sym in ('^TWII', '^TWOII'):
            try:
                rows, source = fetch_index_series(sym, '3mo')
                with _lock, closing(_conn()) as conn, conn:
                    if sym == '^TWOII' and rows:
                        _archive_legacy_twoii(conn)
                    result['index'] += _upsert_index_rows(conn, sym, rows, source, int(time.time()))
                    _set_meta(conn, f'index:{sym}', rows[-1][0] if rows else None,
                              '同步完成' if rows else '同步失敗', source if rows else 'official source unavailable', len(rows))
            except Exception as exc:
                with _lock, closing(_conn()) as conn, conn:
                    _set_meta(conn, f'index:{sym}', None, '同步失敗', str(exc)[:160], 0)
        with closing(_read_conn()) as conn:
            max_b = None if force_full else _max_date(conn, 'breadth_daily')
            max_i = None if force_full else _max_date(conn, 'inst_daily')
            # 法人初值不論多舊都重抓；抓不到就保留原列，下次同步再試。
            inst_days = {date.fromisoformat(d) for d, at in conn.execute('SELECT d,updated_at FROM inst_daily')
                         if not _inst_final(d, at)}
        pending = []
        for latest in (max_b, max_i):
            start = today - timedelta(days=days)
            if latest:
                try:
                    start = max(start, date.fromisoformat(latest) + timedelta(days=1))
                except ValueError:
                    pass
            pending.append({start + timedelta(days=i) for i in range((today - start).days + 1)})
        pending[1] |= inst_days
        if not any(pending):
            result['skipped'] = 1
        for kind, targets, fetch in (('breadth', pending[0], fetch_breadth_day), ('inst', pending[1], fetch_inst_day)):
            for target in sorted(targets):
                if target.weekday() < 5:
                    row = fetch(target.strftime('%Y%m%d'))
                    if row:
                        with _lock, closing(_conn()) as conn, conn:
                            if kind == 'breadth':
                                conn.execute('INSERT OR REPLACE INTO breadth_daily(d,up,down,flat,limit_up,limit_down,adv_ratio,net,source,updated_at) '
                                         'VALUES(?,?,?,?,?,?,?,?,?,?)',
                                             (row['d'], row['up'], row['down'], row['flat'], row['limit_up'], row['limit_down'],
                                              row['adv_ratio'], row['net'], row['source'], int(time.time())))
                            else:
                                conn.execute('INSERT OR REPLACE INTO inst_daily(d,foreign_net,trust_net,dealer_net,total_net,source,updated_at) '
                                         'VALUES(?,?,?,?,?,?,?)',
                                             (row['d'], row['foreign_net'], row['trust_net'], row['dealer_net'],
                                              row['total_net'], row['source'], int(time.time())))
                        result[kind] += 1
                    time.sleep(0.25)
        with _lock, closing(_conn()) as conn, conn:
            _set_meta(conn, 'breadth', _max_date(conn, 'breadth_daily'),
                      '同步完成' if result['breadth'] or max_b else '部分資料可用',
                      f"merged {result['breadth']} days", result['breadth'])
            inst_status, inst_note = _institutional_meta(_max_date(conn, 'inst_daily'), _max_date(conn, 'breadth_daily'), result['inst'])
            _set_meta(conn, 'institutional', _max_date(conn, 'inst_daily'), inst_status, inst_note, result['inst'])
            for row in conn.execute('SELECT dataset,data_date,last_success,status,note,rows FROM sync_meta ORDER BY dataset'):
                result['datasets'].append(dict(zip(('dataset', 'dataDate', 'lastSuccess', 'status', 'note', 'rows'), row)))
        _sync_state.update(lastOk=time.strftime('%Y-%m-%dT%H:%M:%S'), lastResult=result)
        return result
    except Exception as exc:
        _sync_state['lastError'] = str(exc)
        result.update(ok=False, error=str(exc))
        return result
    finally:
        _sync_state.update(running=False, lastEnd=time.strftime('%Y-%m-%dT%H:%M:%S'))
        _sync_lock.release()


def save_pulse_score(payload: dict) -> None:
    """把當次 /pulse 分數寫入歷史（以資料日或今天為鍵）。"""
    init_db()
    d = (payload.get('date') or _taipei_today().strftime('%Y%m%d'))
    if len(d) == 8 and '-' not in d:
        d = f'{d[:4]}-{d[4:6]}-{d[6:8]}'
    with _lock:
        with closing(_conn()) as conn:
            with conn:
                conn.execute(
                    'INSERT OR REPLACE INTO pulse_score_daily(d,health,risk,total,completeness,status_text,tone,payload,updated_at) '
                    'VALUES(?,?,?,?,?,?,?,?,?)',
                    (d, payload.get('healthScore'), payload.get('riskScore'), payload.get('totalScore'),
                     payload.get('dataCompleteness'), payload.get('statusText'), payload.get('tone'),
                     json.dumps({
                         'positiveFactorScore': payload.get('positiveFactorScore'),
                         'datasetsOk': payload.get('datasetsOk'),
                         'datasetsTotal': payload.get('datasetsTotal'),
                     }, ensure_ascii=False), int(time.time())))


def history(kind: str = 'breadth', n: int = 40) -> Dict[str, Any]:
    init_db()
    n = max(1, min(int(n or 40), 120))
    with closing(_read_conn()) as conn:
        if kind == 'breadth':
            rows = conn.execute(
                'SELECT d,up,down,flat,limit_up,limit_down,adv_ratio,net FROM breadth_daily ORDER BY d DESC LIMIT ?',
                (n,)).fetchall()
            return {'ok': True, 'kind': kind, 'rows': [
                {'date': r[0], 'up': r[1], 'down': r[2], 'flat': r[3], 'limitUp': r[4], 'limitDown': r[5],
                 'advRatio': r[6], 'net': r[7], 'lsRatio': (round(r[1] / r[2], 2) if r[1] and r[2] else None)}
                for r in rows
            ]}
        if kind in ('inst', 'institutional'):
            rows = conn.execute(
                'SELECT d,foreign_net,trust_net,dealer_net,total_net FROM inst_daily ORDER BY d DESC LIMIT ?',
                (n,)).fetchall()
            return {'ok': True, 'kind': 'institutional', 'rows': [
                {'date': r[0], 'foreign': r[1], 'trust': r[2], 'dealer': r[3], 'total': r[4],
                 'foreignYi': None if r[1] is None else round(r[1] / 1e8, 1),
                 'trustYi': None if r[2] is None else round(r[2] / 1e8, 1),
                 'dealerYi': None if r[3] is None else round(r[3] / 1e8, 1),
                 'totalYi': None if r[4] is None else round(r[4] / 1e8, 1)}
                for r in rows
            ]}
        if kind in ('index', 'twii', 'twoii'):
            sym = '^TWOII' if kind == 'twoii' else '^TWII'
            if kind == 'index':
                sym = '^TWII'
            rows = conn.execute(
                "SELECT d,open,high,low,close,change_pct,volume,source,updated_at FROM index_daily WHERE symbol=? AND (? != '^TWOII' OR source=?) ORDER BY d DESC LIMIT ?",
                (sym, sym, TWOII_SOURCE, n)).fetchall()
            out = {'ok': bool(rows), 'status': 'available' if rows else 'unavailable',
                   'source': TWOII_SOURCE if sym == '^TWOII' else 'yahoo',
                   'kind': kind, 'symbol': sym, 'rows': [
                {'date': r[0], 'open': r[1], 'high': r[2], 'low': r[3], 'close': r[4],
                 'changePct': r[5], 'volume': r[6], **_index_provenance(r[0], r[7], r[8])} for r in rows
            ]}
            if sym == '^TWOII':
                # 官方 st41 只有收盤與漲跌；tw_index_charts 以前收盤／收盤合成 open/high/low、volume 填 0。
                # 欄位保留（既有消費端直接用數字），但明說哪些是衍生值，避免被當成真實 K 棒或成交量。
                out['ohlcDerived'] = True
                out['ohlcNote'] = '只有 close／changePct 是官方值；open/high/low 由前收與收盤衍生，volume 無官方資料'
            return out
        if kind in ('pulse', 'score'):
            rows = conn.execute(
                'SELECT d,health,risk,total,completeness,status_text,tone FROM pulse_score_daily ORDER BY d DESC LIMIT ?',
                (n,)).fetchall()
            return {'ok': True, 'kind': 'pulse', 'rows': [
                {'date': r[0], 'health': r[1], 'risk': r[2], 'total': r[3],
                 'completeness': r[4], 'statusText': r[5], 'tone': r[6]} for r in rows
            ]}
    return {'ok': False, 'error': f'unknown kind {kind}'}


def status() -> Dict[str, Any]:
    init_db()
    datasets = []
    with closing(_read_conn()) as conn:
        for r in conn.execute('SELECT dataset,data_date,last_success,status,note,rows FROM sync_meta ORDER BY dataset'):
            datasets.append({
                'dataset': r[0], 'dataDate': r[1], 'lastSuccess': r[2],
                'status': r[3], 'note': r[4], 'rows': r[5],
            })
        counts = {
            'breadth': conn.execute('SELECT COUNT(*) FROM breadth_daily').fetchone()[0],
            'institutional': conn.execute('SELECT COUNT(*) FROM inst_daily').fetchone()[0],
            'index': conn.execute('SELECT COUNT(*) FROM index_daily').fetchone()[0],
            'pulseScore': conn.execute('SELECT COUNT(*) FROM pulse_score_daily').fetchone()[0],
        }
    return {
        'ok': True,
        'db': DB_PATH,
        'running': _sync_state['running'],
        'lastStart': _sync_state['lastStart'],
        'lastEnd': _sync_state['lastEnd'],
        'lastOk': _sync_state['lastOk'],
        'lastError': _sync_state['lastError'],
        'lastResult': _sync_state['lastResult'],
        'counts': counts,
        'datasets': datasets,
        'version': '5.0',
    }


def start_background_sync(days: int = 40, force_full: bool = False):
    if _sync_state['running']:
        return False

    def _run():
        print('[pulse-history] sync start days=', days, 'full=', force_full)
        r = sync(days=days, force_full=force_full)
        print('[pulse-history] sync done', r.get('ok'), 'b', r.get('breadth'), 'i', r.get('inst'), 'x', r.get('index'))

    threading.Thread(target=_run, daemon=True).start()
    return True


def _day_complete(day, current):
    """當日兩個指數都在定稿後取得，漲跌家數與法人都已入庫；法人定稿時間過後，還要是定稿後取得的。"""
    with closing(_read_conn()) as conn:
        symbols = conn.execute(
            'SELECT COUNT(DISTINCT symbol) FROM index_daily WHERE d=? AND updated_at>=?',
            (day, int(_at(day, CLOSE_FINAL_AT).timestamp()))).fetchone()[0]
        breadth = conn.execute('SELECT 1 FROM breadth_daily WHERE d=?', (day,)).fetchone()
        inst = conn.execute('SELECT updated_at FROM inst_daily WHERE d=?', (day,)).fetchone()
        return bool(symbols >= 2 and breadth and inst
                    and (current < _at(day, INST_FINAL_AT) or _inst_final(day, inst[0])))


def daily_sync_tick(current):
    """交易日收盤後補當天的歷史列；是否完成只看資料庫，重新啟動或中途失敗都會接著補。"""
    if not DAILY_SYNC_FROM <= (current.hour, current.minute) < DAILY_SYNC_UNTIL:
        return False
    from 台股交易參考 import session
    day = current.date().isoformat()
    if session(day)['status'] != 'scheduled':
        return False
    init_db()
    if _day_complete(day, current):
        return False
    result = sync()
    if not result.get('ok'):
        logging.getLogger(__name__).warning('每日歷史同步未完成：%s', result.get('error'))
    return True


def start_daily_sync():
    """啟動時的同步只補到當下；服務連續執行時要靠這裡每天收盤後再補。"""
    global _daily_thread
    if _daily_thread and _daily_thread.is_alive():
        return False

    def loop():
        while True:
            try:
                daily_sync_tick(datetime.now(TZ_TPE))
            except Exception:
                logging.getLogger(__name__).exception('每日歷史同步檢查失敗')
            time.sleep(DAILY_SYNC_POLL_SECONDS)
    _daily_thread = threading.Thread(target=loop, name='pulse-history-daily', daemon=True)
    _daily_thread.start()
    return True


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'status'
    if cmd == 'sync':
        days = int(sys.argv[2]) if len(sys.argv) > 2 else 40
        print(json.dumps(sync(days=days), ensure_ascii=False, indent=2))
    elif cmd == 'status':
        print(json.dumps(status(), ensure_ascii=False, indent=2))
    else:
        print('usage: pulse_history.py sync|status')
