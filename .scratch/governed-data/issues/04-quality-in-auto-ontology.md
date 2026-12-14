# How AutoOntology sees quality, since it has no quality rules

Type: grilling
Status: resolved
Blocked by: 03

## Question

AutoOntology documents no rule, constraint or validation object, so a quality rule cannot be carried into it. Does AutoOntology need quality at all? If it does, is the seam a readable result table on the exposure list, a readiness statement, or a description on a term or column? If not, how is it made clear that its insights carry no quality claim?

## Parts

- [x] The decision taken with the operator, one question at a time with a recommendation (2026-12-14 07:09 ET): two questions, both answered by the operator (no quality object in AutoOntology: A; a failing rule does not withdraw certification: A).
- [x] The answer recorded under `## Answer` (2026-12-14 07:09 ET)
- [x] Learning → skill: none now. The auto-ontology skill gains the statement of what an answer claims when the gate is built.

## Answer

**AutoOntology gets no quality object. The certification gate is the quality claim, and a failing rule is a report, not a withdrawal.**

1. **No quality in AutoOntology.** It has no rule, constraint or validation object and no import for one; its only import is a semantic model in native or Apache Ossie YAML, and its nine MCP tools only read (checked on v1.4.0 in the ticket for pinning versions). Quality lives in the rules, the Bookkeeping receipts and OpenMetadata, once each.
2. **What its answers claim.** Every table AutoOntology reads is Certified (ticket 05), so it has quality rules whose results a steward has seen. The claim is "every table was Certified when read". AutoOntology's answers make no claim about one answer's data. The auto-ontology skill states this where it describes what an insight is.
3. **A failing rule does not withdraw certification.** Rules fail on some rows by design: a rule that flags a row lets it land. The read-back after each load lists every Certified dataset that has a failing rule, with the rule's failure action and its row count (ticket 03's publish step). A steward withdraws certification by changing the dataset's rules file, and the reads stop as ticket 05 decided.
4. **Options not taken.** A table of the latest results on the exposure list, and quality status written into term and column descriptions through the import. Each would copy results beside the one in OpenMetadata, which breaks one system of record for each part, and the second changes the semantic model.
5. **Cost.** A Certified dataset can carry a failing rule until a steward reads the report. The report is what makes it visible.
