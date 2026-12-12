"""FastAPI route registration, endpoint handler, validation, and SQLite history API tests."""

from __future__ import annotations

import io
from typing import Any, Coroutine, TypeVar

import pytest
from fastapi import HTTPException, UploadFile
from pydantic import ValidationError

from app.api.routes import (
    analyze_incident,
    analyze_uploaded_incident,
    delete_history_item,
    get_analysis_history,
    get_available_samples,
    get_history_item,
    get_recurring_patterns,
    get_sample_by_id,
    health_check,
    preprocess_logs,
)
from app.config import Settings
from app.main import app
from app.models.schemas import AnalyzeRequest
from app.services.history_store import HistoryStore


T = TypeVar("T")


def _drive_coro_without_socket_loop(coro: Coroutine[Any, Any, T]) -> T:
    """
    Drive an async coroutine that completes without external socket I/O.
    Avoids Windows sandbox socketpair() restrictions on asyncio.new_event_loop().
    """
    try:
        coro.send(None)
    except StopIteration as stop:
        return stop.value
    raise AssertionError("Coroutine unexpectedly yielded for external async I/O.")


class _InMemoryUploadFile(UploadFile):
    """Lightweight UploadFile whose async read() returns immediately without threadpool."""

    def __init__(self, filename: str, payload: bytes) -> None:
        super().__init__(filename=filename, file=io.BytesIO(payload))
        self._payload = payload

    async def read(self, size: int = -1) -> bytes:
        return self._payload if size < 0 else self._payload[:size]


@pytest.fixture()
def test_env(tmp_path):
    settings = Settings(
        GEMINI_API_KEY="",
        ANALYSIS_MODE="demo",
        DATABASE_PATH=str(tmp_path / "test_incidents.db"),
        MAX_FILE_SIZE_MB=1,
    )
    store = HistoryStore(settings.database_path)
    return settings, store


def test_fastapi_routes_are_registered():
    route_paths = set(app.openapi()["paths"].keys())
    expected_paths = {
        "/api/health",
        "/api/preprocess",
        "/api/preprocess/upload",
        "/api/analyze",
        "/api/analyze/upload",
        "/api/samples",
        "/api/samples/{sample_id}",
        "/api/history",
        "/api/history/patterns",
        "/api/history/{incident_id}",
    }
    assert expected_paths.issubset(route_paths)


def test_health_and_samples_endpoints(test_env):
    settings, store = test_env

    health = health_check(settings=settings, history_store=store)
    assert health.status == "ok"
    assert health.database_ready is True
    assert health.configured_mode == "demo"

    samples = get_available_samples()
    assert len(samples) == 5

    detail = get_sample_by_id(samples[0].id)
    assert detail.raw_logs.strip() != ""

    with pytest.raises(HTTPException) as exc_info:
        get_sample_by_id("does-not-exist")
    assert exc_info.value.status_code == 404


def test_preprocess_analyze_and_history_lifecycle(test_env):
    settings, store = test_env
    sample_detail = get_sample_by_id("db-pool-exhaustion")

    # 1. Preprocess endpoint
    pre_req = AnalyzeRequest(
        raw_logs=sample_detail.raw_logs,
        service_name="checkout-api",
        environment="Production",
        top_n=10,
    )
    pre_res = preprocess_logs(request=pre_req, settings=settings)
    assert pre_res.original_line_count > 10
    assert pre_res.duplicate_lines_removed >= 1
    assert pre_res.token_metrics.token_reduction_percent > 0

    # 2. Analyze endpoint (auto -> demo mode)
    ana_req = AnalyzeRequest(
        raw_logs=sample_detail.raw_logs,
        service_name="checkout-api",
        environment="Production",
        analysis_mode="auto",
        save_history=True,
    )
    ana_res = _drive_coro_without_socket_loop(
        analyze_incident(request=ana_req, settings=settings, history_store=store)
    )
    assert ana_res.is_ai_generated is False
    assert ana_res.analysis_mode_used == "demo_rule_based"
    assert len(ana_res.root_cause_hypotheses) >= 1
    incident_id = ana_res.incident_id

    # 3. History list, detail, recurring patterns, delete
    hist_list = get_analysis_history(limit=50, history_store=store)
    assert any(item.incident_id == incident_id for item in hist_list)

    hist_detail = get_history_item(incident_id=incident_id, history_store=store)
    assert hist_detail.incident_id == incident_id

    patterns = get_recurring_patterns(limit=15, history_store=store)
    assert len(patterns) >= 1

    del_res = delete_history_item(incident_id=incident_id, history_store=store)
    assert del_res["status"] == "deleted"

    with pytest.raises(HTTPException) as not_found_exc:
        get_history_item(incident_id=incident_id, history_store=store)
    assert not_found_exc.value.status_code == 404


def test_file_upload_and_validation_errors(test_env):
    settings, store = test_env

    # Empty input rejected by Pydantic schema
    with pytest.raises(ValidationError):
        AnalyzeRequest(raw_logs="   ")

    # Unsupported file extension returns HTTP 415
    bad_upload = _InMemoryUploadFile("script.py", b"print('hi')")
    with pytest.raises(HTTPException) as bad_exc:
        _drive_coro_without_socket_loop(
            analyze_uploaded_incident(
                file=bad_upload,
                service_name="api",
                environment="Production",
                time_window="all",
                top_n=10,
                severity_filter=None,
                analysis_mode="demo",
                save_history=False,
                settings=settings,
                history_store=store,
            )
        )
    assert bad_exc.value.status_code == 415

    # Explicit AI mode without API key returns HTTP 502
    ai_req = AnalyzeRequest(raw_logs="2026-12-12 10:00:00 ERROR [api] failed", analysis_mode="ai")
    with pytest.raises(HTTPException) as ai_exc:
        _drive_coro_without_socket_loop(
            analyze_incident(request=ai_req, settings=settings, history_store=store)
        )
    assert ai_exc.value.status_code == 502

    # Valid .log upload works end-to-end
    log_bytes = (
        b"2026-12-12 10:30:00 ERROR [auth] Configuration validation failed: "
        b"missing required environment variable JWT_SECRET\n"
        b"2026-12-12 10:30:01 CRITICAL [auth] Service startup failed\n"
    )
    ok_upload = _InMemoryUploadFile("auth.log", log_bytes)
    ok_res = _drive_coro_without_socket_loop(
        analyze_uploaded_incident(
            file=ok_upload,
            service_name="auth",
            environment="Staging",
            time_window="all",
            top_n=10,
            severity_filter=None,
            analysis_mode="demo",
            save_history=False,
            settings=settings,
            history_store=store,
        )
    )
    assert "configuration" in ok_res.root_cause_hypotheses[0].title.lower()
