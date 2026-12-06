# The readiness gate checks that Gold exists

Status: claimed
Priority: P1
Type: task

The gate has eight checks (`skills/data-operations/scripts/readiness.py:37-46`) and none reads Gold. A store can pass READY
with no Gold views, or with a view missing, and the first Gold build is then the first proof. Gold views are generated from
`destination/gold/gold.yaml` and rendered by `edgar_warehouse/gold/views.py`, so the expected names are known before the build.

## Parts

- [ ] Decide the identity that lists Gold's views. Readiness reads Snowflake as the mirror operator, and nothing read shows
  that role has USAGE on the Gold database; `EDGARTOOLS_GOLD_ANALYSIS_READER` has SELECT on Gold's current and future views. Confirm the
  chosen identity's grant is read-only, with a count of the views it lists.
- [ ] A `GOLD` check in `CHECKS` and `evaluate`, reading the Gold views' names through a listing seam like `mirror_fact`, and
  comparing them with the rendered model names. It passes when every name exists, and it does not run the link tests.
- [ ] Unit test: it fails when one rendered view is missing from the listing, and passes when all are present. The test states
  the expected count from the render, not a copied number.
- [ ] Live check on the hosted store after the next build: `readiness.py` shows the GOLD line, its evidence counts only.
- [ ] Learning → skill: data-operations `readiness.py` description and the init runbook step 9 (eight checks becomes nine), in the
  same PR.
