"""`edgar-warehouse load`: any source's target over a capture, in bundles (ticket 136).

Every name below is invented: the command knows no source or store by name."""
import json
import copy
import threading
from pathlib import Path

import pytest

from edgar_warehouse.bookkeeping.clean.artifacts import Artifacts
from edgar_warehouse.rules import driving, loading

READING = {
    "execution": {"max_artifacts": 2},
    "bookkeeping": {"targets": {
        "by_letter": {"steps": [{"name": "read", "operation": "source.read", "input": {"files": "letters/*"}},
                                {"name": "merge", "operation": "mastering.merge"}]},
        "everything": {"steps": [{"name": "read", "operation": "source.read", "input": {}}]},
    }},
}


CURRENT = loading.digest(READING)[:12]  # the version a run of the files as they are carries
HELD = Path(__file__).as_uri()  # a frozen file that is on this machine


def capture(folder, *keys):
    folder.mkdir(exist_ok=True)
    (folder / "receipts.jsonl").write_text("".join(json.dumps({"file": k, "sha256": "0" * 64}) + "\n" for k in keys))
    return folder


def test_the_documents_are_the_receipts_the_first_step_reads(tmp_path):
    folder = capture(tmp_path / "c", "letters/b.json", "numbers/1.json", "letters/a.json")

    assert loading.documents(READING, "by_letter", folder) == ["letters/a.json", "letters/b.json"]
    assert loading.documents(READING, "everything", folder) == ["letters/a.json", "letters/b.json", "numbers/1.json"]


def test_bundles_hold_at_most_the_sources_limit_in_key_order():
    assert loading.bundles(["a", "b", "c", "d", "e"], 2) == [["a", "b"], ["c", "d"], ["e"]]
    with pytest.raises(driving.RunStopped):
        loading.bundles(["a"], 0)


class Recorded:
    """The platform's commands, answered from invented state, and every call kept."""

    def __init__(self, open_runs=(), processed=(), versions=None, pinned=None, gone=()):
        self.calls, self.open, self.processed, self.submitted = [], list(open_runs), set(processed), 0
        self.revisions, self.checked, self.prepared = [], [], []
        self.held = {"created": True, "same": True}
        self.deadline = float("inf")
        self.versions, self.pinned, self.gone = versions or {}, pinned or {}, set(gone)
        self.deployed, self.registrations = True, []

    def __call__(self, duty, *args):
        self.calls.append(args[:2])
        if args[:2] == ("mdm", "prepare-capture"):
            self.revisions.append(args[args.index("--revision") + 1])
            self.prepared.append(args)
        if args[:2] == ("silver", "created"):
            self.checked.append((duty, args[2]))
            return json.dumps({"table": "invented_letters", **self.held})
        if args[:2] == ("silver", "links"):
            return json.dumps({"table": "relationship", "links": 3, "rows": 4, "waiting": {}})
        if args[:2] == ("workers", "describe"):
            return json.dumps({"profile": args[2], "runtime": "this-checkout"})
        if args[:2] == ("rules", "register"):
            self.registrations.append(args)
            return "{}"
        if args[:2] == ("rules", "deploy"):
            return json.dumps({"policy_digest": "4" * 64, "deployed": self.deployed})
        if args[:2] == ("bookkeeping", "runs"):
            state = args[args.index("--state") + 1]
            return json.dumps([{"run_id": r, "name": n, "target": t, "created_at": r}
                               for r, n, t, s in self.open if s == state])
        if args[:2] == ("mdm", "prepare-capture"):
            bundle = json.loads(open(args[args.index("--documents") + 1]).read())
            fresh = [k for k in bundle if k not in self.processed]
            if fresh:
                made = Path(args[args.index("--output") + 1])
                (made / "prepare").mkdir(parents=True, exist_ok=True)
                (made / "prepare" / "records.0.jsonl").write_text("{}\n")
                (made / "inputs").mkdir(exist_ok=True)
                (made / "inputs" / ("b" * 64 + ".json")).write_text("{}")
                (made / "merge.json").write_text("{}")  # a merge step's receipt, which a run's quality evidence reads
                (made / "land").mkdir(exist_ok=True)
                (made / "land" / "unit-1.json").write_text("{}")  # a land step's receipt, in a folder of its step
            return json.dumps({"scope": {"documents": len(fresh)},
                               "manifest": {"uri": "file:///m", "sha256": "1" * 64} if fresh else None})
        if args[:2] == ("rules", "run"):
            self.submitted += 1
            return json.dumps({"run": {"run_id": f"new-{self.submitted}"}})
        raise AssertionError(args)

    def status(self, run_id):
        inputs = f"file:///not-here/{run_id}" if run_id in self.gone else HELD
        return {"run": {"state": next((state for key, _, _, state in self.open if key == run_id), "running"),
                        "submission": {"rules": {"uri": HELD, "sha256": "2" * 64},
                                       "inputs": {"uri": inputs, "sha256": "3" * 64},
                                       "rule_version": self.versions.get(run_id, CURRENT)},
                        "runtimes": self.pinned.get(run_id, {"source.read": "this-checkout"})}}

    def drive(self, run_id, steps):
        self.calls.append(("drive", run_id, tuple(step["name"] for step in steps)))
        return {"run": {"state": "complete"}, "counts": {"verified": 2}}


def loader(tmp_path, monkeypatch, commands, at_a_time=1):
    for duty in driving.DUTIES:
        (tmp_path / f"{duty}.env").write_text("export BOOKKEEPING_MANIFEST_ROOT=file://%s/m\n" % tmp_path)
    monkeypatch.setattr(loading.files, "source", lambda name: READING)
    # Each run's frozen rules: an older version, whose target had one step only.
    frozen = {"body": {"bookkeeping": {"targets": {"by_letter": {"steps": [{"name": "read"}]}}}}}
    monkeypatch.setattr(loading, "Artifacts", lambda: type("Frozen", (), {"json": lambda self, ref: frozen})())
    found = loading.Loader(source="example", target="by_letter", stores=tmp_path, workers=2, minutes=1,
                           at_a_time=at_a_time, say=lambda line: None)
    found.commands = commands
    return found


def test_each_new_bundle_is_prepared_submitted_and_driven(tmp_path, monkeypatch):
    commands = Recorded(processed={"letters/a.json", "letters/b.json"})
    folder = capture(tmp_path / "c", "letters/a.json", "letters/b.json", "letters/c.json")

    result = loader(tmp_path, monkeypatch, commands).load(
        capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])

    assert [(b["documents"], b["new"], b["run_id"]) for b in result["bundles"]] == [(2, 0, None), (1, 1, "new-1")]
    assert ("drive", "new-1", ("read",)) in commands.calls  # the run's frozen steps, not the files on disk
    run_folder = tmp_path / "m" / "load" / "example" / "by_letter" / "2026-10-25T000000Z"
    # A verified bundle's prepared files are deleted (the capture keeps the bytes); its receipts stay, since the quality
    # evidence of the run reads them.
    assert sorted(path.relative_to(run_folder).parts[1:] for path in run_folder.rglob("*") if path.is_file()) == [
        ("manifest", "land", "unit-1.json"), ("manifest", "merge.json")]


def test_a_bundle_whose_run_stops_keeps_its_files_so_the_run_can_resume(tmp_path, monkeypatch):
    class Stops(Recorded):
        def drive(self, run_id, steps):
            raise driving.RunStopped("step read did not finish before the deadline")

    commands = Stops()
    folder = capture(tmp_path / "c", "letters/a.json")
    with pytest.raises(driving.RunStopped):
        loader(tmp_path, monkeypatch, commands).load(
            capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])
    kept = (tmp_path / "m" / "load" / "example" / "by_letter" / "2026-10-25T000000Z").glob("bundle-001-*/documents.json")
    assert len(list(kept)) == 1


def test_a_load_stops_when_the_rules_files_policy_is_not_deployed(tmp_path, monkeypatch):
    commands = Recorded(processed={"letters/a.json"})
    loader(tmp_path, monkeypatch, commands).load(
        capture=capture(tmp_path / "c", "letters/a.json"), capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])
    assert commands.registrations
    undeployed = Recorded(processed={"letters/a.json"})
    undeployed.deployed = False
    with pytest.raises(driving.RunStopped, match="deploy the rules first"):
        loader(tmp_path, monkeypatch, undeployed).load(
            capture=capture(tmp_path / "c2", "letters/a.json"), capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])
    assert not [call for call in undeployed.calls if call[0] == "mdm"]


class Publishes(Recorded):
    """A run is named by its bundle's folder and writes one file there, different for each run and never overwritten, as
    a run's list of processed documents is."""

    def __init__(self, stops=False, **state):
        super().__init__(**state)
        self.stops, self.published = stops, []

    def __call__(self, duty, *args):
        if args[:2] == ("mdm", "prepare-capture"):
            self.output = args[args.index("--output") + 1]
        if args[:2] == ("rules", "run"):
            Artifacts().put_bytes((Path(self.output) / "frozen.json").as_uri(), b"{}")
            return json.dumps({"run": {"run_id": self.output}})
        return super().__call__(duty, *args)

    def status(self, run_id):
        found = super().status(run_id)
        if Path(run_id).is_absolute():  # a run of this fake: its input manifest is in its bundle's folder
            found["run"]["submission"]["inputs"]["uri"] = (Path(run_id) / "frozen.json").as_uri()
        return found

    def drive(self, run_id, steps):
        written = f"run {len(self.published) + 1}".encode()
        self.published.append(Artifacts().put_bytes((Path(run_id) / "processed.json").as_uri(), written))
        if self.stops:
            raise driving.RunStopped("the step was ended")
        return {"run": {"state": "complete"}, "counts": {"verified": 2}}


def stopped_forced_load(tmp_path, monkeypatch):
    """A forced load of one bundle, ended after its run wrote a file, and what the same command asks for again: a
    forced load keeps one `--as-of` for every process of a step."""
    asked = dict(capture=capture(tmp_path / "c", "letters/a.json"), capture_run="capture-1",
                 as_of="2026-10-25T00:00:00Z", facts=[], run_files=[], force=True)
    first = Publishes(stops=True)
    with pytest.raises(driving.RunStopped):
        loader(tmp_path, monkeypatch, first).load(**asked)
    return first, asked


def test_a_forced_load_started_again_finishes_the_open_run_and_loads_its_bundle_again(tmp_path, monkeypatch):
    first, asked = stopped_forced_load(tmp_path, monkeypatch)
    second = Publishes(open_runs=[(first.output, "example", "by_letter", "running")])

    result = loader(tmp_path, monkeypatch, second).load(**asked)

    assert result["finished_open_runs"] == [first.output]
    assert result["bundles"][0]["run_id"] != first.output
    assert not list((tmp_path / "m" / "load").rglob("prepare"))  # both runs are complete: neither keeps its prepared files


def test_a_bundle_is_never_prepared_in_the_folder_of_a_run_left_as_it_is(tmp_path, monkeypatch):
    first, asked = stopped_forced_load(tmp_path, monkeypatch)
    second = Publishes(open_runs=[(first.output, "example", "by_letter", "running")],
                       pinned={first.output: {"source.read": "other-code"}})

    result = loader(tmp_path, monkeypatch, second).load(**asked)

    assert result["bundles"][0]["run_id"] != first.output
    assert Artifacts().verified(first.published[0]) == b"run 1"  # the left run's file, as it wrote it


def test_a_run_whose_prepared_files_are_not_on_this_machine_is_left_and_the_load_goes_on(tmp_path, monkeypatch):
    """A stopped load's machine takes its disk with it, and Bookkeeping still lists its runs."""
    commands = Recorded(open_runs=[("old", "example", "by_letter", "running")], gone={"old"})
    folder = capture(tmp_path / "c", "letters/a.json")

    result = loader(tmp_path, monkeypatch, commands).load(
        capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])

    assert result["left_as_they_are"] == {"old": "its prepared files are not on this machine"}
    assert not [call for call in commands.calls if call[:2] == ("drive", "old")]
    assert [b["run_id"] for b in result["bundles"]] == ["new-1"]


def test_automatic_preparation_finishes_before_the_bundles(tmp_path, monkeypatch):
    commands = Recorded()
    found = loader(tmp_path, monkeypatch, commands)
    order = []
    monkeypatch.setattr(loading, "prepare_load", lambda **kw: order.append("pairs") or [{"pairs": 1}], raising=False)
    drive = commands.drive
    commands.drive = lambda *a: order.append("merge") or drive(*a)

    result = found.load(capture=capture(tmp_path / "c", "letters/a.json"), capture_run="capture-1",
                        as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])

    assert order == ["pairs", "merge"]
    assert result["preparation"] == [{"pairs": 1}]


def test_failed_automatic_preparation_submits_no_bundle(tmp_path, monkeypatch):
    commands = Recorded()
    found = loader(tmp_path, monkeypatch, commands)

    def fail(**kw):
        raise driving.RunStopped("The complete input differs from its receipt")

    monkeypatch.setattr(loading, "prepare_load", fail, raising=False)
    with pytest.raises(driving.RunStopped, match="differs from its receipt"):
        found.load(capture=capture(tmp_path / "c", "letters/a.json"), capture_run="capture-1",
                   as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])
    assert not commands.prepared


def test_a_load_names_the_publication_revision_and_defaults_to_the_first(tmp_path, monkeypatch):
    folder = capture(tmp_path / "c", "letters/a.json")
    named, plain = Recorded(), Recorded()

    loader(tmp_path, monkeypatch, named).load(
        capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[], revision=3)
    loader(tmp_path, monkeypatch, plain).load(
        capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])

    assert (named.revisions, plain.revisions) == (["3"], ["0"])


def dated(tmp_path, monkeypatch, commands, *, fact="period"):
    found = loader(tmp_path, monkeypatch, commands)
    found.reading = copy.deepcopy(READING)
    found.reading["bookkeeping"]["targets"]["by_letter"].update(
        run={"facts": ["period"]}, delivered={"key": r"(?P<year>\d{4})q(?P<quarter>[1-4])_", **({"fact": fact} if fact else {})})
    return found


def test_a_delivery_takes_its_date_and_its_order_from_the_captures_file_names(tmp_path, monkeypatch):
    folder = capture(tmp_path / "c", "letters/2026q2_a.json")
    read, given = Recorded(), Recorded()
    lines = []
    found = dated(tmp_path, monkeypatch, read)
    found.say = lines.append

    assert found.delivery(folder, [], None) == (["period=2026-06-30T00:00:00+00:00"], 739797)  # the quarter's last day
    assert found.delivery(folder, [], 7)[1] == 7  # a revision given is kept
    assert found.delivery(folder, ["period=2026-06-30T00:00:00+00:00"], None)[0] == ["period=2026-06-30T00:00:00+00:00"]
    assert dated(tmp_path, monkeypatch, given, fact=None).delivery(folder, ["period=x"], None) == (["period=x"], 739797)
    later = capture(tmp_path / "later", "letters/2026q3_a.json")
    assert found.delivery(later, [], None)[1] > 739797  # a later delivery is a later publication
    assert "Delivery of 2026-06-30, read from the capture: revision 739797" in lines


def test_a_date_typed_against_the_captures_own_or_a_capture_stating_none_or_two_stops_the_load(tmp_path, monkeypatch):
    found = dated(tmp_path, monkeypatch, Recorded())
    with pytest.raises(loading.RunStopped, match="The capture states period=2026-06-30"):
        found.delivery(capture(tmp_path / "c", "letters/2026q2_a.json"), ["period=2026-03-31T00:00:00+00:00"], None)
    with pytest.raises(loading.RunStopped, match="state 0 delivery dates"):
        found.delivery(capture(tmp_path / "none", "letters/a.json"), [], None)
    with pytest.raises(loading.RunStopped, match="state 2 delivery dates"):
        found.delivery(capture(tmp_path / "two", "letters/2026q2_a.json", "letters/2026q3_a.json"), [], None)


def test_a_force_publish_names_every_document_again_as_a_new_run_and_a_normal_load_does_not(tmp_path, monkeypatch):
    """Force publish (operator, 2026-11-10): ignore the Change Journal and process the source again."""
    folder = capture(tmp_path / "c", "letters/a.json")
    forced, normal = Recorded(), Recorded()

    loader(tmp_path, monkeypatch, forced).load(
        capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[], force=True)
    loader(tmp_path, monkeypatch, normal).load(
        capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])

    (call,) = forced.prepared
    assert "--all" in call and call[call.index("--capture-run") + 1] == "capture-1+force-20261025000000"
    (call,) = normal.prepared
    assert "--all" not in call and call[call.index("--capture-run") + 1] == "capture-1"


def test_a_run_left_open_is_finished_before_anything_new(tmp_path, monkeypatch):
    commands = Recorded(open_runs=[("old-1", "example", "by_letter", "waiting"),
                                   ("other-1", "example", "everything", "running")],
                        processed={"letters/a.json"})
    folder = capture(tmp_path / "c", "letters/a.json")

    result = loader(tmp_path, monkeypatch, commands).load(
        capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])

    assert result["finished_open_runs"] == ["old-1"]
    assert commands.calls.index(("drive", "old-1", ("read",))) < commands.calls.index(("mdm", "prepare-capture"))
    assert not [c for c in commands.calls if c[:2] == ("drive", "other-1")]


def test_a_blocked_run_stops_the_load_before_anything_is_submitted(tmp_path, monkeypatch):
    commands = Recorded(open_runs=[("stuck-1", "example", "by_letter", "blocked")])
    folder = capture(tmp_path / "c", "letters/a.json")

    with pytest.raises(driving.RunStopped, match="Run stuck-1 of example by_letter is blocked"):
        loader(tmp_path, monkeypatch, commands).load(
            capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])
    assert ("mdm", "prepare-capture") not in commands.calls


def test_a_blocked_run_under_other_rules_stays_as_it_is_and_the_load_goes_on(tmp_path, monkeypatch):
    commands = Recorded(open_runs=[("old-rules-1", "example", "by_letter", "blocked")],
                        versions={"old-rules-1": "example-1"})
    folder = capture(tmp_path / "c", "letters/a.json")

    result = loader(tmp_path, monkeypatch, commands).load(
        capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])

    assert result["left_as_they_are"] == {"old-rules-1": "blocked under other rules (example-1)"}
    assert not [c for c in commands.calls if c[:2] == ("drive", "old-rules-1")]
    assert [b["run_id"] for b in result["bundles"]] == ["new-1"]


def test_the_plan_names_what_load_would_finish_leave_and_load_and_does_nothing(tmp_path, monkeypatch):
    commands = Recorded(open_runs=[("old-1", "example", "by_letter", "waiting"),
                                   ("pinned-1", "example", "by_letter", "running"),
                                   ("old-rules-1", "example", "by_letter", "blocked")],
                        versions={"old-rules-1": "example-1"},
                        pinned={"pinned-1": {"source.read": "other-checkout"}})
    folder = capture(tmp_path / "c", "letters/a.json", "letters/b.json", "letters/c.json", "numbers/1.json")

    plan = loader(tmp_path, monkeypatch, commands).plan(capture=folder)

    assert plan == {"source": "example", "target": "by_letter", "documents": 3, "bundle_size": 2, "bundles": 2,
                    "finishable_runs": ["old-1"],
                    "left_as_they_are": {"old-rules-1": "blocked under other rules (example-1)",
                                         "pinned-1": "pinned to other worker code (source.read)"},
                    "blocked": None, "revision": 0}
    # Only reads: the runs and their pins. Nothing is prepared, submitted or driven.
    assert {c[:2] for c in commands.calls} <= {("bookkeeping", "runs"), ("workers", "describe")}


def test_the_plan_reports_a_blocked_run_instead_of_stopping(tmp_path, monkeypatch):
    commands = Recorded(open_runs=[("stuck-1", "example", "by_letter", "blocked")])
    folder = capture(tmp_path / "c", "letters/a.json")

    plan = loader(tmp_path, monkeypatch, commands).plan(capture=folder)

    assert "Run stuck-1 of example by_letter is blocked" in plan["blocked"]
    assert plan["documents"] == 1
    assert plan["finishable_runs"] is None and plan["left_as_they_are"] is None  # not listed, not "none"


def test_the_plan_flag_prints_the_plan_and_the_capture_run_is_only_needed_to_load(tmp_path, monkeypatch, capsys):
    class Stub:
        def __init__(self, **_):
            pass

        def plan(self, *, capture, facts=None, revision=None):
            return {"documents": 3, "capture": str(capture)}

        def close(self):
            pass

    monkeypatch.setattr(loading, "Loader", Stub)
    base = dict(document=None, source="example", target="by_letter", capture=tmp_path, stores=tmp_path, workers=1, bundles=1,
                minutes=1, as_of=None, fact=None, file=None, revision=None)

    assert loading._handle(type("Args", (), {**base, "plan": True, "capture_run": None})()) == 0
    assert json.loads(capsys.readouterr().out) == {"documents": 3, "capture": str(tmp_path)}
    assert loading._handle(type("Args", (), {**base, "plan": False, "capture_run": None})()) == 1
    assert "--capture-run is required unless --plan" in capsys.readouterr().err


def test_a_target_the_source_does_not_declare_is_refused(monkeypatch):
    monkeypatch.setattr(loading.files, "source", lambda name: READING)

    with pytest.raises(driving.RunStopped, match="declares no `missing` target"):
        loading.target_of("example", "missing")


def test_an_open_run_pinned_to_other_worker_code_is_left_and_its_documents_load_anew(tmp_path, monkeypatch):
    commands = Recorded(open_runs=[("other-code-1", "example", "by_letter", "running")],
                        pinned={"other-code-1": {"source.read": "this-checkout", "source.combine": "older-code"}})
    folder = capture(tmp_path / "c", "letters/a.json")

    result = loader(tmp_path, monkeypatch, commands).load(
        capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])

    assert result["left_as_they_are"] == {"other-code-1": "pinned to other worker code (source.combine)"}
    assert result["finished_open_runs"] == []
    assert [b["run_id"] for b in result["bundles"]] == ["new-1"]


class Overlapping(Recorded):
    """Each run takes a moment to drive; counts how many were driven at the same time."""

    def __init__(self, stop=None, together=None, **kwargs):
        super().__init__(**kwargs)
        self.lock, self.now, self.most, self.stop = threading.Lock(), 0, 0, stop
        self.together = threading.Barrier(together) if together else None

    def __call__(self, duty, *args):
        if args[:2] == ("rules", "run"):
            bundle = args[args.index("--input-manifest") + 1]
            with self.lock:
                self.submitted += 1
            return json.dumps({"run": {"run_id": f"run-for-{bundle}"}})
        if args[:2] == ("mdm", "prepare-capture"):
            where = args[args.index("--output") + 1]
            return json.dumps({"scope": {"documents": 2}, "manifest": {"uri": where, "sha256": "1" * 64}})
        return super().__call__(duty, *args)

    def drive(self, run_id, steps):
        with self.lock:
            self.now += 1
            self.most = max(self.most, self.now)
        if self.together:
            self.together.wait(timeout=5)  # returns only when that many runs are driven at once
        with self.lock:
            self.now -= 1
        if self.stop and self.stop in run_id:
            raise driving.RunStopped(f"step read: unit x failed in {run_id}")
        return {"run": {"state": "complete"}, "counts": {"verified": 2}}


def test_bundles_of_one_target_load_at_once_and_report_in_order(tmp_path, monkeypatch):
    commands = Overlapping(together=3)
    folder = capture(tmp_path / "c", *(f"letters/{n}.json" for n in range(6)))

    result = loader(tmp_path, monkeypatch, commands, at_a_time=3).load(
        capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])

    assert commands.most == 3
    assert [b["bundle"] for b in result["bundles"]] == [1, 2, 3]
    assert all(Path(b["run_id"]).parent.name.startswith(f"bundle-00{b['bundle']}-") for b in result["bundles"])


def test_a_bundle_that_stops_does_not_stop_the_others_and_is_named(tmp_path, monkeypatch):
    commands = Overlapping(stop="bundle-002")
    folder = capture(tmp_path / "c", *(f"letters/{n}.json" for n in range(6)))

    with pytest.raises(driving.RunStopped,
                       match=r"1 of 3 did not finish: bundle 2: step read: unit x failed in run-for-.*bundle-002"):
        loader(tmp_path, monkeypatch, commands, at_a_time=1).load(
            capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])
    assert commands.submitted == 3  # bundle 3, still queued when bundle 2 stopped, was loaded


def test_any_failure_is_named_with_its_bundle(tmp_path, monkeypatch):
    commands = Overlapping()
    commands.drive = lambda run_id, steps: {}["run"] if "bundle-001" in run_id else {"run": {"state": "complete"}}
    folder = capture(tmp_path / "c", *(f"letters/{n}.json" for n in range(4)))

    with pytest.raises(driving.RunStopped, match=r"1 of 2 did not finish: bundle 1: 'run'"):
        loader(tmp_path, monkeypatch, commands, at_a_time=2).load(
            capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])


def test_after_the_deadline_no_bundle_starts_and_they_are_named_once(tmp_path, monkeypatch):
    commands = Overlapping()
    folder = capture(tmp_path / "c", *(f"letters/{n}.json" for n in range(6)))
    found = loader(tmp_path, monkeypatch, commands, at_a_time=2)
    commands.deadline = 0  # already passed

    with pytest.raises(driving.RunStopped, match=r"1 of 3 did not finish: the deadline passed before 3 started "
                                                 r"\(bundle 1, bundle 2, bundle 3\)"):
        found.load(capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])
    assert ("mdm", "prepare-capture") not in commands.calls


def test_at_least_one_bundle_at_a_time(tmp_path, monkeypatch):
    with pytest.raises(driving.RunStopped, match="At least one bundle"):
        loader(tmp_path, monkeypatch, Recorded(), at_a_time=0)


ALWAYS = {
    "execution": {"max_artifacts": 3},
    "bookkeeping": {"targets": {"with_shared": {"steps": [
        {"name": "read", "operation": "source.read", "input": {"files": "letters/*"}},
        {"name": "shared", "operation": "source.read", "input": {"files": "reference/*", "always": True}},
    ]}}},
}


def test_documents_every_bundle_reads_are_added_to_each_bundle_and_counted_in_its_size(tmp_path):
    """Ticket 177: an exchange catalog is read by every bundle, so it is in each one, beside at most size - 1 others."""
    folder = capture(tmp_path / "c", "letters/a.json", "letters/b.json", "letters/c.json", "letters/d.json",
                     "letters/e.json", "reference/table.json")

    assert loading.shared_documents(ALWAYS, "with_shared", folder) == ["reference/table.json"]
    cut = loading.cut_bundles(ALWAYS, "with_shared", folder)
    assert cut == [["letters/a.json", "letters/b.json", "reference/table.json"],
                   ["letters/c.json", "letters/d.json", "reference/table.json"],
                   ["letters/e.json", "reference/table.json"]]


def test_a_bundle_too_small_for_its_shared_documents_is_refused(tmp_path):
    folder = capture(tmp_path / "c", "letters/a.json", "reference/one.json", "reference/two.json", "reference/three.json")
    with pytest.raises(driving.RunStopped, match="shared documents"):
        loading.cut_bundles(ALWAYS, "with_shared", folder)


@pytest.mark.parametrize("abandoned", [False, True])
def test_a_failed_replay_requires_confirmed_abandonment(tmp_path, monkeypatch, abandoned):
    commands = Recorded(open_runs=[("stuck-1", "example", "by_letter", "running"),
                                   ("slow-1", "example", "by_letter", "waiting")])
    real = commands.drive

    def drive(run_id, steps):
        if run_id == "stuck-1":
            if abandoned:
                commands.open[0] = ("stuck-1", "example", "by_letter", "abandoned")
            raise driving.RunStopped("workers work source.read failed with status 1; its message is in the log")
        return real(run_id, steps)
    commands.drive = drive
    folder = capture(tmp_path / "c", "letters/a.json")

    def load():
        return loader(tmp_path, monkeypatch, commands).load(
            capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])

    if abandoned:
        result = load()
        assert result["finished_open_runs"] == ["slow-1"]
        assert result["left_as_they_are"]["stuck-1"].startswith("abandoned:")
        assert commands.submitted == 1
    else:
        with pytest.raises(driving.RunStopped, match="stuck-1.*status 1"):
            load()
        assert commands.submitted == 0


def test_a_target_that_lands_silver_stops_at_once_when_an_env_file_has_no_silver_login(tmp_path, monkeypatch):
    """MDM and silver complete together: a load never starts on stores that leave silver out."""
    silver = {"bookkeeping": {"targets": {"by_letter": {"steps": [
        {"name": "read", "operation": "source.read", "input": {}}, {"name": "land", "operation": "silver.land"}]}}}}
    monkeypatch.setattr(loading.files, "source", lambda name: silver)
    for duty in driving.DUTIES:
        (tmp_path / f"{duty}.env").write_text("export BOOKKEEPING_MANIFEST_ROOT=file://%s/m\nunset DATA_URL\n" % tmp_path)

    with pytest.raises(loading.RunStopped, match="lands silver .*land.* no silver login"):
        loading.Loader(source="example", target="by_letter", stores=tmp_path, workers=1, minutes=1, say=lambda line: None)

    for duty in ("worker",):
        (tmp_path / f"{duty}.env").write_text("export BOOKKEEPING_MANIFEST_ROOT=file://%s/m\nexport DATA_URL=x\n" % tmp_path)
    assert loading.Loader(source="example", target="by_letter", stores=tmp_path, workers=1, minutes=1, say=lambda line: None)


LANDS = {"execution": {"max_artifacts": 2}, "bookkeeping": {"targets": {"by_letter": {"steps": [
    {"name": "read", "operation": "source.read", "input": {"files": "letters/*"}},
    {"name": "land", "operation": "silver.land", "input": {"keys": {"table": "letter", "silver": "invented_letters"}}}]}}}}


def landing_loader(tmp_path, monkeypatch, *, spec=True):
    rules = tmp_path / "rules"
    (rules.parent / "sources" / "example").mkdir(parents=True)
    if spec:
        (rules.parent / "sources" / "example" / "silver-letters.yaml").write_text("table: invented_letters\n")
    monkeypatch.setattr(loading.files, "ROOT", rules)
    monkeypatch.setattr(loading.files, "source", lambda name: LANDS)
    monkeypatch.setattr(loading.files, "load", lambda path: {"table": "invented_letters"})
    for duty in driving.DUTIES:
        login = "export DATA_URL=postgresql://invented_runtime:x@localhost/data\n"
        (tmp_path / f"{duty}.env").write_text("export BOOKKEEPING_MANIFEST_ROOT=file://%s/m\n" % tmp_path + login)
    commands = Recorded(processed={"letters/a.json"})
    found = loading.Loader(source="example", target="by_letter", stores=tmp_path, workers=1, minutes=1,
                           say=lambda line: None)
    found.commands = commands
    return found, commands


def test_a_load_checks_the_silver_tables_its_target_lands_as_the_worker_before_it_submits_anything(tmp_path, monkeypatch):
    found, commands = landing_loader(tmp_path, monkeypatch)
    folder = capture(tmp_path / "c", "letters/a.json")

    result = found.load(capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])

    assert result["silver_tables"] == ["silver-letters.yaml"]
    assert [(duty, spec.rsplit("/", 1)[-1]) for duty, spec in commands.checked] == [("worker", "silver-letters.yaml")]
    assert commands.calls[0] == ("silver", "created")
    assert ("silver", "register") not in commands.calls and "migration" not in found.env


@pytest.mark.parametrize("held, words", [({"created": False, "same": False}, "is not in the store"),
                                         ({"created": True, "same": False}, "holds another spec")])
def test_a_load_creates_no_table_and_stops_when_one_it_lands_is_missing_or_differs(tmp_path, monkeypatch, held, words):
    found, commands = landing_loader(tmp_path, monkeypatch)
    commands.held = held

    with pytest.raises(loading.RunStopped, match=f"silver.invented_letters {words}.*A load creates no table.*deploy-silver"):
        found.load(capture=capture(tmp_path / "c", "letters/a.json"), capture_run="c", as_of="2026-10-25T00:00:00Z",
                   facts=[], run_files=[])
    assert commands.calls == [("silver", "created")]  # nothing registered, nothing submitted


def test_a_silver_table_with_no_spec_beside_the_rules_stops_the_load_before_any_command(tmp_path, monkeypatch):
    found, commands = landing_loader(tmp_path, monkeypatch, spec=False)

    with pytest.raises(loading.RunStopped, match="invented_letters .*no silver-\\*.yaml spec"):
        found.load(capture=capture(tmp_path / "c", "letters/a.json"), capture_run="c", as_of="2026-10-25T00:00:00Z",
                   facts=[], run_files=[])
    assert commands.calls == []


def test_a_target_that_lands_no_silver_checks_no_table(tmp_path, monkeypatch):
    commands = Recorded(processed={"letters/a.json"})
    found = loader(tmp_path, monkeypatch, commands)

    result = found.load(capture=capture(tmp_path / "c", "letters/a.json"), capture_run="c",
                        as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])

    assert result["silver_tables"] == [] and commands.checked == []


def test_a_run_of_a_target_at_grain_run_is_worked_by_one_command_and_never_driven_by_step(tmp_path, monkeypatch):
    """Bookkeeping holds such a run's start and completion only, so there is no step to drive: one command does
    the work and completes the run. A run a stopped load left open is worked again the same way."""
    class Worked(Recorded):
        def __call__(self, duty, *args):
            if args[:2] == ("rules", "run") and "--work-run-id" in args:
                self.calls.append(("work", args[args.index("--work-run-id") + 1]))
                assert args[args.index("--workers") + 1] == "3"  # the load's workers work a step's units at once
                return json.dumps({"run": {"state": "complete"}, "counts": {}})
            return super().__call__(duty, *args)

    commands = Worked(open_runs=[("old-1", "example", "by_letter", "running")])
    commands.workers = 3
    folder = capture(tmp_path / "c", "letters/a.json")
    found = loader(tmp_path, monkeypatch, commands)
    frozen = {"body": {"bookkeeping": {"targets": {"by_letter": {"grain": "run", "steps": [{"name": "read"}]}}}}}
    monkeypatch.setattr(loading, "Artifacts", lambda: type("Frozen", (), {"json": lambda self, ref: frozen})())

    result = found.load(capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])

    assert result["finished_open_runs"] == ["old-1"]
    assert [c for c in commands.calls if c[0] == "work"] == [("work", "old-1"), ("work", "new-1")]
    assert not [c for c in commands.calls if c[0] == "drive"]


def mastering_loader(tmp_path, monkeypatch, commands, *, silver=True):
    """A loader of the mastering target, on a stores folder with (or without) a silver login."""
    found = loader(tmp_path, monkeypatch, commands)
    if silver:
        found.env["worker"]["DATA_URL"] = "postgresql://invented_runtime:x@localhost/data"
    return found


def loaded(found, tmp_path, **options):
    return found.load(capture=capture(tmp_path / "c", "letters/a.json"), capture_run="c", as_of="2026-10-25T00:00:00Z",
                      facts=[], run_files=[], **options)


def test_a_load_that_mastered_records_builds_the_links_table_once_after_its_last_bundle(tmp_path, monkeypatch):
    commands = Recorded()
    result = loaded(mastering_loader(tmp_path, monkeypatch, commands), tmp_path)

    assert result["links"] == {"table": "relationship", "links": 3, "rows": 4, "waiting": {}}
    assert commands.calls.count(("silver", "links")) == 1 and commands.calls[-1] == ("silver", "links")
    assert commands.calls[-2] == ("silver", "created")  # the links table is checked before it is built, never created
    assert [str(spec).rsplit("/", 1)[-1] for _, spec in commands.checked[-5:]] == [
        "silver-relationship.yaml", "silver-relationship-evidence.yaml", "silver-relationship-path.yaml", "silver-master-binding.yaml",
        "silver-set-aside.yaml"]


def test_one_load_of_several_leaves_the_links_table_to_the_last_step(tmp_path, monkeypatch):
    commands = Recorded()
    result = loaded(mastering_loader(tmp_path, monkeypatch, commands), tmp_path, builds=False)

    assert result["links"] is None and ("silver", "links") not in commands.calls
    assert commands.prepared and all("--defer-builds" in args for args in commands.prepared)  # its derived tables too


def test_a_load_on_its_own_defers_no_build(tmp_path, monkeypatch):
    commands = Recorded()
    loaded(mastering_loader(tmp_path, monkeypatch, commands), tmp_path)

    assert commands.prepared and not any("--defer-builds" in args for args in commands.prepared)


def test_a_load_that_loaded_nothing_new_builds_no_links(tmp_path, monkeypatch):
    commands = Recorded(processed={"letters/a.json"})
    result = loaded(mastering_loader(tmp_path, monkeypatch, commands), tmp_path)

    assert result["links"] is None and ("silver", "links") not in commands.calls


def test_a_stores_folder_with_no_silver_login_builds_no_links_and_says_so(tmp_path, monkeypatch):
    commands, said = Recorded(), []
    found = mastering_loader(tmp_path, monkeypatch, commands, silver=False)
    found.say = said.append
    result = loaded(found, tmp_path)

    assert result["links"] is None and ("silver", "links") not in commands.calls
    assert "Links are not built: the stores folder has no silver login" in said


def test_a_target_that_masters_nothing_builds_no_links(tmp_path, monkeypatch):
    commands = Recorded()
    found = mastering_loader(tmp_path, monkeypatch, commands)
    found.target = "everything"
    assert found.build_links() is None and commands.calls == []


def test_a_plan_states_the_revision_the_load_would_give_so_it_can_be_compared_with_what_the_store_holds(tmp_path, monkeypatch):
    folder = capture(tmp_path / "c", "letters/a.json")
    assert loader(tmp_path, monkeypatch, Recorded()).plan(capture=folder, revision=7)["revision"] == 7
    assert loader(tmp_path, monkeypatch, Recorded()).plan(capture=folder)["revision"] == 0  # a capture that states no date, no revision given


def test_a_load_given_document_names_takes_only_those_and_none_of_them_means_no_bundle(tmp_path):
    folder = capture(tmp_path / "c", "letters/a.json", "letters/b.json", "numbers/1.json")

    assert loading.cut_bundles(READING, "by_letter", folder, only={"b.json"}) == [["letters/b.json"]]
    assert loading.cut_bundles(READING, "by_letter", folder, only={"letters/a.json"}) == [["letters/a.json"]]
    assert loading.cut_bundles(READING, "by_letter", folder, only={"z.json"}) == []


def test_a_named_document_the_target_does_not_read_stops_the_load_and_is_named(tmp_path, monkeypatch):
    commands = Recorded()
    found = loader(tmp_path, monkeypatch, commands)
    found.only = {"a.json", "1.json"}  # the target reads letters, never numbers

    with pytest.raises(loading.RunStopped, match="1.json"):
        found.cut(capture(tmp_path / "c", "letters/a.json", "numbers/1.json"))
