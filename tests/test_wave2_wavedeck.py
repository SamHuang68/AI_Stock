#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Wave 2 targeted unit tests: WaveDeck mode isolation and ResourceWarning hygiene."""
from __future__ import annotations

import importlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
WAVEDECK_ROOT = ROOT / "wavedeck"


def _load_wavedeck_modules() -> tuple[dict[str, Any], dict[str, Any]]:
    """Load WaveDeck `server.*` modules in an isolated sys.modules window."""
    prior = {
        name: mod
        for name, mod in list(sys.modules.items())
        if name == "server" or name.startswith("server.")
    }
    for name in list(prior):
        sys.modules.pop(name, None)

    wd_str = str(WAVEDECK_ROOT)
    added_path = wd_str not in sys.path
    if added_path:
        sys.path.insert(0, wd_str)

    loaded: dict[str, Any] = {}
    try:
        for mod_name in (
            "server.state",
            "server.config",
            "server.broker",
            "server.risk",
            "server.audit",
            "server.paper_account",
            "server.engine",
            "server.server",
        ):
            loaded[mod_name] = importlib.import_module(mod_name)
    finally:
        for name in [
            name
            for name in list(sys.modules)
            if name == "server" or name.startswith("server.")
        ]:
            sys.modules.pop(name, None)
        sys.modules.update(prior)
        if added_path and wd_str in sys.path:
            sys.path.remove(wd_str)
    return loaded, prior


class WaveDeckWave2Tests(unittest.TestCase):
    """Targeted tests for WaveDeck mode isolation and lazy instance lock."""

    def setUp(self) -> None:
        self._mods, _ = _load_wavedeck_modules()
        self.wd_state = self._mods["server.state"]
        self.wd_config = self._mods["server.config"]
        self.wd_broker = self._mods["server.broker"]
        self.wd_risk = self._mods["server.risk"]
        self.wd_audit = self._mods["server.audit"]
        self.wd_engine = self._mods["server.engine"]
        self.wd_server = self._mods["server.server"]

    def _isolated_env(self, td: str) -> list[Any]:
        """Build context managers isolating WaveDeck runtime, config, audit, and master dir."""
        base = Path(td)
        master_dir = base / "master"
        master_dir.mkdir(parents=True, exist_ok=True)
        cfg_path = base / "wavedeck_config.json"
        state_path = base / "runtime_state.json"

        cfg_data = {
            "provider": "heuristic",
            "mode": "paper",
            "paper_account": {"starting_equity": 1_000_000, "point_value": 200},
            "broker": {
                "kind": "paper",
                "txt_dir": str(master_dir),
                "target_file": "target_position.txt",
                "account_file": "account_position.txt",
                "strategy_file": "strategy_position.txt",
                "signal_file": "order_signal.txt",
            },
        }
        cfg_path.write_text(json.dumps(cfg_data), encoding="utf-8")

        return [
            mock.patch.object(self.wd_state, "DATA", base),
            mock.patch.object(self.wd_state, "STATE_PATH", state_path),
            mock.patch.object(self.wd_config, "DATA", base),
            mock.patch.object(self.wd_config, "CONFIG_PATH", cfg_path),
            mock.patch.object(self.wd_audit, "DATA", base),
            mock.patch.object(self.wd_engine, "push_async"),
        ]

    def test_default_state_has_zero_initial_lots_and_loads_legacy_state(self) -> None:
        """_default_state() starts with 0 lots; existing runtime_state.json still loads."""
        default = self.wd_state._default_state()
        self.assertEqual(
            default["positions"],
            {"ai_suggested": 0, "txt_target": 0, "strategy": 0, "account": 0},
        )
        self.assertEqual(default["mode_snapshots"], {})

        # Backward compatibility: legacy runtime_state.json without mode_snapshots
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            state_path = base / "runtime_state.json"
            legacy = {
                "mode": "paper",
                "fsm": "InPosition",
                "positions": {"ai_suggested": 2, "txt_target": 2, "strategy": 2, "account": 2},
            }
            state_path.write_text(json.dumps(legacy), encoding="utf-8")
            with mock.patch.object(self.wd_state, "DATA", base), mock.patch.object(
                self.wd_state, "STATE_PATH", state_path
            ):
                runtime = self.wd_state.Runtime()
                snap = runtime.snapshot()
                self.assertEqual(snap["positions"]["account"], 2)
                self.assertEqual(snap["fsm"], "InPosition")
                self.assertEqual(snap["mode_snapshots"], {})

    def test_paper_live_paper_roundtrip_isolates_positions_and_avoids_ledger_mismatch(self) -> None:
        """paper -> live -> paper isolates positions and keeps paper daily_dd_known valid."""
        with tempfile.TemporaryDirectory() as td:
            master_dir = Path(td) / "master"
            patches = self._isolated_env(td)
            with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5]:
                runtime = self.wd_state.Runtime()
                with mock.patch.object(self.wd_engine, "RUNTIME", runtime):
                    # 1. Fresh paper start has 0 lots and valid paper_sim equity
                    st0 = self.wd_engine.refresh_account()
                    self.assertEqual(st0["positions"]["account"], 0)
                    self.assertEqual(st0["account"]["equity_status"], "measured")
                    self.assertTrue(self.wd_risk.daily_dd_known(st0))

                    # 2. Execute a 2-lot paper fill
                    applied = self.wd_broker.PaperBroker().apply_intent(
                        runtime.snapshot(),
                        {"action": "ENTER_LONG", "action_label": "紙上多單"},
                        2,
                    )
                    self.wd_engine._apply_patch(runtime.snapshot(), applied)
                    st_paper = self.wd_engine.refresh_account()
                    self.assertEqual(st_paper["positions"]["account"], 2)
                    self.assertEqual(st_paper["paper_ledger"]["position"], 2)
                    self.assertEqual(st_paper["account"]["equity_status"], "measured")
                    self.assertTrue(self.wd_risk.daily_dd_known(st_paper))

                    # 3. Prepare live txt_master files with 5 lots and switch to live
                    (master_dir / "account_position.txt").write_text("TXF 5\n", encoding="utf-8")
                    (master_dir / "strategy_position.txt").write_text("TXF 5\n", encoding="utf-8")
                    (master_dir / "target_position.txt").write_text("TXF 5\n", encoding="utf-8")

                    res_live = self.wd_engine.set_exec_mode("live")
                    self.assertTrue(res_live["ok"])
                    self.assertEqual(res_live["mode"], "live")
                    self.assertEqual(res_live["broker"], "txt_master")
                    st_live = res_live["state"]
                    self.assertEqual(st_live["positions"]["account"], 5)
                    self.assertTrue(st_live["account"]["reference"])
                    self.assertEqual(
                        st_live["mode_snapshots"]["paper"]["positions"]["account"],
                        2,
                    )

                    # 4. Switch back to paper: paper 2 lots restored, no ledger_mismatch
                    res_paper = self.wd_engine.set_exec_mode("paper")
                    self.assertTrue(res_paper["ok"])
                    self.assertEqual(res_paper["mode"], "paper")
                    st_back = res_paper["state"]
                    self.assertEqual(st_back["positions"]["account"], 2)
                    self.assertEqual(st_back["account"]["source"], "paper_sim")
                    self.assertEqual(st_back["account"]["equity_status"], "measured")
                    self.assertTrue(self.wd_risk.daily_dd_known(st_back))
                    self.assertEqual(
                        st_back["mode_snapshots"]["live"]["positions"]["account"],
                        5,
                    )

    def test_mode_switch_refused_when_execution_pending(self) -> None:
        """Both set_exec_mode and set_broker refuse switching while execution_pending."""
        with tempfile.TemporaryDirectory() as td:
            patches = self._isolated_env(td)
            with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5]:
                runtime = self.wd_state.Runtime()
                runtime.patch(
                    mode="paper",
                    positions={"ai_suggested": 1, "txt_target": 1, "strategy": 0, "account": 0},
                    execution={
                        "order_id": "pending-ord-1",
                        "symbol": "TXF",
                        "target": 1,
                        "status": "sent",
                        "position_confirmed": False,
                    },
                )
                before = runtime.snapshot()
                with mock.patch.object(self.wd_engine, "RUNTIME", runtime):
                    res_mode = self.wd_engine.set_exec_mode("live")
                    self.assertFalse(res_mode["ok"])
                    self.assertTrue(res_mode["blocked"])
                    self.assertIn("禁止切換", res_mode["error"])
                    self.assertEqual(res_mode["mode"], "paper")

                    res_broker = self.wd_engine.set_broker("txt_master")
                    self.assertFalse(res_broker["ok"])
                    self.assertTrue(res_broker["blocked"])
                    self.assertEqual(res_broker["mode"], "paper")

                    # Neither runtime state nor persisted config was mutated
                    after = runtime.snapshot()
                    self.assertEqual(after["mode"], "paper")
                    self.assertEqual(after["positions"], before["positions"])
                    self.assertEqual(after["execution"], before["execution"])
                    self.assertEqual(self.wd_config.load_config()["mode"], "paper")

    def test_importing_wavedeck_server_does_not_acquire_lock_or_leak_fd(self) -> None:
        """Importing wavedeck.server.server must not acquire _INSTANCE_LOCK."""
        prior = {
            name: mod
            for name, mod in list(sys.modules.items())
            if name == "server" or name.startswith("server.")
        }
        for name in list(prior):
            sys.modules.pop(name, None)

        wd_str = str(WAVEDECK_ROOT)
        added_path = wd_str not in sys.path
        if added_path:
            sys.path.insert(0, wd_str)

        try:
            lock_mod = importlib.import_module("server.程序單例")
            with mock.patch.object(
                lock_mod,
                "acquire",
                side_effect=AssertionError("acquire() must not be called at import time"),
            ) as mock_acquire:
                srv_mod = importlib.import_module("server.server")
                self.assertIsNone(srv_mod._INSTANCE_LOCK)
                self.assertEqual(srv_mod.PRIVATE_WEB_PORTS, frozenset({18434, 18435}))
                mock_acquire.assert_not_called()
        finally:
            for name in [
                name
                for name in list(sys.modules)
                if name == "server" or name.startswith("server.")
            ]:
                sys.modules.pop(name, None)
            sys.modules.update(prior)
            if added_path and wd_str in sys.path:
                sys.path.remove(wd_str)


if __name__ == "__main__":
    unittest.main()
