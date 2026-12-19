# The load skill names every point at which a load checks readiness

Status: resolved

The Tessl Reviewer's advisory on #2847, forwarded by the operator ("is this fixed", 2026-12-19): data-operations
SKILL.md said a load checks the tables, the deployed policy and the registration "only when a bundle has something
new", while the loader (`bezalel/rules/loading.py`, `ready()`) also checks before finishing an open run and before a
declared target preparation, even when every document is already loaded.

- [x] SKILL.md "Load a capture" step 4 names the three points (an open run, a declared preparation, a bundle with new documents), that the check runs once, and that an unchanged delivery with neither is not checked; read against `ready()` and its three callers on main (2026-12-19 09:38 ET)
- [x] SKILL.md under 500 lines: "Operate the recurring loop" moved whole to `RECURRING-LOOP.md` with `move_skill_section.py`, its heading kept with a pointer (511 → 437 lines, no line lost); the skill-text tests pass (31) (2026-12-19 09:38 ET)
- [x] Review: Standards, Spec and GoF on `reviewer` (a skill text change). Spec: matches `ready()` and its callers. Standards and GoF: the sentence was hard to read (rewritten as "before the first of three writes"), and the file was over 500 lines (moved a section) (2026-12-19 09:38 ET)
- [x] Learning → skill: data-operations SKILL.md, "Load a capture" step 4 (2026-12-19 09:38 ET)
