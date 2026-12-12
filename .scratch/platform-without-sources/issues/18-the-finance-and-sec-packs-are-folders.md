# The finance pack is a folder of its own

Type: task
Status: open
Blocked by: 15, 16, 17, 11, 12, 13

## Question

The files move into `packs/finance/` by ticket 05's table, read with its one-finance-pack ruling: SEC, GLEIF and
OpenFIGI are sources in the finance pack. The repository's own install (tests, CI, the loader image) assembles core and finance with `bezalel pack install`, so today's loads read the same rules; ticket 01's empty install then passes with no pack.

## Parts

- [ ] Files moved; the assembled rules folder equals today's, file for file
- [ ] Tests, CI and the loader image install the finance pack
- [ ] The bundle installs the core only; `skill install` copies no source (ticket 17)
- [ ] Ticket 01's steps rerun with no pack: init, rules check, doctor, an empty Gold
- [x] The core names only what it defines (ticket 16): the master and the date dimension moved with `holdings` to
  the finance pack by ticket 13 (2026-12-12 16:23 ET)
- [ ] Learning → skill
