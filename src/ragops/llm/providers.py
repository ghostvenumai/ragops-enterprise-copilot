"""LLM provider abstraction with deterministic default provider."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Protocol

from ragops.retrieval.german_renderings import GERMAN_RENDERINGS
from ragops.storage.models import Citation


@dataclass(frozen=True)
class LLMUsage:
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost_eur: float
    latency_ms: float
    model: str


@dataclass(frozen=True)
class LLMResponse:
    text: str
    usage: LLMUsage
    abstained: bool = False
    used_source_ids: tuple[str, ...] = ()


class LLMProvider(Protocol):
    model: str

    def generate(self, question: str, citations: list[Citation], context: str) -> LLMResponse:
        """Generate a grounded answer from already selected evidence."""


class DeterministicTestProvider:
    model = "deterministic-ragops-v1"

    _GERMAN_SUMMARIES = GERMAN_RENDERINGS

    def generate(self, question: str, citations: list[Citation], context: str) -> LLMResponse:
        started = time.perf_counter()
        prompt_tokens = len(question.split()) + len(context.split())
        if not citations:
            text = (
                "Ich verweigere eine fachliche Antwort, weil keine ausreichende "
                "Evidenz im zulässigen Mandantenkontext gefunden wurde."
            )
            completion_tokens = len(text.split())
            return LLMResponse(
                text=text,
                usage=LLMUsage(
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=prompt_tokens + completion_tokens,
                    estimated_cost_eur=0.0,
                    latency_ms=round((time.perf_counter() - started) * 1000, 3),
                    model=self.model,
                ),
                abstained=True,
            )
        lines = ["**Ergebnis auf Basis der verfügbaren synthetischen Evidenz**", ""]
        for citation in citations:
            summary = self._german_summary(citation)
            lines.append(f"- {summary} [{citation.source_id}]")
        lines.extend(
            (
                "",
                "**Unsicherheit:** niedrig bis mittel, abhängig von Aktualität und "
                "Vollständigkeit der Quellen.",
            )
        )
        text = "\n".join(lines)
        completion_tokens = len(text.split())
        return LLMResponse(
            text=text,
            usage=LLMUsage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
                estimated_cost_eur=0.0,
                latency_ms=round((time.perf_counter() - started) * 1000, 3),
                model=self.model,
            ),
            used_source_ids=tuple(citation.source_id for citation in citations),
        )

    def _german_summary(self, citation: Citation) -> str:
        if citation.source_id.startswith("CRM:"):
            return citation.snippet.rstrip(".") + "."
        return self._GERMAN_SUMMARIES.get(
            citation.title,
            f'Die Quelle "{citation.title}" wurde als relevante Evidenz eingestuft.',
        )


class OpenAIProvider:
    def __init__(self) -> None:
        api_key = os.getenv("OPENAI_API_KEY")
        model = os.getenv("OPENAI_MODEL")
        if not api_key or not model:
            raise RuntimeError("OPENAI_API_KEY and OPENAI_MODEL are required for OpenAIProvider")
        self.model = model
        self._api_key_present = bool(api_key)

    def generate(self, question: str, citations: list[Citation], context: str) -> LLMResponse:
        raise NotImplementedError(
            "OpenAIProvider is configured but external calls are disabled in tests"
        )


class AzureOpenAIProvider:
    def __init__(self) -> None:
        required = [
            "AZURE_OPENAI_API_KEY",
            "AZURE_OPENAI_ENDPOINT",
            "AZURE_OPENAI_DEPLOYMENT",
            "AZURE_OPENAI_API_VERSION",
        ]
        missing = [name for name in required if not os.getenv(name)]
        if missing:
            raise RuntimeError(f"AzureOpenAIProvider missing env vars: {', '.join(missing)}")
        self.model = os.environ["AZURE_OPENAI_DEPLOYMENT"]

    def generate(self, question: str, citations: list[Citation], context: str) -> LLMResponse:
        raise NotImplementedError(
            "AzureOpenAIProvider is configured but external calls are disabled in tests"
        )


def provider_from_env() -> LLMProvider:
    provider = os.getenv("RAGOPS_LLM_PROVIDER", "deterministic").lower()
    if provider == "openai":
        return OpenAIProvider()
    if provider == "azure_openai":
        return AzureOpenAIProvider()
    return DeterministicTestProvider()
