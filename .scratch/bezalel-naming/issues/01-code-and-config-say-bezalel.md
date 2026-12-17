# Code, skills, docs and the config folder say Bezalel; live resources keep their names

Type: task
Status: open
Blocked by: none

## What to build

Bezalel is the product and the code. The name `edgartools` remains in three kinds of place, and this ticket changes only the first two (operator, 2026-12-16: "1", after the split was shown).

| Layer | Today | This ticket |
|---|---|---|
| Code, skills, docs | 6 files under `bezalel/`, 41 skills files and 29 docs files still say `edgartools` | Say Bezalel |
| Config home | Hosted and deployer files live in `~/.config/edgartools`; the code prefers `~/.config/bezalel` and falls back to the old folder only while the new one does not exist | The files move to `~/.config/bezalel`; the fallback is removed |
| Live resources (AWS, Snowflake, the catalog service `edgartools-rules`, the mirror `edgartools_mirror`, the acquisition roles) | Named `edgartools-*` | **Unchanged.** A rename is a rebuild of each resource, with the operator's approval, when that resource is rebuilt anyway |

Tickets under `.scratch` stay as written: they are history.

## Done when

- [ ] Every `edgartools` mention in `bezalel/`, `skills/` and `docs/` that names the product or a path is Bezalel; a mention that names a live resource stays, and a test lists those allowed resource names so a new stray one fails.
- [ ] The config home is `~/.config/bezalel` only: `bezalel/config_home.py` has no fallback, and every skill and doc path says the new folder. The operator moves their files once (a script copies them, never prints a value, and leaves the old folder until the operator removes it).
- [ ] A hosted command run with no `CONFIG_HOME` finds the deployer and hosted files (checked on the real folder, not only a test).
- [ ] `rules check`, `doctor` and the tests the change can affect pass; CI is green.
- [ ] Live resource names are listed in one place (the aws-snowflake-operations skill) as the deployment's names, with the rule that a rename needs a rebuild and the operator's words.
- [ ] Learning → skill: the config-home rule and the live-resource-name rule in aws-snowflake-operations and data-platform CONNECTIONS.
