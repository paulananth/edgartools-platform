# A load's own running parts held the other parts back

Status: open
Type: bug
Owner: claude (operator, 2026-12-18: "why only 2 of the 8 parts are running")

## Problem and root cause

Company facts started with eight parts that state `concurrent: true`, and two ran (`company-facts-part-1` and `-5`, taken a second apart
at 06:35 ET); the other six were never taken while those ran. The lane's `queue` and the auto controller passed `external_loads()` to `ready` as
the loads outside this one, and it listed every `load` process on the machine, this load's own included. Once part 1's process
existed, its source and target were "outside", and `ready` always holds the pair of an outside load. The two parts taken in the same
second were taken before either process was visible. Read live: the container ran one `bezalel load --source sec.company-facts --target silver`
process, the log held no memory, store or CPU wait, and free memory was 58%.

## Checklist

- [x] `external_loads(own, listing)` leaves out a load whose capture run belongs to a subpipeline this load runs; `test_a_load_of_a_subpipeline_this_load_runs_is_not_an_outside_load` failed before (`TypeError`: `external_loads` took no subpipelines, and read every load as outside), passes after with the 44 other tests that import the load scripts (2026-12-18 07:04 ET)
- [x] `queue` (the lanes) and the auto controller pass the subpipelines they run (2026-12-18 07:04 ET)
- [x] The data-operations skill says a load of a subpipeline the scheduler runs is its own (2026-12-18 07:04 ET)
- [ ] Restart the running company-facts load on the fixed image and read the board: Running 8 up to the memory and worker limits
- [x] Learning → skill: data-operations `SKILL.md`, "Load terminology", the sentence on loads outside the scheduler (2026-12-18 07:04 ET)
