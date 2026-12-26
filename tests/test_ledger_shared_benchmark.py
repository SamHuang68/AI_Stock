"""前瞻帳本的大盤序列每份內容只存一列：寫入、讀回、舊列相容與毀損處理。"""
import hashlib
import json
import sqlite3
import sys
import tempfile
import threading
import time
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

        def spy(frozen, horizon, market=None):
            seen.append((frozen['benchmark'], real(frozen, horizon, market)))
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

    def parsed_inputs(self, delay=0):
        """清空已記住的核對結果，並記錄之後實際解壓的凍結輸入（不含共用大盤列）。"""
        payloads = {row[0] for row in self.query('SELECT payload FROM daily_inputs')}
        parsed, real = [], zlib.decompress

        def spy(data, *args):
            if data in payloads:
                parsed.append(data)
                time.sleep(delay)
            return real(data, *args)
        for patcher in (patch.object(diagnostics, '_INPUT_FACTS', {}), patch.object(zlib, 'decompress', side_effect=spy)):
            patcher.start()
            self.addCleanup(patcher.stop)
        return parsed

    def diagnose(self):
        return diagnostics.read_diagnostics(self.path, [b['date'] for b in self.all_bars],
                                            now=self.now + timedelta(days=60))

    def test_unchanged_inputs_are_parsed_once_and_new_ones_are_added(self):
        self.embedded('2330')
        self.capture(['2317'])
        self.mature()
        parsed = self.parsed_inputs()
        first = self.diagnose()
        self.assertEqual(len(parsed), 2)
        self.assertEqual({row['inputFirstRecordedAt'] for row in first['samples']}, {self.now.isoformat()})
        self.assertEqual(self.diagnose(), first)
        self.assertEqual(len(parsed), 2)
        self.capture(['2454'], hour=16)
        parsed.clear()  # 留存本身也會解壓；只看之後的讀取有沒有再解析原本兩筆。
        self.assertEqual(self.diagnose()['events'], 3)
        self.assertEqual(parsed, [])
        self.assertEqual(len(diagnostics._INPUT_FACTS), 3)

    def test_simultaneous_reads_share_one_parse(self):
        for hour, symbol in enumerate(('2330', '2317', '2454'), 15):  # 時間不同，內容才不會相同。
            self.capture([symbol], hour=hour)
        parsed = self.parsed_inputs(delay=0.02)
        results = []
        threads = [threading.Thread(target=lambda: results.append(self.diagnose())) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(30)
        self.assertEqual(len(results), 4)
        self.assertTrue(all(result == results[0] for result in results))
        self.assertEqual(len(parsed), 3)

    def test_evidence_altered_after_a_read_is_still_detected(self):
        self.embedded('2330')
        self.capture(['2317'])
        self.mature()
        self.parsed_inputs()
        self.assertEqual(self.diagnose()['byHorizon']['5'], {'mature': 2})
        frozen = self.frozen('2317')
        packed = lambda value: zlib.compress(daily.encoded(value).encode('utf-8'))
        moved = {**frozen, 'bars': frozen['bars'][:-1]}
        damage = {
            'last bar': ('UPDATE daily_inputs SET payload=? WHERE symbol=?', packed(moved), 'invalid_evidence'),
            'no bars': ('UPDATE daily_inputs SET payload=? WHERE symbol=?', packed({**frozen, 'bars': []}), 'invalid_evidence'),
            'benchmark id': ('UPDATE daily_inputs SET payload=? WHERE symbol=?', packed({**frozen, 'benchmarkId': 'x'}), 'invalid_evidence'),
            'rules': ('UPDATE daily_inputs SET payload=? WHERE symbol=?', packed({**frozen, 'engineDigest': 'x'}), 'invalid_version'),
            'not an object': ('UPDATE daily_inputs SET payload=? WHERE symbol=?', packed([]), 'invalid_evidence'),
            'unreadable': ('UPDATE daily_inputs SET payload=? WHERE symbol=?', b'broken', 'invalid_evidence'),
            'rules column': ('UPDATE daily_inputs SET engine=? WHERE symbol=?', 'x', 'invalid_version'),
            'event': ('UPDATE daily_events SET payload=? WHERE symbol=?', '{}', 'invalid_evidence'),
        }
        kept = self.query('SELECT * FROM daily_inputs WHERE symbol=?', '2317')[0]
        event = self.query('SELECT * FROM daily_events WHERE symbol=?', '2317')[0]
        for name, (sql, value, state) in damage.items():
            with self.subTest(name):
                self.execute(sql, value, '2317')
                for _ in range(2):  # 無效的判定重讀一次仍相同。
                    self.assertEqual(self.diagnose()['byHorizon']['5'], {'mature': 1, state: 1})
                self.execute('INSERT OR REPLACE INTO daily_inputs VALUES(?,?,?,?,?)', *kept)
                self.execute('INSERT OR REPLACE INTO daily_events VALUES(?,?,?,?,?,?,?)', *event)
        self.assertEqual(self.diagnose()['byHorizon']['5'], {'mature': 2})

    def test_embedded_rows_each_keep_their_own_benchmark(self):
        self.embedded('2330')
        own = self.benchmark
        self.benchmark = [*own[:-1], {**own[-1], 'close': 1.0, 'low': 0.5}]
        self.embedded('2317')
        self.mature()
        used, real = {}, comparison._reference

        def spy(frozen, horizon, market=None):
            used[frozen['benchmark'][-1]['close']] = real(frozen, horizon, market)
            return used[frozen['benchmark'][-1]['close']]
        with patch.object(comparison, '_reference', side_effect=spy):
            _, row = self.report()
        self.assertEqual((row['mature'], row['reference']['missing']), (2, 1))
        self.assertIsNotNone(used[own[-1]['close']])
        self.assertIsNone(used[1.0])

    def test_market_regimes_are_computed_once_per_shared_benchmark(self):
        self.capture(['2330', '2317'])
        revised = [*self.benchmark[:-1], {**self.benchmark[-1], 'close': 1.0, 'low': 0.5}]
        self.capture(['2330', '2317', '2454'], revised, hour=16)
        self.mature()
        expected = {}
        for symbol, benchmark in (('2330', self.benchmark), ('2317', self.benchmark), ('2454', revised)):
            expected[symbol] = comparison._reference({**self.frozen(symbol), 'benchmark': benchmark}, HORIZON)
        self.assertIsNotNone(expected['2330'])
        self.assertIsNone(expected['2454'])  # 修訂後的大盤情境不同，沒有可比的過去樣本；用錯大盤就會有值。
        seen, real = [], comparison._reference

        def spy(*args):
            seen.append(real(*args))
            return seen[-1]
        with patch.object(comparison, '_reference', side_effect=spy), \
                patch.object(research, 'market_regimes', wraps=research.market_regimes) as regimes:
            _, row = self.report()
        self.assertEqual((row['mature'], row['reference']['missing']), (3, 1))
        self.assertEqual(regimes.call_count, 2)
        self.assertCountEqual([str(item) for item in seen], [str(item) for item in expected.values()])


if __name__ == '__main__':
    unittest.main()
