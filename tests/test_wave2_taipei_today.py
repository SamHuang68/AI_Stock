# -*- coding: utf-8 -*-
"""Wave 2 Track B: verify Taipei timezone unification across server modules.

Checks:
1. AST audit guaranteeing none of the 7 unified server modules calls
   ``date.today()`` (including ``datetime.date.today()`` / ``_dt.date.today()``)
   and all 7 import ``taipei_today`` from ``exchange_source_dates``.
2. ``exchange_source_dates.taipei_today()`` returns Taipei (UTC+8) calendar
   date across UTC midnight boundaries.
3. Behavioral verification across all 7 modules when ``taipei_today`` is
   patched to a specific Taipei date.
"""
from __future__ import annotations

import ast
import datetime as dt
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SERVER_DIR = ROOT / 'server'
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import benchmark_research  # noqa: E402
import etf_delta_tracker  # noqa: E402
import etf_paths  # noqa: E402
import exchange_source_dates  # noqa: E402
import margin_cycle  # noqa: E402
import pulse_extras  # noqa: E402
import tdcc_holders  # noqa: E402
import tw_index_charts  # noqa: E402

OWNED_MODULES: tuple[str, ...] = (
    'pulse_extras.py',
    'margin_cycle.py',
    'tw_index_charts.py',
    'etf_delta_tracker.py',
    'etf_paths.py',
    'tdcc_holders.py',
    'benchmark_research.py',
)


def _find_date_today_calls(tree: ast.AST) -> list[int]:
    """Return line numbers of any ``*.today()`` calls targeting ``date``."""
    lines: list[int] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not isinstance(func, ast.Attribute) or func.attr != 'today':
            continue
        owner = func.value
        is_date_owner = (
            (isinstance(owner, ast.Name) and owner.id == 'date')
            or (isinstance(owner, ast.Attribute) and owner.attr == 'date')
        )
        if is_date_owner:
            lines.append(getattr(node, 'lineno', 0))
    return sorted(lines)


def _imports_taipei_today(tree: ast.AST) -> bool:
    """Return True if the AST imports ``taipei_today`` from ``exchange_source_dates``."""
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            mod = node.module or ''
            if mod == 'exchange_source_dates' or mod.endswith('.exchange_source_dates'):
                if any(alias.name == 'taipei_today' for alias in node.names):
                    return True
    return False


class TestWave2TaipeiToday(unittest.TestCase):
    """AST and behavioral regression tests for Taipei date unification."""

    def test_owned_modules_have_no_os_local_date_today(self) -> None:
        """All 7 owned modules must import taipei_today and never call date.today()."""
        for filename in OWNED_MODULES:
            path = SERVER_DIR / filename
            source = path.read_text(encoding='utf-8')
            tree = ast.parse(source, filename=str(path))
            with self.subTest(module=filename):
                bad_lines = _find_date_today_calls(tree)
                self.assertEqual(
                    bad_lines,
                    [],
                    f'{filename} still calls date.today() at lines {bad_lines}',
                )
                self.assertTrue(
                    _imports_taipei_today(tree),
                    f'{filename} does not import taipei_today from exchange_source_dates',
                )

    def test_taipei_today_crosses_utc_midnight(self) -> None:
        """2026-10-15T16:30:00Z is 2026-10-16 00:30+08:00 in Taipei."""
        utc_instant = dt.datetime(2026, 10, 15, 16, 30, 0, tzinfo=dt.timezone.utc)

        class _FrozenDateTime(dt.datetime):
            @classmethod
            def now(cls, tz: dt.tzinfo | None = None) -> dt.datetime:
                return utc_instant.astimezone(tz) if tz is not None else utc_instant.replace(tzinfo=None)

        with mock.patch.object(exchange_source_dates, 'datetime', _FrozenDateTime):
            result = exchange_source_dates.taipei_today()

        self.assertIsInstance(result, dt.date)
        self.assertEqual(result, dt.date(2026, 10, 16))

    def test_pulse_extras_sbl_fallback_uses_taipei_today(self) -> None:
        """aggregate_sbl_rows falls back to taipei_today() when source date is empty."""
        fake_day = dt.date(2026, 10, 16)
        rows = [['2330 台積電', '100', '100000', '200', '200000']]
        with mock.patch.object(pulse_extras, 'taipei_today', return_value=fake_day):
            out = pulse_extras.aggregate_sbl_rows(rows, ds='')
        self.assertIsNotNone(out)
        assert out is not None
        self.assertEqual(out['date'], '2026-10-16')

    def test_tw_index_charts_ytd_uses_taipei_today(self) -> None:
        """_filter_rows('ytd') uses taipei_today() across the New Year UTC boundary."""
        rows = [
            ('2025-12-31', 100.0, 101.0, 99.0, 100.5, 10.0),
            ('2026-01-02', 101.0, 102.0, 100.0, 101.5, 12.0),
        ]
        with mock.patch.object(tw_index_charts, 'taipei_today', return_value=dt.date(2026, 1, 1)):
            filtered = tw_index_charts._filter_rows(rows, 'ytd')
        self.assertEqual([r[0] for r in filtered], ['2026-01-02'])

    def test_etf_paths_business_day_age_defaults_to_taipei_today(self) -> None:
        """business_day_age(latest) uses taipei_today() when today is omitted."""
        with mock.patch.object(etf_paths, 'taipei_today', return_value=dt.date(2026, 10, 16)):
            age = etf_paths.business_day_age(dt.date(2026, 10, 15))
        self.assertEqual(age, 1)

    def test_etf_delta_tracker_backfill_uses_taipei_today(self) -> None:
        """backfill(1) delegates to run(taipei_today())."""
        fake_day = dt.date(2026, 10, 16)
        with (
            mock.patch.object(etf_delta_tracker, 'taipei_today', return_value=fake_day),
            mock.patch.object(etf_delta_tracker, 'run', return_value=True) as mock_run,
        ):
            ok = etf_delta_tracker.backfill(1)
        self.assertTrue(ok)
        mock_run.assert_called_once_with(fake_day)

    def test_margin_cycle_fundamental_payload_uses_taipei_today(self) -> None:
        """margin_cycle.fundamental_payload stamps date from taipei_today()."""
        fake_day = dt.date(2026, 10, 16)
        with (
            mock.patch.object(margin_cycle, 'taipei_today', return_value=fake_day),
            mock.patch.object(margin_cycle, 'get_chart', return_value={'risk': {}}),
        ):
            payload = margin_cycle.fundamental_payload()
        self.assertEqual(payload['date'], '20261016')

    def test_tdcc_holders_fundamental_payload_uses_taipei_today(self) -> None:
        """tdcc_holders.fundamental_payload stamps date from taipei_today()."""
        fake_day = dt.date(2026, 10, 16)
        with (
            mock.patch.object(tdcc_holders, 'taipei_today', return_value=fake_day),
            mock.patch.object(tdcc_holders, 'get_chart', return_value={'risk': {}}),
        ):
            payload = tdcc_holders.fundamental_payload('2330')
        self.assertEqual(payload['date'], '20261016')

    def test_benchmark_research_snapshot_stale_uses_taipei_today(self) -> None:
        """benchmark_research.snapshot computes staleness from taipei_today()."""
        with tempfile.TemporaryDirectory() as tmpdir:
            csv_path = os.path.join(tmpdir, 'tai50_daily.csv')
            with open(csv_path, 'w', encoding='utf-8', newline='') as fh:
                fh.write('date,priceIndex,totalReturnIndex\n')
                fh.write('2026-10-14,10000.0,20000.0\n')
            with (
                mock.patch.object(benchmark_research, '_local_product_series', return_value={}),
                mock.patch('台股交易參考.verified_sessions', return_value=['2026-10-14']),
            ):
                with mock.patch.object(benchmark_research, 'taipei_today', return_value=dt.date(2026, 10, 16)):
                    fresh_snap = benchmark_research.snapshot(allow_network=False, path=csv_path)
                with mock.patch.object(benchmark_research, 'taipei_today', return_value=dt.date(2026, 10, 25)):
                    stale_snap = benchmark_research.snapshot(allow_network=False, path=csv_path)
        self.assertFalse(fresh_snap['FTSE_TAIWAN_50']['stale'])
        self.assertTrue(stale_snap['FTSE_TAIWAN_50']['stale'])


if __name__ == '__main__':
    unittest.main()
