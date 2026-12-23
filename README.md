# Banking Data Quality Pipeline

A reproducible, SQL-backed banking data quality case study for the **data governance, compliance analytics, operations risk and data engineering** roles that require defensible controls across source systems.

The pipeline ingests fictional transaction records, stores raw staging records intact, validates them, quarantines failed records without guessing, and writes verified rows into a canonical SQLite table. Every ingestion has a SHA-256 checksum, counts and reason-level evidence. Replaying the same file returns the existing batch rather than duplicating transactions.

**All data is fictional.** This is an independent reference implementation, not a bank's production system or a representation of regulated customer data.

## Architecture

```mermaid
flowchart LR
 A[Synthetic CSV] --> B[Batch identity + checksum]
 B --> C[Immutable raw staging]
 C --> D[Quality rules]
 D --> E[Validated canonical records]
 D --> F[Quarantine + reason codes]
 E --> G[SQL views]
 F --> G
 G --> H[Audit evidence files and dashboards]
```

## Run

Python 3.10+ and SQLite from the Python standard library; no external dependencies.

```bash
python pipeline.py --input demo_transactions.csv --db output/quality.sqlite --report-dir output
python -m unittest discover -v
```

Repeat the command to test idempotency. Change the CSV and run it again to create a new batch. A previously accepted transaction ID cannot be silently loaded again.

Outputs: `batch_summary.json`, `quality_rules.csv`, `quarantine.csv` and `quality.sqlite`. The SQL views in `schema.sql` independently aggregate disposition counts and rule failures.

## Key controls

| Control | Handling |
| --- | --- |
| Completeness | Missing identifiers or required fields quarantined |
| Domain validity | Currency, channel, source system and timestamp checks |
| Precision | Finite, positive, two-decimal amounts converted to minor units |
| Uniqueness | Duplicate transaction IDs inside a file or canonical database quarantined |
| Traceability | File-level checksum, row number, raw JSON, rule-specific output |
| Atomicity | Transactional batch ingestion with rollback on exceptions |
| Idempotency | Identical file contents are recognized and do not create another batch |

See [operating runbook](docs/runbook.md) for review workflow and limitations. The demo deliberately includes failure cases. Rule thresholds and permissible values are illustrative governance decisions; real implementation requires data owners, secure storage, access control and retention policies.
