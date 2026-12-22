# Mastering builds the lookups, so no stage after a load has to

Status: open
Type: task

Operator, 2026-11-18, while `--finish` was building the lookups (18 minutes and not done): "Why do we need this build-lookups,
mastering should already build this".

## Findings (five whys, from the code)

- `mdm build-lookups` writes `mastering_lookup`, rows of (token, master): the name search, the detail keys and the cross-references.
  Only the `edgar-warehouse context` search reads them, and it refuses until they are built (`NotBuilt`). Nothing in a load or a merge reads
  them.
- It is a separate stage because it was written as a read-side projection built "after a load from the masters that changed", pinned to the
  digest of the configuration, so a changed configuration starts again from the first file.
- `tokens_of(pin, body, records)` is a pure function of one master's body and its records, so a merge that has just written a master could
  write its tokens in the same transaction. The stage re-derives every master instead: on a fresh store that is every master (3.3 million
  on the hosted load, 5.2 million lookup rows after 18 minutes, unfinished).
- Counter-weights to measure, not assume: the merge's hot path ("three operations; target milliseconds"), and the kind lock a merge holds.

## Findings (the finish of a full load, 2026-12-18)

Ticket 29 (2026-12-07) has the finish bring the lookups up to date on every load. Measured on the Mac against the hosted store, load `local-20261218-all`:

- The subpipelines took 50 minutes (09:14 to 10:04 ET); the finish's `mdm build-lookups` then ran past 72 minutes, at about 28,000 masters a minute (1.15 million at 10:31, 2.42 million at 11:16 ET).
- It is a first build, not an every-load cost: the build is incremental per configuration pin, and the last completed build was 2026-11-18 (771,000 masters). It started from the first master, so the store held no progress for the current pin (a reset or a changed configuration).
- Where the time goes, from 25 samples of the build's database session (reader login): 14 idle in a transaction (waiting on the client: Python tokens and the round trip from this Mac to the hosted store), 9 in `copy` into `mastering_lookup`, 2 in the delete of old tokens, 1 reading masters. The writes wait on disk reads: the table has a primary key on `(token, entity_id)` and an index on `entity_id`, and each token is a sha256 digest, so every insert lands at a random place in the index.
- Pushing the work into SQL is not possible without a database-specific form: the tokens come from Python (`master_search.name_index`, `detail_lookups`) and a digest.
- Options, in order: (1) the merge writes each master's tokens in its own transaction (the design below); (2) run the finish builds beside the store (on AWS the worker is in the store's region); (3) a larger page (now 1,000 masters, one commit each, about 2,400 commits for 2.4 million masters): a guess until measured.

## Parts

- [x] `--finish` no longer builds the lookups: a load reads none of them. `--finish --lookups` builds them first, for whoever needs the
  context search (2026-11-18 11:07 ET; `test_a_load_does_not_build_the_name_search_lookups_and_they_are_built_only_when_asked`: `finish` took no `lookups`,
  `AssertionError: ['mdm', 'build-lookups'] not in ...`)
- [ ] ~~Measure a finish after a full build with nothing new to load (load `local-20261218-noop`): the lookups step's seconds and the whole finish's minutes; if the step takes seconds, the 72 minutes was the first build only~~ deferred to `platform-without-sources/29`: the lookup table is removed (operator, 2026-12-22: "Remove all of it (Recommended)")
- [ ] ~~Measure one page of the build with a page of 1,000 and of 10,000 masters (round trips and seconds a page) on a disposable store~~ deferred to `platform-without-sources/29`: the lookup table is removed (operator, 2026-12-22: "Remove all of it (Recommended)")
- [ ] ~~Design with the GoF consult: the merge writes each changed master's tokens in its own transaction, the configuration pin stays a~~ deferred to `platform-without-sources/29`: the lookup table is removed (operator, 2026-12-22: "Remove all of it (Recommended)")
  rebuild command, and a master merged away removes its tokens
- [ ] ~~Measure a merge batch with and without the token writes (statements and milliseconds per batch, locks) on a disposable store~~ deferred to `platform-without-sources/29`: the lookup table is removed (operator, 2026-12-22: "Remove all of it (Recommended)")
- [ ] The same question for the links table (`silver links` rebuilds it whole after every load): can the merge keep it?
- [ ] ~~Learning → skill: mdm-engineering and the runbooks~~ deferred to `platform-without-sources/29`: the lookup table is removed (operator, 2026-12-22: "Remove all of it (Recommended)")
