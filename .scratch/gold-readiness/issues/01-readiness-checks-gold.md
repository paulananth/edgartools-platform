# The readiness gate checks that Gold exists

Status: resolved
Priority: P1
Type: task

The gate has eight checks (`skills/data-operations/scripts/readiness.py:37-46`) and none reads Gold. A store can pass READY
with no Gold views, or with a view missing, and the first Gold build is then the first proof. Gold views are generated from
`destination/gold/gold.yaml` and rendered by `edgar_warehouse/gold/views.py`, so the expected names are known before the build.

## Parts

- [x] The identity that lists Gold's views is `EDGARTOOLS_GOLD_ANALYSIS_READER` (SELECT only, no write grants): it listed 97 views of the 115 rendered in the hosted Gold schema. The mirror operator is not used: nothing shows it holds USAGE on Gold. (2026-12-06 17:18 ET)
- [x] A `GOLD` check reads the Gold schema's view names through a listing seam (`gold_fact`, like `mirror_fact`) and compares them with the rendered model names; it does not run the link tests. It sits in `INIT_CHECKS`, asked by `readiness.py --gold`, not in `CHECKS`: the hosted worker runs `readiness.py` with no Gold reader login and a load needs no Gold, so asking in a load's gate would stop every hosted load. (branch `claude/gold-readiness-check`) (2026-12-06 17:18 ET)
- [x] Unit tests: a missing view fails with its count, a complete listing passes, an extra view is ignored, a refused listing names only the error number, and a load's gate never asks. Expected names come from the render. `tests/unit/test_readiness.py`: 50 passed; before the change `gold_fact` did not exist (AttributeError). (2026-12-06 17:18 ET)
- [x] Live check after the final Gold build (ticket 10): `readiness.py --gold` prints `PASS GOLD`. Today the live read prints `missing: 18 of 115 views`, which matches the build that skipped the 18 views behind failed tests. After the final build `readiness.py --gold` printed `PASS GOLD` (built). (2026-12-07 20:13 ET)
- [x] Learning → skill: the `readiness.py` description and init runbook step 9 name `--gold` and the `GOLD` check. (2026-12-06 17:18 ET)
