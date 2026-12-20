# 02. The mirror holds its whole record and Gold is rebuilt

Status: open

Read on 2026-12-20 as the Gold reader, 91 of the 116 Gold views fail: the live mirror held 8 tables and the fact views read silver tables that
were not in it. The deployed Gold is also older than the rules (`VALUE` where the rules say `MEASURE_VALUE`).

- [x] The operator's word (2026-12-20 13:57 ET): "1, 2 yes yes" to adding the tables back, then "keep the mirror running"
- [x] 93 tables added, none removed (2026-12-20 13:57 ET): about 53 GB and 127 million rows, 45 GB of it `company_fact`; source columns equal the specs
      and every table has a primary key
- [ ] Every one of the 101 tables is REPLICATING and the readback passes
- [ ] Gold is rebuilt from current rules, and every view answers the Gold reader
- [ ] Learning → skill
