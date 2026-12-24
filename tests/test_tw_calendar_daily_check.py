"""每日年度開休市日曆核對（個股研究維護.calendar_tick）的回歸驗證。不連網。

起因：年度日曆只有官方日線流程會自動寫入，而那些流程都排在「今天是表定交易日」的檢查後面；資料庫沒有
新年度時交易日一律判成未知，跨年後每日更新無聲停擺，而且不會自己恢復。另外，台股交易參考.json
人工核對年度之後的年度，datastore.completed_daily_cutoff 只接受七日內核對過的年度日曆，
年度列一過期，當天的日線就會被排除。"""
import contextlib
import io
import json
import sqlite3
import sys
import tempfile
import types
import unittest
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))
import datastore
import log_once
import 個股研究維護 as maintenance
import 台股交易參考 as ref
import 台股日線 as official

TZ = official.TZ
PRIMARY = 'https://www.twse.com.tw/rwd/zh/holidaySchedule/holidaySchedule'
# 取自 TWSE「116 年市場開休市日期」回應的實際格式（節錄）。
ROWS_2027 = [
    ['2027-01-01', '中華民國開國紀念日', '依規定放假1日。'],
    ['2027-01-04', '國曆新年開始交易日', '國曆新年開始交易。'],
    ['2027-02-01', '農曆春節前最後交易日', '農曆春節前最後交易。\r\n2月2日及2月3日市場無交易，僅辦理結算交割作業。\r\n'],
    ['2027-02-02', '市場無交易，僅辦理結算交割作業。', ''],
]


def clock_at(fixed):
    """讓被測模組看到的「現在」等於模擬時間（save_calendar 記下的核對時間、常駐迴圈的當下）。"""
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed.astimezone(tz) if tz else fixed.replace(tzinfo=None)
    return Clock


class CalendarCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / 'market.db'
        patcher = patch.object(datastore, 'DB_PATH', str(self.db))
        patcher.start()
        self.addCleanup(patcher.stop)
        datastore.init_db()
        self.reset()
        self.addCleanup(self.reset)
        # 假的官方來源：calls／seen 記錄每次主端點請求的年度與當下的收據狀態；failing 的年度逾時；
        # rows 可替換某個年度的回應列；fallback 是 OpenAPI 備援的回應（None 表示備援也連不上）；during 在請求途中執行。
        self.calls, self.seen, self.failing, self.rows, self.fallback, self.during = [], [], set(), {}, None, None
        self.configure(True)

    @staticmethod
    def reset():
        ref._db_calendar_cache.clear()
        log_once.reset_for_tests()

    @staticmethod
    def configure(enabled):
        with patch.object(maintenance, 'start_daemon'):
            maintenance.configure_schedule(enabled)

    @property
    def receipt_path(self):
        return self.db.parent / 'stock_daily_calendar.json'

    def receipt(self):
        return json.loads(self.receipt_path.read_text(encoding='utf-8'))

    def fetch(self, url):
        if not url.startswith(PRIMARY + '?'):
            if self.fallback is None:
                raise TimeoutError('測試：備援來源不可用')
            return self.fallback, '備'
        year = int(parse_qs(urlparse(url).query)['date'][0][:4])
        self.calls.append(year)
        self.seen.append(self.receipt()[str(year)]['status'])
        if self.during:
            self.during()
        if year in self.failing:
            raise TimeoutError('測試：官方來源逾時')
        rows = self.rows.get(year, ROWS_2027 if year == 2027 else [[f'{year}-01-01', '中華民國開國紀念日', '依規定放假1日。']])
        return {'stat': 'ok', 'date': f'{year}0101', 'fields': ['日期', '名稱', '說明'], 'data': rows}, '曆'

    def tick(self, current):
        with patch.object(official, 'datetime', clock_at(current)):
            return maintenance.calendar_tick(current, fetch=self.fetch)

    def quiet_tick(self, current):
        with contextlib.redirect_stdout(io.StringIO()):
            return self.tick(current)

    def stored(self, year):
        with closing(sqlite3.connect(self.db)) as conn:
            row = conn.execute('SELECT closed,opened,refreshed_at FROM calendar_years WHERE year=?', (year,)).fetchone()
        return row and (json.loads(row[0]), json.loads(row[1]), datetime.fromisoformat(row[2]))


class CalendarTickTests(CalendarCase):
    def test_requires_the_owner_setting(self):
        self.configure(False)
        self.assertFalse(self.tick(datetime(2026, 12, 26, 10, 0, tzinfo=TZ)))
        self.assertEqual(self.calls, [])
        self.assertFalse(self.receipt_path.exists())

    def test_disabling_during_the_current_year_fetch_skips_the_next_year(self):
        self.during = lambda: self.configure(False)
        self.assertTrue(self.tick(datetime(2026, 12, 26, 10, 0, tzinfo=TZ)))   # 已送出的當年度照常完成
        self.assertEqual(self.calls, [2026])
        self.assertEqual(list(self.receipt()), ['2026'])

    def test_december_preloads_next_year_so_new_year_sessions_are_known(self):
        # 先查一次：「該年度沒有日曆」也會被 台股交易參考 快取一小時。
        self.assertEqual(ref.session(date(2027, 1, 4))['status'], 'unknown')
        self.assertIsNone(ref.previous_session('2027-01-04'))
        saturday = datetime(2026, 12, 26, 10, 0, tzinfo=TZ)        # 週六：不受交易日判斷限制
        self.assertTrue(self.tick(saturday))
        self.assertEqual(self.calls, [2026, 2027])
        self.assertEqual(self.seen, ['reserved', 'reserved'])      # 收據先於外送
        self.assertEqual(self.stored(2027)[:2], (['2027-01-01', '2027-02-02'], ['2027-01-04', '2027-02-01']))
        self.assertEqual(self.receipt()['2027'], {'day': '2026-12-26', 'attemptedAt': saturday.isoformat(),
                                                  'status': 'completed', 'closed': 2, 'opened': 2})
        # 不必等一小時快取過期就改判。
        self.assertEqual(ref.session(date(2027, 1, 1))['status'], 'closed')
        self.assertEqual(ref.session(date(2027, 1, 4))['status'], 'scheduled')
        self.assertEqual(ref.session(date(2027, 2, 2))['status'], 'closed')
        self.assertEqual(ref.previous_session('2027-01-04'), '2026-12-31')
        self.assertTrue(ref.calendar_covers(2027))

    def test_next_year_is_added_from_the_first_of_december(self):
        self.assertTrue(self.tick(datetime(2026, 11, 30, 23, 50, tzinfo=TZ)))
        self.assertEqual(self.calls, [2026])
        self.assertTrue(self.tick(datetime(2026, 12, 1, 0, 5, tzinfo=TZ)))
        self.assertEqual(self.calls, [2026, 2026, 2027])

    def test_unknown_year_stops_the_daily_schedule_with_a_record_until_the_calendar_arrives(self):
        monday = datetime(2027, 1, 4, 18, 40, tzinfo=TZ)
        output = io.StringIO()
        with patch.object(maintenance.job_queue, 'submit', return_value={'queued': True}) as submit:
            with contextlib.redirect_stdout(output):
                self.assertFalse(maintenance.schedule_tick(datetime(2026, 12, 26, 18, 40, tzinfo=TZ)))
                self.assertEqual(output.getvalue(), '')                               # 休市（週六）不是未知，不留這一行
                self.assertFalse(maintenance.schedule_tick(monday))
                self.assertFalse(maintenance.schedule_tick(monday.replace(minute=50)))
            submit.assert_not_called()
            self.assertEqual(output.getvalue().count('今日交易日曆未知'), 1)          # 限頻：一小時一行
            self.assertFalse((self.db.parent / 'stock_daily_attempts.json').exists())  # 沒有佔用時段收據
            self.assertTrue(self.tick(monday))                                         # 跨年後才補上也能恢復
            self.assertEqual(self.calls, [2027])
            self.assertTrue(maintenance.schedule_tick(monday))
            self.assertEqual(submit.call_args.args[0], 'stock-daily-sources')

    def test_checks_every_calendar_day_without_relying_on_the_seven_day_cache(self):
        saturday = datetime(2027, 3, 6, 9, 0, tzinfo=TZ)
        self.assertTrue(self.tick(saturday))
        self.assertEqual(self.calls, [2027])                       # 12 月以外只核對當年度
        self.assertFalse(self.tick(saturday.replace(hour=15)))
        self.assertEqual(self.calls, [2027])                       # 同一個日曆日不重複外送
        self.assertEqual(self.stored(2027)[2], saturday)
        sunday = saturday + timedelta(days=1)
        self.assertTrue(self.tick(sunday))
        self.assertEqual(self.calls, [2027, 2027])                 # 年度列才一天大也重新核對
        self.assertEqual(self.stored(2027)[2], sunday)
        self.assertEqual(list(self.receipt()), ['2027'])

    def test_daily_check_keeps_same_day_bars_acceptable_after_the_verified_year(self):
        def evening(day):
            return datetime(2027, 1, day, 18, 30, tzinfo=TZ)

        self.tick(datetime(2027, 1, 4, 0, 5, tzinfo=TZ))
        self.assertEqual(datastore.completed_daily_cutoff('TW', now=evening(4), path=self.db), date(2027, 1, 4))
        # 沒有每日核對：八天後年度列過期，當天收盤後的日線仍被當成尚未完成而排除。
        self.assertEqual(datastore.completed_daily_cutoff('TW', now=evening(12), path=self.db), date(2027, 1, 11))
        self.tick(datetime(2027, 1, 12, 0, 5, tzinfo=TZ))
        self.assertEqual(datastore.completed_daily_cutoff('TW', now=evening(12), path=self.db), date(2027, 1, 12))

    def test_failed_current_year_retries_hourly_and_next_year_every_six_hours(self):
        start = datetime(2026, 12, 28, 8, 0, tzinfo=TZ)
        self.failing = {2026, 2027}
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertFalse(self.tick(start))
        self.assertEqual(self.calls, [2026, 2027])                 # 一個年度失敗不擋另一個年度
        self.assertIn('2026 年官方開休市日曆未取得，一小時後再試', output.getvalue())
        self.assertIn('2027 年官方開休市日曆未取得，六小時後再試', output.getvalue())
        self.assertEqual({year: item['status'] for year, item in self.receipt().items()},
                         {'2026': 'failed', '2027': 'failed'})
        self.assertEqual(self.receipt()['2026']['error'], 'TimeoutError')
        self.assertIsNone(self.stored(2027))
        self.assertFalse(self.quiet_tick(start + timedelta(minutes=30)))
        self.assertEqual(self.calls, [2026, 2027])                 # 冷卻時間內不重試
        self.failing = {2027}
        self.assertTrue(self.quiet_tick(start + timedelta(hours=1)))
        self.assertEqual(self.calls, [2026, 2027, 2026])           # 一小時後只重試當年度
        self.assertFalse(self.quiet_tick(start + timedelta(hours=5, minutes=50)))
        self.assertEqual(self.calls, [2026, 2027, 2026])           # 下一年度六小時內不重試
        self.assertFalse(self.quiet_tick(start + timedelta(hours=6)))
        self.assertEqual(self.calls, [2026, 2027, 2026, 2027])     # 六小時後重試，仍失敗
        self.failing = set()
        self.assertTrue(self.quiet_tick(start + timedelta(days=1)))
        self.assertEqual(self.calls, [2026, 2027, 2026, 2027, 2026, 2027])
        self.assertEqual({year: item['status'] for year, item in self.receipt().items()},
                         {'2026': 'completed', '2027': 'completed'})

    def test_a_restart_during_a_fetch_does_not_resend_within_the_cooldown(self):
        crashed = datetime(2026, 12, 28, 8, 0, tzinfo=TZ)
        reserved = {'day': '2026-12-28', 'attemptedAt': crashed.isoformat(), 'status': 'reserved'}
        self.receipt_path.write_text(json.dumps({'2026': reserved, '2027': reserved}), encoding='utf-8')
        self.assertFalse(self.tick(crashed + timedelta(minutes=10)))
        self.assertEqual(self.calls, [])                           # 重啟後冷卻時間內不外送
        self.assertTrue(self.tick(crashed + timedelta(minutes=61)))
        self.assertEqual(self.calls, [2026])                       # 當年度滿一小時
        self.assertTrue(self.tick(crashed + timedelta(hours=6, minutes=1)))
        self.assertEqual(self.calls, [2026, 2027])                 # 下一年度滿六小時

    def test_a_receipt_without_a_usable_attempt_time_is_retried_right_away(self):
        now = datetime(2027, 3, 8, 9, 0, tzinfo=TZ)
        unusable = {'缺少': None, '無法解讀': '不是時間', '沒有時區': '2027-03-08T08:50:00',
                    '在未來（時鐘往回調）': (now + timedelta(hours=2)).isoformat()}
        for label, attempted in unusable.items():
            with self.subTest(label):
                failed = {'day': '2027-03-08', 'status': 'failed'}
                if attempted:
                    failed['attemptedAt'] = attempted
                self.receipt_path.write_text(json.dumps({'2027': failed}), encoding='utf-8')
                self.calls.clear()
                self.assertTrue(self.tick(now))
                self.assertEqual(self.calls, [2027])               # 讀不出上次的嘗試時間，不能因此整天不重試

    def test_a_bad_official_list_never_overwrites_the_stored_calendar(self):
        earlier = datetime(2027, 3, 1, 9, 0, tzinfo=TZ)
        with patch.object(official, 'datetime', clock_at(earlier)):
            official.save_calendar(self.db, 2027, {date(2027, 1, 1), date(2027, 2, 2)}, set())
        monday = datetime(2027, 3, 8, 9, 0, tzinfo=TZ)
        bad = {'沒有任何休市日': [['2027-01-04', '國曆新年開始交易日', '國曆新年開始交易。']],
               '同一天既休市又交易': [['2027-01-01', '中華民國開國紀念日', '依規定放假1日。'],
                                      ['2027-01-01', '國曆新年開始交易日', '國曆新年開始交易。']]}
        for offset, (label, rows) in enumerate(bad.items()):
            with self.subTest(label):
                self.rows[2027] = rows
                self.assertFalse(self.quiet_tick(monday + timedelta(days=offset)))
                self.assertEqual(self.stored(2027), (['2027-01-01', '2027-02-02'], [], earlier))
                failed = self.receipt()['2027']
                self.assertEqual((failed['status'], failed['error'], failed['sourceErrors']), ('failed', 'ValueError', []))
                ref._db_calendar_cache.clear()                                         # 重新讀資料庫，不沿用上一輪的快取
                self.assertEqual(ref.session(date(2027, 2, 2))['status'], 'closed')    # 讀取端仍讀得到原本的日曆
        # 壞回應不算完成：官方恢復正常後，一小時後的重試就補上。
        del self.rows[2027]
        self.assertTrue(self.tick(monday + timedelta(days=1, hours=1)))
        self.assertEqual(self.stored(2027)[:2], (['2027-01-01', '2027-02-02'], ['2027-01-04', '2027-02-01']))

    def test_receipt_tells_a_failed_primary_source_from_an_unpublished_year(self):
        # 備援（OpenAPI）只列一個年度；主端點失敗時 台股日線.calendar 回報的也是「年度不足」。
        self.fallback = [{'Date': '1150101', 'Name': '中華民國開國紀念日', 'Description': '依規定放假1日。'}]
        self.failing = {2027}
        self.assertTrue(self.quiet_tick(datetime(2026, 12, 26, 10, 0, tzinfo=TZ)))     # 當年度照常完成
        failed = self.receipt()['2027']
        self.assertEqual((failed['status'], failed['error'], failed['reason']), ('failed', 'ValueError', '官方休市資料年度不足'))
        self.assertEqual(failed['sourceErrors'], [{'source': PRIMARY, 'error': 'TimeoutError'}])
        # 官方尚未公布：主端點有回應但沒有資料，收據上沒有來源失敗。
        self.failing, self.rows[2027] = set(), []
        self.assertTrue(self.quiet_tick(datetime(2026, 12, 27, 10, 0, tzinfo=TZ)))
        failed = self.receipt()['2027']
        self.assertEqual((failed['status'], failed['reason'], failed['sourceErrors']), ('failed', '官方休市資料年度不足', []))
        self.assertIsNone(self.stored(2027))
        # 來源失敗各年度分開記：當年度主端點失敗、備援補上時，那一筆不混進下一年度的收據。
        self.failing = {2026}
        self.assertTrue(self.quiet_tick(datetime(2026, 12, 28, 10, 0, tzinfo=TZ)))
        self.assertEqual(self.receipt()['2026']['status'], 'completed')
        self.assertEqual(self.receipt()['2027']['sourceErrors'], [])


class DaemonLoopWiringTests(CalendarCase):
    def run_one_round(self, current, calendar_error=None):
        order = []

        def record(name, error=None):
            def call(_current):
                order.append(name)
                if error:
                    raise error
                return False
            return call

        def stop(_seconds):
            raise SystemExit                                       # 只跑一輪；執行緒以 SystemExit 結束不印追蹤

        with patch.object(maintenance, '_thread', None), \
                patch.object(maintenance, 'datetime', clock_at(current)), \
                patch.object(maintenance, 'time', types.SimpleNamespace(sleep=stop)), \
                patch.object(maintenance, 'calendar_tick', record('calendar', calendar_error)), \
                patch.object(maintenance, 'report_tick', record('report')), \
                patch.object(maintenance, 'catch_up_tick', record('gap')), \
                patch.object(maintenance, 'schedule_tick', record('schedule')), \
                patch.object(maintenance.job_queue, 'submit', return_value={'queued': True}):
            maintenance.start_daemon()
            worker = maintenance._thread
            worker.join(10)
            self.assertFalse(worker.is_alive())
        return order

    def test_loop_checks_the_calendar_first_and_keeps_going_when_it_fails(self):
        monday = datetime(2026, 12, 28, 18, 40, tzinfo=TZ)         # 平日 14～21 時：每日排程也在這一輪
        with self.assertLogs(maintenance.__name__, level='ERROR') as logs:
            order = self.run_one_round(monday, RuntimeError('測試'))
        self.assertEqual(order, ['calendar', 'report', 'gap', 'schedule'])
        self.assertIn('官方年度開休市日曆檢查失敗', logs.output[0])

    def test_loop_checks_the_calendar_outside_the_weekday_schedule_window(self):
        for label, current in (('週六', datetime(2026, 12, 26, 10, 0, tzinfo=TZ)),
                               ('平日凌晨', datetime(2026, 12, 28, 0, 5, tzinfo=TZ))):
            with self.subTest(label):
                self.assertEqual(self.run_one_round(current), ['calendar', 'report', 'gap'])


if __name__ == '__main__':
    unittest.main()
