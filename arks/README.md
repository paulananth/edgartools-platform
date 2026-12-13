# Arks

An ark is a named collection of a domain's kinds, rules, code sets, sources and Gold objects, installed beside the
core (`docs/adr/0019-the-core-ships-no-source-domains-are-arks.md`). Each folder here is one ark: `ark.yaml` (its
name, version, layer and the arks it needs) and `rules/`, `sources/` and `destination/` laid out like the install. Its
`skills/` holds its domain's skills: `bash skills/link.sh` links them beside the core's, and they are never installed.

A checkout reads its assembled install, `install/`: the core's `rules/`, `sources/` and `destination/` with every
ark here installed. Build it with `edgar-warehouse ark assemble` after pulling or after editing a file here; the tests
build it before they start. `rules mapdoc write` writes each Mapping Document back to the core or the ark it came from.
