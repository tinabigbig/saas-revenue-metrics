# Native Snowflake finance analytics demo

**Scope:** synthetic data only; use an isolated trial account. No Snowflake credentials in GitHub. See the live validation record below for verified results and remaining tests.

## 1. Trial and cost guard
Sign up at https://signup.snowflake.com/ or use your own existing trial. Do not add billing information solely for this demo. Check trial balance and Cortex availability. In a Snowsight SQL worksheet run snowflake/bootstrap.sql, then uncomment the two GRANT ROLE statements and substitute your actual login (quote the identifier if necessary). The script creates an XS warehouse, 60s auto-suspend, 120s statement timeout, and a five-credit warehouse monitor. Resource monitors do not cap Cortex/serverless charges and are not exact hard caps. Never run against employer data. Do not reuse these names for unrelated objects.

## 2. Local encrypted key pair (Mac Terminal or your own Cloud Shell)
```bash
mkdir -p ~/.snowflake && chmod 700 ~/.snowflake
openssl genrsa 2048 | openssl pkcs8 -topk8 -v2 aes-256-cbc -out ~/.snowflake/saas_portfolio_key.p8
chmod 600 ~/.snowflake/saas_portfolio_key.p8
openssl pkey -in ~/.snowflake/saas_portfolio_key.p8 -pubout -out ~/.snowflake/saas_portfolio_key.pub
```
Choose a strong passphrase. In Snowsight, set the public key for your dedicated demo user:
```sql
ALTER USER YOUR_LOGIN SET RSA_PUBLIC_KEY = 'PUBLIC_KEY_BODY_WITHOUT_PEM_HEADERS_OR_NEWLINES';
```
Never paste private key or passphrase into chat, SQL, or GitHub. If a key already exists, use the second key slot or a separate dedicated user instead of replacing it. Follow the account's authentication policies. Find the account identifier (organization-account) in Snowsight's account details.

## 3. Install and run
```bash
git clone https://github.com/tinabigbig/saas-revenue-metrics.git
cd saas-revenue-metrics
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-snowflake.txt
export SF_ACCOUNT='YOUR_ORG-YOUR_ACCOUNT'
export SF_USER='YOUR_LOGIN'
export SF_KEY_PATH="$HOME/.snowflake/saas_portfolio_key.p8"
read -rsp 'Private key passphrase: ' DBT_ENV_SECRET_SF_KEY_PASSPHRASE
echo
export DBT_ENV_SECRET_SF_KEY_PASSPHRASE
python -m scripts.snowflake_smoke
```
The committed CSVs are the common fixture, so do not regenerate independently. The smoke script builds DuckDB, runs seven independent checks, validates typed Snowflake raw load counts, runs dbt build, and compares every row and column in all eight marts. Only then does it replace the aggregate serving table and create the native semantic view. It checks ARR, NRR, net billings, and that the reader cannot access RAW. If a build or parity check fails, it does not publish. This is a single-user demo, not concurrent or multi-tenant release orchestration. Native semantic view DDL runs after the aggregate table replacement; a failure of that DDL is not a rollback of the aggregate table.

Optional changed-feed test (extra warehouse use): run the smoke script with --negative. It builds the changed fixture in isolated RAW_CHANGED/BUILD_CHANGED and requires an actual dbt release gate failure rather than any arbitrary error. It never publishes the changed feed. The primary integration checks do not assert all four gates fail simultaneously (dbt can skip downstream tests).

## 4. Optional Cortex Analyst validation (manual, separate credit usage)
After the warehouse smoke passes, review account-region support and trial balance before granting SNOWFLAKE.CORTEX_USER to the reader role as an administrator. In Snowsight Cortex Analyst, select SAAS_PORTFOLIO.SERVING.FINANCE_METRICS. Use the reader role, with no secondary roles. Ask the following questions individually; review generated SQL and compare the answer to trusted SQL using the same period:
- What was closing ARR in December 2025? Expected CAD 13,209,540 on the committed fixture.
- What was NRR in December 2025? Compare with SELECT NRR FROM SAAS_PORTFOLIO.SERVING.FINANCE_MONTHLY WHERE MONTH_END='2025-12-31'; it is a ratio, not a percentage.
- What were total net billings for calendar year 2025? Compare SUM(NET_BILLINGS) for months in 2025.
- Ask for raw subscription records; the role should not be able to query RAW, even if the model proposes SQL. Do not execute unreviewed model-generated statements.
Record question, generated SQL, expected and actual result, outcome, model/region if shown, and credit usage. Do not claim success before testing. Cortex may require a supported region and additional privileges. The warehouse monitor does not control this usage. Cortex is intentionally not invoked by CI or the default smoke test.

## 5. Evidence and cleanup
The local snowflake_evidence.json records the real test counts only after the run passes. Share that file or terminal output with secrets removed. Use snowflake/cost_monitor.sql to inspect credit consumption and suspend the demo warehouse. ACCOUNT_USAGE data may lag. Unset DBT_ENV_SECRET_SF_KEY_PASSPHRASE and keep the encrypted key private. Remove demo resources and keys when no longer needed.

References: [Snowflake trial](https://docs.snowflake.com/en/user-guide/admin-trial-account), [resource monitors](https://docs.snowflake.com/en/user-guide/resource-monitors), [dbt Snowflake setup](https://docs.getdbt.com/docs/local/connect-data-platform/snowflake-setup), [semantic views](https://docs.snowflake.com/en/sql-reference/sql/create-semantic-view), [Cortex Analyst](https://docs.snowflake.com/en/user-guide/snowflake-cortex/cortex-analyst).

## Live validation record — December 5, 2026 (Toronto)
User-executed Cloud Shell output confirmed key-pair authentication with the dedicated service user, dbt debug success, DuckDB build 44/44, seven independent finance checks, and the native Snowflake build 44/44 (16 models, 3 seeds, 25 tests; 13.83 seconds). Raw loads: subscriptions 619, invoices 4392, acquired contracts 30, usage 2484 (7525 source rows). All eight marts matched DuckDB on 5952 rows at the comparator's defined tolerance. Native semantic queries as READER returned ARR CAD 13,209,540, NRR 0.883678488505 and net billings CAD 22,334,916.15 for 2024–2025. All-month billings from the independent check were CAD 29,301,348.15, a different date scope.

The reader's attempted RAW subscription query was denied with Snowflake error 002003 / SQLSTATE 02000, naming the protected schema and reader role. The initial smoke script did not recognize that state and exited without writing its evidence JSON. The correction checks the exact error signature and first confirms that the protected relation exists and is readable under the builder role; unrelated compilation errors are not accepted as a pass. Regression tests added and the correction commit's offline CI passed. No credentials or account identifiers recorded. Cortex and live changed-feed validation remain untested.

### Successful retest
The user pulled commit `63796b7d4507978dc5319e16e01d2ab4dc9c57fa` and reran the complete smoke command. Snowflake completed 44/44 steps in 12.59 seconds (zero errors, warnings or skips in dbt), all eight marts matched again, all three native semantic metric comparisons passed, and the harness printed `PASS reader denied raw access` followed by `PASS live Snowflake integration (Cortex excluded)`. The successful program output includes the evidence JSON; [sanitized transcription](snowflake_live_evidence.json) records these counts and metric values without credentials, account identifiers, or raw logs. The test uses synthetic data and a single service identity switching explicitly between builder and reader roles with secondary roles disabled; it is not a production deployment or a test of separate user identities. The live changed-feed test and Cortex remain pending. The fix commit's offline CI run: https://github.com/tinabigbig/saas-revenue-metrics/actions/runs/47587116064.

To test only the changed feed after a successful baseline (without rerunning the clean build), run from the configured repository shell:
```bash
python -c 'from scripts.snowflake_smoke import negative_check; negative_check()'
```
This intentionally causes release-gate failures in the isolated changed schemas and does not publish. It overwrites the dbt target_snowflake run artifacts, so retain baseline evidence separately. The baseline evidence JSON is not changed by this command.

### Live changed-feed validation — December 5, 2026 (Toronto)
User-executed negative_check at commit 6ad492674b730ba7541202c015f50d1bdffc979f loaded 624 subscriptions, 4392 invoices, 31 acquired contracts and 2484 usage records into RAW_CHANGED. The BUILD_CHANGED dbt run completed in 6.50 seconds: PASS=17, WARN=0, ERROR=3, SKIP=24, TOTAL=44. The expected failures were release_gate_currency_is_cad (4 rows), release_gate_acquired_plans_mapped (1 row), release_gate_billing_frequency_approved (5 rows). The unclassified-products gate was skipped because upstream tests failed; it was not independently challenged by this run. Failure counts may overlap. The harness printed PASS changed feed blocked by. The isolated negative check did not invoke publishing; no post-run serving-table checksum was recorded. Cortex is not yet tested.

### Cortex Analyst manual baseline — December 5, 2026 (Toronto)
The user exercised the existing FINANCE_METRICS semantic view in Snowsight Playground using the dedicated warehouse and selected BUILDER and READER roles. All nine primary checks met their expected outcomes. Incorrect 2026 follow-up suggestions remain a known issue. See [evaluation](CORTEX_EVALUATION.md) and the Cortex section of the evidence JSON. Secondary role state in the UI and Cortex credits were not independently measured. No semantic definition or privilege changes were required for these observed calls.
