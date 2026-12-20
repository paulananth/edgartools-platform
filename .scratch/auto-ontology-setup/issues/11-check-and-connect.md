# 11. One read-only check of AutoOntology, and its MCP server set up by a script

Status: resolved

The operator (2026-12-20): "check if auto ontology is updated an connectivity id 100 % complete update skill for checking ontology", then
"upadte the skill to setup mcp".

- [x] Live check: 127 of 127 tables and 1,353 of 1,353 columns imported and searchable, 0 outside the stores, 0 left over; both containers' search passes; 0 definitions out of date, 0 pending, 0 CUSIP samples (2026-12-20 13:00 ET)
- [x] Finding: joins are not complete. AutoOntology has a usable join for 8 of the 51 silver tables whose rules name a parent; 89 of 127 tables are reached by no join. 42 of the 43 missing are on tables that hold rows. Fix in [ticket 12](12-feed-the-declared-joins.md) (2026-12-20 13:00 ET)
- [x] GoF consult: leave it; `status` is one more command of the feed script, the MCP server one more `Service` value of `local_service.py` (2026-12-20 13:00 ET)
- [x] The inventory gives each silver table its `parent` (`master_through`), so a destination can be compared with it (2026-12-20 13:00 ET)
- [x] `catalog-feed-apply.py status`, read only; tests: a join to the parent, none, one kept out of join paths, one to another table, one to itself; it sends and saves nothing (2026-12-20 13:00 ET)
- [x] `mcp-server.py` (`init`, `up`, `check`, `stop`), from the release's commit; tests for each fault that stops a sign-in (2026-12-20 13:00 ET)
- [x] Live: the server started by hand is replaced; `up`, a second `up` refused, `check`, `stop`, `check` failing while stopped, `up` again; the agent reaches it and asks for a sign-in (2026-12-20 13:00 ET)
- [ ] ~~`check_readiness` through a signed-in agent~~ deferred to ticket 12: it needs the operator's sign-in (`claude mcp login auto-ontology`)
- [x] Review: Standards, Spec and GoF by `risky-reviewer`; nothing blocks, GoF says leave it. Fixed: a link from the parent back to the child counted as the declared join (its new test case failed first: `[] != ['bed']`), the stand-in names the version it copies, the skill says who renews the token and whose pending edits are known. Left: a table name is one spec's alone, and the server's dependencies are the release's ranges, not its lock file (2026-12-20 13:00 ET)
- [x] Learning → skill: auto-ontology SKILL.md, "Check a running AutoOntology" and "Set up the MCP server" (2026-12-20 13:00 ET)
