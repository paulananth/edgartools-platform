# The contract Bezalel publishes to both consumers

Type: grilling
Status: resolved
Blocked by: 01

## Question

Bezalel is the one producer. What is the neutral artifact it publishes that OpenMetadata and AutoOntology each read: a repository-owned inventory export (domains, assets, fields, lineage, quality definitions, exposure list), an Open Data Contract Standard contract per dataset, or both? Who versions it, and how does any new source's dataset get into it by configuration alone?

## Parts

- [x] The decision taken with the operator, one question at a time with a recommendation (2026-12-14 06:27 ET): two questions, both answered by the operator (A, then "derive it from the rules digest").
- [x] Test ODCS on a real dataset before deciding (2026-12-14 06:27 ET): the `sec.ipo` `ipo_filing` silver spec (7 columns) written as an ODCS 3.2.0 contract passes the official JSON schema with 0 errors; three broken copies each fail, so the check rejects bad input.
- [ ] ~~Import the ODCS contract into the local OpenMetadata server~~ deferred to ticket 06: the server is up, but its login is in a private `.env` and was not read; the decision does not wait on it.
- [x] The answer recorded under `## Answer` (2026-12-14 06:27 ET)
- [x] Learning → skill: none. This is a design decision; the data-catalog skill changes when the inventory is built.

## Answer

**The contract is Bezalel's own inventory, versioned by the rules digest. ODCS is an optional export.**

1. **One canonical artifact.** The inventory holds each Governed Dataset: description, owner, domain, a sensitivity label on each field, lineage, quality rules with their results, exposure to the semantic layer and the steward's certification. OpenMetadata and AutoOntology each read a one-way projection of it. Neither reads the other, and neither reads Bezalel's internals.
2. **ODCS is a projection, never the source.** It is a standard view of one dataset and OpenMetadata 2.0.7 can import it. It cannot be the contract, because the ODCS 3.2.0 schema has:
   - no certification (a top-level key is rejected; only free-text `customProperties` fit);
   - no lineage (only a per-column source object);
   - no place for a quality result (a check can be stated, never its result);
   - no exposure list.
   Certification is the gate to AutoOntology, so the gate cannot live in ODCS. A second canonical copy (both) would give two sources of truth.
3. **Derived, never edited by hand.** The inventory is computed from the rules files. Its version is the rules digest (`rules_digest`: one sha256 over every rules file). A new source's dataset enters when its files are added, with no code change; the digest then changes.
4. **Known limit.** The digest covers the whole rules set, so it says that something changed, not which dataset. Change detection per dataset is left to the versioning item in the map's fog.
5. **What the converter needs.** The silver spec holds no owner, domain or certification; the catalog products file holds the domain. An ODCS export needs a converter over the inventory, not over the silver spec alone.
