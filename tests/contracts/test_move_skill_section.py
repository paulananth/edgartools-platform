"""A section moved to a sibling file keeps every same-page link working; invented headings only."""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).parents[2] / "scripts/dev/move_skill_section.py"
spec = importlib.util.spec_from_file_location("move_skill_section", SCRIPT)
move = importlib.util.module_from_spec(spec)
spec.loader.exec_module(move)


def test_a_moved_link_to_a_heading_that_stays_points_at_skill_md(tmp_path):
    (tmp_path / "SKILL.md").write_text(
        "# Clinic\n\n## Admit a patient\n\nAdmit them.\n\n## Discharge\n\nSee [Admit a patient](#admit-a-patient) and"
        " [Follow-up visits](#follow-up-visits).\n\n### Follow-up visits\n\nBook one.\n")
    move.main(str(tmp_path), "DISCHARGE.md", "Discharge", "## Discharge=Read [DISCHARGE.md](DISCHARGE.md).")
    moved = (tmp_path / "DISCHARGE.md").read_text()
    assert "[Admit a patient](SKILL.md#admit-a-patient)" in moved
    assert "[Follow-up visits](#follow-up-visits)" in moved
