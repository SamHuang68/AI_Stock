"""前瞻留存停擺：判定、每日結報通知、背景工作列，以及留存工作不空跑、不誤標逾時。"""
import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing, nullcontext
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))
import alert_daemon
import stock_signals as ss
import 個股研究維護 as maintenance
import 每日個股留存 as daily
import 台股交易參考 as reference
import 證據限制回報 as reports

TZ = ss._TZ['TW']


def at(day, clock='20:45'):
    return datetime.fromisoformat(day + 'T' + clock + ':00').replace(tzinfo=TZ)


class LedgerCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.ledger = self.data / 'stock_daily_observations.sqlite3'
        for target in (patch.object(maintenance.datastore, 'DB_PATH', str(self.data / 'market.db')),
                       # 臨時休市：官方十月收據沒有列 2026-10-23。
                       patch.object(reference, '_actual_session_months', lambda: self.receipts)):
            target.start()
            self.addCleanup(target.stop)
        self.receipts = {}
        daily.enable(self.ledger, at('2026-10-01', '09:00'))

    def store(self, day, count, run=None):
        with closing(sqlite3.connect(self.ledger)) as conn, conn:
            conn.executemany('INSERT INTO daily_inputs VALUES(?,?,?,?,?)',
                             [(day + str(i), str(1000 + i), day, '', b'') for i in range(count)])
            if run is not None:
                conn.execute('INSERT INTO daily_runs VALUES(?,?)', (
                    at(day, '18:45').isoformat(), json.dumps({'sessionDate': day, 'scanned': count, **run})))

    def health(self, day, clock='20:45', sources=None):
        return reports.ledger_health(self.ledger, sources or {}, at(day, clock))


class HealthTests(LedgerCase):
    def test_two_empty_sessions_are_a_stall_but_closures_are_not(self):
        self.receipts = {'2026-10': ('2026-10-30', {'2026-10-%02d' % d for d in (20, 21, 22, 27, 28, 29, 30)})}
        self.store('2026-10-21', 3)
        self.store('2026-10-22', 3)
        self.assertNotEqual(self.health('2026-10-26')['state'], 'stalled')    # 臨時休市（10-23）＋公告休市（10-26）
        first = self.health('2026-10-27')
        self.assertEqual((first['state'], first['sessions'][0]), ('missed', {'date': '2026-10-27', 'inputs': 0}))
        stalled = self.health('2026-10-28')
        self.assertEqual((stalled['state'], stalled['reason']), ('stalled', 'no_inputs'))
        self.assertEqual([row['date'] for row in stalled['sessions']], ['2026-10-28', '2026-10-27'])
        self.assertIn('2026-10-28', stalled['summary'])

    def test_today_counts_only_after_the_nightly_cutoff_or_once_captured(self):
        self.store('2026-10-27', 3)
        before = self.health('2026-10-29', '20:39')                             # 10-29 還沒到結報時間：只看 10-28、10-27
        self.assertEqual((before['state'], before['pendingToday']), ('missed', True))
        self.assertEqual(self.health('2026-10-29', '20:40')['state'], 'stalled')
        self.store('2026-10-29', 3)
        recovered = self.health('2026-10-29', '18:50')
        self.assertEqual((recovered['state'], recovered['pendingToday']), ('ok', False))

    def test_sessions_up_to_activation_are_not_a_stall(self):
        self.assertEqual(self.health('2026-10-01')['state'], 'accumulating')
        self.assertEqual(self.health('2026-10-02')['state'], 'missed')
        self.assertEqual(self.health('2026-10-05')['state'], 'stalled')

    def test_unknown_calendar_is_a_stall_even_when_the_last_session_was_captured(self):
        self.store('2026-12-30', 3)
        self.store('2026-12-31', 3)
        with patch.object(reference, '_db_calendar', return_value=None):
            result = self.health('2027-01-04')
        self.assertEqual((result['state'], result['reason'], result['alertKey']),
                         ('stalled', 'calendar_unknown', 'calendar_unknown/2027-01-04'))

    def test_disabled_ledger_never_stalls(self):
        self.assertEqual(reports.ledger_health(self.data / '沒有.sqlite3', {}, at('2026-10-28'))['state'], 'disabled')

    def test_missing_prices_split_into_officially_explained_and_unexplained(self):
        self.store('2026-10-27', 4)
        gaps = [{'symbol': s, 'reason': 'missing_current_bar'} for s in ('2064', '6870', '8183', '2314')]
        gaps.append({'symbol': '0053', 'reason': 'incomplete_or_discontinuous_history'})
        run = {'priceExclusions': gaps, 'missingChipInputs': [{'symbol': '00636K'}]}
        self.store('2026-10-28', 4, run)
        sources = {'sessionDate': '2026-10-28', 'noPriceSymbols': ['2064'], 'suspendedSymbols': ['6870'],
                   'inactiveSymbols': [{'symbol': '8183'}],
                   'sources': [{'name': '上市法人', 'status': 'completed'}, {'name': '上櫃法人', 'status': 'completed'}]}
        result = self.health('2026-10-28', sources=sources)
        self.assertEqual((result['state'], result['explained'], result['unexplained'], result['historyShort']),
                         ('gaps', 3, ['2314'], 1))
        # 名單補上之後就只剩已說明的缺口。
        sources['noPriceSymbols'].append('2314')
        self.assertEqual(self.health('2026-10-28', sources=sources)['state'], 'ok')
        # 籌碼日檔沒完成，或名單屬於別的交易日，一律算無法說明。
        sources['sources'][1]['status'] = 'failed'
        self.assertEqual(self.health('2026-10-28', sources=sources)['state'], 'gaps')
        self.assertEqual(len(self.health('2026-10-28', sources={**sources, 'sessionDate': '2026-10-27'})['unexplained']), 4)

    def test_capturing_only_a_few_symbols_is_shown_as_a_gap(self):
        self.store('2026-10-27', 2, {'scanned': 2000})
        self.store('2026-10-28', 2, {'scanned': 2000})
        self.assertEqual(self.health('2026-10-28')['state'], 'gaps')

    def test_report_marks_the_stall_without_failing_the_check(self):
        def build(health):
            result = reports.build_report({}, {}, {'enabled': True}, {}, {}, now=at('2026-10-28'), ledger=health)
            check = next(c for c in result['checks'] if c['id'] == 'observation_run')
            forward = next(c for c in result['constraints'] if c['id'] == 'forward')
            return result, check, forward
        baseline = build(None)[0]['execution']
        result, check, forward = build(self.health('2026-10-28'))
        self.assertEqual((check['state'], forward['state'], result['execution']), ('attention', 'attention', baseline))
        self.assertIn('停擺', check['detail'])
        self.store('2026-10-27', 1)
        self.store('2026-10-28', 1, {})
        _, check, forward = build(self.health('2026-10-28'))
        self.assertEqual((check['state'], forward['state']), ('passed', 'observing'))


class NotificationTests(LedgerCase):
    def setUp(self):
        super().setUp()
        self.sent = []
        self.config = {'enabled': True}

        def deliver(cfg, text, subject='', *, source='', now=None):
            self.sent.append((subject, text, source))
            return {'status': 'sent', 'id': 'x'}
        for target in (patch.object(alert_daemon, 'load_config', lambda: self.config),
                       patch.object(alert_daemon, 'deliver', deliver),
                       patch.object(maintenance.pool, 'load_cached', return_value={}),
                       patch.object(maintenance.pool, 'refresh'),
                       patch.object(maintenance.datastore, 'read_snapshot', lambda: nullcontext(None)),
                       patch.object(maintenance.datastore, 'source_revision_status', return_value={}),
                       patch.object(reports, 'collect_inventory', return_value=({}, []))):
            target.start()
            self.addCleanup(target.stop)

    def nightly(self, day):
        maintenance.check_evidence(nightly_day=day, now=at(day))
        return json.loads(maintenance.ledger_health_path().read_text(encoding='utf-8'))

    def test_only_the_nightly_report_notifies_and_once_per_session(self):
        maintenance.check_evidence(recalculate=True, now=at('2026-10-29'))      # 按鈕與來源更新後的檢查不通知
        self.assertEqual(self.sent, [])
        self.assertTrue(maintenance.ledger_health_job(at('2026-10-29'))['alert'])
        self.nightly('2026-10-29')
        self.nightly('2026-10-29')
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.sent[0][2], 'stock_ledger')
        self.nightly('2026-10-30')                                              # 週五：新的交易日仍停擺
        self.assertEqual(len(self.sent), 2)
        self.nightly('2026-10-31')                                              # 週末沒有新的交易日
        self.assertEqual(self.nightly('2026-11-01')['lastAlert']['status'], 'sent')
        self.assertEqual(len(self.sent), 2)

    def test_push_disabled_only_marks_the_screen(self):
        self.config = {'enabled': False}
        state = self.nightly('2026-10-29')
        self.assertEqual((self.sent, state['lastAlert']['status']), ([], 'disabled'))
        row = maintenance.ledger_health_job(at('2026-10-29', '21:00'))
        self.assertEqual((row['phase'], row['alert'], row['running']), ('停擺', True, False))

    def test_a_failing_push_never_loses_the_report_and_is_retried(self):
        with patch.object(alert_daemon, 'deliver', side_effect=OSError('失敗')), \
                self.assertLogs(maintenance.__name__, level='ERROR'):
            state = self.nightly('2026-10-29')
        self.assertEqual(state['state'], 'stalled')
        self.assertIsNone(state.get('lastAlert'))
        self.assertIsNotNone(reports.read_reports(maintenance.report_path())['latest'])
        self.nightly('2026-10-29')
        self.assertEqual(len(self.sent), 1)

    def test_jobs_row_tells_a_missing_or_outdated_check_apart(self):
        row = maintenance.ledger_health_job(at('2026-10-28'))
        self.assertEqual((row['phase'], row['alert']), ('尚未檢查', False))
        self.store('2026-10-28', 1)
        self.store('2026-10-29', 1, {})
        self.nightly('2026-10-29')
        self.assertEqual(maintenance.ledger_health_job(at('2026-10-30', '20:59'))['phase'], '正常')
        late = maintenance.ledger_health_job(at('2026-10-31', '09:00'))
        self.assertEqual((late['phase'], late['alert']), ('逾時未檢查', True))

    def test_health_endpoint_snapshot_includes_the_row(self):
        import quote_api
        self.nightly('2026-10-29')
        self.assertEqual(quote_api.jobs_snapshot()['stock_ledger']['alert'], True)


class ObservationTickTests(LedgerCase):
    NOW = at('2026-10-28', '15:00')

    def tick(self, current, last=None, busy=False):
        with patch.object(maintenance.daily, 'status', return_value={'lastRun': last}), \
                patch.object(maintenance.job_queue, 'is_busy', return_value=busy), \
                patch.object(maintenance.job_queue, 'submit', return_value={'queued': True}) as submit:
            maintenance.observation_tick(current)
        if submit.called:
            self.assertEqual(submit.call_args.args[0], 'stock-daily-observation')
            self.assertEqual(submit.call_args.kwargs['timeout'], maintenance.SOURCES_TIMEOUT_SECONDS)
        return submit.called

    def run_at(self, clock, status='waiting', day='2026-10-28'):
        return {'sessionDate': day, 'status': status, 'asOf': at(day, clock).isoformat()}

    def write(self, name, value):
        (self.data / name).write_text(json.dumps(value), encoding='utf-8')

    def test_with_the_schedule_one_waiting_receipt_until_sources_change(self):
        self.write('stock_daily_schedule.json', {'enabled': True})
        self.assertTrue(self.tick(self.NOW))
        self.assertTrue(self.tick(self.NOW, self.run_at('20:59', 'partial', '2026-10-27')))   # 前一日的收據不算
        waiting = self.run_at('14:05')
        self.assertFalse(self.tick(self.NOW, waiting))
        self.write('stock_daily_attempts.json', {'2026-10-28/1110': {'queuedAt': at('2026-10-28', '18:33').isoformat()},
                                                 'gap/2026-10-28': {'queuedAt': at('2026-10-28', '00:05').isoformat()}})
        later = at('2026-10-28', '18:43')
        self.assertFalse(self.tick(later, waiting, busy=True))                  # 來源更新會自己留存
        self.assertTrue(self.tick(later, waiting))                              # 來源中途失敗：補一次
        partial = self.run_at('18:44', 'partial')
        self.assertFalse(self.tick(later, partial))
        self.write('stock_daily_sources.json', {'sessionDate': '2026-10-28', 'updatedAt': at('2026-10-28', '18:50').isoformat()})
        self.assertTrue(self.tick(at('2026-10-28', '18:53'), partial))

    def test_without_the_schedule_it_keeps_retrying_as_before(self):
        self.assertTrue(self.tick(self.NOW, self.run_at('14:05')))
        self.assertTrue(self.tick(self.NOW, self.run_at('14:05', 'partial')))

    def test_finished_days_never_rerun(self):
        for enabled in (True, False):
            self.write('stock_daily_schedule.json', {'enabled': enabled})
            for status in ('completed', 'closed'):
                self.assertFalse(self.tick(self.NOW, self.run_at('14:05', status)))

    def test_every_queued_check_gets_the_long_deadline(self):
        with patch.object(maintenance.job_queue, 'submit', return_value={'queued': True}) as submit:
            maintenance.submit_evidence()
            maintenance.report_tick(at('2026-10-28'))
        self.assertEqual([c.kwargs['timeout'] for c in submit.call_args_list], [maintenance.SOURCES_TIMEOUT_SECONDS] * 2)

    def test_new_month_receipts_are_visible_to_the_capture_right_after_sources(self):
        import 個股每日資料 as sources
        self.write('stock_daily_schedule.json', {'enabled': True})
        seen = []
        with patch.dict(reference._db_calendar_cache, {'session_months': (float('inf'), None)}, clear=True), \
                patch.object(sources, 'run', return_value={}), \
                patch.object(maintenance, 'capture', lambda: seen.append('session_months' in reference._db_calendar_cache)), \
                patch.object(maintenance, 'check_evidence'):
            maintenance.scheduled_update('2026-10-28')
        self.assertEqual(seen, [False])


if __name__ == '__main__':
    unittest.main()
