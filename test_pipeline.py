import tempfile
import unittest
from pathlib import Path
from pipeline import open_db, ingest, decode

class DataQualityTests(unittest.TestCase):
    def setUp(self):
        self.conn=open_db(":memory:")
        self.raw=Path(__file__).with_name("demo_transactions.csv").read_bytes()
    def tearDown(self):
        self.conn.close()
    def test_counts_and_quarantine(self):
        batch,replay=ingest(self.conn,self.raw,"demo.csv")
        self.assertFalse(replay)
        b=self.conn.execute("SELECT * FROM batch_disposition WHERE batch_id=?",(batch,)).fetchone()
        self.assertEqual((b["input_rows"],b["accepted"],b["quarantined"]),(12,5,7))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM transaction_fact").fetchone()[0],5)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM quarantine_reason WHERE rule_code='DUPLICATE_IN_BATCH'").fetchone()[0],2)
    def test_idempotency(self):
        a,_=ingest(self.conn,self.raw,"a.csv")
        b,replay=ingest(self.conn,self.raw,"renamed.csv")
        self.assertTrue(replay);self.assertEqual(a,b)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM ingestion_batch").fetchone()[0],1)
    def test_cross_batch_duplicate(self):
        ingest(self.conn,self.raw,"a.csv")
        changed=self.raw.replace(b"1420.00",b"1421.00",1)
        batch,replayed=ingest(self.conn,changed,"b.csv")
        self.assertFalse(replayed)
        b=self.conn.execute("SELECT * FROM batch_disposition WHERE batch_id=?",(batch,)).fetchone()
        self.assertEqual(b["accepted"],0)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM transaction_fact").fetchone()[0],5)
    def test_invalid_schema_atomicity(self):
        with self.assertRaises(ValueError):
            ingest(self.conn,b"id,missing\nabc,x\n","invalid.csv")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM ingestion_batch").fetchone()[0],0)
    def test_original_raw_preserved(self):
        batch,_=ingest(self.conn,self.raw,"demo.csv")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM staging_raw WHERE batch_id=?",(batch,)).fetchone()[0],len(decode(self.raw)))

if __name__=="__main__": unittest.main()
