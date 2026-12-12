"""Benchmark script evaluating root cause accuracy, token reduction, and latency across sample datasets."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings
from app.models.schemas import AnalyzeRequest
from app.services.analyzer_orchestrator import execute_demo_analysis_sync
from app.services.sample_loader import SAMPLE_LOGS_DIR, get_sample


def run_benchmark(mode: str = "demo") -> None:
    manifest_path = SAMPLE_LOGS_DIR / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    settings = Settings(ANALYSIS_MODE=mode)

    total_incidents = 0
    correct_identifications = 0
    incorrect_identifications = 0
    token_reductions = []
    durations_ms = []

    print("=" * 84)
    print(f"INCIDENT LOG ANALYZER BENCHMARK (Mode: {mode.upper()})")
    print("=" * 84)

    for entry in manifest:
        sample = get_sample(entry["id"])
        if sample is None:
            continue

        total_incidents += 1
        req = AnalyzeRequest(
            raw_logs=sample.raw_logs,
            service_name=sample.service_name,
            environment=sample.environment,
            analysis_mode=mode,  # type: ignore[arg-type]
            save_history=False,
        )

        t0 = time.perf_counter()
        result = execute_demo_analysis_sync(req, settings=settings, history_store=None)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        top_hyp = result.root_cause_hypotheses[0] if result.root_cause_hypotheses else None
        top_title = top_hyp.title if top_hyp else "None"
        top_conf = top_hyp.confidence if top_hyp else 0

        expected_keywords = [kw.lower() for kw in entry.get("expected_keywords", [])]
        matched = any(kw in top_title.lower() for kw in expected_keywords)

        if matched:
            correct_identifications += 1
            verdict = "PASS"
        else:
            incorrect_identifications += 1
            verdict = "FAIL"

        red_pct = result.preprocessing.token_metrics.token_reduction_percent
        token_reductions.append(red_pct)
        durations_ms.append(elapsed_ms)

        print(f"\n[{verdict}] {sample.title} ({sample.id})")
        print(f"  Planted Root Cause : {entry['planted_root_cause']}")
        print(f"  Predicted Top #1   : {top_title} (Confidence: {top_conf}%)")
        print(
            f"  Preprocessing      : {result.preprocessing.original_line_count} lines -> "
            f"{result.preprocessing.unique_patterns_count} patterns | "
            f"Est. Token Reduction: {red_pct}% | Time: {elapsed_ms} ms"
        )

    accuracy = (correct_identifications / total_incidents * 100.0) if total_incidents else 0.0
    avg_reduction = sum(token_reductions) / len(token_reductions) if token_reductions else 0.0
    avg_time = sum(durations_ms) / len(durations_ms) if durations_ms else 0.0

    print("\n" + "=" * 84)
    print("BENCHMARK SUMMARY (MEASURED FROM ACTUAL RUN)")
    print("=" * 84)
    print(f"Number of test incidents       : {total_incidents}")
    print(f"Correct root causes identified : {correct_identifications}")
    print(f"Incorrect root causes          : {incorrect_identifications}")
    print(f"Root cause accuracy            : {accuracy:.2f}%")
    print(f"Average est. token reduction   : {avg_reduction:.2f}%")
    print(f"Average analysis time          : {avg_time:.2f} ms")
    print("=" * 84)


if __name__ == "__main__":
    run_benchmark("demo")
