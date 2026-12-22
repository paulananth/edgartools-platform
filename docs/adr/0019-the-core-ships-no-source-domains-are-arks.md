# The core ships no source; a domain is an ark installed beside it

The platform is a core that names no kind, identifier, code set or source, and each domain is an **ark**: a named collection of its kinds, rules, code sets, sources and Gold objects, copied into the one rules folder the platform reads. The finance ark holds Company, Person, Security and Fund Structure with the sources that fill them; SEC, GLEIF, OpenFIGI and IAPD are sources in it, not arks of their own. A customer installs the core and the arks their data needs, and an install with no ark must still pass its checks and render Gold.

We chose copying an ark into one rules folder over reading several folders at once, because every reader of the rules (the checks, mastering, the catalog, Gold, the load jobs) already reads one folder; a second search path would touch each of them. A list every ark adds to is the core's `<name>.yaml` plus one `<name>.<ark>.yaml` beside it per ark, read together, so an ark adds rows without editing the core's file or another ark's. Parts are sibling files, never folders, because every folder of `sources/` is a source.

Which source wins a field is stated by the source itself: each source's `merge.yaml` holds its rank and its matching rules for each kind it fills, and the install's own `rules/ranking.yaml` may override a rank. A source added or removed with its ark carries its own rules, with no central list to edit.

## Consequences

- `ark install <folder>` refuses a missing domain ark, an existing file, a link and anything outside `rules/`, `sources/` and `destination/`, before writing; it records the ark's files in `rules/arks.yaml`, and `ark remove` takes out exactly those. No file fingerprints are kept (operator: "why do we need fingerprints is it that over engineering and 7 wastes").
- The finance ark is `arks/finance/`: SEC, GLEIF, OpenFIGI and IAPD sources, their kinds, identifier types, code sets, pipelines and Gold parts. The core keeps only what names no domain; a new source is written into its ark.
- An ark may hold its guides (Markdown beside `ark.yaml`) and `skills/`, the skills of its domain. They are read where they are: `skills/link.sh` links them beside the core's, `ark install` copies none, and no core skill names one.
- Two datasets of one rank for a kind are refused by the rules check; an entry two parts of a shared list name, or a setting they give differently, is refused on reading.
- A processing identity belongs to one target of a source and counts only what that target reads (the change-journal skill, "Skipping and forcing"): a change to one target's rules reprocesses that target alone.
- The name: an **Ark** (operator, 2026-12-12), after Exodus 37:1, "Bezalel made the ark"; the ark also carried every kind. The decisions are in `.scratch/platform-without-sources/issues/05-the-sec-configuration-is-a-source-pack.md`.
