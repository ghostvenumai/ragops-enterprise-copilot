"""Package, API and changelog must name the same version."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from ragops import __version__
from ragops.api.app import create_app
from ragops.config.settings import Settings

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_version_is_the_same_everywhere(tmp_path: Path) -> None:
    project = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    released = re.findall(r"^## (\d+\.\d+\.\d+)", changelog, flags=re.MULTILINE)

    assert project["version"] == __version__ == released[0]
    app = create_app(Settings(data_dir=REPO_ROOT / "data/synthetic", evidence_dir=tmp_path))
    assert app.version == __version__
