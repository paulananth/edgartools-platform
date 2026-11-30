# A step restarted in a forced load keeps its own bundle folders

Status: open
Type: bug

On the forced load `aws-20261130-force`, `company` (moved from 2 to 1 workers at 14:18 ET) and `openfigi-answers` (moved
from 4 to 2 at 14:20) failed their attempts: a bundle's manifest file missing (`company`), a manifest file whose hash no
longer matched (`openfigi-answers`, given up at 14:41 after three attempts, with what waits for it).

Cause, read from the code and those errors, not reproduced: a load's bundle folders are named by its `--as-of` time and
bundle number (`edgar_warehouse/rules/loading.py`), and a forced load keeps one `--as-of` for every process of a step.
A restarted step writes, and removes when done, folders that an unfinished run of the earlier process still names.

## Checklist
- [ ] A failing test: a forced load's second process leaves the first one's unfinished bundle files as they were.
- [ ] Each process of a step writes its bundles in its own folder.
- [ ] What the failed load's unfinished runs do to the next load of those steps, checked before it starts.
- [ ] Learning → skill.
