# The finance and SEC packs are folders of their own

Type: task
Status: open
Blocked by: 15, 16, 17, 11, 12, 13

## Question

The files move into `packs/finance/` and `packs/sec/` by ticket 05's table. The repository's own install (tests, CI, the loader image) assembles core, finance and SEC with `bezalel pack install`, so today's loads read the same rules; ticket 01's empty install then passes with no pack.

## Parts

- [ ] Files moved; the assembled rules folder equals today's, file for file
- [ ] Tests, CI and the loader image install the two packs
- [ ] Ticket 01's steps rerun with no pack: init, rules check, doctor, an empty Gold
- [ ] Learning → skill
