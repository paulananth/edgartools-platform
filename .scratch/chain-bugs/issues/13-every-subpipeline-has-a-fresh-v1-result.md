# Every subpipeline of the load jobs has a result under `fresh-v1`

Status: open
Type: task
Owner: unassigned

Carried from chain-bugs 04. The ten steps it asked to rerun were the steps behind `company` in the 43-step chain; they never ran after
`company` was refused, and the load jobs have since replaced that chain, so the steps no longer exist by those names. What the ticket wanted
is still wanted: each subpipeline has loaded under `fresh-v1` and its result is read back.

## Checklist

- [ ] List the subpipelines of the load jobs files (`load_jobs.py --closure`, all of them) beside their latest Bookkeeping run under `fresh-v1` (`bezalel bookkeeping runs --state complete`), naming each subpipeline with no complete run
- [ ] Load each named subpipeline (`infra/load-pipeline/load.sh <subpipeline>...`) and read each one's Change Journal result back (`bezalel change-journal status --source <source>`)
- [ ] Learning → skill: none until the first part shows a gap
