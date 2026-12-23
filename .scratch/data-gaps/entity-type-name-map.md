# The name map: "kind" to "entity type" (data-gaps 23)

The condition the operator agreed to: no id changes and nothing is reloaded. A word that sits inside a stored body
(a record, a decision or a rule version) stays, since the platform reads those bodies back by that word.

## Rename

| Where | Now | New | What it costs |
| --- | --- | --- | --- |
| MDM golden record, columns | `golden_record.kind`, `kind_version` | `entity_type`, `entity_type_version` | Renamed in place at the hosted cutover |
| Silver, column | `master_binding.kind` | `entity_type` | Renamed in place at the cutover; the spec registers again |
| Silver, column | `held_back_identifier.probable_kind` | `probable_entity_type` | The same |
| Gold and semantic views | columns and SQL that read the above | the new names | Gold built again; views applied again |
| Rule files, file names | `rules/merge/kinds/` and its files | `rules/merge/entity_types/` | File moves; contents unchanged |
| Command flag | `--kinds` (data profiling) | `--entity-types` | None |
| Code | variables, functions, constants that mean an entity type (`KINDS`, `PROFILE_KINDS`, `by_kind`, `kinds_of`, `KIND_HOME`, `kind_name`, `master_kind` variables and the like) | `entity_type` forms | Code and tests only |
| Skills, docs, comments, messages | "kind" meaning an entity type | "entity type" | Text only |

## Keep, because a stored body holds the word

| Name | Why |
| --- | --- |
| `kind` and `probable_kind` in a source record and a deferred record | Their ids are computed from that text |
| `kind`, `kinds`, `kind_field`, `kind_values`, `kind_version`, `eligibility_kind`, `master_kind`, `probable_kind`, `probable_kind_values` as keys of a rule file | Rule versions are stored as bodies and read back by these keys: every merge policy ever registered is checked for a reused rule version and for the identifiers a source issues. A renamed key would skip the old ones without saying so |
| `kind_equal@1` | A rule's predicate, held in stored rule versions and decisions |
| `kind_conflict`, `incompatible_identifier_kind`, `unsupported_identity_kind`, `invalid_identity_kind` | Reasons already stored on reviews and held-back records |

## Keep, because the word means something else

- The type of a rules document: `rules_used.kind`, `rule_draft.kind`, the Bookkeeping submission's `kind`
- `code_label.kind`, `code_set_hint.kind` (type of a label or hint)
- A Gold object's `kind` (dimension, fact, code set), an Ossie source's `kind`, and `test: {kind: object}` in a reading
- `period_kind`, `industry_kind`, `key_kind`, `report_kind`, `option_kind`, `evidence_kind`, `lock_kind` in monitoring,
  `verdict_kind`, `ScalarKind`, `ErrorKind`, `relkind`, the SEC's `is_fund_in_kind_etf`

## The SEC's own `entity_type`

`sec.company` reads a field the SEC calls `entity_type` (the type of filer), and its merge rules test it by that
name. It keeps that name, as agreed. It is a field of a record, under `fields`; ours is a column of the golden record.
A query that reads both names the source of each.

## Order after approval

1. Merge `claude/hundred-questions` (two commits, no pull request yet; its SQL is checked against the table names).
2. The rename in one pull request, with a test that a fixed record's ids do not change.
3. One hosted cutover: the table renames already listed, and the columns above.
