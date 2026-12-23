# The sql-writer ownership line names one database

Status: resolved
Type: task

`skills/data-platform/OWNERSHIP.md`, the `sql-writer` row, names PostgreSQL, MySQL and SQL Server Express. A Codex worktree
was editing the file when the other databases were removed (ticket 01).

## Checklist

- [x] The row names PostgreSQL alone (read in the diff). The Codex change had not merged: the operator, asked whether
  to override the overlap guard for this one line, answered "overide"; the Codex worktree is untouched and takes the
  line when it next updates from `main` (2026-12-23 17:57 ET)
- [x] Learning → skill: none (2026-12-23 17:57 ET)
