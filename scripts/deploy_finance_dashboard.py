"""Opt-in deployment using the existing encrypted service credential.
Only the isolated APPS schema is modified. No Cortex or compute pool calls.
"""
from scripts.snowflake_config import connect, ROOT, APP_OWNER
from snowflake.connector.errors import ProgrammingError

def main():
    src = ROOT / "apps/finance_dashboard"
    stage = "@SAAS_PORTFOLIO.APPS.FINANCE_APP_SOURCE"
    app = "SAAS_PORTFOLIO.APPS.FINANCE_DASHBOARD"
    with connect(role=APP_OWNER, schema="APPS") as con:
        with con.cursor() as cur:
            cur.execute("SELECT MIN(MONTH_END), MAX(MONTH_END), COUNT(*) FROM SAAS_PORTFOLIO.SERVING.FINANCE_MONTHLY")
            print("Published coverage:", cur.fetchone(), flush=True)
            try:
                cur.execute("SELECT COUNT(*) FROM SAAS_PORTFOLIO.RAW.SUBSCRIPTIONS")
            except ProgrammingError as exc:
                msg = str(exc).upper()
                if exc.errno != 2003 or exc.sqlstate != "02000" or "SAAS_PORTFOLIO.RAW" not in msg or "NOT AUTHORIZED" not in msg:
                    raise
                print("PASS app owner denied RAW access", flush=True)
            else:
                raise AssertionError("App owner unexpectedly accessed RAW")
            cur.execute("CREATE STAGE IF NOT EXISTS SAAS_PORTFOLIO.APPS.FINANCE_APP_SOURCE")
            for name in ("streamlit_app.py", "environment.yml"):
                path = (src / name).resolve()
                cur.execute(f"PUT '{path.as_uri()}' {stage} AUTO_COMPRESS=FALSE OVERWRITE=TRUE")
                print("Stage upload:", name, cur.fetchall(), flush=True)
            cur.execute(f"""CREATE OR REPLACE STREAMLIT {app}
                FROM '{stage}' MAIN_FILE='streamlit_app.py'
                QUERY_WAREHOUSE=SAAS_PORTFOLIO_WH
                RUNTIME_NAME='SYSTEM$WAREHOUSE_RUNTIME'
                TITLE='SaaS Finance Intelligence'""")
            cur.execute(f"ALTER STREAMLIT {app} ADD LIVE VERSION FROM LAST")
            cur.execute(f"GRANT USAGE ON STREAMLIT {app} TO ROLE SAAS_PORTFOLIO_READER")
            print("PASS Streamlit object created and reader usage granted; open UI to validate runtime", flush=True)

if __name__ == "__main__":
    main()
