# A plan says before the run that a delivery's revision is already held, and what to do

Status: open
Priority: P2
Type: feature

Operator, 2026-12-07: "Build these" (the readiness revision check and automatic revisions). The first hosted reload of the OpenFIGI and N-PORT
sources was refused at `nport-security` 15 minutes in ("Source native revision has contradictory publications"); nothing before the run could
say so. Evidence and the seven-wastes analysis: ticket `mastering-revisions/01`.

## Reality found while building

- The refusal is raised in the Rust fold (`crates/source-contract/src/readings.rs`): a subject's versions are ordered by (revision, mapping version,
  publication key, assertion id), and two different assertions at one (revision, mapping version) are refused.
- A reading number (mapping version) is minted only when a Dataset Contract's mapping changes; `register_dataset` refuses to mint one for a
  registry version bump ("a registry version bump is not a new reading"), so a changed source reading (`record.yaml`) never gets a new number.
- The Stage stores no processing identity, and its file keys are hashes that include it, so a gate cannot tell a reprocess from a resume by
  reading the Stage alone.
- **An automatic revision already exists: force publish.** `load_jobs.py` gives each delivery a revision from the load's time and the delivery's
  place (`capture_folders.revision`), so later ranks above earlier and the deliveries keep their order. It ignores the Change Journal and processes
  every document of the named subpipelines again, so it needs the operator's word and costs a full reprocess; the first reload used hand-raised
  `revision:` floors instead (two PRs and a failed step).

## Parts

- [x] The loader's plan states the revision the load would give (`Loader.plan`, `"revision"`), and `load_jobs.py --plan` names, per delivery, how many records of the source the Stage already holds at that revision and what to do (force publish, or a revision above the highest held). Advice only, never a refusal: the Change Journal leaves unchanged documents out first. Tests written first (the three failed: no `revision` in the plan, no advice function, no advice in the plan line). On the real hosted stores the plan for `nport-security` prints "revision 739798 already holds 435,992 records of sec.nport.security.v2 ... above 739798" in 18 seconds (one scan of the source's records, cached); the original failure was the delivery's default revision 739797 holding 425,163 records, which the same line would have named. The plan counts every document of a delivery whatever the Change Journal leaves out, so the advice also appears for an unchanged delivery and is worded as conditional ("if the source's rules changed since then"); an unreadable store prints "revision not compared" instead of nothing. (2026-12-07 15:11 ET)
- [x] `skills/data-operations/SKILL.md` says it: the plan states it first, force publish is the automatic revision, a `revision:` above the last load's is the other way. (2026-12-07 15:11 ET)
- [ ] The advice is also written at the start of a load (the state file, so CloudWatch shows it before the first bundle), not only by a plan nobody ran.
- [ ] A readiness check that compares each stored silver spec with the file's. The second reload run stopped at `nport-security-silver` because the registered spec of `nport_holding` differed from the file; the readiness check (REFERENCE) reads the stored spec but never compares it with the file, so the stop came 30 minutes into the run. The check names every table whose stored spec differs and says whether `silver register` (same shape) or a new table (shape change) is the way. Test first: a stored spec that differs from the file fails the check before the load.
- [ ] A dry run that writes nothing: prepare one bundle of each subpipeline and compare its records with the Stage's at the same revision inside a transaction that is rolled back, so the refusal is found in minutes, and for every class of failure the chain can raise, not only this one. Needs a read of how a bundle is merged to find the seam; decide with the operator whether it is a `--rehearse` of `load` or a mode of the Merge Stage.
- [ ] The identity-aware supersession of `mastering-revisions/01` (a reading change supersedes by itself) stays the real fix and is not decided: ordering across deliveries needs a per-source sequence, and minting a reading on every rules edit would rewrite every record for an edit that changes no content.
- [ ] Learning → skill: `skills/data-operations/SKILL.md` (done above), or none.
