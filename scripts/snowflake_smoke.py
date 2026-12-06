"""Opt-in real warehouse integration. Requires own trial account and bootstrap.
Never called by CI. No Cortex requests; AI costs are a separate opt-in step.
"""
import argparse
import json
import os
import subprocess
from pathlib import Path
import duckdb
from scripts.snowflake_config import connect,ROOT,READER
from scripts.snowflake_load import load
from scripts.snowflake_parity import reconcile,equal

def run_dbt(target, schema="BUILD", raw="RAW"):
    env=dict(os.environ,SF_DATABASE="SAAS_PORTFOLIO",SF_BUILD_SCHEMA=schema,SF_RAW_SCHEMA=raw)
    cmd=["dbt","build","--profiles-dir",".","--target",target]
    if target=="snowflake":
        cmd+=["--target-path","target_snowflake","--no-partial-parse"]
    run=subprocess.run(cmd,env=env,cwd=ROOT)
    return run.returncode

def is_expected_raw_denial(exc):
    """Only accept the observed denial for the exact protected schema and role."""
    msg = str(exc).upper()
    return (
        exc.errno == 2003
        and exc.sqlstate == "02000"
        and "SCHEMA 'SAAS_PORTFOLIO.RAW' DOES NOT EXIST OR NOT AUTHORIZED" in msg
        and "PRIMARY ROLE SAAS_PORTFOLIO_READER MUST HAVE USAGE" in msg
    )

def publish_and_test(cloud,duck):
    with cloud.cursor() as cur:
        # Positive control: prove the protected relation exists and is readable by BUILDER.
        cur.execute("SELECT COUNT(*) FROM SAAS_PORTFOLIO.RAW.SUBSCRIPTIONS")
        if cur.fetchone()[0] <= 0:
            raise AssertionError("Protected RAW fixture is empty")
        cur.execute((ROOT/"snowflake/publish_monthly.sql").read_text())
        cur.execute((ROOT/"snowflake/semantic_view.sql").read_text())
        cur.execute("GRANT SELECT ON TABLE SAAS_PORTFOLIO.SERVING.FINANCE_MONTHLY TO ROLE SAAS_PORTFOLIO_READER")
        cur.execute("GRANT SELECT ON SEMANTIC VIEW SAAS_PORTFOLIO.SERVING.FINANCE_METRICS TO ROLE SAAS_PORTFOLIO_READER")
    # Explicit reader role, with secondary roles disabled in connect().
    with connect(role=READER,schema="SERVING") as reader:
        with reader.cursor() as cur:
            for metric,local_sql,column in [
                ("monthly.arr","SELECT closing_arr FROM fct_arr_bridge WHERE month_end=DATE '2025-12-31'","arr"),
                ("monthly.nrr","SELECT nrr FROM fct_nrr WHERE month_end=DATE '2025-12-31'","nrr"),
                ("monthly.net_billings","SELECT SUM(net_billings) FROM fct_billings_monthly WHERE month_end BETWEEN DATE '2024-01-01' AND DATE '2025-12-31'","net_billings")
            ]:
                cur.execute(f"SELECT * FROM SEMANTIC_VIEW(SAAS_PORTFOLIO.SERVING.FINANCE_METRICS METRICS {metric})")
                actual=cur.fetchone()[0]
                expected=duck.execute(local_sql).fetchone()[0]
                if not equal(actual,expected,column):
                    raise AssertionError(f"Semantic metric mismatch: {metric}: {actual} vs {expected}")
                print(f"PASS semantic {metric}: {actual}",flush=True)
            from snowflake.connector.errors import ProgrammingError
            try:
                cur.execute("SELECT COUNT(*) FROM SAAS_PORTFOLIO.RAW.SUBSCRIPTIONS")
            except ProgrammingError as exc:
                if not is_expected_raw_denial(exc):
                    raise
                print("PASS reader denied raw access",flush=True)
            else:
                raise AssertionError("Reader unexpectedly accessed raw data")
    return 4

def negative_check():
    # Change simulator writes only data/raw_changed; build schema is isolated.
    subprocess.run(["python","change_impact/simulate_upstream_change.py"],cwd=ROOT,check=True)
    load(ROOT/"data/raw_changed","RAW_CHANGED")
    if run_dbt("snowflake","BUILD_CHANGED","RAW_CHANGED")==0:
        raise AssertionError("Changed feed unexpectedly passed release gates")
    result=json.loads((ROOT/"target_snowflake/run_results.json").read_text())
    failures=[r["unique_id"] for r in result["results"]
              if r["status"]=="fail" and "release_gate_" in r["unique_id"]]
    if not failures:
        raise AssertionError("Build failed, but no release gate failure was observed")
    print("PASS changed feed blocked by:",", ".join(failures),flush=True)
    # Publishing is not called for this isolated build.
    return failures

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--negative",action="store_true",help="Optional additional warehouse credits: test the changed feed")
    args=parser.parse_args()
    if run_dbt("dev")!=0:
        raise SystemExit("DuckDB build failed")
    subprocess.run(["python","checks/independent_check.py"],cwd=ROOT,check=True)
    evidence={"raw_counts":load(ROOT/"data/raw","RAW")}
    if run_dbt("snowflake")!=0:
        raise SystemExit("Snowflake build failed; serving table was not published")
    result=json.loads((ROOT/"target_snowflake/run_results.json").read_text())
    evidence["dbt_status_counts"]={}
    for item in result["results"]:
        s=item["status"]
        evidence["dbt_status_counts"][s]=evidence["dbt_status_counts"].get(s,0)+1
    with duckdb.connect(str(ROOT/"data/saas.duckdb"),read_only=True) as duck:
        with connect() as cloud:
            evidence["mart_row_counts"]=reconcile(duck,cloud)
            evidence["semantic_and_access_passes"]=publish_and_test(cloud,duck)
    if args.negative:
        evidence["changed_feed_failed_gates"]=negative_check()
    (ROOT/"snowflake_evidence.json").write_text(json.dumps(evidence,indent=2)+"\n")
    print(json.dumps(evidence,indent=2))
    print("PASS live Snowflake integration (Cortex excluded)")

if __name__=="__main__":
    main()
