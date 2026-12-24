# The context layer is reality

Status: open

AutoOntology holds the real world, never how the engine keeps it (operator, 2026-12-21: "you cannot use kind and mdm internals
in context layer context layer is reality", "make this a rule for both rdm and mdm put it in skill"; answering the scope question:
"Business views"). Everything is built database neutral (operator, 2026-12-21: "you cannot build anything for a particular db
only like snowflake").

Found by the probe questions: a question on the kinds of master was answered from `mdm.mastering_master`, and one on a code set
from another code set's view. AutoOntology reads 14 MDM engine tables, a code set of master kinds, and 6 silver engine tables;
the 14 code sets in `rdm.code_set` carry their slug as their name and an empty definition and authority.

## Parts

- [x] The rule in the skills: auto-ontology "The context layer is reality" (MDM as master views, RDM as reference views of real code sets, silver's source tables), data-modeling GOLD (how the master views are built), semantic-views (a domain holds no engine table) (2026-12-21 19:21 ET)
- [x] The master views (`bezalel mdm views`): one per entity type, `identifier`, `cross_reference` and a link view per masked-key fact, built through SQLAlchemy; 6 tests on PostgreSQL (2026-12-23 20:50 ET)
- [x] CUSIPs and filed CUSIPs hidden, ISINs shown (operator, 2026-12-23: "isin is fine", "cusip needs a license to show"); tested (2026-12-23 20:50 ET)
- [x] Review fixes: a reset of MDM or silver drops the views and the init paths make them; a link view where the source key is hidden; two new tests (2026-12-23 20:55 ET)
- [ ] ~~A source key left on a merged-away id after two merges before the next bind resolves to it~~ deferred to Gold's builder (the part below): Gold follows one step the same way
- [ ] The hosted store's master views made and checked: rows equal canonical masters, no CUSIP visible, a join timed
- [ ] Gold's dimensions built by the same database-neutral builder, not Snowflake text
- [ ] No reference view for AutoOntology of a code set that only classifies the engine's records (the kinds of master)
- [ ] AutoOntology's sources are the master views, the reference views and silver's source tables; the engine tables leave it at the next sync and the verifier fails while one is held
- [ ] The ark's worked queries and joins read the master views, not the mastering tables
- [ ] Each code set's name and definition say what it is in the world, and reach AutoOntology with its view (ticket 16's open part)
- [ ] Live: sync, verify, feed, semantic views apply; the probe questions on the new scope, graded before and after
- [ ] Learning → skill
