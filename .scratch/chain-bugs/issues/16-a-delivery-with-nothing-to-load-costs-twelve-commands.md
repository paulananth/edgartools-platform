# A delivery with nothing to load costs twelve commands

Status: open
Type: bug
Owner: claude (operator, 2026-12-18: "find root cause ... and fix it")

## Problem and root cause

A full load of every subpipeline, with nothing new to load, took over 30 minutes; 95% of its subpipeline seconds loaded no new document. Company-facts is 286 deliveries, about 22 s each
in a quiet run and about 40 s beside the other scans. Traced on one delivery of 30 documents (`daily-20170601`, `bezalel load` under `cProfile`, subprocesses timed): 15.0 s,
of which 14.3 s was waiting for 12 commands, each a new process with its own connection to the hosted store (about 1.2 s each). The commands were six `silver created`
(one for each silver table), three `bookkeeping runs` (one for each open state), `rules register`, and `prepare-capture`. The cost is the count of commands, not the documents.

## Checklist

- [x] `silver created` takes every spec in one command and `bookkeeping runs` takes several `--state`s, and the loader asks once for its tables and once for its open runs; `test_the_store_is_asked_once_for_every_table_a_load_writes` and `test_a_load_lists_its_open_runs_in_one_command` failed first (6 calls would be 3 and 3 listings), the multi-state listing is proved on PostgreSQL and MySQL; the same delivery then took 7.9 s with 5 commands, from 15.0 s with 12 (2026-12-18 09:51 ET)
- [x] A delivery checks what is new first: the table check, the deployed-policy check and the registration run once, before the first submission, and only when a bundle has something new; `test_a_delivery_whose_documents_are_all_loaded_checks_nothing_it_would_only_need_to_submit` failed first (all three were asked); the two tests that a delivery with something new still asks all three before it submits, and that undeployed rules still stop it, pass before and after; the same delivery took 2.8 s with 2 commands (open runs, `prepare-capture`), from 7.9 s with 5 and 15.0 s with 12 (2026-12-18 10:16 ET)
- [ ] Re-measure a full load with nothing new: the whole load inside 30 minutes, with `performance-tuning/scripts/run_report.py`
- [ ] Learning → skill: `performance-tuning/SKILL.md`, a delivery costs its commands, not its documents
