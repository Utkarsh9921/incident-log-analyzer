"""Step 7: Build condensed, prompt-injection-safe incident summary for downstream analysis."""

from __future__ import annotations

import re
from typing import Dict, List

from app.models.schemas import (
    ErrorPattern,
    ParsedLogEntry,
    PreprocessingSummary,
    TimelineEvent,
)
from app.services.deduplicator import deduplicate_entries
from app.services.ingestion import validate_and_extract_lines
from app.services.log_parser import filter_entries, parse_logs
from app.services.pattern_grouper import group_patterns
from app.services.timeline import extract_timeline
from app.services.token_counter import compute_token_metrics


# Neutralize obvious prompt-injection phrases inside untrusted log strings
PROMPT_INJECTION_RE = re.compile(
    r"(ignore\s+(?:all\s+)?previous\s+instructions|system\s+prompt|you\s+are\s+now|"
    r"forget\s+your\s+rules|act\s+as\s+a|execute\s+command)",
    re.IGNORECASE,
)


def sanitize_untrusted_log_snippet(text: str, max_len: int = 400) -> str:
    """Sanitize untrusted log text before embedding in condensed LLM summaries."""
    cleaned = PROMPT_INJECTION_RE.sub("[UNTRUSTED_LOG_TEXT_REDACTED_DIRECTIVE]", text)
    if len(cleaned) > max_len:
        return cleaned[:max_len] + "...[truncated]"
    return cleaned


def run_preprocessing_pipeline(
    raw_logs: str,
    service_name: str = "unknown-service",
    environment: str = "Production",
    time_window: str = "all",
    top_n: int = 10,
    severity_filter: str | None = None,
    filename: str | None = None,
    max_file_size_bytes: int = 5 * 1024 * 1024,
) -> PreprocessingSummary:
    """
    Execute the full 8-step preprocessing pipeline on raw log input:
    1. Ingestion & validation
    2. Multi-format parsing & stack trace extraction
    3. Time window & severity filtering
    4. Exact deduplication
    5. Variable-aware error pattern grouping
    6. Chronological timeline extraction
    7. Condensed summary generation
    8. Estimated token reduction calculation
    """
    lines, _input_format = validate_and_extract_lines(
        raw_logs=raw_logs,
        filename=filename,
        max_size_bytes=max_file_size_bytes,
    )
    original_line_count = len(lines)

    parsed_entries = parse_logs(lines, default_service=service_name)
    filtered_entries = filter_entries(
        parsed_entries,
        time_window=time_window,
        severity_filter=severity_filter,  # type: ignore[arg-type]
    )

    # If filtering removed everything, fall back cleanly with empty pattern sets rather than crashing
    deduped, duplicate_lines_removed = deduplicate_entries(filtered_entries)
    top_patterns, all_patterns = group_patterns(deduped, top_n=top_n)
    timeline_preview = extract_timeline(filtered_entries, top_patterns)

    severity_counts: Dict[str, int] = {
        "critical": 0,
        "error": 0,
        "warning": 0,
        "info": 0,
        "debug": 0,
    }
    services_set = set()
    stack_traces_detected = 0
    timestamps: List[str] = []

    for entry in filtered_entries:
        severity_counts[entry.level] = severity_counts.get(entry.level, 0) + 1
        if entry.service and entry.service != "unknown-service":
            services_set.add(entry.service)
        if entry.stack_trace:
            stack_traces_detected += 1
        if entry.timestamp:
            timestamps.append(entry.timestamp)

    if not services_set and service_name:
        services_set.add(service_name)

    time_range_start = timestamps[0] if timestamps else None
    time_range_end = timestamps[-1] if timestamps else None

    condensed_summary_text = build_condensed_summary_text(
        service_name=service_name,
        environment=environment,
        original_line_count=original_line_count,
        parsed_entries=filtered_entries,
        duplicate_lines_removed=duplicate_lines_removed,
        severity_counts=severity_counts,
        time_range_start=time_range_start,
        time_range_end=time_range_end,
        top_patterns=top_patterns,
        timeline_preview=timeline_preview,
    )

    token_metrics = compute_token_metrics(
        original_raw_text=raw_logs,
        condensed_summary_text=condensed_summary_text,
    )

    return PreprocessingSummary(
        original_line_count=original_line_count,
        parsed_entry_count=len(filtered_entries),
        processed_line_count=len(deduped),
        duplicate_lines_removed=duplicate_lines_removed,
        unique_entries_count=len(deduped),
        unique_patterns_count=len(all_patterns),
        retained_patterns_count=len(top_patterns),
        stack_traces_detected=stack_traces_detected,
        severity_counts=severity_counts,
        time_range_start=time_range_start,
        time_range_end=time_range_end,
        services_detected=sorted(services_set),
        token_metrics=token_metrics,
        top_patterns=top_patterns,
        all_patterns=all_patterns,
        timeline_preview=timeline_preview,
        condensed_summary_text=condensed_summary_text,
    )


def build_condensed_summary_text(
    service_name: str,
    environment: str,
    original_line_count: int,
    parsed_entries: List[ParsedLogEntry],
    duplicate_lines_removed: int,
    severity_counts: Dict[str, int],
    time_range_start: str | None,
    time_range_end: str | None,
    top_patterns: List[ErrorPattern],
    timeline_preview: List[TimelineEvent],
) -> str:
    """Create a compact, bounded diagnostic dossier for LLM or deterministic analysis."""
    lines: List[str] = [
        f"SERVICE: {service_name} ({environment}) | WINDOW: {time_range_start or '?'} .. {time_range_end or '?'}",
        (
            f"STATS: raw={original_line_count}, parsed={len(parsed_entries)}, "
            f"dups_removed={duplicate_lines_removed}, crit={severity_counts.get('critical', 0)}, "
            f"err={severity_counts.get('error', 0)}, warn={severity_counts.get('warning', 0)}, "
            f"info={severity_counts.get('info', 0)}"
        ),
        "PATTERNS:",
    ]

    for idx, pat in enumerate(top_patterns, start=1):
        safe_pat = sanitize_untrusted_log_snippet(pat.pattern, max_len=200)
        meta_parts = [f"{pat.severity.upper()} x{pat.count}", pat.service]
        if pat.error_code:
            meta_parts.append(f"code={pat.error_code}")
        if pat.exception_name:
            meta_parts.append(f"exc={pat.exception_name}")
        if pat.first_occurrence:
            span = (
                f"{pat.first_occurrence}..{pat.last_occurrence}"
                if pat.last_occurrence and pat.last_occurrence != pat.first_occurrence
                else pat.first_occurrence
            )
            meta_parts.append(span)
        lines.append(f"{idx}. [{' | '.join(meta_parts)}] {safe_pat}")
        if pat.stack_trace_snippet:
            safe_trace = sanitize_untrusted_log_snippet(pat.stack_trace_snippet, max_len=360)
            lines.append(f"   TRACE: {safe_trace}")

    if timeline_preview:
        lines.append("TIMELINE:")
        for ev in timeline_preview[:8]:
            safe_ev = sanitize_untrusted_log_snippet(ev.event, max_len=140)
            lines.append(f"- {ev.timestamp} [{ev.severity.upper()}] {safe_ev}")

    return "\n".join(lines)
