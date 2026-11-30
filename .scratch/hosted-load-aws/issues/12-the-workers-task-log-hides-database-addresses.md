# The worker's log in CloudWatch hides database addresses

Status: open
Type: bug

The loader task's `worker` container writes each task's raw output (`load_jobs.py`, `readiness.py`, `mirror_refresh.py`) to
the task's CloudWatch log. An unexpected error's traceback can name a database address there. The lines the `keep`
container sends pass `load_jobs.redact`; the worker's do not. No such line has been looked for or seen.

## Checklist
- [ ] A failing test: a task whose output names a server reaches the worker's log with the address hidden.
- [ ] The worker passes each task's output through `redact`, line by line as it arrives.
- [ ] Proved in the loader image.
- [ ] Learning → skill.
