# Data modeling requirements

The boundary of the data-modeling skill. Decided from `CONTEXT.md`, the entity types
(RDM code set `entity-types`), `PROFILE_ENTITY_TYPES` (`bezalel/mdm/evidence.py`), the entity types'
Identifier Contracts (`rules/merge/entity_types/`), the relationship types
(RDM code set `mdm-relationship-types`), and the approved specs
(`docs/specs/rdm/spec.md`, `docs/specs/agent-context/spec.md`,
`docs/specs/profiling/`).

## Scope

Data modeling decides where one part of a data set sits before anyone writes
a contract or starts a load, and reviews the model itself. In scope:

- **Class:** master data, reference data, relationship, transaction data or
  metadata, from data-profiling's approved findings; the skill does not
  measure the files again.
- **Master parts:** which entity type, a code of the RDM code set `entity-types`; a profile hangs on an entity type and is
  never an entity type.
- **Identity and cross-reference:** identity only from the namespaces an entity type's
  Identifier Contract declares; every other identifier is a cross-reference,
  lookup only; an id made from a name only where no id exists.
- **Reference parts:** the code set, and where each field of a code goes
  (label, definition, synonym, parent, crosswalk with its match type, an
  outside standard), plus the usage and hints agents read.
- **Relationships:** the type, existing or inverse types first, the ends'
  entity types and profiles, capacities, hierarchy rules, dates, and whether it is
  onboarded with its masters.
- **Transaction parts:** the silver spec data-profiling wrote (grain, key,
  links to masters, time columns, load mode), as advice.
- **Gold warehouse:** from those approved final outputs, the technique, one
  fact grain, the conformed dimensions and the current or history scope.
  Gold uses dimensions and facts, with a separate dimension view per mastered
  entity and shared master keys for fact joins. The method applies to any
  business domain: approved configuration supplies entities, fact grains,
  inputs, keys, relationships and time scope to one reusable modeling path.
  First check whether direct mirror reads satisfy the consumption requirement.
  dbt is needed for required Gold transformations, not for mirroring or direct
  reads; its writable destination needs explicit naming approval. The method
  and dbt implementation requirements are [GOLD.md](GOLD.md).
- **Time:** business time and recorded time kept apart for every part.
- **Final exposable outputs:** from requirements, mappings and approved profile
  evidence, propose the final master/silver table list and each output's
  current/history scope. Include it in the existing requirements-and-mapping
  approval; one approved configuration guides mirroring, AutoOntology and the
  OpenMetadata projection. Data modeling proposes and never approves or activates.
- **Child parts:** a part a master has many of, on the master id, with a key
  proven unique on the data (the provider's own unit first).
- **Proving the model:** archetype cases run in memory over the captures in
  every load order, then the whole population counted, before a build.
- **Reviewing the model:** overlapping or unnoted inverse types, names that
  hide their contents, reference data outside RDM, crosswalks to code sets RDM
  does not hold.

Out of scope: profiling the bytes; writing `source.yaml`, `quality.yaml`, a
configured `read:` contract, a code set version, a dbt model or a semantic
view; approving findings or versions; switching a rule on. Those belong to
data-profiling, data-onboarding, data-quality, data-platform, refining-rules,
aws-snowflake-operations and semantic-views; which one receives each item, and
from which artifact, is [SKILL.md](SKILL.md), "Decisions, artifacts and handoffs".

## Use when

The operator asks what a part is in the model, which entity type or code set a
column belongs to, whether an identifier may join records, how a code list or
a relationship should be modeled, how approved final tables become a Gold
fact and its conformed dimensions, or for a review of the model. Use it after
approved findings exist, or to say that they do not.

## Refusals

- Do not approve findings or versions, and do not record words the operator
  did not say.
- Do not guess a class, a key, a link or a meaning; an unknown stays unknown,
  with the failing tests named.
- Do not add an entity type, an identity namespace, or a second type for one fact:
  each is an operator ruling.
- Do not treat a cross-reference as identity, or similar names as one entity.
- Do not write rules, contracts, quality files or code set versions.
- Do not request anything from a provider (its site, API or documentation)
  without the operator's permission for that request (`CLAUDE.md`).
- Do not write a value from the data into a public repository (a committed
  decision, proof report or example): counts, shapes and invented examples
  only.

## Built

- The RDM spec is approved and built: the `rdm`
  database, the policy's pin of its reference data.
- `bezalel context <code set>` reads RDM's code context view;
  `bezalel rdm list` and `rdm describe` give a code set's meaning,
  version, usage and hints.
- Name-based matching is built: an id made from a name, a
  cross-reference, only where no id exists.

## Open questions

1. A view of each table's context is specified but not built; until then
   the silver spec is read from the findings.
2. A review found two pairs of overlapping parent types and
   unnoted inverse fund types (the skill's Examples): rulings for the operator.
