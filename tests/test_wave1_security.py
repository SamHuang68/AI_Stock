#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Wave 1 Track A security tests: symbol/query validation and gateway hardening."""
from __future__ import annotations

import http.client
import importlib.util
import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
SERVER_DIR = ROOT / 'server'
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import private_web_gateway as gateway  # noqa: E402
import quote_api as qa  # noqa: E402


def _load_server_module():
    """Load server/server.py as an isolated module for HTTP security tests."""
    spec = importlib.util.spec_from_file_location(
        'st_wave1_security_server', SERVER_DIR / 'server.py'
    )
    if spec is None or spec.loader is None:
        raise RuntimeError('unable to load server/server.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ST = _load_server_module()


class _IsolatedServerHandler(ST.Handler):
    """Stub heavy market handlers while keeping real routing & validation."""

    def _handle_keystats(self, sym: str) -> None:
        self._ok(json.dumps({'symbol': sym, 'ok': True}).encode('utf-8'))

    def _handle_fundamental(self, sym: str) -> None:
        self._ok(json.dumps({'symbol': sym, 'ok': True}).encode('utf-8'))

    def _handle_valuation(self, sym: str) -> None:
        self._ok(json.dumps({'symbol': sym, 'ok': True}).encode('utf-8'))


class SymbolAndQueryValidationTests(unittest.TestCase):
    """Unit tests for normalize_symbol, validate_range, validate_interval, and fetch_one."""

    def test_normalize_symbol_accepts_valid_market_and_synthetic_symbols(self) -> None:
        valid_cases = {
            '^TWII': '^TWII',
            '%5ETWII': '^TWII',
            '^GSPC': '^GSPC',
            '^TWOII': '^TWOII',
            'DX-Y.NYB': 'DX-Y.NYB',
            'GC=F': 'GC=F',
            '2330.TW': '2330.TW',
            '0050.TW': '0050.TW',
            '6488.TWO': '6488.TWO',
            'BRK-B': 'BRK-B',
            'BRK.B': 'BRK.B',
            '__MARGIN_RATIO__': '__MARGIN_RATIO__',
            '__TW_MARGIN_CYCLE__': '__TW_MARGIN_CYCLE__',
            '__US_RATES_CREDIT__': '__US_RATES_CREDIT__',
            '__HOLDERS_2330__': '__HOLDERS_2330__',
            '__TXF__': '__TXF__',
        }
        for raw, expected in valid_cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(qa.normalize_symbol(raw), expected)
                self.assertTrue(ST._safe_sym(raw))

    def test_normalize_symbol_rejects_malicious_and_double_encoded_inputs(self) -> None:
        invalid_cases = (
            None,
            '',
            '   ',
            '%255ETWII',
            '%252Fx%253Fa',
            '../etc/passwd',
            '2330..TW',
            '2330/foo',
            '2330?range=1d',
            '2330#frag',
            '2330@example.com',
            'http://evil.example',
            '.2330.TW',
            '-2330.TW',
            '=GC',
            'A' * 33,
        )
        for raw in invalid_cases:
            with self.subTest(raw=raw):
                self.assertIsNone(qa.normalize_symbol(raw))

    def test_validate_range_and_interval_whitelists(self) -> None:
        self.assertIsNone(qa.validate_range(None))
        self.assertIsNone(qa.validate_range(''))
        self.assertEqual(qa.validate_range('5Y'), '5y')
        self.assertEqual(qa.validate_interval('1WK'), '1wk')
        for bad_rng in ('999y', '1d&foo=1', '../1d', 'all'):
            with self.subTest(bad_rng=bad_rng):
                with self.assertRaises(ValueError):
                    qa.validate_range(bad_rng)
        for bad_iv in ('3m', '1d&evil=1', '1s', '1y'):
            with self.subTest(bad_iv=bad_iv):
                with self.assertRaises(ValueError):
                    qa.validate_interval(bad_iv)

    def test_quote_api_fetch_one_rejects_invalid_inputs_without_network(self) -> None:
        with mock.patch.object(qa.urllib.request, 'urlopen') as mocked_open:
            sym, data, from_cache = qa.fetch_one('2330@example.com', rng='1d', interval='1d')
            self.assertIsNone(data)
            self.assertFalse(from_cache)
            self.assertEqual(sym, '2330@example.com')

            _, data2, _ = qa.fetch_one('2330.TW', rng='1d&evil=1', interval='1d')
            self.assertIsNone(data2)

            _, data3, _ = qa.fetch_one('2330.TW', rng='1d', interval='bad_iv')
            self.assertIsNone(data3)
            mocked_open.assert_not_called()

    def test_quote_api_fetch_one_url_encodes_symbol_in_yahoo_request(self) -> None:
        seen_urls: list[str] = []

        class _FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self) -> bytes:
                return b'{"chart":{"result":[{"meta":{"symbol":"^TWII"}}]}}'

        def _fake_urlopen(req, timeout=15):
            seen_urls.append(req.full_url)
            return _FakeResp()

        with mock.patch.object(qa.urllib.request, 'urlopen', side_effect=_fake_urlopen):
            sym, data, _ = qa.fetch_one('^TWII', rng='5d', interval='1d', nocache=True)
        self.assertEqual(sym, '^TWII')
        self.assertIsNotNone(data)
        self.assertEqual(len(seen_urls), 1)
        self.assertIn('/v8/finance/chart/%5ETWII?interval=1d&range=5d', seen_urls[0])


class ServerEndpointValidationTests(unittest.TestCase):
    """HTTP-level validation tests for /keystats/, /fundamental/, /valuation/, /yf/."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.httpd = ThreadingHTTPServer(('127.0.0.1', 0), _IsolatedServerHandler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f'http://127.0.0.1:{cls.httpd.server_port}'

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=2)

    def _get(self, path: str) -> tuple[int, dict]:
        try:
            with urllib.request.urlopen(self.base + path, timeout=3) as resp:
                return resp.status, json.loads(resp.read().decode('utf-8'))
        except urllib.error.HTTPError as exc:
            body = json.loads(exc.read().decode('utf-8'))
            exc.close()
            return exc.code, body

    def test_keystats_fundamental_valuation_reject_bad_symbols_and_accept_valid(self) -> None:
        for prefix in ('/keystats/', '/fundamental/', '/valuation/'):
            for bad in ('%255ETWII', '2330@evil', 'a..b', 'A' * 33):
                with self.subTest(path=prefix + bad):
                    status, body = self._get(prefix + bad)
                    self.assertEqual(status, 400)
                    self.assertIn('error', body)
            for good in ('2330.TW', '%5ETWII', 'DX-Y.NYB', 'GC=F', '__MARGIN_RATIO__'):
                with self.subTest(path=prefix + good):
                    status, body = self._get(prefix + good)
                    self.assertEqual(status, 200)
                    self.assertTrue(body.get('ok'))

    def test_yf_single_and_batch_reject_invalid_range_interval_and_symbols(self) -> None:
        bad_paths = (
            '/yf/2330.TW?range=99y&interval=1d',
            '/yf/2330.TW?range=5d&interval=evil',
            '/yf/%255ETWII?range=5d&interval=1d',
            '/yf/batch?syms=2330.TW,bad@sym&range=5d&interval=1d',
            '/yf/batch?syms=2330.TW&range=bad&interval=1d',
            '/yf/batch?syms=2330.TW&range=5d&interval=bad',
        )
        for path in bad_paths:
            with self.subTest(path=path):
                status, body = self._get(path)
                self.assertEqual(status, 400)
                self.assertIn('error', body)

    def test_fetch_keystats_html_url_encodes_symbol(self) -> None:
        seen_urls: list[str] = []

        class _FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self) -> bytes:
                return b'<html>"symbol":"^TWII"</html>'

        def _fake_urlopen(req, timeout=12):
            seen_urls.append(req.full_url)
            return _FakeResp()

        dummy = ST.Handler.__new__(ST.Handler)
        with mock.patch.object(ST.urllib.request, 'urlopen', side_effect=_fake_urlopen):
            dummy._fetch_keystats_html('^TWII')
        self.assertEqual(seen_urls, ['https://finance.yahoo.com/quote/%5ETWII'])


class _DummyUpstreamHandler(BaseHTTPRequestHandler):
    """Minimal upstream server for gateway integration tests."""

    seen: list[str] = []

    def log_message(self, fmt: str, *args: object) -> None:
        return

    def do_GET(self) -> None:
        self.__class__.seen.append(self.path)
        body = b'{"ok":true}'
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class PrivateWebGatewayHardeningTests(unittest.TestCase):
    """Tests for reader mutating-query restrictions and strict logout origin checks."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmpdir = tempfile.TemporaryDirectory()
        cls.upstream = ThreadingHTTPServer(('127.0.0.1', 0), _DummyUpstreamHandler)
        cls.upstream_thread = threading.Thread(target=cls.upstream.serve_forever, daemon=True)
        cls.upstream_thread.start()

        cls.settings = gateway.Settings(
            listen_host='127.0.0.1',
            listen_port=0,
            upstream_host='127.0.0.1',
            upstream_port=cls.upstream.server_port,
            owner_token='owner-wave1-secret',
            read_token='reader-wave1-secret',
            allowed_hosts=('127.0.0.1', 'localhost'),
            allowed_host_suffixes=('.ts.net',),
            max_body_bytes=1024,
            read_rate_per_minute=100,
            write_rate_per_minute=100,
            upstream_timeout_seconds=5,
            audit_path=Path(cls.tmpdir.name) / 'audit.jsonl',
            access_request_path=Path(cls.tmpdir.name) / 'access_requests.json',
            client_trace_path=Path(cls.tmpdir.name) / 'client.jsonl',
        )
        cls.gw = gateway.create_server(cls.settings)
        cls.gw_thread = threading.Thread(target=cls.gw.serve_forever, daemon=True)
        cls.gw_thread.start()
        cls.port = cls.gw.server_port
        cls.host = f'127.0.0.1:{cls.port}'

    @classmethod
    def tearDownClass(cls) -> None:
        cls.gw.shutdown()
        cls.gw.server_close()
        cls.gw_thread.join(timeout=2)
        cls.upstream.shutdown()
        cls.upstream.server_close()
        cls.upstream_thread.join(timeout=2)
        cls.tmpdir.cleanup()

    def setUp(self) -> None:
        _DummyUpstreamHandler.seen.clear()

    def _raw_request(
        self,
        method: str,
        path: str,
        *,
        token: str | None = None,
        origin: str | None = None,
    ) -> tuple[int, dict[str, str]]:
        headers: dict[str, str] = {'Host': self.host}
        if token is not None:
            headers['Authorization'] = f'Bearer {token}'
        if origin is not None:
            headers['Origin'] = origin
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=3)
        try:
            conn.request(method, path, body=b'' if method == 'POST' else None, headers=headers)
            resp = conn.getresponse()
            resp.read()
            return resp.status, {k.lower(): v for k, v in resp.getheaders()}
        finally:
            conn.close()

    def test_route_permission_blocks_reader_mutating_query_params(self) -> None:
        blocked_for_reader = (
            ('/focus', 'mkt=TW&refresh=1'),
            ('/breadth', 'refresh=true'),
            ('/sectors', 'nocache=1'),
            ('/yf/batch', 'syms=2330.TW&nocache=1'),
            ('/pulse', 'action=rebuild'),
            ('/pulse', 'refresh=0&refresh=1'),
            ('/pulse', 'REFRESH=1'),
        )
        for path, query in blocked_for_reader:
            with self.subTest(path=path, query=query):
                self.assertFalse(
                    gateway.route_permission('GET', path, 'reader', self.settings, query=query)
                )
                self.assertFalse(
                    gateway.route_permission('GET', f'{path}?{query}', 'reader', self.settings)
                )
                self.assertTrue(
                    gateway.route_permission('GET', path, 'owner', self.settings, query=query)
                )

    def test_route_permission_preserves_reader_readonly_gets(self) -> None:
        allowed_for_reader = (
            ('/pulse', 'refresh=0'),
            ('/pulse', ''),
            ('/focus', 'mkt=TW&cacheOnly=1'),
            ('/breadth', ''),
            ('/yf/batch', 'syms=2330.TW&nocache=0'),
            ('/yf/batch', 'syms=2330.TW&range=5d&interval=1d'),
        )
        for path, query in allowed_for_reader:
            with self.subTest(path=path, query=query):
                self.assertTrue(
                    gateway.route_permission('GET', path, 'reader', self.settings, query=query)
                )

    def test_gateway_http_enforces_reader_query_restriction(self) -> None:
        for path in (
            '/focus?mkt=TW&refresh=1',
            '/sectors?nocache=1',
            '/pulse?action=rebuild',
        ):
            with self.subTest(role='reader', path=path):
                status, _ = self._raw_request('GET', path, token='reader-wave1-secret')
                self.assertEqual(status, 403)
        self.assertEqual(_DummyUpstreamHandler.seen, [])

        # Normal read-only GETs still work for reader (including refresh=0).
        status, _ = self._raw_request('GET', '/pulse?refresh=0', token='reader-wave1-secret')
        self.assertEqual(status, 200)
        # Owner retains refresh=1 capability.
        status, _ = self._raw_request('GET', '/focus?mkt=TW&refresh=1', token='owner-wave1-secret')
        self.assertEqual(status, 200)

    def test_logout_enforces_strict_same_origin(self) -> None:
        # Missing Origin, Origin: null, and cross-origin are all rejected with 403.
        for origin in (None, 'null', 'https://evil.example', f'http://{self.host}.evil.invalid'):
            with self.subTest(origin=origin):
                status, _ = self._raw_request(
                    'POST', '/gateway/logout', token='owner-wave1-secret', origin=origin
                )
                self.assertEqual(status, 403)

        # Valid same-origin POST clears the session cookie and redirects to login.
        status, headers = self._raw_request(
            'POST', '/gateway/logout', origin=f'http://{self.host}'
        )
        self.assertEqual(status, 303)
        self.assertEqual(headers.get('location'), '/gateway/login')
        self.assertIn('Max-Age=0', headers.get('set-cookie', ''))


if __name__ == '__main__':
    unittest.main()
