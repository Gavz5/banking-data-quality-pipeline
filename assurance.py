"""Reconcile independent fictional transaction batches and exercise restart safety."""
import argparse
import csv
import io
import json
import tempfile
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from pipeline import FIELDS, ingest, open_db


def encode(records):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerows(records)
    return out.getvalue().encode()


def transaction(tid, amount, currency="INR"):
    return dict(transaction_id=tid, account_token="DEMO-AC01",
                posted_at="2026-12-01T12:00:00Z", amount=amount,
                currency=currency, channel="BANK_TRANSFER", source_system="CORE")


def fixtures():
    return [
        ("batch-a.csv", encode([transaction("TX-A01", "1200.25"),
                                 transaction("TX-A02", "50.00", "USD"),
                                 transaction("TX-X01", "-5.00")])),
        ("batch-b.csv", encode([transaction("TX-A01", "1200.25"),
                                 transaction("TX-B01", "800.00"),
                                 transaction("TX-B02", "25.00", "USD"),
                                 transaction("TX-B03", "11.0001")])),
        ("batch-empty.csv", encode([])),
    ]


def reconcile(conn):
    """Cross-check independent tables, not just reported batch counters."""
    anomalies = []
    summaries = []
    query = """
    SELECT b.batch_id, b.source_name, b.input_rows, b.accepted_rows, b.rejected_rows,
           (SELECT COUNT(*) FROM staging_raw r WHERE r.batch_id=b.batch_id) AS staged,
           (SELECT COUNT(*) FROM staging_raw r WHERE r.batch_id=b.batch_id AND r.disposition='ACCEPTED') AS staged_accepted,
           (SELECT COUNT(*) FROM staging_raw r WHERE r.batch_id=b.batch_id AND r.disposition='QUARANTINED') AS staged_quarantined,
           (SELECT COUNT(*) FROM transaction_fact t WHERE t.batch_id=b.batch_id) AS canonical,
           (SELECT COUNT(*) FROM staging_raw r WHERE r.batch_id=b.batch_id AND r.disposition='QUARANTINED'
             AND NOT EXISTS (SELECT 1 FROM quarantine_reason q WHERE q.batch_id=r.batch_id AND q.row_number=r.row_number)) AS missing_reasons,
           (SELECT COUNT(*) FROM staging_raw r WHERE r.batch_id=b.batch_id AND r.disposition='ACCEPTED'
             AND NOT EXISTS (SELECT 1 FROM transaction_fact t WHERE t.batch_id=r.batch_id AND t.row_number=r.row_number)) AS missing_facts,
           (SELECT COUNT(*) FROM staging_raw r WHERE r.batch_id=b.batch_id AND r.disposition='QUARANTINED'
             AND EXISTS (SELECT 1 FROM transaction_fact t WHERE t.batch_id=r.batch_id AND t.row_number=r.row_number)) AS quarantined_facts,
           (SELECT COUNT(*) FROM staging_raw r WHERE r.batch_id=b.batch_id AND r.disposition='ACCEPTED'
             AND EXISTS (SELECT 1 FROM quarantine_reason q WHERE q.batch_id=r.batch_id AND q.row_number=r.row_number)) AS accepted_with_reasons
    FROM ingestion_batch b ORDER BY b.source_name, b.batch_id
    """
    for r in conn.execute(query):
        row = dict(r); summaries.append(row)
        valid = (row["input_rows"] == row["staged"] ==
                 row["accepted_rows"] + row["rejected_rows"] and
                 row["accepted_rows"] == row["staged_accepted"] == row["canonical"] and
                 row["rejected_rows"] == row["staged_quarantined"] and
                 not any(row[k] for k in ("missing_reasons", "missing_facts",
                                          "quarantined_facts", "accepted_with_reasons")))
        if not valid:
            anomalies.append({"batch_id": row["batch_id"], "reason": "DISPOSITION_OR_LINEAGE_MISMATCH"})
    checked = 0
    for r in conn.execute("""SELECT t.*, s.raw_json FROM transaction_fact t
              JOIN staging_raw s ON t.batch_id=s.batch_id AND t.row_number=s.row_number"""):
        checked += 1
        try:
            raw = json.loads(r["raw_json"])
            expected = (raw["transaction_id"].strip(), raw["account_token"].strip(),
                datetime.fromisoformat(raw["posted_at"].strip().replace("Z","+00:00")).astimezone(timezone.utc).isoformat(),
                Decimal(raw["amount"].strip())*100, raw["currency"].strip().upper(),
                raw["channel"].strip().upper(), raw["source_system"].strip().upper())
            actual = tuple(r[k] for k in ("transaction_id","account_token","posted_at","amount_minor","currency","channel","source_system"))
            if expected != actual:
                raise ValueError("Field mismatch")
        except (ValueError, TypeError, KeyError, AttributeError, InvalidOperation, OverflowError):
            anomalies.append({"batch_id":r["batch_id"],"row_number":r["row_number"],"reason":"RAW_CANONICAL_VALUE_MISMATCH"})
    totals = {k: sum(r[k] for r in summaries) for k in
              ("input_rows", "staged", "accepted_rows", "rejected_rows", "canonical")}
    # Never sum heterogeneous currencies together.
    currency_totals = [dict(x) for x in conn.execute(
        "SELECT currency, COUNT(*) AS accepted_records, SUM(amount_minor) AS accepted_minor "
        "FROM transaction_fact GROUP BY currency ORDER BY currency")]
    for f in conn.execute("PRAGMA foreign_key_check"):
        anomalies.append({"reason": "FOREIGN_KEY_FAILURE", "table": f[0]})
    return dict(batches=summaries, totals=totals, accepted_by_currency=currency_totals,
                state="PASS" if not anomalies else "FAIL", anomalies=anomalies, field_value_checks=checked)


def run():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "fictional.sqlite"
        conn = open_db(path)
        try:
            replay_count = 0
            for name, raw in fixtures():
                _, replay = ingest(conn, raw, name)
                assert not replay
                _, replay = ingest(conn, raw, "replay-" + name)
                replay_count += int(replay)
            report = reconcile(conn)
            report.update(synthetic=True, identical_replays=replay_count,
                          rule_counts=[dict(r) for r in conn.execute(
                              "SELECT rule_code,COUNT(*) AS count FROM quarantine_reason GROUP BY rule_code ORDER BY rule_code")])
            return report
        finally:
            conn.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="output/assurance_report.json")
    args = parser.parse_args()
    result = run()
    path = Path(args.out); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["totals"], indent=2), "control status:", result["state"])
    if result["state"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
