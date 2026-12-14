# The inventory every destination reads

Type: task
Status: open
Blocked by: 04, 05

## What to build

The destination-neutral inventory: each Governed Dataset with its description, owner, domain, sensitivity labels, lineage, quality rules and results, Certified entry and exposure ceiling, derived from the rules and versioned by the rules digest. It is a one-way projection that no destination edits. An Open Data Contract Standard export of one dataset is an optional view of it.

## Done when

- The inventory is produced from the rules with no hand-edited file, and its version is the rules digest.
- The OpenMetadata publisher reads it (the catalog plan is the first adapter).
- A new source's dataset enters it by adding files, with no code change.

## Parts

- [ ] Define the inventory's shape from the catalog plan and the adapter contract in `PORTABILITY.md`
- [ ] Produce it and prove it equals what the catalog plan publishes today
- [ ] Add the optional ODCS export for one dataset and validate it against the official schema
- [ ] - [ ] Learning → skill: name the skill line this changes, or write "none"
