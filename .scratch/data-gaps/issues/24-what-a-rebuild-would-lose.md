# What a rebuild from nothing would lose or hold twice

Type: task
Status: open
Kind: system of record
Blocked by: none

The operator, 2026-12-23: "must be able to recreate from the beginning", "Do not invent systems of records", "Are there any other
invented systems of records".

## Checklist

- [x] A second RDM rebuild script that recorded less than the first: removed (this ticket's PR) (2026-12-23 08:44 ET)
- [ ] Edits made only in AutoOntology (a column placed in a term by `semantic_views.py place`): declared where `apply` puts them back, or shown not to be needed; no saved export of AutoOntology is in git
- [ ] The captured files: find which are held on one machine only, and put each where a load on an empty store reads it
- [ ] Steward decisions and golden record ids live only in MDM: show the backup and a restore keep them, or say what a rebuild loses (database-administration)
- [ ] The code sets' words are in RDM and in `reload_rdm.py`, which a rebuild reads: a test or check that the two agree
- [x] A hosted rebuild run again under the same run id goes past the code sets it had completed: `test_a_code_set_completed_by_the_first_run_stays_completed_in_the_second` failed first (`A completed unit cannot move backward`) (2026-12-25 22:05 ET)
- [x] The hosted RDM dropped and rebuilt from git on the operator's "Yes": 14 versions match their pins, 7,866 codes, mirror 101 tables replicating with 7,866 codes (read back on the store and in Snowflake) (2026-12-23 09:33 ET)
- [ ] A hosted reset cannot drop `rdm` while the 14 `reference` views exist (`reset-hosted-tables.py` refuses an outside dependent), and `reinitialize-hosted-stores.sh` makes the views as the owner login, which may not write `reference`. Plan: one test that resets and initializes a store that has its views, then the script drops the views with `rdm` (RDM alone too, so no drop is run by hand) and makes them as the deployment login
- [ ] `reinitialize-hosted-stores.sh` leaves the catalog reader without its grants on a recreated schema. Plan: the reset page's "Readers" step in the reset too, with the same test
- [ ] Learning → skill: data-platform, "Before anything new is created"; data-operations HOSTED-RESET "Rebuild RDM alone"; data-platform HOSTED-MIRRORING "One mirrored table is made again at the source"
