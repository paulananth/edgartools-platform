# Gold renders with no source

Type: task
Status: open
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

- [ ] No `gold.yaml` renders the platform's views; the exposure list's source rows and the source-named settings move
  with the finance pack (ticket 05's split)
- [ ] Learning → skill
