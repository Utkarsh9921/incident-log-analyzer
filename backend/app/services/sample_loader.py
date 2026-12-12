"""Loader for built-in sample incident log datasets."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from app.models.schemas import SampleDetail, SampleMetadata


SAMPLE_LOGS_DIR = Path(__file__).resolve().parent.parent / "sample_logs"


def _load_manifest() -> List[Dict]:
    manifest_path = SAMPLE_LOGS_DIR / "manifest.json"
    if not manifest_path.exists():
        return []
    with manifest_path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def list_samples() -> List[SampleMetadata]:
    """Return metadata for all available sample incident datasets."""
    items: List[SampleMetadata] = []
    for entry in _load_manifest():
        log_path = SAMPLE_LOGS_DIR / entry["filename"]
        if not log_path.exists():
            continue
        raw = log_path.read_text(encoding="utf-8")
        line_count = len([line for line in raw.splitlines() if line.strip()])
        items.append(
            SampleMetadata(
                id=entry["id"],
                title=entry["title"],
                service_name=entry["service_name"],
                environment=entry["environment"],
                description=entry["description"],
                expected_severity=entry["expected_severity"],
                planted_root_cause=entry["planted_root_cause"],
                line_count=line_count,
                file_size_bytes=len(raw.encode("utf-8")),
            )
        )
    return items


def get_sample(sample_id: str) -> Optional[SampleDetail]:
    """Return full sample metadata and raw log text for a given sample_id."""
    for entry in _load_manifest():
        if entry["id"] != sample_id:
            continue
        log_path = SAMPLE_LOGS_DIR / entry["filename"]
        if not log_path.exists():
            return None
        raw = log_path.read_text(encoding="utf-8")
        line_count = len([line for line in raw.splitlines() if line.strip()])
        return SampleDetail(
            id=entry["id"],
            title=entry["title"],
            service_name=entry["service_name"],
            environment=entry["environment"],
            description=entry["description"],
            expected_severity=entry["expected_severity"],
            planted_root_cause=entry["planted_root_cause"],
            line_count=line_count,
            file_size_bytes=len(raw.encode("utf-8")),
            raw_logs=raw,
        )
    return None
