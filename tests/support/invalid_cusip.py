"""Filed identifiers with valid and invalid checksums for the adapter matrix."""

from edgar_warehouse.mdm import adapters
from edgar_warehouse.rules import files


SOURCE, CODE = "sec.nport.security", "sec.nport.security.v2"


GOOD, BAD = "037833100", "037833101"  # invented look-alikes: the second fails its check digit


PUBLICATION = {"publication_key": "invented", "revision": 1, "artifact_sha256": "a" * 64, "member": "invented",
               "record_locator": "1"}


def read(**row):
    base = {"key": row.get("cusip") or row.get("isin"), "name": "Example Corp", "title": "Common", "class": None,
            "classes": {"class_sample": []}, "key_class": "cusip", "cusip": None, "isin": None, "sedol": None,
            "loanx": None, "lei": None}
    return adapters.normalize({**base, **row}, source_code=CODE, contract=files.mdm_contract(SOURCE, CODE),
                              policy=files.policy(), publication=PUBLICATION)


def read_thirteenf(cusip):
    code = "sec.thirteenf.securities.v2"
    row = {"cusip": cusip, "name": {"name_sample": [{"issuer_name": "Example Corp"}]},
           "title": {"title_sample": [{"security_title": "COM"}]}, "class": None,
           "classes": {"class_sample": []}, "figi": None}
    return adapters.normalize(row, source_code=code, contract=files.mdm_contract("sec.thirteenf.securities", code), policy=files.policy(),
                              publication=PUBLICATION)
