"""`skills/link.sh` links every skill, past a link made another way, and never replaces a path."""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def link(home: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", str(ROOT / "skills/link.sh"), "--home", str(home)], capture_output=True, text=True)


def test_a_link_straight_to_the_skill_does_not_stop_the_others(tmp_path):
    claude = tmp_path / ".claude/skills"
    claude.mkdir(parents=True)
    (claude / "access-audit").symlink_to(ROOT / "skills/access-audit")

    result = link(tmp_path)

    assert result.returncode == 0, result.stderr
    assert (claude / "model-gateway/SKILL.md").resolve() == ROOT / "skills/model-gateway/SKILL.md"


def test_a_path_that_is_not_the_skill_is_never_replaced(tmp_path):
    own = tmp_path / ".claude/skills/access-audit"
    own.mkdir(parents=True)

    result = link(tmp_path)

    assert result.returncode == 1
    assert "refusing to replace" in result.stderr
    assert own.is_dir() and not own.is_symlink()
