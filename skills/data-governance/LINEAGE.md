# Lineage

A steward follows one path: a data source, the steps that can fail with their
data quality checks, the trusted outputs, then the domain and the data
product the domain belongs to. The selected destination publishes native edges
for that path. Keep the mapping document in the rules repository.

```mermaid
flowchart LR
  S[Data source: feed or reference file] --> X[Step that can fail]
  K[Control: pinned run file] --> X
  S -.builds.-> K
  X --> Y[Next step that can fail]
  Y --> O[Trusted output table]
  X -. data quality checks .-> O
  O --> D[Domain: subject of the output]
  D --> P[Data product: made of domains]
```

## What is on the path

1. Data source. One per configured source. It starts the path: each feed the
   target reads, and each named reference file that no feed captures. A file
   the same target wrote on the way is not a source.
2. Control. A pinned run file a step reads is drawn once. Its inbounds are the
   feeds its contract requires, including another source when the contract
   names that source. An unread run file is not a control.
3. Steps that can fail. Capture, combine, prepare, merge, land, derive, and the
   step that reads a pinned run file. Each is its own Pipeline named
   `source:<source>:<target>:<step>` whose description lists the checks it
   declares. A read-only plumbing step, and the step that records processed
   files, are not drawn. A target whose steps are all plumbing has no graph.
   The target Pipeline keeps its tasks and its run status and carries no edges.
4. Data quality. A check belongs to the step that runs it: prepare holds back a
   record that fails a configured check, land runs the table's checks. The
   configured cases sit on the output table's Quality tab. A check is a line in
   its step, not a node.
5. Trusted outputs. The dataset a prepare step writes, the mastered tables a
   merge publishes, the Silver tables a land or derive writes, and the change
   journal from the last step when the target records processed files.
6. Domain. The subject of a trusted output. A feed, a step, a journal and a
   control are not domains. An output with no declared subject has no domain.
7. Data product. A square last on the path, made of the domains its assets
   belong to. It exists only when the configuration names its package. A feed,
   a step, a journal, a document table and a subject with no package are not
   products. A dataset that fills a package is an input of that product, not a
   product.

## What the catalog draws

The catalog has three layers and no layer shows the whole path. The service
layer shows the services that own the entities and is not the picture: it draws
no link to the one database service, which holds every table. The domain layer shows domains and the data product layer shows
products. The path is the entity graph: open a step's lineage tab to see its
sources, the steps before and after it, and its outputs; read the domain and
data product layers for the rest. Draw the whole path as the diagram above,
from the rules.

## Pipelines are jobs; lineage is detailed

A pipeline and a lineage step are two different things (operator, 2026-12-16: "Pipelines and lineage are two different
concepts, lineage is detailed pipeline is just jobs"). A **pipeline** is a job data operations runs: a target that a
subpipeline of `load-jobs.yaml` lists, so the number of pipelines equals the number of load jobs (and a standalone pipeline).
A target no load job runs, such as a capture, is no pipeline. **Lineage** stays detailed: each step a steward can see fail
is drawn with its own edges. A destination may need an entity for each step to hold those edges (OpenMetadata needs a
Pipeline); that entity is a lineage step, counted and reported apart from the pipelines. A report names both numbers and
never adds them together as "pipelines".

## How to check

Read the lineage of each step of the target, not the target Pipeline and not
the service layer. The connected nodes are the sources, the control, the
steps, and the outputs. A plumbing step is absent. When the operator asks to
see the shipped UI, open a step's lineage tab with Playwright and confirm the
same nodes. A passing API write is not that confirmation.

## Coverage and evidence gaps

State which configured targets and outputs the contract covers. Name missing
source contracts, declared checks, run evidence or destination readback that
limits the claim. Configuration establishes intended paths; run evidence
establishes observed completion, and native readback establishes what a
destination stores. Leave unsupported edges and unobserved completion
unclaimed.

## Resume the governed graph

Use [Data Platform's Resume record](../data-platform/RESUME.md#the-record) in
the existing source log. When governance stops or hands off, write the
following in that record's `Phase` and `Next action`; use `Source` for the
configured input and capture identities.

| In `Phase` | Record |
|---|---|
| Neutral graph | Source and target, graph artifact path and SHA-256 as its version, and the covered source, reference, control and output inventories. Tie each path to its configured steps and checks and the configuration paths and SHA-256 identities it uses, including rules dependencies and any selected input manifest. |
| Execution evidence | The run ID and the steps or edges it supports, if verified. Use admitted checks for unit-grain work and worker or destination evidence for run-grain work; Change Journal receipts establish processed-file delivery. Do not copy run state into the log. An offline configuration check supports intent only. |
| Destination evidence | The selected destination and scope, the graph version it consumed, and the publication and native readback artifact references and SHA-256 where available. Only readback supports a claim about the stored edges. Neither a successful publish nor run evidence substitutes for it, and it does not prove execution. |
| Gaps | Each unresolved or unverified edge by endpoints (or the missing input, step or output), what kind of evidence is missing, and the owner and action needed. Keep unverified execution or storage claims unchecked even when the configured edge is known. |

Follow the [shared resume decision](../data-platform/RESUME.md#resume):

1. **Reuse** matching artifacts and evidence for the scope they covered. Take
   the first unchecked `Next action`, with its owner and step link; do not
   retrace, rerun or republish completed work to recreate evidence.
2. **Reopen** the earliest changed dependency and only the edges and handoffs
   that used it. A changed configured read, control, check or output reopens
   the affected neutral path and dependent claims. A changed delivery or run
   reopens the execution claims that used it, not unchanged configuration.
   A changed destination-specific projection, mapping or destination state
   reopens only the affected publication and readback claims. Preserve the
   earlier refs and unaffected evidence; name the ref that changed and never
   silently repin a run.
3. **Block** the action that requires a missing completed artifact, invalid
   pinned input or unavailable evidence. Name the exact blocker, keep the
   action unchecked, and route it to the owner: Data Governance for the
   neutral graph, Data Onboarding or Refining Rules for a configuration gap,
   Data Operations for missing execution evidence, and the selected
   destination skill for publication or native readback. A gap in one claim
   does not block a separate claim whose evidence matches. Hand off the neutral
   graph and its gaps to Data Catalog for business presentation.

## Examples

SEC Company mastering:

- Sources: SEC submissions and the ticker reference. The Name Matching control is
  built from SEC submissions and the GLEIF Golden Copy.
- Steps that can fail, in order: name matching, combine, records (prepare),
  merge. Keys, main, catalog and processed are plumbing and are not drawn.
- Records writes the prepared company dataset, which merge reads. Merge
  publishes the Company master and the last step records the Change Journal.
- Domain: Company. Data product: Company master, made of the company domain.
- On the three layers: the service layer is that source's pipeline service,
  unlinked to the database service; the domain layer is the subject of the master;
  the data product layer is the legal-entity package. Name Matching, the ticker
  reference, and the journal are not that product.
- Capture is its own target: the submissions feed into the capture step.
  Merge-batch is its own target: its merge step publishes the Company master.
