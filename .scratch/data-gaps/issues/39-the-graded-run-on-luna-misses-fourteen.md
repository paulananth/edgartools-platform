# The graded run on gpt-6-luna misses fourteen of 214 questions

Status: open

Full run, gpt-6-luna at high effort, 2026-12-25: 200 of 214 right (first 114: 112; new 100: 88).

| Cause | Questions | Fix |
|---|---|---|
| Data: amended fund reports hold no holdings (data-gaps 38) | 1 | ticketed, counted apart |
| A rule missing or colliding with another | 4, 98, 164, 181, 194, 207 | rule |
| A stated rule not followed, or worded too loosely | 122, 162, 169 | one positive rule |
| Right figures, wrong layout | 123, 150, 167 | general rule |
| Question did not say how to label a quarter | 121, 164, 169 | question reworded, counted apart |

Question numbers count from 0 in the run's answer file.

## Parts

- [x] The expected answers in doubt (98, 139, 164, 207) settled on the hosted store: all four hold (2026-12-25 01:28 ET)
- [x] Rules and three questions changed and applied to AutoOntology: `semantic_views.py apply`, nothing missing (2026-12-25 01:28 ET)
- [x] The fourteen asked again: 13 right; the other had right counts and a quarter label the question now states (2026-12-25 01:28 ET)
- [ ] One full run reported: first 114, new 100, total, data misses apart
- [ ] `Learning → skill`
