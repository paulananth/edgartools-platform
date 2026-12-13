# The README and the diagrams match the code

Type: task
Status: resolved
Blocked by: none

## Question

The operator, 2026-12-13: "Update the README and all the diagrams". The README and the five diagrams were written
before the finance ark moved the sources under `arks/finance`, before the product was named, and before the managed
mirror and Gold. Which of their statements no longer hold, measured against the code?

## Answer

Measured on `main` at `15965afc`:

- 12 README links pointed at `sources/` and `rules/merge/kinds/`, which are now under `arks/finance/`.
- The README counted 9 source definitions and 13 Dataset Contracts; the finance ark holds 23 source definitions and
  22 Dataset Contracts (6 sources fill silver only), and 97 silver table specs.
- The README counted 26 skills; there are 34 (32 core, 2 in the finance ark), and 10 were missing from its tables.
- The README said the platform ends at silver and that local initialization excludes silver; Gold is dbt views over
  the managed mirror, and silver comes with `up <name>`.
- `rules catalog plan --root rules` plans nothing; the default root is the install `bezalel ark assemble` builds.
- The mastering description and diagram named a live lease and a publication intent; the merge worker commits one file
  per transaction under the kind's lock, records a `batch.merged` event in the Change Journal, and its check reads the
  committed rows back.
- The two architecture views were pinned 673 commits back, with 3 citations past the end of their files; the
  organization chart's pin did not resolve in this clone.

## Parts

- [x] Measured each README claim against the code and the CLI (`--help`, `rules catalog plan`, source and skill counts) (2026-12-13 15:50 ET)
- [x] README: product name, ark and core, 23 sources and 22 contracts, 34 skills, mirror and Gold, assembled-install
  commands, mastering batch text; every relative link resolves (2026-12-13 15:50 ET)
- [x] `mastering-flow` rewritten to the merge worker's behavior; SVG, PNG and Excalidraw regenerated (2026-12-13 15:50 ET)
- [x] `processing` and `work-control` re-pinned, citations retraced, a mirror and Gold row added; Archify `finalize`
  passed for both; SVG · Light re-exported (2026-12-13 15:50 ET)
- [x] `organization` re-pinned, citations retraced, new skills named; Archify `finalize` passed; SVG re-exported (2026-12-13 15:50 ET)
- [x] `data-catalog-flow` read against `rules catalog plan` and the README text: unchanged (2026-12-13 15:50 ET)
- [x] Browser check of the three regenerated viewers (`archify browser-check`): containment, readability, viewer chrome
  and theme states pass (2026-12-13 15:52 ET)
- [x] Learning → skill: none; the README states the code, and the diagram READMEs name the revision they were traced at (2026-12-13 15:50 ET)
