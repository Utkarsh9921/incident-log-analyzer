"""Step 1: Safe log ingestion and validation for raw text and uploaded files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional, Tuple


ALLOWED_EXTENSIONS = {".log", ".txt", ".json"}


class LogIngestionError(ValueError):
    """Raised when uploaded or pasted log input fails validation."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def validate_and_extract_lines(
    raw_logs: str,
    filename: Optional[str] = None,
    max_size_bytes: int = 5 * 1024 * 1024,
) -> Tuple[List[str], str]:
    """
    Validate raw log string and normalize into lines.

    Supports plain log lines, NDJSON, or JSON arrays/objects containing log entries.
    Returns (lines, input_format).
    """
    if filename:
        ext = Path(filename).suffix.lower()
        if ext and ext not in ALLOWED_EXTENSIONS:
            raise LogIngestionError(
                f"Unsupported file extension '{ext}'. Allowed types: .log, .txt, .json.",
                status_code=415,
            )

    if raw_logs is None or not raw_logs.strip():
        raise LogIngestionError("Log input is empty. Paste logs or upload a non-empty file.")

    byte_len = len(raw_logs.encode("utf-8", errors="replace"))
    if byte_len > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        raise LogIngestionError(
            f"Log input exceeds maximum allowed size of {max_mb:.1f} MB.",
            status_code=413,
        )

    if "\x00" in raw_logs:
        raise LogIngestionError("Binary or null-byte content detected. Only text/JSON logs are supported.")

    stripped = raw_logs.strip()
    is_json_file = bool(filename and Path(filename).suffix.lower() == ".json")

    if is_json_file or stripped.startswith("{") or stripped.startswith("["):
        json_lines = _try_parse_json_payload(stripped, strict=is_json_file)
        if json_lines is not None:
            return json_lines, "json"

    lines = [line.rstrip("\r") for line in raw_logs.splitlines() if line.strip()]
    if not lines:
        raise LogIngestionError("No non-empty log lines found in input.")
    return lines, "text"


def decode_uploaded_bytes(
    content: bytes,
    filename: str,
    max_size_bytes: int = 5 * 1024 * 1024,
) -> Tuple[List[str], str, str]:
    """
    Decode uploaded file bytes safely, validate extension/size, and extract lines.

    Returns (lines, input_format, decoded_text).
    """
    if not filename:
        raise LogIngestionError("Uploaded file must have a valid filename.")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise LogIngestionError(
            f"Unsupported file type '{ext or 'unknown'}'. Allowed types: .log, .txt, .json.",
            status_code=415,
        )

    if len(content) == 0:
        raise LogIngestionError("Uploaded file is empty.")

    if len(content) > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        raise LogIngestionError(
            f"Uploaded file '{filename}' exceeds maximum allowed size of {max_mb:.1f} MB.",
            status_code=413,
        )

    if b"\x00" in content:
        raise LogIngestionError("Uploaded file appears to be binary. Only UTF-8/text log files are allowed.")

    try:
        decoded = content.decode("utf-8")
    except UnicodeDecodeError:
        decoded = content.decode("latin-1")

    lines, input_format = validate_and_extract_lines(
        decoded,
        filename=filename,
        max_size_bytes=max_size_bytes,
    )
    return lines, input_format, decoded


def _try_parse_json_payload(text: str, strict: bool) -> Optional[List[str]]:
    """
    Handle JSON array, wrapper object ({logs: [...]}), single JSON log object, or NDJSON.
    """
    # First check NDJSON (one JSON object per line)
    raw_lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(raw_lines) > 1 and all(line.startswith("{") and line.endswith("}") for line in raw_lines):
        validated_lines: List[str] = []
        for idx, line in enumerate(raw_lines, start=1):
            try:
                obj = json.loads(line)
                if not isinstance(obj, dict):
                    raise LogIngestionError(f"Malformed JSON log on line {idx}: expected JSON object.")
                validated_lines.append(json.dumps(obj, ensure_ascii=False))
            except json.JSONDecodeError as exc:
                raise LogIngestionError(f"Malformed JSON log entry on line {idx}: {exc.msg}") from exc
        return validated_lines

    # Otherwise try parsing entire text as a single JSON document
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        if strict:
            raise LogIngestionError(f"Malformed JSON file: {exc.msg} (line {exc.lineno}).") from exc
        return None

    if isinstance(parsed, list):
        if not parsed:
            raise LogIngestionError("JSON log array is empty.")
        return [
            json.dumps(item, ensure_ascii=False) if isinstance(item, dict) else str(item)
            for item in parsed
        ]

    if isinstance(parsed, dict):
        for container_key in ("logs", "records", "events", "entries", "items"):
            nested = parsed.get(container_key)
            if isinstance(nested, list):
                if not nested:
                    raise LogIngestionError(f"JSON field '{container_key}' is empty.")
                return [
                    json.dumps(item, ensure_ascii=False) if isinstance(item, dict) else str(item)
                    for item in nested
                ]
        return [json.dumps(parsed, ensure_ascii=False)]

    if strict:
        raise LogIngestionError("JSON log file must contain an object or an array of log entries.")
    return None
