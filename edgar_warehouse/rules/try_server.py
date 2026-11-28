"""Serve a local interactive Rules Try page for one family."""

from __future__ import annotations

import json
import secrets
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

_MAX_REQUEST_BYTES = 1_048_576


class _RulesTryServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, family: str, directory: Path | None, port: int):
        self.family = family
        self.directory = directory
        self.action_token = secrets.token_urlsafe(32)
        super().__init__(("127.0.0.1", port), _RulesTryHandler)


class _RulesTryHandler(BaseHTTPRequestHandler):
    server: _RulesTryServer

    def do_GET(self):
        from .try_page import MissingFamily, present

        if not self._same_host():
            self._send_json(403, {"refused": "This page is only available on its local address."})
            return
        if self.path != "/":
            self._send_json(404, {"refused": "Page not found."})
            return
        try:
            page = present(
                self.server.family,
                self.server.directory,
                action_token=self.server.action_token,
            )
        except MissingFamily as error:
            self._send_json(404, {"refused": str(error)})
            return
        body = page.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
            "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        from .try_page import BUTTONS, press

        if self.path != "/action":
            self._send_json(404, {"refused": "Action not found."})
            return
        host = self._expected_host()
        if host is None or self.headers.get("Origin") != f"http://{host}":
            self._send_json(403, {"refused": "The action must come from this Rules Try page."})
            return
        if self.headers.get("X-Rules-Try-Token") != self.server.action_token:
            self._send_json(403, {"refused": "The Rules Try page expired. Reload it and try again."})
            return
        if self.headers.get_content_type() != "application/json":
            self._send_json(415, {"refused": "Send the action as JSON."})
            return
        raw_length = self.headers.get("Content-Length", "")
        try:
            length = int(raw_length)
        except ValueError:
            self._send_json(400, {"refused": "The action has no valid content length."})
            return
        if not 0 < length <= _MAX_REQUEST_BYTES:
            self._send_json(413, {"refused": "The action is empty or too large."})
            return
        try:
            payload = json.loads(self.rfile.read(length))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"refused": "The action is not valid JSON."})
            return
        if not isinstance(payload, dict):
            self._send_json(400, {"refused": "The action must be one JSON object."})
            return
        button = payload.get("button")
        rule = payload.get("rule", "")
        inputs = payload.get("inputs", {})
        expected = payload.get("expected")
        path = payload.get("path")
        if (button not in BUTTONS or not isinstance(rule, str)
                or not isinstance(inputs, dict)
                or any(not isinstance(key, str) or not isinstance(value, str)
                       for key, value in inputs.items())
                or (path is not None and not isinstance(path, str))):
            self._send_json(400, {"refused": "The action fields are invalid."})
            return
        try:
            result = press(
                button,
                self.server.family,
                rule=rule,
                inputs=inputs,
                expected=expected,
                path=Path(path) if path else None,
                directory=self.server.directory,
            )
            self._send_json(200, result)
        except Exception:
            self._send_json(500, {"refused": "The action could not be completed. Check the inputs and retry."})

    def _expected_host(self):
        expected = f"127.0.0.1:{self.server.server_port}"
        return expected if self.headers.get("Host") == expected else None

    def _same_host(self):
        return self._expected_host() is not None

    def _send_json(self, status: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


def create_server(family: str, directory: Path | None = None, port: int = 0) -> _RulesTryServer:
    """Create a loopback-only server; port zero selects an available port."""
    from .try_page import present

    present(family, directory)
    if not isinstance(port, int) or not 0 <= port <= 65535:
        raise ValueError("The Rules Try port must be between 0 and 65535.")
    return _RulesTryServer(family, directory, port)


def serve(family: str, directory: Path | None = None, port: int = 0) -> None:
    """Open and serve one local Rules Try page until interrupted."""
    server = create_server(family, directory, port)
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"Rules Try is available at {url}. Press Ctrl+C to stop.", flush=True)
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
