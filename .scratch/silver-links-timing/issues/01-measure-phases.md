# Measure hosted silver links by phase

Status: open

The Dec 5 daily load finished links in 13.5 minutes. The CloudWatch keeper stream received its result after exit. The finish had no phase timestamps to distinguish slow work from a stall.

- [x] Verify the incident outcome against the keeper stream and Step Functions (2026-12-05 17:27 ET).
- [x] Instrument the build with phase markers and check Python compilation and the diff (2026-12-05 17:27 ET).
- [x] Compare the linked-record SQL on PostgreSQL 16 with 150,000 invented records. The per-field JSON extraction ran in 6.17–6.53 s and the single expansion ran in 2.16–2.26 s. The returned bytes and all projected rows matched (2026-12-05 17:32 ET).
- [x] Use one JSON expansion per record and verify the real query can use the partial index, yields the same links as whole records, and retains partition, evidence and period behavior. Two PostgreSQL adapter tests and five unit tests passed (2026-12-05 17:32 ET).
- [x] Expose separate timings for assertion reads, revision folding, endpoint lookup, master-state reads, calculation and each relationship table write. The PostgreSQL progress assertion failed on the aggregate marker and passed with separate markers; eight focused tests passed (2026-12-05 17:42 ET).
- [ ] Verify phase timings in the next hosted load with the instrumented image and identify the largest phase.
- [ ] Fix the measured bottleneck and verify a successful links build within 3 minutes on a comparable hosted run with equivalent output.
- [x] Learning → skill: HOSTED-LOADS.md documents where to read the phase timings and completion state (2026-12-05 17:27 ET).
