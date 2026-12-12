"""Step 5: Severity classification respecting original log level with careful rule-based fallback."""

from __future__ import annotations

import re
from typing import Optional

from app.models.schemas import SeverityLevel


LEVEL_ALIASES = {
    "CRITICAL": "critical",
    "CRIT": "critical",
    "FATAL": "critical",
    "PANIC": "critical",
    "EMERG": "critical",
    "ALERT": "critical",
    "ERROR": "error",
    "ERR": "error",
    "SEVERE": "error",
    "WARNING": "warning",
    "WARN": "warning",
    "INFO": "info",
    "NOTICE": "info",
    "DEBUG": "debug",
    "TRACE": "debug",
}

SEVERITY_RANK = {
    "critical": 5,
    "error": 4,
    "warning": 3,
    "info": 2,
    "debug": 1,
}

CRITICAL_PATTERNS = re.compile(
    r"(oomkilled|out of memory|connection pool exhausted|pool exhausted|"
    r"service unavailable|crashloopbackoff|startup failed|failed to start|"
    r"fatal|panic|cannot bind|missing required env|database unreachable|"
    r"circuit breaker open|readiness probe failed.*shutdown|shutting down due to)",
    re.IGNORECASE,
)

ERROR_PATTERNS = re.compile(
    r"(traceback|exception|timed out|timeout|connection refused|upstream.*failed|"
    r"bad gateway|gateway timeout|broken pipe|reset by peer|unauthorized|"
    r"permission denied|failed to|unhandled|http/\d\.\d\"\s*5\d\d|\b50[0234]\b|"
    r"status[=:\s]+5\d\d)",
    re.IGNORECASE,
)

WARNING_PATTERNS = re.compile(
    r"(retry|retrying|backoff|rate limit|too many requests|\b429\b|slow query|"
    r"latency.*high|degraded|threshold|near capacity|pool utilization|"
    r"deprecated|timeout approaching|http/\d\.\d\"\s*429|\b4\d\d\b)",
    re.IGNORECASE,
)

DEBUG_PATTERNS = re.compile(r"(\[debug\]|\btrace\b|entering method|cache hit)", re.IGNORECASE)


def normalize_explicit_level(raw_level: Optional[str]) -> Optional[SeverityLevel]:
    """Map raw log level strings to canonical SeverityLevel if recognized."""
    if not raw_level:
        return None
    cleaned = raw_level.strip().upper().strip("[]():")
    return LEVEL_ALIASES.get(cleaned)  # type: ignore[return-value]


def classify_severity(
    explicit_level: Optional[str],
    message: str,
    error_code: Optional[str] = None,
    exception_name: Optional[str] = None,
) -> SeverityLevel:
    """
    Determine severity for a log entry.

    Uses explicit level when present; otherwise applies conservative rule-based inference
    without blindly marking every exception as critical.
    """
    canonical = normalize_explicit_level(explicit_level)
    if canonical is not None:
        return canonical

    combined = f"{message} {error_code or ''} {exception_name or ''}"

    if CRITICAL_PATTERNS.search(combined):
        return "critical"

    if error_code and error_code.isdigit():
        code_num = int(error_code)
        if code_num in {502, 503, 504}:
            return "error"
        if 500 <= code_num < 600:
            return "error"
        if code_num == 429:
            return "warning"

    if ERROR_PATTERNS.search(combined):
        return "error"

    if exception_name:
        # Single exceptions default to error unless critical keywords appeared above
        return "error"

    if WARNING_PATTERNS.search(combined):
        return "warning"

    if DEBUG_PATTERNS.search(combined):
        return "debug"

    return "info"
