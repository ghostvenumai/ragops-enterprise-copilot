# Changelog

## 1.1.1 - 2026-12-29

- Fixed: the chat kept its answers after a change of role or tenant, so customer data
  stayed visible and could be exported by a role without access. Every change now
  starts a new conversation and says so.
- The tiles under "Monitoring" wrap on narrow windows instead of being cut off.
- Streamlit usage statistics are also off when the dashboard starts without Docker.

## 1.1.0 - 2026-12-29

- The README links the case study below the introduction, in the English summary and
  under "Mehr". A test checks that its relative links point to existing files.
- The dashboard offers the role "Nur Lesen" (`viewer`), so visitors can see access to
  customer data being denied.
- A request aborted by a technical fault counts as a failure in the success rate and
  is logged with the outcome `error`.
- Evaluation runs are logged with the event type `evaluation` and no longer push
  questions out of the audit view.
- Shortened the label of the prompt injection counter; CI uses actions that run on
  Node.js 24.
- The audit outcome separates `success`, `refused` and `blocked`. The counter for
  blocked access counts questions denied because of role or tenant.
- `POST /v1/query` requires a role; a missing one returns 422.
- Ticket questions with "derzeit", "gerade" or "aktuell" and no status only list
  open and escalated tickets.
- `GET /v1/evaluations` returns only totals; `POST /v1/evaluations/run` requires
  tenant and role and is limited to `compliance` and `admin`.
- The chat reports a blocked prompt injection only if the question was blocked. A
  prepared document that was left out gets a neutral hint.
- Document and audit endpoints require tenant and role, hide foreign and forbidden
  documents and give audit events only to `compliance` and `admin`.
- `admin` is bound to the selected tenant, and the leakage metric counts all roles.
- CRM records count as confidential; `viewer` gets no customer data.
- Questions about concrete customers, contracts or tickets are answered from CRM
  data or refused. Questions about past values are refused if the sources only
  contain commitments. The gold dataset grew to 124 cases.
- Removed the outdated demo video; CI starts the compose stack.
- Answers now have to fit the question: question types, a German/English
  glossary and a minimum coverage of the question's content words decide whether
  a source is sufficient. Contract questions respect a named customer and time
  window. See `docs/EVALUATION.md` for the measured before and after.
- Extended the gold dataset from 28 to 106 cases and rated answers and refusals
  separately. The former 100 percent hit rate counted refusals as hits.
- Blocked requests to drop rules or to export all customer data, and extended
  the cross-tenant check from Beta to every tenant.
- Upgraded Streamlit, Pillow, pypdf and seven further packages. Audit exceptions
  need a reason and an expiry date.

- Hardened prompt-injection detection: added multilingual phrase patterns
  (EN/DE/FR/ES), jailbreak/role-play and system-prompt-extraction patterns,
  hidden-document-dump and security-bypass patterns, compact matching against
  letter-spacing and leet-speak evasion, invisible/bidi character stripping,
  HTML-comment scanning, and recursive base64 payload decoding.
- Added 39 prompt-injection regression tests covering every attack class and
  benign-text false-positive checks.
- Documented the layered injection defense and its honest limits in
  `docs/SECURITY_NOTES.md`.
- Silenced the five informational Bandit findings (B404/B603) with explicit
  per-line `nosec` justifications; Bandit now reports zero findings at any
  severity.

- Replaced text-decoding placeholders for PDF and DOCX ingestion with real
  binary format parsers (`pypdf`, `python-docx`).
- Regenerated the synthetic PDF and DOCX fixtures as real PDF 1.3 and OOXML
  `.docx` files with identical front matter and body content, so ingestion,
  retrieval, and evaluation behavior is unchanged.
- Added dedicated loader unit tests covering PDF extraction, DOCX extraction,
  suffix dispatch, and unsupported-suffix rejection.
- Updated `docs/ASSUMPTIONS.md` to reflect real binary parsing instead of the
  previous text-layer-decoding placeholder.

## 0.3.1 - 2026-08-11

- Added a fail-closed `VERIFY_NARRATION` phase before TTS cache or provider access.
- Bound every German narration sentence to concrete repository evidence and visible demo terms.
- Added machine-readable narration QA reports for claims, code, demo alignment, timing, and hype.
- Replaced fixed scene trimming with validated audio duration plus explicit pre/post pauses.
- Added bounded FFmpeg video/audio crossfades between scenes.
- Changed subtitles to a synchronized sidecar by default with explicit optional burn-in.
- Corrected two narration claims that overstated incremental indexing and injection refusal behavior.
- Added focused narration, timing, transition, and subtitle regression tests.

## 0.3.0 - 2026-08-10

- Added a persistent master state machine from application discovery through video QA.
- Added bounded transient retries, atomic state, machine-readable history, resume, and dry run.
- Added a real deterministic demo controller and allowlisted dashboard recording scenes.
- Added a German 150-second timeline, narration, SRT generation, headless capture, and FFmpeg rendering.
- Added persistent content-addressable OpenAI TTS caching with per-scene invalidation.
- Added FFprobe validation, atomic cache/manifest writes, file locks, secret redaction, and lazy credentials.
- Added dry-run, cache-only, force, API-call and retry limits plus five-build cost-control simulations.
- Added H.264/AAC, 1080p, frame-rate, duration, full-decode, and sample-frame video QA.
- Extended MyPy, Ruff, Bandit, tests, documentation, and security checks to automation and video code.

## 0.2.1 - 2026-08-04

- Localized the complete Streamlit user interface to German.
- Kept established RAG, LLM, Retrieval, Recall, and Precision terminology.
- Updated UI tests, demo instructions, and visual validation evidence.
- Added source-bound German response composition for deterministic RAG answers.
- Added German CRM evidence and regression coverage against raw English chunk output.
- Expanded the synthetic knowledge base from 11 to 20 documents across three tenants.
- Added Unicode-aware lexical evidence gating and controlled no-evidence refusal.
- Restricted API citations to sources actually used by the composed answer.
- Expanded the executable gold dataset from 25 to 28 cases.

## 0.2.0 - 2026-08-03

- Replaced the static evidence dashboard with a modern chat-first copilot workspace.
- Added cited answers, response telemetry, prompt suggestions, and session reset.
- Added tenant-filtered knowledge-base, observability, and governance views.
- Connected Streamlit to FastAPI over the Compose application network.
- Changed evaluation and audit endpoints to return structured dashboard data.
- Added dashboard client tests and visual desktop/mobile validation evidence.
- Fixed make build so Compose-profiled services are included.
- Made the classic isolated Docker builder the reproducible host default.
- Documented GUI architecture, identity boundaries, operation, and demo flow.

## 0.1.0

- Initial portfolio project foundation.
- Added controlled autonomous loop design.
- Added deterministic local RAG architecture.
