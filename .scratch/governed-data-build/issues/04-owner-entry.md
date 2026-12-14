# Every dataset has an owner entry

Type: task
Status: open
Blocked by: none

## What to build

A new `owner` entry in the dataset's rules file, shown in OpenMetadata as the owner. Today the catalog writes an explicit "unassigned responsibility" because no rules field holds an owner.

## Done when

- `rules check` accepts an `owner` entry and refuses an empty or unknown form.
- The publisher writes it as the catalog owner and reads it back; a dataset with no entry stays "unassigned".
- The ingestion bot is never shown as a business owner.

## Parts

- [ ] Decide the form of an owner (a person, a team, or a role) with the operator
- [ ] Add the entry to the rules language with a test that fails on the old rules check
- [ ] Publish and read back one dataset's owner in OpenMetadata
- [ ] - [ ] Learning → skill: name the skill line this changes, or write "none"
