# The finance ark is a folder of its own

Type: task
Status: open
Blocked by: 15, 16, 17, 11, 12, 13

## Question

The files move into `arks/finance/` by ticket 05's table, read with its one-finance-ark ruling: SEC, GLEIF and
OpenFIGI are sources in the finance ark. The repository's own install (tests, CI, the loader image) assembles core and finance with `bezalel ark install`, so today's loads read the same rules; ticket 01's empty install then passes with no ark.

## Parts

- [ ] Files moved; the assembled rules folder equals today's, file for file
- [ ] The 13F pipeline moves to `arks/finance/rules/pipelines/` (ticket 11)
- [x] The SEC parts of the shared lists folded into the finance parts (one finance ark): the lists, Gold's 116
  views, the 125 load jobs and the policy read equal; the catalog differs only in the rules digest it names (2026-12-12 16:55 ET)
- [ ] Tests, CI and the loader image install the finance ark
- [ ] The bundle installs the core only; `skill install` copies no source (ticket 17)
- [ ] Ticket 01's steps rerun with no ark: init, rules check, doctor, an empty Gold
- [x] The core names only what it defines (ticket 16): the master and the date dimension moved with `holdings` to
  the finance ark by ticket 13 (2026-12-12 16:23 ET)
- [ ] Learning → skill
