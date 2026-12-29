"""The README must not point visitors to files that do not exist."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CASE_STUDY = "docs/CASE_STUDY_SECURITY.md"
_LINK = re.compile(r"\]\(([^)\s]+)\)")
_EXTERNAL = re.compile(r"[a-z][a-z0-9+.-]*:|#")


def relative_links(text: str) -> list[str]:
    targets = [target for target in _LINK.findall(text) if not _EXTERNAL.match(target)]
    return [target.partition("#")[0] for target in targets]


def test_relative_links_in_the_readme_point_to_files() -> None:
    links = relative_links((REPO_ROOT / "README.md").read_text(encoding="utf-8"))

    assert links
    assert [link for link in links if not (REPO_ROOT / link).exists()] == []


def test_readme_links_the_case_study_in_all_three_places() -> None:
    text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    sections = dict(
        section.partition("\n")[::2] for section in re.split(r"^## ", text, flags=re.MULTILINE)
    )
    introduction = text.partition("\n## ")[0]

    for part in (introduction, sections["English summary"], sections["Mehr"]):
        assert CASE_STUDY in relative_links(part)
