CREATE TABLE silver.set_aside_checkpoint (
    singleton boolean PRIMARY KEY CHECK (singleton),
    input_digest text NOT NULL,
    output_digest text NOT NULL
);
