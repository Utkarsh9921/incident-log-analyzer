"""SQLite storage for incident analysis metadata, results, and recurring pattern tracking."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.models.schemas import AnalysisResponse, HistoryItem


class HistoryStore:
    """Lightweight SQLite persistence layer for past incident analyses."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS incident_analyses (
                    incident_id TEXT PRIMARY KEY,
                    incident_title TEXT NOT NULL,
                    service_name TEXT NOT NULL,
                    environment TEXT NOT NULL,
                    overall_severity TEXT NOT NULL,
                    analysis_mode_used TEXT NOT NULL,
                    original_line_count INTEGER NOT NULL,
                    unique_patterns_count INTEGER NOT NULL,
                    token_reduction_percent REAL NOT NULL,
                    top_hypothesis_title TEXT,
                    created_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def is_ready(self) -> bool:
        try:
            with self._connect() as conn:
                conn.execute("SELECT 1")
            return True
        except sqlite3.Error:
            return False

    def save(self, analysis: AnalysisResponse) -> None:
        top_hyp = analysis.root_cause_hypotheses[0].title if analysis.root_cause_hypotheses else None
        payload_json = analysis.model_dump_json()

        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO incident_analyses (
                    incident_id,
                    incident_title,
                    service_name,
                    environment,
                    overall_severity,
                    analysis_mode_used,
                    original_line_count,
                    unique_patterns_count,
                    token_reduction_percent,
                    top_hypothesis_title,
                    created_at,
                    payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    analysis.incident_id,
                    analysis.incident_title,
                    analysis.service_name,
                    analysis.environment,
                    analysis.overall_severity,
                    analysis.analysis_mode_used,
                    analysis.preprocessing.original_line_count,
                    analysis.preprocessing.unique_patterns_count,
                    analysis.preprocessing.token_metrics.token_reduction_percent,
                    top_hyp,
                    analysis.created_at,
                    payload_json,
                ),
            )
            conn.commit()

    def list_history(self, limit: int = 50) -> List[HistoryItem]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT incident_id, incident_title, service_name, environment,
                       overall_severity, analysis_mode_used, original_line_count,
                       unique_patterns_count, token_reduction_percent,
                       top_hypothesis_title, created_at
                FROM incident_analyses
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        return [
            HistoryItem(
                incident_id=row["incident_id"],
                incident_title=row["incident_title"],
                service_name=row["service_name"],
                environment=row["environment"],
                overall_severity=row["overall_severity"],
                analysis_mode_used=row["analysis_mode_used"],
                original_line_count=row["original_line_count"],
                unique_patterns_count=row["unique_patterns_count"],
                token_reduction_percent=row["token_reduction_percent"],
                top_hypothesis_title=row["top_hypothesis_title"],
                created_at=row["created_at"],
            )
            for row in rows
        ]

    def get_by_id(self, incident_id: str) -> Optional[AnalysisResponse]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM incident_analyses WHERE incident_id = ?",
                (incident_id,),
            ).fetchone()

        if row is None:
            return None
        return AnalysisResponse.model_validate_json(row["payload_json"])

    def delete_by_id(self, incident_id: str) -> bool:
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM incident_analyses WHERE incident_id = ?",
                (incident_id,),
            )
            conn.commit()
            return cursor.rowcount > 0

    def get_recurring_patterns(self, limit: int = 15) -> List[Dict[str, Any]]:
        """Aggregate error patterns that recur across stored incident analyses."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT incident_id, service_name, created_at, payload_json FROM incident_analyses ORDER BY created_at DESC LIMIT 100"
            ).fetchall()

        tracker: Dict[str, Dict[str, Any]] = {}
        for row in rows:
            data = json.loads(row["payload_json"])
            patterns = data.get("preprocessing", {}).get("top_patterns", [])
            for pat in patterns:
                sev = pat.get("severity", "info")
                if sev not in {"critical", "error", "warning"}:
                    continue
                key = pat.get("pattern", "")
                if not key:
                    continue
                if key not in tracker:
                    tracker[key] = {
                        "pattern": key,
                        "severity": sev,
                        "incidents_affected": 1,
                        "total_occurrences": int(pat.get("count", 1)),
                        "services": [row["service_name"]],
                        "last_seen": row["created_at"],
                    }
                else:
                    entry = tracker[key]
                    entry["incidents_affected"] += 1
                    entry["total_occurrences"] += int(pat.get("count", 1))
                    if row["service_name"] not in entry["services"]:
                        entry["services"].append(row["service_name"])

        items = sorted(
            tracker.values(),
            key=lambda x: (x["incidents_affected"], x["total_occurrences"]),
            reverse=True,
        )
        return items[:limit]
