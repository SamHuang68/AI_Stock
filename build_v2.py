#!/usr/bin/env python3
"""
Build stock_terminal_v2.html from stock_terminal.html.

Deterministic, fail-fast HTML bundler for Stock Terminal v5 tip UX.
Re-run any time you update stock_terminal.html or frontend modules under src/.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
from typing import Sequence

from build_order import order_scripts

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, 'stock_terminal.html')
SCRIPTS_SLOT = '<!-- ST_BUILD_SCRIPTS -->'


def _read_version(root: str = ROOT) -> str:
    """單一真理：根目錄 VERSION。"""
    path = os.path.join(root, 'VERSION')
    try:
        with open(path, 'r', encoding='utf-8') as vf:
            for line in vf:
                v = line.strip()
                if v and not v.startswith('#'):
                    return v
    except OSError:
        pass
    return '5.0'


ST_VERSION = _read_version()

# Scripts injected (in order):
_RAW_V2_SCRIPTS: list[str] = [
    'src/core/colors_v3.js',   # 顏色管理表(單一真理來源,須最先載入)
    'src/core/table_sort_v5.js',  # 全域資料表三段排序（動態面板自動接入）
    'src/ui/viz_v5.js',        # v5.0: 文字→視覺共用元件(須在 colors 後、各面板前)
    'src/core/market_v3.js',   # 台股/美股 universe lookup(權威判市場+名稱,可更新)
    'src/core/fields_v3.js',   # 欄位型別定義+全域滾輪防護(單一真理來源,須最先載入)
    'src/core/chart_registry_v3.js',  # H0: macro/特殊圖 primaryKey（須在 polish 前）
    'src/ui/share_v3.js',      # 分析結果寄送 Telegram/Email(單一來源,各分析面板共用)
    'src/ui/datasources_v3.js',  # 資料源管理表 + 一鍵更新
    'src/core/etf_flow_tip_v3.js',  # 自選股 ETF 增減碼徽章浮動視窗(列出是哪幾檔 ETF)
    'src/core/position_v2.js', 'src/core/watch_v2.js', 'src/core/info_v2.js', 'src/core/pro_v2.js',
    'src/chart/volume_profile_v3.js',           # v3.8 E: 成交金額 Volume Profile (覆寫 pro_v2 POC，須在其後)
    'src/chart/pattern_v3.js', 'src/core/live_v2.js',
    'src/fundamental/chip_v3.js',
    'src/fundamental/fundamental_v3.js',              # v3.8 B: 基本面 (月營收/三率/評分)
    'src/ui/polish_v3.js',
    'src/core/wl_live_v3.js',
    'src/alert/alert_push_v3.js',               # v3.8 D: 後端警報推播設定 UI
    'src/screener/backtest_v3.js',                 # v3.8 C: 回測核心
    'src/core/indicator_cache_v3.js',
    'src/ui/enhance_v3.js',                  # v3.8: 雙軸卡/量價面板/右側收合/分頁記憶
    'src/chart/aftermarket_v3.js',              # v3.8: 美股盤後/盤前延伸交易顯示
    'src/chart/overnight_v3.js',                # v3.8: 夜盤連動預警(美股期貨→台股隔日)
    'src/fundamental/supplychain_v3.js',              # v3.8: 台灣AI供應鏈族群連動
    'src/fundamental/chainmom_v3.js',                 # 供應鏈視窗的 5/20/60 日動能檢視(依賴 SC_CHAINS 須在 supplychain 後)
    'src/fundamental/valuation_v3.js',                # v3.8: 長線估值錨(本益比河流)
    'src/alert/calendar_v3.js',                 # v3.8: 事件行事曆+提醒
    'src/chart/multichart_v3.js',               # v3.9 P1: 多圖連動布局 (grid overlay)
    'src/chart/spread_v3.js',                   # v3.9 P1: 價差/比值圖
    'src/chart/hotkeys_v3.js',                  # v3.9 P1: 全鍵盤快捷 (打字即搜尋/Space切自選/Alt切時框)
    'src/screener/策略版本.js',                    # 固定策略版本與跨語言雜湊契約
    'src/screener/strategy_builder_v3.js',         # v3.9 P2: 樂高式策略條件組合器 (提供 window.StratLib，須在 backtest_v3 後)
    'src/screener/strategy_script_v3.js',          # v3.9 P2: 迷你策略腳本 DSL (依賴 StratLib，須在 strategy_builder 後)
    'src/chart/drawtools_v3.js',                # v3.9 P3: 進階畫線(canvas overlay)+雲端記憶
    'src/core/etf_v3.js',
    'src/core/indices_v3.js',                  # v3.9: 大盤指數加入自選(台股加權/櫃買+美股四大)
    'src/alert/datahealth_v3.js',               # v3.9 Phase-0: 資料源健檢燈(讀 /health sources)
    'src/alert/toast_v3.js',                    # v3.9 Phase-1: 桌面/頁內 toast 通知(window.notifyToast)
    'src/alert/settle_v3.js',                   # v3.9: 台股結算日(每月第三個週三)前3天浮動toast提醒
    'src/ai/cmdpalette_v3.js',               # v3.9 Phase-3: Command Palette(Ctrl+K 搜尋股票/功能)
    'src/ui/dragwin_v3.js',                  # v3.9 Phase-3: 可拖拉功能視窗(標題列拖曳+記憶位置)
    'src/core/liverefresh_v3.js',              # v3.9: 「1天」盤中每45s靜默自動刷新(動態看盤)
    'src/core/namesearch_v3.js',               # v3.9: 代號框打公司名自動完成(/search 反查台股名)
    'src/core/intraday_volume_v3.js',          # 累積量單位／來源切換／缺分鐘保護（須在 realtime 前）
    'src/core/realtime_v3.js',                 # v3.9: 台股盤中真即時(TWSE MIS 每10s 更新當前分鐘K,解 Yahoo 延遲)
    'src/ai/ai_runtime_client.js',          # 共用 AI 正常完成與取消協定
    'src/core/研究工作流.js',
    'src/core/研究任務.js',
    'src/core/估值承接核心.js',
    'src/ai/copilot_v3.js',                  # v4.0: AI 副駕面板(本機 LM Studio,/ai/local)
    'src/screener/wizard_v3.js',                   # v3.9: 加股設定精靈(依賴 StratLib/Backtest/drawtools/setPosition/saveWatches，排最後)
    'src/ui/shell_v5.js',                    # v5.0: 轉盤殼層+視圖路由(show/hide，預設 #pulse；須在 toolbar 前掛好 DOM)
    'src/ui/更新工作中心.js',                 # 共用更新工作與持久化進度
    'src/ui/估值承接研究.js',
    'src/ui/研究任務面板.js',
    'src/ui/研究工作台.js',
    'src/ui/wavedeck_bridge_v5.js',          # v5.0: WaveDeck 浪潮執行台入口／ST→WD 橋接
    'src/ui/hub_v5.js',                      # v5.0: TW Pulse 對齊模組（指數/法人/國際/訊號/自選/風險/設定）
    'src/ui/pulse_v5.js',                    # v5.0: TW Pulse 市場脈動總覽（組合既有 API，掛 #view-pulse）
    'src/ui/decision_v5.js',                 # v5.x: 策略決策中心（DecisionContext／Evidence／Scenario Matrix）
    'src/ui/consensus_attention_v5.js',       # v5.x: 共識雷達（DecisionContext 注意力投影；無獨立輪詢）
    'src/ui/heat_v5.js',                     # v5.0: 類股熱力+/focus 輔區（掛 #view-heat）
    'src/ui/book_v5.js',                     # v5.0: 投組風險側欄（POST /portfolio，掛 #view-book）
    'src/ui/scan_v5.js',                     # v5.0: 三合一選股側欄（POST /screen3，掛 #view-scan）
    'src/ui/ai_v5.js',                       # v5.0: AI 中樞（報告/副駕/焦點，掛 #view-ai）
    'src/ui/breadth_v5.js',                  # v5.0: 大盤廣度面板(/breadth，掛 #view-breadth；須在 shell 後)
    'src/ui/afterhours_v5.js',               # v5.0: 盤後整理(/txf+/stockfut+/marketflow，掛 #view-afterhours)
    'src/ui/news_v5.js',                     # v5.0: 快訊中樞(/events+結算日，掛 #view-news；非新聞爬蟲)
    'src/ui/postmarket_v5.js',               # v5.x: 盤後敘事日報 drawer(/api/ai/postmarket-daily，由 ai_v5「盤後日報」開啟)
    'src/ui/conditional_expectation_v5.js',  # v5.x: shadow Conditional Expectation card (/research/conditional-expectation)
    'src/ui/peak_observation_v5.js',         # v5.x: st-peak-v0.1 CONDITIONAL observation (/research/peak-observation)
    'src/ui/peak_observation_100d_v5.js',    # v5.x: st-peak-100d-v0 CONDITIONAL observation (/research/peak-observation-100d)
    'src/ui/touxin_5d_v5.js',                # v5.x: st-touxin-5d-v0 CONDITIONAL 投信5日買超 (/research/touxin-5d-netbuy)
    'src/ui/stock_health_v5.js',             # v5.x: 個股體檢（/stock-signals：燈號／事件／失效條件／統計；圖表「體檢」分頁＋策略訊號自選總表）
    'src/ui/bridge_v5.js',                   # v5.0: 工具列→側欄橋接（須在 *Open 定義後、toolbar 前）
    'src/ui/visual_system_v5.js',            # v5.0: 全站 elevation / border / shadow 視覺契約
    'src/ui/chart_visual_v5.js',             # v5.0: 圖表工作站色票／層級／膠囊與數據卡契約
    'src/ui/daily_cache_v3.js',
    'src/ui/txf_intraday_v3.js',
    'src/ui/K線事件研究.js',
    'src/ui/toolbar_v3.js',                  # v3.9: 工具列模組化(一階分類+二階下拉,設定驅動;須排最後,整理所有功能鈕)
    'src/chart/market_score_bar_v3.js',      # v4.1: 主圖大盤體質／市場風險資訊列（須在 market_chart 前）
    'src/chart/market_chart_v3.js',          # v4.1: 總經/大盤折線模組（融資維持率等，必須最後掛鉤蓋過 K 線 patch）
]
V2_STYLES: list[str] = ['src/ui/mobile_v2.css']

# v5 core runtime modules inserted right after colors_v3.js
_RAW_V2_SCRIPTS.insert(1, 'src/core/app_kernel_v5.js')  # single API + panel lifecycle boundary
_RAW_V2_SCRIPTS.insert(2, 'src/core/feature_flags_v5.js')  # shadow / experimental gates (default off)
_RAW_V2_SCRIPTS.insert(3, 'src/core/epistemic_badges_v5.js')  # FACT | CONDITIONAL | HYPOTHESIS badges
_RAW_V2_SCRIPTS.insert(4, 'src/core/market_freshness_v5.js')  # per-quote asOf freshness helpers
_RAW_V2_SCRIPTS.insert(5, 'src/core/market_data_v5.js')  # canonical market quote store
_RAW_V2_SCRIPTS.insert(6, 'src/core/decision_data_v5.js')  # canonical DecisionContext store
_RAW_V2_SCRIPTS.insert(7, 'src/core/market_intel_v5.js')  # shared theme resonance + news/watch linkage
_RAW_V2_SCRIPTS.insert(_RAW_V2_SCRIPTS.index('src/core/decision_data_v5.js'), 'src/core/投組資料契約_v5.js')
_RAW_V2_SCRIPTS.insert(_RAW_V2_SCRIPTS.index('src/core/decision_data_v5.js') + 1, 'src/core/更新工作_v5.js')

# Fail-fast topological ordering (no silent fallback on cycle or missing dep)
V2_SCRIPTS: list[str] = order_scripts(_RAW_V2_SCRIPTS)

# tip UX boot：無 hash → #pulse；shell 掛上前隱藏舊圖表殼（防合完／重開閃回舊 UI）
TIP_BOOT = (
    '<!-- tip-ux-boot -->\n'
    '<meta name="st-ux" content="tip">\n'
    '<style id="st5-tip-boot">'
    'html:not(.st5-booted) #body,html:not(.st5-booted) #wlbar,html:not(.st5-booted) #mkt-bar'
    '{display:none!important}'
    '</style>\n'
    '<script id="st5-tip-hash">'
    '(function(){try{var h=(location.hash||"").replace(/^#/,"").trim();'
    'if(!h){location.replace(location.pathname+location.search+"#pulse");}}catch(e){}})();'
    '</script>\n'
)

REQUIRED_TIP_MODULES = (
    'app_kernel_v5.js',
    'shell_v5.js',
    'pulse_v5.js',
    'decision_data_v5.js',
    'decision_v5.js',
    'consensus_attention_v5.js',
)


def _replace_once(html: str, old: str, new: str, label: str) -> str:
    """Replace `old` with `new` once, raising RuntimeError if `old` is absent."""
    if old not in html:
        raise RuntimeError(f'[build_v2] missing anchor for {label!r}: {old!r}')
    return html.replace(old, new, 1)


def _replace_regex_once(html: str, pattern: str, repl: str, label: str) -> str:
    """Replace regex `pattern` once, raising RuntimeError if it does not match."""
    updated, count = re.subn(pattern, repl, html, count=1)
    if count != 1:
        raise RuntimeError(f'[build_v2] missing pattern for {label!r}: {pattern!r}')
    return updated


def compute_revision(version: str, assets: Sequence[str], root: str = ROOT) -> str:
    """Compute a deterministic 12-char SHA-256 digest over version and asset contents."""
    asset_digest = hashlib.sha256(version.encode('utf-8'))
    for asset in assets:
        asset_digest.update(asset.encode('utf-8'))
        with open(os.path.join(root, asset), 'rb') as source:
            asset_digest.update(source.read())
    return asset_digest.hexdigest()[:12]


def build_html(
    src_html: str,
    *,
    version: str = ST_VERSION,
    scripts: Sequence[str] = V2_SCRIPTS,
    styles: Sequence[str] = V2_STYLES,
    revision: str | None = None,
    root: str = ROOT,
) -> str:
    """Transform `src_html` into the deterministic v2 bundle, failing fast on missing anchors."""
    ordered_scripts = order_scripts(scripts)
    rev = revision if revision is not None else compute_revision(version, [*ordered_scripts, *styles], root=root)
    html = src_html

    # 1) Update title（跟 VERSION）
    html = _replace_regex_once(
        html,
        r'<title>[^<]*</title>',
        f'<title>Stock Terminal v{version} - Market Intelligence / Local DB / AI Copilot</title>',
        'title',
    )

    # 2) Strip existing managed script/style tags and previous tip-ux-boot block
    for js in ordered_scripts:
        html = re.sub(rf'<script[^>]+{re.escape(js)}[^>]*></script>\s*', '', html)
    for css in styles:
        html = re.sub(rf'<link[^>]+{re.escape(css)}[^>]*>\s*', '', html)
    html = re.sub(r'<!-- tip-ux-boot -->[\s\S]*?<script id="st5-tip-hash">[\s\S]*?</script>\s*', '', html)

    # 3) Inject tip UX boot guard right after <head>
    html = _replace_once(html, '<head>', '<head>\n' + TIP_BOOT, 'head-open-tip-boot')

    # 4) Inject stylesheets right before </head>
    css_block = ''.join(f'<link rel="stylesheet" href="{css}?v={rev}">\n' for css in styles)
    html = _replace_once(html, '</head>', css_block + '</head>', 'head-close-styles')

    # 5) Inject ordered scripts into explicit build slot
    script_block = ''.join(f'<script src="{js}?v={rev}"></script>\n' for js in ordered_scripts)
    html = _replace_once(html, SCRIPTS_SLOT + '\n', script_block, 'build-scripts-slot')

    # 6) Sync banner version（跟 VERSION）
    html = _replace_regex_once(
        html,
        r'(data-v2-banner>STOCK TERMINAL <span[^>]+>)v[0-9]+(?:\.\d+)*(?:-[A-Za-z0-9.]+)?(</span>)',
        rf'\g<1>v{version}\g<2>',
        'version-banner',
    )

    # 7) Post-build tip UX contract checks (fail-fast)
    if any(x not in html for x in REQUIRED_TIP_MODULES):
        raise RuntimeError('[FAIL] tip UX modules missing from built HTML (shell / pulse / DecisionContext)')
    after_html = html.partition('</html>')[2]
    if after_html.strip():
        raise RuntimeError('[FAIL] content found after closing </html>; legacy owner may override modules')
    if 'function fetchEtfDelta' in html or '(window.fetchEtfDelta || fetchEtfDelta)' in html:
        raise RuntimeError('[FAIL] legacy ETF fetch owner remains in built HTML')
    if 'id="st5-tip-boot"' not in html:
        raise RuntimeError('[FAIL] tip UX boot CSS/hash guard missing from built HTML')

    return html


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for building stock_terminal_v2.html."""
    parser = argparse.ArgumentParser(description='Build deterministic Stock Terminal HTML')
    parser.add_argument('--out', default=os.path.join(ROOT, 'stock_terminal_v2.html'))
    args = parser.parse_args(argv)
    dst = os.path.abspath(args.out)

    if not os.path.isfile(SRC):
        sys.exit(f'[ERR] missing {SRC}')
    for js in V2_SCRIPTS:
        if not os.path.isfile(os.path.join(ROOT, js)):
            sys.exit(f'[ERR] missing {js} - required for v2')
    for css in V2_STYLES:
        if not os.path.isfile(os.path.join(ROOT, css)):
            sys.exit(f'[ERR] missing {css} - required for v2')

    with open(SRC, 'r', encoding='utf-8') as f:
        src_html = f.read()

    revision = compute_revision(ST_VERSION, [*V2_SCRIPTS, *V2_STYLES], root=ROOT)
    html = build_html(src_html, version=ST_VERSION, scripts=V2_SCRIPTS, styles=V2_STYLES, revision=revision, root=ROOT)

    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, 'w', encoding='utf-8', newline='\n') as f:
        f.write(html)

    print(f'[OK] wrote {dst} ({len(html):,} bytes, revision {revision})')
    print(f'     version: v{ST_VERSION}  (from VERSION)  tip UX')
    print(f'     immutable input: {SRC}')
    print(f'     modules: {", ".join(V2_SCRIPTS)}')
    print()
    print('Open in browser (tip UX only):')
    print('  http://localhost:18432/#pulse')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
