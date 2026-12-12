"""End-to-end incident analysis orchestrator combining preprocessing, AI/Demo analysis, and storage."""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import List, Literal

from app.config import Settings
from app.models.schemas import (
    AnalysisResponse,
    AnalyzeRequest,
    LLMAnalysisPayload,
    PreprocessingSummary,
    TimelineEvent,
)
from app.services.history_store import HistoryStore
from app.services.llm_analyzer import LLMAnalysisError, analyze_with_gemini
from app.services.rule_engine import analyze_with_rule_engine
from app.services.summarizer import run_preprocessing_pipeline


def build_analysis_response(
    request: AnalyzeRequest,
    preprocessing: PreprocessingSummary,
    payload: LLMAnalysisPayload,
    mode_used: Literal["ai", "demo_rule_based"],
    is_ai_generated: bool,
    status: Literal["completed", "completed_with_fallback"],
    warnings: List[str],
    duration_ms: float,
    model_name: str,
    history_store: HistoryStore | None = None,
) -> AnalysisResponse:
    """Assemble and optionally persist the final AnalysisResponse."""
    incident_id = f"inc-{uuid.uuid4().hex[:10]}"
    created_at = datetime.now(timezone.utc).isoformat()

    timeline_events = _normalize_timeline_events(payload, request.service_name)
    if not timeline_events:
        timeline_events = preprocessing.timeline_preview

    top_title = (
        payload.root_cause_hypotheses[0].title
        if payload.root_cause_hypotheses
        else f"Incident Investigation: {request.service_name}"
    )
    incident_title = f"{request.service_name}: {top_title}"

    mode_label = (
        f"AI Analysis ({model_name})"
        if is_ai_generated
        else "Demo / Rule-Based Analysis (No LLM Key Required)"
    )

    response = AnalysisResponse(
        incident_id=incident_id,
        incident_title=incident_title,
        service_name=request.service_name,
        environment=request.environment,
        analysis_mode_used=mode_used,
        mode_label=mode_label,
        is_ai_generated=is_ai_generated,
        overall_severity=payload.overall_severity,
        status=status,
        analysis_duration_ms=duration_ms,
        preprocessing=preprocessing,
        incident_summary=payload.incident_summary,
        timeline=timeline_events,
        root_cause_hypotheses=payload.root_cause_hypotheses,
        next_debugging_steps=payload.next_debugging_steps,
        warnings_or_notes=warnings,
        created_at=created_at,
    )

    if request.save_history and history_store is not None:
        history_store.save(response)

    return response


def execute_demo_analysis_sync(
    request: AnalyzeRequest,
    settings: Settings,
    history_store: HistoryStore | None = None,
) -> AnalysisResponse:
    """Run preprocessing + deterministic Demo Rule-Based analysis synchronously."""
    start_time = time.perf_counter()
    preprocessing = run_preprocessing_pipeline(
        raw_logs=request.raw_logs,
        service_name=request.service_name,
        environment=request.environment,
        time_window=request.time_window,
        top_n=request.top_n,
        severity_filter=request.severity_filter,
        filename=request.source_filename,
        max_file_size_bytes=settings.max_file_size_bytes,
    )
    payload = analyze_with_rule_engine(
        preprocessing,
        service_name=request.service_name,
        environment=request.environment,
    )
    duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
    return build_analysis_response(
        request=request,
        preprocessing=preprocessing,
        payload=payload,
        mode_used="demo_rule_based",
        is_ai_generated=False,
        status="completed",
        warnings=[],
        duration_ms=duration_ms,
        model_name=settings.gemini_model,
        history_store=history_store,
    )


async def execute_incident_analysis(
    request: AnalyzeRequest,
    settings: Settings,
    history_store: HistoryStore | None = None,
) -> AnalysisResponse:
    """Run preprocessing and then route to Gemini AI or deterministic Demo Rule Engine."""
    start_time = time.perf_counter()

    preprocessing = run_preprocessing_pipeline(
        raw_logs=request.raw_logs,
        service_name=request.service_name,
        environment=request.environment,
        time_window=request.time_window,
        top_n=request.top_n,
        severity_filter=request.severity_filter,
        filename=request.source_filename,
        max_file_size_bytes=settings.max_file_size_bytes,
    )

    warnings: List[str] = []
    status: Literal["completed", "completed_with_fallback"] = "completed"
    mode_used: Literal["ai", "demo_rule_based"] = "demo_rule_based"
    is_ai_generated = False
    payload: LLMAnalysisPayload

    requested_mode = request.analysis_mode
    use_ai = (
        requested_mode == "ai"
        or (requested_mode == "auto" and settings.effective_default_mode == "ai")
    )

    if requested_mode == "ai" and not settings.has_api_key:
        raise LLMAnalysisError(
            "AI Analysis Mode was explicitly selected, but GEMINI_API_KEY is not configured on the backend."
        )

    if use_ai:
        try:
            payload, p_tok, c_tok, t_tok = await analyze_with_gemini(preprocessing, settings)
            mode_used = "ai"
            is_ai_generated = True
            preprocessing.token_metrics.actual_provider_prompt_tokens = p_tok
            preprocessing.token_metrics.actual_provider_completion_tokens = c_tok
            preprocessing.token_metrics.actual_provider_total_tokens = t_tok
        except LLMAnalysisError as exc:
            if requested_mode == "ai":
                raise
            # Graceful fallback in 'auto' mode
            status = "completed_with_fallback"
            warnings.append(
                f"AI analysis unavailable ({exc}). Automatically switched to Demo Rule-Based Mode."
            )
            payload = analyze_with_rule_engine(
                preprocessing,
                service_name=request.service_name,
                environment=request.environment,
            )
    else:
        if requested_mode == "auto" and not settings.has_api_key:
            warnings.append(
                "GEMINI_API_KEY is not configured; running in Demo / Rule-Based Mode."
            )
        payload = analyze_with_rule_engine(
            preprocessing,
            service_name=request.service_name,
            environment=request.environment,
        )

    duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
    return build_analysis_response(
        request=request,
        preprocessing=preprocessing,
        payload=payload,
        mode_used=mode_used,
        is_ai_generated=is_ai_generated,
        status=status,
        warnings=warnings,
        duration_ms=duration_ms,
        model_name=settings.gemini_model,
        history_store=history_store,
    )


def _normalize_timeline_events(
    payload: LLMAnalysisPayload,
    default_service: str,
) -> List[TimelineEvent]:
    events: List[TimelineEvent] = []
    for item in payload.timeline:
        msg_lower = item.event.lower()
        if any(tok in msg_lower for tok in ("recover", "restored", "healthy", "resolved")):
            category = "recovery"
        elif item.severity in {"critical", "error"}:
            category = "failure"
        elif item.severity == "warning":
            category = "degradation"
        else:
            category = "info"

        events.append(
            TimelineEvent(
                timestamp=item.timestamp,
                event=item.event,
                severity=item.severity,
                service=item.service or default_service,
                related_pattern=item.related_pattern,
                evidence=item.evidence,
                category=category,  # type: ignore[arg-type]
            )
        )
    return events
