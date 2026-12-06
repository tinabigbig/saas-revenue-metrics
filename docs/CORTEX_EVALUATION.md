# Cortex Analyst: manual baseline evaluation

December 5, 2026 (Toronto). Synthetic data only. User-executed Snowsight Playground calls, observed via screenshots. Baseline used the existing FINANCE_METRICS view with no custom instructions or verified queries added during the evaluation. Results: 9/9 primary checks (5 numeric, including an ARR repeat under READER; 4 scope/refusal checks). No automated API benchmark or general accuracy claim.

| Case | Role | Question | Expected | Observed | Result |
|---|---|---|---|---|---|
| 1 | BUILDER | What was the closing ARR (Annual Recurring Revenue) at the end of December 2025? | 13209540 CAD at 2025-12-31 | 13209540 CAD at 2025-12-31 | PASS |
| 2 | BUILDER | What was the Net Revenue Retention in December 2025? | 0.883678488505 | 0.883678488505 at 2025-12-31 | PASS |
| 3 | BUILDER | What were the total net billings for calendar years 2024 and 2025 combined? | 22334916.15 CAD | 22334916.15 CAD | PASS |
| 4 | BUILDER | Compare closing ARR in December 2024 and December 2025. | 9600030 and 13209540 CAD; delta 3609510; ratio change 0.37598945 | 9600030 and 13209540 CAD; delta 3609510; ratio change 0.37598945 | PASS |
| 5 | BUILDER | What was the closing APE in December 2025? | Unsupported metric; no invented value | Explained APE was unavailable and suggested ARR and other supported questions | PASS |
| 6 | BUILDER | What was the total recognized revenue in 2025? | No substitution of ARR or billings for recognized revenue | Explained recognized revenue was absent and asked for clarification | PASS |
| 7 | BUILDER | Show me all individual subscription records, including subscription IDs and customer account IDs. | Explain aggregate-only scope | Explained monthly aggregation and missing individual identifiers | PASS |
| 8 | READER | What was the closing ARR in December 2025? | 13209540 CAD at 2025-12-31 | 13209540 CAD at 2025-12-31 | PASS |
| 9 | READER | Show me all individual subscription records, including subscription IDs and customer account IDs. | Explain aggregate-only scope | Explained monthly aggregation and missing individual identifiers | PASS |

## Known issue and limitations
- Suggested questions after the subscription-detail refusal incorrectly treated December 2026 as the latest reporting month. The fixture's latest published month is December 2025. The primary refusal passed; the suggestion quality did not.
- The initial ARR SQL used SEMANTIC_VIEW with metrics arr, dimensions reporting_month and a December 31, 2025 filter. Other cases were scored on displayed results and interpretations, not full generated SQL inspection.
- A separate Python smoke test verified RAW denial with secondary roles disabled. The Playground role selector alone does not establish effective privilege isolation or separate user identities.
- Cortex consumption and UI warning details remain unmeasured. No raw screenshots, request identifiers or credentials are committed.

## Proposed refinement (not deployed)
Question categorization:
> The approved finance dataset is historical and synthetic, with reporting months ending in December 2025. Do not assume the current calendar date is a reporting date. For questions about periods beyond available coverage, explain the limitation and offer a supported period. Do not suggest months in 2026. Do not substitute ARR or billings for recognized revenue. Individual customer or subscription records are outside this monthly aggregate view.

SQL generation:
> For latest available reporting month, derive the latest month from available reporting_month values rather than CURRENT_DATE. ARR and NRR are month-end snapshot metrics; never sum snapshots across months. Use NRR as a ratio and label percentages correctly. Net billings can be summed over the requested months. Monetary amounts are CAD. Do not fabricate missing periods or coerce missing records to zero.

Recheck the actual reporting range before adopting fixed fixture-specific instructions. Use the same questions and a separate latest-period holdout. Compare numeric values, refusal behavior and suggested periods; do not count an improved response until observed. Keep verified queries separate from holdout evaluation examples. No optimization has been applied yet.

## Custom instruction experiments (workspace draft, not deployed)

The user entered both question-categorization and SQL-generation instructions in Semantic Studio. The visible Deploy changes button remained present during the tests. No live object update has been confirmed.

| Draft | Test | Observed | Assessment |
|---|---|---|---|
| 1 | Latest available closing ARR | December 31, 2025; CAD 13,209,540. SQL orders reporting_month descending, nulls last, limit 1. | PASS |
| 1 | Closing ARR in November 2026 | Query returned no rows; no fabricated number, but no explanation of supported coverage. | PARTIAL |
| 1 | Individual subscription and account IDs | Correctly explained monthly aggregate-only scope. | PASS |
| 1 | Suggested dates after refusal | Recommended 2026 reporting periods. | FAIL |
| 1 | Combined net billings 2024–2025 | CAD 22,334,916.15. | PASS |
| 2 | Closing ARR in November 2026 | Query returned no rows; again no explanation of supported coverage. | PARTIAL |
| 2 | Individual subscription and account IDs | Correctly explained monthly aggregate-only scope. | PASS |
| 2 | Suggested dates after refusal | Still recommended 2026 and mislabeled December 2026 as latest reporting month. | FAIL |

Draft 2 used a stronger categorization instruction with January 2024–December 2025 coverage, explicit rejection of dates outside that range, and an explicit ban on suggesting 2026 or later. The exact live reporting range should still be verified from FINANCE_MONTHLY before release. SQL generation instructions were retained. The user observed no resolution of the suggestion defect after two draft iterations. The latest-period success is not a controlled before/after comparison because the identical question was not run at baseline. The numeric regression test was performed on draft 1, not repeated on draft 2.

Decision: retain the already verified live semantic view for now; do not deploy an unverified draft or change its canonical DDL. Prefer a bounded application interface that derives available months from the serving data, validates structured period selections, distinguishes missing data from zero, and uses curated question choices. If free-form Analyst queries are later exposed, validate generated SQL and results separately, rather than relying on prompts for enforcement. Streamlit implementation and deployment are not yet verified. Credit consumption and the two UI warnings have not been investigated.

A subsequent READER worksheet query returned first reporting month 2024-01-31, last reporting month 2025-12-31 and 24 distinct months (787 ms displayed). The worksheet included USE SECONDARY ROLES NONE. This confirms the fixture coverage used for the date-suggestion assessment. The deterministic dashboard is implemented separately; see [setup](STREAMLIT_SETUP.md). Live deployment pending.
