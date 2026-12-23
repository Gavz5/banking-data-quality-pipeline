# Multi-batch assurance and operational controls

## Scenario
The independent assurance runner generates two fictional transaction extracts with distinct content and a repeated transaction ID, plus an empty valid extract. Each batch is replayed once using identical bytes. The runner uses a temporary SQLite database and exports independent SQL reconciliation evidence.

Run `python assurance.py --out output/assurance_report.json`, then `python -m unittest discover -v`.

## Reconciliation result
| Control | Reproduced outcome |
|---|---|
| Distinct batch source rows | 7 |
| Canonical accepted rows | 4 |
| Quarantined rows | 3 |
| Identical file replays | 3, no extra batch or transaction |
| Accepted INR control total | 200,025 minor units (INR 2,000.25) |
| Accepted USD control total | 7,500 minor units (USD 75.00) |
| Cross-table lineage reconciliation | PASS |

Accepted amount control totals remain currency-separated; summing across currencies without conversion would misstate the financial control. The runner reconciles persisted counters with staging, canonical rows and quarantine-reason coverage. It detects counter tampering and missing reason evidence; this is not cryptographic tamper-proof storage.

## Failure injection and concurrency
- A trigger deliberately aborts a canonical insert after a prior insert. Tests confirm the entire batch rolls back, including stage records and quarantine details; a clean retry succeeds.
- Two threads with distinct SQLite connections submit overlapping fictional transactions at the same time. The write lock serializes ingestion and exactly one overlapping transaction is accepted. The winner is scheduling-dependent and no real financial deduplication policy is implied.
- Reconciliation reports failure when an accepted row lacks its canonical fact, a quarantined row lacks a reason or has a fact, or counters disagree. Foreign-key consistency is independently checked.

## Review and escalation
Suggested owners for a real implementation: data operations for source file identity and replay controls; data steward for rule definitions and quarantine disposition; reconciliation owner for counts and currency totals; engineering for transaction atomicity and concurrency controls. Do not republish or repair quarantined rows without an approved correction workflow. For a real deployment, validate access controls, secure storage, volume performance, disaster recovery, formal data-retention procedures and authorized manual overrides. SQLite concurrency here demonstrates a single-writer strategy, not distributed production throughput.

## Peer review
Feedback is welcome on duplicate disposition, control-total responsibilities and retry semantics. Use fictional CSV fixtures and include test commands and observed versus expected results.
