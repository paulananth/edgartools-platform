"""The feed command makes a running AutoOntology hold the rules' definitions and can put a backup back; invented data only."""
import copy
import http.server
import importlib.util
import json
import threading
from pathlib import Path

import pytest

from tests.contracts.test_autoontology_feed import INVENTORY, model

SCRIPT = Path(__file__).parents[2] / "skills/auto-ontology/scripts/catalog-feed-apply.py"
spec = importlib.util.spec_from_file_location("catalog_feed_apply", SCRIPT)
apply = importlib.util.module_from_spec(spec)
spec.loader.exec_module(apply)

TABLE, WARD = "/api/nodes/t-visit", "/api/nodes/c-visit-ward"
TERM, ATTRIBUTE = "/api/terms/term-visit", "/api/terms/term-visit/column-attributes/a-1"


class Handler(http.server.BaseHTTPRequestHandler):
    """AutoOntology v1.4.0 as probed on a throwaway stack: an edit saves its text, then indexes it. A table or column whose indexing
    fails answers 500, a term 200; an unknown node answers 200 and null."""

    def answer(self):
        site, body = self.server, json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.headers["Authorization"] != "Bearer invented-token":
            return 401, "private body"
        if self.path == "/api/model/export":
            return 200, json.dumps(site.held)
        found = site.items().get(self.path)
        if found is None:
            return 200, "null"
        found["description"] = body["description"]
        if self.path in site.broken:
            return (500, "private body") if self.path.startswith("/api/nodes/") else (200, "{}")
        site.index[self.path] = body["description"]
        return 200, "{}"

    def do_POST(self):
        status, text = self.answer()
        self.send_response(status)
        self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text.encode())

    do_PATCH = do_POST

    def log_message(self, *args):
        pass


class Server(http.server.ThreadingHTTPServer):
    held, broken, index = None, (), None

    def items(self):
        [schema] = self.held["data_layer"]["databases"][0]["schemas"]
        found = {f"/api/nodes/{each['id']}": each for table in schema["tables"] for each in (table, *table["columns"])}
        for term in self.held["semantic_layer"]["terms"]:
            found[f"/api/terms/{term['id']}"] = term
            found |= {f"/api/terms/{term['id']}/column-attributes/{each['id']}": each for each in term["columns_attributes"]}
        return found

    def text(self, path):
        return self.items()[path]["description"]


@pytest.fixture
def server():
    made = Server(("127.0.0.1", 0), Handler)
    made.held, made.index = model(), {}
    threading.Thread(target=made.serve_forever, daemon=True).start()
    yield made
    made.shutdown()
    made.server_close()


@pytest.fixture
def run(server, tmp_path):
    site = apply.Site(f"http://127.0.0.1:{server.server_port}", "invented-token")

    def once(wanted=None, held=None):
        held = held or site.export()
        return apply.write(site, wanted or apply.fed(held, INVENTORY, "silver")[0], held, tmp_path / "pending.json")
    return once


def test_a_feed_writes_tables_columns_terms_and_attributes_and_a_second_one_edits_nothing(server, run):
    assert run() == {"tables_and_columns_edited": 3, "terms_and_attributes_edited": 2, "failed_edits": 0, "pending": 0, "not_found": 0,
                     "differ_when_read_back": 0}
    assert server.text(TABLE) == server.text(TERM) == "One visit of a patient."
    assert server.text(WARD) == "Where the patient stayed." and server.text(ATTRIBUTE) == "The visit's number."
    assert server.text("/api/nodes/t-draft") == server.text("/api/terms/term-draft") == "generated"
    again = run()
    assert again["tables_and_columns_edited"] == again["terms_and_attributes_edited"] == 0


def test_a_term_whose_failed_indexing_is_hidden_is_sent_again_when_a_column_failed_beside_it(server, run):
    server.broken = {WARD, TERM}
    assert run()["pending"] == 5  # the whole run
    assert WARD not in server.index and TERM not in server.index

    server.broken = ()
    assert run()["pending"] == 0
    assert server.index[WARD] == "Where the patient stayed." and server.index[TERM] == "One visit of a patient."


def test_a_feed_stops_at_its_first_edit_when_indexing_is_down_and_the_next_run_sends_them_all(server, run):
    server.broken = set(server.items())
    with pytest.raises(apply.Refused):
        run()
    assert server.text(WARD) == server.text(TERM) == "generated"

    server.broken = ()
    assert run()["differ_when_read_back"] == 0
    assert {TABLE, WARD, TERM, ATTRIBUTE} <= set(server.index)


def test_a_restore_puts_every_description_back_and_keeps_a_term_added_since(server, run):
    run()
    added = {"id": "term-new", "name": "New", "description": "added since", "represents": [], "columns_attributes": []}
    server.held["semantic_layer"]["terms"].append(copy.deepcopy(added))

    assert run(wanted=model())["differ_when_read_back"] == 0
    assert server.text(TABLE) == server.text(TERM) == server.text(ATTRIBUTE) == "generated"
    assert server.held["semantic_layer"]["terms"][-1] == added


def test_a_column_that_went_after_the_backup_is_reported_not_counted_as_written(server, run):
    del server.held["data_layer"]["databases"][0]["schemas"][0]["tables"][0]["columns"][1]
    assert run(wanted=model())["not_found"] == 1


def test_a_model_with_no_table_left_still_takes_its_terms(server, run):
    wanted = model()
    server.held["data_layer"]["databases"][0]["schemas"][0]["tables"] = []
    wanted["semantic_layer"]["terms"][0]["description"] = "One visit of a patient."
    assert run(wanted=wanted)["terms_and_attributes_edited"] == 1 and server.text(TERM) == "One visit of a patient."


def test_a_column_that_goes_during_the_run_is_a_failed_edit(server, run):
    held = model()
    del server.held["data_layer"]["databases"][0]["schemas"][0]["tables"][0]["columns"][1]
    done = run(held=held)
    assert done["failed_edits"] == 1 and done["differ_when_read_back"] == 1


def test_a_refusal_names_the_route_and_status_and_never_the_answer_or_the_token(server):
    with pytest.raises(apply.Refused) as refused:
        apply.Site(f"http://127.0.0.1:{server.server_port}", "wrong-token").export()
    assert str(refused.value) == "POST /api/model: HTTP 401"


def test_a_private_file_is_readable_by_its_owner_only_even_over_an_open_one(tmp_path):
    path = tmp_path / "token"
    path.write_text("old")
    path.chmod(0o644)
    apply.private(path, "invented")
    assert path.stat().st_mode & 0o777 == 0o600 and path.read_text() == "invented"
