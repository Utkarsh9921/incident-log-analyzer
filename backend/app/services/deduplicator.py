"""Step 3: Exact-duplicate log entry deduplication preserving occurrence counts and timestamps."""

from __future__ import annotations

from collections import OrderedDict
from typing import Dict, List, Tuple

from app.models.schemas import DeduplicatedEntry, ParsedLogEntry


def deduplicate_entries(entries: List[ParsedLogEntry]) -> Tuple[List[DeduplicatedEntry], int]:
    """
    Collapse exact duplicate log events (same level, service, component, message, stack_trace).

    Timestamps are tracked across duplicates so repeated occurrences and first/last times
    are preserved rather than discarded blindly.

    Returns (deduplicated_entries, duplicate_lines_removed).
    """
    grouped: "OrderedDict[Tuple[str, str, str, str, str], DeduplicatedEntry]" = OrderedDict()

    for entry in entries:
        key = (
            entry.level,
            (entry.service or "unknown").lower(),
            (entry.component or "").lower(),
            entry.message.strip(),
            (entry.stack_trace or "").strip(),
        )
        if key not in grouped:
            ts_list = [entry.timestamp] if entry.timestamp else []
            grouped[key] = DeduplicatedEntry(
                entry=entry,
                count=1,
                first_occurrence=entry.timestamp,
                last_occurrence=entry.timestamp,
                timestamps=ts_list,
            )
        else:
            existing = grouped[key]
            existing.count += 1
            if entry.timestamp:
                if existing.first_occurrence is None:
                    existing.first_occurrence = entry.timestamp
                existing.last_occurrence = entry.timestamp
                if len(existing.timestamps) < 50:
                    existing.timestamps.append(entry.timestamp)

    deduped = list(grouped.values())
    duplicate_count = max(0, len(entries) - len(deduped))
    return deduped, duplicate_count
