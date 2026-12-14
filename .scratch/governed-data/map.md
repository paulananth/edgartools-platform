# Any data becomes governed data in OpenMetadata, and insight in AutoOntology

Status: open
Labels: wayfinder:map

## Destination

A decided design (a spec to hand off) for how Bezalel, OpenMetadata and AutoOntology are decoupled: any dataset that enters through Bezalel can become a Governed Dataset (described, owned and classified, with lineage, quality rules whose results are visible, and a steward's certification), and only certified datasets reach AutoOntology for insight. OpenMetadata and AutoOntology each depend on what Bezalel publishes, not on its internals and not on each other.

## Notes

- Operator, 2026-12-13 (this session): "how to decouple data platform, openmetadata, auto-ontology, the goal is any data can be converted to governed data using openmetadata and get insights from auto-ontology, data quality rules are also missing in open ontology".
- Scope (operator, 2026-12-13: "B, with the platform as one producer always through bezalel"): every dataset enters through Bezalel; Bezalel is the one producer for both catalogs. Not in scope: a catalog or ontology fed from a database that never passed through Bezalel.
- "Governed" (operator, 2026-12-13: "all five, with 5 as the gate"): described, owned and classified, lineage, quality rules with visible results, and certification as the gate to AutoOntology. The term is **Governed Dataset** in `CONTEXT.md`.
- Fact base: [the research note](../../docs/research/catalog-ontology-decoupling-2026-12-13.md) (primary sources, 2026-12-13): AutoOntology documents no rule, constraint or check object and imports from databases only; OpenMetadata takes test results over REST and runs tests in its own pipelines; ODCS describes quality checks with no executor.
- Skills: openmetadata, data-catalog, auto-ontology, data-quality, data-governance, codebase-design. The existing proposal `docs/design/auto-ontology-openmetadata-integration.md` recommends one-way projections from the repository's configuration.
- Standing rules that bind every ticket: configuration only for a source; build generic; the platform is database neutral; the catalog is published one way from the rules; AutoOntology never writes to OpenMetadata; say what is.

## Decisions so far

- [The research fact base](issues/01-what-the-primary-sources-say.md): what OpenMetadata, AutoOntology, ODCS and OpenLineage document, and what they do not; ten open decisions that the tickets below take up.
- [The contract Bezalel publishes to both consumers](issues/02-the-contract-bezalel-publishes.md): Bezalel's own inventory is the contract, derived from the rules and versioned by the rules digest; ODCS is an optional export because it cannot hold certification, lineage, quality results or exposure.
- [Who runs a dataset's quality rules and writes the results to OpenMetadata](issues/03-who-runs-quality-and-writes-results.md): the load runs the checks in its land and merge steps, Bookkeeping receipts carry the results, and the existing publish after the load posts them to OpenMetadata; no external executor, and the finish is not involved.
- [How AutoOntology sees quality, since it has no quality rules](issues/04-quality-in-auto-ontology.md): AutoOntology gets no quality object; the certification gate is the quality claim ("every table was Certified when read"), and a failing rule on a Certified dataset is reported after each load, not withdrawn automatically.
- [Pin the OpenMetadata and AutoOntology releases and recheck the research](issues/06-pin-the-versions-and-recheck.md): the references are OpenMetadata 2.0.7 and AutoOntology v1.4.0; the claims the tickets rest on hold on both, the research note is corrected, and the local AutoOntology checkout is at v1.4.0.
- [Business definitions reach every destination from the inventory](issues/07-definitions-reach-every-destination.md): definitions are written once in the rules; the inventory feeds each catalog and semantic layer through one adapter contract; a destination never authors a definition, and a model-written description is a proposal until replaced.
- [The certification gate to AutoOntology](issues/05-the-certification-gate.md): the steward's sign-off (Certified) lives in the dataset's rules file with its approval words, adds the dataset to AutoOntology's reads, and shows in OpenMetadata as a separate tag; losing it stops the reads and keeps the imported state until an authorised cleanup; one system of record per part.

## Not yet specified

- Proof on a new source: one dataset taken from nothing to certified, with its quality result visible and one insight question answered, on a disposable store.
- Where each piece runs when hosted, and the access each needs (the readers, the catalog's bots, the MCP clients).
- How the contract between Bezalel and the two consumers is versioned and upgraded when either consumer changes release.
- Whether either consumer needs a change feed (events or lineage events) rather than a read after each load.

## Out of scope

- Data that never passes through Bezalel (operator, 2026-12-13).
