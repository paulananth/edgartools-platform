# The capture place is given, never assumed

Type: task
Status: open
Kind: loader issue
Blocked by: none

The operator: nothing is built for one machine, and nothing is hard coded (2026-12-20). Loader issue.

`infra/load-pipeline/load.sh` and `skills/data-operations/scripts/capture_folders.py` fall back to a folder in the user's home when `CAPTURES` is not set, so a load started there reads that folder and not the bucket. Neither place is whole:

| Place | Lacks |
|---|---|
| The home folder | 18 folders the bucket holds: 13F holdings 5, insider ownership 5, Form ADV 5 months (2026-07 to 2026-11), GLEIF 2, submissions 1 |
| The bucket | 244 daily folders of company facts (2017 and January 2018); submissions 1; ownership 1; the GLEIF golden copy |

The other scripts with a home folder or a local address as default are the same defect: the audit's list is `git grep` for `Path.home()`, `$HOME/` and `127.0.0.1` in `skills`, `infra`, `scripts` and `bezalel`.

**Question asked:** The audit's `folder not in every place`, comparing both places; no question, since the folders are not in the store.

## Checklist

- [x] `CAPTURES` is required: the load, its prerequisite check and the captures stop by name when it is not set; `tests/contracts/test_the_capture_place_is_given.py` failed first (the module read a home folder; the load and both captures ran without a place), 5 passed after, 60 related tests pass (2026-12-20 15:06 ET)
- [ ] The folders only the home folder holds are copied to the bucket, each checked against its receipts
- [ ] The 18 folders are loaded into the hosted store (the operator's word)
- [x] Every other default that names a machine is removed or given a reason: the `git grep` of `skills`, `infra`, `scripts` and `bezalel` leaves no default that names a place a load reads. What remains: servers for one person's browser or agent bound to loopback (previews, MCP, monitoring, OpenMetadata, test stores), which keeps them off the network; the user's own folder for logs, private settings, keys and state, each settable (`LOGS`, `CONFIG_HOME`, `STORES`, `--root`) (2026-12-25 22:04 ET)
- [x] The auto-ontology skill names where each script reads AutoOntology's address: `AUTO_ONTOLOGY_URL` for the feed, the MCP server and the views, `APP_URL` in the `--auto-env` file for the verifier and the scope; `AUTO_ONTOLOGY_DIR` is given for every checkout, the sibling one included (Tessl on #2889). A skill-only change, read back against the scripts: `catalog-readers.py` signs in at `APP_URL`, `catalog-services.sh` stops without `AUTO_ONTOLOGY_DIR` (2026-12-20 19:47 ET)
- [x] The captures place is given by `CAPTURES` or, for a capture, `--captures`; the load monitor's exporter reads the place the worker reads, and an empty place stops (`test_an_empty_captures_place_names_no_folder` failed first: the working folder was read) (2026-12-20 15:25 ET)
- [x] A named place is read as named: only a blank name is refused, never a name trimmed to another folder (Tessl on #2884). `test_a_named_place_is_read_as_named` failed first (a folder named with a trailing space resolved to the one without it); 42 capture tests pass (2026-12-20 16:06 ET)
- [x] An `s3://` place with spaces around it is refused, never read as a folder named `s3:` (review on `reviewer`). `test_a_bucket_named_with_spaces_around_it_is_refused` failed first (`DID NOT RAISE`); 44 capture tests pass (2026-12-20 16:18 ET)
- [x] A local load given an `s3://` place stops and says it reads a folder: the pipeline mounts its captures and holds no AWS login, so it could never read a bucket. `test_a_load_on_this_machine_given_a_bucket_stops_saying_it_reads_a_folder` failed first (2026-12-25 22:04 ET)
- [x] AutoOntology's address (`AUTO_ONTOLOGY_URL`, read by the feed, the MCP server and the semantic views), its checkout (`AUTO_ONTOLOGY_DIR`) and the reader login file (`CATALOG_READER_ENV`, `--reader-env`) are given, and a script given none stops and names it. `tests/contracts/test_autoontology_place_is_given.py` failed first (the feed and the views went on to `127.0.0.1:3000`, the services script found a checkout beside this one, the MCP server took no arguments); `init` and `stop` run without one (review on `risky-reviewer`); 68 AutoOntology tests pass (2026-12-20 16:43 ET)
- [x] The load monitor's keeper refreshes from the checkout it is given (`REPO`, which the installer and the hook give), never a folder under the home folder. `tests/contracts/test_the_keeper_reads_a_given_checkout.py` failed first (`assert 0 == 2`: the keeper ran on without one); the installer outside a checkout stops, and the hook reinstalls a keeper that differs from the skill's (review on `risky-reviewer`) (2026-12-20 19:42 ET)
- [ ] The gap audit finds no folder that one place lacks
- [x] The keeper follows a changed checkout: the hook installs it again when its launch agent reads another one, the agent's file is written as a property list whatever the path holds, and a git folder kept apart from its checkout stops the installer (the three Tessl findings on the keeper's PR). `tests/contracts/test_the_keeper_reads_a_given_checkout.py`: the three new tests failed first (`not well-formed`, returncode 0 where 2 is expected, no second install) (2026-12-20 20:28 ET)
- [x] The gap audit counts `+3` as 3 (a Tessl finding): `test_autoontology_agrees_only_by_the_count_or_its_share` failed first on it (`False is True`) (2026-12-20 20:28 ET)
- [x] Learning → skill: data-operations, "Where retained files are": the captures place is always given, never assumed (2026-12-20 15:06 ET)
