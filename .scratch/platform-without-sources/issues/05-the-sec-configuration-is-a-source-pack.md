# The SEC configuration is a source pack

Type: grilling
Status: open
Blocked by: 01

## Question

What ships as the platform, and what as the SEC source pack: the source folders, `rules/merge` kinds and their rules,
`rules/reference` code sets, `destination/gold/gold.yaml`'s objects, `sources/managed-mirror.yaml`,
`sources/providers.yaml`, `rules/load-jobs.yaml` and `rules/source-sequence.yaml`? How is a pack installed beside the
platform, and how does a fresh install start (an empty layout, or a starter)?

## Facts from the empty install (ticket 01)

- The installed bundle copies the bundled `sources` and `destination` beside the rules folder, so a fresh install starts
  with the SEC pack today.
- Of 13 published code sets, 5 are a source's (`sec-*`, `openfigi-country-composite`); each becomes a Gold view.
- The exposure list holds 91 source silver tables and 8 platform ones (ticket 13).

## Parts

- [ ] The split decided with the operator, file by file
- [ ] Learning → skill: data-platform (a source pack and how it is installed)
