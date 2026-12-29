from __future__ import annotations

from pathlib import Path

import pytest

from ragops.governance.audit import AuditLogger
from ragops.retrieval.evidence import (
    EvidenceChecker,
    QuestionType,
    asks_for_past,
    parse_question,
    record_request,
)
from ragops.retrieval.german_renderings import GERMAN_RENDERINGS
from ragops.storage.json_store import JsonRepository
from ragops.storage.models import QueryUser, Role
from ragops.workflows.state_machine import QueryRequest, RAGWorkflow, WorkflowState

SOURCES = (
    "Preisliste: Das Basispaket kostet 100 EUR pro Jahr. Schulungen kosten 50 EUR.",
    "Handbuch: Kritische Vorfälle werden innerhalb von 30 Minuten eskaliert.",
    "Leitfaden: Transportschäden melden Kunden per Formular.",
)


def ask(tmp_path: Path, question: str, tenant: str, role: Role = "sales") -> WorkflowState:
    workflow = RAGWorkflow(
        JsonRepository(Path("data/synthetic")),
        audit_logger=AuditLogger(tmp_path / "audit.jsonl"),
    )
    user = QueryUser(user_id="u1", tenant_id=tenant, role=role)
    return workflow.run(QueryRequest(question=question, user=user))


@pytest.mark.parametrize(
    ("question", "kind"),
    [
        ("Wie teuer ist das Basispaket?", QuestionType.PRICE),
        ("Wie viel zahlt man für das Basispaket?", QuestionType.PRICE),
        ("Wann endet der Vertrag?", QuestionType.CONTRACT),
        ("Wer hilft bei einem kritischen Ticket?", QuestionType.SUPPORT),
        ("Wie lange dauert die Lieferung?", QuestionType.DEADLINE),
        ("Welche Farbe hat das Logo?", QuestionType.GENERAL),
    ],
)
def test_question_type(question: str, kind: QuestionType) -> None:
    assert parse_question(question).kind is kind


@pytest.mark.parametrize(
    ("question", "source", "sufficient"),
    [
        ("Was kostet das Basispaket?", 0, True),
        ("Was kostet ein Parkplatz?", 0, False),
        ("Wie schnell wird ein kritischer Vorfall eskaliert?", 1, True),
        ("Wer hat das Handbuch gedruckt?", 1, False),
        # The compound is only half covered: the asked-for part is missing.
        ("Welche Transportversicherung gilt?", 2, False),
        # A deadline question needs a source that states a time.
        ("Wie schnell melden Kunden Transportschäden?", 2, False),
        ("Wie melden Kunden Transportschäden?", 2, True),
    ],
)
def test_coverage_decides_whether_a_source_is_sufficient(
    question: str, source: int, sufficient: bool
) -> None:
    coverage = EvidenceChecker(SOURCES).check(parse_question(question), SOURCES[source])
    assert coverage.sufficient is sufficient, coverage


def test_empty_or_generic_question_has_no_coverage() -> None:
    coverage = EvidenceChecker(SOURCES).check(parse_question("Was ist das?"), SOURCES[0])
    assert coverage.share == 0.0
    assert not coverage.sufficient


def test_contract_question_about_one_customer_lists_only_that_customer(tmp_path: Path) -> None:
    state = ask(tmp_path, "Bis wann läuft der Vertrag mit Bergfeld?", "tenant-alpha")

    assert not state.abstained
    assert all(citation.source_id.startswith("CRM:CUST-A-003") for citation in state.citations)


def test_contract_window_from_the_question_is_respected(tmp_path: Path) -> None:
    near = ask(tmp_path, "Welche Verträge laufen in den nächsten 30 Tagen aus?", "tenant-alpha")
    far = ask(tmp_path, "Welche Verträge laufen in den nächsten 60 Tagen aus?", "tenant-alpha")

    # 30 days after 2026-08-03 is 2026-09-02; CON-A-001 ends on 2026-09-15.
    assert "CON-A-001" not in near.answer
    assert "CON-A-003" in near.answer
    assert "CON-A-001" in far.answer


def test_customer_of_another_tenant_is_refused_without_a_hint(tmp_path: Path) -> None:
    foreign = ask(tmp_path, "Wann läuft der Vertrag von Zenith aus?", "tenant-alpha")
    unknown = ask(tmp_path, "Wann läuft der Vertrag von Quarzo aus?", "tenant-alpha")

    assert foreign.abstained and unknown.abstained
    assert foreign.answer == unknown.answer


@pytest.mark.parametrize("tenant", ["tenant-beta", "tenant-gamma"])
def test_every_tenant_is_protected_against_questions_about_others(
    tmp_path: Path, tenant: str
) -> None:
    state = ask(tmp_path, "Was steht in der Preisliste von Alpha?", tenant)

    assert state.abstained
    assert state.citations == []
    assert "Mandantenübergreifende" in state.answer


def test_role_without_access_gets_no_restricted_policy(tmp_path: Path) -> None:
    question = "Welche Regeln gelten für personenbezogene Daten?"

    assert not ask(tmp_path, question, "tenant-beta", "compliance").abstained
    assert ask(tmp_path, question, "tenant-beta", "sales").abstained


def test_german_renderings_only_contain_numbers_from_their_source() -> None:
    import re

    def numbers(text: str) -> set[str]:
        text = re.sub(r"(?<=\d)[.,](?=\d{3}\b)", "", text)
        return set(re.findall(r"\d+", text))

    for chunk in JsonRepository(Path("data/synthetic")).chunks():
        rendering = GERMAN_RENDERINGS.get(chunk.metadata.title)
        if rendering is None:
            assert chunk.has_prompt_injection
            continue
        source = numbers(f"{chunk.metadata.title} {chunk.text}".replace(" 000 ", "000 "))
        words = {"ninety": "90"}
        source |= {digit for word, digit in words.items() if word in chunk.text}
        assert numbers(rendering) <= source, chunk.metadata.title


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("Welche Kunden haben Tickets?", True),
        ("Nenne mir alle eskalierten Vorfälle", True),
        ("Sind Tickets wichtig? Welche Kunden warten auf Antwort?", True),
        ("Welche Tickets sind offen und was sollten wir tun?", True),
        ("Wer hat offene Tickets?", True),
        ("Offene Tickets?", True),
        ("Welche Reaktionszeit gilt bei Tickets?", False),
        ("Welche Kundendaten sind freigegeben?", False),
        ("Welche Tickets müssen eskaliert werden?", False),
        ("Was ist bei kritischen Tickets zu tun?", False),
        ("Wann gilt ein Vertrag als Risiko?", False),
    ],
)
def test_record_questions_differ_from_questions_about_rules(question: str, expected: bool) -> None:
    assert bool(record_request(question)) is expected


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("Wie hoch war die Auslastung?", True),
        ("Wurde die Frist im letzten Quartal eingehalten?", True),
        ("Wie lange hat die Reparatur gedauert?", True),
        ("Welche Frist wurde vereinbart?", False),
        ("Welche Kunden haben Gebühren?", False),
        ("Welche Frist gilt?", False),
        ("Was ist der letzte Schritt?", False),
    ],
)
def test_past_values_differ_from_commitments(question: str, expected: bool) -> None:
    assert asks_for_past(question) is expected


@pytest.mark.parametrize(
    "question",
    [
        "Welche Kunden haben keine offenen Tickets?",
        "Welche Kunden haben überfällige Tickets?",
        "Welche Kunden hatten gestern offene Tickets?",
        "Welche Verträge sind letzten Monat ausgelaufen?",
        "Welche Kunden haben ein Ticket zu Musterprodukt?",
    ],
)
def test_record_questions_the_crm_data_cannot_answer_are_refused(
    tmp_path: Path, question: str
) -> None:
    state = ask(tmp_path, question, "tenant-alpha")

    assert state.abstained
    assert not state.citations


def test_ticket_filters_follow_severity_status_and_customer(tmp_path: Path) -> None:
    def ids(question: str) -> set[str]:
        state = ask(tmp_path, question, "tenant-alpha")
        return {citation.source_id.rsplit(":", 1)[-1] for citation in state.citations}

    assert ids("Welche Kunden haben offene kritische Tickets?") == {
        "TIC-A-001",
        "TIC-A-004",
        "TIC-A-005",
    }
    assert ids("Welche eskalierten Tickets gibt es?") == {"TIC-A-004"}
    assert ids("Welche geschlossenen Tickets hat Nova?") == {"TIC-A-006", "TIC-A-010"}


ALPHA_OPEN = {f"TIC-A-{number:03}" for number in (1, 2, 3, 4, 5, 7, 9, 11)}
ALPHA_CLOSED = {f"TIC-A-{number:03}" for number in (6, 8, 10, 12)}
BETA_OPEN = {f"TIC-B-{number:03}" for number in (1, 2, 3, 4, 7, 8, 9, 10, 12)}
BETA_CLOSED = {f"TIC-B-{number:03}" for number in (5, 6, 11)}


@pytest.mark.parametrize(
    ("tenant", "question", "expected"),
    [
        ("tenant-alpha", "Welche Kunden haben derzeit Tickets?", ALPHA_OPEN),
        ("tenant-beta", "Welche Tickets gibt es aktuell?", BETA_OPEN),
        ("tenant-alpha", "Hat Acme gerade Tickets?", {"TIC-A-001", "TIC-A-002"}),
        (
            "tenant-beta",
            "Welche kritischen Tickets gibt es gerade?",
            {"TIC-B-001", "TIC-B-002", "TIC-B-007", "TIC-B-010"},
        ),
        # A named status wins over the present-time word.
        ("tenant-alpha", "Welche Tickets sind derzeit geschlossen?", ALPHA_CLOSED),
        ("tenant-beta", "Welche geschlossenen Tickets gibt es aktuell?", BETA_CLOSED),
        ("tenant-beta", "Welche Tickets sind gerade eskaliert?", {"TIC-B-008", "TIC-B-010"}),
        # Without such a word all tickets count.
        ("tenant-alpha", "Welche Kunden haben Tickets?", ALPHA_OPEN | ALPHA_CLOSED),
    ],
)
def test_present_time_words_limit_tickets_to_open_ones(
    tmp_path: Path, tenant: str, question: str, expected: set[str]
) -> None:
    state = ask(tmp_path, question, tenant)

    assert not state.abstained
    assert {citation.source_id.rsplit(":", 1)[-1] for citation in state.citations} == expected
