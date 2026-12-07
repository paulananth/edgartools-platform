# Taking in an external source: what it supports, and how its identifier links

Read this when a new input offers a relationship or an identifier from outside the entity's home feed (a registry, a report type, a
crosswalk), before a relationship type or an identifier link is written. It states what an input may and may not be taken to mean.
Terms follow `CONTEXT.md`; a relationship's type and ends are decided by [the relationship step](SKILL.md#5-a-relationship-its-type).
The first section states what an input means. The second and third are research recommendations for linking an outside identifier, not
accepted policy: where they differ from `CONTEXT.md` (Name Matching, Waterfall Matching), `CONTEXT.md` rules.

## What an input supports

Write, for each input, what it **identifies**, what it **links**, and what it **cannot** do, before any relationship is typed.

- **The meaning of a link is the source's own definition.** An accounting-consolidation parent is not ownership, beneficial ownership
  or control; a subsidiary list is evidence of an ownership parent, not yet a reliable edge. Each keeps its own relationship, and none
  is mapped onto another to fill a gap.
- **Absence is not proof.** A missing parent with no published reason is unknown. A published reason for no parent explains the gap and
  carries no edge. A security identifier missing from a mapping never retires the security.
- **A previous or alternate name is an alias,** never a second entity.
- **An identifier mapping is evidence, not authority.** A snapshot that maps one identifier to another shows an issuer or an operator; it
  is not merge authority. A venue code is no entity identifier. A local registry's own number is not a global business identifier and
  is not generally the entity's home identifier.
- **A title or a name string mints nothing.** It is evidence for a link once the entity it names is mastered. A security title without an
  identifier creates no instrument master (and with several classes it cannot say which one); an issuer's name never creates the issuer.
- **A service provider is not the issuer.** The party a fund census lists as adviser, agent or custodian is not the issuer of the fund's
  shares.
- **Two sources for one fact keep two edges** unless their meanings are the same. A registry's "managed by" edge stays beside the report's,
  and neither replaces the other. An input that adds a profile to a holder shares the holder's identity; it is no same-entity edge.

## Linking an external identifier to our entities (research recommendation)

The home identifier stays the key. An external identifier is added to it; it never replaces it, and it is never inferred from a name alone.

| Tier | Evidence | Research disposition |
|---|---|---|
| A | A previously adjudicated identifier, or an authoritative crosswalk whose identifier meaning and scope are proven | Verify it still names the same entity; eligible to link automatically once the gates below pass |
| B | A normalized legal name (current or former) with a compatible jurisdiction and a matching address or verified authority identifier | Reviewed by a person; the accepted rule binds a name-and-place pair only one to one in its pass |
| C | One supporting field with an exact name, or a fuzzy name with several | Reviewed by two people |
| D | A name alone, an incompatible jurisdiction or address, several plausible entities | Rejected or held; never linked |

- Candidate generation is not acceptance. No exact-name-only and no fuzzy-name-only match links on its own. A registry's number is deterministic only when the registry is proven
  and a reviewed mapping gives the number's meaning; it is not unique by itself. Market symbol, industry code and fiscal year end are context.
- **Accept only the same legal entity,** never the same brand, fund family, branch, parent or successor. Two independent evidence
  dimensions are needed unless the identifier is deterministic; name variants are one dimension, legal plus headquarters address one more.
- Reject or hold when two active entities share a name, when jurisdiction or registry evidence names another entity, or when the match is
  only a predecessor or a parent. A person who disagrees leaves the pair pending; scores are not averaged. A second reviewer confirms any rejection of an existing
  deterministic link.
- Keep each rejected pair, so a rerun does not offer the same false match again unless the evidence changes. Record each candidate's
  evidence tier, per-field outcome (equal, compatible, different, missing on either side, not comparable), score parts, and the reviewer
  and reason.
- Normalize only to compare, keep every raw value, and pin the normalization version in the run's record.

## Before an implementation tracer (research recommendation)

Prove it first on a frozen snapshot, read-only, and measure precision, coverage, enrichment yield and replay. The research proceeds to a
tracer only when:
the source's files are complete and hashed with no unexplained rejects; no proposed automatic link is a false positive and none rests on a
name alone; every collision (several candidates, a jurisdiction conflict, a successor, a parent, a category mismatch) is routed to review
with its reason; the home key is preserved and the external source cannot overwrite a fact under an undefined survivorship rule; each
kind of parent stays distinct and is not flattened into one parent pointer; the same frozen input reproduces the same result; a second
snapshot handles new, changed, lapsed, retired, duplicate and successor records without losing history; one external identifier binds to
at most one active entity; yields are reported per stratum, low coverage is never bought by loosening precision, and the bulk flow (full files plus deltas) is
bounded, observable, retryable and costed, with no rate-limited query on the production path. A failed gate keeps
that surface for analysts or review only; it does not make the source unusable.

## Examples

Read while writing this file; none is a ruling.

- GLEIF: its Level 1 file identifies the legal entity (names, form, category, status); its Level 2 file gives direct and ultimate
  accounting parents, branches, fund structure and feeders; its reporting exceptions explain a missing parent. Its registration number
  is a local registry's, not a CIK, and no CIK-to-LEI mapping was found in its mapping catalog. Its ISIN, MIC and BIC mappings are
  evidence for an issuer, a venue operator and a branch.
- SEC filings: ownership forms link a reporting owner to an issuer by role and give holdings by security title with no CUSIP; the 13F
  table gives the security by CUSIP and the manager's holding; a fund's portfolio report links the series to securities by CUSIP; a
  fund census gives the registrant, series and service providers; advisers file by CRD and name the private funds they manage.
- The edgartools library parses filings into parties and facts and holds no relationship graph; its party types carry no security or
  adviser class.
