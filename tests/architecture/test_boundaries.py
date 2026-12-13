from __future__ import annotations

import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_ROOT = REPO_ROOT / "bezalel"


def _python_sources() -> list[Path]:
    return sorted(PACKAGE_ROOT.rglob("*.py"))


class BoundaryTests(unittest.TestCase):
    def test_httpx_only_lives_in_configured_provider_transport(self) -> None:
        offenders = [
            path
            for path in _python_sources()
            if "import httpx" in path.read_text(encoding="utf-8")
            and path != PACKAGE_ROOT / "workers" / "provider_transport.py"
        ]
        self.assertEqual(offenders, [])

    def test_package_files_carry_no_stage_in_their_names(self) -> None:
        offenders = [
            path
            for path in _python_sources()
            if path.name != "runtime.py" and ("legacy" in path.name or "runtime" in path.name)
        ]
        self.assertEqual(offenders, [])
