"""A load recovers its own unfinished work and refuses a blocked run."""

import json
from pathlib import Path

import pytest

from bezalel.rules import driving, loading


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
            self.checked.extend((duty, spec) for spec in args[2:])
            return json.dumps([{"table": "invented_letters", **self.held} for _ in args[2:]])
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
            states = {args[i + 1] for i, a in enumerate(args) if a == "--state"}
            self.listed = getattr(self, "listed", 0) + 1
            return json.dumps([{"run_id": r, "name": n, "target": t, "created_at": r, "state": s}
                               for r, n, t, s in self.open if s in states])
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


def test_a_load_lists_its_open_runs_in_one_command(tmp_path, monkeypatch):
    commands = Recorded(open_runs=[("old-1", "example", "by_letter", "waiting"), ("old-2", "example", "by_letter", "running")],
                        processed={"letters/a.json"})
    folder = capture(tmp_path / "c", "letters/a.json")

    loader(tmp_path, monkeypatch, commands).load(
        capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])

    assert commands.calls.count(("bookkeeping", "runs")) == 1


def test_a_delivery_whose_documents_are_all_loaded_checks_nothing_it_would_only_need_to_submit(tmp_path, monkeypatch):
    commands = Recorded(processed={"letters/a.json"})
    folder = capture(tmp_path / "c", "letters/a.json")

    result = loader(tmp_path, monkeypatch, commands).load(
        capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])

    assert result["bundles"][0]["new"] == 0
    asked = [c[:2] for c in commands.calls]
    assert ("silver", "created") not in asked and ("rules", "deploy") not in asked and ("rules", "register") not in asked
    assert asked.count(("bookkeeping", "runs")) == 1 and asked.count(("mdm", "prepare-capture")) == 1


def test_a_delivery_with_something_new_checks_tables_rules_and_registration_before_it_submits(tmp_path, monkeypatch):
    commands = Recorded(processed=set())
    folder = capture(tmp_path / "c", "letters/a.json")

    monkeypatch.setattr(loading, "silver_specs", lambda *target: [Path("silver-letters.yaml")])  # a target that writes a table
    loader(tmp_path, monkeypatch, commands).load(
        capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])

    asked = [c[:2] for c in commands.calls]
    submitted = asked.index(("rules", "run"))
    for before in (("silver", "created"), ("rules", "deploy"), ("rules", "register")):
        assert asked.count(before) == 1 and asked.index(before) < submitted


def test_rules_that_are_not_deployed_stop_a_delivery_with_something_new_before_it_submits(tmp_path, monkeypatch):
    commands = Recorded(processed=set())
    commands.deployed = False
    folder = capture(tmp_path / "c", "letters/a.json")

    with pytest.raises(driving.RunStopped):
        loader(tmp_path, monkeypatch, commands).load(
            capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])
    assert ("rules", "run") not in [c[:2] for c in commands.calls]


def test_a_target_that_prepares_is_checked_before_its_preparation_writes(tmp_path, monkeypatch):
    commands = Recorded(processed={"letters/a.json"})  # nothing new: only the preparation would write
    commands.deployed = False
    folder = capture(tmp_path / "c", "letters/a.json")
    found = loader(tmp_path, monkeypatch, commands)
    found.reading = {**READING, "bookkeeping": {"targets": {"by_letter": {
        **READING["bookkeeping"]["targets"]["by_letter"], "preparation": [{"method": "invented", "options": {}}]}}}}
    prepared = []
    monkeypatch.setattr(loading, "prepare_load", lambda **given: prepared.append(given) or [])

    with pytest.raises(driving.RunStopped):
        found.load(capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])
    assert prepared == []


def test_a_refused_check_stops_every_bundle_after_asking_once(tmp_path, monkeypatch):
    commands = Recorded(processed=set())
    commands.deployed = False
    folder = capture(tmp_path / "c", "letters/a.json", "letters/b.json", "letters/c.json", "letters/d.json")  # two bundles

    with pytest.raises(driving.RunStopped):
        loader(tmp_path, monkeypatch, commands).load(
            capture=folder, capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])
    asked = [c[:2] for c in commands.calls]
    assert (asked.count(("rules", "deploy")), asked.count(("mdm", "prepare-capture"))) == (1, 1)


def stopped_bundle(tmp_path, name="bundle-001-old"):
    bundle = tmp_path / "m" / "load" / "example" / "by_letter" / "2026-10-24T000000" / name
    (bundle / "manifest").mkdir(parents=True)
    (bundle / "documents.json").write_text("[]")
    (bundle / "manifest" / "inputs.json").write_text("{}")
    return bundle


def test_a_load_that_succeeds_removes_no_bundle_but_its_own(tmp_path, monkeypatch):
    """Another load of the same source and target may be loading it now (`concurrent: true`), or a run left as it is may need it."""
    another = stopped_bundle(tmp_path)

    loader(tmp_path, monkeypatch, Recorded()).load(
        capture=capture(tmp_path / "c", "letters/a.json"), capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])

    assert (another / "documents.json").exists() and (another / "manifest" / "inputs.json").exists()


class Runs:
    """Bookkeeping's answer to a cleanup: the runs in each state, and the input manifest each was submitted with."""

    def __init__(self, held):
        self.held = held

    def __call__(self, duty, *args):
        asked = {args[i + 1] for i, word in enumerate(args) if word == "--state"}
        return json.dumps([{"run_id": state} for state in self.held if state in asked])

    def status(self, run_id):
        return {"run": {"submission": {"inputs": {"uri": (self.held[run_id] / "manifest" / "inputs.json").as_uri()}}}}


def test_a_stopped_bundle_is_released_only_when_no_unfinished_run_reads_it_and_keeps_its_check_counts(tmp_path):
    """A released bundle holds no `documents.json`: clean.sh empties it but for its check counts, which the catalog may still need."""
    held = {state: stopped_bundle(tmp_path, f"bundle-{state}") for state in ("running", "waiting", "blocked", "complete", "abandoned")}
    (held["complete"] / "manifest" / "quality-run-1.json").write_text("{}")  # its load died once the run was complete
    never_submitted = stopped_bundle(tmp_path, "bundle-prepared")

    released, kept = loading.release_stopped(tmp_path / "m", Runs(held))

    assert {state for state, bundle in held.items() if (bundle / "documents.json").exists()} == {"running", "waiting", "blocked"}
    assert not (never_submitted / "documents.json").exists() and (released, kept) == (3, 3)
    assert (held["complete"] / "manifest" / "quality-run-1.json").exists()


def test_no_stopped_bundle_is_released_when_bookkeeping_does_not_answer_or_may_have_more_runs(tmp_path):
    bundle = stopped_bundle(tmp_path)

    def refuse(duty, *args):
        raise driving.RunStopped("invented")
    with pytest.raises(driving.RunStopped):
        loading.release_stopped(tmp_path / "m", refuse)
    with pytest.raises(driving.RunStopped, match="more"):
        loading.release_stopped(tmp_path / "m", lambda duty, *args: json.dumps([{"run_id": str(n)} for n in range(1000)]))
    assert (bundle / "documents.json").exists()


def test_a_load_that_stops_leaves_every_bundle_to_resume(tmp_path, monkeypatch):
    stopped = stopped_bundle(tmp_path)
    commands = Recorded(open_runs=[("old-1", "example", "by_letter", "waiting")])

    def refuse(run_id, steps):
        raise driving.RunStopped("invented")
    commands.drive = refuse
    with pytest.raises(driving.RunStopped):
        loader(tmp_path, monkeypatch, commands).load(
            capture=capture(tmp_path / "c", "letters/a.json"), capture_run="capture-1", as_of="2026-10-25T00:00:00Z", facts=[], run_files=[])
    assert stopped.exists()


# Each bundle of one delivery publishes at its own revision step: a subject two bundles both hold (a security many filers
# report) is two publications in order, never one revision with two contents.

def test_each_bundle_of_a_delivery_is_given_its_own_revision_step(tmp_path, monkeypatch):
    recorded = Recorded()
    loader(tmp_path, monkeypatch, recorded).load(
        capture=capture(tmp_path / "c", "letters/a.json", "letters/b.json", "letters/c.json"), capture_run="capture-1",
        as_of="2026-10-25T00:00:00Z", facts=[], run_files=[], revision=7000, bundle_step=10)
    assert recorded.revisions == ["7000", "7010"]


def test_a_delivery_with_no_step_gives_every_bundle_its_revision(tmp_path, monkeypatch):
    recorded = Recorded()
    loader(tmp_path, monkeypatch, recorded).load(
        capture=capture(tmp_path / "c", "letters/a.json", "letters/b.json", "letters/c.json"), capture_run="capture-1",
        as_of="2026-10-25T00:00:00Z", facts=[], run_files=[], revision=7000)
    assert recorded.revisions == ["7000", "7000"]


def test_a_document_loaded_by_name_keeps_the_step_of_its_bundle_in_the_whole_delivery(tmp_path, monkeypatch):
    recorded = Recorded()
    made = loader(tmp_path, monkeypatch, recorded)
    made.only = {"letters/c.json"}
    made.load(capture=capture(tmp_path / "c", "letters/a.json", "letters/b.json", "letters/c.json"), capture_run="capture-1",
              as_of="2026-10-25T00:00:00Z", facts=[], run_files=[], revision=7000, bundle_step=10)
    assert recorded.revisions == ["7010"]


def test_the_plan_names_the_highest_revision_its_bundles_publish_at(tmp_path, monkeypatch):
    found = loader(tmp_path, monkeypatch, Recorded()).prerequisites(
        capture=capture(tmp_path / "c", "letters/a.json", "letters/b.json", "letters/c.json"), revision=7000, bundle_step=10)
    assert (found["revision"], found["last_revision"]) == (7000, 7010)


@pytest.mark.parametrize("state", ["running", "blocked"])
def test_a_load_leaves_a_run_of_another_delivery_to_that_deliverys_load(tmp_path, monkeypatch, state):
    """Parts of one source load side by side, and each has its own deliveries. A sibling's open run is under way, not left over."""
    commands = Recorded(open_runs=[("mine-1", "example", "by_letter", "running"), ("forced-1", "example", "by_letter", "waiting"),
                                   ("sibling-1", "example", "by_letter", state)], processed={"letters/a.json"})
    named = {"mine-1": "capture-1", "forced-1": "capture-1+force-20261025000000", "sibling-1": "capture-2"}
    found = loader(tmp_path, monkeypatch, commands)
    status, rules = commands.status, loading.Artifacts().json({})
    monkeypatch.setattr(commands, "status", lambda run_id: (lambda held: held["run"]["submission"]["inputs"].update(run=run_id) or held)(status(run_id)))
    monkeypatch.setattr(loading, "Artifacts", lambda: type("Frozen", (), {
        "json": lambda self, ref: {"capture": named[ref["run"]]} if "run" in ref else rules})())

    result = found.load(capture=capture(tmp_path / "c", "letters/a.json"), capture_run="capture-1", as_of="2026-10-25T00:00:00Z",
                        facts=[], run_files=[])

    assert sorted(result["finished_open_runs"]) == ["forced-1", "mine-1"]
    assert result["left_as_they_are"] == {"sibling-1": "of another delivery (capture-2)"}
