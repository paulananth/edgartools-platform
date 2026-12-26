# Cross-reference completion

Part of the `mdm-engineering` skill: [SKILL.md](SKILL.md) says when to read this.

## Cross-reference completion

The cross-reference is the
one table of every identifier, each row the master id, the identifier kind,
the value, matching or lookup only, the source, first and last seen. Built
for one entity type first (switched on): a record may carry a list of values
for one entity type; the Merge Stage looks up every matching value: none mints, one
binds, two consolidate automatically where the rule says so (below). The one
table for the other entity types is still to build; until then the rest of this
section holds.

**What a matching rule does with several masters is data on the rule.**
`on_several: merge` merges the masters a record's values reach, the oldest
surviving, only by an identifier whose Identifier Contract states
`consolidates: true` (an identifier that names one thing however it is
listed; never a national number two masters may share). `on_conflict:
first` binds to the one master the rule's value reaches and lists the
values another master holds as the bind's `withheld`. Otherwise: review. A
record in review merges nothing.

**A filer's copy of an identifier it does not issue is lookup only.** A
source the Identifier Contract does not name in `sources` maps it as a
cross-reference; a binding rule naming that source (`on_no_match: wait`;
a rule open to every source never does) reads the cross-reference, finds the master holding the value and binds to
it, but the value is never minted, projected or counted as held, and the
binding rule may not merge (activation refuses it; a `quoted_identifier` rule, below, may). A value two masters hold reaches
both, so the record's own `first` identifier still settles the conflict.
Registration refuses a cross-reference only on a namespace the dataset
itself issues (Design 5).

**A quoted identifier merges two masters only with an agreeing name** (`family: quoted_identifier`, `bezalel/mastering/quoted.py`).
The rule names its `source`, the `identifier` that source issues, the `cross_reference` it quotes, the `holder_source` whose record key is that identifier, and the
name normalizer (`key`). Whichever record arrives last, the source's master and the issuer record's master become one when:
- the two records' names agree in that normalizer;
- each of the two masters holds the name in another of its records too, where it has any: either record may sit on the wrong master
  (a record under the quoting record's own `identifier` is the same thing, whatever its name, and does not count);
- no identifier that takes one value (`claim.reverse: 1`) has two between them.

The step reads each record as it stands, never a value an earlier revision stated. A source's record whose master states two of the
quoted identifier under its own name, before either has merged, is evidence for neither: review. Masters holding two values of it are
two things, and a pair a steward split stays split. Anything else opens the review
`possible_same_master`, as does an identifier the record gave way on when no quoted identifier settles it; the record stays on
its own master meanwhile. Of the issuer's subpipeline and the quoting source's, one `waits_for` the other: two merges running
beside each other do not see each other's new master, and neither merges nor reviews the pair.

**Before an identifier becomes a quoted value, count what it guards.** A name rule that refuses a master holding another value of
that identifier (`holds_no_other_identifier`) reads what the records hold as `identifiers`, never as `cross_references`, so a
master that held only the quoted value is no longer refused: count such masters whose name a record of the holder source states on
another master.

**A split returns records, not rows**: every revision of a record goes back with the master that record was first bound to, and so do
the records of a master the returning one had absorbed. After a `quoted_identifier` merge a record that joined later goes back by the
rule's own `identifier`, or by another identifier of the returning master when no staying record states one of its own. No value
ends on two masters: a returning record gives way on a staying record's values, and a staying one on the returning master's.

**A rule's merge** is a `merge` decision (`actor: rule:<id>@<version>`, no
survivor named). It names every live merge either side rests on
(`depends_on`), stored or made earlier in the batch; replay applies a merge
after those it depends on, even at the same time. The planner reads the
stored merges, Match Exclusions and their reversals about the masters
reached once per batch; the save repeats that read under the lock, and a
change makes the proposal stale. A pair a steward split or excluded never merges again: a binding rule's record goes to
review, and a `quoted_identifier` rule leaves the pair as it is, with no review.

**Which values a record gives its master** is decided in one place,
`bezalel/mdm/withholding.py`. Every reader that answers
"which master holds this value" or "which values does this master hold"
runs its own query, then asks it: both stores' holder lookups, the portable
carrier read, name matching's held values, the agent lookup, the planner's
re-delivered records and the master projection. A new rule about which
values count changes that module, never the seven readers. The lookup index keeps a
withheld value; the readers drop it.

MDM owns source-record identity bindings, canonical master redirects and
lookup-only cross-references. Keep those roles distinct: a cross-reference
finds records but is never a master's identifier, and merges masters only through a `quoted_identifier` rule. Binding/merging goes through
approved matching rules or authorized steward decisions, with the entity type's
Identifier Contract enforced.
RDM owns versioned code-set crosswalks; they do not resolve source records to
master entities. Use the packaged
[identity/cross-reference guidance](../data-modeling/SKILL.md#3-identity-or-cross-reference).

Onboarding/refining-rules maps lookup-only namespaces through the Dataset
Contract's `adapter.cross_references` and, where required, `adapter.cross_reference_formats`,
separately from `identifiers`. A cross-reference is kept on the source record
and shown with the master it bound to. Only a rule that names it reads it; a question finds no master by it: a master is
found by an identifier, and by name through AutoOntology. An id a question must find masters by is an identifier.

For each affected contract, prove the mapping and formatting, that the master
shows the value with its source, and that an unchanged replay changes nothing.
When inputs carry no cross-references, record the profiling evidence for that
scope instead of inventing a mapping or silently omitting the check.

## Where an identifier's value comes from, and why a record is held back

- **The issuing authority is the contract's `authority`; its `sources` are the feeds whose value joins.** The contract names the
  authority's own feed and any feed the operator accepted as a source. A feed that states an identifier it does not issue and is not
  named in `sources` maps it as a cross-reference (above): found by a rule that names the feed, never held or minted, and merged by only with an agreeing name. An
  identifier of one entity type (a security's) is never another entity type's (an entity's), whatever feed states it.
- **A record waits or goes to review for a reason the stores keep.** `binding_required` is a record waiting for a master its rule has not
  yet reached; `conflicting_identifiers` is a record whose identifier reaches a master holding another value of a key its contract
  names (`conflicts_with`). Both can be open on one record. A record held back by a classification rule is in
  the held-back table with its reason, and in silver's held-back identifier table by identifier; a record in review is in neither.
- **Read the reason before declaring a share or blaming an identifier.** Count the stage records of the feed, their open reviews by reason,
  their bindings and the masters holding each of their identifiers (counts only, through the support reader: production support's
  skill names the login). Name the identifier by the namespace the review reads, not by the one that looks suspicious: a value kept as a
  cross-reference is not the one a review compares.

### Examples

An LEI is issued by GLEIF (ISO 17442): the Company LEI contract names the GLEIF feed, and the custodians feed, and not
the Form ADV filings feed or N-PORT registrants, whose stated LEIs are the cross-references `adv_lei` and `nport_reg_lei` (each merges
two Companies only with an agreeing name). A FIGI is a Security identifier that OpenFIGI
issues, never a Company's.
A Form ADV filing states a CRD, the adviser's identity, and the CIKs Item 1.D(3) lists. Its CRD rule says `on_conflict: first`: when its CRD and a
listed CIK reach two Companies it joins the CRD's and the other's CIK is withheld; a filing whose listed CIKs reach two Companies and whose CRD
names none still goes to review.
A source may list another entity's identifier as its own (an adviser lists its fund trust's CIK). Where an entity type of records tells
that other entity apart (a fund's registrant filings), the matching rule's `name_guard` names those sources and a name normalizer: the
identifier never joins a golden record holding one of them under another name, and it is withheld; a record no quoted identifier
settles then goes to a data steward. Guard those holders only: requiring names to agree on every join parts one firm spelled two ways. The guard sees what is
stored, so the load order brings the guarded sources in first.
