# Rules file reference

What a `sources/<source>/source.yaml` file may say, and how MDM
reads it (`bezalel/mdm/adapters.py`, `normalize`).

## The file

```yaml
source: <source>                     # the folder name, e.g. acme.registry
bookkeeping: {...}                   # the Bookkeeping skill's section; leave it alone
bronze:
  family: <bronze family>            # the main captured-file family; name any other in a comment
dataset_contracts:
  <source_code>:                     # e.g. acme.registry.firms.v1; one per record type
    contract:
      provider: <who publishes it>
      family: <bronze family>
      schema_version: <the record shape the mapping reads>
      record_key: <plain words: what identifies one record>
      publication_key: <plain words: what identifies one publication>
      effective_time: <plain words: when a record takes effect, or unknown>
      semantics: <patch: a record changes only what it says; absence never retires>
      completeness: <plain words: what one publication covers; optional>
      nonblocking_deferred_reasons: [...]   # optional, below
      publication_families: [...]           # optional, below
      adapter: {...}                        # below
```

The folder name is the source's name: lowercase, dotted. When the repo
already names the source, or its reader names the folder, keep that name.
One folder may hold several source codes, one per file or record type, when
one reader reads them all.

## Defaults

Start every contract from these, and change one only with a reason written
beside it:

```yaml
adapter:
  retain_deferred: true           # keep a record MDM cannot take yet, with its reason
  source_record_provenance: true  # keep the record key and adapter version with each fact
  provenance:                     # never capture hashes, run ids or sync times: they stay beside the record
    native_record: <key>          # only if the reader keeps the source's own record under a key
```

When the files arrive as releases the reader numbers and verifies, also set
`publication_families` (for a full release, the family the reader names).

## Blocking and non-blocking

A record set aside for a reason in `nonblocking_deferred_reasons` does not
stop its batch; any other reason stops the batch until a person resolves it.
Only an expected, explained exclusion is non-blocking: a record outside the
approved scope, or of a kind MDM does not take yet. **A defect always
blocks:** a bad identifier (a failed check digit), a malformed record, a
missing key. Never list a defect as non-blocking.

The reason codes the code raises today:

| What happened | Code | List it as non-blocking? |
|---|---|---|
| Outside the approved scope | `outside_approved_company_scope` | yes |
| A kind MDM does not take yet | `unsupported_identity_kind` | yes |
| A valid reporting exception | `reported_parent_exception` | yes |
| A data quality exception: a critical data element is missing | `quality_<id>` | yes, always |
| Held back by a classification rule | `classification_deferred`, `classification_entity_undetermined`, `classification_not_listed` | yes |
| A relationship type not mapped yet | `unsupported_relationship_type` | yes; each run reports a count by type, so a new type is seen |
| The policy has not activated the verdict | `classification_not_activated` | no: it means the policy is wrong |
| A defect: `invalid_*`, `missing_*`, `ambiguous_relationship_period`, `unsupported_relationship_endpoint`, `unsupported_exception_category` | | never, unless the operator rules one defect non-blocking for one contract (the records still never merge; they wait for a steward); quote the ruling in a comment beside the list |

A contract that lists no reason blocks on every one. The "yes" reasons are
decided (a source's native operation; the operator for relationship types and
classification hold-backs): list
each one a contract can raise. For any other reason, ask.

## Full files and changes

`semantics: patch` means a record changes only what it says, and a record
missing from a file retires nothing. This holds even for a source that
publishes full files: MDM never retires an identity because a file left it
out. Say in `completeness` whether each file is complete or holds changes
only. A reader may require an exact `schema_version`; when it checks one,
use that value.

## Names that are part of every record's identity

`schema_version` and `adapter.version` are written into every record MDM
keeps from this source, and a source code is fixed once it is registered.
`schema_version` names the record shape the mapping reads; a reader may
require it to equal `adapter.version`. So:
- name each one once, for example `acme-firm-record-v1`;
- never reuse a name for different content;
- a change to a registered source is a new version, and the operator
  approves it. A change to a record key, the publication key or the
  identifiers needs a new source code instead: the engine refuses it within
  one source code (`PROTECTED_ADAPTER_PARTS` in
  `bezalel/mdm/store.py`). Cross-references never decide which
  record is which, so adding one is a new version, not a new source code.

## Optional envelope keys

| Key | Meaning |
|---|---|
| `nonblocking_deferred_reasons` | Reasons a record is set aside that do **not** block its batch, for example records outside the approved scope, or of a kind MDM does not take yet. Any other reason blocks the batch until a person resolves it. List only reasons you expect and can explain. |
| `publication_families` | For a source whose files arrive as numbered native publications: the families this contract accepts, for example a full release. |

## Values

The loader reads JSON values exactly:
- An unquoted `null`, `true`, `false` or JSON number is that value.
- Any other unquoted value that YAML would read as something else (`yes`,
  `no`, `010`, `2026-09-25`, an empty value) is refused, with its line. Quote
  it.
- Every other value, and every key, is text.
- Duplicate keys, anchors, aliases, tags and a second document are refused. A rules file written by a
  script needs a YAML dumper that never writes aliases (PyYAML repeats a shared
  object as an anchor).

`files.dumps(value)` writes YAML that reads back exactly.

## Paths

A path is dotted keys into one record: `firm.address.postcode`,
`firm.legal_name`. A missing key gives no value. Map from the record as the
source's parser produces it, not from the raw file, when a parser exists.

## `adapter`

| Key | Meaning |
|---|---|
| `version` | The mapping's own version name, e.g. `acme-firm-record-v1`. |
| `record_key` | A list of paths that together identify one record. |
| `record_key_format` | A named format, checked and normalized: a declared identifier type ("Identifier types", below) or one written in code (`FORMATS`, `bezalel/mdm/adapters.py`). |
| `kind` | Every record is this kind (from `KINDS`). |
| `kind_field`, `kind_values` | The path holding the source's category, and the kind for each category the source accepts, e.g. `CORP: <kind>`. |
| `probable_kind_values` | What a record in another category probably is. It sorts the record without making an identity. |
| `classification` | Instead of a kind: the Mastering Policy rule that decides it: `kind`, `rule_id`, `version`. |
| `effective_at` | The path of the time the record states for itself (when it took effect, or was last updated). Map it whenever the records carry one: without it each record takes the publication's time, if the publication states one, and otherwise none, so a source cannot win a field on recency and the run's checks report no newest record and no age. |
| `identifiers` | `namespace: path`, e.g. `registry_id: firm.registry_id`. |
| `identifier_formats` | `namespace: format`, a named format as for `record_key_format`. |
| `cross_references` | `namespace: path`: an id kept so any document can be looked up by it, **never used to join records**. Matching and binding read `identifiers` only. Decided, not built (one kind first): one cross-reference holds every identifier, each marked matching or lookup only; until it is built, map matching ones under `identifiers`. Name it for what it is (`tax_id`, or `<source>_<id>` for a source's own copy of another register's id); registration refuses a namespace that is also one of `identifiers`, or one a binding rule matches on (the kind's merge rules name them). An empty value is left out. An id of another kind of entity goes on that kind's contract, not here. Look one up with the context command: `<kind> <namespace>:<value>`. |
| `cross_reference_formats` | `namespace: format`, a named format as for `record_key_format`, for a cross-reference. |
| `name_id` (a cross-reference) | **Only when the records carry no id another source shares.** Map the name: `cross_references: {name_id: <name path>}`, `cross_reference_formats: {name_id: name_id@1}`. The format keeps every token of the name (a share class or series number stays), so one name gives one id in every source, and the context command's `<kind> name_id:<id>` finds the masters named so. Lookup only, like any cross-reference. Measure it first with the data-profiling skill's `match_names.py`. |
| `reading` | The record's fields and matching values, read by the configured engine: the contract's one statement of them (registration refuses `fields`, `matching` and `field_shape` lists). One table, `mapped`, read from the whole record (`each: .`), with two object columns: `fields` (`mdm_field: expression`) and `matching` (`name: expression`, the values the matching rules compare, kept with the record outside its fields; `fields: {}` when there are none). Each field and matching value is a `value`, a `join` or an `object` of them: the Mapping Document shows each one's source path and refuses a computed one (`choose`), so compute it in an earlier step of the source and read its result. Name fields as MDM already names them for the kind (its field list in code, or, for a kind with none, its consumer spec; see Examples). For text, write `value: {path: <path>, path_mode: literal, type: text, null_if_blank: true}`: blank text is no value, and a value that is not text sets the record aside (`invalid_field_shape`). An address is `object: {fields: {<part>: <value, with trim: true>}, omit_nulls: true, null_if_empty: true}` with any of `street`, `street2`, `city`, `region`, `postcode`, `country`; a list of lines is `join: {path, item_path, separator, trim, skip_empty}`. Expressions are the source engine's (`skills/data-platform/READING.md`); the workbook and the catalog read each field's path from here. |
| `relationships` | A list. Each has `type` (or `type_field` + `type_values`), `target_key` (paths), `target_source` (the other end's source code), optional `source_key` and `source_source` when the link starts at another record than the one stating it (a relationship record that starts at another record of the same source), `valid_from`, `valid_to` and `properties` (paths), and `scope`: fixed text, `<Provider> <relationship family>` (for example `ACME ownership`), not a path. Name each property after its source field with a `source_` prefix, so it cannot be mistaken for an MDM value. The `type` must be a code in RDM code set `mdm-relationship-types` (below). A path reads one value; for a list, `each: <path>` makes one link per item, its paths starting `item.` (an item with no target key makes no link), and `find: {<name>: {in: <path>, where: {<path>: <text>, a list of texts (any of them), or {path: <path>}}}}` adds the first item of another list whose `where` paths all match, read under `<name>.`; a `where` path through a nested list matches when any element does, and no match leaves `<name>.` paths empty. Neither name may be a field of the record; a mapping that breaks this, or a `find` without `in` and `where`, stops the run. A link in a capacity (a type with `capacities`) names it with `capacity` (fixed text) and replaces `valid_from` with `on` (the record's event date) and `held` (a boolean: true is held; false or absent is a drop, since each record restates its capacities; any other value sets the record aside, `invalid_field_shape`), both required, and an optional `title`: each record is a dated sighting, and the Merge Stage folds the sightings into periods. A link's times are read as they are, unless `time_format` says otherwise: `instant` reads ISO 8601 instants; `date` reads a calendar date (`YYYY-MM-DD`) as the instant its day starts in UTC; a value that is not one sets the record aside (`invalid_time`). Three optional rules set the record aside, each with its own `reason` (list it in `nonblocking_deferred_reasons` when it must not stop the run): `ends: {reason}`, a record whose link names no end (without it, a link with no end is no link); `interval: {reason}`, a link with no start (`valid_from`, or `on` for a capacity), or an end not after its start; `status: {path, values, need_end, reason}`, a status outside `values`, or one in `need_end` with no end. |
| `profiles` | A role profile: `role`, `authority`, `registration`, `jurisdiction`, `valid_from`, `valid_to`, `fields`. |
| `provenance` | `name: path` kept with each record. Only values that stay the same across captures (the source's own record); capture hashes, run ids and sync times stay beside the record. |
| `source_record_provenance` | `true`: keep the record key and adapter version as provenance. |
| `retain_deferred` | `true`: keep a record MDM cannot take yet, with its reason. |
| `native_member` | For a source parsed by native code, the member this contract maps. |

## Identifier types

A new identifier is configuration: declare it once in
`rules/identifiers/<name>.yaml`, and never write it in code. The engine reads
every declaration the same way, for every caller: a Dataset Contract's formats,
matching, quality and silver checks, and a source contract's `check:
identifier` (with `identifier: <name>`). A declaration is one of two forms.

**A checked identifier** (`parts`) gives the format `<name>` (for
`record_key_format`, `identifier_formats` and `cross_reference_formats`) and
the normalizer `normalize_identifier@<name>-v<version>` (for an Identifier
Contract and a matching rule).

| Key | Meaning |
|---|---|
| `identifier` | The file's name. |
| `version` | A whole number from 1. Any change to the file is a new version, so a normalizer an approved contract names never changes under it; a test holds each version's digest and fails on a change in place. |
| `description` | What the identifier is, in plain words. |
| `parts` | The identifier from left to right: each part a `length` (and a `longest`, for a part that may run longer) and the `characters` it may hold: `digits`, `letters` (A-Z), or one character such as `"#"`. |
| `case` | `upper` (the value is upper-cased) or `as filed`. Outer spaces are always trimmed. |
| `check_digit` | A family, named as data-profiling names it (a family that cannot read a character the parts allow is refused): `mod 97-10`, `mod 11-2`, `mod 11-10`, `mod 37-36`, `luhn`, `luhn over letter values`, `luhn over letter digits`, `luhn over letter values from the left`, `damm`, `weighted sum 1 3 1 7 3 9 1 mod 10`. Leave it out when there is none. |
| `refuse_one_repeated_character` | `true`: a run of one character (all zeros, all nines) is a stand-in for none, refused even when its check digit holds. |
| `refuse_all_zeros` | `true`: a value of zeros only is refused (a number with no zero value). |
| `stand_ins` | Other values written for none, refused as kept (trimmed, and upper-cased when `case` is `upper`). |
| `pad` | One character a kept value shorter than the parts' longest is left-padded with (`"0"`). |
| `refusal` | The reason a refused value is set aside; default `invalid_<name>`. A wrong check digit is `<refusal>_checksum`. |
| `compared_as` | How a matching rule compares two values: `case`, the `characters` kept (any other dropped; `decimal digits` keeps a decimal digit of any script) and `leading_zeros` (`kept` or `dropped`, after the characters). Default: the format's case, every character, zeros kept. |

**A normalizer that drops characters needs the reading to store the identifier without them.** The store keeps an
identifier as the reading states it, and matching looks up the normalized form: a value stored with the dropped
characters (leading zeros) is never found by a later dataset that files the same identifier, so each dataset makes its
own master. Strip in the reading what the normalizer strips, then prove it: stored identifiers equal distinct values.

**An id made from words** (`made_from`) is for a record with no id another
source shares. Its format is `<name>@<version>`; it has no normalizer, and
the version is in the id's text.

| Key | Meaning |
|---|---|
| `made_from` | The parts, in order. Each reads the item itself, or the `fields` of an item that is a mapping (their text in order), `as` `words` (NFKC, case folded, the runs of letters and digits) or `written` (every space removed), `joined_by` the text between words, and `when_empty`: `refuse` (default) or `no id` (the record keeps its other keys). |
| `hash` | `sha256`, of the format name and each part, each after the byte 0x1F. |
| `refusal` | The reason an item with an empty refused part, or not a mapping where fields are read, is set aside. |

Write the declaration from the profiling finding: its shape gives `parts` and
`case`, its check-digit family gives `check_digit`, and its stand-ins say
whether to refuse runs. A declaration the build cannot run (an unknown key or
family) stops the import, so a test run catches it. They are read from the
rules folder the process runs with (`BEZALEL_RULES_ROOT`), not from a `--root`
passed to one command, and an export of the Rules Database carries them.

## Publication proof

What a provider's whole publication must prove before its records are attested is configuration:
`sources/<source>/publication.yaml`, read by `publication.attest_publication(source=...)`. It names the members and the
version each is published under, the archive formats (a member's reading is `<readings>-<format>.yaml`), the metadata
fields holding the content date and the predecessor, each file content with its predecessor rule (`none`, or
`before_content_date`), the header references a reading checks (each a metadata `field`, written `as` an instant or
text), and `attestation_version`, the text hashed into every attestation (never change it). The read stops at the
publication's own stated record count; one record is held at most 1 MiB. A second provider is a second file.

## Relationship types

Every relationship type MDM masters is a code in versioned RDM code set
`mdm-relationship-types`. It owns the code's label, definition and source, allowed
endpoints, endpoint profiles, hierarchy rules, capacities and other type
constraints; see
[data-modeling](../data-modeling/SKILL.md#what-the-platform-already-says)
for their attribute locations. The Mapping Document is a generated view, not
another vocabulary authority. The Mastering Policy pins the code set
(`pin: mdm-relationship-types` in the ark's `rules/merge/relationships.<ark>.yaml`,
its version and sha256 in `rules/merge/reference-pins.<ark>.yaml`), so a new version
is a new pin, a new policy, approved by its digest. Inspect that version before
proposing a missing attribute; change RDM through its approved version workflow,
never by hand-editing published canonical rows. A new type using supported
properties needs no code change: draft a new code set version (data-profiling,
"Reference data") with the type as a code whose `definition` is its plain words
and source and whose `properties` are its rules:

```yaml
code: <TYPE_NAME>
label: <Type name in words>
definition: <what a link of this type says>. Source: <the source or standard>.
properties:
  from: [<kind>, ...]          # the kinds at the start (the child, for a parent link)
  to: [<kind>, ...]            # the kinds at the end
  from_profile: <role>         # optional: a role profile the start must hold over the period
  to_profile: <role>           # optional: the same for the end
  hierarchy: true              # optional: the links form parent chains
  cycles: invalid              # a hierarchy: invalid (held back) or review (kept and reviewed)
  one_parent: true             # optional, a hierarchy: one parent at a time per scope
  ultimate_parent: accounting-chain-v2   # optional, a hierarchy: derive each record's ultimate parent
  ultimate_type: <TYPE_NAME>   # with ultimate_parent: the declared type it is written as
  keeps_start: true            # optional, no hierarchy: a link keeps its first start
  ends_parent_links: true      # optional, no hierarchy: a succession ends the ceased entity's parent links
```

After the new version is pinned and approved, run `bezalel rules catalog publish --root install/rules` (the
assembled folder, never `rules/`): the type appears as one glossary term, in the glossary of its first `from` kind,
with its allowed endpoints and capacities in the description. A type is a value of the silver `relationship`
table's `relationship_type`, so it gets no catalog table. Check the term in the
catalog after the publish.

A capacity (a person's link in a capacity, dated by sightings) is a child code
`<TYPE_NAME>:<capacity>` under its type. The Rust engine
(`crates/source-contract/src/relationship_types.rs`) reads the pinned rows and
is the one check, at registration and before every calculation: it refuses an
unknown kind or property, a hierarchy that does not say what its cycles do, an
unknown ultimate-parent algorithm, and an ultimate parent without its
`ultimate_type`. A policy that pins no types masters no link: each reported
link goes to review as unsupported.
A new type rule is one typed field of `TypeRules` in that file, its check beside it, and the calculation in
`relationships.rs` reads the field (`rules.keeps_start()`), never a rule's name from an untyped object; a Rust test
refuses a rule's name written in the calculation. An ultimate-parent algorithm is one `UltimateParent` variant. The
agent context words a link with the code set the policy that mastered it pins (`context.relationship_definitions`).
Agents read every mastered link through `mdm.relationship_context`, and a
parent chain through `mdm.relationship_chain(entity, type, max_hops)`.

## Reading MDM's context

`bezalel context` reads what MDM already holds, read only, as JSON of
at most 8 KB. Use it before proposing a kind, an identifier or a relationship
type, and cite what it showed in your question to the operator.

- `bezalel context <kind> --search "<words>"`: entities whose name
  matches, best first.
- `bezalel context <kind> <namespace>:<value>`: the one entity carrying
  that identifier (or cross-reference id, lookup only), with its fields, each
  field's winning source, and its source records.
- `bezalel context relationship <entity id> --hops 2`: its links, both
  ways.
- `--as-of <time>` reads what was true then; `--as-at <time>` what MDM had
  recorded by then, for entities and for relationships (links as recorded
  then, of those holding now; names as MDM holds them now, said in
  `trust.current_parts`). Follow `next_step` in each answer.

What each kind means is its code's `definition` in `mdm-kinds`; what each
relationship type means is its code's `definition` in `mdm-relationship-types`.
A new kind adds its code there (`golden_records: true`) and its rules file in the same PR; a test fails until both exist.

## Merge rules

Each source's `sources/<source>/merge.yaml` gives its `rank` for each kind it
fills (the lower wins every field it fills) and holds its matching rules; the
rules check refuses two sources of one rank, and the install's own
`rules/ranking.yaml` may override a rank. `rules/merge/kinds/<kind>.yaml` holds
the kind. One field may have
its own rule, `fields.<name>`: it takes `defaults` and changes any part of
it, such as `sources` (its own order), `clear_sources` (who may empty it),
`max_age_days` or `allow_unknown_effective`: one source may win one field
while another wins the rest (Examples). No field rule asks the sources to
agree: mastering keeps good values, not blanks. The first-ranked
source wins; the losing values that differ stay beside the winner as its
`conflicts`, and the `master_field` view counts them (`conflict_count`).
Propose a field that must agree only with real disagreeing examples in hand.
Its comments record
which of a source's values fills a field that two sources share. Adding a
source to a kind's ranks, adding a field or adding a kind changes what MDM
decides. Each one needs the operator's
ruling and approval. Every source whose records are of a kind must be in that
kind's ranking (a `rank` in its `merge.yaml`), or its batch fails: adding it is such a change.
A relationship record becomes a link only once a matching rule joins its
record to the kind's records. A matching rule on an identifier names one
namespace, and only one that has an Identifier Contract in a kind file
(`identifiers`); a new joining identifier is its contract and its rule, with
no code. Its `when`
may add record tests (`evidence_present@1`, `field_in_set@1` and the other
classification tests) that narrow which of the source's records it applies to,
read on the record alone: for example a matching value a reading sets only on
some records (`provenance.matching.<name>`). A rule that creates records
(`on_no_match: mint`) must name a source its Identifier Contract lists.

Not expressible yet, so log them: a publication-level contract (a reader's
list of approved identifiers, or the files that make one release), a kind
taken from a record in another file. A source placeholder that means "none"
is a data quality fix (`blank_values@1`, below).

## Data quality

`sources/<source>/quality.yaml` holds the checks and fixes run on each
record after the mapping and before the merge
(`bezalel/mdm/quality.py`):

```yaml
version: <quality version name>       # e.g. acme-firm-quality-v1; a change is a new name
quality:
  <source_code>:                      # a Dataset Contract of this source
    fixes:                            # run first, in order
    - id: <lower_case_id>
      fix: <fix>@<n>
      args: {...}
    dq_checks:                        # run after the fixes, on the fixed values
    - id: <lower_case_id>
      test: <test>@<n>
      value: <path>                   # fields.<name>, fields.address.<part> or matching.<name>
      on_fail: exception | withhold | flag
      args: {...}
```

The loader puts each entry into its contract as `contract.quality` (with the
file's `version`), so the contract's digest and one approval cover both. Do
not write `quality` inside `source.yaml`: the loader refuses it.

| `on_fail` | What happens |
|---|---|
| `exception` | For a missing critical data element. The record is set aside as `quality_<id>`: it never merges and never stops the run, and waits as an open exception until it is fixed or ignored. List `quality_<id>` in the contract's `nonblocking_deferred_reasons`; registration refuses the contract otherwise. |
| `withhold` | The value stays on the record, but no matching rule uses it (`provenance.quality.withheld`). |
| `flag` | Only counted. |

Checks:

| Test | Args | Passes when |
|---|---|---|
| `present@1` | | the value is filled |
| `in_set@1` | `values` | the value is empty or one of `values` |
| `pattern@1` | `regex` | the value is empty or matches all of `regex` |
| `identifier_check_digit@1` | `identifier` | the value is empty or passes the check digit of that declared identifier type |
| `placeholder@1` | `values` | the value, letters and digits only, is not one of `values` and not all zeros |
| `registered_agent_address@1` | `markers` | no marker is in the address's street lines |
| `in_hierarchy@1` | `table`, `sha256`, `field` (the path of the record's parent code) | the value or its parent is empty, the value is not a code of `table`, or the record's parent is the parent `table` gives the code (a pinned RDM version with a hierarchy); a code at the top with a parent given fails |
| `in_reference@1` | `table`, `sha256` | the value is empty or a code of the reference data the Mastering Policy pins as `table` (`merge/reference-pins.yaml`, a published RDM version); `sha256` must be that pin |

Fixes (each keeps the original under `provenance.quality.fixes`):

| Fix | Args | What it does |
|---|---|---|
| `blank_values@1` | `field`, `values` | a value in `values` becomes empty, so it reads as unknown |
| `name_state_marker@1` | `name`, `target` | a state tag at the end of a name (`/XX`) fills an empty `target` |
| `standardize_address@1` | `field`, `into` | writes a matching copy of the address to `into` (`matching.<name>`): upper case, USPS street words, no suite or floor, a 5-digit ZIP. The address MDM shows is not changed; it counts as a fix only when the copy differs |

A fix that corrects a value (`blank_values@1`, `name_state_marker@1`) changes
the field MDM shows and merges on; the original stays on the record. A test
or fix not in these tables is new code: log it for a ticket.

## Mapping Documents

`bezalel rules mapdoc write|diff|check [--only <source, kind, pipeline or relationships>]`
generates Mapping Documents from rules and pinned published RDM rows alone,
with no database. They describe configured mappings, not landed facts or
mastered relationship evidence. Supported steward edits still use the existing
review/import workflow into the owning configuration, with Notes retained;
workbook cells are not an independent relationship-vocabulary authority.

| Workbook | Sheets |
|---|---|
| `sources/<source>/MAPPING.xlsx` (every configured source) | Source, Fields (MDM field or matching only), Identifiers, Critical data elements (a `present@1` check with `on_fail: exception`), Data quality, Who wins, Notes |
| `rules/merge/kinds/<kind>.xlsx` | Kind, Preferred sources, Who wins each field, Classification, Matching rules (each condition in plain words), Notes |

Source workbooks also contain Pipeline targets and Pipeline steps. Standalone
pipelines have `rules/pipelines/<pipeline>/MAPPING.xlsx`; pinned relationship
types and capacities have `rules/merge/relationships.xlsx`. A workbook keeps
Notes when regenerated. For complete business coverage, semantic naming and recovery, read [CATALOG.md](CATALOG.md).

Every row names its rules path. A list longer than 12 values shows as a
count. Critical data elements are the checks with `on_fail: exception`. Notes (Note, About, Who, When) is kept on `write`. A new workbook
starts it with the comments in its rules files. `diff` prints each changed
cell, and `check` fails on any.

## The Data Catalog

`bezalel rules catalog plan|publish|check [--root <rules>]` works from
the rules files alone. `plan` prints the catalog as JSON; `publish` makes
the OpenMetadata catalog equal to it, using
[Data Platform connection setup](../data-platform/SKILL.md#connection-urls-and-environment).
It is one database service, `edgartools-rules`:

| Database | Schema | Tables | Columns |
|---|---|---|---|
| `sources` | one per source | one per feed, one per Dataset Contract | a feed: the keys naming a captured file; a dataset: each source path it reads, with its use (identifier, record key, MDM field, matching only, kind) |
| `mdm` | `clean` | one per kind | each MDM field: the datasets that fill it in order (the first with a value wins) and the rule |

Lineage runs from a feed to the datasets that read its files, and from a
dataset to its kind, column by column (an address's parts all feed one
field; matching-only paths feed none). A dataset's critical data elements
are in its description. The service description carries a sha256 of every
rules file, so a reader can tell which rules it shows. `publish` creates or
updates what the rules name and hard-deletes, inside `edgartools-rules`
only, the tables, schemas and lineage they no longer name; publishing the
same rules again changes nothing.

The catalog also publishes pinned relationship type definitions and capacities,
all dataset quality rules, and native pipeline definitions for every source and
standalone target, with task operations, checks and downstream dependencies.
The configuration-only publisher emits vocabulary, not domain-to-type or
identity-to-type relationship-fact edges from configured endpoint kinds. It
does not read live relationship evidence. Definitions are not activation or
fact evidence; unknown facts leave vocabulary and genuine metadata lineage
publishable. For actual MDM links, retained assertions and landed Silver
references, follow
[Confirm relationships before showing them](../data-catalog/SKILL.md#confirm-relationships-before-showing-them).
`check` reads back the owned metadata and lineage, including pipeline tasks,
and fails on drift; it does not establish business truth.

Full business completion also requires native entity domains, glossaries,
meaningful asset/column definitions and associations, and named quality cases.
Discover kinds from configuration; do not hardcode entity lists or patch examples
with rename dictionaries. The technical plan/publish/check commands do not prove
these additional native objects exist; inspect support and record capability gaps.
See [Business catalog](CATALOG.md) for test-first, scoped reset and API-only checks.

A catalog server on a laptop: `docker compose -f
infra/openmetadata/docker-compose.yml up -d`. Verify the pinned server version
through `GET /api/v1/system/version`; use APIs/CLI only, never a browser.

## Examples (worked)

Every file under `sources/` is a worked example. Read them all before
writing a new one.

The examples above in plain words, from today's sources:

- Fields: Company's are the `fields` of `sources/sec.company/source.yaml`;
  Person's are in its consumer spec, `docs/specs/person/consumer.md`.
- Joining identifiers: `cik`, the one Identifier Contract today; a ticker on a company's record belongs
  to the security's contract.
- A link starting at another record: a GLEIF relationship record starts at its
  child's Level 1 record. A matching address: GLEIF's headquarters address
  beside the legal address MDM shows.
- One field's own sources: `fields: {address: {sources: [gleif.level1.v1,
  sec.company.v1]}}` makes GLEIF win the address while SEC wins
  every other field.
- A native operation: GLEIF's. A state tag: SEC's `/DE`. An ISO 17442
  identifier: the LEI.
