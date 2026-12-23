---
name: testing
description: How a change is proved on this platform - never copy files without a check, which tests to run, how to write one, and how to watch a background run. Use before running or writing tests, starting a watcher, a proof or a rehearsal, or any step that copies files.
---

# Testing

The tests and the review of a change are its proof
([Choose the cheapest proof](../mdm-engineering/SKILL.md#choose-the-cheapest-proof)).

## A proof is a build artifact

A proof (a qualification script, a saved sample or answer, a parity report, a proving run's output) shows one change is right
before it ships. Once that change is deployed, the same ticket deletes the proof: its result stays as one line in the ticket, and
what must stay true stays as an ordinary test that CI runs. A check of the live rules prints its result and saves nothing.

## Never copy without a check

A copy costs time and money every time it runs. Before any step that copies files (a sync, a download, an upload, a task
that fetches its inputs, a store copy), a test or a proof included:

1. **Read in place.** When the reader takes the files where they are (`s3://`, a mounted folder), copy nothing.
2. **Check the destination.** Otherwise list what it holds and copy only what is missing or differs. For S3:
   `aws s3 sync --size-only --dryrun` first; no line means nothing to copy. `--size-only` fits immutable files.
3. **A destination that is thrown away repeats the copy.** A task's disk or a temporary folder starts empty, so every run
   copies everything again: change the design so the run reads in place. Do not pay the copy again to test it.
4. **A test copies nothing it does not read.** Use a stand-in, a small real sample or a read-only plan. Never repeat a
   full-size copy to confirm a result.
5. **Say what a needed copy costs before it starts:** the number of files, their size, the time and the money.

## Watchers

Every background watcher (CI, a long test, a proof) has a deadline and an exit for every outcome, including the PR
merging or closing. Stop test containers when a run ends, however it ends.

- macOS has no `timeout` command (a watcher wrapped in it exits at once and does nothing): give the deadline with a
  background `sleep N; pkill -P <pid>; kill <pid>`.
- Write a loop longer than one line to a script file and run the file: an old system shell refuses some inline forms. Read
  a new watcher once after it starts: one that never ran says nothing about the run it watches.
- Stop the job's children first: `kill <pid>` alone leaves a process pool's workers running.
- Name each process by its id, never by a name pattern (`pkill -f`) or with job control (`set -m`): either can stop
  other runs and the container engine.
- A watcher that times out while the PR shows no CI runs for its head: read the host's status page before anything else (an
  Actions outage starts no run, and a push, a close and reopen or `gh pr update-branch` cannot start one during it). Wait for the
  status to clear and restart the watcher; never merge code without CI. A docs-only PR merges without CI only on the operator's word.
- This holds for every watcher, a `caffeinate` or a poll of a hosted run as much as `merge_on_green.sh`: a background command that ends in `&` ends at once, and its completion notice is the wrapper's exit, not the watcher's. Run the long command as the background command, and make its last line the report.
- Start `merge_on_green.sh` itself as the background command, with no trailing `&` and no redirect, so the harness
  reports its real exit. It reads the PR's head every round, so a push needs no restart; restart it only after it has
  exited. Its last lines are the Tessl Reviewer's findings on the PR (`Tessl findings: N`, then one per line), the report
  to act on; a line saying it merged without them means reading them on the PR once the reviewer finishes.

## Which tests to run

- No test is expected to fail: CI is green on `main`.
- **Locally, run the tests a change can affect; CI runs everything.** `pytest-testmon` records which code each test
  executes and re-runs only the tests touching changed Python: `TESTMON_DATAFILE=~/.cache/edgartools/testmondata uv run
  pytest --testmon <folders>` (one shared record for every worktree; a test never recorded always runs; it needs
  pytest's cache, so never add `-p no:cacheprovider`). It cannot see non-Python inputs: after a change to a migration
  `.sql`, a rules `.yaml` or another data file, also run that area's test files by name. The full suite runs in CI on
  every PR, and nothing merges until it is green.
- **Architecture and core contracts** run with `uv run --no-sync pytest tests/architecture/ tests/contracts/`.
  Each core contract catches a distinct failure in a configured read or load, mastering, a durable write or
  migration, or published data. Reuse the engine and database acceptance suites where they already prove the
  failure. Add uncovered database behavior to integration or the relevant storage matrix. Check each individual
  source during onboarding with `rules check`, `rules mapdoc check` and `rules sequence check`.
- **A Python module added, renamed or removed** is checked against the list in `packages/data-skill/pyproject.toml`, which names
  modules one by one: a name with no file stops every install. Run `tests/engine/test_data_skill_bundle_postgres.py` once
  the change is committed, since it installs the package from the commit.
- **A change to skills, tickets or docs only** needs no project environment.
- **A change to the Rust engine** (`crates/source-contract/`) reaches Python only after `uv sync --all-extras --group dev
  --reinstall-package source-contract`; until then Python tests run the old engine. testmon then reruns nearly every
  test, so name the area's test files instead. Run `cargo test --locked` from `crates/source-contract`, not the
  repository root, which has no `Cargo.toml`.
- **One `adapter_test.sh` at a time on a machine.** As it ends it removes every proof container started since it began, a
  second run's included, and that run then fails with connection errors. Name the tests of both in one command.
- **A script or a delegated agent that imports load or capture code** runs with AWS pointed at nothing, since reading the
  load jobs lists the captures folder, S3 included, and the core contracts' guard covers only `tests/contracts/`. Put this in the
  agent's brief: `export AWS_ENDPOINT_URL=http://127.0.0.1:9 AWS_ACCESS_KEY_ID=invalid AWS_SECRET_ACCESS_KEY=invalid
  AWS_CONFIG_FILE=/dev/null AWS_SHARED_CREDENTIALS_FILE=/dev/null AWS_EC2_METADATA_DISABLED=true; unset AWS_PROFILE`.

## Writing a test

**Write no source-extract test**: one whose assertion stops at a Source Extract, the tables taken from one captured file
and their receipt (its bounds, its checks and its publication included). A test that goes on to combine, preparation,
the Merge Stage, silver or Bookkeeping, or reads an earlier step's output, is written as usual.

A test earns its place by failing when behaviour breaks and by passing when only the internals change. Before writing
one, say what a user of the code would see go wrong; if nothing, write no test.

0. **A test's name is the same in every worker.** A parametrized value built when tests are collected (an archive's bytes hold
   the clock, a random id) gets fixed `ids`; without them parallel workers collect different tests and the run stops with an error.
0. **A recorded answer never holds a fingerprint of the rules.** A digest of the merge policy changes with every rule edit, so a stored one
   fails CI until someone re-records it. Assert its shape (a 64-character hex value) and record only what the data answers.
1. **Assert behaviour, never a file's text.** Do not read a script, Terraform or YAML file and assert that a string is in
   it, or is absent from it. Run the script with fakes on `PATH`, or call the function. A security or cost invariant that
   is only readable from config (an IAM scope, a log retention) may be pinned, once, with a reason in the test's name.
2. **Never assert what a fake returns.** A fake that answers `"sentinel"` and a test that asserts the sentinel came back
   tests the fake. Assert what the code did with the answer. A fake never re-implements the logic it stands in for (a
   diff of "already applied" pairs): it records what it was handed, and the real logic gets its own test on the real
   store.
   **Fake the outside world only** (the network, a cloud, the clock). The test of a script that starts another starts the real
   one, in the folder and environment the starter gives it (no package installed, another working folder), as far as `--help` when
   its work needs a service: a fake in its place passes while the real one cannot import.
3. **No copied counts.** `len(x) == 34` over repo content fails on every legitimate addition. Assert the property (`x` is
   not empty, each item has its field), or the one item the rule is about. A closed external code set (309 place codes)
   may keep its count.
4. **A mock matches the real interface.** Patch a function with
   `tests.support.patching.checked(monkeypatch, owner, "name", replacement)` (never a bare `lambda *a`), or subclass the
   real class or protocol, so a changed signature fails the test. `checked` holds the arguments to the real function's,
   not the result: a replacement returns what the real function returns, and at least one test calls the real function
   unpatched. A fake with another return shape keeps CI green while the code that unpacks it fails live. A hand-written
   fake of an outside service (OpenMetadata, Docker) names the version it was probed against and has one contract test
   against the real service or a recorded response.
5. **Not tied to call order.** Assert the outcome (rows, state, refusal), not the exact sequence of internal calls or the
   role string that made each one. A `pytest.fail` guard on a call that must never happen ("plan must not connect") is a
   behaviour and is fine.
6. **No clocks.** A test waits on an event or a counter its own fake sets, never on `time.sleep` and a tolerance: a slow
   machine must change how long a test takes, not whether it passes.
7. **Every test has an assertion that can fail.** A test whose only check is `is not None`, or that has no assert and no
   raising helper, proves nothing. Change the code under test once and see the test fail.
8. **Use real data shapes.** Start a body from the real rules file and change it (as `test_target_manifest` does), never
   a hand-built dict that can drift from the real one.
