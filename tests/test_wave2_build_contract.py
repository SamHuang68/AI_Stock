#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Wave 2 Track C build contract tests: fail-fast anchors, dead code removal, and script order sync."""
from __future__ import annotations

import os
import re
import unittest
from pathlib import Path

import build_order
import build_v2

ROOT = Path(__file__).resolve().parents[1]


class Wave2BuildContractTests(unittest.TestCase):
    """Verify build_v2.py and build_order.py fail-fast and sync contracts."""

    def test_replace_once_fails_fast_when_anchor_missing(self) -> None:
        with self.assertRaises(RuntimeError) as ctx:
            build_v2._replace_once('<html><body></body></html>', '<!-- MISSING -->', 'X', 'missing-slot')
        self.assertIn('missing-slot', str(ctx.exception))

    def test_build_html_fails_fast_when_required_anchors_missing(self) -> None:
        src_html = (ROOT / 'stock_terminal.html').read_text(encoding='utf-8')
        anchor_mutations = [
            ('build-scripts-slot', src_html.replace(build_v2.SCRIPTS_SLOT + '\n', '')),
            ('head-open-tip-boot', src_html.replace('<head>', '<head-missing>', 1)),
            ('head-close-styles', src_html.replace('</head>', '</head-missing>', 1)),
            ('title', re.sub(r'<title>[^<]*</title>', '', src_html, count=1)),
            ('version-banner', src_html.replace('data-v2-banner', 'data-other-banner', 1)),
        ]
        for label, mutated in anchor_mutations:
            with self.subTest(anchor=label):
                with self.assertRaises(RuntimeError) as ctx:
                    build_v2.build_html(mutated, revision='testrev12345')
                self.assertIn(label, str(ctx.exception))

    def test_built_html_has_no_phantom_render_plan_or_attach_plan(self) -> None:
        built_html = (ROOT / 'stock_terminal_v2.html').read_text(encoding='utf-8')
        self.assertNotIn('renderPlan', built_html)
        self.assertNotIn('attachPlan', built_html)

    def test_build_order_current_matches_build_v2_scripts(self) -> None:
        v2_basenames = [os.path.basename(script) for script in build_v2.V2_SCRIPTS]
        self.assertEqual(build_order._CURRENT, v2_basenames)
        self.assertEqual(build_order.order_scripts(build_order._CURRENT), build_order._CURRENT)

    def test_build_order_fails_fast_on_cycle_and_missing_dependency(self) -> None:
        with self.assertRaises(RuntimeError) as cycle_ctx:
            build_order.order_scripts(['a.js', 'b.js'], deps_map={'a.js': ['b.js'], 'b.js': ['a.js']})
        self.assertIn('cycle', str(cycle_ctx.exception).lower())

        with self.assertRaises(RuntimeError) as missing_ctx:
            build_order.order_scripts(['a.js'], deps_map={'a.js': ['nonexistent.js']})
        self.assertIn('missing', str(missing_ctx.exception).lower())


if __name__ == '__main__':
    unittest.main()
