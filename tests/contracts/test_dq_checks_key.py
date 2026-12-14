"""DQ checks are listed under one key, `dq_checks`, in a silver spec and in a quality block; invented data only."""
import pytest

from bezalel.control_contract import Blocked
from bezalel.mdm.quality import QualityError, check_quality
from bezalel.silver_writer import spec as silver_spec
from tests.support.silver_spec import a_spec

SILVER_CHECK = {"id": "allowed", "check": "in_set", "column": "member_id", "values": ["invented-a"], "on_fail": "flag",
                "why": "Invented quality policy"}
MDM_CHECK = {"id": "name_present", "test": "present@1", "value": "fields.name", "on_fail": "flag"}


def test_a_silver_spec_lists_its_dq_checks_under_dq_checks_only():
    silver_spec.check(a_spec(table="invented_visit", dq_checks=[SILVER_CHECK]))
    with pytest.raises(Blocked, match="A silver table spec holds"):
        silver_spec.check(a_spec(table="invented_visit", checks=[SILVER_CHECK]))


def test_a_quality_block_lists_its_dq_checks_under_dq_checks_only():
    check_quality({"version": "invented-quality-v1", "dq_checks": [MDM_CHECK]})
    with pytest.raises(QualityError, match="dq_checks"):
        check_quality({"version": "invented-quality-v1", "checks": [MDM_CHECK]})
