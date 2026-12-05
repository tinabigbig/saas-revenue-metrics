CREATE OR REPLACE SEMANTIC VIEW SAAS_PORTFOLIO.SERVING.FINANCE_METRICS
  TABLES (
    monthly AS SAAS_PORTFOLIO.SERVING.FINANCE_MONTHLY
      PRIMARY KEY (MONTH_END)
      COMMENT = 'One row per month end in the approved synthetic finance release'
  )
  DIMENSIONS (
    monthly.reporting_month AS MONTH_END
      WITH SYNONYMS = ('month end', 'reporting period')
      COMMENT = 'Calendar month end'
  )
  METRICS (
    monthly.arr NON ADDITIVE BY (monthly.reporting_month ASC) AS SUM(CLOSING_ARR)
      WITH SYNONYMS = ('annual recurring revenue', 'closing ARR')
      COMMENT = 'CAD month-end recurring contract value; use latest snapshot across months, never sum snapshots',
    monthly.net_billings AS SUM(NET_BILLINGS)
      WITH SYNONYMS = ('invoiced revenue net of credits')
      COMMENT = 'Core book invoice amount net of credit memos; acquired billing is not available',
    monthly.recurring_billings AS SUM(RECURRING_BILLINGS)
      COMMENT = 'Core recurring invoices, additive across months',
    monthly.usage_billings AS SUM(USAGE_BILLINGS)
      COMMENT = 'Core usage invoices, excluded from ARR',
    monthly.new_arr AS SUM(NEW_ARR)
      COMMENT = 'ARR movement from new customers, additive across months',
    monthly.churn_arr AS SUM(CHURN_ARR)
      COMMENT = 'Signed ARR movement from churn, negative amount',
    monthly.nrr NON ADDITIVE BY (monthly.reporting_month ASC)
      AS SUM(COHORT_ARR_NOW) / NULLIF(SUM(COHORT_ARR_12M_AGO), 0)
      WITH SYNONYMS = ('net revenue retention')
      COMMENT = 'Ratio, not percentage; latest comparable month, same cohort from 12 months earlier'
  )
  COMMENT = 'Synthetic finance metrics; all monetary values in CAD. ARR is not recognized revenue.';
