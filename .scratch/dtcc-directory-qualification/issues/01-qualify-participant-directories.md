# Qualify DTCC participant directories

Type: research
Status: open

Prepare a qualification package for the DTC and NSCC directories and the FICC
GSD, CCIT and MBSD directories. The package is ready when each directory part
has a proposed mapping backed by evidence, a specific evidence blocker, or a
reason for exclusion. The [onboarding log](../../onboarding/dtcc-directories/onboarding-log.md)
has the starting evidence and pickup instructions.

This milestone is limited to qualification using retained files. Keep any
CUSIP-dependent material, Important Notices, the licensed Security Master,
and other DTCC products outside the work. Provider acquisition, production
rules, store writes, initial load and scheduling are outside this milestone.

## Checklist

- [x] Record the operator's selected directories and qualification milestone, confirmed in the planning conversation (2026-12-04 17:40 ET).
- [ ] Locate retained workbooks and supporting files. Match original capture and derived artifact hashes to the archived manifests. Record missing, different or unverifiable artifacts as blockers.
- [ ] Check profile input hashes, profiler version, settings, output hashes and applicability. Reuse verified findings, and profile affected parts only when verified retained input is available. Keep prior artifacts and row values private.
- [ ] Reconcile record boundaries and coverage for each part. Check DTC headings, blanks and overlap between numerical and alphabetical presentations, NSCC duplicate observations and MPIDs with multiple clearing brokers.
- [ ] Propose the destination, row grain, key, identifiers, account roles and relationships for each part with sufficient evidence. Leave unknown semantics and Company links unresolved and preserve source row provenance.
- [ ] Distinguish snapshot, capture and effective dates. Require a distinct source delivery to verify key persistence across deliveries.
- [ ] Check the current source engine against the original XLSX format using verified retained input. File a separate implementation ticket for any demonstrated capability gap. Record unavailable inputs as a qualification blocker.
- [ ] Record evidence and outstanding questions by dataset for automated acquisition, internal compilation and downstream redistribution.
- [ ] Prepare the private evidence package and a sanitized report with one disposition per part. Review consequential modeling decisions with the operator one at a time and record decisions actually given.
- [ ] Learning → skill. Record any reusable change through its owning skill, or record none after qualification.

## Resume

Start with capture evidence recovery in the onboarding log. Use the
[data-onboarding skill](../../../skills/data-onboarding/SKILL.md) for sequence,
[data-profiling](../../../skills/data-profiling/SKILL.md) for evidence reuse and
[data-modeling](../../../skills/data-modeling/SKILL.md) for decisions about keys
and identity. After qualification, the onboarding and operational handoff follow
the [source handoff guide](../../../skills/data-onboarding/HANDOFF.md).
