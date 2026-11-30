# The longest chain gets the store's workers first

Status: open
Type: bug

On the load `aws-20261130`, `company` (priority 1, the longest chain; `gleif` waits for it) waited from 08:13 to 08:25 ET
(`waits for the store`) while steps of lower priority started. A load run as one state machine starts every lane at once, and
admission takes a step in the order it asks: `priority` and chain length order only `load_jobs.py --auto`.

## Checklist
- [ ] A failing test: with the store full, a waiting step of priority 1 is admitted before one of priority 3 that asks later or earlier.
- [ ] Admission lets no step of a later priority take store workers while an earlier one waits for them.
- [ ] Proved on a load: `company` starts with the first steps.
- [ ] Learning → skill.
