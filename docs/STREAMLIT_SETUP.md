# Bounded finance dashboard (implementation; live deployment pending)

The user verified the published monthly coverage in Snowsight on December 5, 2026 (Toronto) using the READER role: first month 2024-01-31, last month 2025-12-31, 24 distinct months, query displayed 787 ms. The worksheet included USE SECONDARY ROLES NONE. The dashboard derives its available periods from the actual serving rows, not a hard-coded date or the current date.

Snowflake warehouse-runtime apps run with owner rights. Use a separate APP_OWNER role, granted SELECT only on the published FINANCE_MONTHLY table, warehouse usage and creation privileges in APPS, not access to RAW or BUILD. The service identity can assume the role to deploy; the connection disables secondary roles. READER receives app usage only. No free-form SQL, external network integration, Cortex calls or compute pools. Existing semantic view remains unchanged. The stage and application are isolated from the financial publishing schemas. The app queries the serving table directly and uses fixed question choices, not Cortex Analyst.

## Deployment
1. As ACCOUNTADMIN in Snowsight run snowflake/bootstrap_app.sql. Inspect SHOW GRANTS output. Do not grant RAW/BUILD access or use ACCOUNTADMIN as application owner.
2. In the configured Cloud Shell repository, pull main and run:
```bash
python -m pytest checks/test_finance_dashboard.py -q
python -m scripts.deploy_finance_dashboard
```
The second command explicitly uses the warehouse runtime, uploads two files to an internal stage, replaces only the dedicated FINANCE_DASHBOARD app, initializes a live version and grants READER usage. Requires the existing Snowflake connection environment variables and encrypted private key. The script verifies APP_OWNER's denied RAW query before creating the object.
3. In Snowsight, use READER and open Workspaces/Projects > Streamlit > SaaS Finance Intelligence (SAAS_PORTFOLIO.APPS.FINANCE_DASHBOARD). Check real runtime, not only object creation.

## Acceptance checks (pending)
- Latest date 2025-12-31, ARR CAD 13,209,540, NRR 88.37%, ARR YoY 37.60%.
- Select December 2024: ARR CAD 9,600,030.
- Confirm 2026 is absent from date selectors.
- Select full available billings range: CAD 22,334,916.15.
- Check app owner RAW denial and reader can open app; no separate-user isolation claim.
- Inspect actual warehouse credit consumption and close the app when done. Five-credit warehouse monitor is not a hard spending cap. No AI requests are made.
- Offline unit tests cover invalid/duplicate dates, missing prior year, missing billing months, non-finite values, decimal totals. They are not a substitute for live runtime tests.

References: https://docs.snowflake.com/en/sql-reference/sql/create-streamlit and https://docs.snowflake.com/en/developer-guide/streamlit/object-management/privileges.
