"""The MCP server's check says what would stop an agent from signing in; stand-in servers only."""
import http.server
import importlib.util
import json
import threading
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[2] / "skills/auto-ontology/scripts/mcp-server.py"
spec = importlib.util.spec_from_file_location("mcp_server", SCRIPT)
mcp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mcp)


class Handler(http.server.BaseHTTPRequestHandler):
    """Answers as the MCP server and the web application of v1.4.0 did when probed: 401 to the unsigned, JSON for both sign-in pages."""

    def do_GET(self):
        status, text = self.server.pages.get(self.path, (404, ""))
        self.send_response(status)
        self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text.encode())

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.do_GET()

    def log_message(self, *args):
        pass


@pytest.fixture
def site():
    """One stand-in plays both the MCP server and AutoOntology: (its address, its pages)."""
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    address = f"http://127.0.0.1:{server.server_port}"
    server.pages = {"/.well-known/oauth-protected-resource/mcp": (200, json.dumps({"resource": f"{address}/mcp"})),
                    "/mcp": (401, ""),
                    "/.well-known/oauth-authorization-server": (200, json.dumps({"authorization_endpoint": f"{address}/authorize"}))}
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield address, server.pages
    server.shutdown()
    server.server_close()


def test_a_server_an_agent_can_sign_in_at_has_no_fault(site):
    assert mcp.faults(site[0], site[0]) == []


@pytest.mark.parametrize("path, page, fault", [
    ("/.well-known/oauth-protected-resource/mcp", (200, '{"resource": "http://elsewhere.invalid/mcp"}'), "advertises another address"),
    ("/mcp", (200, "{}"), "does not ask for a sign-in"),
    ("/.well-known/oauth-authorization-server", (200, "<html>the login page</html>"), "offers no sign-in"),
    ("/.well-known/oauth-protected-resource/mcp", (500, ""), "does not answer"),
])
def test_each_thing_that_stops_a_sign_in_is_the_one_named(site, path, page, fault):
    address, pages = site
    pages[path] = page
    [found] = mcp.faults(address, address)
    assert fault in found


def test_nothing_listening_is_named_not_raised():
    [found] = mcp.faults("http://127.0.0.1:1", "http://127.0.0.1:1")
    assert "does not answer" in found
