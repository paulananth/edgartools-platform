# The platform ships with no source

Status: resolved
Labels: wayfinder:map

## Destination

The platform installs, initializes, checks and runs with no source configured: no code path, test fixture the product
ships, command or default names a provider, a source, or a table of one. The SEC configuration (its sources, merge rules,
Gold objects, mirror list and provider entry) is the finance ark installed beside the platform, and a fresh install without it
passes `init`, `rules check`, `doctor`, readiness and an empty Gold build.

## Notes

- Operator, 2026-12-10: "anthing else is pending before we productize the platform without data"; "Yes" to charting
  this map, after the hosted Gold rebuild.
- Skills: data-platform (install, init, readiness), data-onboarding (a source added as configuration), data-operations
  (loads), aws-snowflake-operations (Gold), codebase-design and gof-refactor-reviewer for the code that moves out.
- Standing rules that bind every ticket: configuration only for a source (no source's name in code); build generic; the
  platform is database neutral; say what is.
- Work already charted elsewhere is not repeated here: the config-only-tables map removes the SEC financials code
  (`edgar_warehouse/financials/`, the derive worker's Python builds; its tickets 03, 04 and 05) and the master-side code
  (its tickets 06 to 09); the onboarding-skill-effectiveness map (Codex) the skills' effectiveness. This map's last
  ticket waits for both.

## Decisions so far

- [The SEC configuration is a source pack](issues/05-the-sec-configuration-is-a-source-pack.md): the core and one finance ark, with SEC, GLEIF and OpenFIGI as sources in it; an ark is copied in by one command into one rules folder; each source holds its own rules and rank; the file-by-file split, built by tickets 15 to 18.
- [A fresh install with no source passes init, rules check, doctor, readiness and an empty Gold](issues/01-a-fresh-install-with-no-source-passes.md): init, rules check, doctor, deploy and register pass with no source; readiness and Gold do not, and four places still name a source (11 to 14).
- [No module of one source is left in the platform](issues/04-no-source-module-left-in-the-platform.md): the two unused source modules removed; every other place that names a source is ticketed (02, 03, 06, 09; the Merge Stage column in config-only-tables 16).
- [No source's pipeline sits in the platform's rules folder](issues/11-no-source-pipeline-in-the-platform-rules.md): the 13F pipeline is the finance ark's and moves with it (ticket 18); `rules/pipelines` stays the folder every ark's pipeline installs into.
- [The mastering engine's settings name no source's field or table](issues/12-the-mastering-engine-names-no-source-field.md): the core's `engine-v1.yaml` gives only the version; kinds, reference tables, pair comparisons and the waterfall's vocabulary are the finance ark's part, and a section no ark gives is empty.
- [The finance ark is a folder of its own](issues/18-the-finance-and-sec-packs-are-folders.md): the finance files are `arks/finance/`; a checkout reads its assembled install; the core assembled alone inits, checks its rules, passes doctor and renders a Gold naming no source (readiness is ticket 14).
- [MDM names no provider](issues/19-mdm-names-no-provider.md): a provider's name stays in the finance ark; the core's comments describe the case, and the engine's tests read invented files.

- [Readiness runs on any store](issues/14-readiness-runs-on-any-store.md): readiness reads only the store it is told to read (`--stores`), checks each login against its duty's databases, and `--disposable` leaves out the hosted-only checks.
- [The platform is released with no source](issues/08-the-platform-is-released-with-no-source.md): the release bundle with no ark passes `rules check`, `doctor`, deploy, register and readiness; the finance ark on it equals the assembled install and renders the same Gold, whose live views all exist. Gold rows and link tests read back after a hosted build wait for the next Gold change.
- [A source's fingerprint holds only what it reads](issues/20-a-sources-fingerprint-holds-what-it-reads.md): a shared section one source never reads moves no other source's identity; a Merge Stage batch is keyed by its files' identity.

## Not yet specified

- The test fixtures outside MDM that carry SEC shapes (the Gold publication test, the SEC and GLEIF qualification
  scripts): which ship with the product's tests and which move with the ark.
- How a customer's own ark is versioned and upgraded beside the platform's.

## Out of scope

- Loading any data: the SEC data the hosted stores hold stays as it is; its open tickets (fact-companies-without-master,
  gold-readiness 18) are their own.
