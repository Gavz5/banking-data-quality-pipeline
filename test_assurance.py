import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from assurance import encode, fixtures, reconcile, run, transaction
from pipeline import ingest, open_db


class AssuranceTests(unittest.TestCase):
    def test_independent_batches_and_replay(self):
        result = run()
        self.assertEqual(result["state"], "PASS")
        self.assertEqual(result["identical_replays"], 3)
        self.assertEqual(result["totals"], dict(input_rows=7, staged=7,
            accepted_rows=4, rejected_rows=3, canonical=4))
        self.assertEqual(result["accepted_by_currency"], [
            dict(currency="INR", accepted_records=2, accepted_minor=200025),
            dict(currency="USD", accepted_records=2, accepted_minor=7500)])

    def test_reconciliation_detects_tampered_count(self):
        conn = open_db(":memory:")
        try:
            ingest(conn, fixtures()[0][1], "a.csv")
            conn.execute("UPDATE ingestion_batch SET accepted_rows=99")
            self.assertEqual(reconcile(conn)["state"], "FAIL")
        finally:
            conn.close()

    def test_failed_write_rolls_back_entire_batch(self):
        conn = open_db(":memory:")
        try:
            conn.execute("""CREATE TRIGGER reject_demo BEFORE INSERT ON transaction_fact
                WHEN NEW.transaction_id='TX-A02' BEGIN SELECT RAISE(ABORT,'injected failure'); END;""")
            with self.assertRaises(Exception) as err:
                ingest(conn, fixtures()[0][1], "a.csv")
            self.assertIn("injected failure", str(err.exception))
            for name in ("ingestion_batch", "staging_raw", "transaction_fact", "quarantine_reason"):
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM " + name).fetchone()[0], 0)
            conn.execute("DROP TRIGGER reject_demo")
            _, replay = ingest(conn, fixtures()[0][1], "retry.csv")
            self.assertFalse(replay)
            self.assertEqual(reconcile(conn)["state"], "PASS")
        finally:
            conn.close()

    def test_concurrent_overlap_has_single_canonical_winner(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "concurrent.sqlite"
            conn = open_db(path); conn.close()
            barrier = Barrier(2, timeout=10)
            def worker(pair):
                name, raw = pair
                c = open_db(path)
                try:
                    barrier.wait()
                    return ingest(c, raw, name)
                finally:
                    c.close()
            sources = [
                ("a.csv", encode([transaction("TX-SAME", "20.00"), transaction("TX-ONE", "10.00")])),
                ("b.csv", encode([transaction("TX-SAME", "21.00"), transaction("TX-TWO", "11.00")])),
            ]
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(worker, sources))
            self.assertTrue(all(not replay for _, replay in results))
            conn = open_db(path)
            try:
                report = reconcile(conn)
                self.assertEqual(report["state"], "PASS")
                self.assertEqual(report["totals"]["canonical"], 3)
                self.assertEqual(report["totals"]["rejected_rows"], 1)
                self.assertEqual(conn.execute(
                    "SELECT COUNT(*) FROM quarantine_reason WHERE rule_code='DUPLICATE_CANONICAL'").fetchone()[0], 1)
            finally:
                conn.close()

    def test_missing_quarantine_reason_is_detected(self):
        conn = open_db(":memory:")
        try:
            ingest(conn, fixtures()[0][1], "a.csv")
            conn.execute("DELETE FROM quarantine_reason")
            self.assertEqual(reconcile(conn)["state"], "FAIL")
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
