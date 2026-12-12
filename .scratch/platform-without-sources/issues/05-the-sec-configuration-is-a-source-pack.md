# The SEC configuration is a source pack

Type: grilling
Status: resolved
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

## Answer

- **The pack's shape** (operator, 2026-12-12: "A) Pack copied in"): the platform reads one rules folder. Each source's
  matching rules move out of the kind files into the source's own folder (`sources/<source>/merge.yaml`); each shared
  list (providers, load jobs, source sequence, mirror, Gold objects, the tables shared with Gold, code sets) is one file
  per pack, read by pattern. The SEC pack is `packs/sec/` in this repository, laid out like the rules folder, and install
  copies a pack in beside the core.
- **Three layers** (operator, 2026-12-12: "need to expand bezalel beyound \"Company, Person, Security and Fund
  Structure\" this could be a finance domain"; then "A) Three layers"): the core ships no kind and no source. A domain
  pack (`packs/finance/`: the kinds, identifier contracts, relationship types and finance code sets) says what a
  business masters; a source pack (`packs/sec/`: SEC, GLEIF and OpenFIGI) says how a provider's files fill a domain and
  names the domain pack it needs.
- **Which source wins a field** (operator, 2026-12-12: "A) Rank in each source"): each source's `merge.yaml` gives its
  rank for each kind it fills; the rules check refuses two sources with one rank for a kind; the install's own
  `rules/ranking.yaml`, owned by no pack, may override a rank. The SEC pack's ranks leave gaps.
- **Installing a pack** (operator, 2026-12-12: "A) One install command"): each pack holds `pack.yaml` (name, version,
  layer, the domain packs it needs); `bezalel pack install <folder>` refuses a missing domain pack or an existing file,
  copies the pack in and records it, its version and its files in `rules/packs.yaml`; `bezalel pack remove <name>` takes
  out exactly those files. The core installs with no pack.
- **The split, file by file** (operator, 2026-12-12: "A) The table as it stands"):

  | Today | Core | Finance pack | SEC pack |
  |---|---|---|---|
  | `rules/mastering/engine-v1.yaml` | engine settings | | `edgar-iso-v1`, `gleif_entity_status` (ticket 12) |
  | `rules/silver/*.yaml`, `rules/context/definitions.yaml` | all | | |
  | `rules/merge/policy.yaml` | envelope (relationships pin, consumers) | | each source's `automatic_rules` entries, in its `merge.yaml` |
  | `rules/merge/kinds/*.yaml` | | fields, policies, identifier contracts | each source's rules and rank, in `sources/<source>/merge.yaml` |
  | `rules/merge/lists.yaml`, `relationships.xlsx`, `rules/identifiers/*.yaml` | | all | |
  | `rules/merge/reference-pins.yaml` | | pins of its code sets | pins of its code sets |
  | code sets (`rules/reference/published`) | | ISO sets, tax rates, line items, kinds, relationship types | `sec-*`, `openfigi-country-composite` |
  | `rules/pipelines/sec.thirteenf.extract` | | | yes (ticket 11) |
  | `rules/load-jobs.yaml`, `rules/source-sequence.yaml` | | | one file per pack |
  | `sources/*`, `sources/providers.yaml` | | | yes |
  | `sources/catalog-products.yaml` | | the products | the display words |
  | `sources/managed-mirror.yaml` | MDM and RDM tables | | source silver tables |
  | `destination/gold/gold.yaml` | settings | the venue rule | the Gold objects (ticket 13) |
  | `destination/authorised_data_sharing.yaml` | platform rows | | source table rows |
  | `rules/snowflake.yaml` | the install's own file | | |

  The work is tickets 15 to 18.

- **One finance pack** (operator, 2026-12-12 16:07 ET: "All moves to packs/finance sec is a source", then "One finance pack"): every file the table gives the finance pack or the SEC
  pack goes to `packs/finance/`; SEC, GLEIF and OpenFIGI are sources in it, and there is no SEC pack. The SEC pack
  column of the table reads as `packs/finance/`.

- **The name: Ark** (operator, 2026-12-12 16:55 ET: "I am looking to replace pack with something special", "It should be a
  collection of something", then "Ark"): a collection installed beside the core is an ark (Exodus 37:1, Bezalel made
  the ark; the ark carried every kind). `ark install`, `ark remove`, `ark.yaml`, `rules/arks.yaml`, `arks/finance/`.

## Parts

- [x] The pack's shape decided with the operator: a pack copied in, one rules folder read (2026-12-12 14:19 ET)
- [x] Three layers decided with the operator: core, domain packs (finance), source packs (SEC) (2026-12-12 14:19 ET)
- [x] Which source wins a field decided with the operator: a rank in each source, overridable by the install (2026-12-12 14:19 ET)
- [x] How a pack installs decided with the operator: one install command and a record of installed packs (2026-12-12 14:19 ET)
- [x] The split decided with the operator, file by file (2026-12-12 14:19 ET)
- [ ] ~~Learning → skill: data-platform (a source pack and how it is installed)~~ deferred to ticket 17: the skill states how a pack installs once the command exists
