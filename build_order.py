#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_order.py — 模組載入順序的「相依宣告 + 自動排序」（藍圖 P5）

把原本散在 build_v2.py 註解裡的「須在 X 後」變成可執行的相依表，
由穩定拓樸排序自動產生正確順序，取代人工維護順序。

安全保證
--------
* 穩定排序：當目前順序「已滿足」所有相依時，輸出與輸入「完全相同」。
* 以「檔名(basename)」比對。
* Fail-fast：重複檔名、缺漏相依腳本或相依循環一律拋出 RuntimeError，不再靜默降級。

用法：被 build_v2.py import；或直接 `python build_order.py` 跑 self-test。
"""
from __future__ import annotations

import os
from typing import Sequence

# 相依宣告：key 必須排在 value(們) 之後。
DEPS: dict[str, list[str]] = {
    '研究任務.js': ['研究工作流.js'],
    '研究任務面板.js': ['研究任務.js', 'ai_runtime_client.js'],
    '估值承接研究.js': ['估值承接核心.js'],
    '研究工作台.js': ['研究工作流.js', '研究任務面板.js', 'shell_v5.js', '更新工作中心.js', '估值承接研究.js'],
    'table_sort_v5.js':     ['colors_v3.js'],
    'volume_profile_v3.js': ['pro_v2.js'],
    '策略版本.js': ['backtest_v3.js'],
    'strategy_builder_v3.js': ['backtest_v3.js', '策略版本.js'],
    'strategy_script_v3.js':  ['strategy_builder_v3.js'],
    'wizard_v3.js':         ['strategy_builder_v3.js', 'backtest_v3.js', 'drawtools_v3.js'],
    'chainmom_v3.js':       ['supplychain_v3.js'],
    'polish_v3.js':         ['chart_registry_v3.js', 'colors_v3.js'],
    'market_score_bar_v3.js': ['toast_v3.js', 'fundamental_v3.js'],
    'market_chart_v3.js':   ['toolbar_v3.js', 'polish_v3.js', 'drawtools_v3.js', 'market_score_bar_v3.js'],
    # Viz 共用視覺：所有消費面板須在 viz_v5 之後
    'viz_v5.js':            ['colors_v3.js'],
    'chip_v3.js':           ['viz_v5.js'],
    'pulse_v5.js':          ['viz_v5.js', 'market_freshness_v5.js', 'ai_runtime_client.js', 'decision_data_v5.js'],
    'decision_data_v5.js':  ['market_data_v5.js', 'feature_flags_v5.js', '投組資料契約_v5.js'],
    '更新工作_v5.js':       ['decision_data_v5.js'],
    '更新工作中心.js':       ['shell_v5.js', '更新工作_v5.js', '研究任務.js'],
    'copilot_v3.js':        ['ai_runtime_client.js'],
    'market_data_v5.js':    ['app_kernel_v5.js', 'market_freshness_v5.js'],
    'market_freshness_v5.js': ['app_kernel_v5.js'],
    'feature_flags_v5.js':  ['app_kernel_v5.js'],
    'shell_v5.js':          ['market_freshness_v5.js', 'feature_flags_v5.js'],
    'decision_v5.js':       ['viz_v5.js', 'decision_data_v5.js', 'shell_v5.js', 'ai_runtime_client.js', '更新工作_v5.js'],
    'consensus_attention_v5.js': ['decision_data_v5.js', 'decision_v5.js', 'shell_v5.js'],
    'hub_v5.js':            ['viz_v5.js'],
    'breadth_v5.js':        ['viz_v5.js'],
    'afterhours_v5.js':     ['viz_v5.js'],
    'scan_v5.js':           ['viz_v5.js'],
    'news_v5.js':           ['viz_v5.js'],
    'book_v5.js':           ['viz_v5.js', '投組資料契約_v5.js'],
    'heat_v5.js':           ['viz_v5.js'],
    'chart_visual_v5.js':   ['colors_v3.js', 'visual_system_v5.js'],
    'realtime_v3.js':       ['intraday_volume_v3.js'],
}
# 必須永遠排在最後的（market_chart 蓋過 K 線；score_bar 次末；toolbar 再前）
LAST: list[str] = ['toolbar_v3.js', 'market_score_bar_v3.js', 'market_chart_v3.js']


def order_scripts(scripts: Sequence[str], *, deps_map: dict[str, list[str]] | None = None) -> list[str]:
    """穩定拓樸排序：盡量保持原順序，只在違反相依時把節點往後挪。

    若存在重複 basename、缺少宣告的相依腳本或相依循環，立即拋出 RuntimeError。
    """
    active_deps = DEPS if deps_map is None else deps_map
    base = [os.path.basename(s) for s in scripts]
    by_base: dict[str, str] = {}
    for s, b in zip(scripts, base):
        if b in by_base:
            raise RuntimeError(f'[build_order] duplicate script basename: {b!r}')
        by_base[b] = s

    present = set(base)
    missing_errors: list[str] = []
    deps: dict[str, list[str]] = {}
    for b in base:
        declared = active_deps.get(b, [])
        missing = [d for d in declared if d not in present]
        if missing:
            missing_errors.append(f'{b} requires missing {missing}')
        deps[b] = list(declared)
    if missing_errors:
        raise RuntimeError('[build_order] missing script dependencies: ' + '; '.join(missing_errors))

    others = [b for b in base if b not in LAST]
    for b in base:
        if b in LAST:
            deps[b] = list(dict.fromkeys(deps.get(b, []) + others))

    result: list[str] = []
    placed: set[str] = set()
    remaining = list(base)
    while remaining:
        for i, b in enumerate(remaining):
            if all(d in placed for d in deps[b]):
                result.append(b)
                placed.add(b)
                remaining.pop(i)
                break
        else:
            raise RuntimeError(f'[build_order] dependency cycle detected among scripts: {remaining}')
    return [by_base[b] for b in result]


# ── 與 build_v2.py V2_SCRIPTS（經 order_scripts 後）對齊的基準清單 ──────────
_CURRENT: list[str] = [
    'colors_v3.js',
    'app_kernel_v5.js',
    'feature_flags_v5.js',
    'epistemic_badges_v5.js',
    'market_freshness_v5.js',
    'market_data_v5.js',
    '投組資料契約_v5.js',
    'decision_data_v5.js',
    '更新工作_v5.js',
    'market_intel_v5.js',
    'table_sort_v5.js',
    'viz_v5.js',
    'market_v3.js',
    'fields_v3.js',
    'chart_registry_v3.js',
    'share_v3.js',
    'datasources_v3.js',
    'etf_flow_tip_v3.js',
    'position_v2.js',
    'watch_v2.js',
    'info_v2.js',
    'pro_v2.js',
    'volume_profile_v3.js',
    'pattern_v3.js',
    'live_v2.js',
    'chip_v3.js',
    'fundamental_v3.js',
    'polish_v3.js',
    'wl_live_v3.js',
    'alert_push_v3.js',
    'backtest_v3.js',
    'indicator_cache_v3.js',
    'enhance_v3.js',
    'aftermarket_v3.js',
    'overnight_v3.js',
    'supplychain_v3.js',
    'chainmom_v3.js',
    'valuation_v3.js',
    'calendar_v3.js',
    'multichart_v3.js',
    'spread_v3.js',
    'hotkeys_v3.js',
    '策略版本.js',
    'strategy_builder_v3.js',
    'strategy_script_v3.js',
    'drawtools_v3.js',
    'etf_v3.js',
    'indices_v3.js',
    'datahealth_v3.js',
    'toast_v3.js',
    'settle_v3.js',
    'cmdpalette_v3.js',
    'dragwin_v3.js',
    'liverefresh_v3.js',
    'namesearch_v3.js',
    'intraday_volume_v3.js',
    'realtime_v3.js',
    'ai_runtime_client.js',
    '研究工作流.js',
    '研究任務.js',
    '估值承接核心.js',
    'copilot_v3.js',
    'wizard_v3.js',
    'shell_v5.js',
    '更新工作中心.js',
    '估值承接研究.js',
    '研究任務面板.js',
    '研究工作台.js',
    'wavedeck_bridge_v5.js',
    'hub_v5.js',
    'pulse_v5.js',
    'decision_v5.js',
    'consensus_attention_v5.js',
    'heat_v5.js',
    'book_v5.js',
    'scan_v5.js',
    'ai_v5.js',
    'breadth_v5.js',
    'afterhours_v5.js',
    'news_v5.js',
    'postmarket_v5.js',
    'conditional_expectation_v5.js',
    'peak_observation_v5.js',
    'peak_observation_100d_v5.js',
    'touxin_5d_v5.js',
    'stock_health_v5.js',
    'bridge_v5.js',
    'visual_system_v5.js',
    'chart_visual_v5.js',
    'daily_cache_v3.js',
    'txf_intraday_v3.js',
    'K線事件研究.js',
    'toolbar_v3.js',
    'market_score_bar_v3.js',
    'market_chart_v3.js',
]


def _selftest() -> None:
    """驗證 _CURRENT 穩定排序、相依修正與 fail-fast 契約。"""
    out = order_scripts(_CURRENT)
    assert out == _CURRENT, 'order changed!\n' + '\n'.join(
        f'{i}: {a} != {b}' for i, (a, b) in enumerate(zip(out, _CURRENT)) if a != b)
    bad = _CURRENT[:]
    i_b = bad.index('strategy_builder_v3.js')
    i_s = bad.index('strategy_script_v3.js')
    bad[i_b], bad[i_s] = bad[i_s], bad[i_b]
    fixed = order_scripts(bad)
    assert fixed.index('strategy_script_v3.js') > fixed.index('strategy_builder_v3.js'), 'dep not enforced'
    assert fixed[-1] == 'market_chart_v3.js', 'market_chart not last'
    assert fixed.index('toolbar_v3.js') < fixed.index('market_chart_v3.js')
    assert fixed.index('chart_registry_v3.js') < fixed.index('polish_v3.js')
    assert fixed.index('market_score_bar_v3.js') < fixed.index('market_chart_v3.js')
    print('build_order self-test PASSED：目前順序零變動，且相依/最後位置可強制修正。')


if __name__ == '__main__':
    _selftest()
