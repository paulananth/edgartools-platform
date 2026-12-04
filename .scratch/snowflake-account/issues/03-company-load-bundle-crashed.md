# One company bundle's process died with signal 11

Type: bug
Status: open

One bundle of 150 in a company mastering step ended with `rules run --source failed with status -11`; the step's second attempt
loaded it. The process wrote no traceback, and no earlier log stream holds the same failure, so the cause is not known.

## Parts

- [ ] The loader image prints a native traceback on a crash (Python fault handler)
- [ ] Cause found from a traceback or a replay of the bundle on a disposable store
- [ ] Learning → skill
