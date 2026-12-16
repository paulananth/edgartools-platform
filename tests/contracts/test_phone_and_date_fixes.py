"""A phone is written in E.164 and a creation date is held to its registration date; invented values."""
import pytest

from bezalel.mdm import quality
from bezalel.rules import files

CODES = "itu-e164-calling-codes"
PHONE = {"version": "t-v1", "fixes": [{"id": "phone_to_e164", "fix": "phone_international@1",
                                       "args": {"field": "fields.phone", "country": "fields.address.country", "table": CODES,
                                                "sha256": files.reference_pin(CODES)["sha256"]}}]}
DATES = {"version": "t-v1", "fixes": [{"id": "creation_not_after_registration", "fix": "cap_date_at@1",
                                       "args": {"field": "fields.created", "limit": "fields.registered"}}]}


def phone(value, country="US"):
    record = {"phone": value, "address": {"country": country}}
    return quality.apply(PHONE, record, {}), record["phone"]


@pytest.mark.parametrize("filed,written", [
    ("212-555-0100", "+12125550100"), ("(212) 555-0100", "+12125550100"), ("212.555.0100", "+12125550100"),
    ("2125550100", "+12125550100"), ("12125550100", "+12125550100"), ("+44 20 7946 0000", "+442079460000"),
    ("0044 20 7946 0000", "+442079460000"),
])
def test_a_phone_is_written_in_international_format(filed, written):
    result, value = phone(filed)

    assert value == written
    assert result["fixes"]["phone_to_e164"]["original"] == filed  # the filed value stays on the record


@pytest.mark.parametrize("filed,country,written", [
    ("852 2345 6789", "HK", "+85223456789"),  # the country's own calling code without the plus
    ("44 20 7946 0000", "GB", "+442079460000"),
    ("345-555-0100", "KY", "+13455550100"),  # a country of the North American numbering plan other than US and CA
    ("7 495 123 4567", "RU", "+74951234567"),  # a calling code two countries share
])
def test_a_number_that_carries_its_countrys_calling_code_is_written_with_the_plus(filed, country, written):
    result, value = phone(filed, country)

    assert value == written
    assert result["fixes"]["phone_to_e164"]["original"] == filed


@pytest.mark.parametrize("filed,country", [
    ("020 7946 0000", "GB"),  # a national number with a trunk prefix: its calling code is not in the number
    ("20 7946 0000", "XX"),  # a country the code set does not hold
    ("852 2345 6789", "GB"),  # another country's calling code is no evidence
    ("212-555-0100 ext 5", "US"),  # an extension
    ("12345", "US"), ("+0123456789", "US"), (None, "US"), ("+12125550100", "US"),  # too short, a leading zero, empty, already written
])
def test_a_phone_that_cannot_be_written_so_is_left_as_filed(filed, country):
    result, value = phone(filed, country)

    assert value == filed
    assert "fixes" not in result


def dates(created, registered):
    record = {"created": created, "registered": registered}
    return quality.apply(DATES, record, {}), record["created"]


def test_a_creation_date_after_the_registration_date_takes_the_registration_date():
    result, value = dates("2020-05-02T00:00:00Z", "2019-01-10T08:30:00+00:00")

    assert value == "2019-01-10T08:30:00+00:00"
    assert result["fixes"]["creation_not_after_registration"]["original"] == "2020-05-02T00:00:00Z"


@pytest.mark.parametrize("created,registered", [
    ("2019-01-10T23:00:00Z", "2019-01-10T08:30:00+00:00"),  # the same day
    ("2018-01-10", "2019-01-10"), (None, "2019-01-10"), ("2019-01-10", None), ("not a date", "2019-01-10"),
])
def test_a_date_that_is_not_later_is_left_alone(created, registered):
    result, value = dates(created, registered)

    assert value == created
    assert "fixes" not in result


def test_both_blocks_are_accepted():
    quality.check_quality(PHONE)
    quality.check_quality(DATES)


def test_a_wrong_pin_hash_refuses_the_fix():
    block = {"version": "t-v1", "fixes": [{"id": "phone_to_e164", "fix": "phone_international@1", "args": {
        "field": "fields.phone", "country": "fields.address.country", "table": CODES, "sha256": "0" * 64}}]}

    with pytest.raises(quality.QualityError):
        quality.apply(block, {"phone": "852 2345 6789", "address": {"country": "HK"}}, {})


@pytest.mark.parametrize("filed", ["852 2345 6789 0123 4567", "852 234"])  # 19 digits; 6 digits after the code is too short
def test_a_number_longer_than_15_digits_or_too_short_is_left_as_filed(filed):
    result, value = phone(filed, "HK")

    assert value == filed
    assert "fixes" not in result
