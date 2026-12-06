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

from snowflake.connector.errors import ProgrammingError
from scripts.snowflake_smoke import is_expected_raw_denial

RAW_DENIAL = ("SQL compilation error: Schema 'SAAS_PORTFOLIO.RAW' does not exist or not authorized. "
              "Your primary role SAAS_PORTFOLIO_READER must have USAGE or any other privilege granted on SCHEMA SAAS_PORTFOLIO.RAW.")

@pytest.mark.parametrize("errno,state,msg,expected", [
    (2003,"02000",RAW_DENIAL,True),
    (2003,"02000",RAW_DENIAL.replace("SAAS_PORTFOLIO.RAW","SAAS_PORTFOLIO.OTHER"),False),
    (2003,"02000",RAW_DENIAL.replace("SAAS_PORTFOLIO_READER","SAAS_PORTFOLIO_BUILDER"),False),
    (2003,"02000","Object does not exist",False),
    (1003,"42000","SQL syntax error",False),
    (2003,"42000",RAW_DENIAL,False),
    (2004,"02000",RAW_DENIAL,False),
])
def test_expected_raw_denial(errno,state,msg,expected):
    assert is_expected_raw_denial(ProgrammingError(msg=msg,errno=errno,sqlstate=state)) is expected
