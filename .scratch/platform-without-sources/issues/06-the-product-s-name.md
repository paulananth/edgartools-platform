# The product's name

Type: grilling
Status: resolved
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
(`sec.*` sources, the SEC identity file) stay with the SEC ark. One pull request of its own, after ticket 01, when few
branches are open; the loader image is deployed again before the next hosted load.

## Parts

- [x] The operator's decision: the product is named Bezalel, under the datasciencestore brand; never shortened to DSS,
  which another data science product uses (2026-12-12 13:40 ET)
- [x] The rename's scope and when it lands, decided with the operator (2026-12-12 13:40 ET)
- [x] The package `edgar_warehouse` is `bezalel` and the command `edgar-warehouse` is `bezalel`, in every file but
  `.scratch/` and one frozen proof record; the mapping workbooks written again (the company workbook's Notes sheet,
  the stewards' own text kept by `mapdoc write`, still names a command that no longer exists); architecture, contract and engine tests
  pass locally (103 and 953), CI runs the rest (2026-12-13 13:22 ET)
- [x] What follows from the ruling, each name checked: the env vars `BEZALEL` (the executable), `BEZALEL_RULES_ROOT`,
  `BEZALEL_LOCAL_TEST_SERVER`; the wheels `bezalel`, `bezalel-data`, `bezalel-bookkeeping`, `bezalel-change-journal`,
  `bezalel-control-core`; the commands `bezalel-bookkeeping`, `bezalel-change-journal`; the Rust module
  `bezalel_control`; the install marker `.installed-by-bezalel` (2026-12-13 13:22 ET)
- [x] The configuration folder: `bezalel.config_home` and `infra/scripts/config-home.sh` give `CONFIG_HOME`, else
  `~/.config/bezalel`, or `~/.config/edgartools` while only that folder exists; every reader uses them; the hosted
  task's own folder is `/data/home/.config/bezalel` (test `tests/contracts/test_config_home.py`) (2026-12-13 13:22 ET)
- [x] Trivial tests retired (operator, 2026-12-13: "retire trival tests"): a Dockerfile text check (the loader image
  job builds and runs it), and the checks that a removed module stays absent (one test, two lines of the bundle
  tests); the folder test runs the Python helper and the shell file on the same folders (2026-12-13 13:22 ET)
- [ ] ~~Live resource names~~ kept: AWS (`edgartools-prod-*`, tags, buckets, the state machine), Snowflake databases and
  roles (`EDGARTOOLS_*`), store logins (`edgar_loader`, `edgartools_acquisition_*`), the image registry and repository
  name, `~/.local/share/edgartools` and the `edgar-intelligence` runbook folder: renaming one recreates or moves live
  infrastructure or data, a decision of its own
- [x] The loader image deployed again, and its command checked, before the next hosted load (2026-12-13 14:28 ET):
  - the hosted store holds every committed silver spec (`deploy-silver.sh` with the deployer login; 6 of 97 differed
    before, 97 of 97 the same after, read back with `silver created`);
  - the image of main `f2d48816` copied to ECR (`publish_image.py`: the build's ECR step is skipped while the repository
    variable `ECR_PUSH_ROLE_ARN` is unset);
  - the load machine planned, read and applied: task definition revision 57 on that image with its folder
    `/data/home/.config/bezalel`, the state machine starting revision 57; a second plan shows no changes;
  - `aws-publish.sh logins` wrote the logins again, so the mirror key's path names that folder;
  - in the image: `/app/COMMIT` is `f2d48816`, `BEZALEL` names `/usr/local/bin/bezalel`, no `edgar-warehouse`,
    `bezalel --help` lists every group and `bezalel doctor` passes
- [ ] ~~`deploy-silver.sh` says when it records a changed spec over the held one~~ deferred: `silver register` returns
  `created: false` both for an unchanged spec and for one recorded over the held spec (PostgreSQL and MySQL), so the
  script printed "unchanged" for the 6 it recorded; deferred to 23-deploy-says-what-it-recorded
- [x] Learning → skill: `skills/data-platform/CONNECTIONS.md` names the configuration folder and how it is found (2026-12-13 13:22 ET)
