# Gold readiness root cause, 2026-12-06

## Root cause

The first Gold build failed 27 link tests because each fact link is tested at its declared `inclusion` share, and at 1.0 where none
is declared: most links declare none, and no step measured their resolution to a master before Gold read it. Nothing checked Gold
before that build, because the readiness gate has no Gold check and init's only Gold proof is the build itself. Separately, the
deployer's Terraform was never applied, so the first build was also the first run of the deployer path.

## Five whys

1. **Why did 27 of 75 link tests fail?** The test requires `found >= share * n`, with `share` the link's `inclusion` or 1.0
   (`edgar_warehouse/gold/views.py:383-386`). The 22 links that declare a share resolve 98.9% to 99.98% and fail only at 1.0 (PR #2446,
   open); the five large-gap parts are real gaps.
2. **Why were most links tested at 1.0 against gaps nobody had measured?** Their Silver specs name a master link with no share:
   on `main` 5 of the 52 `source_key` links in `sources/*/silver-*.yaml` carry an `inclusion`, and `fund_feeder_link.fund_id` and
   N-PORT's `security_key` carry none (`sources/iapd.adv.fund/silver-fund_feeder_link.yaml:91-97`,
   `sources/sec.nport.security/silver-holding.yaml:139-153`). The profiler's `inclusion` compares a column with another profiled
   part's key (`skills/data-profiling/scripts/profiling/keys.py:126`), and it records a link only at 0.9 or above
   (`skills/data-profiling/SKILL.md:245`). Neither measures resolution to an MDM master through `master_binding`.
3. **Why did no gate read resolution or Gold before the build?** `readiness.py` has eight checks (`CHECKS`, lines 37-46), and
   `evaluate` (lines 92-112) grades loader, reference, logins, state, registration, account and mirror only.
4. **Why was the build the only Gold proof?** Gold is built once at init and a load adds no Gold step
   (`.scratch/hosted-load-aws/issues/09-gold-is-built-at-init-and-a-steps-progress-is-read-from-mdm.md`, resolved).
   Init step 8c makes `dbt build` the proof (`docs/runbooks/edgar-intelligence/init.md:111-114`), so the link tests first ran at the first build.
5. **Why did moving Gold to init not add a Gold check to the gate?** Ticket 09's parts cover HOSTED-LOADS, the init runbook, GOLD.md
   and worktrees; none names `readiness.py` (same file, its checklist). The gate was not extended when Gold's timing changed.

## Findings by cause

| Cause | Measured evidence (counts, hosted mirror, 2026-12-06) | Source | State | Ticket |
|---|---|---|---|---|
| Links tested at 1.0 with no declared share | 27 of 75 failed, 25 passed, rest unreported | `views.py:383-386` | 22 declared on open PR #2446; 5 parts open | 02, 06-09 |
| Master resolution not measured before a link is declared | on `main` 5 of 52 spec links carry `inclusion` (all 1.0); PR adds 22; none on `fund_id` or `security_key` | `keys.py:126`, `SKILL.md:245` | open | 02 |
| N-PORT placeholder key | 1,169,603 of 1,180,763 unresolved holdings (99.1%) carry one placeholder; 2,705 other keys cover about 11,000 holdings; 197,709 null keys untested | `silver-holding.yaml:139-153` | open | 06 |
| Fund ids no fund feed binds | `fund_feeder_link.fund_id` 12,765 of 13,361 unbound; `fund_other_name.fund_id` 14,334 of 17,883; `iapd.adv.fund.v1` holds 124,144 bindings | `silver-fund_feeder_link.yaml:91-97` | open | 07 |
| ADV custody filings with no master | 95 of 20,340 distinct filings; same id shape; 37,056 bindings | `silver-custody.yaml:60-66` | open | 08 |
| Insider tables empty | 1 row each, 0 resolve | insider specs | open | 09 |
| No Gold check in the gate | 8 checks, none reads Gold | `readiness.py:37-46` | open | 01, 05 |
| Deployer not in Terraform state | JWT error 390144; plan 56 creates, 10 destroys | `deployer.tf:13`, ADR 0018 | open | 03 |
| Error text not shown | script prints `error <errno>` only; the skill names "JWT token is invalid" | `snowflake_deploy.py:72`, `SKILL.md:277` | open | 04 |
| Runbook names no Gold gate | step 8c and step 9 silent on a Gold check | `init.md:111-116` | open | 05 |
| Placeholder scoping alone does not pass | computed: without the placeholder, 11,160 of 3,980,557 filled keys stay unresolved (99.7%) | derived from the N-PORT row | open | 06 |

## What is verified and what is not

**Verified by reading the repo:** the eight readiness checks and that none reads Gold; the `views.py` share default and comparison;
init steps 8c and 9; the deployer user, role grants and Terraform resource; `snowflake_deploy.py` user, roles and error output; ADR
0018; the access README's import rule; the 22 `inclusion` lines on PR #2446 (`git diff origin/main claude/gold-link-inclusion`);
PR #2446's state (`gh pr view 2446`: OPEN, not merged); the 52 and 5 counts above (grep of `sources/*/silver-*.yaml`).

**Not verified (operator's measurements, not re-run, no Snowflake or database connection made here):** every count in the table;
the 27 and 25 link-test results; the 97 of 115 view count; the plan's 56 creates and 10 destroys; the claim that the deployer was
never applied; that dbt skips dependants of a failed test (dbt behaviour, not checked in this repo); the meaning of error 390144
beyond the skill's words; who ran the deployer's creation SQL; the placeholder's definition in the N-PORT source (ticket 06);
whether any profiling step measures master resolution (none found by reading; ticket 02 asks).

**Still standing contradictions with the sources:**
- "Fixed by PR #2446" holds only on that open branch; `main` has no declared shares yet.
- `.scratch/hosted-load-aws/issues/09-*` says Gold is built "as the Gold writer". `init.md` step 8c and `snowflake_deploy.py` use the
  deployer user with the Gold role. The runbook is current; ticket 09's learning is stale.
- A missing user does not show "JWT token is invalid": the script prints the error number only, and the skill names the words
  (`SKILL.md:277`).
- ADR 0018 says the access administrator creates the deployer; the account has it from an owner's SQL.
- PR #2446's ticket 08 counts rows (27,044 and 38,732); this note counts distinct ids (13,361 and 17,883). Both are right for their
  unit; do not mix them.
