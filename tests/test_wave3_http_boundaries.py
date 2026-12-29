#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Wave 3 Track B: HTTP client convergence and cross-module boundary tests."""
from __future__ import annotations

import ast
import json
import os
import sqlite3
import sys
import tempfile
import threading
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / 'server'
sys.path.insert(0, str(SERVER))

import http_client as hc  # noqa: E402
import macro_track as mt  # noqa: E402
import pulse_extras as px  # noqa: E402
import pulse_orchestration as po  # noqa: E402
import quote_api as qa  # noqa: E402
from deadline import BoundedExecutor  # noqa: E402


class TestMacroTrackFredBoundary(unittest.TestCase):
    """Verify FRED circuit breaker thread safety and server.py delegation."""

    def tearDown(self) -> None:
        with mt._FRED_LOCK:
            mt._FRED_CIRCUIT_OPEN = False
            mt._FRED_CIRCUIT_REASON = ''
            mt._FRED_CIRCUIT_SEEN_AT = None

    def test_trip_fred_circuit_thread_safety(self) -> None:
        """Concurrent trip_fred_circuit and fred_circuit_open calls must stay consistent."""
        errors = []
        barrier = threading.Barrier(8)

        def worker(idx: int) -> None:
            try:
                barrier.wait()
                mt.trip_fred_circuit(f'err-{idx}', series_id=f'S{idx}')
                self.assertTrue(mt.fred_circuit_open())
            except Exception as exc:
                errors.append(exc)

        with mock.patch.dict(os.environ, {'MACRO_SKIP_FRED': ''}):
            threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
            for th in threads:
                th.start()
            for th in threads:
                th.join(timeout=5)

        self.assertEqual(errors, [])
        self.assertTrue(mt._FRED_CIRCUIT_OPEN)
        self.assertIsNotNone(mt._FRED_CIRCUIT_SEEN_AT)
        self.assertTrue(mt._FRED_CIRCUIT_REASON.startswith('err-'))

    def test_server_py_has_no_direct_fred_circuit_private_writes(self) -> None:
        """server.py must not read or write macro_track._FRED_CIRCUIT_* directly."""
        src = (SERVER / 'server.py').read_text(encoding='utf-8')
        self.assertNotIn('_FRED_CIRCUIT_OPEN', src)
        self.assertNotIn('_FRED_CIRCUIT_REASON', src)

    def test_server_fetch_fred_csv_delegates_to_macro_track(self) -> None:
        """server.py _fetch_fred_csv delegates to macro_track.fetch_fred_series."""
        tree = ast.parse((SERVER / 'server.py').read_text(encoding='utf-8'))
        fn_node = next(
            n for n in tree.body
            if isinstance(n, ast.FunctionDef) and n.name == '_fetch_fred_csv'
        )
        ns = {}
        exec(compile(ast.Module(body=[fn_node], type_ignores=[]), 'server/server.py', 'exec'), ns)
        fetch_fred_csv = ns['_fetch_fred_csv']

        csv_body = 'DATE,DGS2\n2026-08-27,4.10\n2026-08-28,.\n2026-08-29,4.15\n'
        with mock.patch.dict(os.environ, {'MACRO_SKIP_FRED': ''}), \
                mock.patch.object(hc, 'fetch_text', return_value=csv_body) as mocked:
            pts = fetch_fred_csv('DGS2', '2026-01-01', timeout=4, retries=2)

        self.assertEqual(pts, [
            {'date': '2026-08-27', 'value': 4.10},
            {'date': '2026-08-29', 'value': 4.15},
        ])
        mocked.assert_called_once()
        self.assertEqual(mocked.call_args.kwargs['timeout'], 4.0)
        self.assertEqual(mocked.call_args.kwargs['retries'], 1)

        with mock.patch.dict(os.environ, {'MACRO_SKIP_FRED': ''}), \
                mock.patch.object(hc, 'fetch_text', side_effect=hc.HttpError('timeout')):
            with self.assertRaises(hc.HttpError):
                fetch_fred_csv('DGS2', '2026-01-01', timeout=3, retries=1)
        self.assertTrue(mt._FRED_CIRCUIT_OPEN)


class TestMacroTrackRefreshLock(unittest.TestCase):
    """Verify _REFRESH_LOCK protection and public refresh_status snapshot."""

    def setUp(self) -> None:
        self._orig_started = mt._AUTODENSE_STARTED
        with mt._REFRESH_STATE_LOCK:
            self._orig_lock_state = dict(mt._REFRESH_LOCK)
            mt._REFRESH_LOCK.update({'running': False, 'last': None, 'note': ''})
            mt._AUTODENSE_STARTED = False

    def tearDown(self) -> None:
        with mt._REFRESH_STATE_LOCK:
            mt._REFRESH_LOCK.clear()
            mt._REFRESH_LOCK.update(self._orig_lock_state)
            mt._AUTODENSE_STARTED = self._orig_started

    def test_refresh_state_lock_is_real_lock_and_status_is_isolated_copy(self) -> None:
        """refresh_status() must return an isolated copy guarded by _REFRESH_STATE_LOCK."""
        self.assertTrue(hasattr(mt._REFRESH_STATE_LOCK, 'acquire'))
        self.assertTrue(hasattr(mt._REFRESH_STATE_LOCK, 'release'))
        snap = mt.refresh_status()
        snap['running'] = True
        snap['note'] = 'mutated'
        self.assertFalse(mt.refresh_status()['running'])
        self.assertEqual(mt.refresh_status()['note'], '')

    def test_maybe_autodense_concurrent_calls_trigger_once(self) -> None:
        """Concurrent _maybe_autodense_margin_mix calls must submit at most one job."""
        submitted = []
        barrier = threading.Barrier(6)
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, 'test_macro.db')
            conn = sqlite3.connect(db_path)
            conn.execute(
                'CREATE TABLE margin_mix '
                '(d TEXT PRIMARY KEY, listed REAL, otc REAL, ratio REAL, yoy REAL)'
            )
            conn.commit()
            conn.close()

            def open_db() -> sqlite3.Connection:
                return sqlite3.connect(db_path)

            fake_jq = mock.MagicMock()
            fake_jq.submit.side_effect = lambda name, fn, meta=None: submitted.append(name)

            def worker() -> None:
                barrier.wait()
                mt._maybe_autodense_margin_mix()

            with mock.patch.object(mt, '_db', side_effect=open_db), \
                    mock.patch.dict(sys.modules, {'job_queue': fake_jq}):
                threads = [threading.Thread(target=worker) for _ in range(6)]
                for th in threads:
                    th.start()
                for th in threads:
                    th.join(timeout=5)

        self.assertEqual(len(submitted), 1)
        self.assertTrue(mt._AUTODENSE_STARTED)

    def test_quote_api_jobs_snapshot_uses_public_refresh_status(self) -> None:
        """quote_api.jobs_snapshot must read macro_track via refresh_status()."""
        expected = {'running': True, 'note': 'unit-test', 'last': {'ok': True}}
        with mock.patch.object(mt, 'refresh_status', return_value=expected) as mocked:
            snap = qa.jobs_snapshot()
        mocked.assert_called_once()
        self.assertEqual(snap['macro_track'], expected)


class TestPulseOrchestrationSidePool(unittest.TestCase):
    """Verify pulse_orchestration uses pulse_side_pool instead of bare Thread."""

    def test_no_bare_thread_in_pulse_orchestration(self) -> None:
        """pulse_orchestration.py must not instantiate threading.Thread."""
        src = (SERVER / 'pulse_orchestration.py').read_text(encoding='utf-8')
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and node.attr == 'Thread':
                self.fail('Found bare Thread reference in pulse_orchestration.py')

    def _run_ohlc_fill(self, pool):
        import industry_revenue
        import market_flash
        import pulse_intel
        import trend_quant
        import turnover_quant
        import datastore
        from contextlib import ExitStack

        yahoo_bar = {
            'chart': {
                'result': [{
                    'timestamp': [1761004800],  # 2025-10-21 UTC
                    'indicators': {'quote': [{'open': [23100.0], 'high': [23300.0], 'low': [23050.0]}]},
                }]
            }
        }
        cache = mock.MagicMock()
        cache.get.return_value = None
        fetch_one = mock.MagicMock(return_value=('^TWII', json.dumps(yahoo_bar).encode(), False))
        deps = po.PulseDeps(
            cache=cache,
            pulse_extras_pool=BoundedExecutor(2, 4, prefix='test-x'),
            pulse_side_pool=pool,
            build_tw_market_fundamental=lambda *a, **k: {},
            build_breadth_payload=lambda **k: {'ok': True, 'date': '2025-10-21', 'indices': {}},
            twse_mis_index=lambda *a, **k: {
                't00': {'price': 23200.0, 'prevClose': 23100.0, 'changePct': 0.43,
                        'tradeDate': '2025-10-21', 'source': 'MIS'},
                'o00': {},
            },
            yf_batch_quotes=lambda *a, **k: [],
            fetch_day_movers=lambda *a, **k: {'ok': False, 'gainers': [], 'losers': []},
            fmtqik_turnover=lambda *a, **k: [],
            fmtqik_index_closes=lambda *a, **k: [],
            tw_index_closes=lambda *a, **k: [],
            macro_latest=lambda *a, **k: None,
            turnover_quant=turnover_quant.turnover_quant,
            price_series_quant=trend_quant.price_series_quant,
            fetch_one=fetch_one,
        )
        handler = mock.MagicMock()
        handler._txf_mis_session.return_value = None

        try:
            with ExitStack() as stack:
                for p in (
                    mock.patch.object(po, '_deps', deps),
                    mock.patch.object(po, 'taipei_today', return_value=datetime(2025, 10, 21).date()),
                    mock.patch.object(px, 'fetch_all', return_value={'sectors': None, 'txOi': None, 'sbl': None, 'nhnl': None}),
                    mock.patch.object(industry_revenue, 'get_aggregate', return_value={'ok': False}),
                    mock.patch.object(industry_revenue, 'market_flash_item', return_value=None),
                    mock.patch.object(market_flash, 'build_flash', return_value={'ok': False, 'items': []}),
                    mock.patch.object(pulse_intel, 'build_pulse_intel', return_value={'ok': False}),
                    mock.patch.object(datastore, 'get_bars', side_effect=RuntimeError('skip decision')),
                    mock.patch('urllib.request.urlopen', side_effect=AssertionError('no external network')),
                ):
                    stack.enter_context(p)
                raw = po.build_pulse_payload(handler, '/pulse?refresh=1')
        finally:
            deps.pulse_extras_pool.shutdown(wait_for_running=True)
        return json.loads(raw), fetch_one

    def test_ohlc_fill_uses_injected_pulse_side_pool(self) -> None:
        """OHLC backfill work must be submitted through pulse_side_pool."""
        pool = BoundedExecutor(2, 8, prefix='test-side')
        real_submit = pool.submit
        calls = []

        def spy_submit(fn, *args, **kwargs):
            calls.append(getattr(fn, '__name__', repr(fn)))
            return real_submit(fn, *args, **kwargs)

        try:
            with mock.patch.object(pool, 'submit', side_effect=spy_submit):
                payload, fetch_one = self._run_ohlc_fill(pool)
        finally:
            pool.shutdown(wait_for_running=True)

        self.assertIn('_ohlc_job', calls)
        fetch_one.assert_called_once_with('^TWII', '5d', '1d', False)
        self.assertEqual(payload['overview']['ohlc']['high'], 23300.0)
        self.assertEqual(payload['overview']['ohlc']['low'], 23050.0)

    def test_ohlc_fill_safe_fallback_when_pool_is_none(self) -> None:
        """If pulse_side_pool is None, OHLC fallback still executes safely."""
        # Exercise the OHLC block directly with pulse_side_pool=None via a minimal stub
        # where earlier side_jobs are bypassed only when pool is present; here verify
        # direct fallback branch by toggling pulse_side_pool to None before OHLC fetch.
        pool = BoundedExecutor(2, 8, prefix='test-side-none')
        orig_collect = po.collect_named

        def drop_pool_after_side(jobs, **kwargs):
            res = orig_collect(jobs, **kwargs)
            if 'movers' in jobs:
                po._deps.pulse_side_pool = None
            return res

        try:
            with mock.patch.object(po, 'collect_named', side_effect=drop_pool_after_side):
                payload, fetch_one = self._run_ohlc_fill(pool)
        finally:
            pool.shutdown(wait_for_running=True)

        fetch_one.assert_called_once_with('^TWII', '5d', '1d', False)
        self.assertEqual(payload['overview']['ohlc']['open'], 23100.0)


class TestHttpClientConvergence(unittest.TestCase):
    """Verify pulse_extras and quote_api route HTTP through http_client with zero bare urlopen."""

    def test_zero_bare_urlopen_in_pulse_extras_and_quote_api(self) -> None:
        """Neither pulse_extras.py nor quote_api.py may import urllib.request or call urlopen."""
        for filename in ('pulse_extras.py', 'quote_api.py'):
            src = (SERVER / filename).read_text(encoding='utf-8')
            tree = ast.parse(src)
            for node in ast.walk(tree):
                if isinstance(node, ast.Attribute) and node.attr == 'urlopen':
                    self.fail(f'Found bare urlopen call in {filename}')
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name == 'urllib.request':
                            self.fail(f'Found urllib.request import in {filename}')
                if isinstance(node, ast.ImportFrom) and node.module == 'urllib.request':
                    self.fail(f'Found urllib.request import in {filename}')

    def test_pulse_extras_http_json_routes_through_http_client(self) -> None:
        """pulse_extras._http_json delegates to http_client.fetch_json with exact args."""
        with mock.patch.object(hc, 'fetch_json', return_value={'stat': 'OK'}) as mocked:
            out = px._http_json('https://example.test/api', timeout=10)
        self.assertEqual(out, {'stat': 'OK'})
        mocked.assert_called_once_with(
            'https://example.test/api', timeout=10, retries=0, headers=px._UA
        )

    def test_quote_api_fetch_one_routes_through_http_client_and_handles_404(self) -> None:
        """quote_api.fetch_one uses http_client.fetch_bytes and falls back .TW -> .TWO on 404."""
        ok_body = json.dumps({'chart': {'result': [{'meta': {'symbol': '6488.TWO'}}]}}).encode()
        seen_urls = []

        def fake_fetch(url, **kwargs):
            seen_urls.append((url, kwargs))
            if '6488.TW?' in url:
                raise hc.HttpError('HTTP 404', status=404, url=url)
            return ok_body

        orig_cfg = dict(qa._CFG)
        qa.configure(cache=None, src_record=None, yf_headers={'User-Agent': 'test-ua'})
        try:
            with mock.patch.object(hc, 'fetch_bytes', side_effect=fake_fetch):
                sym, data, from_cache = qa.fetch_one('6488.TW', rng='5d', interval='1d', nocache=True)
        finally:
            qa._CFG.update(orig_cfg)

        self.assertEqual(sym, '6488.TW')
        self.assertEqual(data, ok_body)
        self.assertFalse(from_cache)
        # 404 on query1 for 6488.TW must break to next candidate (6488.TWO), skipping query2 for 6488.TW
        self.assertEqual(len(seen_urls), 2)
        self.assertIn('query1.finance.yahoo.com/v8/finance/chart/6488.TW?', seen_urls[0][0])
        self.assertIn('query1.finance.yahoo.com/v8/finance/chart/6488.TWO?', seen_urls[1][0])
        self.assertEqual(seen_urls[0][1], {'headers': {'User-Agent': 'test-ua'}, 'timeout': 15, 'retries': 0})


if __name__ == '__main__':
    unittest.main()
