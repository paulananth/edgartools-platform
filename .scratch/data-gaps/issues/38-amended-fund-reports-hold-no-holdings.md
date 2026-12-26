# Amended monthly fund reports hold no holdings

Status: resolved

Found by a graded question on short positions (data-gaps 39). A fund's N-PORT report for a month end can be amended
months later. The hosted store holds the amendment's report row and none of its holdings, so "the latest report" of
that fund has no holdings and the fund drops out of every holdings figure.

Measured on the hosted store, month end March 31, 2026: 24 latest reports hold no holdings, 23 of them amending a
report that does. Two of the funds would be among the ten with the largest short positions. The likely cause, not yet
checked: holdings are loaded for one filing quarter's delivery and the amendments were filed later.

Cause, checked 2026-12-25: the fund-report source loads the quarter's file and every later quarterly file; the holdings
source (`sec.nport.security/inputs.yaml`) named the 2026 second quarter alone. Counted on the hosted store: of the reports
filed April to June 2026, 3 of 14,416 hold no holdings; of the reports filed in every other quarter, all hold none. The third
quarter's file on this machine holds the holdings of the two amended reports checked (8,581 and 8,556 rows).

## Parts

- [x] Root cause, on the captured deliveries on this machine: counted by filing quarter on the hosted store and in the third quarter's file (2026-12-25 17:59 ET)
- [x] The holdings source loads the third quarter (`test_amended_fund_reports_have_their_holdings.py` failed first: the holdings source's deliveries held the second quarter alone) (2026-12-25 17:59 ET)
- [x] `nport-security-silver` loaded on the hosted store from this machine, and the latest March 31, 2026 reports counted again: 1 of 6,820 holds no holdings, from 24 (23 of them amendments) (counted as the reader) (2026-12-25 19:26 ET)
- [x] `nport-security` and `nport-security-other-keys` loaded for the third quarter, after hosted-load-aws 27: run local-20261225-2 on the hosted store, `nport-security` 1 loaded and 1 already loaded (Bookkeeping run 49704b38-21bb-4b7c-b796-ce0406e05d76, done 2026-12-25 19:41 ET), `nport-security-other-keys` 1 loaded (done 19:42 ET) (2026-12-25 20:05 ET)
- [ ] ~~The six quarters filed before April 2026~~ moved to data-gaps 08: a report filed in them is older than every report held, so none of them amends one; their own reports hold no holdings until 08
- [x] A hosted load refuses up front when the store is behind the commit: the `COMMIT` check in `readiness.py`; the load of this ticket stopped twice, on a table spec and then on merge rules not deployed (`test_a_hosted_store_behind_this_commit_is_not_ready` failed first: no such check; read on the hosted store after: deployed, no table differs) (2026-12-25 18:23 ET)
- [x] Deployed the merge rules on `main` to the hosted store (digest `4ecc28f35bcd…`) and recorded 4 silver table specs in place, no table created or altered; approved under the operator's rule ("auto merge and not ask for approval"); verified by the `COMMIT` readback of the line above (deployed, no table differs) (2026-12-25 18:23 ET)
- [x] The store is brought in step by one command before a hosted load, and the check reads the checkout, not an earlier assembled copy: a load was refused for two specs #3031 reworded while the check run from a checkout answered that nothing was behind (`test_the_store_is_brought_in_step_with_the_commit.py` failed first: no sync command) (2026-12-25 19:56 ET)
- [x] `Learning → skill`: HOSTED-LOADS (the `COMMIT` check), QUARTERLY-DELIVERIES (a later quarter holds earlier periods), answer-accuracy (data first), PROVIDERS (SEC bulk files): read on main: HOSTED-LOADS holds the `COMMIT` check, QUARTERLY-DELIVERIES "A later quarter holds earlier periods", answer-accuracy its fix order (data first), PROVIDERS "SEC bulk files" (2026-12-25 21:57 ET)
