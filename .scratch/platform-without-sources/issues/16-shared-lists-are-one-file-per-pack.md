# The shared lists are one file per pack

Type: task
Status: resolved
Blocked by: 05

## Question

Providers, load jobs, the source sequence, the mirror list, the catalog products' words, the tables shared with Gold, the Gold objects and the code-set pins are each read from one file per pack by pattern, so a pack adds its rows without editing another's file (ticket 05). Today each is one file.

## Parts

- [x] Each list read by pattern: the core's `<name>.yaml` and every `<name>.<pack>.yaml` beside it (`files.combined`);
  an entry two parts name, or a setting they give differently, is refused (`tests/unit/test_shared_lists.py`, 4 tests).
  Parts are sibling files, never folders: every folder of `sources/` is a source (2026-12-12 15:43 ET)
- [x] The eight lists split by ticket 05's table: Gold's settings, the master and the date dimension in the core, the
  venue rule in finance, the dimensions, the listings, the 13F facts and their question in SEC (2026-12-12 15:43 ET)
- [x] Rendering, catalog plan and readiness read the same rows as today: each list's content equal to the file before
  the split, Gold's 116 views equal, the 125 load jobs equal, the policy digest equal, the catalog plan equal but for
  the rules digest it names; `rules check`, `rules mapdoc check` and `rules sequence check` pass; 2,262 tests (2026-12-12 15:43 ET)
- [x] An export of the policy into a checkout leaves the packs' pin parts as they are, and refuses other values (2026-12-12 15:43 ET)
- [x] Review (risky-reviewer, Standards, Spec and GoF) fixed: the load jobs file's stores and capacity read with its
  parts; the mapping document's pin inputs are the pin list's files (`files.part_files`); an export refuses a pack's
  part of a section the policy lacks (the new test failed first: "DID NOT RAISE"); Gold split as ticket 05's table
  says. GoF: "leave it" (2026-12-12 15:43 ET)
- [ ] ~~A pack's part names only what the core and the packs it needs define~~ deferred to 18: the core's master and
  date dimension name the SEC pack's `holdings` question, and finance's venue rule names an SEC code set and the SEC
  pack's listing object; an install with no pack shows it
- [x] Learning → skill: data-onboarding MAP, "A source's rows in the shared lists" (2026-12-12 15:43 ET)
