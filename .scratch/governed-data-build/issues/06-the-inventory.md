# The inventory every destination reads

Type: task
Status: resolved
Blocked by: 04, 05

## What to build

The destination-neutral inventory: each Governed Dataset with its description, owner, domain, sensitivity labels, lineage, quality rules and results, Certified entry and exposure ceiling, derived from the rules and versioned by the rules digest. It is a one-way projection that no destination edits. An Open Data Contract Standard export of one dataset is an optional view of it.

## Done when

- The inventory is produced from the rules with no hand-edited file, and its version is the rules digest.
- The OpenMetadata publisher reads it (the catalog plan is the first adapter).
- A new source's dataset enters it by adding files, with no code change.

## Parts

- [x] Define the inventory's shape from the catalog plan and the adapter contract in `PORTABILITY.md` (2026-12-14 16:33 ET): `bezalel/rules/inventory.py`, `build(root)` gives `{version, datasets}`; a dataset is a source with `owner`, `certified`, `exposure`, `feeds`, `tables` (description, grain, key, load mode, `domains`, `landed_by` (its lineage), columns with type, nullable, definition and sensitivity, and `quality_rules` each with the `case` name a result is posted under) and `mastered_quality_rules`. Results are a per-load fact the catalog holds, not part of the inventory. The catalog's lineage-derived domain memberships (a table that feeds a master kind takes that kind's domain) are still derived inside the catalog plan; the inventory holds the domains the configured data products name. `rules_digest` moved from the catalog to the inventory, which the catalog now imports.
- [x] Produce it and prove it equals what the catalog plan publishes today (2026-12-14 16:33 ET): `bezalel rules inventory` on the real rules: 23 datasets, 91 silver tables, 34 silver quality rules, 23 mastered-record rules, 23 owned. `tests/contracts/test_inventory.py` (the module did not exist, so the first run was an ImportError): the silver rule cases of the inventory equal the silver quality cases the catalog plan publishes (34 and 34), its datasets equal the plan's source schemas, every configured domain is in the plan's memberships, and the catalog plan reads owners and Certified tables from the inventory (a new source enters by adding files: the version, the rules digest, changes).
- [x] Add the optional ODCS export for one dataset and validate it against the official schema (2026-12-14 16:33 ET): `bezalel/rules/odcs.py`, `rules inventory --odcs <source> <table>`; checked with `jsonschema` against the official ODCS 3.2.0 schema (kept in `tests/fixtures/odcs/`, Apache 2.0, from the standard's repository; `jsonschema` is added to the dev group). Real `sec.ipo` `ipo_filing` validates with 0 errors; three broken copies each fail, so the check is not a rubber stamp.
- [x] Learning → skill (2026-12-14 16:33 ET): `data-catalog/references/PORTABILITY.md`, new section "The inventory".
