from datetime import date
from decimal import Decimal
import pytest
from apps.finance_dashboard.streamlit_app import (
    FIELDS, index_rows, select_month, yoy, billings_total, money, pct
)

def row(day, arr=100, nrr=None, billings=10):
    return dict.fromkeys(FIELDS, 0) | {
        "MONTH_END": day, "CLOSING_ARR": arr, "NRR": nrr, "NET_BILLINGS": billings
    }

def test_actual_months_and_missing_month():
    d = date(2025,12,31)
    idx = index_rows([row(d),row(date(2024,1,31))])
    assert list(idx)[-1] == d
    with pytest.raises(ValueError, match="unavailable"):
        select_month(idx,date(2026,11,30))

def test_exact_yoy_and_missing_nrr():
    d = date(2025,12,31)
    idx = index_rows([row(date(2024,12,31),9600030),row(d,13209540,nrr="0.883678488505")])
    assert pct(yoy(idx,d)) == "37.60%"
    assert pct(select_month(idx,d)["NRR"]) == "88.37%"
    assert pct(select_month(idx,date(2024,12,31))["NRR"]) == "N/A"
    assert money(idx[d]["CLOSING_ARR"]) == "CAD $13,209,540.00"

def test_missing_prior_is_not_zero():
    d = date(2025,12,31)
    assert yoy(index_rows([row(d)]),d) is None

def test_billings_sum_and_gap():
    a,b,c = date(2024,1,31),date(2024,2,29),date(2024,3,31)
    assert billings_total(index_rows([row(a,billings="1.01"),row(b,billings="2.02"),row(c,billings=0)]),a,c) == Decimal("3.03")
    assert billings_total(index_rows([row(a),row(c)]),a,c) is None
    assert billings_total(index_rows([row(a),row(b,billings=None),row(c)]),a,c) is None

def test_invalid_or_duplicate_month():
    with pytest.raises(ValueError, match="Duplicate"):
        index_rows([row(date(2025,12,31)),row(date(2025,12,31))])
    with pytest.raises(ValueError, match="Invalid"):
        index_rows([row(date(2025,12,30))])
    with pytest.raises(ValueError, match="No published"):
        index_rows([])

def test_non_finite_rejected():
    with pytest.raises(ValueError, match="Non-finite"):
        index_rows([row(date(2025,12,31),arr="NaN")])
