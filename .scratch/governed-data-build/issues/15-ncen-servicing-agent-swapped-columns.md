# The N-CEN servicing agent's swapped state and country are put right in the source rule

Type: task
Status: open
Blocked by: none

## What to build

The SEC's `SHAREHOLDER_SERVICING_AGENT.tsv` gives the country code in `STATE` and the subdivision in `COUNTRY` in the 2026q1, q2 and q3
deliveries (145,548 rows; 144,794 with a subdivision in `COUNTRY`; the 526 foreign-agent rows give none). The 2025q4 file and every other
N-CEN member are right. The header order is the same in all four. The pattern checks of PR #2761 count the swap on every load.

Operator ruling 2026-12-16 (answering "should I cure the swap in the source rule?"): "Yes".

The rule that cures it reads a row's own shape: a `STATE` that is a bare two-character code is the country, and the `COUNTRY` beside it
(a subdivision, or empty) is the state. A right file never has a bare `STATE` (2025q4: every state is a hyphenated code or empty), so
it passes unchanged. The reader language has no text-shape condition (`test` reads JSON kinds only: null, text, array, truthy), and a
country list copied into the rule would break "a list the reference store owns stays there". A text-shape condition is new code in
`crates/source-contract`, so this ticket stops for the operator's word before any code (configuration-only rule).

## Done when

- A reader rule gives the right state and country for the three swapped quarters and the same values for 2025q4, proved on the four captured deliveries.
- The state and country checks count 0 failing rows on all four, with the same test that counted 145,548 and 144,794 before.
- The hosted servicing agent table is reloaded (it holds the swapped rows); the reload needs the operator's go-ahead.

## Parts

- [ ] Ask the operator which cure: a text-shape condition in the reader language (new engine code, a risky review), or a lookup against the pinned country set
- [ ] Write the failing test: the 2026q1 member's rows read with the right state and country
- [ ] Put the rule in `ncen_fund_servicing_agent-csv.yaml` and prove it on the four captured deliveries with `checks.run`
- [ ] Reload the hosted `ncen_fund_servicing_agent` (operator go-ahead needed)
- [ ] Learning → skill: data-quality `GENERATE.md`, "What the profile's items do not show" (name the cure)
