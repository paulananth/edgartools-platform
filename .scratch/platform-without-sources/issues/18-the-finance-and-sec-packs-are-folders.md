# The finance ark is a folder of its own

Type: task
Status: resolved
Blocked by: 15, 16, 17, 11, 12, 13

## Question

The files move into `arks/finance/` by ticket 05's table, read with its one-finance-ark ruling: SEC, GLEIF and
OpenFIGI are sources in the finance ark. The repository's own install (tests, CI, the loader image) assembles core and finance with `bezalel ark install`, so today's loads read the same rules; ticket 01's empty install then passes with no ark.

## Decisions

- **A checkout reads its assembled install** (operator, 2026-12-12: "Assembled folder (Recommended)"): `edgar-warehouse
  ark assemble` builds the gitignored `install/` from the core's `rules/`, `sources/` and `destination/` and every ark
  under `arks/`; a checkout reads `install/rules` by default and refuses, naming the command, when it is missing; an
  edit under `arks/` is seen after the next assemble. Tests assemble before they start; the image assembles when built.
- **The finance ark holds its domain's skills** (operator, 2026-12-13: "security master skill is part of finance ark";
  "Both move (Recommended)" for company-financials): `arks/finance/skills/security-master/` and
  `arks/finance/skills/company-financials/`, read where they are and linked by `skills/link.sh`; `ark install` copies
  no skill, and no core skill names one.

## Parts

- [x] Files moved: 438 renames into `arks/finance/` and its `ark.yaml`; the core keeps 15 files. The assembled
  `install/` equals main's `rules/`, `sources/` and `destination/` file for file, plus `rules/arks.yaml` (`diff -rq`)
  (2026-12-13 09:27 ET)
- [x] The 13F pipeline moves to `arks/finance/rules/pipelines/` (ticket 11), with the move (2026-12-13 09:27 ET)
- [x] The SEC parts of the shared lists folded into the finance parts (one finance ark): the lists, Gold's 116
  views, the 125 load jobs and the policy read equal; the catalog differs only in the rules digest it names (2026-12-12 16:55 ET)
- [x] Tests, CI and the loader image install the finance ark: the tests' conftest assembles; the image's assemble
  step also checks `rules/arks.yaml`, rehearsed on a copy of the image's layout (455 files); `tests/engine` 954,
  `tests/architecture` and `tests/contracts` 113 passed (2026-12-13 09:27 ET)
  - [x] The seam, with no ark yet: `ark assemble`, the checkout's default `install/rules`, the refusal, the root
    `conftest.py`, the image's assemble step and its CI check on `/app/install/rules`; `rules mapdoc write` writes each
    document back to the core or its ark; the scripts that built `rules/` and `sources/` paths read the install. The
    assembled install equals the checkout's folders byte for byte (`test_the_checkout_assembled_with_no_ark_is_its_own_core`);
    `tests/unit` 3,467, `tests/mdm`, `architecture` and `engine` 2,083 passed (2026-12-12 22:12 ET)
  - [x] The relationship types pin is the finance ark's, so the core alone passes the policy check: #2628 (2026-12-12 22:12 ET)
  - [x] The rules change guard reads both sides as installs (base and working tree each assembled), runs on a change
    under `rules/`, `sources/` or `arks/`, and reads `arks/<name>/<path>` at `<path>`: the move passes; a changed
    record key and a changed matching rule under `arks/finance/` are refused (2026-12-13 09:27 ET)
  - [x] An ark's guides (Markdown beside `ark.yaml`) are read where they are, like its skills (2026-12-13 09:27 ET)
- [x] The finance ark's skills are in `arks/finance/skills/`: `link.sh` links them
  (`test_the_cores_skills_and_an_arks_are_linked_from_where_they_are`), `ark install` skips them
  (`test_an_arks_skills_are_read_where_they_are_and_never_installed`), and the ticket, line-count and command lints
  read them; the core's skills name neither (2026-12-13 06:44 ET)
- [x] The bundle installs the core only; `skill install` copies no source (ticket 17): the bundle's one shipped source
  is `managed-mirror.yaml` and no ark ships (`test_the_bundle_installs_whole_with_no_file_in_two_wheels`, #2637);
  `skill install` copies the bundled `sources/`, which holds only that file (2026-12-13 11:28 ET)
- [x] Ticket 01's steps rerun with no ark, on disposable PostgreSQL stores and the core assembled alone (ticket 01 took
  `gold.yaml` and the exposure list out by hand; here the core keeps both and the finance ark is simply not installed):
  store init passes (silver holds its 2 platform tables, no source table); `rules check` checks the merge rules only;
  `doctor` passes (engine loads, four stores answer, nothing unresolved); `rules deploy` and `rules register` pass with
  0 datasets; Gold rendering stopped when the install held no published code sets folder, and with that fixed renders
  6 views, none naming a source. `test_the_core_alone_checks_its_rules_and_renders_gold_naming_no_source` keeps the
  rules check and Gold so; before the fix its `rendered.returncode == 0` assertion failed (`FileNotFoundError` on
  `rules/reference/published`). Init, doctor, deploy and register rest on this run (2026-12-13 11:30 ET)
- [ ] ~~The readiness gate with no ark~~ deferred to ticket 14: it fails on a store with no mirror, whatever arks are
  installed
- [x] The core names only what it defines (ticket 16): the master and the date dimension moved with `holdings` to
  the finance ark by ticket 13 (2026-12-12 16:23 ET)
- [x] Learning → skill: data-platform, "a checkout reads `install/` ... run it after pulling or editing an ark";
  data-onboarding, "Where you write": a source is written into its ark (2026-12-13 11:28 ET)
