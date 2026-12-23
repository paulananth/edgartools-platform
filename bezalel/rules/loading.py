"""`bezalel load`: load a captured delivery through one source's target (ticket 136).

One command for every source and target, with nothing named after either:

1. Finish first: a run of this source and target that is still running or waiting
   is driven to the end before anything new is submitted. A run that cannot be finished
   (its retry fails, or its prepared files are not on this machine) is named and left as
   it is: a replacement needs a new run, and the Change Journal, which holds only what
   was verified, loads its documents again.
2. The documents are the capture's receipts the target reads: those matching its
   first step's `files` pattern (all of them when it names none).
3. They are cut into bundles of the source's `execution.max_artifacts`. Each bundle
   is prepared (`mdm prepare-capture`: the Change Journal leaves out what is already
   processed under these rules), submitted (`rules run`) and driven to `complete`,
   `--bundles` at once: bundles of one target are one wave, not a queue.

Stopping is safe: run the same command again and it carries on where it stopped.
"""

from __future__ import annotations

import argparse
import contextlib
import fnmatch
import json
import re
import shutil
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlparse


from bezalel.bookkeeping.clean.artifacts import Artifacts
from bezalel.control_contract import digest
from bezalel.mdm import raw_capture
from bezalel.mdm.evidence import held_fact, instant, utc

from . import files
from bezalel.database_connections import configured

from .driving import Commands, RunStopped, duties, manifest_root, run_steps
from .preparation import prepare_load

OPEN = ("running", "waiting")


def set_aside(source: str) -> dict[str, str]:
    """{the document's sha256: why} for each document the source's inputs leave out of every load (`set_aside`): one its provider
    filed broken. It is named by its content, so the document filed again whole is loaded."""
    path = files.sources_root() / source / files.INPUTS
    held = (files.load(path).get("set_aside") or {}) if path.is_file() else {}
    for sha256, why in held.items():
        if not re.fullmatch(r"[0-9a-f]{64}", str(sha256)) or not isinstance(why, str) or not why.strip():
            raise RunStopped(f"{source}: `set_aside` in {files.INPUTS} takes a document's sha256 and the reason it is left out")
    return held


def documents(reading: dict, target: str, capture: Path) -> list[str]:
    """The capture's receipt keys the target's first step reads, in key order."""
    steps = reading["bookkeeping"]["targets"][target]["steps"]
    pattern = (steps[0].get("input") or {}).get("files", "*") if steps else "*"
    _, receipts = raw_capture.receipts(capture)
    return sorted(key for key in receipts if fnmatch.fnmatchcase(key, pattern))


def shared_documents(reading: dict, target: str, capture: Path) -> list[str]:
    """The capture's receipt keys that steps with `input.always` read in every bundle (an exchange catalog)."""
    patterns = [(step.get("input") or {})["files"] for step in reading["bookkeeping"]["targets"][target]["steps"]
                if (step.get("input") or {}).get("always")]
    _, receipts = raw_capture.receipts(capture)
    return sorted(key for key in receipts if any(fnmatch.fnmatchcase(key, p) for p in patterns))


def cut_bundles(reading: dict, target: str, capture: Path, only: set[str] | None = None,
                without: set[str] = frozenset()) -> list[tuple[int, list[str]]]:
    """The target's documents in bundles of the source's limit, each with its number in the whole delivery; each bundle also
    holds the shared documents, which count in its size. With `only`, a document is taken when it names its key or its file
    name, and keeps the number of its bundle in the whole delivery, so it publishes at that bundle's revision step; one in
    `without` never is taken."""
    shared = [key for key in shared_documents(reading, target, capture) if key not in without]
    size = reading["execution"]["max_artifacts"] - len(shared)
    if shared and size < 1:
        raise RunStopped(f"A bundle of {reading['execution']['max_artifacts']} cannot hold the {len(shared)} shared "
                         "documents every bundle reads and one more")
    mine = [key for key in documents(reading, target, capture) if key not in shared and key not in without]
    named = [(number, [key for key in part if only is None or key in only or key.rsplit("/", 1)[-1] in only])
             for number, part in enumerate(bundles(mine, size), 1)]
    return [(number, sorted([*part, *shared])) for number, part in named if part]


def bundles(keys: list[str], size: int) -> list[list[str]]:
    """The documents in bundles of at most `size`, in key order."""
    if size < 1:
        raise RunStopped("A bundle holds at least one document")
    return [keys[start:start + size] for start in range(0, len(keys), size)]


def missing_here(ref: dict) -> bool:
    """Whether a frozen reference names a file of this machine's disk that is not on it."""
    location = urlparse(ref["uri"])
    return location.scheme == "file" and not Path(unquote(location.path)).is_file()


def target_of(source: str, target: str) -> dict:
    reading = files.source(source)
    if target not in ((reading.get("bookkeeping") or {}).get("targets") or {}):
        raise RunStopped(f"{source} declares no `{target}` target: see the targets in sources/{source}/source.yaml")
    return reading


def silver_specs(source: str, reading: dict, target: str) -> list[Path]:
    """The spec file of each silver table the target writes: `silver-*.yaml` beside the source's rules, or in
    `rules/silver` when several sources share the table, whose `table` a silver step names."""
    steps = reading["bookkeeping"]["targets"][target]["steps"]
    wanted = [((step.get("input") or {}).get("keys") or {}).get("silver") for step in steps
              if step.get("operation") in ("silver.land", "silver.derive")]
    held = {}
    for path in [*sorted((files.sources_root() / source).glob("silver-*.yaml")),
                 *sorted((files.ROOT / "silver").glob("silver-*.yaml"))]:
        held[(files.load(path) or {}).get("table")] = path
    missing = sorted(table for table in wanted if table and table not in held)
    if missing:
        raise RunStopped(f"{source} {target} lands silver table(s) {', '.join(missing)} with no silver-*.yaml spec "
                         f"in sources/{source}")
    return [held[table] for table in dict.fromkeys(wanted) if table]


# What `mdm prepare-capture` writes into a bundle's manifest folder for the run to read; the rest of the folder is the run's unit outputs.
PREPARED = ("inputs", "prepare")


def quality_line(answer: dict) -> str:
    """What the run's check counts say: the registered rules with no result, and each rule of a Certified dataset that fails."""
    text = "  quality results kept"
    if answer.get("note"):
        text += f" ({answer['note']})"
    if answer.get("missing"):
        text += f"; no result for {len(answer['missing'])} registered rule(s): {', '.join(answer['missing'][:5])}"
    for name in answer.get("certified_missing") or []:
        text += f"\n  CERTIFIED dataset rule has no result: {name}"
    for item in answer.get("certified_failing") or []:
        text += (f"\n  CERTIFIED dataset rule failing: {item['rule']} ({item['failure_action']}), "
                 f"{item['rows_failed']} row(s)")
    return text


def bundle_of(run: dict) -> Path:
    """The bundle folder a run was prepared in: <bundle folder>/manifest/<input manifest>."""
    return Path(unquote(urlparse(run["submission"]["inputs"]["uri"]).path)).parent.parent


def release_stopped(root: Path, commands) -> tuple[int, int]:
    """Release each bundle a stopped load left under the manifest folder (it still holds `documents.json`) whose run is not running,
    waiting or blocked in Bookkeeping; the counts released and kept. A released bundle holds no `documents.json`, so clean.sh empties it
    but for its check counts, as it does a verified one. Called when no load runs: a bundle being prepared has no run yet. Nothing is
    released unless Bookkeeping named every unfinished run."""
    limit = 1000
    unfinished = json.loads(commands("worker", "bookkeeping", "runs", *(a for state in ("blocked", *OPEN) for a in ("--state", state)),
                                     "--limit", str(limit)))
    if len(unfinished) >= limit:
        raise RunStopped(f"Bookkeeping may hold more than {limit} unfinished runs: no stopped bundle was released")
    needed = {bundle_of(commands.status(str(run["run_id"]))["run"]).resolve() for run in unfinished}
    stopped = [documents.parent for documents in root.glob("load/*/*/*/bundle-*/documents.json")]
    kept = [bundle for bundle in stopped if bundle.resolve() in needed]
    for bundle in stopped:
        if bundle not in kept:
            (bundle / "documents.json").unlink()
    return len(stopped) - len(kept), len(kept)


def release_stopped_of(stores: Path) -> tuple[int, int]:
    """`release_stopped` on the manifest folder and the Bookkeeping that one stores folder names."""
    env = duties(stores)
    root = manifest_root(env)
    commands = Commands(env, (root / "reports").as_uri(), deadline=time.monotonic() + 600, log=stores / "load-errors.log")
    try:
        return release_stopped(root, commands)
    finally:
        commands.close()


class Loader:
    """One source's target over one capture, on the stores one environment folder names."""

    def __init__(self, *, source: str, target: str, stores: Path, workers: int, minutes: float, at_a_time: int = 1,
                 say=lambda line: print(line, file=sys.stderr, flush=True),
                 only: set[str] | None = None):
        if at_a_time < 1:
            raise RunStopped("At least one bundle at a time")
        self.source, self.target, self.say, self.at_a_time = source, target, say, at_a_time
        self.only = only
        self.reading = target_of(source, target)
        self.runtimes: dict[str, str] = {}
        self.capture_run: str | None = None  # the delivery `load` is given; a prerequisite check names none
        env = self.env = duties(stores)
        lands = [step["name"] for step in self.reading["bookkeeping"]["targets"][target]["steps"]
                 if step.get("operation") in ("silver.land", "silver.derive")]
        bare = [duty for duty in ("worker",) if lands and not configured("silver", env[duty])]
        if bare:
            raise RunStopped(f"{source} {target} lands silver (steps {', '.join(lands)}) but the {' and '.join(bare)} "
                             f"env file has no silver login: start the stores with infra/scripts/local-test-stores.py up <name>")
        self.root = manifest_root(env) / "load" / source / target
        self.commands = Commands(env, (self.root / "reports").as_uri(), deadline=time.monotonic() + minutes * 60,
                                 log=stores / "load-errors.log", workers=workers)

    def close(self) -> None:
        self.commands.close()

    def created(self, specs: list[Path]) -> list[str]:
        """Each silver table this load writes is in the store with the spec the rules hold, or the load stops before
        anything is submitted, naming every table that is not, not the first. A load creates no table: tables are
        created once, when the store is set up."""
        if not specs:  # a target of master data alone, and `silver created` answers for at least one table
            return []
        refused = []
        answers = json.loads(self.commands("worker", "silver", "created", *(str(spec) for spec in specs)))  # one command for all
        for spec, held in zip(specs, answers):
            if not held["created"] or not held["same"]:
                state = "holds another spec than" if held["created"] else "is not in the store for"
                refused.append(f"silver.{held['table']} {state} {spec.name}")
        if refused:
            raise RunStopped(
                "; ".join(refused) + ". A load creates no table: create or record each once at store setup, as the "
                "silver owner (bash infra/scripts/deploy-silver.sh <stores>, or bezalel silver register <spec> "
                "--runtime-role <runtime login>)")
        return [spec.name for spec in specs]

    def mine(self, *states: str) -> list[dict]:
        """This source and target's runs in any of the states, from one listing."""
        listed = json.loads(self.commands("worker", "bookkeeping", "runs", *(a for state in states for a in ("--state", state)),
                                          "--limit", "1000"))
        return [r for r in listed if (r.get("name"), r.get("target")) == (self.source, self.target)]

    def runtime(self, profile: str) -> str:
        """This checkout's worker runtime digest for a profile, the one a run pins on first use."""
        if profile not in self.runtimes:
            self.runtimes[profile] = json.loads(self.commands("worker", "workers", "describe", profile))["runtime"]
        return self.runtimes[profile]

    def another_delivery(self, submission: dict) -> str | None:
        """The delivery a run belongs to when it is not this load's: that delivery's own load finishes it, and may be doing so beside
        this one. A forced load's run belongs to the delivery it publishes again."""
        if self.capture_run is None or missing_here(submission["inputs"]):
            return None
        named = (Artifacts().json(submission["inputs"]).get("capture") or self.capture_run).split("+force-")[0]
        return None if named == self.capture_run else named

    def open_runs(self) -> tuple[list[str], dict[str, str]]:
        """Runs of this source, target and delivery to finish first, oldest first, and the runs left as they
        are, each with why. A blocked run under the rules as they are stops the load: its
        documents would otherwise be submitted again. A blocked run under other rules, or
        an open run this checkout cannot finish (pinned to other worker code, or its prepared files
        are not on this machine), stays as it is: the Change Journal loads its documents again in a
        new run."""
        active = digest(self.reading)[:12]  # the version a run of the files as they are would carry
        left = {}
        found = self.mine("blocked", *OPEN)
        for run in (r for r in found if r["state"] == "blocked"):
            submission = self.commands.status(str(run["run_id"]))["run"]["submission"]
            version = submission.get("rule_version")
            if other := self.another_delivery(submission):
                left[str(run["run_id"])] = f"of another delivery ({other})"
                continue
            if version == active:
                raise RunStopped(f"Run {run['run_id']} of {self.source} {self.target} is blocked: read "
                                 f"bookkeeping status {run['run_id']}, and recover it (bookkeeping RECOVERY.md) "
                                 "before loading more")
            left[str(run["run_id"])] = f"blocked under other rules ({version})"
        unfinished = []
        for run in sorted((r for r in found if r["state"] in OPEN), key=lambda r: str(r["created_at"])):
            held = self.commands.status(str(run["run_id"]))["run"]
            if delivery := self.another_delivery(held["submission"]):
                left[str(run["run_id"])] = f"of another delivery ({delivery})"
                continue
            pinned = held.get("runtimes") or {}
            other = sorted(p for p, digest in pinned.items() if digest != self.runtime(p))
            if other:
                left[str(run["run_id"])] = f"pinned to other worker code ({', '.join(other)})"
            elif any(missing_here(held["submission"][name]) for name in ("rules", "inputs")):
                left[str(run["run_id"])] = "its prepared files are not on this machine"
            else:
                unfinished.append(str(run["run_id"]))
        return unfinished, left

    def drive(self, run_id: str) -> dict:
        """Drive a run by the steps it was frozen with, which a later rules version cannot change."""
        submission = self.commands.status(run_id)["run"]["submission"]
        body = Artifacts().json(submission["rules"])["body"]
        began = time.monotonic()
        if body["bookkeeping"]["targets"][self.target].get("grain") == "run":
            # Bookkeeping holds this run's start and completion only: one process does its steps and completes it. It names
            # this load's capture run, so the scheduler counts it with its part even once this driver is gone.
            final = json.loads(self.commands("worker", "rules", "run", "--source", self.source, "--target",
                                             self.target, "--work-run-id", run_id, "--workers",
                                             str(self.commands.workers), "--capture-run", self.capture_run))
        else:
            final = self.commands.drive(run_id, run_steps(body, self.target))
        state = final["run"]["state"]
        if state != "complete":
            raise RunStopped(f"Run {run_id} ended {state}, not complete; its checks: {final['run'].get('checks')}")
        self.say(f"  run {run_id} complete in {round((time.monotonic() - began) / 60, 1)} min")
        if final.get("quality"):
            self.say(quality_line(final["quality"]))
        return final

    def remove_files(self, run_id: str) -> None:
        """A complete run's bundle folder, when this source and target's folder on this disk holds it."""
        where = bundle_of(self.commands.status(run_id)["run"])
        if where.name.startswith("bundle-") and where.parent.parent == self.root.resolve():
            self.keep_receipts(where)

    @staticmethod
    def keep_receipts(where: Path) -> None:
        """A verified bundle's folder without its prepared files (the document list, the prepared inputs and records): every unit
        output stays, since the run's quality evidence reads the merge and land receipts among them."""
        for path in where.iterdir():
            if path.name != "manifest":
                if path.is_dir():
                    shutil.rmtree(path, ignore_errors=True)
                else:
                    path.unlink(missing_ok=True)
        for name in PREPARED:
            shutil.rmtree(where / "manifest" / name, ignore_errors=True)

    def bundle(self, number: int, total: int, keys: list[str], *, folder: Path, capture: Path, capture_run: str,
               as_of: str, revision: int, extra: list[str], before_submit=lambda: None) -> dict:
        """Prepare one bundle, then submit and drive it unless every document is loaded already. `before_submit` runs once
        a bundle has something to submit, and before anything is."""
        folder.mkdir(parents=True, exist_ok=True)
        # A folder of its own: a forced load keeps one `--as-of` for every process, and no run's file is written over.
        where = Path(tempfile.mkdtemp(prefix=f"bundle-{number:03d}-", dir=folder))
        (where / "documents.json").write_text(json.dumps(keys))
        prepared = json.loads(self.commands(
            "worker", "mdm", "prepare-capture", "--source", self.source, "--target", self.target,
            "--capture", str(capture), "--documents", str(where / "documents.json"), "--capture-run", capture_run,
            "--as-of", as_of, "--revision", str(revision), "--output", str(where / "manifest"), *extra))
        fresh = prepared["scope"]["documents"]
        entry = {"bundle": number, "documents": len(keys), "new": fresh, "run_id": None}
        if prepared["manifest"] is None:
            self.say(f"Bundle {number}/{total}: all {len(keys)} documents already loaded")
            shutil.rmtree(where)
            return entry
        self.say(f"Bundle {number}/{total}: {fresh} of {len(keys)} documents to load")
        before_submit()
        submitted = json.loads(self.commands(
            "worker", "rules", "run", "--source", self.source, "--target", self.target,
            "--input-manifest", prepared["manifest"]["uri"], "--input-sha256", prepared["manifest"]["sha256"]))
        entry["run_id"] = str(submitted["run"]["run_id"])
        entry["counts"] = self.drive(entry["run_id"]).get("counts")
        # Verified complete: the capture keeps the bytes, so the prepared files go and the receipts stay.
        # A run that stops raises above and keeps them all, to resume.
        self.keep_receipts(where)
        return entry

    def at_once(self, work: list[tuple[str, object]]) -> list:
        """Each named piece of work (a function of no arguments), `self.at_a_time` at once, results in
        order. A piece that stops does not stop the others. Once the deadline has passed, a piece
        not yet started is not started. Every stop and every piece not started is named at the end."""
        late = []

        def guarded(name, piece):
            if time.monotonic() >= self.commands.deadline:
                late.append(name)
                return None
            try:
                return piece()
            except Exception as error:  # one piece's failure, named; the others go on
                return RunStopped(f"{name}: {error}")
        with ThreadPoolExecutor(self.at_a_time) as pool:
            done = list(pool.map(lambda named: guarded(*named), work))
        stopped = [str(d) for d in done if isinstance(d, RunStopped)]
        if late:
            stopped.append(f"the deadline passed before {len(late)} started ({', '.join(sorted(late))})")
        if stopped:
            raise RunStopped(f"{len(stopped)} of {len(done)} did not finish: " + " | ".join(stopped))
        return done

    def cut(self, capture: Path) -> list[list[str]]:
        """The capture's documents this target reads, in bundles of the source's limit: the named ones, if any are."""
        return [keys for _, keys in self.numbered(capture)]

    def numbered(self, capture: Path) -> list[tuple[int, list[str]]]:
        """`cut`, each bundle with its number in the whole delivery."""
        aside = set_aside(self.source)
        _, receipts = raw_capture.receipts(capture)
        taken = {*documents(self.reading, self.target, capture), *shared_documents(self.reading, self.target, capture)}
        without = {key: aside[receipts[key]] for key in sorted(taken) if receipts[key] in aside}
        for key, why in without.items():
            self.say(f"Set aside: {key}: {why}")
        cut = cut_bundles(self.reading, self.target, capture, self.only, set(without))
        if self.only is not None:
            for key, why in without.items():
                if key in self.only:
                    raise RunStopped(f"{key} is set aside: {why}")
            read = {name for _, part in cut for key in part for name in (key, key.rsplit("/", 1)[-1])}
            if unread := sorted(self.only - read):
                raise RunStopped(f"{self.source} {self.target} reads no document of this capture named {', '.join(unread)}")
        return cut

    def prerequisites(self, *, capture: Path, facts: list[str] | None = None, revision: int | None = None,
                      bundle_step: int = 0) -> dict:
        """What `load` would do, read-only: no bundle is prepared, no run submitted or driven. The runs it
        would finish, the runs it would leave and why (their documents then load again in new runs), a
        blocked run that would stop it, the documents and bundles, and the revision the load would give them (the one it
        is given, else the delivery's date) and the highest its bundles step up to, so a prerequisite check can be compared
        with the revisions the store holds."""
        found = {"source": self.source, "target": self.target, "blocked": None}
        try:
            found["finishable_runs"], found["left_as_they_are"] = self.open_runs()
        except RunStopped as stopped:
            # The blocked run stopped the listing: the other runs are unknown (None), not none.
            found["blocked"], found["finishable_runs"], found["left_as_they_are"] = str(stopped), None, None
        cut = self.numbered(capture)
        found.update(documents=len({k for _, b in cut for k in b}), bundle_size=self.reading["execution"]["max_artifacts"],
                    bundles=len(cut), revision=self.delivery(capture, facts or [], revision)[1])
        found["last_revision"] = found["revision"] + (max((number for number, _ in cut), default=1) - 1) * bundle_step
        preparation = self.reading["bookkeeping"]["targets"][self.target].get("preparation")
        if preparation:
            found["preparation"] = preparation
        return found

    def build_links(self) -> dict | None:
        """The links table, built whole once this load's merges are done: any newly mastered record can be the end a
        stored link waited for. A target that masters nothing builds none; neither does a stores folder with no
        silver login, and the load says so."""
        steps = self.reading["bookkeeping"]["targets"][self.target]["steps"]
        if not any(step.get("operation") == "mastering.merge" for step in steps):
            return None
        if not configured("silver", self.env["worker"]):
            self.say("Links are not built: the stores folder has no silver login")
            return None
        self.created([files.ROOT / "silver" / f"silver-{table}.yaml"
                      for table in ("relationship", "relationship-evidence", "relationship-path", "master-binding", "held-back-identifier")])
        built = json.loads(self.commands("worker", "silver", "links"))
        self.say(f"Links built: {built['links']} links in {built['rows']} rows")
        return built

    def delivery(self, capture: Path, facts: list[str], revision: int | None) -> tuple[list[str], int]:
        """The run's facts and revision with what the capture states of its delivery: the date read from its
        file names fills the fact the target names, and orders the publication (a later delivery is a later
        revision) unless a revision is given. A date typed against the capture's own stops the load."""
        from bezalel.bookkeeping.clean.config import Blocked, delivery_date

        try:
            stated, fact = delivery_date(self.reading["bookkeeping"]["targets"][self.target],
                                         raw_capture.receipts(capture)[1])
        except Blocked as blocked:
            raise RunStopped(str(blocked)) from None
        if stated is None:
            return facts, revision or 0
        if fact is not None:
            value = f"{fact}={stated.isoformat()}T00:00:00+00:00"
            typed = [given for given in facts if given.split("=", 1)[0] == fact]
            if typed not in ([], [value]):
                raise RunStopped(f"The capture states {value}; do not give {typed[0]}")
            facts = [*facts, *([] if typed else [value])]
        revision = stated.toordinal() if revision is None else revision
        self.say(f"Delivery of {stated.isoformat()}, read from the capture: revision {revision}")
        return facts, revision

    def require_deployed_rules(self) -> None:
        """A load registers no merge rule: it stops, before it changes anything, unless the rules files' policy is deployed."""
        if not json.loads(self.commands("governance", "rules", "deploy", "--check"))["deployed"]:
            raise RunStopped("The merge rules of these files are not deployed: deploy the rules first (`rules deploy`)")

    def load(self, *, capture: Path, capture_run: str, as_of: str, facts: list[str], run_files: list[str],
             revision: int | None = None, force: bool = False, builds: bool = True, bundle_step: int = 0) -> dict:
        result = {"source": self.source, "target": self.target, "finished_open_runs": [], "bundles": []}
        self.capture_run = capture_run
        facts, revision = self.delivery(capture, facts, revision)
        result["silver_tables"], result["registered"] = [], {}
        checked, answer = threading.Lock(), []  # the answer, asked once: None when ready, else the error that refused the load

        def ready() -> None:
            """What a load needs before it writes anything, asked once, and only when there is something to write: each silver table is
            in the store with the spec the rules hold, the rules files' policy is deployed (`created` only checks the tables; nothing is
            written before this stops the load), and this source's Dataset Contracts are registered in MDM. A load registers no merge
            rule: the policy must already be deployed (`rules deploy`). A delivery whose documents are all loaded, and whose target
            prepares nothing, writes nothing and asks none of it. A refusal stops every bundle, asked once."""
            with checked:
                if not answer:
                    try:
                        result["silver_tables"] = self.created(silver_specs(self.source, self.reading, self.target))
                        self.require_deployed_rules()
                        result["registered"] = json.loads(self.commands("governance", "rules", "register", "--no-policy", "--source", self.source))
                        answer.append(None)
                    except Exception as error:
                        answer.append(error)
            if answer[0] is not None:
                raise answer[0]
        unfinished, result["left_as_they_are"] = self.open_runs()
        if unfinished:
            ready()
        for run_id, why in result["left_as_they_are"].items():
            self.say(f"Run {run_id} is left as it is: {why}")
        for run_id in unfinished:
            self.say(f"Finishing run {run_id}, left open before")
        result["finished_open_runs"] = []

        def finish(run_id: str) -> None:
            """Proceed past a failed replay only when Bookkeeping confirms the run is abandoned."""
            try:
                self.drive(run_id)
            except RunStopped as stopped:
                if self.commands.status(run_id)["run"]["state"] != "abandoned":
                    raise
                result["left_as_they_are"][run_id] = f"abandoned: {stopped}"
                self.say(f"Run {run_id} was abandoned: {stopped}")
            else:
                result["finished_open_runs"].append(run_id)
                self.remove_files(run_id)
        self.at_once([(f"run {run_id}", lambda run_id=run_id: finish(run_id)) for run_id in unfinished])
        result["finished_open_runs"] = [run_id for run_id in unfinished if run_id in result["finished_open_runs"]]
        if self.reading["bookkeeping"]["targets"][self.target].get("preparation"):
            ready()  # a target's preparation writes the stores
        result["preparation"] = prepare_load(reading=self.reading, target=self.target, capture=capture,
                                              folder=self.root / "preparation", facts=facts, as_of=as_of,
                                              deadline=self.commands.deadline, say=self.say,
                                              environment=self.env["worker"])
        cut = self.numbered(capture)
        self.say(f"{self.source} {self.target}: {sum(len(b) for _, b in cut)} documents in {len(cut)} bundles, "
                 f"{self.at_a_time} at once")
        extra = [*(a for fact in facts for a in ("--fact", fact)), *(a for f in run_files for a in ("--file", f))]
        if not builds:
            extra.append("--defer-builds")
        if force:
            # Force publish (operator, 2026-11-10): ignore the Change Journal and process every document of the source
            # again, as a new publication of this capture run; the journal records the run as forced.
            capture_run = f"{capture_run}+force-{instant(as_of):%Y%m%d%H%M%S}"
            extra.append("--all")
            self.say(f"Force publish: every document of {self.source} is processed again as run {capture_run}")
        folder = self.root / as_of.replace(":", "")
        def bundle(number: int, step: int, keys: list[str]) -> dict:
            if answer and answer[0] is not None:  # a refused load prepares no further bundle
                raise answer[0]
            return self.bundle(number, len(cut), keys, folder=folder, capture=capture, capture_run=capture_run,
                               as_of=as_of, revision=revision + (step - 1) * bundle_step, extra=extra,
                               before_submit=ready)
        result["bundles"] = self.at_once([
            (f"bundle {number}", lambda number=number, step=step, keys=keys: bundle(number, step, keys))
            for number, (step, keys) in enumerate(cut, 1)])
        with contextlib.suppress(OSError):
            folder.rmdir()  # every bundle verified: nothing of this load is left on disk
        self.say(f"Done: {sum(b['new'] for b in result['bundles'])} documents loaded, "
                 f"{sum(b['documents'] - b['new'] for b in result['bundles'])} already loaded before")
        changed = result["finished_open_runs"] or any(b["new"] for b in result["bundles"])
        result["links"] = self.build_links() if builds and changed else None
        return result


def _held(facts: list[str] | None) -> list[str]:
    """Each `name=value` fact with a time in the one form the platform holds (`held_fact`)."""
    return [f"{name}={held_fact(value)}" if sep else name for name, sep, value in (f.partition("=") for f in facts or [])]


def _handle(args) -> int:
    loader = None
    try:
        facts = _held(args.fact)
        loader = Loader(source=args.source, target=args.target, stores=args.stores.expanduser(),
                        workers=args.workers, minutes=args.minutes, at_a_time=args.bundles,
                        only=set(args.document) if args.document else None)
        if args.prerequisites:
            print(json.dumps(loader.prerequisites(capture=args.capture, facts=facts, revision=args.revision,
                                                       bundle_step=args.bundle_step), indent=1, sort_keys=True))
            return 0
        if not args.capture_run:
            raise RunStopped("--capture-run is required unless --prerequisites")
        as_of = utc(args.as_of) if args.as_of else datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        result = loader.load(capture=args.capture, capture_run=args.capture_run, as_of=as_of,
                             facts=facts, run_files=args.file or [], revision=args.revision, force=args.force,
                             bundle_step=args.bundle_step,
                             builds=not args.defer_builds)
    except (RunStopped, ValueError) as error:
        print(f"Load stopped: {error}", file=sys.stderr)
        print("Run the same command again to carry on from here.", file=sys.stderr)
        return 1
    finally:
        if loader is not None:
            loader.close()
    print(json.dumps(result, indent=1, sort_keys=True))
    return 0


def register(subparsers) -> None:
    parser = subparsers.add_parser(
        "load", help="Load a captured delivery through one source's target, start to finish (safe to rerun)",
        description=__doc__.split("\n\n", 1)[1], formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", required=True, help="The source, a folder under sources/")
    parser.add_argument("--target", default="mastering", help="Its Bookkeeping target (default mastering)")
    parser.add_argument("--capture", required=True, type=raw_capture.located,
                        help="The capture folder (receipts.jsonl and its files): on this disk, or s3://bucket/prefix")
    parser.add_argument("--capture-run", help="The capture's approved run ID (not needed with --prerequisites)")
    parser.add_argument("--prerequisites", action="store_true",
                        help="Print what this load would do (runs it would finish or leave and why, documents, "
                             "bundles) and change nothing")
    parser.add_argument("--stores", required=True, type=Path,
                        help="The stores' environment folder, holding worker.env and governance.env")
    parser.add_argument("--workers", type=int, default=1, help="Worker processes on each step of a run")
    parser.add_argument("--bundles", type=int, default=1,
                        help="Bundles loaded at once, each its own run (default 1)")
    parser.add_argument("--minutes", type=float, default=120, help="Stop after this long; rerun to carry on")
    parser.add_argument("--as-of", help="The load's time, UTC (YYYY-MM-DDTHH:MM:SSZ); default now")
    parser.add_argument("--revision", type=int,
                        help="The source publication's order: a delivery whose inputs changed (a new Name Count, say) "
                             "is a new publication and needs a higher revision than the one loaded before. Default: "
                             "the delivery's date where the target reads it from the capture, else 0")
    parser.add_argument("--bundle-step", type=int, default=0,
                        help="Each bundle after the first publishes this far above the one before it: a subject two bundles "
                             "both hold is then two publications in order, not one revision with two contents. Default 0")
    parser.add_argument("--force", action="store_true",
                        help="Force publish: ignore the Change Journal and process every document of the source again, "
                             "as a new publication of the capture run (the journal records it as forced). Use it when "
                             "the result must be made again whatever the journal holds")
    parser.add_argument("--defer-builds", action="store_true",
                        help="Leave the derived and links tables as they are: for a load that is one of several, whose "
                             "last step builds them once (`silver derive`, `silver links`)")
    parser.add_argument("--document", action="append",
                        help="Load only this document of the capture, by receipt key or file name (repeat)")
    parser.add_argument("--fact", action="append", help="A run fact the target declares: name=value (repeat)")
    parser.add_argument("--file", action="append", help="A run file the target declares: name=path (repeat)")
    parser.set_defaults(handler=_handle)
