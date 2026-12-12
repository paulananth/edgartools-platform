# A pack installs with one command

Type: task
Status: open
Blocked by: 05, 06

## Question

`bezalel pack install <folder>` and `bezalel pack remove <name>` (ticket 05): a pack's `pack.yaml` names it, its version, its layer and the domain packs it needs; install refuses a missing domain pack or an existing file, copies the pack and records it in `rules/packs.yaml`; remove takes out exactly the recorded files. The bundle ships the core with no pack.

## Parts

- [ ] The two commands and `rules/packs.yaml`, with a test of each refusal
- [ ] The bundle installs the core only; `skill install` copies no source
- [ ] Learning → skill
