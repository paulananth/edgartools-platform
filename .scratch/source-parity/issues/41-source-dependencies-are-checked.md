# Ticket 41: a source that reads another source's file must name it in the sequence

Status: resolved

Operator, 2026-12-04 07:28 ET: "do we have the complete list of sources and dependencies updated using skill, skill must mark dependency when onboarding"; "fix the skill of missing dependency checking".

Finding: all 25 source folders have a sequence entry; three sources read another source's file with `from:` and named no dependency, and nothing checked it.

## Parts

- [x] `rules sequence check` refuses an undeclared read, directly or through other sources; a mutual read needs no order (tests: undeclared, chain, both directions; the committed sources pass) (2026-12-04 07:28 ET)
- [x] The sequence declares the two missing orders (2026-12-04 07:28 ET)
- [x] data-onboarding names the dependency step (skill length lint passes at 499 lines) (2026-12-04 07:28 ET)
- [x] CI green on the PR: merged as #2402 (2026-12-25 21:55 ET)
- [x] Learning → skill: data-onboarding "The order it needs" (2026-12-04 07:28 ET)
