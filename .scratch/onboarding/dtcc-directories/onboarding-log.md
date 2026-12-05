# DTCC participant directories onboarding log

The [qualification ticket](../../dtcc-directory-qualification/issues/01-qualify-participant-directories.md)
sets the scope and acceptance criteria. The operator selected participant
directories as the source family and a qualification package as the first
deliverable. Qualification is pending.

## Evidence to recover

1. Look under the private local data root at
   `test-retirement-five-whys-20261027/{baseline-complete,completion-baseline}/.scratch/onboarding/dtcc-directories/`.
   Both archived checkouts contain manifests, workbook selections and profile
   artifacts. Start with `capture-manifest.json`, `derived-manifest.json`,
   `workbook-selections.json` and the repeat capture manifest.
2. Resolve the manifests against retained captures, then compare file hashes
   and verify the derivation and profile receipts. The historical
   `mdm/research/dtcc-repeat-20261009/` path was absent at planning time.
   The archived manifests and profiles were located by filename. Original
   workbook availability and hash matches are unverified.
3. If recovery fails for a part, document what is missing and which
   qualification checks depend on it. Keep source files, row values, profile
   details and any sensitive paths in private evidence.

## Questions for qualification

The [October discovery report](../../../docs/research/dtcc-discovery-repeat-2026-10-09.md)
records 14 exported regions, 13,870 rows and 22 open profiling questions.
These are historical measurements pending verification against retained
evidence. Its findings identify the checks to repeat or substantiate:

- Reconcile DTC's account rows, section headings and blanks, then check
  overlap between the two directory presentations before counting records.
- Preserve evidence of duplicate NSCC observations and broker relationships
  under a repeated MPID. Treat documentary worksheets as interpretation
  evidence when deciding what belongs in the data model.
- Record coverage separately for FICC GSD, CCIT and MBSD. Preserve gaps in
  coverage, undefined roles and dates, and unresolved links to Company.
- Verify the original workbook reader separately from export profiling.
  Repeated hashes identify the same snapshot. Key persistence requires
  evidence across different deliveries.

The public report should carry the disposition, aggregate counts, evidence
references and blockers for each part. Use the dispositions `ready for mapping
review`, `needs evidence` and `excluded` with a reason.
