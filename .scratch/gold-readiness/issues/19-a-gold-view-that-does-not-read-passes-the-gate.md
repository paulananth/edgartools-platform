# A Gold view that does not read passes the gate

Status: open

Found 2026-12-24 on the hosted store: `readiness.py --gold` passed while the 13F holdings view read a
mirrored table under a name the mirror does not hold.

Two causes:

1. The `GOLD` check lists view names. It never reads a view.
2. The holdings view comes after a failing link test, so `dbt build` skips it and it keeps its old text. The
   build fails 11 link tests.

## Checklist

- [ ] `GOLD` reads one row of every rendered view and names those that fail; a test with one broken view
- [ ] The 11 failing link tests: each one's unresolved rows counted and its reason read, then a declared share or a finding
- [ ] Learning → skill
