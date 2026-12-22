# A merge names each PR still open, so none is forgotten

Type: task
Status: resolved

#2898 was green on 2026-12-20 and was still open two days later. By five whys:

1. **Why was it not merged?** No watcher was started for it.
2. **Why not?** It waited for #2899, and the task that waited for #2899 only reported; it handed nothing on.
3. **Why was it not taken up after?** Nothing names the PRs left open: a merge reports its own PR alone.
4. **Why did it then conflict, with its review fixes uncommitted?** Two days of merges to the same files, and no step that commits a fix the day it is made.

## Checklist

- [x] A merge prints each PR still open, with its date and whether it conflicts: `test_a_merge_names_each_pr_still_open_so_none_is_forgotten` failed first (`[] == ['still open: PR 17, ...']`), passes with the fix; the same query on the live repository named #2898 (2026-12-22 08:40 ET)
- [x] Learning → skill: `CLAUDE.md`, "Merging": a PR is watched from the day it opens (2026-12-22 08:40 ET)
