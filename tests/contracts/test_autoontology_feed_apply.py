"""The feed command makes a running AutoOntology hold the rules' definitions and can put a backup back; invented data only."""
import copy
import http.server
import importlib.util
import json
import threading
from pathlib import Path

import pytest

from bezalel.rules import inventory
from tests.contracts.test_autoontology_feed import INVENTORY, model
from tests.support.patching import checked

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
        site.sent.append((self.path, body, list(found.get("sample_values") or ())))
        found |= body
        if self.path in site.broken:
            return (500, "private body") if self.path.startswith("/api/nodes/") else (200, "{}")
        site.index[self.path] = found["description"]
        return 200, "{}"

    def do_POST(self):
        if self.server.redirect_to:
            self.send_response(302)
            self.send_header("Location", self.server.redirect_to)
            self.end_headers()
            return
        status, text = self.answer()
        self.send_response(status)
        self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text.encode())

    do_PATCH = do_POST

    def do_GET(self):
        self.server.followed.append(self.headers["Authorization"])
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


class Server(http.server.ThreadingHTTPServer):
    held, broken, index, redirect_to = None, (), None, None

    def items(self):
        [schema] = self.held["data_layer"]["databases"][0]["schemas"]
        found = {f"/api/nodes/{each['id']}": each for table in schema["tables"] for each in (table, *table["columns"])}
        for term in self.held["semantic_layer"]["terms"]:
            found[f"/api/terms/{term['id']}"] = term
            found |= {f"/api/terms/{term['id']}/column-attributes/{each['id']}": each for each in term["columns_attributes"]}
        return found

    def text(self, path):
        return self.items()[path]["description"]


def serving():
    made = Server(("127.0.0.1", 0), Handler)
    made.held, made.index, made.followed, made.sent = model(), {}, [], []
    threading.Thread(target=made.serve_forever, daemon=True).start()
    return made


@pytest.fixture
def server():
    made = serving()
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


@pytest.fixture
def command(server, tmp_path, monkeypatch, capsys):
    """The command line against the stand-in, its private files in a folder of the test: (the exit status, what it printed)."""
    monkeypatch.setattr(apply, "TOKEN", tmp_path / "token")
    monkeypatch.setattr(apply, "STATE", tmp_path / "state")
    checked(monkeypatch, inventory, "build", lambda root: {"datasets": INVENTORY})
    apply.private(apply.TOKEN, "invented-token")

    def call(*words):
        status = apply.main(["--url", f"http://127.0.0.1:{server.server_port}", *words])
        return status, json.loads(capsys.readouterr().out)
    return call


def backups(tmp_path):
    return sorted((tmp_path / "state").glob("backup-*"))


def test_the_backup_a_feed_made_restores_what_it_replaced_and_is_itself_unchanged(server, command, tmp_path):
    assert command("feed", "--schema", "silver")[0] == 0
    [backup] = backups(tmp_path)
    saved = backup.read_text()

    assert command("restore", str(backup))[0] == 0
    assert server.text(TABLE) == server.text(TERM) == "generated"
    assert backup.read_text() == saved and len(backups(tmp_path)) == 2


def test_a_backup_is_never_written_over(tmp_path):
    kept = tmp_path / "backup"
    apply.private(kept, "first", over=False)
    with pytest.raises(FileExistsError):
        apply.private(kept, "second", over=False)
    assert kept.read_text() == "first"


def test_a_pending_file_is_whole_when_its_replacement_is_interrupted(tmp_path, monkeypatch):
    path = tmp_path / "pending.json"
    apply.private(path, "[1]")

    def interrupted(source, target):
        raise KeyboardInterrupt
    checked(monkeypatch, apply.os, "replace", interrupted)
    with pytest.raises(KeyboardInterrupt):
        apply.private(path, "[2]")
    assert path.read_text() == "[1]" and list(tmp_path.iterdir()) == [path]


def test_two_runs_replacing_one_file_leave_one_whole_text(tmp_path, monkeypatch):
    path, replace = tmp_path / "pending.json", apply.os.replace

    def overtaken(source, target):
        """Another run replaces the same file after this one has written its text."""
        monkeypatch.setattr(apply.os, "replace", replace)
        apply.private(path, "[]")
        replace(source, target)
    checked(monkeypatch, apply.os, "replace", overtaken)
    apply.private(path, '["a longer list"]')
    assert path.read_text() == '["a longer list"]'


def test_a_file_left_open_to_others_beside_the_token_does_not_open_it(tmp_path):
    left = tmp_path / "token.new"
    left.write_text("")
    left.chmod(0o644)
    apply.private(tmp_path / "token", "invented")
    assert (tmp_path / "token").stat().st_mode & 0o777 == 0o600


def test_a_schema_that_holds_no_certified_table_is_not_a_complete_feed(command):
    status, done = command("feed", "--schema", "misspelled")
    assert status == 1 and done["not_imported"] == 1


def test_a_feed_of_all_indexes_a_term_again_whose_text_is_already_right(server, command):
    server.broken = {TERM}  # answers 200, its index stale
    assert command("feed", "--schema", "silver")[0] == 0 and TERM not in server.index

    server.broken = ()
    assert command("feed", "--schema", "silver", "--all")[0] == 0
    assert server.index[TERM] == "One visit of a patient."
    assert not {"/api/nodes/t-draft", "/api/terms/term-draft"} & set(server.index)  # not ours to send


def test_a_restore_of_all_indexes_the_backups_text_again(server, command, tmp_path):
    assert command("feed", "--schema", "silver")[0] == 0
    [backup] = backups(tmp_path)
    server.broken = {TERM}  # answers 200, its index stale
    assert command("restore", str(backup))[0] == 0 and server.index[TERM] == "One visit of a patient."

    server.broken = ()
    assert command("restore", str(backup), "--all")[0] == 0
    assert server.index[TERM] == server.text(TERM) == "generated"


def test_a_restore_of_all_indexes_a_blank_description_again(server, command, tmp_path):
    server.items()[TERM]["description"] = None
    assert command("feed", "--schema", "silver")[0] == 0
    [backup] = backups(tmp_path)
    server.broken = {TERM}  # answers 200, its index stale
    assert command("restore", str(backup))[0] == 0 and server.index[TERM] == "One visit of a patient."

    server.broken = ()
    assert command("restore", str(backup), "--all")[0] == 0
    assert server.index[TERM] == ""


def test_a_backup_is_on_the_disk_before_the_first_edit(server, command, tmp_path, monkeypatch):
    synced, sync = [], apply.os.fsync

    def recorded(file):
        synced.append((apply.os.fstat(file).st_ino, server.text(TABLE)))
        sync(file)
    checked(monkeypatch, apply.os, "fsync", recorded)
    assert command("feed", "--schema", "silver")[0] == 0
    [backup] = backups(tmp_path)
    assert (backup.stat().st_ino, "generated") in synced  # the table still held its old text


def test_a_redirect_is_refused_and_the_token_goes_nowhere_else(server):
    other = serving()
    server.redirect_to = f"http://127.0.0.1:{other.server_port}/elsewhere"
    with pytest.raises(apply.Refused):
        apply.Site(f"http://127.0.0.1:{server.server_port}", "invented-token").export()
    other.shutdown()
    other.server_close()
    assert other.followed == []


def holding(server, samples, **column):
    """Give the draft table's ward, which no definition of ours reaches, these samples."""
    found = server.items()["/api/nodes/c-draft-ward"]
    found |= {"type": "text", "sample_values": samples, **column}
    return found


@pytest.mark.parametrize("samples, column", [
    (["12345A106", "ward 7"], {}),        # a CUSIP whose check digit holds, beside another value
    (["key:12345A106"], {}),              # inside a longer value
    (["key:12345a106"], {}),              # in lower case
    (["US12345A1065"], {}),               # a United States ISIN holds one
    (["12345A108"], {"name": "cusip"}),   # as filed, its check digit wrong
])
def test_a_column_that_holds_a_cusip_loses_its_samples_before_any_description_is_sent(server, command, samples, column):
    found = holding(server, samples, **column)
    status, done = command("feed", "--schema", "silver")
    assert status == 0 and done["cusip_samples_cleared"] == 1
    assert found["sample_values"] == [] and found["description"] == "generated"
    assert server.sent[0] == ("/api/nodes/c-draft-ward", {"sample_values": []}, samples)
    assert all("sample_values" not in body for _, body, _ in server.sent[1:])


def test_samples_that_are_no_cusip_stay(server, command):
    found = holding(server, ["12345A108", "0000123456-26-000001", "ward 7"])
    assert command("feed", "--schema", "silver")[1]["cusip_samples_cleared"] == 0
    assert found["sample_values"] == ["12345A108", "0000123456-26-000001", "ward 7"]


def test_a_number_that_passes_as_a_cusip_stays_since_autoontology_takes_no_edit_of_it(server, command):
    found = holding(server, [123456782], type="bigint")
    assert command("feed", "--schema", "silver")[1]["cusip_samples_cleared"] == 0 and found["sample_values"] == [123456782]


def test_a_clearing_whose_index_failed_stops_the_run_before_any_description_and_is_sent_again(server, command):
    holding(server, ["12345A106"])
    server.broken = {"/api/nodes/c-draft-ward"}
    with pytest.raises(SystemExit):
        command("feed", "--schema", "silver")
    assert not any("description" in body for _, body, _ in server.sent)

    server.broken = ()
    assert command("feed", "--schema", "silver")[0] == 0
    assert "/api/nodes/c-draft-ward" in server.index


def test_a_restore_puts_no_cusip_sample_back(server, command, tmp_path):
    found = holding(server, ["12345A106"])
    command("feed", "--schema", "silver")
    assert command("restore", str(backups(tmp_path)[0]))[0] == 0 and found["sample_values"] == []


def test_a_restore_indexes_a_pending_column_its_backup_does_not_hold(server, command, tmp_path):
    older = model()
    del older["data_layer"]["databases"][0]["schemas"][0]["tables"][1]["columns"][1]
    (tmp_path / "older.json").write_text(json.dumps(older))
    holding(server, ["12345A106"], description="its own text")
    server.broken = {"/api/nodes/c-draft-ward"}
    with pytest.raises(SystemExit):
        command("restore", str(tmp_path / "older.json"))

    server.broken = ()
    assert command("restore", str(tmp_path / "older.json"))[0] == 0
    assert server.index["/api/nodes/c-draft-ward"] == "its own text"


def joined(*links):
    """The invented model with a child table `bed` beside `visit`, and these links between columns and attributes."""
    made = model()
    [schema] = made["data_layer"]["databases"][0]["schemas"]
    schema["tables"].append({"id": "t-bed", "name": "bed", "description": "", "columns": [
        {"id": "c-bed-visit", "name": "visit_id", "type": "text", "description": ""}]})
    made["semantic_layer"]["terms"].append({"id": "term-bed", "name": "Bed", "description": "", "represents": ["t-bed"], "columns_attributes": [
        {"id": "a-bed", "name": "visit id", "description": "", "column_id": "c-bed-visit"}]})
    made["semantic_layer"]["semantic_fks"] = [
        {"column_id": column, "column_attribute_id": attribute, "use_in_join_paths": used} for column, attribute, used in links]
    return made


BED = [{**INVENTORY[0], "certified": None, "tables": [{"name": "bed", "description": None, "parent": "visit", "columns": []}]}]


@pytest.mark.parametrize("links, missing, alone", [
    ([("c-bed-visit", "a-1", True)], [], 1),  # to the parent; only draft_visit is reached by none
    ([], ["bed"], 3),
    ([("c-bed-visit", "a-1", False)], ["bed"], 3),  # AutoOntology holds the link but no question's join uses it
    ([("c-bed-visit", "a-2", True)], ["bed"], 1),  # to another table than the parent
    ([("c-visit-ward", "a-bed", True)], ["bed"], 1),  # from the parent back to the child
    ([("c-visit-ward", "a-1", True)], ["bed"], 3),  # a table's link to itself joins it to no other
])
def test_a_table_with_no_usable_join_to_the_parent_the_rules_declare_is_missing(links, missing, alone):
    found = apply.status(joined(*links), INVENTORY + BED, "silver", [])
    assert (found["joins_declared"], found["joins_missing"], found["tables"], found["tables_no_join_reaches"]) == (1, missing, 3, alone)


def test_status_fails_until_the_definitions_are_fed_and_itself_sends_and_saves_nothing(server, command, tmp_path):
    server.held = joined()
    status, found = command("status", "--schema", "silver")
    assert (status, found["definitions_out_of_date"]) == (1, 5)
    assert server.sent == [] and not (tmp_path / "state").exists()

    assert command("feed", "--schema", "silver")[0] == 0
    status, found = command("status", "--schema", "silver")
    assert (status, found["definitions_out_of_date"], found["pending"]) == (0, 0, 0)


def test_status_fails_while_an_edit_is_pending_though_every_text_is_right(server, command):
    server.held, server.broken = joined(), {WARD}  # its text is saved, its index is not
    assert command("feed", "--schema", "silver")[0] == 1
    status, found = command("status", "--schema", "silver")
    assert status == 1 and found["definitions_out_of_date"] == 0 and found["pending"] > 0
