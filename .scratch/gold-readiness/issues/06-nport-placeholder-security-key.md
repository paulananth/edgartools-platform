# The N-PORT security key placeholder

Status: open
Priority: P1
Type: research

`nport_holding.security_key` has 5,150,160 filled keys and 77.1% resolve to a Security master. Of the 1,180,763 unresolved
holdings, 1,169,603 (99.1%) carry one three-character placeholder key meaning "not available". The other 2,705 keys cover about
11,000 holdings (0.2%). A further 197,709 holdings have a null key, which the test does not count.

Computed from those counts: without the placeholder, 3,980,557 filled keys resolve at 99.7% (11,160 unresolved). Removing the
placeholder alone does not turn the 1.0 test green; the remaining 2,705 keys need their own answer.

Carries PR #2446's ticket 08 part "`nport_holding_security_key` resolves 77.1% of 5,150,160 holdings: find which holdings have no Security master and why" (`.scratch/gold-warehouse/issues/08-gold-link-tests-declare-their-measured-share.md`, on branch `claude/gold-link-inclusion`, not yet on `main`).

## Question

Should the placeholder be set aside in the silver table (as a non-identifier) rather than tested as an unresolved key, and why do
the 2,705 other keys have no Security master?

## Parts

- [ ] Find where the placeholder is defined and what the N-PORT source says it means, from files already captured; the value is
  named by its meaning, not printed in chat.
- [ ] Measure the 2,705 other keys: the feed that lists them, the period they appear in, and whether a Security master holds each
  under another identifier (counts only, with where measured).
- [ ] Recommend: set the placeholder aside in the silver spec, or declare a measured share for the security link. The operator
  decides; record the recommendation here.
- [ ] Learning → skill: data-profiling (an identifier placeholder is a set-aside rule, not a link failure) and data-modeling
  `GOLD.md`.
