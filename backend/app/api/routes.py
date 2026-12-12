"""FastAPI REST API routes for preprocessing, analysis, samples, health, and history."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from app.config import Settings, get_settings
from app.models.schemas import (
    AnalysisModeRequest,
    AnalysisResponse,
    AnalyzeRequest,
    EnvironmentType,
    HealthResponse,
    HistoryItem,
    PreprocessingSummary,
    SampleDetail,
    SampleMetadata,
    SeverityLevel,
    TimeWindowType,
)
from app.services.analyzer_orchestrator import execute_incident_analysis
from app.services.history_store import HistoryStore
from app.services.ingestion import LogIngestionError, decode_uploaded_bytes
from app.services.llm_analyzer import LLMAnalysisError
from app.services.sample_loader import get_sample, list_samples
from app.services.summarizer import run_preprocessing_pipeline


router = APIRouter(prefix="/api", tags=["incident-analyzer"])


def get_history_store(settings: Settings = Depends(get_settings)) -> HistoryStore:
    return HistoryStore(settings.database_path)


@router.get("/health", response_model=HealthResponse)
def health_check(
    settings: Settings = Depends(get_settings),
    history_store: HistoryStore = Depends(get_history_store),
) -> HealthResponse:
    """Return backend health, configured mode, and SQLite readiness."""
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=settings.app_version,
        configured_mode=settings.effective_default_mode,
        has_gemini_api_key=settings.has_api_key,
        gemini_model=settings.gemini_model,
        database_ready=history_store.is_ready(),
    )


@router.post("/preprocess", response_model=PreprocessingSummary)
def preprocess_logs(
    request: AnalyzeRequest,
    settings: Settings = Depends(get_settings),
) -> PreprocessingSummary:
    """Run deterministic log preprocessing without invoking an LLM."""
    try:
        return run_preprocessing_pipeline(
            raw_logs=request.raw_logs,
            service_name=request.service_name,
            environment=request.environment,
            time_window=request.time_window,
            top_n=request.top_n,
            severity_filter=request.severity_filter,
            filename=request.source_filename,
            max_file_size_bytes=settings.max_file_size_bytes,
        )
    except LogIngestionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post("/preprocess/upload", response_model=PreprocessingSummary)
async def preprocess_uploaded_file(
    file: UploadFile = File(...),
    service_name: str = Form("unknown-service"),
    environment: EnvironmentType = Form("Production"),
    time_window: TimeWindowType = Form("all"),
    top_n: int = Form(10),
    severity_filter: Optional[SeverityLevel] = Form(None),
    settings: Settings = Depends(get_settings),
) -> PreprocessingSummary:
    """Validate and preprocess an uploaded .log, .txt, or .json file."""
    try:
        content = await file.read()
        _lines, _fmt, decoded_text = decode_uploaded_bytes(
            content=content,
            filename=file.filename or "",
            max_size_bytes=settings.max_file_size_bytes,
        )
        return run_preprocessing_pipeline(
            raw_logs=decoded_text,
            service_name=service_name,
            environment=environment,
            time_window=time_window,
            top_n=top_n,
            severity_filter=severity_filter,
            filename=file.filename,
            max_file_size_bytes=settings.max_file_size_bytes,
        )
    except LogIngestionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post("/analyze", response_model=AnalysisResponse)
async def analyze_incident(
    request: AnalyzeRequest,
    settings: Settings = Depends(get_settings),
    history_store: HistoryStore = Depends(get_history_store),
) -> AnalysisResponse:
    """Preprocess raw logs and perform AI or rule-based incident root cause analysis."""
    try:
        return await execute_incident_analysis(
            request=request,
            settings=settings,
            history_store=history_store,
        )
    except LogIngestionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except LLMAnalysisError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/analyze/upload", response_model=AnalysisResponse)
async def analyze_uploaded_incident(
    file: UploadFile = File(...),
    service_name: str = Form("unknown-service"),
    environment: EnvironmentType = Form("Production"),
    time_window: TimeWindowType = Form("all"),
    top_n: int = Form(10),
    severity_filter: Optional[SeverityLevel] = Form(None),
    analysis_mode: AnalysisModeRequest = Form("auto"),
    save_history: bool = Form(True),
    settings: Settings = Depends(get_settings),
    history_store: HistoryStore = Depends(get_history_store),
) -> AnalysisResponse:
    """Upload a log file (.log, .txt, .json) and execute full incident analysis."""
    try:
        content = await file.read()
        _lines, _fmt, decoded_text = decode_uploaded_bytes(
            content=content,
            filename=file.filename or "",
            max_size_bytes=settings.max_file_size_bytes,
        )
        req = AnalyzeRequest(
            raw_logs=decoded_text,
            service_name=service_name,
            environment=environment,
            time_window=time_window,
            top_n=top_n,
            severity_filter=severity_filter,
            analysis_mode=analysis_mode,
            source_filename=file.filename,
            save_history=save_history,
        )
        return await execute_incident_analysis(
            request=req,
            settings=settings,
            history_store=history_store,
        )
    except LogIngestionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except LLMAnalysisError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/samples", response_model=List[SampleMetadata])
def get_available_samples() -> List[SampleMetadata]:
    """List built-in realistic sample incident log datasets."""
    return list_samples()


@router.get("/samples/{sample_id}", response_model=SampleDetail)
def get_sample_by_id(sample_id: str) -> SampleDetail:
    """Fetch a sample incident dataset including its raw logs."""
    sample = get_sample(sample_id)
    if sample is None:
        raise HTTPException(status_code=404, detail=f"Sample dataset '{sample_id}' not found.")
    return sample


@router.get("/history", response_model=List[HistoryItem])
def get_analysis_history(
    limit: int = 50,
    history_store: HistoryStore = Depends(get_history_store),
) -> List[HistoryItem]:
    """List previously stored incident analyses from SQLite."""
    return history_store.list_history(limit=min(max(limit, 1), 100))


@router.get("/history/patterns")
def get_recurring_patterns(
    limit: int = 15,
    history_store: HistoryStore = Depends(get_history_store),
) -> List[Dict[str, Any]]:
    """Return error/warning patterns that recur across stored incident analyses."""
    return history_store.get_recurring_patterns(limit=min(max(limit, 1), 50))


@router.get("/history/{incident_id}", response_model=AnalysisResponse)
def get_history_item(
    incident_id: str,
    history_store: HistoryStore = Depends(get_history_store),
) -> AnalysisResponse:
    """Retrieve a full stored incident analysis by ID."""
    item = history_store.get_by_id(incident_id)
    if item is None:
        raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' not found.")
    return item


@router.delete("/history/{incident_id}")
def delete_history_item(
    incident_id: str,
    history_store: HistoryStore = Depends(get_history_store),
) -> Dict[str, str]:
    """Delete a stored incident analysis by ID."""
    deleted = history_store.delete_by_id(incident_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' not found.")
    return {"status": "deleted", "incident_id": incident_id}
