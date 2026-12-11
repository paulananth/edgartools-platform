# The mastering code names no source

Type: task
Status: resolved
Blocked by: 13

## Question

Is there code in the repo written for one source's extract or merge? The operator asked on 2026-12-11 ("are there any
custom code in the repo for source extract or mergying, skills are fine") and approved the cleanup with "yes".

## Answer

- **Source extract:** none. The engine and the workers read each source from its `source.yaml` and Dataset Contract;
  source names appear only as examples in comments.
- **Merge:** the name matching (`waterfall.py`, `waterfall_passes.py`, `matching.py`, `record_pairs.rs`) reads every
  field from the pair comparison. Two modules named after one source, `mdm/sec_company.py` and `mdm/gleif_publication.py`,
  had no production caller; tests read the contracts and the policy through them. Several comments and messages
  described the generic name matching as the SEC-to-GLEIF case.
- **Still source-specific:** the Merge Stage's record table has an `lei` column (`mastering/schema/*.sql`), filled from
  each record's LEI (`merge._merge`) and read by `store.name_pairs`. Making it generic changes the store schema, so it
  is a separate decision for the operator.

## Parts

- [x] `mdm/sec_company.py` and `mdm/gleif_publication.py` deleted; the tests and the name-frequency qualification script read the contracts with `rules.files.mdm_contract` and the policy with `rules.files.policy()`; the two tests of the GLEIF module's own `level1_source` swap are deleted with it (2026-12-11 17:25 ET)
- [x] Comments and messages in `primitives.py`, `activation.py` and `record_pairs.rs` describe the name matching for any two sources and any kind ("golden record", not "Company") (2026-12-11 17:25 ET)
- [x] 466 affected MDM, architecture and engine tests pass; `build_frequency_rules.py --check` exits 0 (2026-12-11 17:25 ET)
- [x] Review (risky-reviewer, Standards, Spec and GoF) answered: two live references to the deleted modules fixed (`skills/data-onboarding/REFERENCE.md`, `sources/gleif/source.yaml` comment); two more "Company" comments in `activation.py` made generic; each repointed test loads the same contract and policy as before; GoF "leave it" (2026-12-11 17:25 ET)
- [ ] ~~The Merge Stage's `lei` column made generic~~ deferred: a store schema change, asked of the operator separately
- [x] Learning → skill: none; "Say what is" and "Always build generic" already cover it (2026-12-11 17:25 ET)
