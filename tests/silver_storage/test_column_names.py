"""A silver column is named for its meaning, never for its position; invented data only."""
import pytest

from bezalel.control_contract import Blocked
from bezalel.silver_writer import spec as silver_spec
from tests.support.silver_spec import a_spec


def column(name):
    return {"name": name, "type": "BIGINT", "nullable": True, "definition": "A number.", "source": "x", "sensitivity": "none"}


def with_column(name):
    base = a_spec()
    return {**base, "columns": [*base["columns"], column(name)]}


@pytest.mark.parametrize("name", ["value1", "value1_negative", "year2", "column_7", "cell3", "sales_flow_mon1", "amount_2"])
def test_a_column_named_by_its_position_is_refused(name):
    with pytest.raises(Blocked, match="named by its position"):
        silver_spec.check(with_column(name))


@pytest.mark.parametrize("name", ["address1", "section_3c1_exclusion", "rule_10f_3", "sales_flow_first_month", "period_year"])
def test_a_name_with_a_digit_that_carries_meaning_is_kept(name):
    silver_spec.check(with_column(name))
