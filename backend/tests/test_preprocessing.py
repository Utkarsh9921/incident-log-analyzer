"""Tests for log ingestion, parsing, deduplication, grouping, timeline, and token reduction."""

from __future__ import annotations

import json
import pytest

from app.services.deduplicator import deduplicate_entries
from app.services.ingestion import LogIngestionError, validate_and_extract_lines
from app.services.log_parser import parse_logs
from app.services.pattern_grouper import group_patterns, normalize_message_pattern
from app.services.severity import classify_severity
from app.services.summarizer import run_preprocessing_pipeline
from app.services.timeline import extract_timeline
from app.services.token_counter import compute_token_metrics, estimate_tokens


def test_ingestion_rejects_empty_and_bad_extensions():
    with pytest.raises(LogIngestionError):
        validate_and_extract_lines("   \n  ")

    with pytest.raises(LogIngestionError) as exc_info:
        validate_and_extract_lines("hello", filename="malware.exe")
    assert exc_info.value.status_code == 415

    with pytest.raises(LogIngestionError):
        validate_and_extract_lines("{bad json", filename="broken.json")


def test_ingestion_parses_json_array_logs():
    payload = json.dumps(
        [
            {
                "timestamp": "2026-12-12T10:00:00Z",
                "level": "ERROR",
                "service": "orders-api",
                "message": "Database timeout",
                "status_code": 500,
            },
            {
                "timestamp": "2026-12-12T10:00:05Z",
                "level": "INFO",
                "service": "orders-api",
                "message": "Healthcheck ok",
            },
        ]
    )
    lines, fmt = validate_and_extract_lines(payload, filename="app.json")
    assert fmt == "json"
    assert len(lines) == 2

    parsed = parse_logs(lines)
    assert parsed[0].level == "error"
    assert parsed[0].service == "orders-api"
    assert parsed[0].error_code == "500"
    assert parsed[1].level == "info"


def test_python_traceback_and_nginx_parsing():
    raw = [
        '10.0.0.12 - - [12/Dec/2026:10:05:14 +0000] "GET /api/orders HTTP/1.1" 502 559 "-" "curl/8.0"',
        '2026/12/12 10:05:14 [error] 412#412: *1090 connect() failed (111: Connection refused) while connecting to upstream, client: 10.0.0.12, upstream: "http://10.0.2.14:8080/api/orders"',
        "2026-12-12 10:05:16,100 ERROR [billing-worker] (calc) Unhandled failure",
        "Traceback (most recent call last):",
        '  File "/app/calc.py", line 12, in compute',
        "    return 10 / count",
        "ZeroDivisionError: division by zero",
        "Some completely unstructured log message without timestamp",
    ]
    parsed = parse_logs(raw, default_service="fallback-svc")
    assert len(parsed) == 4
    assert parsed[0].log_format == "nginx"
    assert parsed[0].error_code == "502"
    assert parsed[1].log_format == "nginx"
    assert parsed[1].component == "upstream"
    assert parsed[2].exception_name == "ZeroDivisionError"
    assert parsed[2].stack_trace is not None
    assert "ZeroDivisionError: division by zero" in parsed[2].stack_trace
    assert parsed[3].log_format == "unstructured"


def test_deduplication_and_pattern_grouping():
    raw = [
        "2026-12-12 10:10:01 ERROR [checkout] Database connection timeout req-id=req-101 duration=5001ms",
        "2026-12-12 10:10:01 ERROR [checkout] Database connection timeout req-id=req-101 duration=5001ms",
        "2026-12-12 10:10:02 ERROR [checkout] Database connection timeout req-id=req-202 duration=5012ms",
        "2026-12-12 10:10:03 ERROR [checkout] Database connection timeout req-id=req-303 duration=5009ms",
        "2026-12-12 10:10:04 ERROR [checkout] Invalid coupon code status=400",
    ]
    parsed = parse_logs(raw)
    deduped, dup_removed = deduplicate_entries(parsed)
    assert dup_removed == 1
    assert len(deduped) == 4
    assert deduped[0].count == 2

    top_patterns, all_patterns = group_patterns(deduped, top_n=10)
    # The 4 timeout lines (1 exact dup + 2 ID/duration variants) must merge into 1 pattern (count=4),
    # while "Invalid coupon code" must remain a separate pattern (count=1).
    assert len(all_patterns) == 2
    assert top_patterns[0].count == 4
    assert top_patterns[0].first_occurrence == "2026-12-12 10:10:01"
    assert top_patterns[0].last_occurrence == "2026-12-12 10:10:03"
    assert "<ID>" in top_patterns[0].pattern
    assert "<DURATION>" in top_patterns[0].pattern


def test_normalize_preserves_http_codes_and_normalizes_ips_uuids():
    msg = "User 550e8400-e29b-41d4-a716-446655440000 from 192.168.1.44 failed status=502 after 250ms"
    norm = normalize_message_pattern(msg)
    assert "<UUID>" in norm
    assert "<IP>" in norm
    assert "<DURATION>" in norm
    assert "status=502" in norm


def test_severity_classification_not_everything_critical():
    assert classify_severity("INFO", "Fatal exception simulated") == "info"
    assert classify_severity(None, "ValueError: bad input", exception_name="ValueError") == "error"
    assert classify_severity(None, "Database connection pool exhausted") == "critical"
    assert classify_severity(None, "Slow query detected duration=1900ms") == "warning"


def test_timeline_and_token_reduction():
    lines = [
        "2026-12-12 10:00:00 INFO [svc] Starting worker",
    ] + [
        f"2026-12-12 10:00:{10 + i:02d} ERROR [svc] Timeout waiting for connection req-id=req-{1000+i}"
        for i in range(25)
    ] + [
        "2026-12-12 10:01:00 INFO [svc] Connection pool recovered and marked healthy"
    ]
    raw_text = "\n".join(lines)
    summary = run_preprocessing_pipeline(raw_logs=raw_text, service_name="svc", top_n=5)

    assert summary.original_line_count == 27
    assert summary.token_metrics.original_estimated_tokens > summary.token_metrics.condensed_estimated_tokens
    assert summary.token_metrics.token_reduction_percent > 30.0
    assert any(ev.category == "failure" for ev in summary.timeline_preview)
    assert any(ev.category == "recovery" for ev in summary.timeline_preview)

    # Direct token helper check
    assert estimate_tokens("") == 0
    tm = compute_token_metrics("a " * 100, "a " * 20)
    assert tm.token_reduction_percent > 70.0
