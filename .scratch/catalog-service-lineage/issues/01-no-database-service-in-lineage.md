# The lineage service view draws no link to the database service

Status: open

The operator, 2026-12-08: "remove edgartools-rules from lineage it is meaningless fix the skill that adds it".

OpenMetadata derives a link between each pipeline service and the `edgartools-rules` database service from the step
lineage a publish writes. The publisher writes no such link itself.

- [x] Cause found on the local server: 45 derived links; writing an existing step edge again brings one back (2026-12-08 22:14 ET)
- [x] Publish removes them last and check reports them; two tests failed before the change (publish left the links; check listed none) and the catalog tests pass (2026-12-08 22:14 ET)
- [x] The page's search index loses updates under back-to-back deletes (8 deletes left 5 shown); publish waits for each (2026-12-08 22:14 ET)
- [x] Local server: links put back and removed by the publisher's own function: 48 stored and shown, then 0; step lineage unchanged (360 links) (2026-12-08 22:14 ET)
- [x] openmetadata and data-governance lineage skills say so (2026-12-08 22:14 ET)
- [x] Review (Standards, Spec, GoF; `reviewer`): GoF none; Standards' stamp finding not valid (the commit script stamped them); Spec's silent timeout fixed, publish stops; its test failed without the fix (no error raised) (2026-12-08 22:16 ET)
- [ ] A full publish of the local catalog: check also lists 42 differences from the rules that predate this change; not run
- [ ] The `edgartools-rules` box itself stays on the service view with no link: it holds every table; not seen in the page's own screen
- [x] Learning → skill: openmetadata READBACK.md "Service links" (2026-12-08 22:16 ET)
