"""Local desktop launcher for the TabFlow-Suspend web workspace."""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import urlopen

from web_demo.backend.sessions import CommandLimit, SessionCapacity, SessionMissing, SessionStore

DEFAULT_PORT = 8765
MAX_BODY = 64 * 1024


def _web_dir(explicit: Path | None = None) -> Path:
    candidates: list[Path] = []
    if explicit is not None:
        candidates.append(explicit)
    configured = os.environ.get("TABFLOW_WEB_DIR")
    if configured:
        candidates.append(Path(configured))
    root = Path(__file__).resolve().parent.parent
    candidates.extend((root / "web", root / "web_demo" / "frontend" / "out"))
    for candidate in candidates:
        if (candidate / "index.html").is_file():
            return candidate.resolve()
    raise FileNotFoundError("TabFlow web assets are missing; expected web_demo/frontend/out or the installed web directory")


def _probe(port: int) -> bool:
    try:
        with urlopen(f"http://127.0.0.1:{port}/api/health", timeout=0.5) as response:
            if response.status != HTTPStatus.OK:
                return False
            data = json.loads(response.read())
            return isinstance(data, dict) and data.get("service") == "tabflow-suspend"
    except Exception:
        return False


def _open_browser_when_ready(url: str) -> None:
    for _ in range(100):
        if _probe(int(url.rsplit(":", 1)[1].rstrip("/"))):
            webbrowser.open(url)
            return
        time.sleep(0.1)


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: _Server

    def log_message(self, _format: str, *args: object) -> None:
        return

    def _send(self, status: int, body: bytes, content_type: str, *, head: bool = False, cache: str = "no-store") -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def _send_json(self, status: int, payload: object) -> None:
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self._send(status, body, "application/json")

    def _send_error(self, status: int, detail: str) -> None:
        self._send_json(status, {"detail": detail})

    def _read_json(self) -> object | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if length < 0 or length > MAX_BODY:
            return None
        try:
            return json.loads(self.rfile.read(length))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None

    def _serve_static(self, path: str, *, head: bool = False) -> None:
        relative = unquote(path).lstrip("/")
        if not relative:
            relative = "index.html"
        root = self.server.web_dir
        target = (root / relative).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            self._send(HTTPStatus.NOT_FOUND, b"Not found", "text/plain; charset=utf-8", head=head)
            return
        if target.is_dir():
            target = target / "index.html"
        if not target.is_file():
            fallback = root / "404.html"
            if fallback.is_file():
                self._send(HTTPStatus.NOT_FOUND, fallback.read_bytes(), "text/html; charset=utf-8", head=head)
            else:
                self._send(HTTPStatus.NOT_FOUND, b"Not found", "text/plain; charset=utf-8", head=head)
            return
        content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if target.suffix in {".html", ".css", ".js", ".mjs", ".txt", ".json"} and "charset=" not in content_type:
            content_type = f"{content_type}; charset=utf-8"
        cache = "public, max-age=31536000, immutable" if relative.startswith("_next/static/") else "no-cache"
        self._send(HTTPStatus.OK, target.read_bytes(), content_type, head=head, cache=cache)

    def do_HEAD(self) -> None:
        path = urlsplit(self.path).path
        if path.startswith("/api/"):
            self._send(HTTPStatus.METHOD_NOT_ALLOWED, b"", "application/json", head=True)
            return
        self._serve_static(path, head=True)

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/api/health":
            self._send_json(HTTPStatus.OK, {"service": "tabflow-suspend", "status": "ok"})
            return
        parts = [unquote(part) for part in path.split("/") if part]
        if len(parts) == 4 and parts[:2] == ["api", "sessions"] and parts[3] == "state":
            try:
                with self.server.store.lease(parts[2]) as session:
                    self._send_json(HTTPStatus.OK, session.snapshot())
            except SessionMissing:
                self._send_error(HTTPStatus.NOT_FOUND, "Session not found or expired")
            return
        if path.startswith("/api/"):
            self._send_error(HTTPStatus.NOT_FOUND, "Not found")
            return
        self._serve_static(path)

    def do_POST(self) -> None:
        path = urlsplit(self.path).path
        if path == "/api/sessions":
            self._read_json()
            try:
                session_id, session = self.server.store.create()
            except SessionCapacity:
                self._send_error(HTTPStatus.SERVICE_UNAVAILABLE, "Session capacity reached")
                return
            self._send_json(HTTPStatus.CREATED, {"session_id": session_id, "state": session.snapshot()})
            return
        parts = [unquote(part) for part in path.split("/") if part]
        if len(parts) == 4 and parts[:2] == ["api", "sessions"] and parts[3] == "commands":
            body = self._read_json()
            command = body.get("command") if isinstance(body, dict) and set(body) == {"command"} else None
            if (
                not isinstance(command, str)
                or not 1 <= len(command) <= 4096
                or not command.strip()
                or "\n" in command
                or "\r" in command
            ):
                self._send_error(HTTPStatus.UNPROCESSABLE_ENTITY, "Send one non-empty command line of at most 4096 characters.")
                return
            try:
                with self.server.store.lease(parts[2], for_command=True) as session:
                    if session.ended:
                        self._send_error(HTTPStatus.CONFLICT, "Session has ended")
                        return
                    output = session.execute(command)
                    self._send_json(HTTPStatus.OK, {"output": output, "state": session.snapshot()})
            except SessionMissing:
                self._send_error(HTTPStatus.NOT_FOUND, "Session not found or expired")
            except CommandLimit:
                self._send_error(HTTPStatus.TOO_MANY_REQUESTS, "Session command limit reached")
            except Exception:
                self._send_error(HTTPStatus.INTERNAL_SERVER_ERROR, "An internal server error occurred.")
            return
        self._send_error(HTTPStatus.NOT_FOUND, "Not found")


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: tuple[str, int], store: SessionStore, web_dir: Path) -> None:
        self.store = store
        self.web_dir = web_dir
        super().__init__(address, _Handler)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Open the TabFlow-Suspend workspace in the default browser.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--web-dir", type=Path)
    args = parser.parse_args(argv)

    if not args.no_browser and _probe(args.port):
        webbrowser.open(f"http://127.0.0.1:{args.port}/")
        return 0

    web_dir = _web_dir(args.web_dir)
    store = SessionStore(30 * 60, 100, time.monotonic, max_commands=1000)
    try:
        server = _Server(("127.0.0.1", args.port), store, web_dir)
    except OSError:
        if args.port != DEFAULT_PORT:
            raise
        server = _Server(("127.0.0.1", 0), store, web_dir)
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    if not args.no_browser:
        threading.Thread(target=_open_browser_when_ready, args=(url,), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
