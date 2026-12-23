# Banking Data Quality Pipeline

## Technical review (24 December 2026)

Added independent field-level staging-to-canonical comparisons and stricter parsing, beyond count and replay checks. **16 local tests passed.** Read the [technical review](docs/technical_review.md) for verified results, failure cases, reproduction steps and limitations.

## Public-data / public-reference case study (23 December 2026)

The new public-data study runs all 500 retail lines through the SQLite staging and quality controls. It accepted 491, quarantined 9 for nonpositive/invalid amounts under this illustrative positive-payment policy, and confirmed that identical replay left 491 canonical records. Reversals are legitimate business events; the quarantine does not establish errors or fraud. **Account token, channel and source system are simulated placeholders**, not observed bank fields. The stable line ID is derived from sample order; repeated invoice IDs are not treated as duplicate line items.

Reproduce: `python public_study.py`; verify: `python -m unittest discover -v`. Inspect the [published result](public_results.json) and [runner](public_study.py). 
**Public data attribution:** Daqing Chen (2015), [Online Retail, UCI Machine Learning Repository](https://doi.org/10.24432/C5BW33), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Adapted from the first 500 rows as provided by the [public CSV mirror (pinned blob commit available via its history)](https://github.com/rkharwar-nv/dataset_analysis/blob/main/samples/uci-online-retail-sample.csv), blob SHA `de8181d2977a9ab3b0dc1c48352abb9db4a95075`. Source invoice/customer identifiers replaced with sequential aliases; descriptions and stock codes removed; country names converted to alpha-2 codes; 1 December 2010 UK-local timestamps assumed GMT; quantity and unit price retained. This is a sample obtained via a mirror, not independently compared row-by-row with the original XLSX. The adapted `public_retail.csv` checksum is recorded in the result. No employer, university or confidential records are included. The source-data license applies to the adapted CSV, separately from any code license.



A reproducible, SQL-backed banking data quality case study for the **data governance, compliance analytics, operations risk and data engineering** roles that require defensible controls across source systems.

The pipeline ingests transaction-shaped records, stores raw staging records intact, validates them, quarantines failed records without guessing, and writes verified rows into a canonical SQLite table. Every ingestion has a SHA-256 checksum, counts and reason-level evidence. Replaying the same file returns the existing batch rather than duplicating transactions.

**The original controlled demo uses fictional inputs; the public-data study below uses adapted retail records.** This is an independent reference implementation, not a bank's production system or a representation of regulated customer data.

## Architecture

```mermaid
flowchart LR
 A[Synthetic CSV] --> B[Batch identity + checksum]
 B --> C[Raw staging snapshot]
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
## Multi-batch controls and failure assurance

`python assurance.py --out output/assurance_report.json` reproduces two independent fictional extracts and an empty extract, three identical replays and cross-table reconciliation of staging, canonical records, quarantine reasons and currency totals.

**Result:** 7 source rows, 4 accepted, 3 quarantined, 3 replayed extracts without duplication. Regression checks include injected rollback, independent concurrent connections and detection of tampered counters or missing reasons.

[Assurance runbook and control evidence](docs/assurance.md) · [Machine-readable results](examples/assurance_report.json)
