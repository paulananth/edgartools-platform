# Load the ownership source so the insider links test real rows

Status: open
Priority: P1
Type: task

Decided in ticket 09: the operator chose to load the insider tables. `insider_position` and `insider_reporting_owner` hold one row each on
the hosted mirror, so `insider_position.issuer_cik` and `insider_reporting_owner.issuer_cik` test one row and resolve none.

`sec.ownership` is configured: the jobs `ownership` (mastering), `ownership-symbols` and `ownership-silver` are in `rules/load-jobs.yaml`, and
the captures `daily-20261130` and `p07-cohort` (139 MB) are on this machine. A hosted load starts AWS runs and needs the logins that are
removed between loads, so it follows the hosted-load runbook (`skills/data-operations/HOSTED-LOADS.md`) and the load-operator.

## Parts

- [ ] Read the state of the ownership source on the hosted stores (read-only): which of the three jobs ran, and the row counts of the
  insider tables, so the load starts at the failed or missing step.
- [ ] Restore the logins, run the missing jobs by the hosted-load runbook, and read the readiness gate first. The operator's word is
  needed to start the hosted run.
- [ ] After the load, mirror the insider tables and measure the two links with `skills/data-onboarding/scripts/link_shares.py --only insider`;
  declare each link's `inclusion` from that figure, or find the cause of a gap (counts only).
- [ ] Learning → skill: data-operations (a source's silver tables checked for rows before Gold's first build) or "none".
