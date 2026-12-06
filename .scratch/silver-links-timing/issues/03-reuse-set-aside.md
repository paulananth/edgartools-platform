# Reuse a verified set-aside snapshot

Status: open

The Dec 5 hosted finish spent 368.2 seconds on set-aside while its company prelude loaded zero new documents. Read deferred identities and the identifier rules, then reuse a published snapshot whose contents match its receipt. Keep a full rebuild for a changed input, rule or output.

- [x] Prove the PostgreSQL input and output checksum queries with 715,177 invented rows each. The grouped queries took 1.95 s and 2.67 s respectively on the disposable local database (2026-12-05 19:54 ET).
- [x] Prove the second unchanged build skips formatting and writing. The new adapter test failed without the reuse marker and passed with the receipt (2026-12-05 19:54 ET).
- [x] Check additions, removals, corrected input under the same ID, changed identifier rules and a same-count edit to the published snapshot. Six PostgreSQL adapter tests, including a migration over a populated snapshot,, three MySQL adapter tests and seven links tests passed (2026-12-05 19:54 ET).
- [ ] Apply the Silver receipt migration and classification-source index to the hosted store, then deploy the merged loader.
- [ ] Verify a comparable hosted finish, comparing the first seeded snapshot and a second unchanged finish against the three-minute target.
- [x] Learning → skill: HOSTED-LOADS.md records how to tell a seeded build from a reused snapshot (2026-12-05 19:54 ET).
