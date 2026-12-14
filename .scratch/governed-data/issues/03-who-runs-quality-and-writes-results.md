# Who runs a dataset's quality rules and writes the results to OpenMetadata

Type: grilling
Status: open
Blocked by: 01

## Question

A Governed Dataset needs quality rules that run on every load with visible results. Today OpenMetadata holds the platform's checks as cases on a custom test platform it does not execute, and results arrive only from a file or verified Bookkeeping receipts. Which component executes the MDM and silver checks in the decoupled design (Bookkeeping, the platform engine, or an external executor), and how do its results reach OpenMetadata on every load?

## Parts

- [ ] The decision taken with the operator, one question at a time with a recommendation
- [ ] The answer recorded under `## Answer`
- [ ] Learning → skill: name the skill line this changes, or write "none"
