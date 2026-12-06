# The insider tables: load them or take their links out of Gold

Status: open
Priority: P2
Type: grilling

`insider_position.issuer_cik` and `insider_reporting_owner.issuer_cik` each test one row, with zero resolving. The insider
tables are essentially empty on the hosted mirror (counts only). Gold's test cannot say whether the link is wrong or the table is
not loaded.

Carries PR #2446's ticket 08 part "`insider_position_issuer_cik` and `insider_reporting_owner_issuer_cik` test one row each: load the insider tables or drop the links from Gold's scope" (`.scratch/gold-warehouse/issues/08-gold-link-tests-declare-their-measured-share.md`, on branch `claude/gold-link-inclusion`, not yet on `main`).

## Question

Should the insider tables be loaded for Gold now, or should their issuer links leave Gold's scope until the load exists?

Recommendation: take the two links out of Gold's scope now and keep the tables in silver. Loading them is a source onboarding
(its own approval), and Gold does not need them for the 13F holdings requirement the configuration names.

## Parts

- [ ] Operator's decision recorded here, one question at a time: load or take out of scope.
- [ ] If out of scope: the two links drop from `destination/gold/gold.yaml` with a requirement or are declared not in scope, and
  the rendered test count falls by two (the render's count, not a copied number).
- [ ] If loaded: a separate onboarding ticket is opened, and this ticket waits for its load count.
- [ ] Learning → skill: data-modeling `GOLD.md` (a link with no loaded table is scoped out of Gold, not left failing).
