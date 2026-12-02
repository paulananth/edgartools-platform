# gleif: the three decisions

Evidence: the daily full-file capture exists (gleif_daily_capture.py); the hosted full run loaded 2 documents in 2 deliveries and its pairs step loaded 1.

## MDM
Yes, already: Level 1 records master Companies; Level 2 relationships and reporting exceptions are read as `gleif.relationships.v1` and `gleif.reporting_exceptions.v1` into the relationship kinds.

## RDM
The relationship types are the platform's own `mdm-relationship-types` set. GLEIF's own code lists (entity status, legal form) are read as filed; their meanings need GLEIF's pages, which need the operator's permission for the request.

## Silver
No new table. The relationships and their evidence land in the platform's `relationship` and `relationship_evidence` tables (419,558 and 482,098 rows hosted); a record the rules set aside is in `set_aside`.

## Capture
Exists and runs daily by hand. No schedule here.
