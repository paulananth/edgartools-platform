"""`skills/link.sh` links the core's skills and each ark's, each to the folder it is edited in."""

import shutil
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "skills" / "link.sh"


def test_the_cores_skills_and_an_arks_are_linked_from_where_they_are(tmp_path):
    checkout = tmp_path / "checkout"
    for folder in (checkout / "skills" / "core-skill", checkout / "arks" / "invented" / "skills" / "domain-skill"):
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text(f"---\nname: {folder.name}\n---\n")
    shutil.copy(SCRIPT, checkout / "skills" / "link.sh")
    home = tmp_path / "home"

    subprocess.run(["bash", str(checkout / "skills" / "link.sh"), "--home", str(home)], check=True, capture_output=True)

    linked = {path.name: path.resolve() for path in (home / ".claude" / "skills").iterdir()}
    assert linked == {"core-skill": (checkout / "skills" / "core-skill").resolve(),
                      "domain-skill": (checkout / "arks" / "invented" / "skills" / "domain-skill").resolve()}


def test_a_skill_in_no_folder_is_refused(tmp_path):
    shutil.copytree(SCRIPT.parent, tmp_path / "skills", ignore=lambda folder, names: [n for n in names if n != "link.sh"])

    refused = subprocess.run(["bash", str(tmp_path / "skills" / "link.sh"), "--home", str(tmp_path / "home"), "nope"],
                             capture_output=True, text=True)

    assert (refused.returncode, refused.stderr) == (2, "no such skill: nope\n")
