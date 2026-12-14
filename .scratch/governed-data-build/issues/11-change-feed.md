# Does either consumer need a change feed

Type: grilling
Status: open
Blocked by: 06

## Question

Each consumer reads after a load. Does either need an event instead (a change in OpenMetadata that a steward made, or a lineage event from a load)? OpenMetadata 2.0.7 webhooks are signed with HMAC SHA256 in `X-OM-Signature` for a bearer destination; AutoOntology has no event input. If a feed is needed, which events and who receives them?

## Parts

- [ ] The decision taken with the operator, one question at a time with a recommendation
- [ ] The answer recorded under `## Answer`
- [ ] - [ ] Learning → skill: name the skill line this changes, or write "none"
