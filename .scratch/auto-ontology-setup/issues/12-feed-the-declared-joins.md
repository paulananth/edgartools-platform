# 12. AutoOntology is given the joins the rules declare

Status: open

`status` finds 43 of 51 declared parent joins missing: AutoOntology infers joins itself and did not find them. Its model import takes links
(`semantic_fks`), so the declared ones can be fed. The feed writes descriptions only today, and an import is a new kind of live write.

- [ ] The operator's word for writing joins to the live AutoOntology
- [ ] Which columns join each child to its parent, from the two specs' keys; more than one column where the key has more
- [ ] Try the import on a throwaway stack: adds links, changes and removes nothing else (`replace` off), embeds nothing
- [ ] Feed them live after a backup; `status` exits 0
- [ ] Judge the inferred joins the rules do not declare; a wrong one is taken out of the join paths
- [ ] From ticket 11: `check_readiness` through a signed-in agent, then a question across one fed join
- [ ] Learning → skill
