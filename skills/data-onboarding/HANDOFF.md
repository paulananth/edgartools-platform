# Operational handoff

Hand the source to [Data Operations](../data-operations/OPERATIONALIZE.md#accept-an-onboarded-source)
after its initial proof. Record in the onboarding log:

- Source and target identities, configuration version, agreed Mapping Documents,
  capture location and provenance, and the initial load's run and receipt evidence.
- Source semantics: record boundaries, key and duplicate policy, identifier
  namespaces and roles, coverage limits, publication and effective dates, and
  whether deliveries are full snapshots or changes. Carry excluded datasets and
  fields into the declared capture scope; exclude them before download.
- Dependencies, required inputs and code sets, destination tables, and every
  delivery outcome: stored, mastered, waiting with review, or set aside with reason.
  Retain reconciliation and the same-capture replay that finds no work.
- Approved provider-request scope and capture method, using existing authorization;
  Data Operations records the cadence, freshness expectations, monitoring and
  recovery procedure during operationalization. Unknown cadence stays explicit.

Onboarding ends when the source has run on AWS: follow
[Everything one new source needs](../data-operations/INSTALL-SOURCE.md#everything-one-new-source-needs-locally-and-then-on-aws).
Report onboarding completion separately from operational readiness. Later deliveries
use Data Operations; changed mappings use Refining Rules.
