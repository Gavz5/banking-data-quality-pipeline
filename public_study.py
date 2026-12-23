"""Public retail line-item quality experiment; routing fields are placeholders."""
import csv
import io
import json
import hashlib
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from pipeline import FIELDS, open_db, ingest, reports
from assurance import reconcile

SOURCE = Path(__file__).with_name("public_retail.csv")

def run():
    raw = SOURCE.read_bytes()
    lines = list(csv.DictReader(io.StringIO(raw.decode())))
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, FIELDS)
    writer.writeheader()
    for r in lines:
        writer.writerow(dict(transaction_id=f"RETAIL-{int(r['row']):04}", account_token="DEMO-PUBLIC",
            posted_at=r["timestamp"], amount=str(Decimal(r["quantity"])*Decimal(r["unit_price"])),
            currency="GBP", channel="BANK_TRANSFER", source_system="CORE"))
    with TemporaryDirectory() as tmp:
        db = open_db(":memory:")
        try:
            batch, replay = ingest(db, buffer.getvalue().encode(), SOURCE.name)
            result = reports(db, batch, replay, tmp)
            _, replay2 = ingest(db, buffer.getvalue().encode(), SOURCE.name)
            result["identical_batch_replay_blocked"] = replay2
            result["canonical_rows_after_replay"] = db.execute("SELECT COUNT(*) FROM transaction_fact").fetchone()[0]
            result["quarantine_rules"] = [dict(x) for x in db.execute("SELECT rule_code,row_count FROM batch_rule_metrics")]
            control=reconcile(db)
            result["independent_field_value_checks"]=control["field_value_checks"]
            result["lineage_and_value_control_state"]=control["state"]
        finally:
            db.close()
    result["source_sha256"] = hashlib.sha256(raw).hexdigest()
    result["scope"] = "Real retail line amounts; synthetic account, channel and source-system placeholders. No actual bank records."
    return result

if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
