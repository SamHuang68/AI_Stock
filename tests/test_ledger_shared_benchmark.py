"""前瞻帳本的大盤序列每份內容只存一列：寫入、讀回、舊列相容與毀損處理。"""
import hashlib
import json
import sqlite3
import sys
import tempfile
import unittest
import zlib
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))
import stock_signals as ss
import 個股前瞻對照 as comparison
import 個股訊號研究 as research
import 前瞻成熟診斷 as diagnostics
import 每日個股留存 as daily
from tests.test_stock_signals import make_bars

SIGNAL = 'mom_rsi_rebound'
HORIZON = 5


class SharedBenchmarkTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'ledger.sqlite3'
        self.all_bars = make_bars([100 + i / 10 for i in range(340)])
        self.bars = self.all_bars[:301]
        self.day = self.bars[-1]['date']
        self.benchmark = [{**bar, 'close': bar['close'] + 0.5} for bar in self.bars]
        self.now = datetime.fromisoformat(self.day).replace(hour=15, tzinfo=ss._TZ['TW'])
        self.version = daily.engine_digest()
        daily.enable(self.path, self.now - timedelta(days=3))
        event = {'signalId': SIGNAL, 'date': self.day}
        patcher = patch.object(ss, 'analyze', side_effect=lambda *a, **k: {'events': [event], 'evidence': {'k': 1}})
        patcher.start()
        self.addCleanup(patcher.stop)

    def query(self, sql, *args):
        with closing(sqlite3.connect(self.path)) as conn:
            return conn.execute(sql, args).fetchall()

    def execute(self, sql, *args):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute(sql, args)

    def capture(self, symbols, benchmark=None, hour=15):
        return daily.capture(self.path, [(s, self.bars) for s in symbols], benchmark or self.benchmark,
                             now=self.now.replace(hour=hour))

    def frozen(self, symbol):
        return json.loads(zlib.decompress(self.query('SELECT payload FROM daily_inputs WHERE symbol=?', symbol)[0][0]))

    def embedded(self, symbol):
        """舊版寫入的列：大盤直接放在每檔內容裡。"""
        input_id = research.digest([self.version, symbol, self.day])
        payload = {'bars': self.bars, 'chips': [], 'benchmark': self.benchmark, 'engineDigest': self.version,
                   'evidence': {'k': 1}, 'observedAt': self.now.isoformat(), 'source': 'datastore 唯讀快照'}
        self.execute('INSERT INTO daily_inputs VALUES(?,?,?,?,?)', input_id, symbol, self.day, self.version,
                     zlib.compress(daily.encoded(payload).encode('utf-8')))
        self.execute('INSERT INTO daily_events VALUES(?,?,?,?,?,?,?)', research.digest([input_id, SIGNAL]), input_id,
                     symbol, self.day, SIGNAL, self.now.isoformat(), json.dumps({'signalId': SIGNAL, 'date': self.day}))
        return payload

    def mature(self):
        prices = self.all_bars[301:302 + HORIZON]
        dates = [b['date'] for b in prices]
        entry = prices[0]['close']
        outcome = {'horizon': HORIZON, 'entryDate': dates[0], 'endDate': dates[-1], 'prices': prices,
                   'expectedSessions': dates, 'pricesDigest': research.digest(prices),
                   'ret': prices[-1]['close'] / entry - 1, 'adverse': min(b['low'] for b in prices[1:]) / entry - 1}
        for (event_id,) in self.query('SELECT id FROM daily_events'):
            self.execute('INSERT INTO daily_outcomes VALUES(?,?,?,?)', event_id, HORIZON, dates[-1], json.dumps(outcome))

    def report(self):
        history = {'research': {'rulesDigest': self.version, 'methodDigest': comparison.method_digest(),
                                'policyDigest': research.digest(research.POLICY), 'signals': []}}
        report = comparison.read_report(self.path, history, sessions=[b['date'] for b in self.all_bars])
        group = next(g for g in report['groups'] if g['rulesDigest'] == self.version)
        signal = next(s for s in group['signals'] if s['signalId'] == SIGNAL)
        return report, next(h for h in signal['horizons'] if h['horizon'] == HORIZON)

    def test_symbols_share_one_row_and_rebuild_the_previous_content(self):
        with patch.object(daily, '_store_benchmark', wraps=daily._store_benchmark) as store:
            result = self.capture(['2330', '2317'])
        self.assertEqual(store.call_count, 1)  # 每次留存只編碼與壓縮一次，不隨股票數增加。
        self.assertEqual(result['eventsAdded'], 2)
        rows = self.query('SELECT id,session_date,observed_at,payload FROM daily_benchmarks')
        self.assertEqual(len(rows), 1)
        benchmark_id, day, stamp, payload = rows[0]
        self.assertEqual((day, stamp), (self.day, self.now.isoformat()))
        self.assertEqual(hashlib.sha256(zlib.decompress(payload)).hexdigest(), benchmark_id)
        with closing(sqlite3.connect(self.path)) as conn:
            for symbol in ('2330', '2317'):
                frozen = self.frozen(symbol)
                self.assertNotIn('benchmark', frozen)
                rebuilt = {k: v for k, v in frozen.items() if k != 'benchmarkId'}
                rebuilt['benchmark'] = diagnostics.frozen_benchmark(conn, frozen)
                self.assertEqual(rebuilt, {
                    'bars': self.bars, 'chips': [], 'benchmark': self.benchmark, 'engineDigest': self.version,
                    'evidence': {'k': 1}, 'observedAt': self.now.isoformat(), 'source': 'datastore 唯讀快照'})

    def test_rerun_reuses_row_and_revised_benchmark_never_overwrites_it(self):
        self.capture(['2330'])
        first = self.query('SELECT * FROM daily_benchmarks')
        original = self.frozen('2330')
        self.capture(['2330', '2317'], hour=16)
        self.assertEqual(self.query('SELECT * FROM daily_benchmarks'), first)
        revised = [dict(bar) for bar in self.benchmark]
        revised[-1]['close'] += 0.25
        self.capture(['2330', '2317', '2454'], revised, hour=17)
        self.assertEqual(self.query('SELECT count(*) FROM daily_benchmarks')[0][0], 2)
        self.assertEqual(self.query('SELECT * FROM daily_benchmarks WHERE id=?', first[0][0]), first)
        self.assertEqual(self.frozen('2330'), original)
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(diagnostics.frozen_benchmark(conn, self.frozen('2317')), self.benchmark)
            self.assertEqual(diagnostics.frozen_benchmark(conn, self.frozen('2454')), revised)

    def test_no_row_without_a_new_input(self):
        self.capture(['2330'], hour=13)
        self.assertEqual(self.query('SELECT count(*) FROM daily_benchmarks')[0][0], 0)

    def test_interrupted_capture_leaves_nothing_and_can_be_retried(self):
        def broken():
            yield '2330', self.bars
            raise RuntimeError('中途失敗')
        with self.assertRaisesRegex(RuntimeError, '中途失敗'):
            daily.capture(self.path, broken(), self.benchmark, now=self.now)
        tables = ('daily_benchmarks', 'daily_inputs', 'daily_events')
        self.assertEqual([self.query(f'SELECT count(*) FROM {t}')[0][0] for t in tables], [0, 0, 0])
        self.capture(['2330'])
        self.assertEqual([self.query(f'SELECT count(*) FROM {t}')[0][0] for t in tables], [1, 1, 1])

    def test_ledger_from_before_the_table_reads_without_writing_and_then_upgrades(self):
        self.execute('DROP TABLE daily_benchmarks')
        self.embedded('2330')
        self.mature()
        before = self.path.read_bytes()
        _, row = self.report()
        self.assertEqual((row['mature'], row['unverified'], row['reference']['missing']), (1, 0, 0))
        self.assertEqual(self.path.read_bytes(), before)
        old = self.query('SELECT * FROM daily_inputs')
        self.capture(['2330', '2317'])
        self.assertEqual(self.query("SELECT * FROM daily_inputs WHERE symbol='2330'"), old)
        self.assertIn('benchmarkId', self.frozen('2317'))
        self.assertEqual(self.query('SELECT count(*) FROM daily_benchmarks')[0][0], 1)

    def test_reference_is_identical_for_embedded_and_shared_rows(self):
        self.embedded('2330')
        self.capture(['2317'])
        self.mature()
        seen = []
        real = comparison._reference

        def spy(frozen, horizon):
            seen.append((frozen['benchmark'], real(frozen, horizon)))
            return seen[-1][1]
        with patch.object(comparison, '_reference', side_effect=spy):
            _, row = self.report()
        self.assertEqual((row['mature'], row['reference']['missing']), (2, 0))
        self.assertEqual(len(seen), 2)
        self.assertEqual(seen[0], seen[1])
        self.assertIsNotNone(seen[0][1])

    def test_missing_or_altered_row_marks_only_its_events_invalid(self):
        damage = {
            'missing': ('DELETE FROM daily_benchmarks WHERE id=?', ()),
            'altered': ('UPDATE daily_benchmarks SET payload=? WHERE id=?',
                        (zlib.compress(daily.encoded(self.benchmark[:-1]).encode('utf-8')),)),
            'unreadable': ('UPDATE daily_benchmarks SET payload=? WHERE id=?', (b'broken',)),
            'null': ('UPDATE daily_benchmarks SET payload=NULL WHERE id=?', ()),
        }
        self.embedded('2330')
        self.capture(['2317'])
        self.mature()
        saved = self.query('SELECT * FROM daily_benchmarks')[0]
        other = daily.encoded(self.benchmark[:-1]).encode('utf-8')  # 另一份完好的大盤不能頂替毀損的那份。
        self.execute('INSERT INTO daily_benchmarks VALUES(?,?,?,?)', hashlib.sha256(other).hexdigest(),
                     self.day, self.now.isoformat(), zlib.compress(other))
        for name, (sql, args) in damage.items():
            with self.subTest(name):
                self.execute(sql, *args, saved[0])
                report, row = self.report()
                self.assertEqual((row['mature'], row['unverified']), (1, 1))
                self.assertEqual(row['pendingReasons'], {'invalid_evidence': 1})
                five = next(h for h in report['diagnostics']['horizons'] if h['horizon'] == HORIZON)
                self.assertEqual((five['mature'], five['reasons']['invalid_evidence']), (1, 1))
                self.execute('INSERT OR REPLACE INTO daily_benchmarks VALUES(?,?,?,?)', *saved)
        _, row = self.report()
        self.assertEqual((row['mature'], row['unverified']), (2, 0))


if __name__ == '__main__':
    unittest.main()
