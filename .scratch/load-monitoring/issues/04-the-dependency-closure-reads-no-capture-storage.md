# 04: The dependency closure reads no capture storage

Status: open
Type: task
Owner: claude (operator, 2026-12-17: "fix this too", a review finding on the offline dependency check)

## Problem and root cause

`load_jobs.py --closure` is described as an offline configuration check, but `main` ran `load_jobs()` before handling it. That resolves
every input, and an input named by a folder pattern (finance's `gleif/daily-*`) lists the capture storage and reads each folder's
`delivery.json`: with `CAPTURES=s3://...` even `--closure` sent S3 requests, and it failed when the storage was unreadable. The closure
needs only the names and waits of the load jobs file. `--list` prints each delivery's folder, so it reads the capture storage by design.

## Checklist

- [x] Test first: `test_the_closure_of_a_subpipeline_with_a_folder_pattern_touches_no_capture_storage` failed with "the closure asked the capture storage"; passes after (2026-12-17 20:58 ET)
- [x] `--closure` is handled before the inputs are resolved, from the file's definitions (`defined`); its output for `gleif` and `company-named` is the same as before, read with the old and the new script (2026-12-17 20:58 ET)
- [x] data-operations `SKILL.md` says what `--closure` and `--list` read (2026-12-17 20:58 ET)
- [ ] ~~Correct the offline claim for `--list` in the pipeline-orchestration skill~~ deferred to PR 2807 (codex's): that PR states the walkthrough; the owner applies it
- [ ] Learning → skill: data-operations `SKILL.md`, the line after the `--closure` command (done in this change)
