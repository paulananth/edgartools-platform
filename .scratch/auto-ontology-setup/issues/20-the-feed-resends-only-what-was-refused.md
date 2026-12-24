# The feed resends only what was refused

Type: task
Status: resolved

The operator, 2026-12-23: "fix the skill and scripts". One refused index refresh led the skill to resend all 2,244
definitions, at about 12 a minute, where the log named the few that needed it.

## Checklist

- [x] `catalog-feed-apply.py --refused <log>` sends again what the log's `Failed to refresh` lines name, for `feed` and `restore`; `--all` removed; 41 feed and skill-name tests pass (2026-12-23 20:14 ET)
- [x] The skill says to save the log and send only those, never everything (2026-12-23 20:14 ET)
- [x] Learning → skill: auto-ontology SKILL.md, "Feed definitions", **Complete** (2026-12-23 20:14 ET)
