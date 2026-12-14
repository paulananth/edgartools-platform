# Every dataset has an owner entry

Type: task
Status: resolved
Blocked by: none

## What to build

A new `owner` entry in the dataset's rules file, shown in OpenMetadata as the owner. Today the catalog writes an explicit "unassigned responsibility" because no rules field holds an owner.

## Done when

- `rules check` accepts an `owner` entry and refuses an empty or unknown form.
- The publisher writes it as the catalog owner and reads it back; a dataset with no entry stays "unassigned".
- The ingestion bot is never shown as a business owner.

## Parts

- [x] Decide the form of an owner with the operator (2026-12-14 15:59 ET): operator, 2026-12-14: "A team name (Recommended)" (a team: no personal data in a public repository, an owner outlives a person's move, OpenMetadata supports a team owner)
- [x] Add the entry to the rules language with a test that fails on the old rules check (2026-12-14 15:59 ET): `owner: <team-name>` at the top of `source.yaml`, checked by `load_source` (`rules check` refuses an empty value, a person's name or email, spaces, capitals, a number or a list); the processing identity ignores it, so changing an owner reads no file again. `tests/contracts/test_dataset_owner.py` (13 tests) failed on the old code (the first run failed 12 of 12: the check tests with `DID NOT RAISE RulesFileError`, the plan and publish tests with `KeyError: 'teams'`, the identity test on the changed digest).
- [x] Publish and read back one dataset's owner in OpenMetadata (2026-12-14 15:59 ET): measured on the local OpenMetadata with `owner: finance-data-stewards` set (for the proof only, not kept) on `sec.prospectus`: `rules catalog publish` created the team and `check` reported CONFIRMED; the source and silver schemas show the team as owner and a table of it shows the team as an inherited owner; a source with no entry (`sec.registration`) shows no owner; the ingestion bot is not an owner. Removing the line left the owner on the server (OpenMetadata's PUT does not clear an owner), which the read-back reported as 2 differences; the publish now removes it by PATCH and the read-back is CONFIRMED with no owner. No source in the repository names an owner yet: the team names are the operator's to give.
- [x] Learning → skill (2026-12-14 15:59 ET): `data-onboarding/SKILL.md`, section "metadata": the owner line, its form, and that removing it removes the owner.
- [x] Name the owner team of each of the 23 sources (2026-12-14 16:06 ET): operator, 2026-12-14: "Data Engineering Team" for every source, written `owner: data-engineering-team` (the form allows lowercase letters, digits and hyphens) and shown as "Data Engineering Team" (the display name is the name with its hyphens as spaces). `rules check` is ok for all 30 documents; published to the local OpenMetadata: `check` CONFIRMED, the team exists, and all 40 source and silver schemas (23 sources and 17 silver) show it as owner. The owner is per source: a source's `source.yaml` is the dataset's rules file, and one owner covers its datasets (a finer owner per table is not built; no rule needs it).
