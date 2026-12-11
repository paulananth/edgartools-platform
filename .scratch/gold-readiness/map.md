# Gold readiness: the first Gold build is provable and its link tests state real coverage

Label: `wayfinder:map`

## Destination

The Gold build at init passes its own tests on the hosted mirror, the readiness gate proves Gold exists before a load starts,
and the deployer that builds Gold is provisioned by the access Terraform it is documented to come from. Measured end state:
all 115 Gold views exist and all 75 link tests pass, each link's test stating the share its data measures, read back by
counts. Root cause and evidence: [Gold readiness root cause](../../docs/research/gold-readiness-root-cause-2026-12-06.md).

## Notes

- First `dbt build` of Gold as the deployer on 2026-12-06: 97 of 115 views created with no creation error; 27 of 75 link tests
  failed, 25 passed, the rest unreported; dependants of failed tests skipped (operator's measurement, not re-run here).
- The 22 near-complete links are declared in [PR #2446](https://github.com/paulananth/edgartools-platform/pull/2446) (open, not
  merged). Its ticket 08 (`claude/gold-link-inclusion`, `.scratch/gold-warehouse/issues/08-gold-link-tests-declare-their-measured-share.md`)
  lists the five large-gap parts. The child tickets here take those parts; ticket 08 keeps the 22-link declaration and its own rebuild part.
- A link's share below 98% is a mastering question, not a threshold: stated on PR #2446's ticket 08 (open PR, not yet on `main`).
- `readiness.py` has eight checks and none reads Gold (`skills/data-operations/scripts/readiness.py:37-46`).
- The deployer `EDGARTOOLS_PROD_DEPLOYER` is defined in `infra/terraform/access/snowflake/accounts/prod/deployer.tf`, and per the
  operator was never applied for it; the user exists from an owner's SQL outside the Terraform state.
- Gold identities: loads and readiness read Snowflake as the mirror operator; the Gold reader is `EDGARTOOLS_GOLD_ANALYSIS_READER`
  (settings outside the repo, never printed).

## Decisions so far

- Gold is views over the mirror, built once at init, and a load adds no Gold step: `.scratch/hosted-load-aws/issues/09-*` (resolved).
- A fact link's Gold test requires its declared `inclusion` share, 1.0 when none is declared: `edgar_warehouse/gold/views.py:383`.
- The deployer is one key-pair service user for DDL, mirror lifecycle and Gold builds: `docs/adr/0018-snowflake-deployer-access-boundary.md`.
- A CUSIP is stored but never shown: Gold masks a Security's source key, a masked identifier's value and one inside a Security's name, read back clean by `check_gold.py`: [CUSIPs are never shown in Gold](issues/17-cusips-are-never-shown-in-gold.md).

## Not yet specified

- What measures master resolution before a link's share is declared (ticket 02).
- Which identity lists Gold's views for the readiness check (ticket 01).
- Which side owns the unbound fund ids and ADV filings: the child feeds or the fund and filings feeds (tickets 07, 08).
- Whether the insider tables load or leave Gold's scope (ticket 09).
- The Terraform state reconciliation for the deployer: import or state-key fix, and who approves the import (ticket 03).

## Out of scope

- Any request to a data provider. Research uses only files already captured on the machine.
- Changing the 22-link declaration or the open PR #2446 (its own ticket 08 and branch).
- Retiring the Gold writer login (ADR 0018, access README: after Gold succeeds through the deployer, a separate reviewed change).

## Priority

P1 closes the root cause or blocks Gold; P2 hardens it; P3 is a message fix. Frontier by priority then number: 01 (claimed), 06, 07, then 02, 03, 05, 08, 09, then 04; 10 is last, blocked by 01, 02, 06, 07, 08, 09.
