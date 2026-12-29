# -*- coding: utf-8 -*-
"""
報價／特殊圖 fetch 層（H2 從 server.py 拆出）

configure() 由 server 啟動時注入 cache／src_record，避免循環 import。
"""
from __future__ import annotations

import json
import re
import time
from typing import Any, Callable, Dict, Optional, Tuple
from urllib.parse import quote, unquote

import chart_registry as cr
try:
    from . import http_client
except ImportError:
    import http_client

try:
    import slog
    log = slog.get_logger('quote_api')
except Exception:
    log = None

_CFG: Dict[str, Any] = {
    'cache': None,
    'src_record': None,
    'yf_headers': None,
    'yf_range': '5y',
    'yf_interval': '1d',
}


def configure(*, cache, src_record, yf_headers, yf_range='5y', yf_interval='1d') -> None:
    _CFG['cache'] = cache
    _CFG['src_record'] = src_record
    _CFG['yf_headers'] = yf_headers
    _CFG['yf_range'] = yf_range
    _CFG['yf_interval'] = yf_interval


def get_margin_ratio_chart_json(rng=None):
    try:
        import margin_ratio as mr
        return mr.chart_json(range_key=(rng or 'max'))
    except Exception as e:
        if log:
            log.exception('get_margin_ratio_chart_json failed')
        else:
            print('[quote_api] get_margin_ratio_chart_json failed:', e)
        return b'{"chart":{"result":null,"error":"failed"}}'


def get_macro_track_chart_json(sym, rng=None):
    try:
        import macro_api as ma
        return ma.get_macro_track_chart_json(sym, rng)
    except Exception as e:
        if log:
            log.exception('get_macro_track_chart_json failed')
        else:
            print('[quote_api] get_macro_track_chart_json failed:', e)
        return {'chart': {'result': None, 'error': str(e)}}


def _resolve_macro_id(sym_up: str) -> Optional[str]:
    ids = cr.MACRO_TRACK_IDS
    if sym_up in ids:
        return sym_up
    for x in ids:
        if sym_up.startswith(x.rstrip('_')) or sym_up == x:
            return x if x in ids else None
    return None


_SYMBOL_RE = re.compile(r'^[A-Za-z0-9^_][A-Za-z0-9^._=-]{0,31}$')

VALID_RANGES: frozenset[str] = frozenset({
    '1d', '2d', '5d', '1mo', '3mo', '6mo',
    '1y', '2y', '3y', '5y', '10y', '15y', '20y', 'ytd', 'max',
})

VALID_INTERVALS: frozenset[str] = frozenset({
    '1m', '2m', '5m', '15m', '30m', '60m', '90m', '1h',
    '1d', '5d', '1wk', '1mo', '3mo',
})


def normalize_symbol(raw: Optional[str]) -> Optional[str]:
    """Single-decode and strictly validate a market or synthetic chart symbol.

    Performs exactly one URL ``unquote`` so double-encoded payloads (e.g.
    ``%252F``) retain ``%`` and fail the whitelist regex. Returns the cleaned
    symbol string, or ``None`` if invalid.
    """
    if raw is None or not isinstance(raw, str):
        return None
    sym = unquote(raw).strip()
    if not sym or '..' in sym:
        return None
    if not _SYMBOL_RE.fullmatch(sym):
        return None
    return sym


def validate_range(raw: Optional[str]) -> Optional[str]:
    """Validate a chart ``range`` query parameter against ``VALID_RANGES``.

    Returns ``None`` when ``raw`` is ``None`` or blank, or the normalized
    lowercase range string if valid. Raises ``ValueError`` otherwise.
    """
    if raw is None:
        return None
    val = str(raw).strip().lower()
    if not val:
        return None
    if val not in VALID_RANGES:
        raise ValueError(f'invalid range: {raw!r}')
    return val


def validate_interval(raw: Optional[str]) -> Optional[str]:
    """Validate a chart ``interval`` query parameter against ``VALID_INTERVALS``.

    Returns ``None`` when ``raw`` is ``None`` or blank, or the normalized
    lowercase interval string if valid. Raises ``ValueError`` otherwise.
    """
    if raw is None:
        return None
    val = str(raw).strip().lower()
    if not val:
        return None
    if val not in VALID_INTERVALS:
        raise ValueError(f'invalid interval: {raw!r}')
    return val


def fetch_one(sym, rng=None, interval=None, nocache=False) -> Tuple[str, Any, bool]:
    """回 (symbol, data_bytes_or_dict_or_None, from_cache)。"""
    norm_sym = normalize_symbol(str(sym) if sym is not None else None)
    if not norm_sym:
        if log:
            log.warning('fetch_one rejected invalid symbol: %r', sym)
        return str(sym or ''), None, False
    try:
        rng = validate_range(rng)
        interval = validate_interval(interval)
    except ValueError as e:
        if log:
            log.warning('fetch_one rejected invalid query param for %s: %s', norm_sym, e)
        return norm_sym, None, False
    sym = norm_sym

    cache = _CFG['cache']
    src_record: Optional[Callable] = _CFG['src_record']
    yf_headers = _CFG['yf_headers'] or {}
    yf_range = _CFG['yf_range']
    yf_interval = _CFG['yf_interval']

    if sym == '__MARGIN_RATIO__' or str(sym).startswith('__MARGIN_RATIO__'):
        try:
            data = get_margin_ratio_chart_json(rng)
            return '__MARGIN_RATIO__', data, False
        except Exception as e:
            if log:
                log.warning('fetch_one margin_ratio: %s', e)
            return '__MARGIN_RATIO__', None, False

    # TDCC 集中度
    try:
        import tdcc_holders as th
        code = th.parse_holders_sym(sym)
        if code:
            cid = th.holders_chart_id(code)
            chart = th.get_chart(code, ensure=True)
            try:
                import macro_track as mt
                primary = cr.pick_primary_series(chart.get('series') or [], cid)
                pts = (primary or {}).get('points') or []
                data = mt.points_to_yf_like(pts, cid, chart.get('name') or cid)
                return cid, json.dumps(data).encode(), False
            except Exception:
                return cid, json.dumps(chart).encode(), False
    except Exception as e:
        if log:
            log.warning('fetch_one holders: %s', e)

    # 櫃買／台指期
    try:
        import tw_index_charts as tic
        _raw = unquote(str(sym or ''))
        if tic.is_tw_index_chart_sym(_raw) or tic.is_tw_index_chart_sym(str(sym or '')):
            canon = '__TXF__' if 'TXF' in str(sym).upper() else '^TWOII'
            if rng == '1d' and (interval or yf_interval) not in ('1d', '1wk', '1mo'):
                # 共用現有分鐘來源及其 60 秒快取；不混用日線快取或備援。
                import txf_intraday
                return canon, txf_intraday.chart_json(canon), False
            cache_key = f'{canon}|1d|{rng or "max"}'
            if cache is not None and not nocache:
                cached = cache.get(cache_key)
                if cached is not None:
                    return canon, cached, True
            data = tic.chart_json(canon, range_key=(rng or 'max'))
            if cache is not None and not nocache and data:
                cache.set(cache_key, data)
            return canon, data, False
    except Exception as e:
        if log:
            log.warning('fetch_one tw_index: %s', e)
        if str(sym or '').upper() in ('__TXF__', 'TXF', '__TXF', '^TWOII', 'TWOII', '%5ETWOII'):
            return sym, {'chart': {'result': None, 'error': '指定指數來源讀取失敗'}}, False

    _sym_up = str(sym or '').upper()
    cid = _resolve_macro_id(_sym_up)
    if cid:
        try:
            data = get_macro_track_chart_json(cid, rng)
            body = data if isinstance(data, (bytes, bytearray)) else json.dumps(data).encode()
            return cid, body, False
        except Exception as e:
            if log:
                log.warning('fetch_one macro: %s', e)
            return sym, None, False

    rng = rng or yf_range
    interval = interval or yf_interval
    try:
        rng = validate_range(rng) or '5y'
        interval = validate_interval(interval) or '1d'
    except ValueError as e:
        if log:
            log.warning('fetch_one rejected invalid effective param for %s: %s', sym, e)
        return sym, None, False
    cache_key = f'{sym}|{interval}|{rng}'
    if cache is not None and not nocache:
        cached = cache.get(cache_key)
        if cached is not None:
            return sym, cached, True
    if str(sym).endswith('.TW') and not str(sym).endswith('.TWO'):
        candidates = [sym, sym[:-3] + '.TWO']
    elif str(sym).endswith('.TWO'):
        candidates = [sym, sym[:-4] + '.TW']
    else:
        candidates = [sym]
    _t0 = time.time()
    for candidate in candidates:
        encoded_candidate = quote(candidate, safe='')
        for base in ('query1', 'query2'):
            url = f'https://{base}.finance.yahoo.com/v8/finance/chart/{encoded_candidate}?interval={interval}&range={rng}'
            try:
                data = http_client.fetch_bytes(
                    url, headers=yf_headers, timeout=15, retries=0
                )
                parsed = json.loads(data)
                if parsed.get('chart', {}).get('result'):
                    if cache is not None and not nocache:
                        cache.set(cache_key, data)
                    if src_record:
                        src_record('yahoo', True, int((time.time() - _t0) * 1000))
                    return sym, data, False
            except http_client.HttpError as e:
                if e.status == 404:
                    break
                continue
            except Exception:
                continue
    if src_record:
        src_record('yahoo', False, int((time.time() - _t0) * 1000), 'all candidates failed')
    return sym, None, False


def _read_backfill_state(mod: Any, *, default_note: Optional[str] = None) -> Dict[str, Any]:
    """優先讀取模組公開回補狀態介面，必要時才相容讀取既有屬性。"""
    getter = getattr(mod, 'backfill_status', None)
    if callable(getter):
        res = getter()
        if isinstance(res, dict):
            return dict(res)
    st = getattr(mod, 'backfill_state', None)
    if isinstance(st, dict):
        return dict(st)
    st = getattr(mod, '_backfill_state', None)
    if isinstance(st, dict):
        return dict(st)
    if default_note is not None:
        return {'note': default_note}
    return {}


def jobs_snapshot() -> Dict[str, Any]:
    """彙整各模組回補／刷新狀態，供 /health。"""
    out: Dict[str, Any] = {}
    try:
        import macro_track as mt
        out['macro_track'] = mt.refresh_status()
    except Exception as e:
        out['macro_track'] = {'error': str(e)}
    try:
        import margin_cycle as mc
        out['margin_cycle'] = _read_backfill_state(mc)
    except Exception as e:
        out['margin_cycle'] = {'error': str(e)}
    try:
        import tdcc_holders as th
        out['tdcc_holders'] = _read_backfill_state(th)
    except Exception as e:
        out['tdcc_holders'] = {'error': str(e)}
    try:
        import margin_ratio as mr
        out['margin_ratio'] = _read_backfill_state(mr, default_note='no state attr')
    except Exception as e:
        out['margin_ratio'] = {'error': str(e)}
    try:
        import 個股研究維護 as maintenance
        out['stock_ledger'] = maintenance.ledger_health_job()
    except Exception as e:
        out['stock_ledger'] = {'error': str(e)}
    try:
        import job_queue as jq
        out['queue'] = jq.status()
    except Exception as e:
        out['queue'] = {'error': str(e)}
    return out
