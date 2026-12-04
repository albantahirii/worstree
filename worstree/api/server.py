"""JSON-over-HTTP server on the standard library (SYS-5).

ThreadingHTTPServer handles each request in its own thread; the engine's
readers–writer lock makes those threads safe to run against one shared Trie.
"""
from __future__ import annotations

import json
import mimetypes
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qsl, unquote, urlsplit

from ..config import PROJECT_ROOT
from ..engine import WorstreeEngine
from ..io.loader import DictionaryError
from ..validation import ValidationError
from .routes import Request, Route, build_routes

STATIC_DIR = PROJECT_ROOT / "frontend" / "dist"
MAX_BODY_BYTES = 16 * 1024


class ApiHandler(BaseHTTPRequestHandler):
    server_version = "Worstree/1.0"
    routes: List[Route] = []

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_DELETE(self) -> None:
        self._dispatch("DELETE")

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 (stdlib signature)
        pass  # request timings are recorded in the query log instead

    def _dispatch(self, method: str) -> None:
        url = urlsplit(self.path)
        if not url.path.startswith("/api/"):
            if method == "GET":
                self._serve_static(url.path)
            else:
                self._error(HTTPStatus.METHOD_NOT_ALLOWED, "method not allowed")
            return
        allowed = []
        for route_method, pattern, handler in self.routes:
            match = pattern.match(url.path)
            if not match:
                continue
            if route_method != method:
                allowed.append(route_method)
                continue
            try:
                request = Request(dict(parse_qsl(url.query)), self._read_body(),
                                  {k: unquote(v) for k, v in match.groupdict().items()})
                status, payload = handler(request)
            except (ValidationError, DictionaryError) as exc:
                self._error(HTTPStatus.BAD_REQUEST, str(exc))
            except LookupError as exc:
                self._error(HTTPStatus.NOT_FOUND, str(exc.args[0]) if exc.args else "not found")
            except Exception as exc:  # last-resort boundary: report, never leak a traceback
                print(f"internal error on {method} {url.path}: {exc!r}", file=sys.stderr)
                self._error(HTTPStatus.INTERNAL_SERVER_ERROR, "internal server error")
            else:
                self._send_json(status, payload)
            return
        if allowed:
            self._error(HTTPStatus.METHOD_NOT_ALLOWED, "method not allowed", {"Allow": ", ".join(allowed)})
        else:
            self._error(HTTPStatus.NOT_FOUND, f"no route for {url.path}")

    def _read_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        if length > MAX_BODY_BYTES:
            raise ValidationError("request body too large")
        try:
            body = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise ValidationError("body must be valid JSON") from None
        if not isinstance(body, dict):
            raise ValidationError("body must be a JSON object")
        return body

    def _send_json(self, status: int, payload: Any, headers: Optional[Dict[str, str]] = None) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def _error(self, status: HTTPStatus, message: str, headers: Optional[Dict[str, str]] = None) -> None:
        self._send_json(status, {"error": message, "status": int(status)}, headers)

    def _serve_static(self, path: str) -> None:
        """Serve the built React app; unknown paths fall back to index.html (SPA routing)."""
        root = STATIC_DIR.resolve()
        target = (root / unquote(path).lstrip("/")).resolve()
        if root not in target.parents or not target.is_file():  # also blocks ../ traversal
            target = root / "index.html"
        if not target.is_file():
            self._error(HTTPStatus.NOT_FOUND, "frontend not built — run `npm run build` in frontend/")
            return
        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mimetypes.guess_type(target.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def make_server(engine: WorstreeEngine, host: str, port: int) -> ThreadingHTTPServer:
    handler = type("BoundApiHandler", (ApiHandler,), {"routes": build_routes(engine)})
    server = ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    return server


def start_background(engine: WorstreeEngine, host: str, port: int) -> ThreadingHTTPServer:
    """Start a server on a daemon thread (tests and the HTTP benchmark); port 0 picks a free port."""
    server = make_server(engine, host, port)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def serve(engine: WorstreeEngine, host: str, port: int) -> None:
    server = make_server(engine, host, port)
    print(f"Worstree API on http://{host}:{port}/api — UI on http://{host}:{port}/ (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
