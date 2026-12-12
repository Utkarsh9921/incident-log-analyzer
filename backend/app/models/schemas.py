"""Pydantic schemas for request validation, preprocessing output, LLM response, and API payloads."""

from __future__ import annotations

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


SeverityLevel = Literal["critical", "error", "warning", "info", "debug"]
AnalysisModeRequest = Literal["auto", "ai", "demo"]
EnvironmentType = Literal["Production", "Staging", "Development"]
TimeWindowType = Literal["all", "15m", "1h", "6h", "24h"]
PriorityLevel = Literal["high", "medium", "low"]


class AnalyzeRequest(BaseModel):
    """Input payload for preprocessing and incident analysis."""

    raw_logs: str = Field(..., description="Raw log text or JSON log payload")
    service_name: str = Field(default="unknown-service", max_length=100)
    environment: EnvironmentType = Field(default="Production")
    time_window: TimeWindowType = Field(default="all")
    top_n: int = Field(default=10, ge=1, le=50)
    severity_filter: Optional[SeverityLevel] = Field(default=None)
    analysis_mode: AnalysisModeRequest = Field(default="auto")
    source_filename: Optional[str] = Field(default=None, max_length=255)
    save_history: bool = Field(default=True)

    @field_validator("raw_logs")
    @classmethod
    def validate_raw_logs_not_empty(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Log input cannot be empty.")
        return value

    @field_validator("service_name")
    @classmethod
    def normalize_service_name(cls, value: str) -> str:
        cleaned = value.strip()
        return cleaned if cleaned else "unknown-service"


class ParsedLogEntry(BaseModel):
    """Structured representation of a single parsed log event (possibly multi-line with stack trace)."""

    line_number: int
    raw_text: str
    timestamp: Optional[str] = None
    timestamp_epoch: Optional[float] = None
    level: SeverityLevel = "info"
    service: Optional[str] = None
    component: Optional[str] = None
    message: str
    exception_name: Optional[str] = None
    error_code: Optional[str] = None
    stack_trace: Optional[str] = None
    log_format: str = "unstructured"


class DeduplicatedEntry(BaseModel):
    """Represents exact-duplicate collapsed log entries while preserving occurrence metadata."""

    entry: ParsedLogEntry
    count: int = 1
    first_occurrence: Optional[str] = None
    last_occurrence: Optional[str] = None
    timestamps: List[str] = Field(default_factory=list)


class ErrorPattern(BaseModel):
    """Grouped error/warning/event pattern normalized across variable IDs, IPs, and durations."""

    pattern_id: str
    pattern: str
    severity: SeverityLevel
    count: int
    first_occurrence: Optional[str] = None
    last_occurrence: Optional[str] = None
    service: str = "unknown"
    component: Optional[str] = None
    exception_name: Optional[str] = None
    error_code: Optional[str] = None
    sample_log: str
    stack_trace_snippet: Optional[str] = None
    timestamps: List[str] = Field(default_factory=list)


class TimelineEvent(BaseModel):
    """Chronological event extracted from preprocessed logs or synthesized by analysis."""

    timestamp: str
    event: str
    severity: SeverityLevel
    service: str = "unknown"
    component: Optional[str] = None
    related_pattern: Optional[str] = None
    evidence: str = ""
    category: Literal["failure", "spike", "degradation", "recovery", "info"] = "info"


class TokenMetrics(BaseModel):
    """Estimated preprocessing token reduction and optional actual LLM provider usage."""

    original_estimated_tokens: int
    condensed_estimated_tokens: int
    token_reduction_percent: float
    estimation_method: str = (
        "Estimated using regex token splitting + ~4-char subword approximation (non-provider estimate)"
    )
    actual_provider_prompt_tokens: Optional[int] = None
    actual_provider_completion_tokens: Optional[int] = None
    actual_provider_total_tokens: Optional[int] = None


class PreprocessingSummary(BaseModel):
    """Complete output of the backend preprocessing pipeline."""

    original_line_count: int
    parsed_entry_count: int
    processed_line_count: int
    duplicate_lines_removed: int
    unique_entries_count: int
    unique_patterns_count: int
    retained_patterns_count: int
    stack_traces_detected: int
    severity_counts: Dict[str, int]
    time_range_start: Optional[str] = None
    time_range_end: Optional[str] = None
    services_detected: List[str] = Field(default_factory=list)
    token_metrics: TokenMetrics
    top_patterns: List[ErrorPattern] = Field(default_factory=list)
    all_patterns: List[ErrorPattern] = Field(default_factory=list)
    timeline_preview: List[TimelineEvent] = Field(default_factory=list)
    condensed_summary_text: str


class LLMTimelineItem(BaseModel):
    """Timeline entry returned by the LLM or rule-based engine."""

    timestamp: str
    event: str
    severity: SeverityLevel = "info"
    evidence: str = ""
    service: Optional[str] = None
    related_pattern: Optional[str] = None


class RootCauseHypothesis(BaseModel):
    """Ranked root cause hypothesis with supporting log evidence and verification plan."""

    rank: int = Field(..., ge=1)
    title: str
    explanation: str
    confidence: int = Field(..., ge=0, le=100)
    confidence_basis: str = "AI-estimated confidence (not a statistically validated probability)"
    supporting_evidence: List[str] = Field(default_factory=list)
    related_timestamps: List[str] = Field(default_factory=list)
    affected_components: List[str] = Field(default_factory=list)
    why_plausible: str = ""
    verification_steps: List[str] = Field(default_factory=list)
    alternative_explanation: str = ""


class DebuggingStep(BaseModel):
    """Actionable debugging recommendation for the on-call engineer."""

    priority: PriorityLevel = "medium"
    action: str
    reason: str
    expected_result: str


class LLMAnalysisPayload(BaseModel):
    """Strict JSON contract expected from the LLM (and mirrored by the rule engine)."""

    incident_summary: str
    overall_severity: SeverityLevel = "error"
    timeline: List[LLMTimelineItem] = Field(default_factory=list)
    root_cause_hypotheses: List[RootCauseHypothesis] = Field(default_factory=list)
    next_debugging_steps: List[DebuggingStep] = Field(default_factory=list)


class AnalysisResponse(BaseModel):
    """Full response returned by /api/analyze."""

    incident_id: str
    incident_title: str
    service_name: str
    environment: EnvironmentType
    analysis_mode_used: Literal["ai", "demo_rule_based"]
    mode_label: str
    is_ai_generated: bool
    overall_severity: SeverityLevel
    status: Literal["completed", "completed_with_fallback"] = "completed"
    analysis_duration_ms: float
    preprocessing: PreprocessingSummary
    incident_summary: str
    timeline: List[TimelineEvent]
    root_cause_hypotheses: List[RootCauseHypothesis]
    next_debugging_steps: List[DebuggingStep]
    warnings_or_notes: List[str] = Field(default_factory=list)
    created_at: str


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    app_name: str
    version: str
    configured_mode: str
    has_gemini_api_key: bool
    gemini_model: str
    database_ready: bool


class SampleMetadata(BaseModel):
    """Metadata for a built-in sample incident dataset."""

    id: str
    title: str
    service_name: str
    environment: EnvironmentType
    description: str
    expected_severity: SeverityLevel
    planted_root_cause: str
    line_count: int
    file_size_bytes: int


class SampleDetail(SampleMetadata):
    """Sample metadata together with raw log content."""

    raw_logs: str


class HistoryItem(BaseModel):
    """Summary entry for stored incident history."""

    incident_id: str
    incident_title: str
    service_name: str
    environment: EnvironmentType
    overall_severity: SeverityLevel
    analysis_mode_used: str
    original_line_count: int
    unique_patterns_count: int
    token_reduction_percent: float
    top_hypothesis_title: Optional[str] = None
    created_at: str
