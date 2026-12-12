# Gold renders with no source

Type: task
Status: resolved
Blocked by: none

## Question

On an install with no source, the Gold rendering (`python -m edgar_warehouse.gold.views write`) needs three things it
should not:

- `destination/gold/gold.yaml` must exist: without it the rendering stops with `FileNotFoundError`, where an install
  with no Gold object should render the platform's own views (the facts of the platform silver tables and one view per
  code set).
- The exposure list (`destination/authorised_data_sharing.yaml`) names 91 source silver tables (by their `sources/`
  requirement path) beside 8 platform ones; with the sources absent, the rendering stops on the first missing spec.
- `gold.yaml`'s platform sections name a source's code set or identifier: `venues.wording: sec-cover-exchange`,
  `masked_identifiers: [cusip]`, and the `holdings` requirement.

With these taken out by hand, 18 models render (5 platform facts and 13 code-set views). Rendering only; nothing was
built in Snowflake.

## Parts

- [x] Gold renders from the core's files alone: the platform's silver facts and one view per code set
  (`tests/unit/test_gold_without_a_pack.py`, failed first: `master.sql` extra). The exposure list's source rows sit in
  its pack part (ticket 16); Gold's source-named settings (`masked_identifiers`, the masked kinds, the master's name
  fields, the venues, `version`), the `holdings` question and every object move to `gold.finance.yaml`, which takes in
  `gold.sec.yaml` (one finance pack). The 116 views render equal to before (2026-12-12 16:23 ET)
- [x] Review (reviewer, Standards, Spec and GoF) fixed: the core's comment names no identifier; an install with no
  pack masks no namespace and names no object, set once in `views.load`, so `check_gold` reads it too. GoF: one
  defaults step, done (2026-12-12 16:23 ET)
- [x] Learning → skill: data-onboarding MAP (the core's file names no source; Gold's core holds only settings),
  data-modeling GOLD (`masked_identifiers` is a pack's setting) (2026-12-12 16:23 ET)
