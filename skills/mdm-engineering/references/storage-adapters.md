# MDM storage

MDM has one engine: the mastering tables (`bezalel/mastering/`, `mastering/schema/postgresql.sql`), which every
merge writes, and the rules it runs by, registered in the Rules Database (`bezalel/rules/registry.py`). `mdm init`
installs the mastering tables and one init stamp (the checksum of `mdm/migrations/schema.sql`). Nothing else is
installed, and a table nothing reads or writes is deleted from init with its code.

## Resolve the target

Read the operator's environment. Resolve private connections through their configured environment variables and check
the actual connection before applying DDL or running a load. `bezalel.database_connections.connect` builds an engine
for one URL; with a runtime role, it sets it. A working connection proves reachability; the full caller path proves
storage and merge support.

## Keep computation shared

The shared Rust and Python Merge Stage decides matching, identity, survivorship, classification and links once.
Database-specific code lives only in the store module (`mastering/store.py` and its schema file) and never
interprets a second business policy. Another database arrives with its module and its tests together.

Keep integers and decimals exact, null distinct from empty, timestamps at the contract's precision, and canonical
bytes and hashes stable through write and read. Verify collation and ordering where they affect key equality. A driver
default is not evidence: select representations by measured parity, including numeric and temporal boundaries.

## Qualify the store

Run the shared behaviour checks on a real database with restricted runtime roles for every affected entity type and
source (`scripts/dev/adapter_test.sh`): identity decisions, field winners, links and their history, waiting and
rejected outcomes, grants, concurrent writes, rollback, interrupted recovery and unchanged replay. A passing type or
lock check alone does not qualify it. Report init state, the rules registered, the proof's scope, and any missing
operation.

## GoF review

Before recommending a structural change, use `gof-refactor-reviewer` on the code and its history. Keep business
computation shared; an adapter layer is justified only when a concrete storage API must fit the Merge Stage contract,
never by its name.
