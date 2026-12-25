"""全檢重現：停止交易、缺日暖機、來源日期、遺漏列與中斷收據。"""
import io
import json
import math
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))
import stock_signals as ss
import signal_stats_pool as pool
import 個股訊號研究 as research
import 個股還原研究 as adjusted
import 個股每日資料 as sources
import 台股交易參考 as reference
import datastore as ds
import chip_api as ca
import chip_history_tracker as tracker


def series(n=750):
    days, day = [], date(2026, 9, 29)
    while len(days) < n:
        if reference.session(day)['status'] != 'closed':
            days.append(day.isoformat())
        day -= timedelta(days=1)
    return [dict(date=d, open=p, high=p * 1.01, low=p * .99, close=p, volume=1000)
            for i, d in enumerate(reversed(days)) for p in [100 + i * .02 + 10 * math.sin(i / 8)]]


class ResearchBoundaryTests(unittest.TestCase):
    def test_verified_emergency_closure_keeps_trading_sessions_continuous(self):
        closure = reference.session('2026-07-10')
        self.assertEqual(closure['status'], 'closed')
        self.assertIn('8a8216d69ef76943019f46cb86ae0110.pdf', closure['source'])
        self.assertNotEqual(closure['source'], reference.references()['calendar']['source'])
        bars = series(500)
        self.assertNotIn('2026-07-10', [b['date'] for b in bars])
        parts = reference.continuous_segments('2330', bars, [b['date'] for b in bars])
        self.assertEqual(parts, [bars])
        self.assertFalse(reference.eligible_bar('2330', '2026-07-10'))
        july9 = next(b for b in bars if b['date'] == '2026-07-09')
        with_filler = sorted(bars + [{**july9, 'date': '2026-07-10', 'volume': 0}], key=lambda b: b['date'])
        self.assertEqual(reference.continuous_segments('2330', with_filler, [b['date'] for b in bars]), [bars])

    def test_terminated_rows_cannot_enter_main_study_or_pooled_outcomes(self):
        bars = series()
        benchmark = [{**b, 'open': 100+i, 'high': 101+i, 'low': 99+i, 'close': 100+i} for i, b in enumerate(bars)]
        study = research.Study(benchmark)
        study.add('2867', ss.build_frame(bars))
        rows = [r for hz in study.rows.values() for values in hz.values() for r in values]
        self.assertGreater(len(rows), 20)
        self.assertTrue(all(r['endDate'] < '2026-09-01' for r in rows))
        actual = pool.compute_pooled([('2867', bars)], sessions=[b['date'] for b in bars])
        expected = pool.compute_pooled([('2867', [b for b in bars if b['date'] < '2026-09-01'])])
        self.assertEqual(actual['signals'], expected['signals'])
        self.assertLess(actual['window']['to'], '2026-09-01')

    def test_adjusted_groups_skip_tw_closure_before_source_alignment_only_for_tw(self):
        bars = series(500)
        cut = next(i for i, b in enumerate(bars) if b['date'] == '2026-07-13')
        filler = {**bars[cut - 1], 'date': '2026-07-10', 'volume': 0}
        raw = bars[:cut] + [filler] + bars[cut:]
        snap = {'symbol': '2330', 'events': {},
                'rows': [dict(date=b['date'], rawClose=b['close'], adjClose=b['close']) for b in bars]}
        sessions = [b['date'] for b in bars]
        parts = adjusted.adjusted_segments(raw, snap, sessions, market='TW')
        self.assertEqual([p['raw'] for p in parts], [bars])
        # 相同日期若屬美股正常交易日，缺少來源列仍須切段，不套台股休市。
        us = adjusted.adjusted_segments(raw, {**snap, 'symbol': 'AAPL'}, [b['date'] for b in raw], market='US')
        self.assertEqual([p['raw'] for p in us], [bars[:cut]])
        missing = {**snap, 'rows': [r for r in snap['rows'] if r['date'] != '2026-07-09']}
        tw_missing = adjusted.adjusted_segments(raw, missing, sessions, market='TW')
        self.assertEqual([p['raw'] for p in tw_missing], [bars[:cut - 1]])

    def closure_filler_fixture(self):
        """本機日線留有 2026-07-10 休市填充列（零量、沿用前一日價格），來源快照沒有該日。"""
        bars = series(500)
        cut = next(i for i, b in enumerate(bars) if b['date'] == '2026-07-13')
        filler = {**bars[cut - 1], 'date': '2026-07-10', 'volume': 0}
        raw = bars[:cut] + [filler] + bars[cut:]
        snap = {'symbol': '2330', 'events': {}, 'fetchedAt': 1, 'source': '離線測試',
                'rows': [dict(date=b['date'], rawClose=b['close'], adjClose=b['close'] * .9) for b in bars]}
        return bars, raw, filler, snap

    def test_closed_day_filler_without_source_row_keeps_whole_stock_aligned_only_for_tw(self):
        bars, raw, filler, snap = self.closure_filler_fixture()
        whole = adjusted.adjusted_bars(raw, snap)
        self.assertEqual([b['date'] for b in whole], [b['date'] for b in bars])
        self.assertEqual(whole, adjusted.adjusted_bars(bars, snap))
        proof = adjusted.alignment_issues(raw, snap)
        self.assertEqual((proof['status'], proof['label'], proof['missingDates'], proof['skippedClosedDates']),
                         ('aligned', '完整相容', [], ['2026-07-10']))
        self.assertEqual(adjusted.alignment_issues(bars, snap)['skippedClosedDates'], [])
        # 同一天若屬美股正常交易日，缺少來源列仍是缺日，不套台股休市。
        us = {**snap, 'symbol': 'AAPL'}
        self.assertIsNone(adjusted.adjusted_bars(raw, us, market='US'))
        us_proof = adjusted.alignment_issues(raw, us, market='US')
        self.assertEqual((us_proof['status'], us_proof['missingDates'], us_proof['skippedClosedDates']),
                         ('incompatible', ['2026-07-10'], []))
        # 來源快照有該休市日的列時照常逐日核對：價格不符仍判不相容，不因休市而放行。
        mismatch = {**snap, 'rows': snap['rows'] + [dict(date='2026-07-10', rawClose=filler['close'] * 2, adjClose=1)]}
        self.assertIsNone(adjusted.adjusted_bars(raw, mismatch))
        mismatch_proof = adjusted.alignment_issues(raw, mismatch)
        self.assertEqual(([m['date'] for m in mismatch_proof['priceMismatches']], mismatch_proof['skippedClosedDates']),
                         (['2026-07-10'], []))
        # 來源快照有該休市日且價格相符的列時，該列留在輸出，不列為略過。
        match = {**snap, 'rows': snap['rows'] + [dict(date='2026-07-10', rawClose=filler['close'],
                                                    adjClose=filler['close'] * .9)]}
        self.assertEqual([b['date'] for b in adjusted.adjusted_bars(raw, match)], [b['date'] for b in raw])
        match_proof = adjusted.alignment_issues(raw, match)
        self.assertEqual((match_proof['status'], match_proof['skippedClosedDates']), ('aligned', []))

    def test_true_missing_session_beside_closed_filler_still_rejects_whole_stock(self):
        bars, raw, _, snap = self.closure_filler_fixture()
        missing = {**snap, 'rows': [r for r in snap['rows'] if r['date'] != '2026-07-09']}
        self.assertIsNone(adjusted.adjusted_bars(raw, missing))
        proof = adjusted.alignment_issues(raw, missing)
        self.assertEqual((proof['status'], proof['missingDates'], proof['skippedClosedDates']),
                         ('incompatible', ['2026-07-09'], ['2026-07-10']))
        # 欄位不完整的開市日列仍是缺日；只有休市日且來源沒有該日才略過。
        broken = [{**b, 'volume': None} if b['date'] == '2026-07-09' else b for b in raw]
        self.assertIsNone(adjusted.adjusted_bars(broken, snap))
        self.assertEqual(adjusted.alignment_issues(broken, snap)['missingDates'], ['2026-07-09'])
        # 年度日曆未涵蓋（狀態未知）的平日不能當成休市：零量列來源缺列仍是缺日。
        unknown = next(b['date'] for b in bars if reference.session(b['date'])['status'] == 'unknown')
        uncovered = {**snap, 'rows': [r for r in snap['rows'] if r['date'] != unknown]}
        quiet = [{**b, 'volume': 0} if b['date'] == unknown else b for b in raw]
        self.assertIsNone(adjusted.adjusted_bars(quiet, uncovered))
        self.assertEqual(adjusted.alignment_issues(quiet, uncovered)['missingDates'], [unknown])
        # 年度沒有官方日曆時，週末只是推定休市（補行交易日可能落在週六）：零量列來源缺列仍是缺日。
        friday = next(b for b in bars if b['date'].startswith('2025') and date.fromisoformat(b['date']).weekday() == 4)
        saturday = (date.fromisoformat(friday['date']) + timedelta(days=1)).isoformat()
        self.assertEqual((reference.session(saturday)['status'], reference.calendar_covers(saturday[:4])),
                         ('closed', False))
        presumed = sorted(raw + [{**friday, 'date': saturday, 'volume': 0}], key=lambda b: b['date'])
        self.assertIsNone(adjusted.adjusted_bars(presumed, snap))
        presumed_proof = adjusted.alignment_issues(presumed, snap)
        self.assertEqual((presumed_proof['missingDates'], presumed_proof['skippedClosedDates']),
                         ([saturday], ['2026-07-10']))
        # 休市日的列有成交量或成交量未知就不是填充殘留：來源缺列仍是缺日。
        for volume in (1000, None):
            traded = [{**b, 'volume': volume} if b['date'] == '2026-07-10' else b for b in raw]
            self.assertIsNone(adjusted.adjusted_bars(traded, snap))
            traded_proof = adjusted.alignment_issues(traded, snap)
            self.assertEqual((traded_proof['missingDates'], traded_proof['skippedClosedDates']), (['2026-07-10'], []))

    def test_closed_day_filler_follows_receipts_and_later_year_official_calendar(self):
        """臨時休市（實際成交日收據）與 JSON 年度之後的資料庫官方日曆都算官方確認；沒有年度日曆就不認定。"""
        bars, _, _, snap = self.closure_filler_fixture()
        day = '2026-08-12'
        self.assertEqual(reference.session(day)['status'], 'scheduled')
        raw = [{**b, 'volume': 0} if b['date'] == day else b for b in bars]
        source = {**snap, 'rows': [r for r in snap['rows'] if r['date'] != day]}
        self.assertIsNone(adjusted.adjusted_bars(raw, source))
        self.assertEqual(adjusted.alignment_issues(raw, source)['missingDates'], [day])
        august = {b['date'] for b in bars if b['date'].startswith('2026-08')} - {day}
        with patch.object(reference, '_actual_session_months', return_value={'2026-08': ('2026-08-31', august)}):
            self.assertEqual(reference.session(day)['source'], reference.ACTUAL_SESSION_SOURCE)
            self.assertEqual([b['date'] for b in adjusted.adjusted_bars(raw, source)],
                             [b['date'] for b in bars if b['date'] != day])
            proof = adjusted.alignment_issues(raw, source)
        self.assertEqual((proof['status'], proof['missingDates'], proof['skippedClosedDates']), ('aligned', [], [day]))
        # 2027-01-06（週三）由資料庫官方日曆列為休市、01-09 是週六；兩列都零量、來源沒有。
        later = [dict(date=d, open=10, high=10, low=10, close=10, volume=v) for d, v in
                 (('2027-01-04', 1), ('2027-01-05', 1), ('2027-01-06', 0), ('2027-01-07', 1), ('2027-01-09', 0))]
        later_snap = {'symbol': '2330', 'events': {}, 'fetchedAt': 1, 'source': '離線測試',
                      'rows': [dict(date=b['date'], rawClose=10, adjClose=9) for b in later if b['volume']]}
        official = (frozenset({date(2027, 1, 6)}), frozenset())
        with patch.object(reference, '_actual_session_months', return_value=None), \
                patch.object(reference, '_db_calendar', side_effect=lambda year: official if year == 2027 else None):
            self.assertEqual([b['date'] for b in adjusted.adjusted_bars(later, later_snap)],
                             ['2027-01-04', '2027-01-05', '2027-01-07'])
            self.assertEqual(adjusted.alignment_issues(later, later_snap)['skippedClosedDates'],
                             ['2027-01-06', '2027-01-09'])
        with patch.object(reference, '_actual_session_months', return_value=None), \
                patch.object(reference, '_db_calendar', return_value=None):
            self.assertIsNone(adjusted.adjusted_bars(later, later_snap))
            no_calendar = adjusted.alignment_issues(later, later_snap)
        self.assertEqual((no_calendar['missingDates'], no_calendar['skippedClosedDates']),
                         (['2027-01-06', '2027-01-09'], []))

    def test_closed_day_filler_inside_suspension_is_still_an_invalid_trade_date(self):
        """停止交易期間內的休市殘留列仍依停止交易處理：整檔不接納，原因照實列出。"""
        bars = [b for b in series(500) if b['date'] <= '2026-09-16']
        raw = bars + [{**bars[-1], 'date': '2026-09-25', 'volume': 0}]
        snap = {'symbol': '1441', 'events': {}, 'fetchedAt': 1, 'source': '離線測試',
                'rows': [dict(date=b['date'], rawClose=b['close'], adjClose=b['close']) for b in bars]}
        self.assertEqual(reference.session('2026-09-25')['status'], 'closed')
        self.assertEqual(len(adjusted.adjusted_bars(bars, snap)), len(bars))
        self.assertIsNone(adjusted.adjusted_bars(raw, snap))
        proof = adjusted.alignment_issues(raw, snap)
        self.assertEqual((proof['status'], proof['invalidTradeDates'], proof['missingDates'], proof['skippedClosedDates']),
                         ('incompatible', ['2026-09-25'], [], ['2026-09-25']))

    def test_closed_day_filler_without_snapshot_or_without_real_bars_is_not_coverage(self):
        bars, raw, filler, snap = self.closure_filler_fixture()
        self.assertIsNone(adjusted.adjusted_bars(raw, None))
        self.assertEqual(adjusted.alignment_issues(raw, None),
                         {'status': 'missing_snapshot', 'label': '尚無來源快照', 'missingDates': [],
                          'skippedClosedDates': [], 'priceMismatches': []})
        # 只有殘留列：沒有可接納的日線，不能列為完整覆蓋。
        self.assertEqual(adjusted.adjusted_bars([filler], snap), [])
        with patch.object(adjusted, 'load_snapshot', return_value=snap):
            only = adjusted.Sensitivity(None, [b['date'] for b in bars])
            only.add('2330', [filler], [])
        report = only.finish()
        self.assertEqual((report['coveredSymbols'], report['missingSymbols']), (0, ['2330']))
        self.assertEqual(report['missingDetails'][0]['skippedClosedDates'], ['2026-07-10'])

    def test_closed_day_filler_counts_as_complete_adjusted_coverage(self):
        bars, raw, _, snap = self.closure_filler_fixture()
        sessions = [b['date'] for b in bars]
        with patch.object(adjusted, 'load_snapshot', return_value=snap):
            actual = adjusted.Sensitivity(None, sessions)
            actual.add('2330', raw, [])
            expected = adjusted.Sensitivity(None, sessions)
            expected.add('2330', bars, [])
        self.assertEqual(actual.rows, expected.rows)
        self.assertGreater(sum(row['adjustedEvents'] for hz in actual.rows.values() for row in hz.values()), 0)
        report = actual.finish()
        self.assertEqual((report['version'], report['coveredSymbols'], report['missingSymbols'],
                          report['partial']['coveredSymbols']), ('st-price-sensitivity/v4', 1, [], 0))
        covered = report['covered'][0]
        self.assertEqual((covered['from'], covered['to'], covered['skippedClosedDates']),
                         (bars[0]['date'], bars[-1]['date'], ['2026-07-10']))
        self.assertEqual(expected.finish()['covered'][0]['skippedClosedDates'], [])
        # 殘留列在頭尾時，涵蓋起訖取實際接納的日線，不把休市日當成起點或終點。
        # 只有官方日曆已涵蓋的年度才認定，所以取 2026 年的區段：頭是元旦、尾是最後一根之後的週六。
        recent = [b for b in bars if b['date'] >= '2026-01-01']
        ends = ([{**recent[0], 'date': '2026-01-01', 'volume': 0}] + recent
                + [{**recent[-1], 'date': '2026-10-03', 'volume': 0}])
        self.assertEqual((recent[0]['date'], recent[-1]['date']), ('2026-01-02', '2026-09-29'))
        with patch.object(adjusted, 'load_snapshot', return_value=snap):
            plain = adjusted.Sensitivity(None, sessions)
            plain.add('2330', recent, [])
            edge = adjusted.Sensitivity(None, sessions)
            edge.add('2330', ends, [])
        self.assertEqual(edge.rows, plain.rows)
        self.assertGreater(sum(row['rawEvents'] for hz in edge.rows.values() for row in hz.values()), 0)
        edge_row = edge.finish()['covered'][0]
        self.assertEqual((edge_row['from'], edge_row['to'], edge_row['skippedClosedDates']),
                         ('2026-01-02', '2026-09-29', ['2026-01-01', '2026-10-03']))
        # 接納與切段各查一次交易日曆；兩次結果不同時（例如快取在中間更新），切段只用已接納的列，
        # 不會取到沒有還原值的列，結果等同本機沒有那一列。
        day = '2026-08-12'
        zero = [{**b, 'volume': 0} if b['date'] == day else b for b in bars]
        source = {**snap, 'rows': [r for r in snap['rows'] if r['date'] != day]}
        calendar_closed = reference.is_closed_day
        with patch.object(adjusted, 'load_snapshot', return_value=source):
            gap = adjusted.Sensitivity(None, sessions)
            gap.add('2330', [b for b in bars if b['date'] != day], [])
            with patch.object(reference, 'is_closed_day', side_effect=lambda d: d == day or calendar_closed(d)):
                flipped = adjusted.Sensitivity(None, sessions)
                flipped.add('2330', zero, [])
        self.assertEqual(flipped.rows, gap.rows)
        self.assertEqual((flipped.finish()['coveredSymbols'], flipped.covered[0]['skippedClosedDates']), (1, [day]))
        # 非台股不套台股休市：同一批日線仍是整檔未接納，缺日照實列出。
        us = {**snap, 'symbol': 'AAPL'}
        with patch.object(adjusted, 'load_snapshot', return_value=us):
            foreign = adjusted.Sensitivity(None, [b['date'] for b in raw], 'US')
            foreign.add('AAPL', raw, [])
        foreign_report = foreign.finish()
        self.assertEqual(foreign_report['coveredSymbols'], 0)
        self.assertEqual((foreign_report['missingDetails'][0]['missingDates'],
                          foreign_report['missingDetails'][0]['skippedClosedDates']), (['2026-07-10'], []))

    def test_gap_resets_indicators_before_events_and_matches_separate_studies(self):
        bars = series(500)
        benchmark = [{**b, 'open': 100+i, 'high': 101+i, 'low': 99+i, 'close': 100+i} for i, b in enumerate(bars)]
        cut = 330
        broken = bars[:cut] + bars[cut + 1:]
        actual = research.Study(benchmark)
        actual.add('2330', ss.build_frame(broken))
        expected = research.Study(benchmark)
        expected.add('2330', ss.build_frame(bars[:cut]))
        expected.add('2330', ss.build_frame(bars[cut + 1:]))
        self.assertEqual(actual.rows, expected.rows)
        self.assertGreater(sum(len(r) for hz in actual.rows.values() for r in hz.values()), 20)

    def test_shared_missing_official_session_still_breaks_segment(self):
        bars = series(500)
        missing = next(i for i, b in enumerate(bars) if b['date'] == '2026-06-18')
        broken = bars[:missing] + bars[missing + 1:]
        parts = reference.continuous_segments('2330', broken, [b['date'] for b in broken])
        self.assertEqual([len(p) for p in parts], [missing, len(bars) - missing - 1])

    def test_complete_adjusted_coverage_resets_gap_indicators_too(self):
        bars = series(500)
        broken = bars[:300] + bars[301:]
        snap = {'symbol': '2330', 'fetchedAt': '2026-09-29', 'source': '離線測試', 'events': {},
                'rows': [dict(date=b['date'], rawClose=b['close'], adjClose=b['close']) for b in broken]}
        with patch.object(adjusted, 'load_snapshot', return_value=snap):
            actual = adjusted.Sensitivity(None, [b['date'] for b in bars])
            actual.add('2330', broken, [])
            expected = adjusted.Sensitivity(None, [b['date'] for b in bars])
            expected.add('2330', bars[:300], [])
            expected.add('2330', bars[301:], [])
        self.assertEqual(actual.rows, expected.rows)


class SourceBoundaryTests(unittest.TestCase):
    def test_t86_wrong_or_missing_date_is_unavailable_and_not_cached_as_success(self):
        payload = {'stat': 'OK', 'date': '20260924', 'fields': ['證券代號', '投信買賣超股數'],
                   'data': [['2330', '100']]}
        for source_day in ['20260924', None]:
            with patch.dict(ca._SNAP, {}, clear=True), patch.object(ca, '_fetch_json', return_value={**payload, 'date': source_day}):
                self.assertIsNone(ca.snap_t86('20260929'))
                self.assertTrue(ca._SNAP['T86:20260929']['err'])
                self.assertFalse(tracker.record_snapshot('2330', {'date': '20260929', 'inst': {'total': 1}}))
        with patch.dict(ca._SNAP, {}, clear=True), patch.object(ca, '_fetch_json', return_value=payload):
            self.assertEqual(ca.snap_t86('20260924')['2330']['trust'], 100)

    def test_missing_whole_row_retries_quotes_but_reuses_other_completed_sources(self):
        now = datetime(2026, 9, 29, 19, tzinfo=ss._TZ['TW'])
        twse = dict(Date='1150929', Code='2330', OpeningPrice='100', HighestPrice='101', LowestPrice='99', ClosingPrice='100', TradeVolume='1000')
        tpex = dict(Date='1150929', SecuritiesCompanyCode='6488', Open='100', High='101', Low='99', Close='100', TradingShares='1000')
        seen = []
        def respond(url, **kwargs):
            seen.append(url)
            rows = [twse] if 'twse' in url else [tpex]
            if 'twse' in url and len(seen) > 2:
                rows.append({**twse, 'Code': '2317'})
            if 'twse' in url:
                rows = {'stat': 'OK', 'date': '20260929', 'tables': [{
                    'fields': ['證券代號', '開盤價', '最高價', '最低價', '收盤價', '成交股數'],
                    'data': [[r[k] for k in ('Code', 'OpeningPrice', 'HighestPrice', 'LowestPrice', 'ClosingPrice', 'TradeVolume')] for r in rows]}]}
            return rows
        with tempfile.TemporaryDirectory() as tmp, patch.object(ds, 'DB_PATH', str(Path(tmp) / 'market.db')), \
                patch.object(sources, 'datetime') as clock, \
                patch.object(ds, 'list_symbols', return_value=['2330', '2317', '6488', '2867', '^TWII', '__MARGIN_RATIO__']), \
                patch.object(ds, 'merge_source_bars', return_value=dict(inserted=1, unchanged=0, conflicts=0, excluded=0)), \
                patch.object(ds, 'update', return_value=1) as benchmark, patch.object(ds, 'last_ts', return_value=int(now.timestamp())), \
                patch.object(tracker, 'parse_and_save', return_value=2) as twse_chips, \
                patch.object(tracker, 'parse_and_save_tpex', return_value=1), \
                patch.object(adjusted, 'refresh_snapshots', return_value={'status': 'completed', 'pendingSymbols': [], 'results': {}}) as snapshots, \
                patch.object(sources.http_client, 'fetch_json', side_effect=respond):
            clock.now.return_value = now
            clock.fromisoformat.side_effect = datetime.fromisoformat
            first = sources.run()
            self.assertEqual(first['status'], 'partial')
            self.assertEqual(first['unconfirmedSymbols'], ['2317'])
            second = sources.run()
            self.assertEqual(second['status'], 'completed')
            self.assertEqual(second['unconfirmedSymbols'], [])
            # 只數行情請求：首輪有缺口時另查的官方停止交易清單不算「重抓行情」。
            self.assertEqual(len([url for url in seen if url not in sources.SUSPENSION_SOURCES.values()]), 4)
            benchmark.assert_called_once()
            twse_chips.assert_called_once()
            # 還原快照依賴現在的日線，不沿用「先前已完成」：兩次執行都重新核對。
            self.assertEqual(snapshots.call_count, 2)

    def test_retry_interrupt_preserves_later_source_receipts(self):
        now = datetime(2026, 9, 29, 19, tzinfo=ss._TZ['TW'])
        completed = [dict(name=n, status='completed', result={'rows': 1})
                     for n in ['TPEx 日線', '大盤日線', '上市法人', '上櫃法人']]
        with tempfile.TemporaryDirectory() as tmp, patch.object(ds, 'DB_PATH', str(Path(tmp) / 'market.db')), \
                patch.object(sources, 'datetime') as clock, patch.object(ds, 'list_symbols', return_value=['2330']), \
                patch.object(sources.http_client, 'fetch_json', side_effect=KeyboardInterrupt):
            path = Path(tmp) / 'stock_daily_sources.json'
            path.write_text(json.dumps(dict(runId='previous', sessionDate='2026-09-29', sources=completed)), encoding='utf-8')
            clock.now.return_value = now
            with self.assertRaises(KeyboardInterrupt):
                sources.run()
            saved = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual([r['name'] for r in saved['sources'] if r['status'] == 'completed'], [r['name'] for r in completed])
            self.assertEqual(saved['sources'][0]['status'], 'running')


if __name__ == '__main__':
    unittest.main()
