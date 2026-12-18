# The subpipelines of one source and target run in turn

Status: open
Type: task
Owner: claude (operator, 2026-12-17: "option 1, fix the skills")

## Problem and root cause

Company facts load in eight subpipelines "that run in eight lanes at once", but only one ran. `ready` in `load_jobs.py` takes no
subpipeline whose source and target a running load holds, and all eight are `sec.company-facts` and `silver`. Read live: with nothing
running `ready` took `company-facts-part-1` alone, with part 1 running it took none, while the container held 3.5 GB free memory and the
CPU was low. The split test checked that every folder is in one part, never that the parts run together. The scheduler names a running
load by source and target in about twenty places (process lookup, memory, moves, status, error attribution, the Bookkeeping run), so
running subpipelines of one pair together is a scheduler change, not a setting.

## Checklist

- [x] The data-operations skill says one source and target runs one subpipeline at a time and what that means for a split; verified by reading `skills/data-operations/SKILL.md` "Load terminology" and by `ready` taking `company-facts-part-1` alone with part 1 running, in the worker, against the same text (2026-12-17 21:06 ET)
- [x] The load jobs comment and the split test's description no longer say "eight lanes at once"; verified by `grep -rn -i "lanes at once" arks/finance/rules/load-jobs.finance.yaml tests/contracts/test_company_facts_loads_in_eight_parts.py` finding nothing and `test_company_facts_loads_in_eight_parts.py` passing, 4 passed (2026-12-17 21:06 ET)
- [x] `test_the_parts_are_taken_one_after_another_because_they_share_a_source_and_target` holds the behaviour the skill states; it passes on the current scheduler (a statement of behaviour, so it did not fail first) (2026-12-17 21:06 ET)
- [ ] Decision: let subpipelines of one pair with disjoint inputs run together (option 1), or give each part its own target, or accept the order; the operator's word on the change
- [ ] ~~Run subpipelines of one pair together~~ deferred to the decision above: every identification by source and target (`load_pids`, `held_gb`, `load_driver`, `process_use`, `external_loads`, `errors_since`, `latest_run`) names the subpipeline too, proved on a disposable store with two parts loading at once
- [ ] Learning → skill: data-operations `SKILL.md`, "Load terminology", the paragraph on one source and target (done in this change)
