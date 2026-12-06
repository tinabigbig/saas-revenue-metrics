"""Connection settings for the dedicated synthetic portfolio account. No secrets in code."""
import os
from pathlib import Path

DATABASE = "SAAS_PORTFOLIO"
WAREHOUSE = "SAAS_PORTFOLIO_WH"
BUILDER = "SAAS_PORTFOLIO_BUILDER"
READER = "SAAS_PORTFOLIO_READER"
APP_OWNER = "SAAS_PORTFOLIO_APP_OWNER"
ROOT = Path(__file__).resolve().parents[1]

def connect(role=BUILDER, schema="BUILD"):
    import snowflake.connector
    if role not in {BUILDER, READER, APP_OWNER} or schema not in {"RAW","RAW_CHANGED","BUILD","BUILD_CHANGED","SERVING","APPS"}:
        raise ValueError("Unexpected role or schema")
    if (role == APP_OWNER) != (schema == "APPS"):
        raise ValueError("Unexpected role or schema")
    if os.getenv("SF_DATABASE", DATABASE).upper() != DATABASE:
        raise ValueError("Use only the dedicated SAAS_PORTFOLIO database")
    con = snowflake.connector.connect(
        account=os.environ["SF_ACCOUNT"], user=os.environ["SF_USER"],
        authenticator="SNOWFLAKE_JWT",
        private_key_file=os.environ["SF_KEY_PATH"],
        private_key_file_pwd=os.environ["DBT_ENV_SECRET_SF_KEY_PASSPHRASE"],
        role=role, warehouse=WAREHOUSE, database=DATABASE, schema=schema,
        session_parameters={"QUERY_TAG":"SAAS_PORTFOLIO_SMOKE","STATEMENT_TIMEOUT_IN_SECONDS":120},
        login_timeout=60, network_timeout=120,
    )
    try:
        with con.cursor() as cur:
            cur.execute("USE SECONDARY ROLES NONE")
            cur.execute("SELECT CURRENT_ROLE(), CURRENT_DATABASE(), CURRENT_WAREHOUSE()")
            if tuple(cur.fetchone()) != (role, DATABASE, WAREHOUSE):
                raise RuntimeError("Unexpected session context")
        return con
    except Exception:
        con.close()
        raise
