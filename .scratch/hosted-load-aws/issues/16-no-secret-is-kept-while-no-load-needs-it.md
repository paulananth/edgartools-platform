# No secret is kept while no load needs it

Status: claimed
Type: task

Operator, 2026-11-30: "Clear test file, remove any unused secrets no secret is needed at this point".

AWS storage read on 2026-11-30: the captures (121,359 objects, 7.723 GB), one 52 MB test upload kept as an old version,
two secrets. No load ran. The two secrets are Terraform resources: the load's logins (`load-machine`), and the SEC
identity (`accounts/prod`), which only task definitions that no service or workflow runs still name. Both are rebuilt from
files on the operator's machine.

## Checklist
- [x] The test upload deleted for good, its two versions: the bucket holds 121,359 objects under `load/captures/`, no old version or delete marker (2026-11-30 12:44 ET).
- [x] Both secrets scheduled for deletion with a 30-day window (deleted for good 2026-12-30): no active secret in `us-east-1` or `us-east-2` (2026-11-30 12:44 ET).
- [x] What a deploy does meanwhile: a read-only `terraform plan` of `load-machine` would create the logins secret anew, which AWS refuses for a name scheduled for deletion, so it is restored first (2026-11-30 12:44 ET).
- [ ] The logins restored and a load started on them (the next load).
- [ ] The SEC identity: restore it, or take it out of `accounts/prod`, before that root is next applied.
- [x] Learning → skill: `skills/data-operations/HOSTED-LOADS.md`, "No secret is kept while no load needs it" (2026-11-30 12:44 ET).
