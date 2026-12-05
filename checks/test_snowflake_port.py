from decimal import Decimal
from datetime import date
import pytest
from scripts.snowflake_load import read_feed, FEEDS
from scripts.snowflake_config import ROOT
from scripts.snowflake_parity import compare,equal

@pytest.mark.parametrize("name",FEEDS)
def test_fixture_shape(name):
    assert read_feed(ROOT/"data/raw",name)

def test_decimal_date_and_case_parity():
    assert compare("fct_arr_bridge",["month_end","closing_arr"],[(date(2025,12,31),13209540.0)],
        ["CLOSING_ARR","MONTH_END"],[(Decimal("13209540.00"),date(2025,12,31))])==1

@pytest.mark.parametrize("cloud",[
    [(date(2025,12,31),100.02)],
    [(date(2025,11,30),100.0)],
    [(date(2025,12,31),100.0),(date(2025,12,31),100.0)],
    []
])
def test_parity_rejects_differences(cloud):
    with pytest.raises(AssertionError):
        compare("fct_arr_bridge",["month_end","closing_arr"],[(date(2025,12,31),100.0)],
            ["month_end","closing_arr"],cloud)

def test_null_and_bool_not_numeric():
    assert not equal(None,0,"arr")
    assert not equal(True,1,"renewed")
    assert equal(Decimal("0.884000"),0.884001,"nrr")

def test_invalid_header(tmp_path):
    (tmp_path/"usage.csv").write_text("wrong,usage_month,credits\na,2025-01-01,1\n")
    with pytest.raises(ValueError):
        read_feed(tmp_path,"usage")
