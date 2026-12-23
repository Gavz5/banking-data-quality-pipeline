# Technical review — 24 December 2026

### Control review

The original count/lineage assurance could miss altered canonical values with unchanged counts. A second check now independently compares seven canonical fields against staged source values (including normalized UTC timestamps and minor-unit amounts). It flags modified amount, currency, token or timestamp even when counts agree. Strict CSV parsing rejects malformed quoting; timestamp overflow is quarantined rather than aborting a valid batch.

The 500-line public retail case yields 491 accepted rows and 9 rejected nonpositive amounts; all 491 canonical field sets independently agree with staging and the unchanged file replay adds no records. The controlled multi-batch replay experiment independently accounts for 7 inputs, 4 canonical rows, 3 quarantines and 3 replays. Existing rollback, concurrent ingestion and counter/missing-reason tests remain.

### Boundaries

The public case uses genuine retail line amounts sourced via the attributed public UCI mirror (not compared row-by-row with the original workbook), fictional routing/account placeholders, and a positive-only transaction schema. Returns/reversals need a separate business policy; 98.2% acceptance is not a claim about bank-data quality. Raw staging is a snapshot, not a tamper-proof store; coordinated modification of both raw and fact records could evade the in-database check. External signed manifests, access control, restore validation and independent statement controls would be required for deployment.

### Reproduce and verify

Run `python public_study.py` to reproduce the published JSON and `python -m unittest discover -v` to execute the full suite (16 local tests passed during this review). Before publishing a new result, regenerate the JSON, run the tests, compare against source values, report all relevant benchmarks and failures, and document any data or scope changes. Tests are finite checks, not independent production certification.
