"""Step 4: Intelligent normalization and grouping of similar error/event patterns."""

from __future__ import annotations

import hashlib
import re
from collections import OrderedDict
from typing import List, Optional, Tuple

from app.models.schemas import DeduplicatedEntry, ErrorPattern
from app.services.severity import SEVERITY_RANK


UUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
IPV4_PORT_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d{1,5})?\b")
REQ_ID_RE = re.compile(
    r"\b(?:req|request|trace|span|corr|correlation|txn|session|job|worker|conn|pod)[-_]?id[=:\s]+([a-zA-Z0-9._-]+)",
    re.IGNORECASE,
)
PREFIXED_ID_RE = re.compile(r"\b(?:req|trace|span|txn|usr|cust|order|pod)-[a-zA-Z0-9]{4,}\b", re.IGNORECASE)
INLINE_TS_RE = re.compile(
    r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d{1,6})?(?:Z|[+-]\d{2}:?\d{2})?\b|\b\d{2}:\d{2}:\d{2}(?:[.,]\d{1,3})?\b"
)
DURATION_RE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:ms|s|sec|secs|seconds|us|ns)\b", re.IGNORECASE)
HEX_RE = re.compile(r"\b0x[0-9a-fA-F]+\b")
# Keep HTTP status codes and error codes intact, normalize other standalone numbers >= 2 digits or isolated numbers after '=' / '#'
KEYVAL_NUM_RE = re.compile(r"([=:#]\s*)\d+(?:\.\d+)?\b")
CLIENT_IP_NGINX_RE = re.compile(r"(client:\s*)(?:\d{1,3}\.){3}\d{1,3}")


def normalize_message_pattern(message: str) -> str:
    """
    Normalize variable values (UUIDs, IPs, request IDs, inline timestamps, durations, hex, IDs)
    while preserving error codes, exception names, HTTP status codes, and semantic structure.
    """
    text = message.strip()
    text = UUID_RE.sub("<UUID>", text)
    text = CLIENT_IP_NGINX_RE.sub(r"\1<IP>", text)
    text = INLINE_TS_RE.sub("<TIMESTAMP>", text)
    text = REQ_ID_RE.sub(lambda m: m.group(0).replace(m.group(1), "<ID>"), text)
    text = PREFIXED_ID_RE.sub("<ID>", text)
    text = DURATION_RE.sub("<DURATION>", text)
    text = HEX_RE.sub("<HEX>", text)
    text = IPV4_PORT_RE.sub("<IP>", text)

    # Normalize numeric identifiers in key=123 / #123 while keeping HTTP 4xx/5xx and status=502 etc.
    def _replace_kv_num(match: re.Match[str]) -> str:
        prefix = match.group(1)
        full = match.group(0)
        start = match.start()
        context = text[max(0, start - 12):start].lower()
        if any(tok in context for tok in ("status", "http", "code", "err")):
            return full
        return f"{prefix}<NUM>"

    text = KEYVAL_NUM_RE.sub(_replace_kv_num, text)
    # Normalize ratios like 17/20 or 1/5 and standalone numeric counts before unit nouns
    text = re.sub(r"\b\d+/\d+\b", "<RATIO>", text)
    text = re.sub(
        r"\b\d+\s+(?=(?:requests|connections|attempts|retries|items|workers|peers|active|queued|pending)\b)",
        "<NUM> ",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"\s+", " ", text).strip()
    return text


def group_patterns(
    deduped_entries: List[DeduplicatedEntry],
    top_n: int = 10,
) -> Tuple[List[ErrorPattern], List[ErrorPattern]]:
    """
    Group deduplicated entries into normalized patterns.

    Uses (severity, service, exception_name, error_code, normalized_message) as the grouping key
    so unrelated errors with similar phrasing are not merged.

    Returns (top_patterns, all_patterns).
    """
    groups: "OrderedDict[Tuple[str, str, str, str, str], ErrorPattern]" = OrderedDict()

    for item in deduped_entries:
        entry = item.entry
        norm_msg = normalize_message_pattern(entry.message)
        service = entry.service or "unknown-service"
        exc = entry.exception_name or ""
        err_code = entry.error_code or ""
        key = (entry.level, service.lower(), exc, err_code, norm_msg)

        if key not in groups:
            pattern_hash = hashlib.sha1("|".join(key).encode("utf-8")).hexdigest()[:10]
            stack_snippet = _shorten_stack_trace(entry.stack_trace)
            groups[key] = ErrorPattern(
                pattern_id=f"pat-{pattern_hash}",
                pattern=norm_msg,
                severity=entry.level,
                count=item.count,
                first_occurrence=item.first_occurrence,
                last_occurrence=item.last_occurrence,
                service=service,
                component=entry.component,
                exception_name=entry.exception_name,
                error_code=entry.error_code,
                sample_log=entry.raw_text[:800],
                stack_trace_snippet=stack_snippet,
                timestamps=list(item.timestamps[:25]),
            )
        else:
            pat = groups[key]
            pat.count += item.count
            if item.first_occurrence and (
                pat.first_occurrence is None or item.first_occurrence < pat.first_occurrence
            ):
                pat.first_occurrence = item.first_occurrence
            if item.last_occurrence and (
                pat.last_occurrence is None or item.last_occurrence > pat.last_occurrence
            ):
                pat.last_occurrence = item.last_occurrence
            for ts in item.timestamps:
                if len(pat.timestamps) < 25 and ts not in pat.timestamps:
                    pat.timestamps.append(ts)
            if not pat.stack_trace_snippet and entry.stack_trace:
                pat.stack_trace_snippet = _shorten_stack_trace(entry.stack_trace)

    all_patterns = list(groups.values())
    all_patterns.sort(
        key=lambda p: (
            SEVERITY_RANK.get(p.severity, 1),
            1 if p.stack_trace_snippet else 0,
            p.count,
        ),
        reverse=True,
    )

    top_patterns = select_significant_patterns(all_patterns, top_n=top_n)
    return top_patterns, all_patterns


def select_significant_patterns(patterns: List[ErrorPattern], top_n: int) -> List[ErrorPattern]:
    """
    Select Top N significant patterns while ensuring rare critical/error patterns
    are not drowned out by high-frequency info/debug patterns.
    """
    if len(patterns) <= top_n:
        return patterns

    # Prioritize critical & error patterns first, including rare ones
    critical_and_errors = [p for p in patterns if p.severity in {"critical", "error"}]
    warnings = [p for p in patterns if p.severity == "warning"]
    others = [p for p in patterns if p.severity in {"info", "debug"}]

    selected: List[ErrorPattern] = []
    # Reserve slots for rare criticals/errors if many exist
    for bucket in (critical_and_errors, warnings, others):
        for pat in bucket:
            if len(selected) >= top_n:
                break
            selected.append(pat)
        if len(selected) >= top_n:
            break

    return selected


def _shorten_stack_trace(stack_trace: Optional[str], max_lines: int = 8) -> Optional[str]:
    if not stack_trace:
        return None
    lines = [line.rstrip() for line in stack_trace.splitlines() if line.strip()]
    if len(lines) <= max_lines:
        return "\n".join(lines)
    # Keep header + first 2 frames + last 4 lines (root exception & deepest frames)
    head = lines[:3]
    tail = lines[-(max_lines - 3):]
    return "\n".join(head + ["  ... [truncated stack frames] ..."] + tail)
