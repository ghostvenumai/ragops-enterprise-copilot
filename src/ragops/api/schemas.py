"""Typed Pydantic schemas exposed through the FastAPI OpenAPI contract."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from ragops.storage.models import MatchLevel, Role

TENANT_PATTERN = r"^tenant-[a-z0-9-]+$"


class QueryApiRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=4000)
    tenant_id: str = Field(min_length=1, max_length=64, pattern=TENANT_PATTERN)
    user_id: str = Field(default="demo-user", min_length=1, max_length=128)
    role: Role = Field(description="Mandatory, there is no default role")
    top_k: int = Field(default=5, ge=1, le=20)


class CitationApi(BaseModel):
    source_id: str
    title: str
    tenant_id: str
    score: float = Field(description="Unbounded rank value, only comparable within one answer")
    match_level: MatchLevel = Field(description="How well the source covers the question")


class QueryMetricsApi(BaseModel):
    tokens: int
    estimated_cost_eur: float
    retrieval_latency_ms: float
    llm_latency_ms: float
    prompt_injection_detected: bool = Field(
        description="An attack pattern was found in the question or in a found document"
    )
    prompt_injection_blocked: bool = Field(description="The question itself was blocked")
    suspicious_document_excluded: bool = Field(
        description="A found document part was marked as suspicious and not used"
    )


class QueryApiResponse(BaseModel):
    answer: str
    abstained: bool
    evidence_score: float = Field(description="Mean of the citation scores, unbounded")
    citations: list[CitationApi]
    metrics: QueryMetricsApi
    correlation_id: str
    reference_date: date = Field(description="Fixed demo date used for deadlines and contracts")
