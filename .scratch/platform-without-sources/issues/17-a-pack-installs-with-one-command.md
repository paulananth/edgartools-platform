# A pack installs with one command

Type: task
Status: resolved
Blocked by: 05, 06

## Question

`bezalel pack install <folder>` and `bezalel pack remove <name>` (ticket 05): a pack's `pack.yaml` names it, its version, its layer and the domain packs it needs; install refuses a missing domain pack or an existing file, copies the pack and records it in `rules/packs.yaml`; remove takes out exactly the recorded files. The bundle ships the core with no pack.

## Parts

- [x] The two commands and `rules/packs.yaml`, with a test of each refusal: `edgar_warehouse/pack.py`,
  `tests/unit/test_pack.py` (7); through the CLI on a copy of the rules folder, an installed pack passes `rules check`
  and a second install is refused. The command is `edgar-warehouse pack` until ticket 06 renames it (2026-12-12 16:03 ET)
- [ ] ~~The bundle installs the core only; `skill install` copies no source~~ deferred to 18: the bundle ships what
  the rules, sources and destination folders hold, and the SEC files leave them only when 18 moves them into a pack
- [x] Review (reviewer, Standards, Spec and GoF) fixed, each reproduced first by the reviewer's probe: a link in a
  pack, a pack needing a source pack, a pack file at `rules/packs.yaml`, a copy failing halfway (the copies are taken
  out), a `..` path in the record; 3 tests added. GoF: "leave it" (2026-12-12 16:03 ET)
- [x] GoF consult: its own module beside `bundle.py`, "leave it" for the bundle (2026-12-12 16:03 ET)
- [x] Learning → skill: data-platform, "0. Setup" step 2, how a pack installs and is removed (2026-12-12 16:03 ET)
