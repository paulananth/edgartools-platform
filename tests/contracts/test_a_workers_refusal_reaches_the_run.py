"""A step's units run in processes of their own: what one refuses must reach the run in its own words."""
import pickle

import pytest

from bezalel.rules.source_engine import SourceRejected
from bezalel.workers import source_read
from bezalel.workers.provider_transport import Unanswered


def test_a_refused_document_crosses_processes_whole():
    crossed = pickle.loads(pickle.dumps(SourceRejected("root", "expected ward")))
    assert (crossed.code, crossed.detail, str(crossed)) == ("root", "expected ward", "root: expected ward")


@pytest.mark.parametrize("status", [503, None])
def test_a_provider_that_gave_no_answer_crosses_processes_whole(status):
    crossed = pickle.loads(pickle.dumps(Unanswered("no whole answer", status)))
    assert (str(crossed), crossed.status) == ("no whole answer", status)


def test_a_refusal_names_its_document():
    def refuses():
        raise SourceRejected("root", "expected ward")

    with pytest.raises(SourceRejected) as refused:
        source_read.named({"uri": "file:///captures/day/ward.xml"}, refuses)
    assert refused.value.code == "root"
    assert "expected ward" in refused.value.detail and "day/ward.xml" in refused.value.detail
