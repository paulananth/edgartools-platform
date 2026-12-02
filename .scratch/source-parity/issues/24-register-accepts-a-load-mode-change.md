# `silver register` accepts a load mode or wording change

Type: task
Status: open
Blocked by:

## Question

A spec whose only changes are `load_mode` and `why` was refused ("a changed spec is registered as a new table"), though the table's columns and key are the same. The registry's record was updated by hand to unblock a hosted load. Make `register` treat those two keys as the same shape, as it does for links and words. A code change: ask before coding.

## Checklist

- [ ] A changed load mode records over the held spec; a changed column or key is still refused
- [ ] Learning → skill: INSTALL-SOURCE step 7 drops its note
