from __future__ import annotations

import itertools
import json
from io import BytesIO
from urllib.error import HTTPError
from urllib.request import Request

import pytest
from apps.dashboard import dashboard


class FakeResponse:
    def __init__(self, payload: object) -> None:
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return self.payload


def test_parse_prometheus_ignores_invalid_lines() -> None:
    payload = (
        "# HELP sample\n"
        "ragops_request_count 4\n"
        "ragops_success_rate 0.75\n"
        "unrelated_metric 99\n"
        "ragops_invalid not-a-number\n"
    )

    assert dashboard.parse_prometheus(payload) == {
        "request_count": 4.0,
        "success_rate": 0.75,
    }


@pytest.mark.parametrize(
    ("value", "expected"),
    [(0.85, "85%"), ("1", "100%"), (None, "--"), (object(), "--")],
)
def test_percent_formats_safe_values(value: object, expected: str) -> None:
    assert dashboard.percent(value) == expected


@pytest.mark.parametrize(
    ("level", "expected"),
    [
        ("strong", "Quelle 1 von 2 · starke Übereinstimmung"),
        ("partial", "Quelle 1 von 2 · teilweise Übereinstimmung"),
        (None, "Quelle 1 von 2"),
        ("<b>", "Quelle 1 von 2"),
    ],
)
def test_source_label_shows_rank_and_class_but_no_percentage(level: object, expected: str) -> None:
    label = dashboard.source_label(1, 2, level)
    assert label == expected
    assert "%" not in label


def test_reference_date_label_formats_only_valid_dates() -> None:
    assert dashboard.reference_date_label("2026-08-03") == "Demo-Stichtag: 03.08.2026"
    assert dashboard.reference_date_label(None) == ""
    assert dashboard.reference_date_label("<script>") == ""


def test_option_label_hides_internal_values() -> None:
    assert dashboard.option_label(dashboard.TENANTS, "tenant-alpha") == "Atlas Industrial"
    assert dashboard.option_label(dashboard.ROLES, "sales") == "Vertrieb"
    assert dashboard.option_label(dashboard.ROLES, "unknown") == "unknown"


def test_chat_role_rejects_unknown_presentation_roles() -> None:
    assert dashboard.chat_role({"role": "user"}) == "user"
    assert dashboard.chat_role({"role": "admin"}) == "assistant"
    assert dashboard.chat_role({"user_id": "user"}) == "assistant"


@pytest.mark.parametrize(
    ("scene", "expected"),
    [
        ("answer", "answer"),
        (["blocked"], "blocked"),
        ("../../etc/passwd", ""),
        (None, ""),
    ],
)
def test_normalize_demo_scene_is_allowlisted(scene: object, expected: str) -> None:
    assert dashboard.normalize_demo_scene(scene) == expected


def test_demo_navigation_and_export_are_deterministic() -> None:
    assert dashboard.navigation_for_demo_scene("monitoring") == "Monitoring"
    assert dashboard.navigation_for_demo_scene("unknown") == "Copilot"
    payload = json.loads(
        dashboard.export_chat([{"role": "assistant", "answer": "Belegte Antwort", "citations": []}])
    )
    assert payload == {
        "synthetic": True,
        "messages": [{"role": "assistant", "answer": "Belegte Antwort", "citations": []}],
    }


def test_internal_api_url_rejects_non_http_and_credentials() -> None:
    with pytest.raises(dashboard.DashboardApiError, match="Konfiguration"):
        dashboard.validated_internal_url("file:///tmp/evidence.json")
    with pytest.raises(dashboard.DashboardApiError, match="Konfiguration"):
        dashboard.validated_internal_url("http://user:secret@localhost:8000")

    assert dashboard.validated_internal_url("http://api:8000/ready") == "http://api:8000/ready"


def test_api_request_serializes_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def fake_urlopen(request: Request, timeout: float) -> FakeResponse:
        captured["url"] = request.full_url
        captured["method"] = request.method
        captured["body"] = json.loads(request.data or b"{}")
        captured["timeout"] = timeout
        return FakeResponse({"status": "ok"})

    monkeypatch.setattr(dashboard, "urlopen", fake_urlopen)

    result = dashboard.api_request("POST", "/v1/query", {"question": "test"}, timeout=3)

    assert result == {"status": "ok"}
    assert captured == {
        "url": f"{dashboard.API_BASE_URL}/v1/query",
        "method": "POST",
        "body": {"question": "test"},
        "timeout": 3,
    }


def test_api_request_returns_safe_http_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def reject(_request: Request, *, timeout: float) -> FakeResponse:
        raise HTTPError(
            "http://api/v1/query",
            422,
            "invalid",
            {},
            BytesIO(b'{"detail":"question is required"}'),
        )

    monkeypatch.setattr(dashboard, "urlopen", reject)

    with pytest.raises(dashboard.DashboardApiError, match=r"API-Anfrage fehlgeschlagen \(422\)"):
        dashboard.api_request("POST", "/v1/query")


def test_audit_view_treats_a_denied_role_as_hint_not_as_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    paths: list[str] = []

    def deny(request: Request, timeout: float) -> FakeResponse:
        paths.append(request.full_url)
        raise HTTPError(request.full_url, 403, "Forbidden", {}, BytesIO(b'{"detail": "no"}'))  # type: ignore[arg-type]

    monkeypatch.setattr(dashboard, "urlopen", deny)

    assert dashboard.load_audit_events("tenant-alpha", "sales") is None
    assert paths[0].endswith("/v1/audit-events?tenant_id=tenant-alpha&role=sales")


def test_audit_view_still_reports_other_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(request: Request, timeout: float) -> FakeResponse:
        raise HTTPError(request.full_url, 500, "Error", {}, BytesIO(b"{}"))  # type: ignore[arg-type]

    monkeypatch.setattr(dashboard, "urlopen", fail)

    with pytest.raises(dashboard.DashboardApiError):
        dashboard.load_audit_events("tenant-alpha", "admin")


class Interrupted(Exception):
    """Stands for Streamlit stopping a run because the next input arrived."""


class InterruptibleState(dict[str, object]):
    """Session state that stops the run at one access, as Streamlit does at any access."""

    stop_at: int | None = None

    def _access(self) -> None:
        if self.stop_at is not None:
            self.stop_at -= 1
            if self.stop_at < 0:
                self.stop_at = None
                raise Interrupted

    def get(self, key: str, default: object = None) -> object:  # type: ignore[override]
        self._access()
        return super().get(key, default)

    def pop(self, key: str, default: object = None) -> object:  # type: ignore[override]
        self._access()
        return super().pop(key, default)

    def __setattr__(self, key: str, value: object) -> None:
        if key == "stop_at":
            super().__setattr__(key, value)
            return
        self._access()
        self[key] = value


def test_interrupted_change_still_discards_the_chat(monkeypatch: pytest.MonkeyPatch) -> None:
    for step in itertools.count():
        state = InterruptibleState(chat_context=("tenant-alpha", "sales"), messages=["customer"])
        monkeypatch.setattr(dashboard.st, "session_state", state)
        state.stop_at = step
        try:
            dashboard.start_new_chat_on_context_change("tenant-alpha", "viewer")
        except Interrupted:
            dashboard.start_new_chat_on_context_change("tenant-alpha", "viewer")
            interrupted = True
        else:
            interrupted = False

        assert "messages" not in state, f"interrupted at access {step}"
        assert state["context_changed"] is True
        assert state["chat_context"] == ("tenant-alpha", "viewer")
        if not interrupted:
            break
    # At least reading the old selection, dropping the chat and storing the new one.
    assert step >= 3
