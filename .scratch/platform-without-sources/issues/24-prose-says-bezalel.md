# Prose says Bezalel, not the library's name

Type: task
Status: resolved
Blocked by: none

## Question

The operator, 2026-12-13: "make a ticket for the CONTEXT.md title and docs wording and remove if appropriate and fix".
Which mentions of `edgartools` in `CONTEXT.md`, `docs/` and `skills/` are product wording, and which are names of
deployed things?

## Answer

Product wording says Bezalel or names nothing: the `CONTEXT.md` title, the line that says the SEC capture path is
"implemented with edgartools" (no code imports the library), the "edgartools local disk cache" term, the AutoOntology
and Gold-analysis headings, and the "Edgartools instance" heading of the local OpenMetadata server (with the link that
points at it). Names of deployed or stored things stay: AWS and Snowflake resources, the `EDGARTOOLS` role and databases,
the `edgartools-rules` catalog service, Compose projects, `~/.local/share/edgartools` paths, the repository URL, the
provider identity string, and the research notes and specs that name the library as a library. Renaming those changes
live infrastructure and is its own decision.

## Parts

- [x] `CONTEXT.md`: title "Bezalel data platform"; the capture-path line and the disk-cache term no longer name the library (2026-12-13 16:37 ET)
- [x] `skills/auto-ontology`, `skills/data-scientist`, `skills/data-platform/CONNECTIONS.md` and `skills/openmetadata` say Bezalel or "local instance"; the heading's anchor link in `TOKEN-LIFECYCLE.md` follows it (2026-12-13 16:37 ET)
- [x] Every relative link and anchor of the changed files resolves (2026-12-13 16:37 ET)
- [ ] ~~Rename deployed resource names, the `EDGARTOOLS` role and databases, the `edgartools-rules` service, local paths~~ deferred: live infrastructure, a decision of its own
- [ ] ~~`apps/load-chat` header and page title say "EdgarTools"~~ deferred: user-facing text of an app, not docs
- [x] Learning → skill: none
