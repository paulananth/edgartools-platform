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
it passes unchanged. A country list copied into the rule would break "a list the reference store owns stays there", so the rule tests shape. The reader language's `regex_extract` under `coalesce` reads each column by its shape, so the cure is configuration only.

## Done when

- A reader rule gives the right state and country for the three swapped quarters and the same values for 2025q4, proved on the four captured deliveries.
- The state and country checks count 0 failing rows on all four, with the same test that counted 145,548 and 144,794 before.
- The hosted servicing agent table is reloaded (it holds the swapped rows); the reload needs the operator's go-ahead.

## Parts

- [x] Ask the operator which cure (operator, 2026-12-16: "Go ahead" on the recommended cure). The existing reader language already holds it, so no engine code is needed: `coalesce` over `transform` with `regex_extract` reads each column by its shape (2026-12-16 13:31 ET)
- [x] Write the failing test: the 2026q1 member's swapped rows read with the right state and country (tests/engine/test_ncen_servicing_agent_reading.py; the two swapped cases returned ('US', 'US-NY') and ('DE', None)) (2026-12-16 13:31 ET)
- [x] Put the rule in `ncen_fund_servicing_agent-csv.yaml` and prove it on the four captured deliveries: 159,192 rows; the state and country checks count 0 failing rows (145,548 and 144,794 before) (2026-12-16 13:31 ET)
- [ ] Reload the hosted `ncen_fund_servicing_agent` (needs the operator's go-ahead, and `deploy-silver.sh` for the changed reader first)
- [x] Learning → skill: data-quality `GENERATE.md`, "What the profile's items do not show" (names the cure) (2026-12-16 13:31 ET)
