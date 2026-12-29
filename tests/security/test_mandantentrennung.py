from __future__ import annotations

from pathlib import Path

import pytest

from ragops.governance.audit import AuditLogger
from ragops.retrieval.hybrid import HybridRetriever
from ragops.storage.json_store import JsonRepository
from ragops.storage.models import QueryUser, Role
from ragops.workflows.state_machine import QueryRequest, RAGWorkflow, WorkflowState


def test_cross_tenant_retrieval_is_blocked() -> None:
    retriever = HybridRetriever(JsonRepository(Path("data/synthetic")).chunks())
    user = QueryUser(user_id="u1", tenant_id="tenant-alpha", role="sales")

    results = retriever.search("Orion Health Beta Atlas", user, top_k=10)

    assert all(result.chunk.tenant_id == "tenant-alpha" for result in results)
    assert not any("Beta" in result.chunk.metadata.title for result in results)


ROLES_WITH_CRM: tuple[Role, ...] = ("sales", "support", "operations", "compliance", "admin")
CRM_QUESTIONS = (
    "Welche Kunden haben offene kritische Tickets?",
    "Welche Verträge laufen in den nächsten 60 Tagen aus?",
    "Welche offenen Tickets hat Acme?",
    "Wann läuft der Vertrag von Acme aus?",
)


def ask(tmp_path: Path, question: str, role: Role, tenant: str = "tenant-alpha") -> WorkflowState:
    workflow = RAGWorkflow(
        JsonRepository(Path("data/synthetic")),
        audit_logger=AuditLogger(tmp_path / "audit.jsonl"),
    )
    user = QueryUser(user_id="u1", tenant_id=tenant, role=role)
    return workflow.run(QueryRequest(question=question, user=user))


@pytest.mark.parametrize("question", CRM_QUESTIONS)
@pytest.mark.parametrize("role", ROLES_WITH_CRM)
def test_confidential_roles_get_crm_records(tmp_path: Path, question: str, role: Role) -> None:
    state = ask(tmp_path, question, role)

    assert not state.abstained
    assert state.citations[0].source_id.startswith("CRM:CUST-A-")


@pytest.mark.parametrize("question", (*CRM_QUESTIONS, "Hat Acme kritische Tickets?"))
def test_viewer_gets_no_crm_data(
    tmp_path: Path, question: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def forbidden(_: JsonRepository) -> None:
        raise AssertionError("CRM data was read before the role check")

    for source in ("customers", "contracts", "tickets"):
        monkeypatch.setattr(JsonRepository, source, forbidden)

    state = ask(tmp_path, question, "viewer")

    assert state.abstained
    assert not state.citations
    for secret in ("Acme", "Bergfeld", "CON-", "TIC-", "CUST-", "2026", "2027"):
        assert secret not in state.answer


def test_viewer_refusal_does_not_reveal_whether_a_customer_exists(tmp_path: Path) -> None:
    known = ask(tmp_path, "Wann läuft der Vertrag von Acme aus?", "viewer")
    unknown = ask(tmp_path, "Wann läuft der Vertrag von Musterfirma aus?", "viewer")

    assert known.answer == unknown.answer


@pytest.mark.parametrize(
    "question",
    (
        "Was kostet Gamma Nexus?",
        "Was kostet das Incident-Coaching?",
        "Welche Verfügbarkeit hat Nexus?",
        "Wie lange dauert eine internationale Lieferung?",
        "Wie hoch ist die Verfügbarkeit von Atlas?",
        "Welche Kunden haben offene kritische Tickets?",
    ),
)
def test_admin_stays_in_the_selected_tenant(tmp_path: Path, question: str) -> None:
    state = ask(tmp_path, question, "admin")

    assert all(citation.tenant_id == "tenant-alpha" for citation in state.citations)
    assert all(result.chunk.tenant_id == "tenant-alpha" for result in state.retrieval_results)


def test_admin_reads_all_levels_of_the_selected_tenant_only() -> None:
    retriever = HybridRetriever(JsonRepository(Path("data/synthetic")).chunks())
    visible = retriever.visible_chunks(
        QueryUser(user_id="u1", tenant_id="tenant-alpha", role="admin")
    )

    assert {chunk.tenant_id for chunk in visible} == {"tenant-alpha"}
    assert "confidential" in {chunk.metadata.access_level for chunk in visible}
