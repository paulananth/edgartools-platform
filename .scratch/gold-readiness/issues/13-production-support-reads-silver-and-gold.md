# The production support login reads silver and Gold, and one owner restarts a failed load

Status: open
Priority: P2
Type: fix

Found while reading ticket 11's held-back records: the reader duty (`ops_reader`) held no `SELECT` on `mdm`, `rdm` or `silver` on the
hosted instance (14, 10 and 98 tables, none selectable), though the provisioning script and the connections guide say it reads every
table. `provision_hosted_store.py --confirm` restored it (idempotent, no login made, no password rotated). The Gold analysis reader sees
114 Gold views. The production-support skill named no reading route and said support executes nothing.

## Parts

- [x] The reader duty selects on every table of `mdm`, `rdm` and `silver` on the hosted instance: 14 of 14, 10 of 10, 98 of 98 selectable after the provisioning run, from 0 before. (2026-12-07 06:42 ET)
- [x] The Gold analysis reader sees Gold: 114 views listed as `EDGARTOOLS_GOLD_ANALYSIS_READER`. (2026-12-07 06:42 ET)
- [x] `production-support/SKILL.md` names the one owner, the three read-only logins, aggregate-first reading, the drift check and the restart route; `database-monitoring` points table research to it; `init.md` and `CLAUDE.md` agree. (2026-12-07 06:42 ET)
- [ ] A hosted run's failure read back through the same skill route, end to end (a Step Functions execution and its Bookkeeping rows), with the reload.
- [ ] Learning → skill: the drift check and restart route are in `production-support/SKILL.md`; confirm after the first real restart.
