# Naming standards

Every name a model creates (a silver table, a reader, a column, an entity type, a link) is the one a reader understands without the
provider's manual. Data modeling owns these standards; data-onboarding applies them when it writes the configuration.

- **Never a nonsense or a common name** (operator, 2026-12-23: "Never create nonsense and common names"). A nonsense name
  says nothing to a reader: a code, a team's own abbreviation, an invented word. A common name would fit any table: `data`,
  `info`, `item`, `record`, `detail`, `kind` or `type` on its own. The test: a person who has never seen the table says what
  one row is from its name alone. `entity_types` passes; `types` and `ent_lst` fail. Ask it of every table, view, column and
  code list before it is created.
- **For what it holds.** A table is named for what one row is, in the words of the source's own form or standard
  (`CONTEXT.md` first): "the auditors of a private fund", never a schedule, a section number and a letter, never a file name.
- **A column is named for its meaning**, never for its position or a number (`value1`, `year2`, `column_7`) and never for the
  provider's column code. The name says what the value is (the price, the fiscal year, the amount held). A column that cannot be
  named is split, or described, until it can be.
- **The provider's code is kept, not used.** It goes in the table's `definition` and each column's `source`, so a reader finds
  a table by its meaning and by its code.
- **The source's own term, not an invented one.** Take the name from the form, the standard or `CONTEXT.md`; a name the
  source does not use is the operator's to approve, one name at a time.
- **A drafted spec is renamed first.** A spec drafted from profiling or from a header row takes the provider's names; rename
  every table and column before it is registered.
- **Reports, tickets and replies name a table by its meaning.** A code alone is not a name.
