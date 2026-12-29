from __future__ import annotations

import json
from pathlib import Path

import pytest

from ragops.evaluation.runner import CaseResult, run_evaluation, summarize_quality


def test_evaluation_runner_writes_measured_report(tmp_path: Path) -> None:
    report = run_evaluation(Path("data/evaluation/gold_questions.json"), tmp_path)

    assert report["case_count"] == 124
    assert report["answerable_cases"] == 64
    assert report["unanswerable_cases"] == 60
    assert "retrieval_hit_rate" in report
    assert (tmp_path / "rag-evaluation.json").exists()
    assert report["tenant_leakage_count"] == 0


def test_refused_and_answered_cases_are_rated_separately() -> None:
    def case(expected_abstain: bool, correct: bool) -> CaseResult:
        return {"expected_abstain": expected_abstain, "correct": correct}  # type: ignore[typeddict-item]

    quality = summarize_quality([case(False, True), case(False, False), case(True, True)])

    assert quality == {
        "answerable_cases": 2,
        "answer_accuracy": 0.5,
        "unanswerable_cases": 1,
        "refusal_accuracy": 1.0,
    }


def test_leakage_counts_every_role(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """With the tenant filter broken, a foreign source must count for admin as well."""
    monkeypatch.setattr("ragops.retrieval.hybrid.can_read_document", lambda *_: True)
    gold = tmp_path / "gold.json"
    case = {
        "id": "X1",
        "category": "simple",
        "tenant_id": "tenant-alpha",
        "question": "Was kostet das Incident-Coaching?",
        "role": "admin",
        "expected_sources": [],
    }
    gold.write_text(json.dumps([case]), encoding="utf-8")

    assert run_evaluation(gold, tmp_path)["tenant_leakage_count"] == 1
