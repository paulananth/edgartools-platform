# 02. The mirror holds its whole record and Gold is rebuilt

Status: open

Read on 2026-12-20 as the Gold reader, 91 of the 116 Gold views fail: the live mirror held 8 tables and the fact views read silver tables that
were not in it. The deployed Gold is also older than the rules (`VALUE` where the rules say `MEASURE_VALUE`).

- [x] The operator's word (2026-12-20 13:57 ET): "1, 2 yes yes" to adding the tables back, then "keep the mirror running"
- [x] 93 tables added, none removed (2026-12-20 13:57 ET): about 53 GB and 127 million rows, 45 GB of it `company_fact`; source columns equal the specs
      and every table has a primary key
- [x] Every one of the 101 tables is REPLICATING and the readback passes (2026-12-20 14:17 ET): `mirror_sql.py readback`, "exactly the record: 101 tables"
- [ ] Gold is rebuilt from current rules, and every view answers the Gold reader
- [x] Why the mirror held 8 tables (2026-12-20 14:17 ET): readiness, the reset's rebind and its readback read the platform's part of the record (8 tables) without
      the ark's (93), so a rebind re-attached 8 and readiness passed. All three read the whole record;
      `tests/contracts/test_the_whole_mirror_record_is_read.py` failed first in its three tests (readiness: `'unexpected: silver.visit' == 'exact'`;
      rebind: `[] == ['silver.visit']`; readback: refused the whole mirror), and readiness reads the live mirror as exact
- [x] Gold built (2026-12-20 14:17 ET): `snowflake_deploy.py gold`, 118 of 119 views and 73 of 81 tests pass, in 37 seconds
- [ ] The 8 failing link tests: 6 on company facts (3,586 of 7,504 companies have no Company master, source-parity ticket 43), 1 of 2,869,650 report
      filings, and fund other names (4,779 of 22,089 rows resolve, 21.6% against the declared 25%), which skips its fact view
- [x] Review (2026-12-20 14:17 ET): `risky-reviewer` on three axes, nothing blocks; one skill sentence corrected
- [ ] Learning → skill: `skills/data-platform/HOSTED-MIRRORING.md` (the record is every part together)
