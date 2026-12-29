"""Streamlit must not send usage statistics, with or without Docker."""

from __future__ import annotations

import os
import subprocess
import sys
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_usage_statistics_are_off_in_the_project_config() -> None:
    text = (REPO_ROOT / ".streamlit/config.toml").read_text(encoding="utf-8")
    assert tomllib.loads(text)["browser"]["gatherUsageStats"] is False


def test_streamlit_applies_the_project_config(tmp_path: Path) -> None:
    code = "from streamlit import config; print(config.get_option('browser.gatherUsageStats'))"
    # A personal config or environment variable must not hide a missing project setting.
    environment = {
        name: value for name, value in os.environ.items() if not name.startswith("STREAMLIT_")
    }
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code],
        cwd=REPO_ROOT,
        env={**environment, "HOME": str(tmp_path)},
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    assert result.stdout.strip() == "False"
