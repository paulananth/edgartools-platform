# Gold link tests state the share the data measures

Status: open
Type: task

The first Gold build as the deployer created 97 of 115 views and failed 27 of the 75 link tests. Gold's test for a fact link
reads the link's `inclusion` from its Silver spec, 1.0 when none is declared. Measured on the hosted mirror (counts only):
22 links resolve 98.9% to 99.98% of their filled keys, so each declares its measured share; five do not and are separate parts.

## Parts

- [x] The 22 near-complete links declare `inclusion` in their Silver spec (0.98 for adv_custody custodian_id at 98.9%, 0.99 for the other 21, each measured between 99.07% and 99.98%); Gold's generated tests read 0.98 and 0.99 for them and 1.0 for an undeclared link. (`tests/unit/test_gold_views.py`, `tests/unit/test_silver_writer.py`: 108 passed) (2026-12-06 16:54 ET)
- [ ] The Silver specs' registered copy is refreshed if readiness compares it with the repository (check before the build).
- [ ] Rebuild Gold as the deployer (`snowflake_deploy.py gold`) and read back every view and test; done when no test fails and all 115 views exist.
- [ ] `fund_feeder_link_fund_id` resolves 4.9% of 27,044 rows: find why the fund ids have no master (mastering or classification) before declaring any share.
- [ ] `fund_other_name_fund_id` resolves 27.2% of 38,732 rows: same question.
- [ ] `nport_holding_security_key` resolves 77.1% of 5,150,160 holdings: find which holdings have no Security master and why.
- [ ] `insider_position_issuer_cik` and `insider_reporting_owner_issuer_cik` test one row each: the insider tables are not loaded; load them or drop the link from Gold's scope.
- [ ] 95 of 20,340 ADV custody filings have no `iapd.adv.filings.v2` master, are not set aside and are spread across the id range: find whether the filings feed omits them.
- [ ] Learning → skill: data-modeling GOLD.md states that a link's `inclusion` is a measured share taken from the Silver spec and that a gap under 98% is a mastering question, not a threshold.
