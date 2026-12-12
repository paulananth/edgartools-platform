# Each source holds its own matching rules and rank

Type: task
Status: open
Blocked by: 05

## Question

Each source's matching rules, its `automatic_rules` entries and its rank for each kind it fills move out of `rules/merge/kinds/*.yaml` and `rules/merge/policy.yaml` into `sources/<source>/merge.yaml` (ticket 05). The policy read (`files.py`, the Mastering Policy) assembles them; the rules check refuses two sources with one rank for a kind; `rules/ranking.yaml`, the install's own, may override a rank. The assembled policy must equal today's, rule for rule, so the change is proved by its input; the policy digest changes, so every source reprocesses once.

## Parts

- [ ] The readers assemble the policy from the source folders; the assembled policy equals today's rule for rule
- [ ] A tie in rank is refused; an override in `rules/ranking.yaml` wins
- [ ] The one-time reprocess stated in the pull request
- [ ] Learning → skill
