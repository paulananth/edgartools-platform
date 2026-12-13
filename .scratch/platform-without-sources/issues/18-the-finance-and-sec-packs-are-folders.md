# The finance ark is a folder of its own

Type: task
Status: open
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

- [ ] Files moved; the assembled rules folder equals today's, file for file
- [ ] The 13F pipeline moves to `arks/finance/rules/pipelines/` (ticket 11)
- [x] The SEC parts of the shared lists folded into the finance parts (one finance ark): the lists, Gold's 116
  views, the 125 load jobs and the policy read equal; the catalog differs only in the rules digest it names (2026-12-12 16:55 ET)
- [ ] Tests, CI and the loader image install the finance ark
  - [x] The seam, with no ark yet: `ark assemble`, the checkout's default `install/rules`, the refusal, the root
    `conftest.py`, the image's assemble step and its CI check on `/app/install/rules`; `rules mapdoc write` writes each
    document back to the core or its ark; the scripts that built `rules/` and `sources/` paths read the install. The
    assembled install equals the checkout's folders byte for byte (`test_the_checkout_assembled_with_no_ark_is_its_own_core`);
    `tests/unit` 3,467, `tests/mdm`, `architecture` and `engine` 2,083 passed (2026-12-12 22:12 ET)
  - [x] The relationship types pin is the finance ark's, so the core alone passes the policy check: #2628 (2026-12-12 22:12 ET)
  - [ ] The rules change guard reads protected identities from `arks/` as well as the core (the move)
- [x] The finance ark's skills are in `arks/finance/skills/`: `link.sh` links them
  (`test_the_cores_skills_and_an_arks_are_linked_from_where_they_are`), `ark install` skips them
  (`test_an_arks_skills_are_read_where_they_are_and_never_installed`), and the ticket, line-count and command lints
  read them; the core's skills name neither (2026-12-13 06:44 ET)
- [ ] The bundle installs the core only; `skill install` copies no source (ticket 17)
- [ ] Ticket 01's steps rerun with no ark: init, rules check, doctor, an empty Gold
- [x] The core names only what it defines (ticket 16): the master and the date dimension moved with `holdings` to
  the finance ark by ticket 13 (2026-12-12 16:23 ET)
- [ ] Learning → skill
