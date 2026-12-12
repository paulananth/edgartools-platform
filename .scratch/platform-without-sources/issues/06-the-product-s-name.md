# The product's name

Type: grilling
Status: open
Blocked by: none

## Question

The package is `edgar_warehouse`, its command `edgar-warehouse`, its configuration folder `~/.config/edgartools`, and the
repository `edgartools-platform`: each names the SEC's EDGAR. Does the product keep these names, or take one that names no
provider, and if so which and when?

## Answer so far

The product takes a name that names no provider. Operator, 2026-12-11: "need a product name" not edgartools; the product
is "datasciencestore + dm + semantic layer all in one data intelligence layer", named "anything from bible". The name
chosen is **Bezalel** (Exodus 31:3: filled "with wisdom, with understanding, and with knowledge"), the three parts in
one layer: data science (Gold to analyse), data management (masters and code sets) and the semantic layer (what the data
means). A web search found no data product of that name (a search, not a trademark search).

The rename's scope (operator, 2026-12-12: "yes"): the package `edgar_warehouse` becomes `bezalel`, the command
`edgar-warehouse` becomes `bezalel`, the configuration folder `~/.config/edgartools` becomes `~/.config/bezalel` (the old
folder read while the new one is missing). The repository's name is the operator's to change on GitHub. A source's names
(`sec.*` sources, the SEC identity file) stay with the SEC pack. One pull request of its own, after ticket 01, when few
branches are open; the loader image is deployed again before the next hosted load.

## Parts

- [x] The operator's decision: the product is named Bezalel, under the datasciencestore brand; never shortened to DSS,
  which another data science product uses (2026-12-12 13:40 ET)
- [x] The rename's scope and when it lands, decided with the operator (2026-12-12 13:40 ET)
- [ ] The package, command and configuration folder renamed in one pull request; every test passes
- [ ] The loader image deployed again, and its command checked, before the next hosted load
- [ ] Learning → skill
