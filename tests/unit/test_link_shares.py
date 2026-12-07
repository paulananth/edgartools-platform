"""`link_shares.py` prints each link's measured share beside its declared one and flags a link below it."""
import importlib.util
from decimal import Decimal
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "skills" / "data-onboarding" / "scripts" / "link_shares.py"
spec = importlib.util.spec_from_file_location("link_shares", SCRIPT)
link_shares = importlib.util.module_from_spec(spec)
spec.loader.exec_module(link_shares)


def test_each_link_gets_its_measured_share_and_only_a_link_below_its_declared_share_is_flagged():
    counts = {"q1": (200, 198), "q2": (50, 5), "q3": (0, 0), "q4": (100, 7)}
    measures = {"a_x_resolves": (Decimal("0.99"), "q1"), "b_y_resolves": (Decimal("0.25"), "q2"),
                "c_z_resolves": (Decimal("1.0"), "q3"), "d_w_resolves": (Decimal("0.07"), "q4")}
    rows = link_shares.measure(measures, counts.__getitem__)
    assert [(r["link"], r["filled"], r["resolved"], r["measured"]) for r in rows] == [
        ("a_x", 200, 198, Decimal("0.99")), ("b_y", 50, 5, Decimal("0.1")), ("c_z", 0, 0, Decimal(1)), ("d_w", 100, 7, Decimal("0.07"))]
    text = link_shares.render(rows)
    assert [line.endswith("BELOW") for line in text.splitlines()[1:]] == [False, True, False, False]  # 7 of 100 meets 0.07 exactly
