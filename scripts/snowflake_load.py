"""Load only the four known synthetic CSVs; fail closed on header/shape mismatch."""
import csv
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from scripts.snowflake_config import connect, ROOT

# Quoted lowercase acquired start/end match the existing dbt model exactly.
FEEDS = {
    "subscriptions": [
        ("subscription_id","VARCHAR"),("account_id","VARCHAR"),("product_code","VARCHAR"),
        ("start_date","DATE"),("end_date","DATE"),("term_months","INTEGER"),
        ("billing_frequency","VARCHAR"),("quantity","INTEGER"),("list_price_annual","NUMBER(18,4)"),
        ("discount_pct","NUMBER(12,6)"),("parent_subscription_id","VARCHAR"),
        ("change_type","VARCHAR"),("currency","VARCHAR")],
    "invoices":[("invoice_id","VARCHAR"),("subscription_id","VARCHAR"),("account_id","VARCHAR"),
        ("invoice_date","DATE"),("amount","NUMBER(20,4)"),("invoice_type","VARCHAR"),("loaded_at","TIMESTAMP_NTZ")],
    "acq_contracts":[("contract_ref","VARCHAR"),("customer_name","VARCHAR"),("plan","VARCHAR"),
        ("seats","INTEGER"),("monthly_fee_per_seat","NUMBER(18,4)"),("start","DATE"),("end","DATE"),("billing","VARCHAR")],
    "usage":[("account_id","VARCHAR"),("usage_month","DATE"),("credits","INTEGER")],
}

def convert(value, kind):
    if value == "":
        return None
    if kind == "DATE":
        return date.fromisoformat(value)
    if kind == "TIMESTAMP_NTZ":
        return datetime.fromisoformat(value)
    if kind == "INTEGER":
        return int(value)
    if kind.startswith("NUMBER"):
        return Decimal(value)
    return value

def read_feed(folder, name):
    fields = FEEDS[name]
    with (Path(folder)/f"{name}.csv").open(newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        if next(reader) != [n for n,_ in fields]:
            raise ValueError(f"Unexpected header: {name}")
        rows = []
        for line in reader:
            if len(line) != len(fields):
                raise ValueError(f"Unexpected column count: {name}")
            rows.append(tuple(convert(v,t) for v,(_,t) in zip(line,fields)))
    if not rows:
        raise ValueError(f"Empty feed: {name}")
    return rows

def load(folder, schema):
    if schema not in {"RAW","RAW_CHANGED"}:
        raise ValueError("Refusing to load outside isolated raw schemas")
    # Validate all files before modifying any Snowflake objects.
    parsed = {name:read_feed(folder,name) for name in FEEDS}
    counts = {}
    with connect(schema=schema) as con:
        with con.cursor() as cur:
            for name,fields in FEEDS.items():
                table=f"SAAS_PORTFOLIO.{schema}.{name.upper()}"
                columns=", ".join(f'"{n}" {t}' if n in {"start","end"} else f"{n} {t}" for n,t in fields)
                cur.execute(f"CREATE OR REPLACE TABLE {table} ({columns})")
                placeholders=", ".join(["%s"]*len(fields))
                rows=parsed[name]
                for i in range(0,len(rows),250):
                    cur.executemany(f"INSERT INTO {table} VALUES ({placeholders})",rows[i:i+250])
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                count=cur.fetchone()[0]
                if count != len(rows):
                    raise AssertionError(f"Load count mismatch: {name}")
                counts[name]=count
                print(f"PASS raw {name}: {count} rows",flush=True)
    return counts

if __name__=="__main__":
    load(ROOT/"data/raw","RAW")
