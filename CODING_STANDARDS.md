# Coding standards

Read during review. Each rule here is one a reviewer enforces on a diff.

- **Database-specific code lives only in the store modules** (`CLAUDE.md`, "Database neutral, tested on PostgreSQL").
  Inside one, write standard SQL first; a PostgreSQL-only form needs its measured cost in the PR.
- **A long run holds no transaction open.** One read held across a replay stops deleted rows being
  cleaned, so each page has its own read.
- **Write a row once.** An insert followed by an update of the same row leaves one dead row per record.
- **A new runtime package reaches a wheel.** Verify it through the installed-bundle acceptance suite.
