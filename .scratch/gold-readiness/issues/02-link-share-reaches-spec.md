# Which master resolution is measured before a Silver link's share is declared

Status: resolved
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
- [x] Recommendation, agreed by the operator (2026-12-06 19:33 ET, "agreed"): keep the default of 1.0, which fails loudly, and measure before the Gold build. Built as `skills/data-onboarding/scripts/link_shares.py`: the Gold test's own count query (`views.link_measures`, shared with `quality_tests`), printed per link beside its declared share, exit 1 when a link is below. Tests: `tests/unit/test_gold_views.py` (the measure returns the filled and resolved counts the test checks) and `tests/unit/test_link_shares.py`. Run live on the mirror over all links: three measure below their declared share, `nport_holding.security_key` (77.07%, ticket 06, old keys until a reload) and the two insider links (1 row each, ticket 09); every other link meets its share.
- [x] Learning → skill (2026-12-06 19:18 ET): `skills/data-onboarding/TARGETS.md` (a link's `inclusion` is its measured share) and `skills/data-modeling/GOLD.md` (same, in the link paragraph).
