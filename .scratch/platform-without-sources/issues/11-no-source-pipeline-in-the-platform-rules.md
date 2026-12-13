# No source's pipeline sits in the platform's rules folder

Type: task
Status: resolved
Blocked by: none

## Question

`rules/pipelines/sec.thirteenf.extract/pipeline.yaml` is one source's pipeline, yet it lives in the platform's rules folder,
so `rules check` on an install with no source still checks it. Where does it move with the finance ark, and does
`rules/pipelines` stay as a folder the platform reads?

## Answer

The 13F pipeline is the finance ark's: its place is `arks/finance/rules/pipelines/sec.thirteenf.extract/`, and ticket
18's file move takes it there with the rest of the ark. `rules/pipelines` stays the folder the platform reads, as
`rules/` is. The readers that check or catalog every pipeline (`files.documents`, the mapping document, the catalog's
pipelines, the rules change guard) glob `pipelines/*/pipeline.yaml`, so an installed ark's pipeline is read with no
list to edit, and an install with no ark has no folder and no pipeline. The one read by name, `files.pipeline(name)`,
is called only by the 13F tests, which run where the finance ark is installed. The repository's loads read
the pipeline from `rules/` until ticket 18 installs the finance ark there, so it does not move before then.

## Parts

- [x] Where the pipeline goes: the finance ark's `rules/pipelines/`; `rules/pipelines` stays the platform's folder for
  every ark's pipeline (2026-12-12 21:14 ET)
- [ ] ~~The pipeline moved~~ deferred to ticket 18: the repository's loads read it from `rules/` until the finance ark
  is installed there
- [x] `rules check` with no source checks no source's pipeline: `test_the_rules_check_passes_with_no_source` copies
  the rules without `pipelines/` and finds no `pipeline:` result (on the repository's rules folder the check lists one,
  measured once) (2026-12-12 21:14 ET)
- [x] Learning → skill: none; `ark install` already copies any file under `rules/`, and the readers glob the folder (2026-12-12 21:14 ET)
