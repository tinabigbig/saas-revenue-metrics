"""Compare all eight Snowflake marts to the original DuckDB marts at their full grain."""
from datetime import date, datetime
from decimal import Decimal
from numbers import Real
import math

MARTS = {
    "fct_arr_monthly":("account_id","month_end"),
    "fct_arr_bridge":("month_end",),
    "fct_contract_acv":("subscription_id",),
    "fct_billings_monthly":("month_end",),
    "rpt_billings_vs_arr":("month_end",),
    "fct_renewals":("subscription_id",),
    "fct_nrr":("month_end",),
    "fct_usage_monthly":("month_end",),
}

def normalize(v):
    if isinstance(v,datetime):
        return v.date().isoformat()
    if isinstance(v,date):
        return v.isoformat()
    return v

def equal(a,b,column):
    a,b=normalize(a),normalize(b)
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a,bool) or isinstance(b,bool):
        return isinstance(a,bool) and isinstance(b,bool) and a==b
    if isinstance(a,(Real,Decimal)) and isinstance(b,(Real,Decimal)):
        # NRR is a ratio. Monetary values reconcile within one cent.
        tol=1e-5 if column=="nrr" else 0.01
        return math.isclose(float(a),float(b),rel_tol=0,abs_tol=tol)
    return a==b

def indexed(columns,rows,keys):
    if len(columns)!=len(set(columns)):
        raise AssertionError("Duplicate column names")
    result={}
    for row in rows:
        record=dict(zip(columns,row))
        key=tuple(normalize(record[k]) for k in keys)
        if any(v is None for v in key) or key in result:
            raise AssertionError(f"Invalid or duplicate key: {key}")
        result[key]=record
    return result

def compare(name,local_columns,local_rows,cloud_columns,cloud_rows):
    lc=[c.lower() for c in local_columns]
    cc=[c.lower() for c in cloud_columns]
    if set(lc)!=set(cc):
        raise AssertionError(f"{name}: column mismatch")
    a=indexed(lc,local_rows,MARTS[name])
    b=indexed(cc,cloud_rows,MARTS[name])
    if not a or a.keys()!=b.keys():
        raise AssertionError(f"{name}: row/key mismatch ({len(a)} vs {len(b)})")
    for key,row in a.items():
        for col,value in row.items():
            if not equal(value,b[key][col],col):
                raise AssertionError(f"{name} {key} {col}: {value!r} vs {b[key][col]!r}")
    return len(a)

def reconcile(duck,cloud):
    counts={}
    with cloud.cursor() as cur:
        for name in MARTS:
            d=duck.execute(f"SELECT * FROM {name}")
            dc=[c[0] for c in d.description]
            dr=d.fetchall()
            cur.execute(f"SELECT * FROM SAAS_PORTFOLIO.BUILD.{name}")
            cc=[c[0] for c in cur.description]
            counts[name]=compare(name,dc,dr,cc,cur.fetchall())
            print(f"PASS parity {name}: {counts[name]} rows",flush=True)
    return counts
