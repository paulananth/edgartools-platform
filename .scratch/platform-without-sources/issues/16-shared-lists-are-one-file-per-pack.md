# The shared lists are one file per pack

Type: task
Status: open
Blocked by: 05

## Question

Providers, load jobs, the source sequence, the mirror list, the catalog products' words, the tables shared with Gold, the Gold objects and the code-set pins are each read from one file per pack by pattern, so a pack adds its rows without editing another's file (ticket 05). Today each is one file.

## Parts

- [ ] Each list read by pattern; two packs that name one entry are refused
- [ ] Rendering, catalog plan and readiness read the same rows as today (proved by diffing what each produces)
- [ ] Learning → skill
