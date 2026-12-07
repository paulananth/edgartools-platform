# Which master resolution is measured before a Silver link's share is declared

Status: open
Priority: P2
Type: research

A Gold link test is tested against the link's declared `inclusion`, or 1.0 when none is declared
(`edgar_warehouse/gold/views.py:383`). The profiler's `inclusion` compares a column with another profiled part's key
(`skills/data-profiling/scripts/profiling/keys.py:126`) and records a link at 0.9 or above
(`skills/data-profiling/SKILL.md:245`). Neither measures how many filled keys resolve to a master through `master_binding`, which
is the quantity the Gold test reads. On `main`, 5 of 52 Silver spec links carry an `inclusion`, and `fund_feeder_link.fund_id`
and `nport_holding.security_key` carry none.

## Question

What should measure master resolution for each Silver link before a share is declared, and where in the onboarding path should
that measure run?

## Parts

- [x] The onboarding path: the Silver spec checker only validates that `inclusion` is a number from 0 to 1 (`edgar_warehouse/silver_writer/spec.py:111-114`; the key is allowed at `spec.py:20`), and the writer copies it (`silver_writer/context.py:47`). Nothing in data-onboarding (`TARGETS.md`, `SKILL.md`) measures a link's resolution to a master, so the first measure is the Gold build's own test (`edgar_warehouse/gold/views.py:383`). (2026-12-06 19:18 ET)
- [x] Measured (counts, mirror unless said): `fund_feeder_link.fund_id` 1,316 of 27,044 rows (4.9%, ticket 07, declared 0.04); `nport_holding.security_key` 77.1% of 5,150,160 filled keys (ticket 06), 99.7% expected once the placeholder is nulled (computed from counts; the reload is not run). (2026-12-06 19:18 ET)
- [ ] Recommendation, the operator decides: keep the default of 1.0, which already fails loudly, and add a measure before the Gold build: one read-only query per Silver link, the Gold test's own query without the threshold, run on the first load's store (or the mirror) and printed as link, filled keys, resolved share, so `inclusion` is declared from that figure. Place it in data-onboarding's first-load step, beside the readiness `--gold` proof. This needs a script, so it waits for the word to build it.
- [x] Learning → skill (2026-12-06 19:18 ET): `skills/data-onboarding/TARGETS.md` (a link's `inclusion` is its measured share) and `skills/data-modeling/GOLD.md` (same, in the link paragraph).
