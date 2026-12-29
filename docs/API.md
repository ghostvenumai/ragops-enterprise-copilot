# API

The FastAPI app is created by **ragops.api.app:create_app** and exposed through
**apps/api/main.py**. The interactive OpenAPI documentation is available at
<http://localhost:8000/docs> in the demo profile.

## Endpoints

- GET /health
- GET /ready
- GET /metrics
- POST /v1/documents/ingest
- GET /v1/documents?tenant_id=…&role=…
- GET /v1/documents/{document_id}?tenant_id=…&role=…
- DELETE /v1/documents/{document_id}
- POST /v1/query
- POST /v1/evaluations/run?tenant_id=…&role=…
- GET /v1/evaluations
- GET /v1/audit-events?tenant_id=…&role=…
- GET /v1/costs/summary

## Tenant and Role

Questions, document and audit endpoints and the evaluation run require `tenant_id`
and `role`; a missing or invalid value returns 422, there is no default role. The
API filters, not the user interface.

- Documents: only those of the tenant that the role may read. An unknown, foreign
  or forbidden document returns the same 404.
- Audit events: only for `compliance` and `admin`, otherwise 403, and only events
  of the given tenant.
- Evaluation run: only for `compliance` and `admin`, otherwise 403. The gold set
  covers all synthetic tenants, so the given tenant does not limit the run.
- Every role, including `admin`, is bound to the given tenant.

The demo has no login, so both values are claims of the caller. In production they
must come from a verified token.

`/health`, `/ready`, `/metrics`, `/v1/costs/summary` and GET `/v1/evaluations` stay
open. They return only totals over all tenants, such as request count, average
latency, tokens, cost and accuracy, without any tenant, user or customer reference.

## Query Contract

~~~bash
curl -sS http://localhost:8000/v1/query \
  -H 'content-type: application/json' \
  -d '{
    "question": "Welche Enterprise-Kunden haben offene kritische Supportfaelle und bald endende Vertraege?",
    "tenant_id": "tenant-alpha",
    "user_id": "portfolio-user",
    "role": "sales",
    "top_k": 5
  }'
~~~

A successful response contains answer, abstained, evidence_score, citations,
per-request metrics, and correlation_id. A factual response without citations
is converted into a refusal by the server-side validator.

**score** and **evidence_score** are unbounded rank values from the hybrid search,
not probabilities or percentages. They can exceed 1, are only comparable within
one answer, and evidence_score is their mean. CRM records have the fixed score 1.

**match_level** states how well a source covers the question's weighted content
words: `strong` from 90 percent, `partial` from 60 percent. Sources below
60 percent are never returned. The level describes word coverage, not the
probability that the answer is correct.

**metrics.prompt_injection_blocked** is true only if the question itself was
blocked. **metrics.suspicious_document_excluded** is true if the search found a
marked document part, which is never used in the answer.
**metrics.prompt_injection_detected** covers both kinds of finding.

**reference_date** is the fixed demo date (2026-08-03). Deadlines such as "within
the next 60 days" are calculated from it, not from today. It is configured once
as `DEMO_REFERENCE_DATE` in `src/ragops/config/settings.py` and also returned by
GET /ready.

## Evaluation Contract

POST /v1/evaluations/run executes the synthetic gold set. GET /v1/evaluations
returns status=available plus the totals, or status=not_run. Questions, answer
excerpts and single results are only in the report file `rag-evaluation.json` under
`runtime/`. Neither endpoint returns a file path.

## Audit Contract

GET /v1/audit-events returns the latest 100 redacted events of the tenant as structured JSON
objects. Fields include timestamp, event type, tenant ID, user ID, outcome,
correlation ID, and bounded details. Full questions and document bodies are not
returned. Questions of an evaluation run are logged with the event type `evaluation`
and are not part of this list.

**outcome** has four values:

| Value | Meaning |
|---|---|
| `success` | answered |
| `refused` | no sufficient source or no clearance for the data |
| `blocked` | access denied because of role or tenant, or an attack in the question |
| `error` | aborted by a technical fault |

In `/metrics`, `ragops_blocked_access_attempts` counts questions denied because of
role or tenant. `ragops_prompt_injection_detections` counts questions with an attack
pattern and searches that found a prepared document. Refusing and blocking are
intended behaviour and do not lower the success rate; a technical fault does.
