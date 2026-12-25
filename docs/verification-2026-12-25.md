# Verification • 25 December 2026

Tested revision [a17b64c](https://github.com/Gavz5/banking-data-quality-pipeline/tree/a17b64cb6fe4f8c137123464065350e072dda035). Python 3.12.16, local run. All 16 tests passed. The rerun matched [the saved results](../public_results.json) by JSON value.

The 500 sample retail rows matched the public extract after normalisation. The positive-payment rule accepted 491 and set aside 9 negative lines. These may be valid returns.

## Reproduce the project checks

From the tested revision run `python -m unittest discover -v` and `python public_study.py`. Compare the second command’s JSON with public_results.json. The test count excludes any separate teaching example above. These checks cover the documented scenarios only.

[Technical review](technical_review.md)

```text
test_concurrent_overlap_has_single_canonical_winner (test_assurance.AssuranceTests.test_concurrent_overlap_has_single_canonical_winner) ... ok
test_failed_write_rolls_back_entire_batch (test_assurance.AssuranceTests.test_failed_write_rolls_back_entire_batch) ... ok
test_independent_batches_and_replay (test_assurance.AssuranceTests.test_independent_batches_and_replay) ... ok
test_missing_quarantine_reason_is_detected (test_assurance.AssuranceTests.test_missing_quarantine_reason_is_detected) ... ok
test_reconciliation_detects_tampered_count (test_assurance.AssuranceTests.test_reconciliation_detects_tampered_count) ... ok
test_malformed_csv_never_commits (test_deep_review.ReviewTests.test_malformed_csv_never_commits) ... ok
test_normalized_values_are_reconciled (test_deep_review.ReviewTests.test_normalized_values_are_reconciled) ... ok
test_timestamp_overflow_quarantined (test_deep_review.ReviewTests.test_timestamp_overflow_quarantined) ... ok
test_value_tampering_with_unchanged_counts (test_deep_review.ReviewTests.test_value_tampering_with_unchanged_counts) ... ok
test_counts_and_quarantine (test_pipeline.DataQualityTests.test_counts_and_quarantine) ... ok
test_cross_batch_duplicate (test_pipeline.DataQualityTests.test_cross_batch_duplicate) ... ok
test_idempotency (test_pipeline.DataQualityTests.test_idempotency) ... ok
test_invalid_schema_atomicity (test_pipeline.DataQualityTests.test_invalid_schema_atomicity) ... ok
test_original_raw_preserved (test_pipeline.DataQualityTests.test_original_raw_preserved) ... ok
test_case_invariants (test_public_study.PublicStudyTests.test_case_invariants) ... ok
test_published_output_reproducible (test_public_study.PublicStudyTests.test_published_output_reproducible) ... ok

----------------------------------------------------------------------
Ran 16 tests in 0.103s

OK
```
