# The AutoOntology feed and the operator's v1.4.0 stack

Type: task
Status: open
Blocked by: 07

## What to build

The part of the AutoOntology adapter that writes definitions: a model file (native or Apache Ossie YAML) of the Certified tables' terms, tables, columns and attributes, taken from the inventory, and the operator's stack running v1.4.0. Ticket 07 gives the reader its grants and revokes them on withdrawal; this ticket feeds it.

A replace import updates terms and column attributes only, so a changed table or column description needs another path (found on a throwaway v1.4.0 stack).

## Done when

- The model file is built from the inventory for the Certified tables only, plans with no request, imports in a declared scope and reads back, and each conflict and gap is reported.
- A table or column definition has a tested update path, or the gap is named.
- The operator's stack runs v1.4.0 with the renamed environment variables checked by the operator, and the invented test databases are reset first.

## Parts

- [ ] Find a tested update path for a table or column description
- [ ] Build the feed (the model file of the Certified tables' definitions)
- [ ] Start the operator's AutoOntology stack on v1.4.0 after the operator checks its `.env`
- [ ] Learning → skill: name the skill line this changes, or write "none"
