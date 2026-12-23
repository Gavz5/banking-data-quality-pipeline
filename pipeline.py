"""Banking data quality case study: synthetic source data only."""
import argparse
import csv
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import io
import json
from pathlib import Path
import re
import sqlite3

FIELDS=("transaction_id","account_token","posted_at","amount","currency","channel","source_system")
CURRENCIES={"INR","USD","EUR","GBP"}
CHANNELS={"UPI","CARD","BANK_TRANSFER","ACH"}
SOURCES={"PAYMENTS","CORE","CARD_PROCESSOR"}


def open_db(path):
    conn=sqlite3.connect(path,isolation_level=None,timeout=10)
    conn.row_factory=sqlite3.Row
    conn.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))
    return conn


def decode(raw_bytes):
    reader=csv.DictReader(io.StringIO(raw_bytes.decode("utf-8-sig")), strict=True)
    if reader.fieldnames is None or len(set(reader.fieldnames))!=len(reader.fieldnames) or not set(FIELDS).issubset(reader.fieldnames):
        raise ValueError("Missing or duplicate required CSV headers")
    try:
        rows=list(reader)
    except csv.Error as exc:
        raise ValueError("Malformed CSV quoting") from exc
    if any(None in row or any(row[k] is None for k in FIELDS) for row in rows):
        raise ValueError("Malformed CSV row: incorrect number of columns")
    return rows


def evaluate(row, counts, existing):
    data={k:row[k].strip() for k in FIELDS}
    errors=[]
    if any(not data[k] for k in FIELDS):
        errors.append("MISSING_REQUIRED")
    tid=data["transaction_id"]
    if tid and not re.fullmatch(r"[A-Z0-9_-]{3,64}",tid):
        errors.append("INVALID_TRANSACTION_ID")
    if not re.fullmatch(r"DEMO-[A-Z0-9]{3,32}",data["account_token"]):
        errors.append("INVALID_ACCOUNT_TOKEN")
    if tid and counts[tid]>1:
        errors.append("DUPLICATE_IN_BATCH")
    if tid in existing:
        errors.append("DUPLICATE_CANONICAL")
    currency=data["currency"].upper()
    channel=data["channel"].upper()
    source=data["source_system"].upper()
    if currency not in CURRENCIES: errors.append("INVALID_CURRENCY")
    if channel not in CHANNELS: errors.append("INVALID_CHANNEL")
    if source not in SOURCES: errors.append("INVALID_SOURCE")
    posted=None
    try:
        dt=datetime.fromisoformat(data["posted_at"].replace("Z","+00:00"))
        if dt.tzinfo is None: raise ValueError
        posted=dt.astimezone(timezone.utc).isoformat()
    except (ValueError,OverflowError):
        errors.append("INVALID_TIMESTAMP")
    amount_minor=None
    try:
        amount=Decimal(data["amount"])
        if not amount.is_finite() or amount<=0 or amount!=amount.quantize(Decimal(".01")) or amount>Decimal("1000000000"): raise ValueError
        amount_minor=int(amount*100)
    except (ValueError,InvalidOperation,OverflowError):
        errors.append("INVALID_AMOUNT")
    canonical=(tid,data["account_token"],posted,amount_minor,currency,channel,source)
    return canonical,sorted(set(errors))


def ingest(conn,raw_bytes,filename):
    batch_id=hashlib.sha256(raw_bytes).hexdigest()
    rows=decode(raw_bytes)
    # Lock before reading existing IDs; prevents races on duplicate checks.
    conn.execute("BEGIN IMMEDIATE")
    try:
        already=conn.execute("SELECT batch_id FROM ingestion_batch WHERE batch_id=?",(batch_id,)).fetchone()
        if already:
            conn.execute("COMMIT")
            return batch_id,True
        existing={x[0] for x in conn.execute("SELECT transaction_id FROM transaction_fact")}
        counts=Counter(row["transaction_id"].strip() for row in rows)
        conn.execute("INSERT INTO ingestion_batch(batch_id,source_name,input_rows) VALUES(?,?,?)",(batch_id,filename,len(rows)))
        accepted=0
        for i,row in enumerate(rows,start=2):
            canonical,errors=evaluate(row,counts,existing)
            conn.execute("INSERT INTO staging_raw VALUES(?,?,?,?)",(batch_id,i,json.dumps(row,sort_keys=True),"QUARANTINED" if errors else "ACCEPTED"))
            if errors:
                conn.executemany("INSERT INTO quarantine_reason VALUES(?,?,?)",[(batch_id,i,e) for e in errors])
            else:
                conn.execute("INSERT INTO transaction_fact VALUES(?,?,?,?,?,?,?,?,?)",(*canonical,batch_id,i))
                accepted+=1
        conn.execute("UPDATE ingestion_batch SET accepted_rows=?,rejected_rows=? WHERE batch_id=?",(accepted,len(rows)-accepted,batch_id))
        check=conn.execute("SELECT accepted,quarantined,input_rows FROM batch_disposition WHERE batch_id=?",(batch_id,)).fetchone()
        if check["accepted"]!=accepted or check["accepted"]+check["quarantined"]!=check["input_rows"]:
            raise RuntimeError("Reconciliation count invariant failed")
        conn.execute("COMMIT")
        return batch_id,False
    except BaseException:
        conn.execute("ROLLBACK")
        raise


def reports(conn,batch_id,replayed,report_dir):
    out=Path(report_dir);out.mkdir(parents=True,exist_ok=True)
    summary=dict(conn.execute("SELECT * FROM batch_disposition WHERE batch_id=?",(batch_id,)).fetchone())
    summary["replayed"]=replayed
    summary["quality_pass_rate_pct"]=round(100*summary["accepted"]/summary["input_rows"],2) if summary["input_rows"] else None
    rules=[dict(x) for x in conn.execute("SELECT rule_code,row_count FROM batch_rule_metrics WHERE batch_id=? ORDER BY row_count DESC,rule_code",(batch_id,))]
    quarantine=[dict(x) for x in conn.execute("SELECT row_number,rule_code FROM quarantine_reason WHERE batch_id=? ORDER BY row_number,rule_code",(batch_id,))]
    for path,fields,records in (("quality_rules.csv",["rule_code","row_count"],rules),("quarantine.csv",["row_number","rule_code"],quarantine)):
        with (out/path).open("w",encoding="utf-8",newline="") as stream:
            writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader();writer.writerows(records)
    (out/"batch_summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    return summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",required=True);p.add_argument("--db",default="output/quality.sqlite");p.add_argument("--report-dir",default="output")
    a=p.parse_args();target=Path(a.db);target.parent.mkdir(parents=True,exist_ok=True)
    source=Path(a.input);conn=open_db(target)
    try:
        batch,replayed=ingest(conn,source.read_bytes(),source.name)
        print(json.dumps(reports(conn,batch,replayed,a.report_dir),indent=2))
    finally:
        conn.close()


if __name__=="__main__":
    main()
