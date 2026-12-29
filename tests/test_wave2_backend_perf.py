"""Targeted Wave 2 backend concurrency and performance unit tests."""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / 'server') not in sys.path:
    sys.path.insert(0, str(ROOT / 'server'))

from deadline import BoundedExecutor
import early_warning as ew
import job_queue
import 預警研究驗證 as research


def _load_server_module(name: str):
    """Load server/server.py as an isolated test module."""
    spec = importlib.util.spec_from_file_location(name, ROOT / 'server/server.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PoolIsolationTests(unittest.TestCase):
    """Verify low-latency quote pool is isolated from heavy full-market scan pool."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.srv = _load_server_module('st_server_wave2_pool_test')
        cls.addClassCleanup(cls.srv._quote_pool.shutdown)
        cls.addClassCleanup(cls.srv._scan_pool.shutdown)

    def test_quote_and_scan_pools_are_distinct_bounded_executors(self) -> None:
        """_quote_pool (aliased by _pool) and _scan_pool must be separate BoundedExecutors."""
        self.assertIsInstance(self.srv._quote_pool, BoundedExecutor)
        self.assertIsInstance(self.srv._scan_pool, BoundedExecutor)
        self.assertIs(self.srv._pool, self.srv._quote_pool)
        self.assertIsNot(self.srv._quote_pool, self.srv._scan_pool)

    def test_saturated_scan_pool_does_not_block_quote_batch(self) -> None:
        """A fully occupied scan pool must not stall /yf/batch quote requests."""
        tiny_scan = BoundedExecutor(1, 2, prefix='test-scan')
        tiny_quote = BoundedExecutor(2, 8, prefix='test-quote')
        self.addCleanup(tiny_scan.shutdown)
        self.addCleanup(tiny_quote.shutdown)

        scan_started = threading.Event()
        release_scan = threading.Event()
        quote_done = threading.Event()

        def fake_fetch(sym: str, *args, **kwargs):
            if sym == 'SCAN.TW':
                scan_started.set()
                release_scan.wait(timeout=3.0)
                return sym, None, False
            return sym, json.dumps({'chart': {'result': [{'meta': {'symbol': sym}}]}}), False

        with mock.patch.object(self.srv, '_scan_pool', tiny_scan), \
                mock.patch.object(self.srv, '_quote_pool', tiny_quote), \
                mock.patch.object(self.srv, '_pool', tiny_quote), \
                mock.patch.object(self.srv, 'fetch_one', side_effect=fake_fetch):
            # Occupy the entire scan pool in a background thread.
            scan_handler = self.srv.Handler.__new__(self.srv.Handler)
            scan_thread = threading.Thread(
                target=scan_handler._focus_scan_pool,
                args=({'SCAN': 'SCAN.TW'}, 'TW', {}),
                daemon=True,
            )
            scan_thread.start()
            self.assertTrue(scan_started.wait(timeout=2.0), 'scan worker did not start')

            # Run /yf/batch while _scan_pool is 100% blocked.
            quote_handler = self.srv.Handler.__new__(self.srv.Handler)
            quote_handler.path = '/yf/batch?syms=2330.TW,2317.TW'
            quote_payload = {}

            def capture_ok(body: bytes) -> None:
                quote_payload.update(json.loads(body))
                quote_done.set()

            quote_handler._ok = capture_ok
            quote_handler._handle_batch()

            self.assertTrue(quote_done.is_set(), 'quote batch should finish without waiting for scan pool')
            self.assertEqual(set(quote_payload.keys()), {'2330.TW', '2317.TW'})
            self.assertGreaterEqual(tiny_quote.status()['completed'], 2)

            release_scan.set()
            scan_thread.join(timeout=3.0)
            self.assertFalse(scan_thread.is_alive())

    def test_screen3_uses_scan_pool_and_chunks_beyond_max_in_flight(self) -> None:
        """_handle_screen3 must route through _scan_pool without dropping symbols above maxInFlight."""
        tiny_scan = BoundedExecutor(2, 2, prefix='test-screen3-scan')
        self.addCleanup(tiny_scan.shutdown)
        fetched: list[str] = []
        fetch_lock = threading.Lock()

        def fake_fetch(sym: str, *args, **kwargs):
            with fetch_lock:
                fetched.append(sym)
            return sym, None, False

        handler = self.srv.Handler.__new__(self.srv.Handler)
        responses: list[dict] = []
        handler._ok = lambda b: responses.append(json.loads(b))
        handler._err = lambda msg, code=400: self.fail(f'unexpected error {code}: {msg}')

        symbols = ['2330', '2317', '2454', '2308', '2881']
        with mock.patch.object(self.srv, '_scan_pool', tiny_scan), \
                mock.patch.object(self.srv, 'read_json_body', return_value={'symbols': symbols}), \
                mock.patch.object(self.srv, 'fetch_one', side_effect=fake_fetch):
            handler._handle_screen3()

        self.assertEqual(len(responses), 1)
        self.assertEqual(responses[0]['scanned'], len(symbols))
        self.assertEqual(sorted(fetched), sorted(f'{s}.TW' for s in symbols))
        self.assertEqual(tiny_scan.status()['completed'], len(symbols))


class MacroBackfillQueueTests(unittest.TestCase):
    """Verify _handle_macro_backfill submits coalesced jobs via DurableJobQueue without raw Threads."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.srv = _load_server_module('st_server_wave2_macro_test')
        cls.addClassCleanup(cls.srv._quote_pool.shutdown)
        cls.addClassCleanup(cls.srv._scan_pool.shutdown)

    def test_macro_backfill_coalesces_on_durable_queue_without_raw_thread(self) -> None:
        """Duplicate POST /macro/backfill-mix calls coalesce and never spawn bare threading.Thread."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / 'jobs.sqlite3'
            queue = job_queue.DurableJobQueue(str(db_path), capacity=8)
            queue.start()
            prev_durable = job_queue._durable_default
            job_queue._durable_default = queue
            try:
                started = threading.Event()
                release = threading.Event()
                macro = importlib.import_module('macro_track')

                def slow_backfill(start_date, *, step_days):
                    started.set()
                    release.wait(timeout=3.0)
                    return 5

                def invoke_backfill(payload: dict) -> dict:
                    handler = self.srv.Handler.__new__(self.srv.Handler)
                    handler.path = '/macro/backfill-mix'
                    handler._read_json_body = lambda max_bytes=16384: payload
                    out = {}
                    handler._ok = lambda b: out.update(json.loads(b))
                    handler._err = lambda msg, code=400: self.fail(f'unexpected error {code}: {msg}')
                    handler._handle_macro_backfill()
                    return out

                with mock.patch.object(macro, 'backfill_margin_mix', side_effect=slow_backfill) as backfill_mock, \
                        mock.patch.object(self.srv.threading, 'Thread', side_effect=AssertionError('raw Thread forbidden')):
                    first = invoke_backfill({'start': '2026-10-01', 'step': 7})
                    self.assertTrue(first['ok'])
                    self.assertTrue(first['started'])
                    self.assertFalse(first['coalesced'])
                    self.assertTrue(first.get('jobId'))
                    self.assertTrue(started.wait(timeout=2.0), 'queued backfill job did not start')

                    second = invoke_backfill({'start': '2026-10-01', 'step': 7})
                    self.assertTrue(second['ok'])
                    self.assertFalse(second['started'])
                    self.assertTrue(second['coalesced'])
                    self.assertEqual(second.get('jobId'), first.get('jobId'))

                    release.set()
                    # Wait briefly for worker completion before checking call count.
                    deadline = threading.Event()
                    for _ in range(40):
                        job = queue.get(first['jobId'])
                        if job and job['status'] == 'succeeded':
                            break
                        deadline.wait(0.05)

                    final_job = queue.get(first['jobId'])
                    self.assertIsNotNone(final_job)
                    self.assertEqual(final_job['status'], 'succeeded')
                    backfill_mock.assert_called_once()
            finally:
                job_queue._durable_default = prev_durable
                queue.stop(timeout=3.0)


class ResearchValidationWritePerfTests(unittest.TestCase):
    """Verify 預警研究驗證.write filters completed rows in SQL and computes identical outcomes."""

    def test_write_skips_already_completed_historical_rows_in_sql(self) -> None:
        """Completed historical observations must not be re-fetched or re-parsed on subsequent writes."""
        days = [
            '2026-09-01', '2026-09-02', '2026-09-03', '2026-09-04',
            '2026-09-07', '2026-09-08', '2026-09-09', '2026-09-10',
            '2026-09-11', '2026-09-14', '2026-09-15', '2026-09-16',
        ]
        cal = {
            'status': 'ready', 'market': 'TW', 'dates': days, 'years': [2026],
            'version': research.digest(days), 'source': 'TWSE開休市',
            'sourceAsOf': '2026-08-31T00:00:00+00:00',
        }

        def make_fixture(at: datetime):
            stamp = at.isoformat()
            context = {
                'ok': True, 'asOf': stamp, 'dataQuality': {'freshness': 1, 'completeness': 1},
                'scenario': {'breadth': {'value': 0.9, 'raw': {}}, 'flow': {'value': 0.9, 'raw': {}},
                             'sector': {'value': 0.9, 'raw': {}}},
                'evidence': [{'id': key, 'asOf': stamp} for key in
                             ['breadth.stock_scope', 'breadth.velocity', 'flow.institutional', 'flow.tx_oi']],
            }
            pulse = {
                'ok': True, 'updatedAt': stamp,
                'marketSnapshot': {'quotes': {
                    '^TWII': {'price': 100, 'tradeDate': stamp[:10], 'changePct': 2,
                              'market': {'asOf': stamp, 'source': 'TWSE', 'session': 'regular'}},
                    '__TXF__': {'changePct': 2, 'market': {'asOf': stamp, 'source': 'TAIFEX', 'session': 'regular'}},
                }},
                'global': [{'symbol': s, 'changePct': 2, 'asOf': stamp} for s in ['^SOX', '^IXIC', 'TSM']],
                'signalQuotes': [{'symbol': '2330.TW', 'changePct': 2, 'asOf': stamp}],
            }
            return context, pulse

        def make_closes(close_days: list[str], close: float = 103.0):
            return [{
                'date': day, 'close': close, 'source': 'TWSE',
                'asOf': day + 'T06:00:00+00:00', 'observedAt': day + 'T06:01:00+00:00', 'issues': [],
            } for day in close_days]

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / 'study.db'
            day1 = datetime(2026, 9, 1, 6, tzinfo=timezone.utc)
            day2 = datetime(2026, 9, 9, 11, tzinfo=timezone.utc)
            day3 = datetime(2026, 9, 10, 6, tzinfo=timezone.utc)

            with closing(sqlite3.connect(db_path)) as conn, conn:
                # Day 1: freeze initial 4 observations (all immature).
                ctx1, pulse1 = make_fixture(day1)
                eval1 = ew.evaluate_context(ctx1, pulse1, now=day1)
                research.write(
                    conn, ctx1, pulse1, None, eval1, eval1['signals'],
                    ew._market_reference(pulse1, day1.isoformat()), cal,
                    day1.isoformat(), [], ew._research_rules_digest(),
                )
                day1_ids = {
                    row[0] for row in conn.execute('SELECT observation_id FROM signal_research_observations')
                }
                self.assertEqual(len(day1_ids), 4)

                # Day 2 (after all 1/3/5 horizons for Day 1 are mature): resolve Day 1 outcomes.
                ctx2, pulse2 = make_fixture(day2)
                eval2 = ew.evaluate_context(ctx2, pulse2, now=day2)
                summary2 = research.write(
                    conn, ctx2, pulse2, None, eval2, eval2['signals'],
                    ew._market_reference(pulse2, day2.isoformat()), cal,
                    day2.isoformat(), make_closes(days[1:7]), ew._research_rules_digest(),
                )
                # All 4 Day-1 observations must now have 3 outcomes each (1, 3, 5).
                for obs_id in day1_ids:
                    cnt = conn.execute(
                        'SELECT COUNT(*) FROM signal_research_outcomes WHERE observation_id=?', (obs_id,)
                    ).fetchone()[0]
                    self.assertEqual(cnt, 3)

                # Day 3: SQL pending query must exclude all completed Day-1 rows.
                pending_before = {obs_id for obs_id, _ in research._pending_observations(conn)}
                self.assertTrue(day1_ids.isdisjoint(pending_before))

                resolved_ids: list[str] = []
                real_resolve = research.resolve

                def spy_resolve(record: dict, market_sessions: list[dict], now: str):
                    resolved_ids.append(record['observationId'])
                    return real_resolve(record, market_sessions, now)

                ctx3, pulse3 = make_fixture(day3)
                eval3 = ew.evaluate_context(ctx3, pulse3, now=day3)
                with mock.patch.object(research, 'resolve', side_effect=spy_resolve):
                    summary3 = research.write(
                        conn, ctx3, pulse3, None, eval3, eval3['signals'],
                        ew._market_reference(pulse3, day3.isoformat()), cal,
                        day3.isoformat(), make_closes(days[1:8]), ew._research_rules_digest(),
                    )

                self.assertTrue(day1_ids.isdisjoint(resolved_ids), 'completed Day-1 rows must not be re-resolved')
                self.assertEqual(summary2['observations'], 8)
                self.assertEqual(summary3['observations'], 12)


if __name__ == '__main__':
    unittest.main()
