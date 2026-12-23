"""A step of many deliveries shows how far through all of them it is; the bundles of the delivery it is at start again with each one."""
import load_jobs
import pytest

BUNDLES = "Bundle 1/2: 512 of 512 documents to load\n  run a complete in 0.3 min\n"


@pytest.mark.parametrize("text, percent", [
    ("Input 3/4: daily-20260327\n" + BUNDLES, 62.5),  # two whole deliveries and half of the third
    ("Input 1/4: daily-20260325\nDone: 9 documents loaded, 0 already loaded before\n", 25.0),
    ("Input 4/4: daily-20260330\n" + BUNDLES + "Done: 600 documents loaded, 0 already loaded before\n", 100.0),
    ("Input 1/4: daily-20260325\nDone: 9 documents loaded, 0 already loaded before\nInput 2/4: daily-20260326\n", 25.0),
    (BUNDLES, 50.0),  # one delivery
    ("Input 4/4: daily-20260330\n  run b complete in 0.2 min\nBundle 1/1: all 512 documents already loaded\n", 100.0),  # a restart ended its open run first
    ("reading\n", None),
])
def test_the_share_done_counts_every_delivery(text, percent):
    assert load_jobs.percent_done(text) == percent
