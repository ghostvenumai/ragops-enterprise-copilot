from __future__ import annotations

import json
from pathlib import Path

import pytest
from scripts import build_evidence_bundle as bundle
from scripts import verify

from ragops.config.settings import Settings


def test_runtime_output_stays_out_of_the_versioned_folder() -> None:
    assert Settings().evidence_dir == Path("runtime/evidence")
    assert verify.EVIDENCE_DIR == verify.REPO_ROOT / "runtime/evidence"
    assert bundle.EVIDENCE_DIR == verify.EVIDENCE_DIR


def test_only_a_passed_run_is_published(tmp_path: Path) -> None:
    source, target = tmp_path / "runtime", tmp_path / "published"
    source.mkdir()
    target.mkdir()
    (source / "verify-summary.json").write_text(json.dumps({"status": "failed"}))
    with pytest.raises(SystemExit):
        bundle.publish(source, target)
    assert list(target.iterdir()) == []


def test_published_reports_contain_no_local_paths(tmp_path: Path) -> None:
    source, target = tmp_path / "runtime", tmp_path / "published"
    source.mkdir()
    target.mkdir()
    (source / "verify-summary.json").write_text(json.dumps({"status": "passed"}))
    (source / "test-results.xml").write_text(
        f'<testsuite hostname="workstation" file="{bundle.REPO_ROOT}/tests/a.py"/>'
    )
    (source / "audit-events.jsonl").write_text("{}")

    assert bundle.publish(source, target) == ["test-results.xml", "verify-summary.json"]
    text = (target / "test-results.xml").read_text()
    assert text == '<testsuite hostname="local" file="./tests/a.py"/>'
