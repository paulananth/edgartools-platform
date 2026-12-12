# The finance and SEC packs are folders of their own

Type: task
Status: open
Blocked by: 15, 16, 17, 11, 12, 13

## Question

The files move into `packs/finance/` and `packs/sec/` by ticket 05's table. The repository's own install (tests, CI, the loader image) assembles core, finance and SEC with `bezalel pack install`, so today's loads read the same rules; ticket 01's empty install then passes with no pack.

## Parts

- [ ] Files moved; the assembled rules folder equals today's, file for file
- [ ] Tests, CI and the loader image install the two packs
- [ ] The bundle installs the core only; `skill install` copies no source (ticket 17)
- [ ] Ticket 01's steps rerun with no pack: init, rules check, doctor, an empty Gold
- [ ] Each pack's part names only what the core and the packs it needs define (ticket 16): the core's master and
  date dimension name the SEC pack's `holdings` question; finance's venue rule names an SEC code set and the SEC pack's
  listing object
- [ ] Learning → skill
