# Retire redundant tests by their obligations

Inventory collected cases for every selected engine, including fixture and
parameter variants. For each proposed retirement, answer five whys: the failure
it detects, its consequence, its current caller, the retained proof of the same
boundary, and what would be lost. Compare the complete setup and assertions;
similar names or overlapping happy paths do not establish equivalence. Keep
distinct authorization, migration, concurrency, rollback and recovery checks.

Map each retired case to executable retained proof, following replacements
through to a case that remains. Verify that proof rejects the relevant fault.
When removing a checkout wrapper, retain its shared scenario and the installed
engine/kind invocation. Record obsolete obligations separately from duplicates.
Count collected cases and existing fixture vectors separately; measure runtime
separately too. A percentage target is not evidence for removing a test.

Before deleting old code, find what is dead by the import graph from the live
entry points (the commands and worker operations), never by a runtime pin
list: a module named in a pin list looks reachable and is not. Delete the
modules with their pins and their tests in one change, port the tests whose
obligation still holds, and run the installed-bundle check that names required
modules, since it fails on a deleted name only in CI.
