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

Onboarding is complete when this handoff and full-tree CI are complete, as the
[skill](SKILL.md#the-files-are-the-rules) says. The first AWS load needs its own authorization: once it is given, Data
Operations runs it and records its readback through
[HOSTED-LOAD-ONETIME.md](../data-operations/HOSTED-LOAD-ONETIME.md). Until that
readback exists, report the source as onboarded locally, never as run on AWS.
Data Operations then owns recurring deliveries; changed mappings use Refining Rules.

## Resume an onboarding part

Use the source log's [shared `## Resume` record](../data-platform/RESUME.md#the-record).
In `Phase`, keep a checklist per part and target; name each step's inputs,
version or digest, artifact and check result. Keep incomplete items unchecked,
including what is missing, who owns it and the action that can unblock it.
Reference private evidence without copying data values or credentials into the log.

| Evidence in `Phase` | Reuse when | Reopen or block |
|---|---|---|
| Approved findings and accepted model decision, including their artifact hashes, part and target | Approval, input and decision evidence match. | A changed approved input or decision reopens the affected mapping and its dependents. Missing or unapproved findings go to Data Profiling; missing or unresolved model decisions go to Data Modeling. |
| Source configuration and rules digest: Dataset Contract, reader, publication inputs, target and declared dependencies, including relevant shared rules and reference pins | The exact inputs to the affected target or check match. | Changed rules, dependencies or pins reopen the configuration and checks that consume them; do not silently repin. Unavailable rules or an unsupported reader, check or worker block that step. |
| Generated artifacts: configured quality, Silver specs and the reviewed Mapping Document, with paths and hashes | Each artifact and the inputs that generated or approved it match. | Reopen affected generation or review on changed inputs or artifacts. A missing artifact recorded as complete blocks reuse; a never-produced output remains an unchecked action. Use [Data Quality's evidence rules](../data-quality/RESUME.md) for measurements and dispositions. |
| Completed checks: scoped Rules and workbook checks, worker availability, Silver registration readback, local proof and repeat check where applicable | The checked artifact, rules, runtime and applicable capture match; store-bound evidence names the same destination and spec. | Reopen only dependent checks when an identity changes. For an uncertain registration, read back the spec in the intended store before another write. A mismatch, missing evidence or unreachable required store blocks the affected handoff until resolved. |

A new selected delivery reopens evidence that used the previous capture, not
an independent configuration check. A missing or altered recorded capture is
a blocker, not a new delivery. Keep stale evidence marked with what changed.

Put the **first unchecked or earliest reopened action** and its owner in
`Next action`. Hand Bookkeeping the part, target and profiles for execution
configuration. Hand checked configuration, registrations, reviewed mappings
and retained capture to Data Operations for local proof; give it any existing
run ID instead of starting another run. Bookkeeping and the Change Journal
remain authoritative for execution and delivery evidence. An unavailable
required input blocks the affected work, not unrelated verified parts.
