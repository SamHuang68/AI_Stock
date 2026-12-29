#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WaveDeck stdlib HTTP server — bind 127.0.0.1:18433 by default."""
from __future__ import annotations

import hmac
import json
import mimetypes
import os
import socket
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
# Avoid shadowing: `python server/server.py` puts this directory on sys.path[0],
# so `import server` would load this file instead of the package.
_SCRIPT_DIR = str(Path(__file__).resolve().parent)
sys.path = [str(ROOT)] + [p for p in sys.path if p not in ("", ".", _SCRIPT_DIR)]

from server import data_paths  # noqa: E402
from server.程序單例 import acquire as acquire_instance  # noqa: E402

# 延後至服務啟動（main）才取得單例鎖，讓常數／Handler 匯入不鎖定資料目錄且不洩漏檔案控制代碼。
_INSTANCE_LOCK: Any = None


def _acquire_instance_lock() -> Any:
    """Acquire the process singleton lock once when starting the HTTP server."""
    global _INSTANCE_LOCK
    if _INSTANCE_LOCK is None:
        _INSTANCE_LOCK = acquire_instance(data_paths.data_root(code_root=ROOT))
    return _INSTANCE_LOCK


def _release_instance_lock() -> None:
    """Close the process singleton lock handle if currently held."""
    global _INSTANCE_LOCK
    handle = _INSTANCE_LOCK
    _INSTANCE_LOCK = None
    if handle is not None and not getattr(handle, "closed", True):
        handle.close()

from server import audit  # noqa: E402
from server.engine import (  # noqa: E402
    apply_st_bridge,
    get_runtime_config,
    handle_signal,
    set_broker,
    set_decision_provider,
    set_exec_mode,
    sync_broker_positions,
    activate_strategy,
    set_strategy_mode,
    set_no_overnight,
    set_kill_switch,
    panic,
    system_control,
    sync_budget_costs,
)
from server import 策略契約 as strategy_contract  # noqa: E402
from server import request_guard  # noqa: E402
from server.st_link import ST_URL  # noqa: E402
from server.config import load_config  # noqa: E402
from server.state import RUNTIME, now_iso  # noqa: E402
from server.版本身分 import read_release_identity  # noqa: E402

RELEASE_IDENTITY = read_release_identity(ROOT)

HOST = os.environ.get("WAVEDECK_HOST", "127.0.0.1")
PRIVATE_WEB_PORTS = frozenset({18434, 18435})


def _configured_port(value: str) -> int:
    port = int(value)
    if not 1 <= port <= 65535:
        raise ValueError(f"WaveDeck 埠超出有效範圍：{port}")
    if port in PRIVATE_WEB_PORTS:
        raise ValueError(f"WaveDeck 不可使用 Private Web 保留埠 {port}")
    return port


PORT = _configured_port(os.environ.get("WAVEDECK_PORT", "18433"))
SECRET = os.environ.get("WAVEDECK_SECRET", "")
# Stock Terminal 畫面（瀏覽器）跨來源呼叫 WaveDeck 的來源；其他網頁一律不是合法來源。
ST_ORIGINS = request_guard.st_origins(ST_URL)
# Windows 常把某些埠段列為 excluded（WinError 10013），預設失敗時改試這些埠
PORT_FALLBACKS = [
    PORT,
    18765,
    28765,
    38433,
    8765,
]
PORT_FILE = data_paths.data_path("wavedeck.port", code_root=ROOT)


def _boot_sync_config() -> None:
    """Align runtime mode/provider lights with local config on start."""
    try:
        cfg = load_config()
        kind = ((cfg.get("broker") or {}).get("kind") or "paper")
        RUNTIME.patch(
            mode=str(cfg.get("mode") or "paper"),
            costs={"provider": str(cfg.get("provider") or "heuristic")},
            account={"broker_api": kind},
        )
        sync_budget_costs()  # 重啟前已預留、卻還沒寫進 costs 的付費請求，要在畫面與 ST 回報看得到
    except Exception as exc:
        sys.stderr.write(f"[wavedeck] boot config sync skipped: {exc}\n")


def _send_cors(handler: BaseHTTPRequestHandler) -> None:
    """只對已知的 Stock Terminal 畫面來源回 CORS；永不使用萬用字元。"""
    origin = request_guard.cors_origin((handler.headers.get("Origin") or "").strip().lower(), ST_ORIGINS)
    if origin:
        handler.send_header("Access-Control-Allow-Origin", origin)
        handler.send_header("Vary", "Origin")


def _json(handler: BaseHTTPRequestHandler, code: int, obj: Any) -> None:
    raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    handler.send_response(code)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(raw)))
    handler.send_header("Cache-Control", "no-store")
    _send_cors(handler)
    handler.end_headers()
    handler.wfile.write(raw)


class _UnreadBody(ValueError):
    """長度超過上限或無效、本體未讀取；回應後須丟棄殘留本體再關閉（見 _discard_after_response）。"""


def _read_json(handler: BaseHTTPRequestHandler) -> dict[str, Any]:
    try:
        n = int(handler.headers.get("Content-Length") or 0)
    except ValueError as exc:
        raise _UnreadBody(str(exc)) from None
    if n <= 0:
        return {}
    if n > 262144:
        raise _UnreadBody("JSON 請求超過 256 KiB 上限")
    try:
        return json.loads(handler.rfile.read(n).decode("utf-8"))
    except (ValueError, UnicodeError):
        raise ValueError("無法解析 JSON 請求") from None


def _drain_request_body(handler: BaseHTTPRequestHandler, limit: int = 262144) -> None:
    """被拒絕的請求仍要先讀完本體再回應。

    伺服器在本體尚未讀完時回應並關閉連線，Windows 會對仍有未讀資料的連線送出 RST，
    客戶端可能還沒讀到 403 就收到 WinError 10053／10054。只讀到與 _read_json 相同的上限，
    並設短逾時，避免惡意請求拖住處理緒；超過上限的請求不讀取，直接關閉連線。
    """
    try:
        length = int(handler.headers.get("Content-Length") or 0)
    except ValueError:
        length = 0
    if length <= 0:
        return
    if length > limit:
        handler.close_connection = True
        handler._linger_close = True  # 超量本體不在回應前讀取，回應後再丟棄
        return
    previous = handler.connection.gettimeout()
    handler.connection.settimeout(2.0)
    try:
        remaining = length
        while remaining > 0:
            chunk = handler.rfile.read(min(remaining, 65536))
            if not chunk:
                break
            remaining -= len(chunk)
    except OSError:
        handler.close_connection = True
    finally:
        try:
            handler.connection.settimeout(previous)
        except OSError:
            pass


def _discard_after_response(handler: BaseHTTPRequestHandler, limit: int = 1048576, timeout: float = 1.0) -> None:
    """回應送出後、關閉連線前，丟棄客戶端仍在送的本體（lingering close）。

    超量或長度無效的請求不在回應前讀取本體，以免被大本體拖住；但直接關閉時，Windows 會對仍有未讀資料的
    連線送出 RST，客戶端可能還沒讀到回應就收到 WinError 10053／10054。先關閉寫入端，讓客戶端讀到完整回應，
    再於期限內丟棄最多 limit 位元組；讀到 EOF、逾時或達上限即停止，之後照常關閉。
    """
    try:
        handler.wfile.flush()
        handler.connection.shutdown(socket.SHUT_WR)
    except OSError:
        return
    deadline = time.monotonic() + timeout
    discarded = 0
    try:
        while discarded < limit:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            handler.connection.settimeout(remaining)
            chunk = handler.connection.recv(65536)
            if not chunk:
                break
            discarded += len(chunk)
    except OSError:
        pass


def _check_secret(handler: BaseHTTPRequestHandler) -> bool:
    if not SECRET:
        return True
    got = handler.headers.get("X-WaveDeck-Secret") or ""
    return hmac.compare_digest(got.encode("utf-8"), SECRET.encode("utf-8"))


class Handler(BaseHTTPRequestHandler):
    server_version = "WaveDeck/" + (ROOT / "VERSION").read_text(encoding="utf-8").strip()

    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stderr.write("[wavedeck] " + (fmt % args) + "\n")

    def finish(self) -> None:
        if getattr(self, "_linger_close", False):
            _discard_after_response(self)
        super().finish()

    def _guard(self, method: str) -> bool:
        """Host 白名單與 Origin 判定；回 True 代表已拒絕並回應 403。"""
        path = urlparse(self.path).path.rstrip("/") or "/"
        origin = request_guard.request_origin(
            self.headers.get("Origin"), self.headers.get("Referer"), method=method)
        ok, reason = request_guard.check_request(
            method=method, path=path, host=self.headers.get("Host"), origin=origin,
            sec_fetch_site=self.headers.get("Sec-Fetch-Site"), server_port=self.server.server_port,
            st_allowed=ST_ORIGINS, allowed_hosts=request_guard.extra_hosts())
        if ok:
            return False
        if method == "POST":
            _drain_request_body(self)
        _json(self, 403, {"ok": False, "error": reason})
        return True

    def do_OPTIONS(self) -> None:  # noqa: N802
        if self._guard("OPTIONS"):
            return
        self.send_response(204)
        _send_cors(self)
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type,X-WaveDeck-Secret")
        self.send_header("Access-Control-Max-Age", "600")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        if self._guard("GET"):
            return
        u = urlparse(self.path)
        path = u.path.rstrip("/") or "/"

        if path == "/health":
            snap = RUNTIME.snapshot()
            return _json(
                self,
                200,
                {
                    "ok": True,
                    "service": "WaveDeck",
                    "baseDir": str(ROOT),
                    "pythonExe": sys.executable,
                    "pid": os.getpid(),
                    "port": self.server.server_port,
                    "version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(),
                    **RELEASE_IDENTITY,
                    "ts": now_iso(),
                    "fsm": snap.get("fsm"),
                    "mode": snap.get("mode"),
                    "provider": (snap.get("costs") or {}).get("provider"),
                    "st_link": snap.get("st_link") or {},
                    "fail_safe": bool((snap.get("st_overlay") or {}).get("fail_safe")),
                },
            )
        if path == "/api/st_link":
            snap = RUNTIME.snapshot()
            return _json(
                self,
                200,
                {
                    "ok": True,
                    "st_link": snap.get("st_link") or {},
                    "fail_safe": bool((snap.get("st_overlay") or {}).get("fail_safe")),
                    "style": snap.get("style"),
                },
            )
        if path == "/api/llm_busy":
            try:
                from pathlib import Path as _P

                _root = _P(__file__).resolve().parents[2]
                if str(_root / "server") not in sys.path:
                    sys.path.insert(0, str(_root / "server"))
                import llm_gate as lg  # type: ignore

                return _json(self, 200, lg.status())
            except Exception as exc:
                return _json(self, 200, {"ok": True, "held": False, "error": str(exc)})
        if path == "/api/state":
            return _json(self, 200, {"ok": True, "state": RUNTIME.snapshot()})
        if path == "/api/config":
            return _json(self, 200, get_runtime_config())
        if path == "/api/audit":
            q = parse_qs(u.query)
            lim = int((q.get("limit") or ["40"])[0])
            return _json(self, 200, {"ok": True, "items": audit.recent(lim)})

        if path == "/api/exec_md" or path == "/api/exec_md/latest":
            from . import exec_md

            q = parse_qs(u.query)
            if path.endswith("/latest") or (q.get("latest") or ["0"])[0] in ("1", "true"):
                latest = exec_md.read_latest()
                if not latest:
                    return _json(self, 404, {"ok": False, "error": "no exec_md yet — 先跑模擬 TV／決策"})
                return _json(self, 200, latest)
            lim = int((q.get("limit") or ["20"])[0])
            return _json(self, 200, {"ok": True, "items": exec_md.list_recent(lim)})

        if path.startswith("/api/exec_md/"):
            from . import exec_md

            name = path.split("/api/exec_md/", 1)[-1]
            one = exec_md.read_file(name)
            if not one:
                return _json(self, 404, {"ok": False, "error": "not found"})
            return _json(self, 200, one)

        # static
        rel = "index.html" if path == "/" else path.lstrip("/")
        fp = (WEB / rel).resolve()
        if not str(fp).startswith(str(WEB.resolve())) or not fp.is_file():
            return _json(self, 404, {"ok": False, "error": "not found"})
        data = fp.read_bytes()
        ctype = mimetypes.guess_type(str(fp))[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:  # noqa: N802
        if self._guard("POST"):
            return
        u = urlparse(self.path)
        path = u.path.rstrip("/") or "/"
        if not _check_secret(self) and path.startswith("/webhook"):
            _drain_request_body(self)  # 與防護拒絕相同：回應前先讀完本體，避免連線被重設
            return _json(self, 401, {"ok": False, "error": "bad secret"})

        try:
            body = _read_json(self)
        except _UnreadBody as exc:
            self.close_connection = True
            self._linger_close = True
            return _json(self, 400, {"ok": False, "error": str(exc)})
        except ValueError as exc:
            return _json(self, 400, {"ok": False, "error": str(exc)})

        if path in ("/api/strategy/register", "/api/strategy/activate", "/api/strategy/mode", "/api/no_overnight"):
            if not isinstance(body, dict):
                return _json(self, 400, {"ok": False, "error": "設定內容須為 JSON 物件"})
            try:
                if path == "/api/strategy/register":
                    return _json(self, 200, {"ok": True, "manifest": strategy_contract.register(body.get("manifest"))})
                if path == "/api/strategy/activate":
                    return _json(self, 200, activate_strategy(body))
                if path == "/api/strategy/mode":
                    return _json(self, 200, set_strategy_mode(str(body.get("mode") or "")))
                return _json(self, 200, set_no_overnight(body))
            except (ValueError, TypeError) as exc:
                return _json(self, 400, {"ok": False, "error": str(exc)})

        if path in ("/webhook", "/webhook/tradingview"):
            return _json(self, 200, handle_signal(body))

        if path == "/bridge/st":
            try:
                return _json(self, 200, {"ok": True, "state": apply_st_bridge(body)})
            except ValueError as exc:
                return _json(self, 400, {"ok": False, "error": str(exc)})

        if path == "/api/signal":
            return _json(self, 200, handle_signal(body))

        if path == "/api/style":
            try:
                style = int(body.get("style", 50))
            except Exception:
                style = 50
            style = max(1, min(99, style))
            # Fail-safe sticky: never raise aggressiveness above cap while degraded
            try:
                from server.st_link import FAIL_SAFE_STYLE, fail_safe_active

                if fail_safe_active() and style > FAIL_SAFE_STYLE:
                    style = FAIL_SAFE_STYLE
            except Exception:
                pass
            return _json(self, 200, {"ok": True, "state": RUNTIME.patch(style=style)})

        if path == "/api/provider":
            try:
                return _json(self, 200, set_decision_provider(str(body.get("provider") or "heuristic")))
            except ValueError as exc:
                return _json(self, 400, {"ok": False, "error": str(exc)})

        if path == "/api/mode":
            try:
                return _json(self, 200, set_exec_mode(str(body.get("mode") or "paper")))
            except ValueError as exc:
                return _json(self, 400, {"ok": False, "error": str(exc)})

        if path == "/api/broker":
            try:
                return _json(self, 200, set_broker(str(body.get("kind") or body.get("broker") or "paper")))
            except ValueError as exc:
                return _json(self, 400, {"ok": False, "error": str(exc)})

        if path == "/api/sync_txt":
            return _json(self, 200, sync_broker_positions())

        if path == "/api/kill":
            on = bool(body.get("on"))
            snap = set_kill_switch(on)
            try:
                from server.st_push import push_async

                push_async(snap, reason="kill", force=True)
            except Exception:
                pass
            return _json(self, 200, {"ok": True, "state": snap, "mode": "pause_new"})

        if path == "/api/panic":
            return _json(self, 200, panic())

        if path == "/api/control":
            try:
                return _json(self, 200, system_control(str(body.get("cmd") or "")))
            except ValueError as exc:
                return _json(self, 400, {"ok": False, "error": str(exc)})

        if path == "/api/demo_tick":
            return _json(
                self,
                200,
                handle_signal(
                    {
                        "source": "demo",
                        "event": "TIMED_MARKET_REVIEW",
                        "symbol": RUNTIME.snapshot().get("symbol") or "TXF",
                    }
                ),
            )

        return _json(self, 404, {"ok": False, "error": "not found"})


def _candidate_ports() -> list[int]:
    seen: set[int] = set()
    out: list[int] = []
    for p in PORT_FALLBACKS:
        try:
            n = int(p)
        except Exception:
            continue
        if n <= 0 or n > 65535 or n in seen or n in PRIVATE_WEB_PORTS:
            continue
        seen.add(n)
        out.append(n)
    return out


def _bind_server() -> tuple[ThreadingHTTPServer, int]:
    """Bind loopback; on Windows PermissionError(10013) try next ports."""
    errors: list[str] = []
    for port in _candidate_ports():
        try:
            httpd = ThreadingHTTPServer((HOST, port), Handler)
            return httpd, port
        except OSError as exc:
            # WinError 10013 = excluded/forbidden; 10048 = in use
            errors.append(f"{HOST}:{port} → {exc}")
            continue
    msg = "無法綁定任何埠。嘗試過：\n  - " + "\n  - ".join(errors)
    msg += (
        "\n\nWindows 若出現 WinError 10013：該埠可能在 excluded port range。\n"
        "可改埠：set WAVEDECK_PORT=28765\n"
        "或查看：netsh interface ipv4 show excludedportrange protocol=tcp"
    )
    raise OSError(msg)


def _write_port_file(port: int) -> None:
    try:
        PORT_FILE.parent.mkdir(parents=True, exist_ok=True)
        PORT_FILE.write_text(str(port), encoding="utf-8")
    except Exception as exc:
        sys.stderr.write(f"[wavedeck] port file skip: {exc}\n")


def main() -> None:
    """Acquire the instance lock, boot WaveDeck HTTP server, and clean up on exit."""
    _acquire_instance_lock()
    httpd: ThreadingHTTPServer | None = None
    try:
        _boot_sync_config()
        httpd, port = _bind_server()
        _write_port_file(port)
        try:
            RUNTIME.patch(transport={"domain": f"{HOST}:{port}", "webhook": "ready"})
        except Exception as exc:
            sys.stderr.write(f"[wavedeck] transport patch skip: {exc}\n")
        try:
            from server.st_link import start as start_st_link

            start_st_link()
        except Exception as exc:
            sys.stderr.write(f"[wavedeck] st_link heartbeat skip: {exc}\n")
        try:
            from server.review_loop import start as start_review_loop

            start_review_loop()
        except Exception as exc:
            sys.stderr.write(f"[wavedeck] review_loop skip: {exc}\n")
        if port != PORT:
            print(f"[wavedeck] 預設埠 {PORT} 不可用，已改用 {port}")
        print("=" * 52)
        print(f" WaveDeck · 浪潮執行台  http://{HOST}:{port}/")
        print(f" Health                 http://{HOST}:{port}/health")
        print(f" Stock Terminal bridge  POST /bridge/st")
        print(f" ST heartbeat           every {os.environ.get('WD_ST_HEARTBEAT_SEC', '5')}s → pull@{os.environ.get('WD_ST_OVERLAY_PULL_SEC', '45')}s / fail-safe@{os.environ.get('WD_ST_OVERLAY_STALE_SEC', '90')}s")
        print(f" Daily DD lock          {float(os.environ.get('WD_MAX_DAILY_DD', '0.05'))*100:.0f}% (pause new)")
        print(f" Review loop            in-pos {os.environ.get('WD_REVIEW_INPOS_SEC', '90')}s / idle {os.environ.get('WD_REVIEW_IDLE_SEC', '180')}s")
        print("=" * 52)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n[wavedeck] bye")
        finally:
            try:
                from server.review_loop import stop as stop_review_loop

                stop_review_loop()
            except Exception as exc:
                sys.stderr.write(f"[wavedeck] review_loop stop skip: {exc}\n")
            try:
                from server.st_link import stop as stop_st_link

                stop_st_link()
            except Exception as exc:
                sys.stderr.write(f"[wavedeck] st_link stop skip: {exc}\n")
            httpd.server_close()
    finally:
        _release_instance_lock()


if __name__ == "__main__":
    main()
