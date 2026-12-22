"""臨時休市（表定交易日實際沒有交易）由官方實際成交日收據認定；沒有收據時維持缺日保護。不連網。

原失敗情境：2026-10-23 是平日、年度日曆未列休市，但官方實際成交日收據沒有這一天。
舊行為把它當成缺漏的表定交易日，所有個股的連續歷史在此中斷，每日留存兩個月沒有新增事件，
觀察期跨過這一天的成熟結果也永遠停在 missing_benchmark_sessions。
"""
import contextlib
import io
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server'))

import datastore  # noqa: E402
import log_once  # noqa: E402
import stock_signals as ss  # noqa: E402
import 台股交易參考 as ref  # noqa: E402
import 每日個股留存 as daily  # noqa: E402
import 個股每日資料 as stock_daily  # noqa: E402

CLOSURE = '2026-10-23'          # 表定交易日，官方實際成交日未列
OCTOBER = ['2026-10-01', '2026-10-02', '2026-10-05', '2026-10-06', '2026-10-07', '2026-10-08',
           '2026-10-12', '2026-10-13', '2026-10-14', '2026-10-15', '2026-10-16', '2026-10-19',
           '2026-10-20', '2026-10-21', '2026-10-22', '2026-10-27', '2026-10-28', '2026-10-29', '2026-10-30']


def planned_sessions(first, last):
    """年度日曆的表定交易日（不讀資料庫收據），用來排出測試行情的日期。"""
    closed = ref.references()['calendar']['closed']
    day, end, days = date.fromisoformat(first), date.fromisoformat(last), []
    while day <= end:
        if day.weekday() < 5 and day.isoformat() not in closed:
            days.append(day.isoformat())
        day += timedelta(days=1)
    return days


def bar(day, close=100.0, volume=1000.0):
    return {'date': day, 'open': close, 'high': close + 2, 'low': close - 2, 'close': close, 'volume': volume}


class UnscheduledClosureTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = os.path.join(self.tmp.name, 'market.db')
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute('CREATE TABLE session_months(month TEXT PRIMARY KEY,observed_through TEXT NOT NULL,'
                         'dates TEXT NOT NULL,source_hash TEXT NOT NULL)')
        patcher = mock.patch.object(datastore, 'DB_PATH', self.db)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.clear_cache()
        self.addCleanup(self.clear_cache)
        # 實際成交日：表定交易日扣掉臨時休市那一天。
        self.sessions = [d for d in planned_sessions('2026-07-13', '2026-11-06') if d != CLOSURE]

    @staticmethod
    def clear_cache():
        ref._db_calendar_cache.clear()

    def receipt(self, month='2026-10', through='2026-10-31', dates=OCTOBER):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute('INSERT OR REPLACE INTO session_months VALUES(?,?,?,?)',
                         (month, through, json.dumps(dates), 'test'))
        self.clear_cache()

    # ---- session()：單一源頭 ----
    def test_planned_calendar_alone_still_schedules_the_day(self):
        self.assertEqual(ref.session(CLOSURE)['status'], 'scheduled')

    def test_receipt_that_covers_but_omits_the_day_closes_it(self):
        self.receipt()
        state = ref.session(CLOSURE)
        self.assertEqual(state['status'], 'closed')
        self.assertEqual(state['source'], ref.ACTUAL_SESSION_SOURCE)
        self.assertIn('臨時休市', state['reason'])
        self.assertTrue(ref.is_closed_day(date.fromisoformat(CLOSURE)))
        self.assertFalse(ref.eligible_bar('2330', CLOSURE))
        self.assertEqual(ref.session('2026-10-22')['status'], 'scheduled')    # 收據列為實際成交日
        self.assertEqual(ref.previous_session('2026-10-27'), '2026-10-22')    # 跨過臨時休市與連假
        self.assertEqual(ref.next_session_day('2026-10-22').isoformat(), '2026-10-27')

    def test_day_after_observed_through_is_not_presumed_closed(self):
        # 當月收據只涵蓋到最後實際成交日；之後的平日還沒有證據，不得推定休市。
        self.receipt(through='2026-10-22', dates=OCTOBER[:15])
        self.assertEqual(ref.session(CLOSURE)['status'], 'scheduled')

    def test_invalid_receipt_is_ignored_and_reported_once(self):
        self.receipt(dates=OCTOBER + ['2026-11-02'])     # 日期不屬於該月份
        log_once.reset_for_tests()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(ref.session(CLOSURE)['status'], 'scheduled')
        self.assertIn('tw-actual-sessions-db', out.getvalue())

    def test_missing_database_or_table_keeps_planned_calendar(self):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute('DROP TABLE session_months')
        self.clear_cache()
        self.assertEqual(ref.session(CLOSURE)['status'], 'scheduled')
        with mock.patch.object(datastore, 'DB_PATH', os.path.join(self.tmp.name, 'absent.db')):
            self.clear_cache()
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(ref.session(CLOSURE)['status'], 'scheduled')
            self.assertEqual(out.getvalue(), '')         # 沒有資料庫是正常狀態，不是錯誤

    # ---- verified_sessions()：結果只由呼叫端提供的快照決定 ----
    def test_explicit_connection_does_not_read_another_databases_receipts(self):
        # 全域資料庫的收據把 10-23 列為臨時休市；受檢查的連線沒有收據也沒有年度日曆，
        # 只能依已核對的年度日曆判斷，不得混入另一個資料庫的收據。
        self.receipt()
        self.assertEqual(ref.session(CLOSURE)['status'], 'closed')
        with closing(sqlite3.connect(':memory:')) as other:
            self.assertIn(CLOSURE, ref.verified_sessions('2026-10-20', '2026-10-28', connection=other))
        # 受檢查的連線自己有收據時，以它的收據為準。
        with closing(sqlite3.connect(':memory:')) as other:
            other.execute('CREATE TABLE session_months(month TEXT PRIMARY KEY,observed_through TEXT NOT NULL,'
                          'dates TEXT NOT NULL,source_hash TEXT NOT NULL)')
            other.execute('INSERT INTO session_months VALUES(?,?,?,?)', ('2026-10', '2026-10-31', json.dumps(OCTOBER), 'test'))
            self.assertEqual(ref.verified_sessions('2026-10-20', '2026-10-28', connection=other),
                             ['2026-10-20', '2026-10-21', '2026-10-22', '2026-10-27', '2026-10-28'])
        # 沒有指定連線時讀全域資料庫，與 session() 一致。
        self.assertNotIn(CLOSURE, ref.verified_sessions('2026-10-20', '2026-10-28'))

    # ---- 連續區段 ----
    def test_segments_stay_continuous_across_a_confirmed_closure(self):
        bars = [bar(day) for day in self.sessions]
        self.assertEqual([len(p) for p in ref.continuous_segments('2330', bars, self.sessions)],
                         [self.sessions.index('2026-10-27'), len(self.sessions) - self.sessions.index('2026-10-27')])
        self.receipt()
        self.assertEqual([len(p) for p in ref.continuous_segments('2330', bars, self.sessions)], [len(self.sessions)])

    def test_flat_zero_volume_row_on_the_closure_does_not_break_the_segment(self):
        # 來源在休市日留存的平價零量列（正式資料庫的 2330 即有此列）。
        self.receipt()
        bars = sorted([bar(day) for day in self.sessions] + [bar(CLOSURE, volume=0.0)], key=lambda b: b['date'])
        parts = ref.continuous_segments('2330', bars, self.sessions)
        self.assertEqual([len(p) for p in parts], [len(self.sessions)])
        self.assertNotIn(CLOSURE, [b['date'] for b in parts[0]])

    def test_benchmark_that_traded_on_the_day_overrides_nothing_silently(self):
        # 收據說休市、基準卻有這一天：兩個來源矛盾，個股缺這一天仍須切段，不得靜默接續。
        self.receipt()
        sessions = sorted(self.sessions + [CLOSURE])
        bars = [bar(day) for day in self.sessions]
        self.assertEqual(len(ref.continuous_segments('2330', bars, sessions)), 2)

    def test_true_missing_session_still_breaks_the_segment(self):
        # 收據列為實際成交日的 10-21 若基準與個股都缺，仍是缺日。
        self.receipt()
        sessions = [d for d in self.sessions if d != '2026-10-21']
        bars = [bar(day) for day in sessions]
        self.assertEqual(len(ref.continuous_segments('2330', bars, sessions)), 2)

    # ---- 成熟度 ----
    def test_maturity_is_not_blocked_by_a_confirmed_closure(self):
        following = [d for d in self.sessions if d > '2026-10-15'][:6]
        self.assertEqual(following[-1], '2026-10-27')
        blocked = daily.maturity_progress('2026-10-15', following, following, 5)
        self.assertEqual(blocked['status'], 'missing_benchmark_sessions')
        self.assertEqual(blocked['missingBenchmarkDates'], [CLOSURE])
        self.receipt()
        ready = daily.maturity_progress('2026-10-15', following, following, 5)
        self.assertEqual(ready['status'], 'ready')
        self.assertEqual(ready['expectedSessions'], following)

    def test_suspension_count_skips_a_confirmed_closure(self):
        self.assertEqual(stock_daily.sessions_since('2026-10-22', '2026-10-27'), 2)
        self.receipt()
        self.assertEqual(stock_daily.sessions_since('2026-10-22', '2026-10-27'), 1)

    # ---- 每日留存：原失敗情境 ----
    def capture(self, ledger):
        bars = [bar(day, 100.0 + i * 0.1) for i, day in enumerate(self.sessions)]
        now = datetime(2026, 11, 6, 18, tzinfo=ss._TZ['TW'])
        with mock.patch('urllib.request.urlopen', side_effect=AssertionError('禁止網路呼叫')):
            return daily.capture(ledger, [('2330', bars)], [bar(day) for day in self.sessions], now=now)

    def test_daily_capture_resumes_once_the_closure_is_confirmed(self):
        ledger = Path(self.tmp.name) / 'observations.sqlite3'
        daily.enable(ledger, datetime(2026, 9, 27, 18, tzinfo=ss._TZ['TW']))
        stalled = self.capture(ledger)
        self.assertEqual(stalled['status'], 'waiting')
        self.assertEqual(stalled['priceInputs'], 0)
        self.assertEqual(stalled['priceExclusions'][0]['reason'], 'incomplete_or_discontinuous_history')
        # 10-27 到 11-06 只有 9 個交易日，舊行為要再等六十多個交易日才會恢復。
        self.assertEqual(stalled['priceExclusions'][0]['continuousBars'], 9)
        self.receipt()
        self.receipt(month='2026-11', through='2026-11-06',
                     dates=['2026-11-02', '2026-11-03', '2026-11-04', '2026-11-05', '2026-11-06'])
        resumed = self.capture(ledger)
        self.assertEqual(resumed['priceInputs'], 1)
        self.assertEqual(resumed['currentSymbols'], 1)
        self.assertEqual(resumed['priceExclusions'], [])
        with closing(sqlite3.connect(ledger)) as conn:
            self.assertEqual(conn.execute(
                "SELECT count(*) FROM daily_inputs WHERE symbol='2330' AND session_date='2026-11-06'").fetchone()[0], 1)


if __name__ == '__main__':
    unittest.main()
