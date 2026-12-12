"""Step 6: Chronological incident timeline extraction prioritizing failures, spikes, and recovery events."""

from __future__ import annotations

import re
from typing import Dict, List, Set

from app.models.schemas import ErrorPattern, ParsedLogEntry, TimelineEvent


RECOVERY_RE = re.compile(
    r"(recovered|recovery|restored|healthy|healthcheck passed|connection re-established|back online|resolved|circuit breaker closed)",
    re.IGNORECASE,
)
SPIKE_OR_DEGRADATION_RE = re.compile(
    r"(degraded|slow query|pool utilization|timeout|rate limit|429|backoff|retrying|high latency|502|503|504)",
    re.IGNORECASE,
)
DEPLOYMENT_OR_CONFIG_RE = re.compile(
    r"(deploy|deployment|config|configuration|env|environment variable|startup|started|shutting down|oom|exit code)",
    re.IGNORECASE,
)


def extract_timeline(
    entries: List[ParsedLogEntry],
    patterns: List[ErrorPattern],
    max_events: int = 25,
) -> List[TimelineEvent]:
    """
    Build a chronological timeline of important incident milestones without fabricating timestamps.

    Prioritizes:
    - First observed failure
    - First occurrence of each significant error/critical pattern
    - Deployment / config / startup errors
    - Recovery / health restoration events
    - High-frequency error spikes
    """
    events: List[TimelineEvent] = []
    seen_keys: Set[str] = set()

    # Map normalized message or error pattern to pattern metadata
    pattern_by_sample: Dict[str, ErrorPattern] = {}
    for pat in patterns:
        pattern_by_sample[pat.sample_log.splitlines()[0].strip()] = pat

    # Sort entries chronologically when epochs exist, keeping original relative order otherwise
    ordered_entries = sorted(
        entries,
        key=lambda e: (0 if e.timestamp_epoch is not None else 1, e.timestamp_epoch or 0.0, e.line_number),
    )

    first_failure_added = False
    seen_pattern_ids: Set[str] = set()

    for entry in ordered_entries:
        ts = entry.timestamp or f"Line {entry.line_number}"
        msg_lower = entry.message.lower()
        first_raw = entry.raw_text.splitlines()[0].strip()
        matched_pat = pattern_by_sample.get(first_raw)

        is_recovery = bool(RECOVERY_RE.search(entry.message))
        is_deploy_cfg = bool(DEPLOYMENT_OR_CONFIG_RE.search(entry.message))
        is_degradation = bool(SPIKE_OR_DEGRADATION_RE.search(entry.message))

        include = False
        category: str = "info"

        if is_recovery:
            include = True
            category = "recovery"
        elif entry.level in {"critical", "error"}:
            if not first_failure_added:
                include = True
                category = "failure"
                first_failure_added = True
            elif matched_pat and matched_pat.pattern_id not in seen_pattern_ids:
                include = True
                category = "failure"
                seen_pattern_ids.add(matched_pat.pattern_id)
            elif is_deploy_cfg:
                include = True
                category = "failure"
        elif entry.level == "warning" and (is_degradation or is_deploy_cfg):
            key = f"warn:{entry.service}:{entry.message[:60]}"
            if key not in seen_keys:
                include = True
                category = "degradation"
                seen_keys.add(key)
        elif entry.level == "info" and is_deploy_cfg:
            key = f"info:{entry.service}:{entry.message[:60]}"
            if key not in seen_keys:
                include = True
                category = "info"
                seen_keys.add(key)

        if not include:
            continue

        dedup_event_key = f"{ts}|{entry.level}|{entry.message[:80]}"
        if dedup_event_key in seen_keys:
            continue
        seen_keys.add(dedup_event_key)

        events.append(
            TimelineEvent(
                timestamp=ts,
                event=_summarize_event_line(entry),
                severity=entry.level,
                service=entry.service or "unknown-service",
                component=entry.component,
                related_pattern=matched_pat.pattern if matched_pat else None,
                evidence=entry.message[:260],
                category=category,  # type: ignore[arg-type]
            )
        )

    # Also highlight high-count pattern spikes if timeline is still compact
    for pat in patterns:
        if pat.count >= 3 and pat.severity in {"critical", "error", "warning"}:
            spike_ts = pat.last_occurrence or pat.first_occurrence or "Unknown time"
            spike_key = f"spike:{pat.pattern_id}"
            if spike_key not in seen_keys and pat.last_occurrence and pat.first_occurrence != pat.last_occurrence:
                seen_keys.add(spike_key)
                events.append(
                    TimelineEvent(
                        timestamp=spike_ts,
                        event=f"Repeated pattern occurred {pat.count}x ({pat.first_occurrence} -> {pat.last_occurrence}): {pat.pattern[:110]}",
                        severity=pat.severity,
                        service=pat.service,
                        component=pat.component,
                        related_pattern=pat.pattern,
                        evidence=pat.sample_log[:220],
                        category="spike",
                    )
                )

    events.sort(key=lambda ev: ev.timestamp)
    return events[:max_events]


def _summarize_event_line(entry: ParsedLogEntry) -> str:
    if entry.exception_name and entry.exception_name not in entry.message:
        return f"{entry.exception_name}: {entry.message[:160]}"
    return entry.message[:180]
