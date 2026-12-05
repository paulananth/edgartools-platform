# Shared read-only access to Gold for analysis skills

Status: open
Type: task

## Parts

- [x] Terraform defines `EDGARTOOLS_GOLD_ANALYSIS_READER` with USAGE on the warehouse/database/schema and SELECT on current/future tables and views; `terraform fmt -check` and 66 targeted access tests passed. (2026-12-05 18:11 ET)
- [x] Plan listed 10 creates, 0 updates and 0 destroys; apply completed those 10 resources. (2026-12-05 18:11 ET)
- [x] Generated the key pair and private `gold-analysis-reader.env` under `~/.config/edgartools/gold-analysis-reader/`; the connection file is mode 0600. (2026-12-05 18:11 ET)
- [x] Documented the shared connection for data-science and other analytical skills; login returned the intended reader role. (2026-12-05 18:11 ET)
- [ ] Verify SELECT on a Gold object and finish the access gate. Gold currently has no visible tables/views; a temporary-table probe succeeded and was dropped when the session closed. The `--json` audit returned 5 PASS, 6 FAIL (ADM, AUT, LPR, NET, CST, CHG), 2 NOT_TESTED (ROT, REV), exit 1; artifact `local://1.log`, sha256 `d36fc49109c3197cba1cee189102c10a1496db66a233cd53c4cf825da8b41e5b`.
- [x] Operator risk acceptance: owner "me"; reason "we are ok to goahead and create the reader account" for shared analysis skills to read Gold; NET and CST risks accepted through 2028-12-31, with access review and key rotation due by that date. (2026-12-05 18:11 ET)

- [x] Learning → skill: `aws-snowflake-operations/SKILL.md` records the shared reader connection path, Gold-only grants and session-scoped temporary-table behavior. (2026-12-05 18:11 ET)
