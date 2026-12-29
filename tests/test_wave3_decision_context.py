#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Wave 3 targeted tests for decision_context cleanup and decision_guards extraction."""
from __future__ import annotations

import copy
import os
import sys
import tempfile
import threading
import types
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'server'), str(ROOT / 'tests')]

import decision_context as dc  # noqa: E402
import decision_guards as dg  # noqa: E402
from test_decision_context import pulse  # noqa: E402

TW = timezone(timedelta(hours=8))
PROFILE = {
    'baseGrossExposure': 70,
    'maxGrossExposure': 90,
    'maxLeverage': 1,
    'maxSingleNameWeight': 100,
    'maxSectorWeight': 100,
    'maxPortfolioBeta': 10,
    'maxDailyVaR': 10,
    'investmentHorizon': 'swing',
}


def _observed_pulse(observed: str) -> dict:
    """Build a valid observed pulse fixture with matching date and updatedAt."""
    out = pulse(updated=observed)
    out['date'] = observed[:10]
    out['updatedAt'] = observed
    return out


class DecisionGuardsExtractionTests(unittest.TestCase):
    """Verify standalone guard/envelope behavior and exact re-export identity."""

    def test_reexport_identity_in_decision_context(self) -> None:
        """All extracted symbols must be identical objects on decision_context."""
        exported = (
            'OFF_REFERENCE_MIN_PCT',
            'OPTIONS_OFF_SPOT_PCT',
            'REQUIRED_RISK_PROFILE',
            'TW_TZ',
            '_action_envelope',
            '_clamp',
            '_completed_trading_day',
            '_guard_key_levels',
            '_guard_options_structure',
            '_live_reference',
            '_number',
            '_position_range',
            '_trading_day_checker',
        )
        for name in exported:
            with self.subTest(symbol=name):
                self.assertIs(getattr(dc, name), getattr(dg, name))

    def test_guard_key_levels_standalone(self) -> None:
        """_guard_key_levels flags offReference when live quote deviates >= max(2%, 2*ATR%)."""
        now = datetime(2026, 10, 5, 20, 30, tzinfo=TW)
        key_levels = {
            'referenceDate': '2026-10-05',
            'referenceBar': {'close': 48000.0},
            'atr': {'pct': 1.0},
            'quality': {'stale': False},
        }
        sq = {'twii': {'status': 'unknown'}, 'txf': {'status': 'observed', 'asOf': now.isoformat()}}
        guarded = dg._guard_key_levels(key_levels, {'price': 48000.0}, {'price': 49200.0}, sq, now)
        self.assertTrue(guarded['quality']['offReference'])
        self.assertFalse(guarded['quality']['levelsActionable'])
        self.assertAlmostEqual(guarded['quality']['liveDeviationPct'], 2.5, places=2)

    def test_guard_options_structure_standalone(self) -> None:
        """_guard_options_structure disables modeled scenarios when live spot deviates >= 3%."""
        options = {
            'observed': {'spot': 48000.0},
            'modeled': {'eligible': True},
            'quality': {'warnings': []},
        }
        sq = {'twii': {'status': 'observed', 'asOf': '2026-10-05T13:33:00+08:00'}, 'txf': {'status': 'unknown'}}
        guarded = dg._guard_options_structure(options, {'price': 50000.0}, {}, sq)
        self.assertTrue(guarded['quality']['offReference'])
        self.assertFalse(guarded['modeled']['eligible'])
        self.assertEqual(guarded['modeled']['disabledReason'], 'live_price_far_from_chain_spot')
        self.assertIn('LIVE_PRICE_FAR_FROM_CHAIN_SPOT', guarded['quality']['warnings'])

    def test_action_envelope_and_position_range_standalone(self) -> None:
        """_action_envelope enforces breadth-divergence lock and computes bounded positionRange."""
        divergences = [{
            'id': 'INDEX_UP_BREADTH_DOWN',
            'confidence': 0.85,
            'confirmation': 'advRatio >= 0.50',
            'invalidation': 'close below pivot',
        }]
        levels = {'levels': {'r1': 23100.0, 's1': 22700.0}, 'quality': {'stale': False, 'levelsActionable': True}}
        env = dg._action_envelope('NARROW_RALLY', divergences, levels, 0.8, PROFILE, None, None)
        self.assertEqual(env['posture'], 'LIMIT_NEW_RISK')
        self.assertIn('ADD_LEVERAGE', env['restricted'])
        self.assertIn('CHASE_GAP_UP', env['prohibited'])
        self.assertIn('breadth_divergence_risk_lock', env['constraints'])
        self.assertIsNotNone(env['positionRange'])
        self.assertLessEqual(env['positionRange']['upperPct'], PROFILE['maxGrossExposure'])


class DeadCodeAndDeepCopyCleanupTests(unittest.TestCase):
    """Verify dead legacy DB plumbing and unused _recent deep copies are removed."""

    def test_dead_symbols_removed(self) -> None:
        """Unused _recent, _connect, _db_ready, and _db_lock should no longer exist."""
        for dead in ('_recent', '_connect', '_db_ready', '_db_lock'):
            with self.subTest(symbol=dead):
                self.assertFalse(hasattr(dc, dead))

    def test_install_committed_does_not_perform_extra_recent_deepcopy(self) -> None:
        """_install_committed should deepcopy only context and inputs (2 calls, not 3)."""
        saved = {
            'context': {'publishedAt': '2026-08-11T09:00:00+08:00', 'regime': {'id': 'BROAD_RISK_ON'}},
            'inputs': {'pulse': {'updatedAt': '2026-08-11T09:00:00+08:00'}},
        }
        with patch.object(dc, '_latest_context', None), \
                patch.object(dc, '_latest_inputs', None), \
                patch.object(dc, '_active_db_path', None), \
                patch.object(dc.copy, 'deepcopy', wraps=copy.deepcopy) as spy_deepcopy:
            dc._install_committed(saved, 'dummy.db', elapsed_ms=3)
        self.assertEqual(spy_deepcopy.call_count, 2)


class UpdateOptionsStructureConcurrencyTests(unittest.TestCase):
    """Verify update_options_structure serializes cleanly with concurrent publish_context."""

    def setUp(self) -> None:
        flags = patch.dict(os.environ, {'ST_SHADOW_EARLY_WARNING': '1', 'ST_SHADOW_OVERNIGHT_INTRADAY': '1'})
        flags.start()
        self.addCleanup(flags.stop)
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.db_path = str(Path(self.folder.name) / 'decision.db')
        self.trace_path = str(Path(self.folder.name) / 'trace.jsonl')
        self.warning = Mock(return_value={})
        self.delivery = Mock()
        replacements = {
            'early_warning': types.SimpleNamespace(DB_PATH='unused', process_context=self.warning),
            'overnight_intraday': types.SimpleNamespace(latest_cached=lambda *args: None),
            'alert_daemon': types.SimpleNamespace(deliver_signal_events=self.delivery),
        }
        for patcher in (
            patch.dict(sys.modules, replacements),
            patch.object(dc, '_latest_context', None),
            patch.object(dc, '_latest_inputs', None),
            patch.object(dc, '_active_db_path', None),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_concurrent_publish_and_options_refresh_do_not_drop_txo_update(self) -> None:
        """When publish_context is in flight, update_options_structure waits and applies to the latest pulse."""
        p1 = _observed_pulse('2026-08-11T09:00:00+08:00')
        c1 = dc.build_decision_context(p1, now=datetime.fromisoformat(p1['updatedAt']))
        dc.publish_context(c1, pulse=p1, build_kwargs={'now': datetime.fromisoformat(p1['updatedAt'])},
                           db_path=self.db_path, trace_path=self.trace_path)

        entered_p2 = threading.Event()
        release_p2 = threading.Event()
        real_warning = self.warning

        def blocking_warning(context, *args, **kwargs):
            if context.get('asOf') == '2026-08-11T09:01:00+08:00' and not entered_p2.is_set():
                entered_p2.set()
                if not release_p2.wait(3):
                    raise AssertionError('p2 publish was not released')
            return {}

        real_warning.side_effect = blocking_warning
        real_publish = dc.publish_context

        def isolated_publish(context, **kwargs):
            kwargs.setdefault('db_path', self.db_path)
            kwargs.setdefault('trace_path', self.trace_path)
            return real_publish(context, **kwargs)

        p2 = _observed_pulse('2026-08-11T09:01:00+08:00')
        c2 = dc.build_decision_context(p2, now=datetime.fromisoformat(p2['updatedAt']))
        txo_payload = {'status': 'ready', 'observed': {'expiry': '2026-08-19', 'tradeDate': '2026-08-11', 'rowCount': 12}}

        with patch.object(dc, 'publish_context', side_effect=isolated_publish):
            with ThreadPoolExecutor(max_workers=2) as pool:
                fut_p2 = pool.submit(
                    real_publish, c2, pulse=p2,
                    build_kwargs={'now': datetime.fromisoformat(p2['updatedAt'])},
                    db_path=self.db_path, trace_path=self.trace_path,
                )
                self.assertTrue(entered_p2.wait(3))
                fut_txo = pool.submit(dc.update_options_structure, txo_payload)
                release_p2.set()
                res_p2 = fut_p2.result(timeout=3)
                res_txo = fut_txo.result(timeout=3)

        self.assertEqual(res_p2['publicationStatus'], 'accepted')
        self.assertEqual(res_txo['publicationStatus'], 'accepted')
        self.assertEqual(res_txo['asOf'], '2026-08-11T09:01:00+08:00')
        self.assertEqual(res_txo['optionsStructure']['status'], 'ready')
        self.assertEqual(dc._latest_context['asOf'], '2026-08-11T09:01:00+08:00')
        self.assertEqual(dc._latest_context['optionsStructure']['status'], 'ready')


if __name__ == '__main__':
    unittest.main()
