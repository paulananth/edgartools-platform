# Measure hosted silver links by phase

Status: open

The Dec 5 daily load finished links in 13.5 minutes. The CloudWatch keeper stream received its result after exit. The finish had no phase timestamps to distinguish slow work from a stall.

- [x] Verify the incident outcome against the keeper stream and Step Functions (2026-12-05 17:27 ET).
- [x] Instrument the build with phase markers and check Python compilation and the diff (2026-12-05 17:27 ET).
- [ ] Verify phase timings in the next hosted load with the instrumented image and identify the largest phase.
- [ ] Fix the measured bottleneck and verify a successful links build within 3 minutes on a comparable hosted run with equivalent output.
- [x] Learning → skill: HOSTED-LOADS.md documents where to read the phase timings and completion state (2026-12-05 17:27 ET).
