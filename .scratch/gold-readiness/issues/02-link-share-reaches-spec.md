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

- [ ] Read the onboarding path (data-onboarding, the Silver spec writer) and record which step, if any, sees a link's resolution to
  a master before the spec is accepted. Cite file and line; no run needed for this part.
- [ ] For `fund_feeder_link.fund_id` and `nport_holding.security_key`, measure resolution to a master on the captured data only
  (counts, with where measured), so the recommendation has a number behind it.
- [ ] Recommend one measure and its place: resolution measured by the Gold test's own query before the spec declares the share, or
  a spec link with no measured share failing loudly rather than defaulting to 1.0. The decision is the operator's; record the
  recommendation here.
- [ ] Learning → skill: data-onboarding (a link's share is measured against masters before it is declared) and data-modeling
  `GOLD.md` (the link's `inclusion` is that measured share).
