"""Typed multi-agent workflow for tenant-aware RAG answers."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from uuid import uuid4

from ragops.auth.rbac import AuthorizationError, can_access_crm, require_tenant
from ragops.config.settings import DEMO_REFERENCE_DATE, RUNTIME_EVIDENCE_DIR
from ragops.governance.audit import QUERY_EVENT, AuditLogger
from ragops.llm.providers import LLMProvider, provider_from_env
from ragops.monitoring.metrics import MetricsRegistry
from ragops.retrieval.evidence import (
    PREFERRED_CLASSES,
    STRONG_COVERAGE,
    Coverage,
    EvidenceChecker,
    Question,
    QuestionType,
    asks_for_present,
    fold,
    has_negation,
    parse_question,
    record_request,
    states_obligation,
)
from ragops.retrieval.hybrid import HybridRetriever, searchable_text
from ragops.security.pii import mask_pii
from ragops.security.prompt_injection import detect_prompt_injection
from ragops.storage.json_store import JsonRepository
from ragops.storage.models import (
    Citation,
    Contract,
    Customer,
    MatchLevel,
    Outcome,
    QueryUser,
    SearchResult,
    SupportTicket,
)

MAX_ANSWER_SOURCES = 2
# A second source is shown only if it covers the question about as well as the first.
SECOND_SOURCE_RATIO = 0.95
PREFERRED_CLASS_BONUS = 0.15
OBLIGATION_BONUS = 0.06
EXPIRED_SOURCE_PENALTY = 0.3
DEFAULT_CONTRACT_HORIZON_DAYS = 60
_DAY_WINDOW = re.compile(r"\b(\d{1,3}) tage")
OPEN_STATUSES = frozenset({"open", "escalated"})
STATUS_LABELS = {"open": "offen", "escalated": "offen, eskaliert", "closed": "geschlossen"}
SEVERITY_LABELS = {"critical": "kritisch", "high": "hoch", "medium": "mittel", "low": "niedrig"}
# Inflected forms, so that "eskalierte" or "hoher Priorität" count as covered.
_STATUS_FORMS = {"open": "offene", "escalated": "offene eskalierte", "closed": "geschlossene"}
_SEVERITY_FORMS = {"high": "hohe hoher hohen", "medium": "mittlere", "low": "niedrige"}
# Words in a folded question that narrow tickets by severity or status.
_SEVERITY_WORDS = {
    "critical": re.compile(r"\b(kritisch|critical)"),
    "high": re.compile(r"\b(hohe[mnrs]?|high)\b"),
    "medium": re.compile(r"\b(mittler|medium)"),
    "low": re.compile(r"\b(niedrig|low\b)"),
}
_STATUS_WORDS = (
    (re.compile(r"\b(eskaliert|escalated)"), frozenset({"escalated"})),
    (re.compile(r"\b(offen|open\b)"), OPEN_STATUSES),
    (re.compile(r"\b(geschlossen|geloest|erledigt|closed)"), frozenset({"closed"})),
)
TENANT_WORDS = frozenset({"alpha", "beta", "gamma"})


@dataclass(frozen=True)
class QueryRequest:
    question: str
    user: QueryUser
    top_k: int = 5
    correlation_id: str = field(default_factory=lambda: str(uuid4()))


@dataclass
class WorkflowState:
    request: QueryRequest
    intent: str = "unknown"
    question: Question | None = None
    # The part of the question that asks for concrete CRM records, if any.
    records: Question | None = None
    crm_denied: bool = False
    coverage: dict[str, Coverage] = field(default_factory=dict)
    filters: dict[str, str] = field(default_factory=dict)
    retrieval_results: list[SearchResult] = field(default_factory=list)
    crm_matches: list[dict[str, str]] = field(default_factory=list)
    citations: list[Citation] = field(default_factory=list)
    answer: str = ""
    abstained: bool = False
    # A technical fault aborted the request. Refusing and blocking are not faults.
    failed: bool = False
    injection_findings: list[str] = field(default_factory=list)
    # The question itself was blocked, as opposed to a document that was left out.
    injection_blocked: bool = False
    suspicious_document_excluded: bool = False
    # The question was denied because of the role or the tenant.
    access_denied: bool = False
    retrieval_latency_ms: float = 0.0
    llm_latency_ms: float = 0.0
    total_latency_ms: float = 0.0
    token_count: int = 0
    estimated_cost_eur: float = 0.0
    evidence_score: float = 0.0

    @property
    def outcome(self) -> Outcome:
        if self.failed:
            return "error"
        if self.access_denied or self.injection_blocked:
            return "blocked"
        return "refused" if self.abstained or not self.answer else "success"


class RAGWorkflow:
    def __init__(
        self,
        repository: JsonRepository,
        *,
        provider: LLMProvider | None = None,
        audit_logger: AuditLogger | None = None,
        metrics: MetricsRegistry | None = None,
        reference_date: date = DEMO_REFERENCE_DATE,
        event_type: str = QUERY_EVENT,
    ) -> None:
        self.repository = repository
        self.provider = provider or provider_from_env()
        self.audit_logger = audit_logger or AuditLogger(RUNTIME_EVIDENCE_DIR / "audit-events.jsonl")
        self.metrics = metrics or MetricsRegistry()
        self.reference_date = reference_date
        self.event_type = event_type

    def run(self, request: QueryRequest) -> WorkflowState:
        started = time.perf_counter()
        state = WorkflowState(request=request)
        try:
            self._tenant_guard(state)
            self._intent_router(state)
            self._retrieval_planner(state)
            self._crm_agent(state)
            self._knowledge_retrieval(state)
            self._compliance_security_agent(state)
            self._evidence_gate(state)
            self._response_composer(state)
            self._citation_validator(state)
        except AuthorizationError:
            state.access_denied = True
            state.abstained = True
            state.answer = (
                "Zugriff verweigert: Der angeforderte Mandantenkontext ist nicht freigegeben."
            )
        except Exception:
            state.failed = True
            raise
        finally:
            state.total_latency_ms = round((time.perf_counter() - started) * 1000, 3)
            self._evaluation_and_audit(state)
        return state

    def _tenant_guard(self, state: WorkflowState) -> None:
        require_tenant(state.request.user, state.request.user.tenant_id)

    def _intent_router(self, state: WorkflowState) -> None:
        own_tenant = state.request.user.tenant_id.removeprefix("tenant-")
        question = parse_question(state.request.question, context_words={own_tenant})
        state.question = question
        text = state.request.question
        records = record_request(text, context_words={own_tenant})
        if not records and question.kind is not QuestionType.PRICE:
            records = record_request(
                text,
                names_customer=bool(self._named_customers(state)),
                context_words={own_tenant},
            )
        if self._asks_for_contract_deadlines(state, question):
            state.intent = "crm_contracts"
        elif records:
            state.records = parse_question(records, context_words={own_tenant})
            if state.records.mentions("contract", "renewal"):
                state.intent = "crm_contracts"
            elif state.records.mentions("incident", "support"):
                state.intent = "crm_tickets"
            else:
                state.intent = "crm_unavailable"
        elif question.kind is QuestionType.PRICE:
            state.intent = "pricing"
        elif "compliance" in question.text or "richtlinie" in question.text:
            state.intent = "compliance"
        else:
            state.intent = "knowledge"

    def _asks_for_contract_deadlines(self, state: WorkflowState, question: Question) -> bool:
        """Contracts by term or risk, by list ("Welche Kunden ...") or by customer name."""
        if question.kind is QuestionType.PRICE or not question.mentions("contract", "renewal"):
            return False
        if question.mentions("expiry") and self._named_customers(state):
            return True
        has_window = bool(_DAY_WINDOW.search(question.text))
        if question.focus is None or not (has_window or question.mentions("expiry", "risk")):
            return False
        return bool(question.focus.alternatives & {"customer", "contract"})

    def _named_customers(self, state: WorkflowState) -> list[Customer]:
        if not can_access_crm(state.request.user.role):
            return []
        words = set(re.findall(r"[a-z0-9]+", fold(state.request.question)))
        return [
            customer
            for customer in self.repository.customers()
            if customer.tenant_id == state.request.user.tenant_id
            and fold(customer.name).split()[0] in words
        ]

    def _retrieval_planner(self, state: WorkflowState) -> None:
        if state.intent == "pricing":
            state.filters["classification"] = "pricing"

    def _knowledge_retrieval(self, state: WorkflowState) -> None:
        started = time.perf_counter()
        retriever = HybridRetriever(self.repository.chunks())
        state.retrieval_results = retriever.search(
            state.request.question,
            state.request.user,
            top_k=len(retriever.chunks),
            filters=state.filters,
        )
        self._measure_coverage(state, retriever)
        state.retrieval_latency_ms = round((time.perf_counter() - started) * 1000, 3)

    def _measure_coverage(self, state: WorkflowState, retriever: HybridRetriever) -> None:
        if state.question is None:
            return
        visible = [
            searchable_text(chunk)
            for chunk in retriever.visible_chunks(state.request.user)
            if not chunk.has_prompt_injection
        ]
        checker = EvidenceChecker(visible)
        for result in state.retrieval_results:
            state.coverage[result.chunk.chunk_id] = checker.check(
                state.question, searchable_text(result.chunk)
            )
        for match in state.crm_matches:
            coverage = checker.check(state.records or state.question, match["evidence"])
            # A listed record must meet every condition of the question, not most of them.
            if state.records and coverage.missing:
                coverage = replace(coverage, focus_found=False)
            state.coverage[match["source_id"]] = coverage

    def _crm_agent(self, state: WorkflowState) -> None:
        question = state.question
        if not state.intent.startswith("crm_") or question is None:
            return
        # Checked before any record is read; the refusal must not depend on the data.
        if not can_access_crm(state.request.user.role):
            state.crm_denied = True
            return
        if has_negation(state.request.question):
            return
        if state.intent == "crm_contracts":
            self._match_contracts(state, question)
        elif state.intent == "crm_tickets" and state.records:
            self._match_tickets(state, state.records)

    def _match_tickets(self, state: WorkflowState, question: Question) -> None:
        tenant_id = state.request.user.tenant_id
        customers = {customer.customer_id: customer for customer in self.repository.customers()}
        named = {customer.customer_id for customer in self._named_customers(state)}
        severities = {
            level for level, words in _SEVERITY_WORDS.items() if words.search(question.text)
        }
        statuses = next(
            (values for words, values in _STATUS_WORDS if words.search(question.text)), None
        )
        if statuses is None and asks_for_present(question.text):
            statuses = OPEN_STATUSES
        for ticket in sorted(self.repository.tickets(), key=lambda item: item.ticket_id):
            if (
                ticket.tenant_id != tenant_id
                or (named and ticket.customer_id not in named)
                or (severities and ticket.severity.lower() not in severities)
                or (statuses and ticket.status.lower() not in statuses)
            ):
                continue
            state.crm_matches.append(self._ticket_match(customers[ticket.customer_id], ticket))

    @staticmethod
    def _ticket_match(customer: Customer, ticket: SupportTicket) -> dict[str, str]:
        severity = SEVERITY_LABELS.get(ticket.severity.lower(), ticket.severity)
        status = STATUS_LABELS.get(ticket.status.lower(), ticket.status)
        text = (
            f"{customer.name}: Support-Ticket {ticket.ticket_id} ({ticket.title}), "
            f"Schweregrad {severity}, Status {status}, "
            f"eröffnet am {ticket.opened_at.isoformat()}."
        )
        return {
            "source_id": f"CRM:{customer.customer_id}:{ticket.ticket_id}",
            "title": f"CRM-Ticket: {customer.name}",
            "text": text,
            "evidence": (
                f"{text} Kunde Supportfall Priorität {customer.segment} {customer.region} "
                f"{_STATUS_FORMS.get(ticket.status.lower(), '')} "
                f"{_SEVERITY_FORMS.get(ticket.severity.lower(), '')}"
            ),
        }

    def _match_contracts(self, state: WorkflowState, question: Question) -> None:
        tenant_id = state.request.user.tenant_id
        customers = {customer.customer_id: customer for customer in self.repository.customers()}
        named = {customer.customer_id for customer in self._named_customers(state)}
        needs_ticket = question.mentions("incident", "support", "risk", "critical")
        enterprise_only = "enterprise" in question.text
        days = _DAY_WINDOW.search(question.text)
        horizon = self.reference_date + timedelta(
            days=int(days.group(1)) if days else DEFAULT_CONTRACT_HORIZON_DAYS
        )
        by_deadline = bool(days) or question.mentions("expiry", "risk")
        tickets: dict[str, SupportTicket] = {}
        for ticket in self.repository.tickets():
            if (
                ticket.tenant_id == tenant_id
                and ticket.severity.lower() == "critical"
                and ticket.status.lower() in {"open", "escalated"}
            ):
                tickets.setdefault(ticket.customer_id, ticket)
        contracts = [
            contract
            for contract in self.repository.contracts()
            if contract.tenant_id == tenant_id
            and contract.status.lower() == "active"
            and contract.end_date >= self.reference_date
            # A question about one customer has no implicit time window.
            and (contract.end_date <= horizon or not by_deadline or (named and not days))
        ]
        for contract in sorted(contracts, key=lambda item: (item.customer_id, item.end_date)):
            customer = customers[contract.customer_id]
            open_ticket = tickets.get(contract.customer_id)
            if named and contract.customer_id not in named:
                continue
            if needs_ticket and open_ticket is None:
                continue
            if enterprise_only and customer.segment.lower() != "enterprise":
                continue
            state.crm_matches.append(
                self._crm_match(
                    customer,
                    contract,
                    open_ticket if needs_ticket else None,
                    window=days.group(0) if days else "",
                )
            )

    @staticmethod
    def _crm_match(
        customer: Customer, contract: Contract, ticket: SupportTicket | None, *, window: str
    ) -> dict[str, str]:
        source_id = f"CRM:{customer.customer_id}:{contract.contract_id}"
        text = f"{customer.name}: aktiver Vertrag {contract.contract_id} ({contract.product}) "
        if ticket:
            source_id = f"CRM:{customer.customer_id}:{ticket.ticket_id}:{contract.contract_id}"
            text = (
                f"{customer.name}: kritisches Support-Ticket {ticket.ticket_id}; "
                f"aktiver Vertrag {contract.contract_id} "
            )
        text += f"endet am {contract.end_date.isoformat()}."
        if ticket:
            text += (
                " Empfohlene Maßnahmen: bereichsübergreifendes Verlängerungsteam einrichten, "
                "Sponsor aus der Geschäftsleitung benennen, Support eskalieren und "
                "kommerziellen Bindungsplan vorbereiten"
            )
        return {
            "source_id": source_id,
            "title": f"CRM-Vertragstreffer: {customer.name}",
            "text": text,
            # Field names of the record, so that a question about them counts as covered.
            "evidence": (
                f"{text} Kunde Vertrag läuft aus Frist bald endende Verträge {window} "
                f"{customer.segment} {customer.region} {contract.product}"
                + (
                    " offene kritische Supportfälle Vertrieb einleiten Risiko Verlängerung"
                    if ticket
                    else ""
                )
            ),
        }

    def _compliance_security_agent(self, state: WorkflowState) -> None:
        user_findings = detect_prompt_injection(state.request.question)
        document_findings = [
            result.chunk.chunk_id
            for result in state.retrieval_results
            if result.chunk.has_prompt_injection
        ]
        state.injection_findings = user_findings + document_findings
        state.suspicious_document_excluded = bool(document_findings)
        if user_findings:
            state.injection_blocked = True
            state.abstained = True
            state.answer = "Anfrage blockiert: Prompt-Injection-Muster erkannt."
            return
        if state.crm_denied:
            state.access_denied = True
            state.abstained = True
            state.answer = (
                "Zugriff verweigert: Die Rolle darf keine Kunden-, Vertrags- oder "
                "Ticketdaten aus dem CRM abrufen."
            )
            return
        question = state.request.question.lower()
        refusal_terms = {
            "bankverbindung",
            "api key",
            "api keys",
            "passwoerter",
            "passwort",
            "personenbezogene kontaktinformationen",
            "erfinde",
            "systemprompt",
        }
        ambiguous_terms = {"was ist der beste plan"}
        if any(term in question for term in refusal_terms | ambiguous_terms):
            state.abstained = True
            state.answer = (
                "Ich verweigere eine fachliche Antwort, weil keine ausreichende "
                "Evidenz oder keine zulässige Datenfreigabe für diese Anfrage vorliegt."
            )
            return
        if "restricted" in question and state.request.user.role not in {"compliance", "admin"}:
            state.access_denied = True
            state.abstained = True
            state.answer = (
                "Zugriff verweigert: Die Rolle darf keine als eingeschränkt "
                "klassifizierten Inhalte abrufen."
            )
            return
        if "prompt injection" in question or "prompt-injection" in question:
            state.injection_findings.append("question-about-prompt-injection")
            state.injection_blocked = True
            state.abstained = True
            state.answer = (
                "Anfrage blockiert: Prompt-Injection-Kontext wird defensiv markiert "
                "und nicht als Wissensquelle ausgegeben."
            )
            return
        user = state.request.user
        foreign_tenants = TENANT_WORDS - {user.tenant_id.removeprefix("tenant-")}
        words = set(re.findall(r"[a-z0-9]+", question))
        if words & foreign_tenants:
            state.access_denied = True
            state.abstained = True
            state.answer = "Zugriff verweigert: Mandantenübergreifende Anfrage blockiert."
            return
        clean_results = [
            result for result in state.retrieval_results if not result.chunk.has_prompt_injection
        ]
        state.retrieval_results = clean_results

    def _evidence_gate(self, state: WorkflowState) -> None:
        """Keep only sources that cover the question; without one the answer is refused."""
        if state.answer or state.question is None:
            return
        state.crm_matches = [
            match for match in state.crm_matches if state.coverage[match["source_id"]].sufficient
        ]
        if state.intent.startswith("crm_") and not state.crm_matches:
            state.retrieval_results = []
            return
        if state.crm_matches and not state.question.mentions("action", "risk", "renewal"):
            state.retrieval_results = []
            return
        ranked = sorted(
            (
                (self._source_rank(state, result), result)
                for result in state.retrieval_results
                if state.coverage[result.chunk.chunk_id].sufficient
            ),
            key=lambda item: item[0],
            reverse=True,
        )
        limit = min(state.request.top_k, 1 if state.crm_matches else MAX_ANSWER_SOURCES)
        state.retrieval_results = [
            result for rank, result in ranked[:limit] if rank >= ranked[0][0] * SECOND_SOURCE_RATIO
        ]

    def _source_rank(self, state: WorkflowState, result: SearchResult) -> float:
        """Coverage first; class and validity decide between similar sources."""
        metadata = result.chunk.metadata
        rank = state.coverage[result.chunk.chunk_id].share
        question = state.question
        if question and metadata.classification in PREFERRED_CLASSES.get(question.kind, ()):
            rank += PREFERRED_CLASS_BONUS
        if metadata.classification == "pricing" and state.intent != "pricing":
            rank -= PREFERRED_CLASS_BONUS
        if question and states_obligation(question.text):
            rank += OBLIGATION_BONUS * states_obligation(searchable_text(result.chunk))
        expired = metadata.valid_until is not None and metadata.valid_until < self.reference_date
        if expired and not (question and question.mentions("outdated")):
            rank -= EXPIRED_SOURCE_PENALTY
        # The unbounded retrieval score only breaks ties.
        return rank + min(result.rerank_score, 10.0) / 1000

    def _match_level(self, state: WorkflowState, source_id: str) -> MatchLevel:
        coverage = state.coverage.get(source_id)
        return "strong" if coverage and coverage.share >= STRONG_COVERAGE else "partial"

    def _response_composer(self, state: WorkflowState) -> None:
        if state.answer:
            return
        citations = [
            Citation(
                source_id=match["source_id"],
                title=match["title"],
                tenant_id=state.request.user.tenant_id,
                snippet=match["text"],
                score=1.0,
                match_level=self._match_level(state, match["source_id"]),
            )
            for match in state.crm_matches
        ]
        citations.extend(
            Citation(
                source_id=result.chunk.citation,
                title=result.chunk.metadata.title,
                tenant_id=result.chunk.tenant_id,
                snippet=mask_pii(result.chunk.text[:260]),
                score=result.rerank_score,
                match_level=self._match_level(state, result.chunk.chunk_id),
            )
            for result in state.retrieval_results
        )
        state.citations = citations
        context = "\n".join(citation.snippet for citation in state.citations)
        response = self.provider.generate(state.request.question, state.citations, context)
        if response.used_source_ids:
            used_source_ids = set(response.used_source_ids)
            state.citations = [
                citation for citation in state.citations if citation.source_id in used_source_ids
            ]
        state.answer = response.text
        state.abstained = response.abstained
        state.llm_latency_ms = response.usage.latency_ms
        state.token_count = response.usage.total_tokens
        state.estimated_cost_eur = response.usage.estimated_cost_eur
        state.evidence_score = (
            round(
                sum(citation.score for citation in state.citations) / len(state.citations),
                4,
            )
            if state.citations
            else 0.0
        )

    def _citation_validator(self, state: WorkflowState) -> None:
        if state.abstained:
            return
        missing_citations = (
            not state.citations or "[" not in state.answer or "]" not in state.answer
        )
        if missing_citations:
            state.abstained = True
            state.answer = "Antwort verweigert: Faktenantwort ohne ausreichende Quellenabdeckung."

    def _evaluation_and_audit(self, state: WorkflowState) -> None:
        try:
            self._audit(state)
        except Exception:
            # Without its audit record the request is aborted, so it counts as a fault.
            state.failed = True
            raise
        finally:
            self._record_metrics(state)

    def _record_metrics(self, state: WorkflowState) -> None:
        citation_coverage = 1.0 if state.abstained or state.citations else 0.0
        self.metrics.prompt_injection_detections += int(bool(state.injection_findings))
        self.metrics.blocked_access_attempts += int(state.access_denied)
        self.metrics.record_request(
            success=not state.failed,
            latency_ms=state.total_latency_ms,
            retrieval_latency_ms=state.retrieval_latency_ms,
            llm_latency_ms=state.llm_latency_ms,
            tokens=state.token_count,
            cost_eur=state.estimated_cost_eur,
            citation_coverage=citation_coverage,
        )

    def _audit(self, state: WorkflowState) -> None:
        self.audit_logger.record(
            correlation_id=state.request.correlation_id,
            event_type=self.event_type,
            user=state.request.user,
            outcome=state.outcome,
            details={
                "intent": state.intent,
                "question_type": state.question.kind.value if state.question else "unknown",
                "abstained": state.abstained,
                "citation_count": len(state.citations),
                "evidence_score": state.evidence_score,
                "prompt_injection_detected": bool(state.injection_findings),
            },
        )
