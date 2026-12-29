from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from scripts import verify


def _write(path: Path, **overrides: str) -> Path:
    entry = {"id": "CVE-1", "reason": "not reachable", "expires": "2027-01-31", **overrides}
    path.write_text(json.dumps([entry]), encoding="utf-8")
    return path


def test_exception_is_active_until_its_expiry_date(tmp_path: Path) -> None:
    path = _write(tmp_path / "exceptions.json")
    assert verify.load_audit_exceptions(path, date(2027, 1, 31)) == (["CVE-1"], [])


def test_expired_or_unjustified_exceptions_are_not_ignored(tmp_path: Path) -> None:
    expired = _write(tmp_path / "expired.json")
    active, problems = verify.load_audit_exceptions(expired, date(2027, 2, 1))
    assert active == []
    assert problems == ["CVE-1: expired on 2027-01-31"]

    unjustified = _write(tmp_path / "unjustified.json", reason="")
    active, problems = verify.load_audit_exceptions(unjustified, date(2026, 12, 28))
    assert active == []
    assert problems


def test_constraints_cover_every_installed_project_dependency() -> None:
    result = verify.check_constraints_complete()
    assert result["problems"] == []
