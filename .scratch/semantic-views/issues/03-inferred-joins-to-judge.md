# 03. Judge the joins AutoOntology inferred

Status: open

Measured on 2026-12-20 with the rule the declared joins keep (unique in the parent, nine in ten rows find it), up to 200,000 rows each.
AutoOntology infers joins itself, and these are in its join paths though the target repeats, so a question that uses one can count rows twice.
Nothing was removed: the operator approved adding only.

- [ ] The operator's word to take these out of the join paths:
      `fund_adviser_listed_18b` to `fund_adviser_listed_17b` (1,040 of 32,159 rows find it); `fund_marketer`, `fund_marketer_website` and
      `fund_prime_broker` to `fund_offering_file`; `fund_other_name` and `fund_feeder_link` to `fund_auditor`; `nport_holding` to
      `ncen_fund` on `series_id`; `relationship` and `mastering_record` to `master_binding` on `master_id`
- [ ] What the advertising and service tables of Form ADV should join to: the private fund report they share a reference with
- [ ] Learning → skill
