# A day the load leaves out is captured again

Status: open
Type: bug

Operator, 2026-12-08: "Fix the daily load to not miss insider filing".

Problem: November 30's insider folder holds a copy of each filing per CIK, so the ownership inputs leave it out; the
capture counted the day as held, so its 599 filings reached no load. Root cause: the capture and the load each decided
what a held day is. Fix: the capture reads the inputs' `except`. Lesson: leaving a folder out of a load makes its day due.

## Parts

- [x] A left-out folder's date is due again and is captured into `daily-<yyyymmdd>-2`; the window still starts at the first captured date. The new test failed first (the plan said `dates: []`); three tests that captured that date now expect the `-2` folder; 68 pass. A real `--plan` lists November 30 and December 7, no request sent (2026-12-08 13:27 ET)
- [x] Reviews, `reviewer` (Haiku): Standards, Spec and GoF, nothing to change today (2026-12-08 13:31 ET)
- [ ] `except` is read from the capture's own source only (the company folder is read by five sources) and pooled over its inputs: no input on such a folder has an `except` today
- [ ] Capture the due dates (needs permission for the requests)
- [ ] Nothing runs the daily capture on a schedule (a decision for the operator)
- [ ] October 1 to November 27 was never captured (needs `--since` and permission)
- [ ] Learning → skill
