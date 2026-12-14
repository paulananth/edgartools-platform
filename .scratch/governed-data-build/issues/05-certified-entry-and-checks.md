# The Certified entry, its checks and its report

Type: task
Status: open
Blocked by: 01, 03, 04

## What to build

A `certified` entry in the dataset's rules file: the approver, the date and the approval words. `rules check` refuses it when any of the other four parts is missing (description, owner, sensitivity label on each field and lineage; quality rules with a result for the last load) or when the table is outside the exposure ceiling `destination/authorised_data_sharing.yaml`. OpenMetadata shows it as a separate tag, never in the Gold or Silver certification field. After each load a report lists every Certified dataset with a failing rule, its failure action and its row count.

## Done when

- Each refusal has a test that fails before the change.
- The tag is published and read back; the Gold and Silver marks are unchanged.
- The report runs after a load and names a planted failing rule.

## Parts

- [ ] Add the entry and its refusals to the rules language, one test per refusal
- [ ] Publish the tag to OpenMetadata and read it back
- [ ] Build the report of Certified datasets with a failing rule and prove it on planted rows
- [ ] - [ ] Learning → skill: name the skill line this changes, or write "none"
