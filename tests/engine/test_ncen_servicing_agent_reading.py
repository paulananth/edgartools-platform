"""A servicing agent's state and country are read the right way round, whichever way the file gives them. Invented values only."""

import io
import zipfile

import pytest

from bezalel.bookkeeping.clean.artifacts import Artifacts
from bezalel.rules import files
from tests.support import source_chain as chain

FOLDER = files.sources_root() / "sec.ncen.fund"
HEADER = "FUND_ID\tAGENT_NAME\tAGENT_LEI\tOTHER_IDENTIFYING_NUM_DESC\tSTATE\tCOUNTRY\tIS_AFFILIATED\tIS_SUBSHARE"


def agents(tmp_path, pairs):
    """The state and country of each row read from a member that gives each row's STATE and COUNTRY as `pairs`."""
    store, body = Artifacts(), io.BytesIO()
    lines = [HEADER] + [f"F{i}\tAgent {i}\t\t\t{s or ""}\t{c or ""}\tN\tN" for i, (s, c) in enumerate(pairs)]
    with zipfile.ZipFile(body, "w") as z:
        z.writestr("SHAREHOLDER_SERVICING_AGENT.tsv", "\n".join(lines) + "\n")
    raw = store.put_bytes((tmp_path / "ncen.zip").as_uri(), body.getvalue())
    contract = {"source": "sec.ncen.fund", **files.load(FOLDER / "ncen_fund_servicing_agent-csv.yaml")}
    context = store.put(tmp_path.as_uri(), {"version": 1, "input": raw, "values": {"period": "2026q1"}})
    reading = chain.read(store, tmp_path / "read", contract, [{"input": raw, "context": context}], 2)
    rows = [row for artifact in store.json(reading)["artifacts"] for part in artifact.get("partitions", [])
            for row in store.json(part["receipt"])["tables"]["ncen_fund_servicing_agent"]]
    rows += [row for artifact in store.json(reading)["artifacts"] for row in artifact.get("tables", {}).get("ncen_fund_servicing_agent", [])]
    return [(r["state"], r["country"]) for r in rows]


@pytest.mark.parametrize("given, read", [
    (("US-NY", "US"), ("US-NY", "US")),      # a right file
    ((None, "GB"), (None, "GB")),            # a right file, a foreign agent with no state
    ((None, "X1"), (None, "X1")),            # an EDGAR country code
    (("US", "US-NY"), ("US-NY", "US")),      # swapped
    (("DE", None), (None, "DE")),            # swapped, a foreign agent with no subdivision
])
def test_state_and_country_are_read_the_right_way_round(tmp_path, given, read):
    assert agents(tmp_path, [given]) == [read]
