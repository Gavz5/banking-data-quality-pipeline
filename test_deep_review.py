import unittest
from assurance import fixtures,reconcile,encode,transaction
from pipeline import open_db,ingest

class ReviewTests(unittest.TestCase):
    def test_value_tampering_with_unchanged_counts(self):
        for col,val in (("amount_minor",999),("currency","EUR"),("account_token","DEMO-BAD"),("posted_at","2026-01-01T00:00:00+00:00")):
            with self.subTest(col=col):
                c=open_db(":memory:")
                try:
                    ingest(c,fixtures()[0][1],"a.csv")
                    c.execute(f"UPDATE transaction_fact SET {col}=? WHERE transaction_id='TX-A01'",(val,))
                    self.assertEqual(reconcile(c)["state"],"FAIL")
                finally:c.close()
    def test_malformed_csv_never_commits(self):
        c=open_db(":memory:")
        try:
            raw=fixtures()[0][1]+b'"unterminated'
            with self.assertRaises(ValueError):ingest(c,raw,"bad.csv")
            self.assertEqual(c.execute("SELECT COUNT(*) FROM ingestion_batch").fetchone()[0],0)
        finally:c.close()
    def test_timestamp_overflow_quarantined(self):
        c=open_db(":memory:")
        try:
            r=transaction("TX-MIN","10");r["posted_at"]="0001-01-01T00:00:00+01:00"
            ingest(c,encode([r]),"bad.csv")
            self.assertEqual(c.execute("SELECT rule_code FROM quarantine_reason").fetchone()[0],"INVALID_TIMESTAMP")
        finally:c.close()
    def test_normalized_values_are_reconciled(self):
        c=open_db(":memory:")
        try:
            r=transaction("TX-NEW","10.01"," usd ");r["posted_at"]="2026-12-01T13:00:00+01:00"
            ingest(c,encode([r]),"a.csv")
            self.assertEqual(reconcile(c)["field_value_checks"],1)
            self.assertEqual(reconcile(c)["state"],"PASS")
        finally:c.close()
