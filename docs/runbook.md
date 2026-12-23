# Operating runbook

1. Place an approved synthetic CSV in the working folder. Verify the header against the documented schema. Real account numbers must not be used.
2. Ingest with the CLI; retain the original file checksum and generated `batch_summary.json` in the control evidence pack.
3. Review `quarantine.csv` with the responsible data steward. Multiple rules can fail on one row, so reason counts need not equal rejected row count.
4. Remediate upstream and submit a corrected file. A previously accepted ID is quarantined in a later batch. Corrections/reversals require distinct governed identifiers or an approved correction workflow; never overwrite accepted records.
5. Independently reconcile counts using `SELECT * FROM batch_disposition;`.
6. Repeat an identical input to confirm no additional canonical rows were created.

## Design limitations and production backlog
SQLite is chosen for portable execution. Production adoption requires a central database, retention/access policies, robust key management, audit/event integrations, scale tests, streaming or orchestration, recovery and incident response. The data contract, channel/currency lists, numerical limits and synthetic account token convention are illustrative; adapt them with documented data-owner approval.
