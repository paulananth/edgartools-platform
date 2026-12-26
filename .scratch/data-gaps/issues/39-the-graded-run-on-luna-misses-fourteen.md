# The graded run on gpt-6-luna misses fourteen of 214 questions

Status: resolved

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
- [x] One full run reported: 204 of 214 (first 114: 111; new 100: 93), up from 200; 1 of the 10 misses is no answer (2026-12-25 02:19 ET)
- [x] Review findings fixed: a misplaced join instruction, two rules stated twice, and the one-row rule against "counts in each" (2026-12-25 02:19 ET)
- [ ] ~~99% reached~~ deferred to data-gaps 40: repeated filings are still counted by hand in each query
- [x] `Learning → skill`: answer-accuracy holds its causes: a rule missing, two rules colliding, a stated rule not followed, a question that does not settle what it demands (2026-12-25 21:57 ET)
