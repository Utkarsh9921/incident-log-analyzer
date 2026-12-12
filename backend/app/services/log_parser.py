"""Step 2: Multi-format log parser supporting timestamped logs, Python tracebacks, Nginx, JSON, and unstructured text."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from app.models.schemas import ParsedLogEntry, SeverityLevel
from app.services.severity import SEVERITY_RANK, classify_severity, normalize_explicit_level


# Common timestamp formats
ISO_TS_RE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d{1,6})?(?:Z|[+-]\d{2}:?\d{2})?)\s+(?P<rest>.*)$"
)
NGINX_ERR_RE = re.compile(
    r"^(?P<ts>\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2})\s+\[(?P<level>[a-zA-Z]+)\]\s+\d+#\d+:\s*(?:\*\d+\s+)?(?P<rest>.*)$"
)
NGINX_ACCESS_RE = re.compile(
    r'^(?P<ip>\d{1,3}(?:\.\d{1,3}){3})\s+\S+\s+\S+\s+\[(?P<ts>\d{2}/[A-Za-z]{3}/\d{4}:\d{2}:\d{2}:\d{2}\s+[+-]\d{4})\]\s+"(?P<method>[A-Z]+)\s+(?P<path>\S+)\s+[^"]+"\s+(?P<status>\d{3})\s+(?P<size>\d+)(?P<tail>.*)$'
)
SYSLOG_TS_RE = re.compile(
    r"^(?P<ts>[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})\s+(?P<host>[\w.-]+)\s+(?P<svc>[\w.-]+)(?:\[\d+\])?:\s+(?P<rest>.*)$"
)

LEVEL_PREFIX_RE = re.compile(
    r"^[\[\(]?(?P<level>CRITICAL|CRIT|FATAL|PANIC|EMERG|ALERT|ERROR|ERR|SEVERE|WARNING|WARN|INFO|NOTICE|DEBUG|TRACE)[\]\):]?\s+(?P<rest>.*)$",
    re.IGNORECASE,
)

SERVICE_BRACKET_RE = re.compile(
    r"^\[(?P<service>[a-zA-Z0-9_.-]+)(?:/(?P<component>[a-zA-Z0-9_.-]+))?\]\s*(?:\((?P<comp2>[a-zA-Z0-9_.-]+)\)\s*)?(?P<rest>.*)$"
)
KEYVAL_SERVICE_RE = re.compile(r"\b(?:service|svc|app)=([a-zA-Z0-9_.-]+)")
KEYVAL_COMP_RE = re.compile(r"\b(?:component|module|logger)=([a-zA-Z0-9_.-]+)")
EXCEPTION_RE = re.compile(r"\b([A-Za-z0-9_.]*(?:Error|Exception|Timeout|Failure|Interrupt))\b")
ERROR_CODE_RE = re.compile(
    r"\b(?:status(?:_code)?[=:\s]+|HTTP\s+|code[=:\s]+|err(?:or)?_code[=:\s]+)(\d{3,5}|[A-Z]+_\d+|[A-Z]{2,}_[A-Z0-9_]+)\b"
)

TRACEBACK_START_RE = re.compile(r"^Traceback \(most recent call last\):$")
TRACEBACK_FRAME_RE = re.compile(r'^\s+File\s+".+",\s+line\s+\d+,\s+in\s+.+$')
JAVA_STACK_FRAME_RE = re.compile(r"^\s+(?:at\s+[\w.$<>]+\([^)]*\)|Caused by:\s+.+|\.\.\.\s+\d+\s+more)$")


def parse_timestamp_to_epoch(ts_str: Optional[str]) -> Optional[float]:
    """Attempt to convert common log timestamp strings into UTC epoch seconds."""
    if not ts_str:
        return None
    cleaned = ts_str.strip().replace(",", ".")
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"

    formats = [
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S",
        "%Y/%m/%d %H:%M:%S",
        "%d/%b/%Y:%H:%M:%S %z",
    ]
    try:
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except ValueError:
        pass

    for fmt in formats:
        try:
            dt = datetime.strptime(cleaned, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.timestamp()
        except ValueError:
            continue

    # Syslog without year (use current year)
    try:
        year = datetime.now(timezone.utc).year
        dt = datetime.strptime(f"{year} {cleaned}", "%Y %b %d %H:%M:%S")
        dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except ValueError:
        return None


def parse_logs(
    lines: List[str],
    default_service: str = "unknown-service",
) -> List[ParsedLogEntry]:
    """
    Parse raw log lines into structured ParsedLogEntry objects,
    merging multi-line Python/Java stack traces into their parent log event.
    """
    entries: List[ParsedLogEntry] = []
    idx = 0
    total = len(lines)

    while idx < total:
        line = lines[idx]
        line_num = idx + 1

        # Case 1: Standalone Python Traceback block
        if TRACEBACK_START_RE.match(line.strip()):
            tb_lines, next_idx = _collect_python_traceback(lines, idx)
            tb_text = "\n".join(tb_lines)
            final_line = tb_lines[-1].strip() if tb_lines else "Traceback"
            exc_match = EXCEPTION_RE.search(final_line)
            exc_name = exc_match.group(1) if exc_match else "Exception"

            # Attach to preceding entry if it occurred right before traceback and lacks a trace
            if entries and not entries[-1].stack_trace and (
                entries[-1].level in {"error", "critical", "warning"}
                or "exception" in entries[-1].message.lower()
                or "error" in entries[-1].message.lower()
                or "failed" in entries[-1].message.lower()
            ):
                prev = entries[-1]
                prev.stack_trace = tb_text
                prev.raw_text = f"{prev.raw_text}\n{tb_text}"
                if not prev.exception_name:
                    prev.exception_name = exc_name
                if prev.log_format == "timestamped":
                    prev.log_format = "python_traceback"
            else:
                severity = classify_severity(None, final_line, exception_name=exc_name)
                entries.append(
                    ParsedLogEntry(
                        line_number=line_num,
                        raw_text=tb_text,
                        timestamp=entries[-1].timestamp if entries else None,
                        timestamp_epoch=entries[-1].timestamp_epoch if entries else None,
                        level=severity,
                        service=default_service,
                        component="runtime",
                        message=final_line,
                        exception_name=exc_name,
                        stack_trace=tb_text,
                        log_format="python_traceback",
                    )
                )
            idx = next_idx
            continue

        # Case 2: Indented stack trace continuation after an entry
        if entries and (
            TRACEBACK_FRAME_RE.match(line)
            or JAVA_STACK_FRAME_RE.match(line)
            or (line.startswith(("  ", "\t")) and entries[-1].stack_trace)
        ):
            prev = entries[-1]
            prev.stack_trace = f"{prev.stack_trace}\n{line}" if prev.stack_trace else line
            prev.raw_text = f"{prev.raw_text}\n{line}"
            if not prev.exception_name:
                exc_match = EXCEPTION_RE.search(line)
                if exc_match:
                    prev.exception_name = exc_match.group(1)
            idx += 1
            continue

        entry = _parse_single_line(line, line_num, default_service=default_service)
        entries.append(entry)
        idx += 1

    return entries


def filter_entries(
    entries: List[ParsedLogEntry],
    time_window: str = "all",
    severity_filter: Optional[SeverityLevel] = None,
) -> List[ParsedLogEntry]:
    """Filter parsed entries by relative time window (from latest timestamp) and optional severity."""
    filtered = entries

    if time_window != "all":
        epochs = [e.timestamp_epoch for e in entries if e.timestamp_epoch is not None]
        if epochs:
            max_epoch = max(epochs)
            window_seconds_map = {
                "15m": 15 * 60,
                "1h": 60 * 60,
                "6h": 6 * 60 * 60,
                "24h": 24 * 60 * 60,
            }
            delta = window_seconds_map.get(time_window)
            if delta is not None:
                cutoff = max_epoch - delta
                filtered = [
                    e for e in filtered
                    if e.timestamp_epoch is None or e.timestamp_epoch >= cutoff
                ]

    if severity_filter is not None:
        min_rank = SEVERITY_RANK.get(severity_filter, 1)
        filtered = [
            e for e in filtered
            if SEVERITY_RANK.get(e.level, 1) >= min_rank
        ]

    return filtered


def _collect_python_traceback(lines: List[str], start_idx: int) -> Tuple[List[str], int]:
    """Collect a complete Python traceback block starting at 'Traceback (most recent call last):'."""
    collected = [lines[start_idx]]
    idx = start_idx + 1
    total = len(lines)

    while idx < total:
        curr = lines[idx]
        stripped = curr.strip()
        # Indented frame or code line inside traceback
        if curr.startswith((" ", "\t")) or TRACEBACK_FRAME_RE.match(curr):
            collected.append(curr)
            idx += 1
            continue
        # Final exception line (e.g., ValueError: ..., psycopg2.OperationalError: ...)
        if stripped and not ISO_TS_RE.match(stripped) and not NGINX_ERR_RE.match(stripped) and not stripped.startswith("{"):
            collected.append(curr)
            idx += 1
            # Check for chained exceptions ("During handling of the above exception...")
            if idx < total and (
                "above exception" in stripped.lower()
                or "direct cause" in stripped.lower()
            ):
                continue
            break
        break

    return collected, idx


def _parse_single_line(line: str, line_num: int, default_service: str) -> ParsedLogEntry:
    """Parse an individual line across JSON, Nginx, timestamped, syslog, or unstructured formats."""
    stripped = line.strip()

    # 1. JSON log line
    if stripped.startswith("{") and stripped.endswith("}"):
        parsed_json = _try_parse_json_entry(stripped, line_num, default_service)
        if parsed_json is not None:
            return parsed_json

    # 2. Nginx error log
    nginx_err = NGINX_ERR_RE.match(stripped)
    if nginx_err:
        ts = nginx_err.group("ts")
        raw_lvl = nginx_err.group("level")
        msg = nginx_err.group("rest").strip()
        err_code = _extract_error_code(msg)
        exc = _extract_exception(msg)
        return ParsedLogEntry(
            line_number=line_num,
            raw_text=line,
            timestamp=ts,
            timestamp_epoch=parse_timestamp_to_epoch(ts),
            level=classify_severity(raw_lvl, msg, error_code=err_code, exception_name=exc),
            service="nginx" if default_service == "unknown-service" else default_service,
            component="upstream" if "upstream" in msg.lower() else "nginx-worker",
            message=msg,
            exception_name=exc,
            error_code=err_code,
            log_format="nginx",
        )

    # 3. Nginx access log
    nginx_acc = NGINX_ACCESS_RE.match(stripped)
    if nginx_acc:
        ts = nginx_acc.group("ts")
        status = nginx_acc.group("status")
        method = nginx_acc.group("method")
        path = nginx_acc.group("path")
        tail = nginx_acc.group("tail").strip()
        msg = f'{method} {path} -> HTTP {status} {tail}'.strip()
        status_int = int(status)
        explicit = "error" if status_int >= 500 else ("warning" if status_int >= 400 else "info")
        return ParsedLogEntry(
            line_number=line_num,
            raw_text=line,
            timestamp=ts,
            timestamp_epoch=parse_timestamp_to_epoch(ts),
            level=classify_severity(explicit, msg, error_code=status),
            service="nginx" if default_service == "unknown-service" else default_service,
            component="access-log",
            message=msg,
            error_code=status if status_int >= 400 else None,
            log_format="nginx",
        )

    # 4. Standard ISO/timestamped log
    iso_match = ISO_TS_RE.match(stripped)
    if iso_match:
        ts = iso_match.group("ts")
        rest = iso_match.group("rest").strip()
        return _parse_rest_fields(
            raw_line=line,
            line_num=line_num,
            ts=ts,
            rest=rest,
            default_service=default_service,
            log_format="timestamped",
        )

    # 5. Syslog format
    sys_match = SYSLOG_TS_RE.match(stripped)
    if sys_match:
        ts = sys_match.group("ts")
        svc = sys_match.group("svc")
        rest = sys_match.group("rest").strip()
        return _parse_rest_fields(
            raw_line=line,
            line_num=line_num,
            ts=ts,
            rest=rest,
            default_service=svc or default_service,
            log_format="syslog",
        )

    # 6. Unstructured line (may still start with [ERROR] or key=value)
    return _parse_rest_fields(
        raw_line=line,
        line_num=line_num,
        ts=None,
        rest=stripped,
        default_service=default_service,
        log_format="unstructured",
    )


def _parse_rest_fields(
    raw_line: str,
    line_num: int,
    ts: Optional[str],
    rest: str,
    default_service: str,
    log_format: str,
) -> ParsedLogEntry:
    """Extract level, service, component, error code, and exception from log body."""
    explicit_level: Optional[str] = None
    service: Optional[str] = None
    component: Optional[str] = None
    body = rest

    lvl_match = LEVEL_PREFIX_RE.match(body)
    if lvl_match:
        explicit_level = lvl_match.group("level")
        body = lvl_match.group("rest").strip()

    svc_match = SERVICE_BRACKET_RE.match(body)
    if svc_match:
        service = svc_match.group("service")
        component = svc_match.group("component") or svc_match.group("comp2")
        body = svc_match.group("rest").strip()
    else:
        kv_svc = KEYVAL_SERVICE_RE.search(body)
        if kv_svc:
            service = kv_svc.group(1)
        kv_comp = KEYVAL_COMP_RE.search(body)
        if kv_comp:
            component = kv_comp.group(1)

    # Sometimes level comes after [service]
    if explicit_level is None:
        lvl_match2 = LEVEL_PREFIX_RE.match(body)
        if lvl_match2:
            explicit_level = lvl_match2.group("level")
            body = lvl_match2.group("rest").strip()

    err_code = _extract_error_code(body)
    exc = _extract_exception(body)
    severity = classify_severity(explicit_level, body, error_code=err_code, exception_name=exc)

    return ParsedLogEntry(
        line_number=line_num,
        raw_text=raw_line,
        timestamp=ts,
        timestamp_epoch=parse_timestamp_to_epoch(ts),
        level=severity,
        service=service or default_service,
        component=component,
        message=body or raw_line.strip(),
        exception_name=exc,
        error_code=err_code,
        log_format=log_format,
    )


def _try_parse_json_entry(text: str, line_num: int, default_service: str) -> Optional[ParsedLogEntry]:
    """Parse a JSON object log line."""
    try:
        data: Dict[str, object] = json.loads(text)
    except json.JSONDecodeError:
        return None

    if not isinstance(data, dict):
        return None

    ts_val = data.get("timestamp") or data.get("ts") or data.get("time") or data.get("@timestamp")
    ts = str(ts_val) if ts_val is not None else None

    raw_lvl = data.get("level") or data.get("severity") or data.get("lvl")
    raw_lvl_str = str(raw_lvl) if raw_lvl is not None else None

    svc_val = data.get("service") or data.get("app") or data.get("service_name")
    service = str(svc_val) if svc_val is not None else default_service

    comp_val = data.get("component") or data.get("module") or data.get("logger")
    component = str(comp_val) if comp_val is not None else None

    msg_val = data.get("message") or data.get("msg") or data.get("event") or data.get("error")
    message = str(msg_val) if msg_val is not None else text

    exc_val = data.get("exception") or data.get("exception_name") or data.get("error_type")
    exc = str(exc_val) if exc_val is not None else _extract_exception(message)

    code_val = data.get("error_code") or data.get("status") or data.get("status_code") or data.get("code")
    err_code = str(code_val) if code_val is not None else _extract_error_code(message)

    trace_val = data.get("stack_trace") or data.get("traceback") or data.get("stack")
    stack_trace = str(trace_val) if trace_val is not None else None

    severity = classify_severity(raw_lvl_str, message, error_code=err_code, exception_name=exc)

    return ParsedLogEntry(
        line_number=line_num,
        raw_text=text,
        timestamp=ts,
        timestamp_epoch=parse_timestamp_to_epoch(ts),
        level=severity,
        service=service,
        component=component,
        message=message,
        exception_name=exc,
        error_code=err_code,
        stack_trace=stack_trace,
        log_format="json",
    )


def _extract_error_code(text: str) -> Optional[str]:
    match = ERROR_CODE_RE.search(text)
    if match:
        return match.group(1)
    # Also detect standalone HTTP status codes like "HTTP 503" or "502 Bad Gateway"
    http_match = re.search(r"\b(429|500|502|503|504)\b", text)
    return http_match.group(1) if http_match else None


def _extract_exception(text: str) -> Optional[str]:
    match = EXCEPTION_RE.search(text)
    return match.group(1) if match else None
