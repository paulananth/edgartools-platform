-- MDM's own schema: the init stamp, the record of what init installed. `mdm init` creates it in an empty database,
-- then installs the mastering tables, which hold the golden records. The rules MDM runs by are registered in the
-- Rules Database (control).
SET LOCAL check_function_bodies = false;

CREATE SCHEMA mdm;

COMMENT ON SCHEMA mdm IS 'Master Data Management''s install record: what init installed. The application login reads it.';

CREATE TABLE mdm.applied_schema_file (
    name text NOT NULL,
    checksum text NOT NULL,
    installed_at timestamp with time zone DEFAULT now() NOT NULL
);

COMMENT ON TABLE mdm.applied_schema_file IS 'Which migration files are applied, with their checksums. A changed file is refused. Written and read by mdm init.';

COMMENT ON COLUMN mdm.applied_schema_file.name IS 'The migration file''s name.';

COMMENT ON COLUMN mdm.applied_schema_file.checksum IS 'The sha256 of the file as applied.';

COMMENT ON COLUMN mdm.applied_schema_file.installed_at IS 'When it was applied.';

ALTER TABLE ONLY mdm.applied_schema_file
    ADD CONSTRAINT applied_schema_file_pkey PRIMARY KEY (name);
