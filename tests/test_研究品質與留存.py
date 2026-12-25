"""資料品質、還原成本與實際留存的邊界驗證；不使用外部來源。"""
import json
import io
import importlib.util
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'server'))
import stock_signals as ss
import datastore
import 個股資料品質 as quality
import 個股還原研究 as adjusted
import 每日個股留存 as daily
import 個股研究維護 as maintenance
import industry_revenue as revenue
from tests.test_個股訊號研究 import bars


class QualityTests(unittest.TestCase):
    def test_weekend_uses_known_sessions_and_does_not_claim_calendar_completeness(self):
        now = datetime(2026, 9, 27, 18, tzinfo=ss._TZ['TW'])
        r = {'market': 'TW', 'asOf': '2026-09-24', 'chip': {'asOf': '2026-09-24'}}
        p = {'window': {'to': '2026-09-24'}, 'generatedAt': now.isoformat()}
        out = quality.assess(r, [{'date': '2026-09-24'}], p, now)
        self.assertEqual(out['status'], 'aligned')
        self.assertTrue(out['notes'])
        self.assertEqual(out['items'][0]['lagSessions'], 0)

    def test_missing_chips_and_old_recalculation_are_separate(self):
        now = datetime(2026, 9, 27, 18, tzinfo=ss._TZ['TW'])
        p = {'window': {'to': '2026-09-24'}, 'generatedAt': '2026-09-01T18:00:00+08:00'}
        out = quality.assess({'market': 'TW', 'asOf': '2026-09-23'}, [{'date': '2026-09-24'}], p, now)
        self.assertEqual([r['status'] for r in out['items']], ['stale', 'missing', 'aligned', 'stale'])
        self.assertFalse(out['changesSignal'])

    def test_unknown_calendar_is_not_zero_lag(self):
        out = quality.assess({'market': 'TW', 'asOf': '2026-09-24'}, [])
        self.assertIsNone(out['items'][0]['lagSessions'])
        self.assertEqual(out['items'][0]['status'], 'unknown')

    def test_partial_revenue_title_and_sector_carry_coverage(self):
        source = json.loads((ROOT / 'tests/fixtures/industry_revenue_sample.json').read_text(encoding='utf-8'))
        with patch.object(revenue, '_cache', {'day': None, 'agg': None}):
            agg = revenue.get_aggregate(loader=lambda ds: source if ds == 't187ap05_L' else [])
        self.assertNotIn('上市櫃合計', revenue.market_flash_title(agg))
        self.assertIn('部分來源', revenue.market_flash_title(agg))
        key = next(iter(agg['byIndustryKey']))
        rows = revenue.attach_sector_revenue([{'sector': key}], agg)
        self.assertFalse(rows[0]['revenueSourceCoverage']['complete'])


class AdjustmentTests(unittest.TestCase):
    def snapshot_fixture(self, symbols=('0050', '2330')):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        target = patch.object(datastore, 'DB_PATH', str(Path(tmp.name) / 'market.db'))
        target.start()
        self.addCleanup(target.stop)
        stamp = int(datetime(2026, 9, 21, 9, tzinfo=ss._TZ['TW']).timestamp())
        stamps = [stamp + day * 86400 for day in range(4)]
        with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
            conn.executescript(datastore.SCHEMA)
            for symbol in symbols:
                for ts in stamps:
                    conn.execute('INSERT INTO bars VALUES(?,?,?,?,?,?,?,?)', (symbol, 'TW', ts, 10, 10, 10, 10, 1))
        return {'timestamps': stamps, 'quoteClose': [10] * 4, 'adjclose': [9] * 4,
                'events': {}, 'source': '本機測試', 'fetchedAt': 2, 'rows': []}

    def test_inspection_budget_exhaustion_is_pending_and_next_run_is_fair(self):
        pack = self.snapshot_fixture()
        class Budget:
            spent = False
            def expired(self):
                return self.spent
        budget = Budget()
        original = datastore.get_bars_bulk
        def consume(*args, **kwargs):
            result = original(*args, **kwargs)
            budget.spent = True
            return result
        with patch.object(datastore, 'get_bars_bulk', side_effect=consume), \
                patch.object(datastore, 'fetch_yahoo_daily', side_effect=AssertionError('檢查用盡預算不得下載')) as fetch:
            first = adjusted.refresh_snapshots(['0050', '2330'], expected_day='2026-09-24', deadline=budget)
        self.assertEqual(first['pendingSymbols'], ['0050', '2330'])
        self.assertIn('0050', first['attemptedAt'])
        self.assertNotIn('2330', first['attemptedAt'])
        self.assertIn('0050', first['pendingDetails'])
        fetch.assert_not_called()
        with patch.object(datastore, 'fetch_yahoo_daily', return_value=pack) as fetch:
            second = adjusted.refresh_snapshots(['0050', '2330'], expected_day='2026-09-24',
                previous_attempts=first['attemptedAt'])
        self.assertEqual(fetch.call_args_list[0].args[0], '2330')
        self.assertEqual(second['status'], 'completed')

    def test_append_missing_writes_yahoo_days_with_the_receipt_of_the_same_fetch(self):
        pack = self.snapshot_fixture(symbols=('2330',))
        missing_day = int(datetime(2026, 9, 25, 9, tzinfo=ss._TZ['TW']).timestamp())
        pack['rows'] = [(missing_day, 10, 10, 10, 10, 1)]
        written = {}

        def fetch(code, market, period, **kwargs):
            kwargs['receipt_out'].update({'receiptId': 'b' * 32})
            return pack

        def write(code, market, rows, **kwargs):
            written.update(kwargs, rows=list(rows))
            return len(rows)

        with patch.object(datastore, 'fetch_yahoo_daily', side_effect=fetch) as fetched, \
                patch.object(datastore, 'upsert_bars', side_effect=write):
            adjusted.refresh_snapshots(['2330'], expected_day='2026-09-24', append_missing=True)
        receipt = fetched.call_args.kwargs['receipt_out']
        self.assertEqual(receipt['receiptId'], 'b' * 32)
        self.assertIs(written['ingest_receipt'], receipt)
        self.assertEqual(written['source'], 'Yahoo Finance')
        self.assertEqual([row[0] for row in written['rows']], [missing_day])

    def test_bad_snapshot_json_is_isolated_from_other_symbols(self):
        pack = self.snapshot_fixture()
        adjusted.save_snapshot('0050', 'TW', pack)
        with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
            conn.execute("UPDATE stock_adjustment_snapshots SET payload='{' WHERE symbol='0050'")
        with patch.object(datastore, 'fetch_yahoo_daily', return_value=pack) as fetch:
            out = adjusted.refresh_snapshots(['0050', '2330'], expected_day='2026-09-24')
        self.assertEqual(out['results']['0050']['status'], 'failed')
        self.assertEqual(out['results']['0050']['error'], 'JSONDecodeError')
        self.assertEqual(out['results']['2330']['status'], 'completed')
        self.assertEqual(fetch.call_count, 1)

    def test_closed_session_missing_from_candidate_does_not_reject_the_snapshot(self):
        """舊快照含休市日（2026-09-19 週六）、供應商候選沒有：改存候選；缺開市日仍照舊拒絕。"""
        pack = self.snapshot_fixture(('2330',))
        saturday = int(datetime(2026, 9, 19, 9, tzinfo=ss._TZ['TW']).timestamp())
        old = {**pack, 'timestamps': [saturday] + pack['timestamps'][:3], 'quoteClose': [10] * 4,
               'adjclose': [9] * 4, 'fetchedAt': 1}
        adjusted.save_snapshot('2330', 'TW', old)
        with patch.object(datastore, 'fetch_yahoo_daily', return_value=pack):
            out = adjusted.refresh_snapshots(['2330'], expected_day='2026-09-24')
        result = out['results']['2330']
        self.assertNotIn('rejectedSnapshot', result)
        self.assertTrue(result['savedSnapshot'])
        with datastore.read_snapshot() as conn:
            saved = adjusted.load_snapshot(conn, '2330')
        self.assertEqual(saved['fetchedAt'], 2)
        self.assertNotIn('2026-09-19', {row['date'] for row in saved['rows']})

    def test_closed_day_filler_in_local_bars_no_longer_keeps_snapshot_partial(self):
        """本機日線留有休市日填充列（2026-09-19 週六）、來源沒有該日：核對為完整相容，不再每輪停在 partial。"""
        pack = self.snapshot_fixture(('2330',))
        friday, saturday = pack['timestamps'][0] - 3 * 86400, pack['timestamps'][0] - 2 * 86400
        with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
            for ts, volume in ((friday, 1), (saturday, 0)):
                conn.execute('INSERT INTO bars VALUES(?,?,?,?,?,?,?,?)', ('2330', 'TW', ts, 10, 10, 10, 10, volume))
            stored = [tuple(row) for row in conn.execute("SELECT * FROM bars WHERE symbol='2330' ORDER BY ts")]
        candidate = {**pack, 'timestamps': [friday] + pack['timestamps'], 'quoteClose': [10] * 5, 'adjclose': [9] * 5}
        with patch.object(datastore, 'fetch_yahoo_daily', return_value=candidate):
            out = adjusted.refresh_snapshots(['2330'], expected_day='2026-09-24')
        result = out['results']['2330']
        self.assertEqual((out['status'], result['status']), ('completed', 'completed'))
        self.assertEqual((result['alignment']['missingDates'], result['alignment']['skippedClosedDates']),
                         ([], ['2026-09-19']))
        self.assertEqual((result['barStart'], result['barDate']), ('2026-09-18', '2026-09-24'))
        self.assertTrue(result['savedSnapshot'])
        with datastore.read_snapshot() as conn:
            self.assertNotIn('2026-09-19', {row['date'] for row in adjusted.load_snapshot(conn, '2330')['rows']})
            # 只改讀取端：本機日線（含殘留列）一列都沒被刪改。
            self.assertEqual(len(stored), 6)
            self.assertEqual([tuple(row) for row in conn.execute("SELECT * FROM bars WHERE symbol='2330' ORDER BY ts")],
                             stored)
        # 下一輪：已存快照與含填充列的日線完整相容，不再下載。
        with patch.object(datastore, 'fetch_yahoo_daily', side_effect=AssertionError('完整相容不得重抓')):
            again = adjusted.refresh_snapshots(['2330'], expected_day='2026-09-24', previous_results=out['results'])
        self.assertEqual((again['status'], again['results']['2330']['reuseReason']), ('completed', '完整相容'))
        # 開市日缺列仍是 partial：同一批日線，來源少了週一。
        gap = {**candidate, 'timestamps': [friday] + pack['timestamps'][1:], 'quoteClose': [10] * 4, 'adjclose': [9] * 4,
               'fetchedAt': 3}
        adjusted.save_snapshot('2330', 'TW', gap)
        with patch.object(datastore, 'fetch_yahoo_daily', return_value={**gap, 'fetchedAt': 4}):
            broken = adjusted.refresh_snapshots(['2330'], expected_day='2026-09-24')
        self.assertEqual(broken['results']['2330']['status'], 'partial')
        self.assertEqual(broken['results']['2330']['alignment']['missingDates'], ['2026-09-21'])

    def test_trailing_closed_day_filler_does_not_stand_in_for_the_expected_session(self):
        """最後一列是休市殘留列（2026-09-25 中秋節）、本機少 09-24：不能因殘留列日期較晚就當成已到當日。"""
        pack = self.snapshot_fixture(('2330',))
        thursday, holiday = pack['timestamps'][3], pack['timestamps'][3] + 86400
        with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
            conn.execute("DELETE FROM bars WHERE symbol='2330' AND ts=?", (thursday,))
            conn.execute('INSERT INTO bars VALUES(?,?,?,?,?,?,?,?)', ('2330', 'TW', holiday, 10, 10, 10, 10, 0))
        adjusted.save_snapshot('2330', 'TW', pack)
        # 已存快照到 09-24、逐日相符，但本機實際核對到的最後一根只到 09-23：仍是 partial，起訖不含殘留列。
        with patch.object(datastore, 'fetch_yahoo_daily', return_value={**pack, 'fetchedAt': 3}) as fetch:
            first = adjusted.refresh_snapshots(['2330'], expected_day='2026-09-24')['results']['2330']
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual((first['status'], first['barStart'], first['barDate'], first['alignment']['status'],
                          first['alignment']['skippedClosedDates']),
                         ('partial', '2026-09-21', '2026-09-23', 'aligned', ['2026-09-25']))

        def append(code, market, rows, **kwargs):
            with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
                conn.executemany('INSERT INTO bars VALUES(?,?,?,?,?,?,?,?)', [(code, market, *row) for row in rows])
            return len(rows)

        # 手動補資料（append_missing）要真的下載並補上 09-24，補完才算完成。
        fresh = {**pack, 'rows': [(thursday, 10, 10, 10, 10, 1)], 'fetchedAt': 4}
        with patch.object(datastore, 'fetch_yahoo_daily', return_value=fresh) as fetch, \
                patch.object(datastore, 'upsert_bars', side_effect=append) as write:
            out = adjusted.refresh_snapshots(['2330'], expected_day='2026-09-24', append_missing=True)
        result = out['results']['2330']
        self.assertEqual((fetch.call_count, [row[0] for row in write.call_args.args[2]]), (1, [thursday]))
        self.assertEqual((result['appendedBars'], result['status'], result['barDate'],
                          result['alignment']['skippedClosedDates']), (1, 'completed', '2026-09-24', ['2026-09-25']))

    def test_leading_closed_day_filler_is_not_a_truncated_start(self):
        """第一列是休市殘留列（2026-09-19 週六）、來源從 09-21 起：不算截短本機歷史；有成交量的列仍照舊拒絕。"""
        pack = self.snapshot_fixture(('2330',))
        saturday = pack['timestamps'][0] - 2 * 86400
        with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
            conn.execute('INSERT INTO bars VALUES(?,?,?,?,?,?,?,?)', ('2330', 'TW', saturday, 10, 10, 10, 10, 0))
        with patch.object(datastore, 'fetch_yahoo_daily', return_value=pack):
            result = adjusted.refresh_snapshots(['2330'], expected_day='2026-09-24')['results']['2330']
        self.assertNotIn('rejectedSnapshot', result)
        self.assertEqual((result['status'], result['savedSnapshot'], result['barStart'], result['sourceStart'],
                          result['alignment']['skippedClosedDates']),
                         ('completed', True, '2026-09-21', '2026-09-21', ['2026-09-19']))
        with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
            conn.execute("UPDATE bars SET volume=1 WHERE symbol='2330' AND ts=?", (saturday,))
            conn.execute('DELETE FROM stock_adjustment_snapshots')
        with patch.object(datastore, 'fetch_yahoo_daily', return_value={**pack, 'fetchedAt': 3}):
            traded = adjusted.refresh_snapshots(['2330'], expected_day='2026-09-24')['results']['2330']
        self.assertEqual((traded['status'], traded['savedSnapshot'], traded['barStart'],
                          traded['rejectedSnapshot']['truncatedStart'], traded['alignment']['missingDates']),
                         ('partial', False, '2026-09-19', True, ['2026-09-19']))
        # 本機只剩殘留列：沒有可核對的日線，維持 partial、不存快照。
        with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
            conn.execute("DELETE FROM bars WHERE symbol='2330' AND ts<>?", (saturday,))
            conn.execute("UPDATE bars SET volume=0 WHERE symbol='2330'")
        with patch.object(datastore, 'fetch_yahoo_daily', return_value={**pack, 'fetchedAt': 4}):
            only = adjusted.refresh_snapshots(['2330'], expected_day='2026-09-24')['results']['2330']
        self.assertEqual((only['status'], only['savedSnapshot'], only['barStart'], only['barDate'],
                          only['alignment']['skippedClosedDates']), ('partial', False, None, None, ['2026-09-19']))

    def test_new_internal_gap_or_truncated_start_cannot_replace_old_snapshot(self):
        pack = self.snapshot_fixture(('2330',))
        old = {**pack, 'timestamps': pack['timestamps'][:3], 'quoteClose': [10] * 3,
               'adjclose': [9] * 3, 'fetchedAt': 1}
        adjusted.save_snapshot('2330', 'TW', old)
        for indexes in ((0, 2, 3), (1, 2, 3)):
            with self.subTest(indexes=indexes):
                candidate = {**pack, 'timestamps': [pack['timestamps'][i] for i in indexes],
                             'quoteClose': [10] * 3, 'adjclose': [9] * 3}
                with patch.object(datastore, 'fetch_yahoo_daily', return_value=candidate):
                    out = adjusted.refresh_snapshots(['2330'], expected_day='2026-09-24')
                result = out['results']['2330']
                self.assertEqual(result['status'], 'partial')
                self.assertFalse(result['savedSnapshot'])
                self.assertEqual(len(result['rejectedSnapshot']['removedDates']), 1)
                self.assertEqual(result['rejectedSnapshot']['candidate']['fetchedAt'], 2)
                self.assertEqual(result['rejectedSnapshot']['candidate']['rows'], 3)
                self.assertEqual(len(result['rejectedSnapshot']['candidate']['sha256']), 64)
                self.assertNotIn('events', result['rejectedSnapshot']['candidate'])
                with datastore.read_snapshot() as conn:
                    self.assertEqual(adjusted.load_snapshot(conn, '2330')['fetchedAt'], 1)
                prior = out['results']
                with patch.object(datastore, 'fetch_yahoo_daily', side_effect=AssertionError('同日相同拒絕不得重抓')):
                    reused = adjusted.refresh_snapshots(['2330'], expected_day='2026-09-24', previous_results=prior)
                self.assertEqual(reused['status'], 'partial')
                self.assertTrue(reused['results']['2330']['reusedRejection'])
                for change in ('start', 'content', 'snapshot', 'next_day'):
                    with self.subTest(changed_input=change):
                        if change == 'start':
                            with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
                                conn.execute('INSERT INTO bars VALUES(?,?,?,?,?,?,?,?)',
                                    ('2330', 'TW', pack['timestamps'][0] - 3 * 86400, 10, 10, 10, 10, 1))
                        elif change == 'content':
                            with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
                                conn.execute('UPDATE bars SET volume=2 WHERE symbol=?', ('2330',))
                        elif change == 'snapshot':
                            adjusted.save_snapshot('2330', 'TW', {**old, 'fetchedAt': 3})
                        future = datetime.now(ss._TZ['TW']) + timedelta(days=1)
                        class Clock(datetime):
                            @classmethod
                            def now(cls, tz=None):
                                return future if change == 'next_day' else datetime.now(tz)
                        with patch.object(adjusted, 'datetime', Clock), patch.object(datastore, 'fetch_yahoo_daily', return_value=candidate) as fetch:
                            refreshed = adjusted.refresh_snapshots(['2330'], expected_day='2026-09-24', previous_results=prior)
                        fetch.assert_called_once()
                        self.assertFalse(refreshed['results']['2330'].get('reusedRejection', False))
                        with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
                            conn.execute('DELETE FROM bars WHERE ts<?', (pack['timestamps'][0],))
                            conn.execute('UPDATE bars SET volume=1')
                            conn.execute('DELETE FROM stock_adjustment_snapshots WHERE fetched_at>1')
        truncated = {**pack, 'timestamps': pack['timestamps'][1:], 'quoteClose': [10] * 3,
                     'adjclose': [9] * 3, 'fetchedAt': int(datetime.now(ss._TZ['TW']).timestamp())}
        for legacy in (False, True):
            with self.subTest(existing_truncated=legacy):
                with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
                    conn.execute('DELETE FROM stock_adjustment_snapshots')
                if legacy:
                    adjusted.save_snapshot('2330', 'TW', truncated)
                with patch.object(datastore, 'fetch_yahoo_daily', return_value=truncated) as fetch:
                    out = adjusted.refresh_snapshots(['2330'], expected_day='2026-09-24')
                result = out['results']['2330']
                fetch.assert_called_once()
                self.assertFalse(result['reused'])
                self.assertFalse(result['savedSnapshot'])
                self.assertTrue(result['rejectedSnapshot']['truncatedStart'])
                with datastore.read_snapshot() as conn:
                    self.assertEqual(conn.execute('SELECT count(*) FROM stock_adjustment_snapshots').fetchone()[0], int(legacy))

    def test_same_day_partial_reuse_requires_closed_session_and_no_future_timestamp(self):
        pack = self.snapshot_fixture(('2330',))
        fixed = datetime(2026, 9, 24, 18, tzinfo=ss._TZ['TW'])
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return fixed
        for hour, reuse in ((17, True), (13, False), (19, False)):
            with self.subTest(hour=hour):
                partial = {**pack, 'timestamps': [pack['timestamps'][i] for i in (0, 2, 3)],
                           'quoteClose': [10] * 3, 'adjclose': [9] * 3,
                           'fetchedAt': int(fixed.replace(hour=hour).timestamp())}
                with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
                    if conn.execute("SELECT 1 FROM sqlite_master WHERE name='stock_adjustment_snapshots'").fetchone():
                        conn.execute('DELETE FROM stock_adjustment_snapshots')
                adjusted.save_snapshot('2330', 'TW', partial)
                with patch.object(adjusted, 'datetime', Clock), patch.object(datastore, 'fetch_yahoo_daily', return_value=pack) as fetch:
                    out = adjusted.refresh_snapshots(['2330'], expected_day='2026-09-24')
                self.assertEqual(out['results']['2330']['reused'], reuse)
                self.assertEqual(fetch.call_count, 0 if reuse else 1)
                if reuse:
                    self.assertEqual(out['status'], 'partial')
                    self.assertEqual(out['results']['2330']['alignment']['missingDates'], ['2026-09-22'])

    def test_daily_run_rechecks_snapshot_dependency_after_reusing_daily_sources(self):
        import 個股每日資料 as sources
        fixed = datetime(2026, 9, 24, 18, tzinfo=ss._TZ['TW'])
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return fixed
        with tempfile.TemporaryDirectory() as tmp, patch.object(datastore, 'DB_PATH', str(Path(tmp) / 'market.db')):
            previous = {'sessionDate': '2026-09-24', 'runId': '前次', 'sources': [
                {'name': name, 'status': 'completed', 'result': {'receivedSymbols': ['2330']}}
                for name in ('TWSE 日線', 'TPEx 日線', '大盤日線', '上市法人', '上櫃法人', '還原快照')]}
            previous['sources'][-1]['result']['attemptedAt'] = {'2330': 1}
            previous['sources'][-1]['result']['results'] = {'2330': {'status': 'partial', 'rejectionFingerprint': '前次拒絕'}}
            (Path(tmp) / 'stock_daily_sources.json').write_text(json.dumps(previous), encoding='utf-8')
            with patch.object(sources, 'datetime', Clock), patch.object(datastore, 'list_symbols', return_value=['2330']), \
                    patch.object(sources.http_client, 'fetch_json', side_effect=AssertionError('已完成官方來源不得重抓')), \
                    patch.object(adjusted, 'refresh_snapshots', return_value={'status': 'partial', 'pendingSymbols': ['2330']}) as refresh:
                out = sources.run()
            self.assertEqual(out['status'], 'partial')
            self.assertEqual(refresh.call_args.kwargs['expected_day'], '2026-09-24')
            self.assertEqual(refresh.call_args.kwargs['previous_attempts'], {'2330': 1})
            self.assertEqual(refresh.call_args.kwargs['previous_results'], previous['sources'][-1]['result']['results'])
            self.assertEqual(out['sources'][-1]['status'], 'partial')

    def test_source_update_includes_short_history_and_does_not_duplicate_session(self):
        spec = importlib.util.spec_from_file_location('research_source_test', ROOT / 'scripts/個股研究資料更新.py')
        updater = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(updater)
        with tempfile.TemporaryDirectory() as tmp, patch.object(datastore, 'DB_PATH', str(Path(tmp) / 'market.db')):
            # 9/25 為官方休市日；此案例用 9/23、9/24 驗證有效交易日追加。
            stamp = int(datetime(2026, 9, 23, 9, tzinfo=ss._TZ['TW']).timestamp())
            with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
                conn.executescript(datastore.SCHEMA)
                conn.execute('INSERT INTO bars VALUES(?,?,?,?,?,?,?,?)', ('2330', 'TW', stamp, 10, 10, 10, 10, 1))
            pack = {'timestamps': [stamp + 3600, stamp + 86400], 'quoteClose': [11, 12], 'adjclose': [10, 12],
                    'events': {}, 'source': '本機測試', 'fetchedAt': 1,
                    'rows': [(stamp - 86400, 9, 9, 9, 9, 1), (stamp + 3600, 11, 11, 11, 11, 1),
                             (stamp + 86400, 12, 12, 12, 12, 1)]}
            with patch.object(datastore, 'update', return_value=0), patch.object(datastore, 'fetch_yahoo_daily', return_value=pack) as fetch, \
                    patch.object(updater.tracker, 'CHIP_HISTORY_PATH', str(Path(tmp) / 'chip_history')), redirect_stdout(io.StringIO()):
                code = updater.main(['--start', '2026-09-27', '--end', '2026-09-27', '--data-dir', tmp, '--adjustments'])
            # 首存 10 與來源 11 不相容：追加能力保留，但不能把下載成功誤報為研究可用。
            self.assertEqual(code, 1)
            self.assertEqual(fetch.call_args.kwargs['start_ts'], stamp - 86400)
            self.assertEqual([row[4] for row in datastore.get_bars('2330')], [10, 12])

    def test_refresh_reuses_compatible_snapshot_and_preserves_bad_candidate(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(datastore, 'DB_PATH', str(Path(tmp) / 'market.db')):
            stamp = int(datetime(2026, 9, 23, 9, tzinfo=ss._TZ['TW']).timestamp())
            with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
                conn.executescript(datastore.SCHEMA)
                conn.execute('INSERT INTO bars VALUES(?,?,?,?,?,?,?,?)', ('2330', 'TW', stamp, 10, 10, 10, 10, 1))
            pack = {'timestamps': [stamp], 'quoteClose': [10], 'adjclose': [9],
                    'events': {}, 'source': '本機測試', 'fetchedAt': 1, 'rows': []}
            adjusted.save_snapshot('2330', 'TW', pack)
            with patch.object(datastore, 'fetch_yahoo_daily', side_effect=AssertionError('有效快照不應重抓')):
                out = adjusted.refresh_snapshots(['2330'], expected_day='2026-09-23')
            self.assertEqual(out['status'], 'completed')
            self.assertTrue(out['results']['2330']['reused'])
            with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
                conn.execute('INSERT INTO bars VALUES(?,?,?,?,?,?,?,?)', ('2330', 'TW', stamp + 86400, 12, 12, 12, 12, 1))
            bad = {**pack, 'timestamps': [stamp, stamp + 86400], 'quoteClose': [11, 12],
                   'adjclose': [10, 12], 'fetchedAt': 2}
            with patch.object(datastore, 'fetch_yahoo_daily', return_value=bad):
                out = adjusted.refresh_snapshots(['2330'], expected_day='2026-09-24')
            self.assertEqual(out['status'], 'partial')
            with datastore.read_snapshot() as conn:
                self.assertEqual(adjusted.load_snapshot(conn, '2330')['fetchedAt'], 1)

    def test_refresh_deadline_resumes_least_recently_attempted_symbol(self):
        from deadline import Deadline
        with tempfile.TemporaryDirectory() as tmp, patch.object(datastore, 'DB_PATH', str(Path(tmp) / 'market.db')):
            stamp = int(datetime(2026, 9, 24, 9, tzinfo=ss._TZ['TW']).timestamp())
            with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
                conn.executescript(datastore.SCHEMA)
                for code in ('2330', '0050'):
                    conn.execute('INSERT INTO bars VALUES(?,?,?,?,?,?,?,?)', (code, 'TW', stamp, 10, 10, 10, 10, 1))
            with patch.object(datastore, 'fetch_yahoo_daily', side_effect=AssertionError('預算用盡不得連外')):
                out = adjusted.refresh_snapshots(['0050', '2330'], expected_day='2026-09-24',
                    deadline=Deadline(0), previous_attempts={'0050': 100})
            self.assertEqual(out['pendingSymbols'], ['2330', '0050'])
            self.assertEqual(out['status'], 'partial')

    def test_refresh_accepts_one_complete_new_snapshot_without_rewriting_bars(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(datastore, 'DB_PATH', str(Path(tmp) / 'market.db')):
            stamp = int(datetime(2026, 9, 24, 9, tzinfo=ss._TZ['TW']).timestamp())
            with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
                conn.executescript(datastore.SCHEMA)
                conn.execute('INSERT INTO bars VALUES(?,?,?,?,?,?,?,?)', ('2330', 'TW', stamp, 10, 10, 10, 10, 1))
            pack = {'timestamps': [stamp], 'quoteClose': [10], 'adjclose': [9],
                    'events': {}, 'source': '本機測試', 'fetchedAt': 2, 'rows': [(stamp, 11, 11, 11, 11, 1)]}
            with patch.object(datastore, 'fetch_yahoo_daily', return_value=pack) as fetch:
                out = adjusted.refresh_snapshots(['2330'], expected_day='2026-09-24')
            self.assertEqual(out['status'], 'completed')
            self.assertEqual(fetch.call_args.kwargs['start_ts'], stamp - 86400)
            self.assertEqual(datastore.get_bars('2330')[0][4], 10)
            with datastore.read_snapshot() as conn:
                self.assertEqual(adjusted.load_snapshot(conn, '2330')['fetchedAt'], 2)

    def test_refresh_preserves_explicit_gaps_without_claiming_complete(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(datastore, 'DB_PATH', str(Path(tmp) / 'market.db')):
            stamp = int(datetime(2026, 9, 22, 9, tzinfo=ss._TZ['TW']).timestamp())
            with closing(sqlite3.connect(datastore.DB_PATH)) as conn, conn:
                conn.executescript(datastore.SCHEMA)
                for ts in (stamp, stamp + 86400, stamp + 172800):
                    conn.execute('INSERT INTO bars VALUES(?,?,?,?,?,?,?,?)', ('2330', 'TW', ts, 10, 10, 10, 10, 1))
            pack = {'timestamps': [stamp, stamp + 172800], 'quoteClose': [10, 10], 'adjclose': [9, 9],
                    'events': {}, 'source': '本機測試', 'fetchedAt': 2, 'rows': []}
            with patch.object(datastore, 'fetch_yahoo_daily', return_value=pack):
                out = adjusted.refresh_snapshots(['2330'], expected_day='2026-09-24')
            self.assertEqual(out['status'], 'partial')
            self.assertTrue(out['results']['2330']['savedSnapshot'])
            self.assertEqual(out['results']['2330']['alignment']['missingDates'], ['2026-09-23'])
            with datastore.read_snapshot() as conn:
                saved = adjusted.load_snapshot(conn, '2330')
            self.assertEqual([row['date'] for row in saved['rows']], ['2026-09-22', '2026-09-24'])

    def test_explicit_period_preserves_daily_history_and_otc_fallback(self):
        import urllib.error
        payload = {'chart': {'result': [{'meta': {'dataGranularity': '1d'}, 'timestamp': [1704153600],
            'indicators': {'quote': [{'close': [100], 'open': [99], 'high': [101], 'low': [98], 'volume': [5]}],
                           'adjclose': [{'adjclose': [90]}]}, 'events': {}}]}}
        error_stream = io.BytesIO(b'not found')
        with patch.object(datastore.urllib.request, 'urlopen', side_effect=[
                urllib.error.HTTPError('來源', 404, '無資料', {}, error_stream),
                io.BytesIO(json.dumps(payload).encode())]) as call:
            out = datastore.fetch_yahoo_daily('5347', 'TW', retries=1, with_research=True, start_ts=1000)
        urls = [item.args[0].full_url for item in call.call_args_list]
        self.assertTrue(all('period1=1000&' in url and 'range=' not in url for url in urls))
        self.assertIn('5347.TWO?', out['source'])
        self.assertEqual(out['adjclose'], [90])
        self.assertTrue(error_stream.closed)

    def test_source_monthly_granularity_is_rejected(self):
        payload = {'chart': {'result': [{'meta': {'dataGranularity': '1mo'}}]}}
        with patch.object(datastore.urllib.request, 'urlopen', side_effect=lambda *a, **k: io.BytesIO(json.dumps(payload).encode())):
            with self.assertRaisesRegex(RuntimeError, '非日線'):
                datastore.fetch_yahoo_daily('2330', 'TW', 'max', retries=1, with_research=True)

    def test_dividend_adjustment_and_missing_day_rejection(self):
        b = [{'date': '2026-01-02', 'open': 100, 'high': 101, 'low': 99, 'close': 100, 'volume': 5},
             {'date': '2026-01-05', 'open': 95, 'high': 96, 'low': 94, 'close': 95, 'volume': 5}]
        snap = {'rows': [{'date': '2026-01-02', 'rawClose': 100, 'adjClose': 95},
                         {'date': '2026-01-05', 'rawClose': 95, 'adjClose': 95}]}
        a = adjusted.adjusted_bars(b, snap)
        self.assertEqual(a[0]['close'], a[1]['close'])
        self.assertEqual(b[0]['close'], 100)
        self.assertEqual(a[0]['volume'], b[0]['volume'])
        self.assertIsNone(adjusted.adjusted_bars(b, {'rows': snap['rows'][:1]}))
        self.assertEqual(adjusted.alignment_issues(b, {'rows': snap['rows'][:1]})['missingDates'], ['2026-01-05'])
        snap['rows'][0]['rawClose'] = 99
        self.assertIsNone(adjusted.adjusted_bars(b, snap))
        self.assertEqual(adjusted.alignment_issues(b, snap)['priceMismatches'][0]['sourceClose'], 99)

    def test_cost_formula_threshold_and_nonfinite(self):
        self.assertAlmostEqual(adjusted.net_return(.1, 100), 1.1 * .995 / 1.005 - 1)
        self.assertEqual(adjusted.net_return(.1, 0), 1.1 - 1)
        self.assertIsNone(adjusted.summary([.1] * 19)['medianRet'])
        self.assertEqual(adjusted.summary([.1] * 20)['medianRet'], .1)
        with self.assertRaises(ValueError):
            adjusted.net_return(.1, float('nan'))

    def test_snapshots_do_not_rewrite_bars_and_do_not_mix_versions(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(datastore, 'DB_PATH', str(Path(tmp) / 'market.db')):
            with closing(sqlite3.connect(datastore.DB_PATH)) as c:
                c.executescript(datastore.SCHEMA)
            pack = {'timestamps': [1704153600], 'quoteClose': [100], 'adjclose': [90],
                    'events': {}, 'source': '本機測試', 'fetchedAt': 1}
            adjusted.save_snapshot('2330', 'TW', pack)
            adjusted.save_snapshot('2330', 'TW', {**pack, 'fetchedAt': 2, 'adjclose': [95]})
            with datastore.read_snapshot() as c:
                self.assertEqual(c.execute('SELECT count(*) FROM bars').fetchone()[0], 0)
                self.assertEqual(c.execute('SELECT count(*) FROM stock_adjustment_snapshots').fetchone()[0], 2)
                self.assertEqual(adjusted.load_snapshot(c, '2330')['rows'][0]['adjClose'], 95)


class ObservationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / '每日.sqlite3'
        self.bars = bars(160)
        self.day = datetime.fromisoformat(self.bars[-1]['date']).replace(hour=15, tzinfo=ss._TZ['TW'])
        self.event = {'signalId': 'mom_rsi_rebound', 'date': self.bars[-1]['date'], 'provisional': False,
                      'rule': '固定測試條件'}

    def record(self, now=None, series=None, benchmark=None):
        with patch.object(ss, 'analyze', return_value={'events': [self.event], 'evidence': {'proof': 1}}):
            return daily.capture(self.path, series or [('2330', self.bars)], benchmark or self.bars, now=now or self.day)

    def test_no_backfill_activation_day_or_intraday(self):
        daily.enable(self.path, self.day)
        self.assertEqual(self.record()['eventsAdded'], 0)
        self.assertEqual(self.record(now=self.day + timedelta(days=1))['eventsAdded'], 0)
        self.assertEqual(self.record(now=self.day.replace(hour=10))['eventsAdded'], 0)

    def test_dedup_freezes_original_input_and_zero_event_scan(self):
        daily.enable(self.path, self.day - timedelta(days=1))
        self.assertEqual(self.record()['eventsAdded'], 1)
        self.bars[-1]['close'] *= 1.1
        with patch.object(daily, 'engine_digest', return_value='新引擎'):
            self.assertEqual(self.record()['eventsAdded'], 0)
        self.assertEqual(daily.status(self.path)['events'], 1)

    def test_outcomes_wait_for_all_sessions_and_are_immutable(self):
        daily.enable(self.path, self.day - timedelta(days=1))
        self.record()
        future = bars(168)
        now = datetime.fromisoformat(future[-1]['date']).replace(hour=15, tzinfo=ss._TZ['TW'])
        missing = future[:162] + future[163:]
        self.assertEqual(self.record(now, [('2330', missing)], future)['outcomesAdded'], 0)
        self.assertEqual(self.record(now, [('2330', future)], future)['outcomesAdded'], 1)
        with closing(sqlite3.connect(self.path)) as c:
            original = c.execute('SELECT payload FROM daily_outcomes').fetchone()[0]
        for b in future[160:]:
            b['close'] *= 2
        self.record(now, [('2330', future)], future)
        with closing(sqlite3.connect(self.path)) as c:
            self.assertEqual(c.execute('SELECT payload FROM daily_outcomes').fetchone()[0], original)

    def test_no_benchmark_no_event(self):
        daily.enable(self.path, self.day - timedelta(days=1))
        with patch.object(ss, 'analyze', return_value={'events': [self.event]}):
            out = daily.capture(self.path, [('2330', self.bars)], [], now=self.day)
        self.assertEqual(out['eventsAdded'], 0)
        self.assertEqual(out['status'], 'waiting')

    def test_missing_benchmark_session_cannot_shift_outcome(self):
        daily.enable(self.path, self.day - timedelta(days=1))
        self.record()
        future = bars(168)
        now = datetime.fromisoformat(future[-1]['date']).replace(hour=15, tzinfo=ss._TZ['TW'])
        benchmark = future[:162] + future[163:]
        self.assertEqual(self.record(now, [('2330', future)], benchmark)['outcomesAdded'], 0)


class MaintenanceTests(unittest.TestCase):
    def test_new_stock_with_100_bars_is_included_in_daily_capture(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(datastore, 'DB_PATH', str(Path(tmp) / 'market.db')):
            data = bars(100)
            today = datetime.fromisoformat(data[-1]['date']).replace(hour=15, tzinfo=ss._TZ['TW'])
            with closing(sqlite3.connect(datastore.DB_PATH)) as c, c:
                c.executescript(datastore.SCHEMA)
                for symbol in ('2330', '^TWII'):
                    c.executemany('INSERT INTO bars VALUES(?,?,?,?,?,?,?,?)',
                        [(symbol, 'TW', datetime.fromisoformat(b['date']).replace(tzinfo=ss._TZ['TW']).timestamp(),
                          b['open'], b['high'], b['low'], b['close'], b['volume']) for b in data])
            daily.enable(maintenance.paths()[1], today - timedelta(days=1))
            with patch.object(ss, 'analyze', return_value={'events': [{'signalId': 'mom_rsi_rebound', 'date': data[-1]['date']}]}):
                result = maintenance.capture(today)
            self.assertEqual(result['currentSymbols'], 1)
            self.assertEqual(result['eventsAdded'], 1)

    def test_private_routes_require_owner(self):
        import private_web_gateway as gateway
        from types import SimpleNamespace
        settings = SimpleNamespace(extra_read_paths=(), extra_control_paths=())
        for method, path in [('GET', '/stock-signals/research/status'), ('POST', '/stock-signals/research/refresh')]:
            self.assertFalse(gateway.route_permission(method, path, 'reader', settings))
            self.assertTrue(gateway.route_permission(method, path, 'owner', settings))

    def test_failure_is_persisted_and_cannot_be_called_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / 'data/state.json'
            state.parent.mkdir()
            with patch.object(maintenance, 'paths', return_value=(state, state.with_suffix('.sqlite3'))), \
                    patch.object(maintenance, 'inventory', side_effect=ValueError('資料失敗')), \
                    self.assertRaises(ValueError):
                maintenance.run()
            saved = json.loads(state.read_text(encoding='utf-8'))
            self.assertEqual(saved['status'], 'failed')
            self.assertEqual(saved['steps'][0]['status'], 'failed')
            events = [json.loads(s) for s in (Path(tmp) / 'logs/stock_research_maintenance.jsonl').read_text(encoding='utf-8').splitlines()]
            self.assertEqual(len({e['runId'] for e in events}), 1)
            self.assertEqual(events[-1]['event'], '工作失敗')


if __name__ == '__main__':
    unittest.main()
