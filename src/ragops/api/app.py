"""FastAPI application factory."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import PlainTextResponse

from ragops import __version__
from ragops.api.schemas import (
    TENANT_PATTERN,
    CitationApi,
    QueryApiRequest,
    QueryApiResponse,
    QueryMetricsApi,
)
from ragops.auth.rbac import can_read_audit, can_read_document, can_run_evaluation
from ragops.config.settings import Settings
from ragops.governance.audit import EVALUATION_EVENT, AuditLogger
from ragops.monitoring.metrics import MetricsRegistry
from ragops.storage.json_store import JsonRepository
from ragops.storage.models import QueryUser, Role
from ragops.workflows.state_machine import QueryRequest, RAGWorkflow

# Only totals leave the API. Single cases quote customers and stay in the report file.
EVALUATION_TOTALS = (
    "case_count",
    "answerable_cases",
    "answer_accuracy",
    "unanswerable_cases",
    "refusal_accuracy",
    "retrieval_hit_rate",
    "recall_at_5",
    "precision_at_5",
    "citation_coverage",
    "tenant_leakage_count",
    "security_test_pass_rate",
    "abstention_rate",
    "avg_latency_ms",
    "total_cost_eur",
    "duration_ms",
)


def _workflow(settings: Settings) -> RAGWorkflow:
    repository = JsonRepository(settings.data_dir)
    metrics = MetricsRegistry()
    audit = AuditLogger(settings.evidence_dir / "audit-events.jsonl")
    return RAGWorkflow(
        repository,
        audit_logger=audit,
        metrics=metrics,
        reference_date=settings.reference_date,
    )


def _reader(
    tenant_id: Annotated[str, Query(min_length=1, max_length=64, pattern=TENANT_PATTERN)],
    role: Annotated[Role, Query()],
) -> QueryUser:
    """Tenant and role of the caller; both are mandatory and have no default."""
    return QueryUser(user_id="api-reader", tenant_id=tenant_id, role=role)


Reader = Annotated[QueryUser, Depends(_reader)]


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(title="RAGOps Enterprise Copilot", version=__version__)
    workflow = _workflow(settings)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    def ready() -> dict[str, str | int]:
        return {
            "status": "ready",
            "documents": len(workflow.repository.chunks()),
            "reference_date": workflow.reference_date.isoformat(),
        }

    @app.get("/metrics", response_class=PlainTextResponse)
    def metrics() -> str:
        values = workflow.metrics.to_dict()
        return "\n".join(f"ragops_{key} {value}" for key, value in values.items()) + "\n"

    @app.post("/v1/query", response_model=QueryApiResponse)
    def query(request: QueryApiRequest) -> QueryApiResponse:
        state = workflow.run(
            QueryRequest(
                question=request.question,
                user=QueryUser(
                    user_id=request.user_id,
                    tenant_id=request.tenant_id,
                    role=request.role,
                ),
                top_k=request.top_k,
            )
        )
        return QueryApiResponse(
            answer=state.answer,
            abstained=state.abstained,
            evidence_score=state.evidence_score,
            citations=[
                CitationApi(
                    source_id=citation.source_id,
                    title=citation.title,
                    tenant_id=citation.tenant_id,
                    score=citation.score,
                    match_level=citation.match_level,
                )
                for citation in state.citations
            ],
            metrics=QueryMetricsApi(
                tokens=state.token_count,
                estimated_cost_eur=state.estimated_cost_eur,
                retrieval_latency_ms=state.retrieval_latency_ms,
                llm_latency_ms=state.llm_latency_ms,
                prompt_injection_detected=bool(state.injection_findings),
                prompt_injection_blocked=state.injection_blocked,
                suspicious_document_excluded=state.suspicious_document_excluded,
            ),
            correlation_id=state.request.correlation_id,
            reference_date=workflow.reference_date,
        )

    @app.post("/v1/documents/ingest")
    def ingest() -> dict[str, int | str]:
        workflow.repository._chunks = None  # noqa: SLF001 - explicit local demo refresh
        return {"status": "ingested", "chunks": len(workflow.repository.chunks())}

    @app.get("/v1/documents")
    def documents(reader: Reader) -> list[dict[str, str]]:
        seen: dict[str, dict[str, str]] = {}
        for chunk in workflow.repository.chunks():
            if not can_read_document(reader, chunk.tenant_id, chunk.metadata.access_level):
                continue
            seen[chunk.document_id] = {
                "document_id": chunk.document_id,
                "tenant_id": chunk.tenant_id,
                "title": chunk.metadata.title,
                "access_level": chunk.metadata.access_level,
                "version": chunk.metadata.version,
            }
        return list(seen.values())

    @app.get("/v1/documents/{document_id}")
    def document(document_id: str, reader: Reader) -> dict[str, str]:
        for chunk in workflow.repository.chunks():
            if chunk.document_id == document_id and can_read_document(
                reader, chunk.tenant_id, chunk.metadata.access_level
            ):
                return {
                    "document_id": chunk.document_id,
                    "tenant_id": chunk.tenant_id,
                    "title": chunk.metadata.title,
                    "source_path": chunk.metadata.source_path,
                }
        # Same answer for unknown, foreign and forbidden documents.
        raise HTTPException(status_code=404, detail="document not found")

    @app.delete("/v1/documents/{document_id}")
    def delete_document(document_id: str) -> dict[str, str]:
        raise HTTPException(
            status_code=501, detail=f"delete disabled in portfolio demo: {document_id}"
        )

    @app.post("/v1/evaluations/run")
    def run_evaluation_endpoint(reader: Reader) -> dict[str, str]:
        if not can_run_evaluation(reader.role):
            raise HTTPException(status_code=403, detail="role may not run evaluations")
        from ragops.evaluation.runner import run_evaluation

        report = run_evaluation(Path("data/evaluation/gold_questions.json"), settings.evidence_dir)
        return {"status": str(report["status"])}

    @app.get("/v1/evaluations")
    def evaluations() -> dict[str, object]:
        path = settings.evidence_dir / "rag-evaluation.json"
        if not path.exists():
            return {"status": "not_run"}
        report: dict[str, object] = json.loads(path.read_text(encoding="utf-8"))
        totals = {key: report[key] for key in EVALUATION_TOTALS if key in report}
        return {"status": "available", **totals}

    @app.get("/v1/audit-events")
    def audit_events(reader: Reader) -> list[dict[str, Any]]:
        if not can_read_audit(reader.role):
            raise HTTPException(status_code=403, detail="role may not read audit events")
        path = settings.evidence_dir / "audit-events.jsonl"
        if not path.exists():
            return []
        events: list[dict[str, Any]] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            event = json.loads(line)
            if (
                isinstance(event, dict)
                and event.get("tenant_id") == reader.tenant_id
                and event.get("event_type") != EVALUATION_EVENT
            ):
                events.append(event)
        return events[-100:]

    @app.get("/v1/costs/summary")
    def costs() -> dict[str, float | int]:
        values = workflow.metrics.to_dict()
        return {
            "request_count": int(values["request_count"]),
            "total_tokens": int(values["total_tokens"]),
            "total_cost_eur": float(values["total_cost_eur"]),
        }

    return app
