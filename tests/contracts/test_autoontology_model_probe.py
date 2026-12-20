"""The sync's embedding probe reaches a model served on this machine, whose address is written as the containers see it."""
import importlib.util
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[2] / "skills/auto-ontology/scripts/catalog-readers.py"


class Model(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"data": [{"embedding": [0.5]}]}).encode())

    def log_message(self, *_):
        pass


spec = importlib.util.spec_from_file_location("catalog_readers", SCRIPT)
readers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(readers)


@pytest.mark.parametrize("url", ["https://host.docker.internal.example.com/v1", "https://hosted.invalid/to/://host.docker.internal/v1"])
def test_another_address_that_holds_the_containers_name_is_left_alone(url):
    assert readers.on_this_machine(url) == url


def test_a_model_on_this_machine_is_probed_at_this_machines_own_address(tmp_path, capsys):
    server = HTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = tmp_path / "app.env"
    env.write_text("DEFAULT_MODELS_API_KEY=invented\nEMBED_API_KEY=local-invented\nEMBED_MODEL=invented\n"
                   f"EMBED_ENDPOINT=http://host.docker.internal:{server.server_port}/v1\n")
    env.chmod(0o600)
    try:
        readers.prepare_models(env)
    finally:
        server.shutdown()
    assert json.loads(capsys.readouterr().out)["embedding_probe"] == "confirmed"
