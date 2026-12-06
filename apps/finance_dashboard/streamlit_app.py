"""Read-only Snowflake warehouse-runtime dashboard. No generated SQL or AI calls."""
import calendar
from datetime import date
from decimal import Decimal

SQL = """SELECT MONTH_END, CLOSING_ARR, NRR, NET_BILLINGS,
                RECURRING_BILLINGS, USAGE_BILLINGS, NEW_ARR, ACQUIRED_ARR,
                EXPANSION_ARR, CONTRACTION_ARR, CHURN_ARR
         FROM SAAS_PORTFOLIO.SERVING.FINANCE_MONTHLY ORDER BY MONTH_END"""
FIELDS = ("CLOSING_ARR", "NRR", "NET_BILLINGS", "RECURRING_BILLINGS",
          "USAGE_BILLINGS", "NEW_ARR", "ACQUIRED_ARR", "EXPANSION_ARR",
          "CONTRACTION_ARR", "CHURN_ARR")

def month_end(year, month):
    return date(year, month, calendar.monthrange(year, month)[1])

def index_rows(rows):
    indexed = {}
    for row in rows:
        day = row["MONTH_END"]
        if type(day) is not date or day != month_end(day.year, day.month):
            raise ValueError("Invalid reporting month")
        if day in indexed:
            raise ValueError("Duplicate reporting month")
        indexed[day] = {key: None if row[key] is None else Decimal(str(row[key]))
                        for key in FIELDS}
        if any(v is not None and not v.is_finite() for v in indexed[day].values()):
            raise ValueError("Non-finite financial value")
    if not indexed:
        raise ValueError("No published reporting months")
    return dict(sorted(indexed.items()))

def select_month(indexed, day):
    if day not in indexed:
        raise ValueError("Reporting month unavailable")
    return indexed[day]

def yoy(indexed, day):
    current = select_month(indexed, day)["CLOSING_ARR"]
    prior = indexed.get(month_end(day.year - 1, day.month), {}).get("CLOSING_ARR")
    return None if current is None or prior is None or prior == 0 else (current - prior) / prior

def billings_total(indexed, start, end):
    select_month(indexed, start)
    select_month(indexed, end)
    if start > end:
        raise ValueError("Start month is after end month")
    y, m = start.year, start.month
    total = Decimal(0)
    while (y, m) <= (end.year, end.month):
        value = indexed.get(month_end(y, m), {}).get("NET_BILLINGS")
        if value is None:
            return None
        total += value
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return total

def money(value):
    return "N/A" if value is None else f"CAD ${value:,.2f}"

def pct(value):
    return "N/A" if value is None else f"{value:.2%}"

def main():
    import pandas as pd
    import streamlit as st
    from snowflake.snowpark.context import get_active_session

    st.set_page_config(page_title="SaaS Finance Intelligence", layout="wide")
    st.title("SaaS Finance Intelligence")
    st.caption("Synthetic portfolio data · Approved monthly release · CAD")
    rows = get_active_session().sql(SQL).collect()
    try:
        indexed = index_rows([row.as_dict() for row in rows])
    except (ValueError, KeyError, ArithmeticError) as exc:
        st.error(f"Published data validation failed: {exc}")
        st.stop()
    months = list(indexed)
    st.info(f"Available reporting months: {months[0]:%b %Y} to {months[-1]:%b %Y} "
            f"({len(months)} published months). Missing data is not zero.")
    selected = st.selectbox("Reporting month", months, index=len(months)-1,
                            format_func=lambda d: d.strftime("%B %Y"))
    row = select_month(indexed, selected)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Closing ARR", money(row["CLOSING_ARR"]))
    c2.metric("ARR YoY change", pct(yoy(indexed, selected)))
    c3.metric("NRR", pct(row["NRR"]))
    c4.metric("Monthly net billings", money(row["NET_BILLINGS"]))
    st.caption("ARR and NRR are month-end snapshots. Net billings are additive across months.")
    chart = pd.DataFrame([{"Month": pd.Timestamp(d),
                           "Closing ARR (CAD)": None if v["CLOSING_ARR"] is None else float(v["CLOSING_ARR"]),
                           "Net billings (CAD)": None if v["NET_BILLINGS"] is None else float(v["NET_BILLINGS"])}
                          for d, v in indexed.items()]).set_index("Month")
    left, right = st.columns(2)
    with left:
        st.subheader("Closing ARR trend")
        st.line_chart(chart[["Closing ARR (CAD)"]])
    with right:
        st.subheader("Monthly billings trend")
        st.bar_chart(chart[["Net billings (CAD)"]])
    st.subheader("ARR movements for selected month")
    st.dataframe(pd.DataFrame([{"Movement": key.replace("_ARR","").title(), "Amount": money(row[key])}
                               for key in ("NEW_ARR","ACQUIRED_ARR","EXPANSION_ARR","CONTRACTION_ARR","CHURN_ARR")]),
                 hide_index=True)
    st.subheader("Verified finance queries")
    question = st.radio("Choose a supported question",
                        ["Latest available closing ARR", "NRR for selected month",
                         "Total net billings for a reporting period"])
    if question == "Latest available closing ARR":
        st.metric(f"Closing ARR — {months[-1]:%B %Y}", money(indexed[months[-1]]["CLOSING_ARR"]))
    elif question == "NRR for selected month":
        st.metric(f"NRR — {selected:%B %Y}", pct(row["NRR"]))
    else:
        a, b = st.columns(2)
        start = a.selectbox("Start month", months, format_func=lambda d:d.strftime("%B %Y"))
        choices = [d for d in months if d >= start]
        end = b.selectbox("End month", choices, index=len(choices)-1,
                          format_func=lambda d:d.strftime("%B %Y"))
        total = billings_total(indexed, start, end)
        if total is None:
            st.warning("The selected period contains missing billings data; no total is reported.")
        else:
            st.metric("Total net billings", money(total))
    st.caption("Only published aggregate data is used. Individual subscriptions, customer IDs and recognized revenue are not available. These curated queries are deterministic, not LLM-generated.")

if __name__ == "__main__":
    main()
