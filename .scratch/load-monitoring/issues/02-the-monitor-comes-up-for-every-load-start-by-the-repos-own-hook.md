# 02: The monitor comes up for every load start, by the repo's own hook

Status: open
Type: task
Owner: claude (operator, 2026-12-07: "the hook should enforce when there is a load the monitoring is turned on, not a local setup need a repo or project setup")

## Problem and root cause

The hook that brings the monitor up when the load state machine is started lived only in the `load-operator` agent's frontmatter.
A session that started the load itself (`aws stepfunctions start-execution`) never ran it: the run `reevaluate-reviews-20261207-190235`
started with no Grafana. `.claude/settings.json` was git-ignored, so the repo could carry no hook of its own.

## Checklist

- [x] Test first: `test_the_project_settings_bring_the_monitor_up_for_any_session_that_starts_the_load` failed with `FileNotFoundError` on `.claude/settings.json` (the repo had no project settings), passes after (2026-12-07 19:08 ET)
- [x] `.claude/settings.json` is tracked and holds the `PostToolUse` Bash hook; permissions stay in the local `settings.local.json` (2026-12-07 19:08 ET)
- [x] The agent's own copy of the hook is removed (one hook, no duplicate); `load-monitoring/SKILL.md` says where it lives (2026-12-07 19:08 ET)
- [ ] After merge: move the permissions list of the main checkout's untracked `.claude/settings.json` into its `settings.local.json`, so the pull does not stop on the untracked file
- [ ] Learning → skill: `load-monitoring/SKILL.md`, the paragraph on the hook (done in this change)
