PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS ingestion_batch (
    batch_id TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,
    input_rows INTEGER NOT NULL,
    accepted_rows INTEGER NOT NULL DEFAULT 0,
    rejected_rows INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (input_rows >= 0 AND accepted_rows >= 0 AND rejected_rows >= 0)
);
CREATE TABLE IF NOT EXISTS staging_raw (
    batch_id TEXT NOT NULL REFERENCES ingestion_batch(batch_id),
    row_number INTEGER NOT NULL,
    raw_json TEXT NOT NULL,
    disposition TEXT NOT NULL CHECK (disposition IN ('ACCEPTED','QUARANTINED')),
    PRIMARY KEY(batch_id, row_number)
);
CREATE TABLE IF NOT EXISTS quarantine_reason (
    batch_id TEXT NOT NULL,
    row_number INTEGER NOT NULL,
    rule_code TEXT NOT NULL,
    PRIMARY KEY(batch_id,row_number,rule_code),
    FOREIGN KEY(batch_id,row_number) REFERENCES staging_raw(batch_id,row_number)
);
CREATE TABLE IF NOT EXISTS transaction_fact (
    transaction_id TEXT PRIMARY KEY,
    account_token TEXT NOT NULL,
    posted_at TEXT NOT NULL,
    amount_minor INTEGER NOT NULL CHECK(amount_minor > 0),
    currency TEXT NOT NULL CHECK(currency IN ('INR','USD','EUR','GBP')),
    channel TEXT NOT NULL CHECK(channel IN ('UPI','CARD','BANK_TRANSFER','ACH')),
    source_system TEXT NOT NULL CHECK(source_system IN ('PAYMENTS','CORE','CARD_PROCESSOR')),
    batch_id TEXT NOT NULL,
    row_number INTEGER NOT NULL,
    FOREIGN KEY(batch_id,row_number) REFERENCES staging_raw(batch_id,row_number),
    UNIQUE(batch_id,row_number)
);
CREATE VIEW IF NOT EXISTS batch_disposition AS
SELECT b.batch_id, b.source_name, b.input_rows,
       COALESCE(SUM(CASE WHEN r.disposition = 'ACCEPTED' THEN 1 ELSE 0 END),0) AS accepted,
       COALESCE(SUM(CASE WHEN r.disposition = 'QUARANTINED' THEN 1 ELSE 0 END),0) AS quarantined
FROM ingestion_batch b LEFT JOIN staging_raw r ON b.batch_id=r.batch_id GROUP BY b.batch_id;
CREATE VIEW IF NOT EXISTS batch_rule_metrics AS
SELECT batch_id, rule_code, COUNT(*) AS row_count FROM quarantine_reason GROUP BY batch_id,rule_code;
