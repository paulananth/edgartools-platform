# A fresh install with no source passes init, rules check, doctor, readiness and an empty Gold

Type: task
Status: resolved
Blocked by: none

## Question

Does the platform installed from its bundle, on disposable stores, with an empty `sources/` and no SEC configuration,
pass `init`, `rules check`, `doctor`, the readiness gate and an empty Gold build? Each step that fails or names a source is
a finding, ticketed on this map. This is first: it shows what the tickets below miss.

## Answer

On disposable PostgreSQL stores (`local-test-stores.py up`), with a rules folder copied from the platform's `rules/` less
`load-jobs.yaml` and `source-sequence.yaml`, an empty `sources/`, and the SEC Gold and exposure configuration taken out:

| Step | Result |
|---|---|
| Store init (MDM, RDM, Rules, Bookkeeping, Change Journal, silver) | passes; silver holds its 3 platform tables and no source table |
| `rules check` | passes; checks the merge rules and one SEC pipeline (ticket 11) |
| `doctor` | passes: engine loads, four stores answer, no unresolved command |
| `rules deploy`, `rules register` | pass; 0 datasets registered |
| RDM published code sets restored | passes; 13 sets, 5 of them SEC or OpenFIGI sets (ticket 05) |
| Readiness gate | fails on a store with no Snowflake mirror (ticket 14) |
| Gold rendering | needs `gold.yaml` and stops on the exposure list's source rows (ticket 13); with both taken out, 18 views render (rendering only) |

Places that name a source and no ticket held: ticket 11 (a pipeline in the platform's rules), 12 (the mastering engine's
settings), 13 (Gold), 14 (readiness). The merge kinds and policy, the source code sets, the Gold objects and the
bundled sources are ticket 05's split; `EDGARTOOLS` in `rules/snowflake.yaml` is ticket 06's rename.

The installed bundle copies the SEC sources and `destination` beside the rules (`edgar_warehouse/bundle.py`, `install`),
so a fresh install starts with the SEC pack: a fact ticket 05 decides from.

## Parts

- [x] The install and its steps, on disposable stores, with the source folders and the SEC Gold and mirror configuration
  left out; each refusal or source name found, counted and ticketed (tickets 11 to 14) (2026-12-12 13:38 ET)
- [x] A test that keeps it so: `tests/unit/test_install_with_no_source.py`, the rules check over the platform's rules and
  an empty sources folder; it fails on a rules folder with nothing to check (2026-12-12 13:38 ET)
- [ ] ~~The installed bundle's own run of each step~~ deferred to ticket 08: the bundle ships the SEC pack until ticket 05
  decides the split, so an installed bundle with no source cannot be made yet
- [x] Learning → skill: data-operations HOSTED-LOADS, the gate: `readiness.py` without `--stores` reads the hosted stores folder (2026-12-12 13:38 ET)
