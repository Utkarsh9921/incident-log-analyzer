"""Section 8: Deterministic Rule-Based Incident Analyzer (Demo Mode)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Tuple

from app.models.schemas import (
    DebuggingStep,
    ErrorPattern,
    LLMAnalysisPayload,
    LLMTimelineItem,
    PreprocessingSummary,
    RootCauseHypothesis,
    SeverityLevel,
)
from app.services.severity import SEVERITY_RANK


@dataclass
class RuleSignature:
    rule_id: str
    title: str
    keywords: re.Pattern[str]
    corroborators: re.Pattern[str]
    explanation_template: str
    why_plausible: str
    alternative_explanation: str
    verification_steps: List[str]
    debugging_steps: List[DebuggingStep]
    default_components: List[str]


RULE_SIGNATURES: List[RuleSignature] = [
    RuleSignature(
        rule_id="db_connection_pool_exhaustion",
        title="Database Connection Pool Exhaustion",
        keywords=re.compile(
            r"(connection pool exhausted|pool exhausted|timeout waiting for.*connection|"
            r"too many connections|max_connections|pool_size|acquire connection timed out|"
            r"queuepool limit|could not obtain connection)",
            re.IGNORECASE,
        ),
        corroborators=re.compile(
            r"(slow query|query took|deadlock|lock wait|\b500\b|\b503\b|db|postgres|mysql|sqlalchemy|hikari)",
            re.IGNORECASE,
        ),
        explanation_template=(
            "Logs indicate that the database connection pool reached saturation while queries or "
            "upstream requests were waiting for available connections. Slow queries or leaked "
            "connections likely prevented connections from being returned to the pool in time, "
            "cascading into request timeouts and HTTP 5xx errors."
        ),
        why_plausible=(
            "Multiple connection-wait/pool-exhaustion signals appear alongside database latency "
            "or HTTP 5xx failure patterns across the incident window."
        ),
        alternative_explanation=(
            "A sudden traffic spike or network partition between the application and database "
            "host could produce similar pool-acquisition timeouts even with healthy query times."
        ),
        verification_steps=[
            "Check active vs idle database connections (`SELECT count(*), state FROM pg_stat_activity GROUP BY state;`).",
            "Compare application pool size (`max_connections` / `pool_size`) against recent request concurrency.",
            "Inspect slow query logs around the first pool warning timestamp.",
        ],
        debugging_steps=[
            DebuggingStep(
                priority="high",
                action="Inspect database connection pool usage and active/idle connection counts",
                reason="Confirm whether connections are saturated by long-running queries or unclosed transactions.",
                expected_result="Identification of active queries holding connections or confirmation of pool limit saturation.",
            ),
            DebuggingStep(
                priority="high",
                action="Examine slow query logs and missing index alerts around the incident start time",
                reason="Slow queries hold pool connections longer, reducing throughput and starving incoming requests.",
                expected_result="Specific SQL statements exceeding normal latency thresholds.",
            ),
            DebuggingStep(
                priority="medium",
                action="Verify connection pool timeout, max overflow, and transaction cleanup in code",
                reason="Ensure connections are always released in finally/context blocks and pool limits match DB capacity.",
                expected_result="Confirmation that no connection leak exists and safe pool ceilings are configured.",
            ),
        ],
        default_components=["database-pool", "db-client", "api-backend"],
    ),
    RuleSignature(
        rule_id="nginx_upstream_failure",
        title="Unavailable Upstream Service Behind Reverse Proxy (Nginx)",
        keywords=re.compile(
            r"(no live upstreams|upstream.*connection refused|connect\(\) failed.*upstream|"
            r"upstream timed out|502 bad gateway|504 gateway|upstream prematurely closed)",
            re.IGNORECASE,
        ),
        corroborators=re.compile(
            r"(nginx|\b502\b|\b503\b|\b504\b|111: connection refused|upstream|proxy_pass)",
            re.IGNORECASE,
        ),
        explanation_template=(
            "Reverse proxy / Nginx logs show repeated failures connecting to or receiving responses "
            "from upstream backend instances (such as Connection Refused or Bad Gateway 502/504). "
            "This points to an unreachable, crashed, or overloaded upstream application server."
        ),
        why_plausible=(
            "Proxy-level upstream errors (e.g., connection refused / 502 / 504) directly indicate "
            "that Nginx cannot reach a healthy backend socket."
        ),
        alternative_explanation=(
            "A misconfigured upstream host/port in nginx.conf or a firewall/security-group rule "
            "blocking the proxy-to-backend port can trigger identical connection-refused errors."
        ),
        verification_steps=[
            "Check upstream backend container/process health and listening ports (`ss -tlnp` / `systemctl status`).",
            "Curl the upstream health endpoint directly from the Nginx host to isolate proxy vs backend failure.",
            "Inspect upstream application logs for crashes or OOM kills right before the first 502.",
        ],
        debugging_steps=[
            DebuggingStep(
                priority="high",
                action="Verify upstream service process status, container health, and listening socket",
                reason="Nginx 'connection refused' or 'no live upstreams' occurs when the backend process is down or not listening.",
                expected_result="Confirmation of whether backend workers crashed, restarted, or stopped listening.",
            ),
            DebuggingStep(
                priority="high",
                action="Test direct connectivity from the proxy host to the upstream IP:port",
                reason="Separates network/DNS/firewall issues from an internal backend crash.",
                expected_result="Direct HTTP response or reproducible TCP connection error.",
            ),
            DebuggingStep(
                priority="medium",
                action="Review Nginx upstream healthcheck, keepalive, and proxy_read_timeout settings",
                reason="Aggressive timeouts or stale DNS/upstream definitions can mark healthy workers unavailable.",
                expected_result="Aligned proxy timeouts and verified upstream hostnames.",
            ),
        ],
        default_components=["nginx-proxy", "upstream-backend", "load-balancer"],
    ),
    RuleSignature(
        rule_id="python_application_exception",
        title="Unhandled Application Code Exception",
        keywords=re.compile(
            r"(traceback \(most recent call last\)|keyerror|valueerror|typeerror|attributeerror|"
            r"zerodivisionerror|indexerror|unhandled exception|nullpointerexception|referenceerror)",
            re.IGNORECASE,
        ),
        corroborators=re.compile(
            r"(\bfile\s+\"|line\s+\d+|exception|\b500\b|internal server error|runtime)",
            re.IGNORECASE,
        ),
        explanation_template=(
            "Application logs contain recurring unhandled runtime exceptions accompanied by stack traces. "
            "A code defect—such as missing null/key validation, unexpected payload shape, or an edge-case "
            "calculation error—is causing request handlers to abort with HTTP 500 errors."
        ),
        why_plausible=(
            "Captured stack traces and explicit exception class names point directly to failing "
            "source files and line numbers inside application code."
        ),
        alternative_explanation=(
            "Corrupted or schema-mismatched upstream data / database records could be triggering "
            "an exception path in otherwise unchanged application code."
        ),
        verification_steps=[
            "Inspect the exact file, function, and line number referenced in the deepest stack frame.",
            "Check recent commits or deployments touching the failing module.",
            "Reproduce the exception with a unit test using the failing input payload.",
        ],
        debugging_steps=[
            DebuggingStep(
                priority="high",
                action="Inspect the stack trace frame and source code at the failing file and line number",
                reason="The traceback pinpoints the exact function and operation raising the unhandled exception.",
                expected_result="Identification of missing guard clause, type assumption, or bug in the handler.",
            ),
            DebuggingStep(
                priority="high",
                action="Check recent code deployments or payload schema changes prior to the first traceback",
                reason="Code regressions or unexpected input fields commonly trigger new runtime exceptions.",
                expected_result="Correlation between a recent commit/input change and exception onset.",
            ),
            DebuggingStep(
                priority="medium",
                action="Add defensive validation, structured error handling, and a regression unit test",
                reason="Prevents malformed data or edge cases from crashing request execution.",
                expected_result="Graceful 4xx/handled response instead of unhandled HTTP 500 failures.",
            ),
        ],
        default_components=["application-runtime", "request-handler"],
    ),
    RuleSignature(
        rule_id="api_rate_limiting",
        title="API Rate Limit Exceeded / Downstream Throttling",
        keywords=re.compile(
            r"(rate limit|too many requests|\b429\b|quota exceeded|throttl|retry-after|"
            r"requests per second limit)",
            re.IGNORECASE,
        ),
        corroborators=re.compile(
            r"(retry|retrying|backoff|request volume|rps|burst|api gateway|client_id)",
            re.IGNORECASE,
        ),
        explanation_template=(
            "Logs show a surge in HTTP 429 (Too Many Requests) / rate-limit responses followed by "
            "client or worker retries. Unbounded retry loops without jittered exponential backoff "
            "can amplify request volume and prolong throttling."
        ),
        why_plausible=(
            "Explicit 429/rate-limit events paired with retry/backoff warnings align with request "
            "quota exhaustion."
        ),
        alternative_explanation=(
            "A lowered quota on an external provider or a misbehaving single tenant/bot sending "
            "burst traffic could consume shared rate-limit capacity."
        ),
        verification_steps=[
            "Check API gateway metrics for requests-per-second (RPS) by client/endpoint around the 429 burst.",
            "Verify whether client retries use exponential backoff with jitter and respect `Retry-After`.",
            "Confirm current rate-limit quota settings with the upstream API provider or gateway config.",
        ],
        debugging_steps=[
            DebuggingStep(
                priority="high",
                action="Inspect request volume metrics and top callers generating HTTP 429 responses",
                reason="Determines whether throttling is caused by a traffic spike, single noisy client, or retry storm.",
                expected_result="Breakdown of RPS per endpoint/caller and identification of burst source.",
            ),
            DebuggingStep(
                priority="high",
                action="Check application retry configuration and ensure exponential backoff with jitter",
                reason="Tight retry loops amplify traffic during throttling and prevent recovery.",
                expected_result="Bounded retry attempts and increasing delays between retries.",
            ),
            DebuggingStep(
                priority="medium",
                action="Implement response caching, request batching, or request quota increase",
                reason="Reduces outbound/gateway request frequency below the rate-limit ceiling.",
                expected_result="Sustained drop in 429 responses and restored request success rate.",
            ),
        ],
        default_components=["api-gateway", "rate-limiter", "retry-client"],
    ),
    RuleSignature(
        rule_id="deployment_configuration_failure",
        title="Invalid Deployment Configuration / Missing Environment Variable",
        keywords=re.compile(
            r"(missing required env|environment variable.*not set|invalid config|"
            r"configuration error|config validation failed|failed to start|startup failed|"
            r"crashloop|cannot bind|key.*not configured|secret.*not found)",
            re.IGNORECASE,
        ),
        corroborators=re.compile(
            r"(deploy|deployment|boot|init|startup|shutting down|exit code|readiness|liveness)",
            re.IGNORECASE,
        ),
        explanation_template=(
            "Service startup and initialization logs indicate a configuration failure—such as a "
            "missing required environment variable, malformed config file, or invalid secret/port "
            "binding—preventing the service from booting into a healthy state."
        ),
        why_plausible=(
            "Startup/configuration errors occur immediately during boot/deployment and halt service "
            "initialization before normal traffic handling can begin."
        ),
        alternative_explanation=(
            "An external secret manager outage or IAM permission change could block environment "
            "injection even when the deployment manifest itself is unchanged."
        ),
        verification_steps=[
            "Diff the latest deployment manifest, `.env`, or ConfigMap/Secret keys against application startup requirements.",
            "Verify secret-store / IAM access for the service account running the container.",
            "Roll back to the last known good deployment revision if production traffic is impacted.",
        ],
        debugging_steps=[
            DebuggingStep(
                priority="high",
                action="Audit required environment variables and configuration files in the failing deployment",
                reason="Missing or malformed config keys immediately abort startup validation.",
                expected_result="Exact missing or invalid key identified against expected schema.",
            ),
            DebuggingStep(
                priority="high",
                action="Compare current deployment config against the previous working release",
                reason="Quickly isolates newly introduced or accidentally deleted variables.",
                expected_result="Diff showing the configuration regression.",
            ),
            DebuggingStep(
                priority="medium",
                action="Add startup pre-flight config checks in CI/CD before rolling out to production",
                reason="Catches missing environment variables before pods/instances enter rotation.",
                expected_result="Deployment pipeline fails fast in staging rather than causing production downtime.",
            ),
        ],
        default_components=["deployment-config", "service-startup", "env-secrets"],
    ),
    RuleSignature(
        rule_id="resource_oom_exhaustion",
        title="Memory / Resource Exhaustion (OOM)",
        keywords=re.compile(
            r"(oomkilled|out of memory|memoryerror|cannot allocate memory|heap limit)",
            re.IGNORECASE,
        ),
        corroborators=re.compile(r"(killed|gc|memory|rss|container|pod|worker)", re.IGNORECASE),
        explanation_template=(
            "Logs report out-of-memory conditions or allocator failures, indicating the process exceeded "
            "available host or container memory limits."
        ),
        why_plausible="Direct OOM/MemoryError indicators appear in the preprocessed error patterns.",
        alternative_explanation="A sudden large batch payload or unbounded in-memory cache could spike RSS temporarily.",
        verification_steps=[
            "Inspect container/host memory limits and RSS growth trend before the OOM event.",
            "Capture a heap/memory profile to locate large object allocations.",
        ],
        debugging_steps=[
            DebuggingStep(
                priority="high",
                action="Check container memory usage vs configured limits and recent payload sizes",
                reason="Confirms whether memory limits are undersized or a memory leak is occurring.",
                expected_result="Memory usage trend leading up to the crash.",
            )
        ],
        default_components=["runtime-memory", "container-orchestrator"],
    ),
]


def analyze_with_rule_engine(
    preprocessing: PreprocessingSummary,
    service_name: str,
    environment: str,
) -> LLMAnalysisPayload:
    """
    Perform deterministic rule-based incident analysis on the preprocessed summary.

    Clearly produces structured hypotheses and debugging checklists without requiring
    an external LLM API key.
    """
    patterns = preprocessing.top_patterns or preprocessing.all_patterns
    combined_corpus = _build_pattern_corpus(patterns)

    scored_matches: List[Tuple[int, RuleSignature, List[ErrorPattern]]] = []

    for sig in RULE_SIGNATURES:
        score = 0
        matched_patterns: List[ErrorPattern] = []

        for pat in patterns:
            pat_text = f"{pat.pattern} {pat.exception_name or ''} {pat.error_code or ''} {pat.stack_trace_snippet or ''}"
            kw_hits = len(sig.keywords.findall(pat_text))
            corr_hits = len(sig.corroborators.findall(pat_text))
            if kw_hits > 0:
                matched_patterns.append(pat)
                weight = 25 + min(pat.count, 10) * 2 + (8 if pat.severity == "critical" else 4)
                score += kw_hits * weight + corr_hits * 5
            elif corr_hits > 0:
                score += corr_hits * 4

        if matched_patterns:
            # Cap raw heuristic score cleanly into 20..92 range
            bounded_score = min(92, max(35, 38 + min(score, 120) * 54 // 120))
            scored_matches.append((bounded_score, sig, matched_patterns))

    scored_matches.sort(key=lambda item: item[0], reverse=True)

    overall_severity = _infer_overall_severity(preprocessing.severity_counts)
    timeline_items = _build_timeline_items(preprocessing)
    hypotheses: List[RootCauseHypothesis] = []
    debugging_steps: List[DebuggingStep] = []

    if scored_matches:
        for rank_idx, (conf, sig, matched_pats) in enumerate(scored_matches[:3], start=1):
            evidence = [
                f"[{p.severity.upper()} x{p.count}] {p.pattern[:160]}"
                for p in matched_pats[:4]
            ]
            timestamps = []
            for p in matched_pats:
                if p.first_occurrence and p.first_occurrence not in timestamps:
                    timestamps.append(p.first_occurrence)
                if p.last_occurrence and p.last_occurrence not in timestamps:
                    timestamps.append(p.last_occurrence)

            components = sorted(
                {
                    c
                    for c in (
                        [p.service for p in matched_pats if p.service and p.service != "unknown-service"]
                        + [p.component for p in matched_pats if p.component]
                        + sig.default_components
                    )
                    if c
                }
            )

            # Decay secondary hypothesis confidence slightly so ranks stay distinct
            adjusted_conf = conf if rank_idx == 1 else max(25, min(conf, hypotheses[0].confidence - 12))

            hypotheses.append(
                RootCauseHypothesis(
                    rank=rank_idx,
                    title=sig.title,
                    explanation=sig.explanation_template,
                    confidence=adjusted_conf,
                    confidence_basis="Rule-based heuristic match score (Demo Mode — not AI-generated or statistically validated)",
                    supporting_evidence=evidence,
                    related_timestamps=timestamps[:6],
                    affected_components=components[:5],
                    why_plausible=sig.why_plausible,
                    verification_steps=sig.verification_steps,
                    alternative_explanation=sig.alternative_explanation,
                )
            )
            if rank_idx == 1:
                debugging_steps.extend(sig.debugging_steps)

    # Always ensure fallback/insufficient-evidence handling when no signature matched
    if not hypotheses:
        has_failures = (
            preprocessing.severity_counts.get("critical", 0)
            + preprocessing.severity_counts.get("error", 0)
            + preprocessing.severity_counts.get("warning", 0)
        ) > 0

        if not has_failures:
            hypotheses.append(
                RootCauseHypothesis(
                    rank=1,
                    title="Insufficient Failure Evidence (Informational / Healthy Logs)",
                    explanation=(
                        "The analyzed logs contain only INFO/DEBUG entries and no explicit errors, "
                        "warnings, or stack traces. No root cause can be concluded from this dataset alone."
                    ),
                    confidence=20,
                    confidence_basis="Rule-based heuristic match score (Demo Mode — insufficient failure evidence)",
                    supporting_evidence=[
                        f"Total lines: {preprocessing.original_line_count}, Critical: 0, Error: 0, Warning: 0"
                    ],
                    related_timestamps=[t for t in [preprocessing.time_range_start, preprocessing.time_range_end] if t],
                    affected_components=preprocessing.services_detected or [service_name],
                    why_plausible="No anomalous error patterns or failure keywords were detected.",
                    verification_steps=[
                        "Confirm the selected time window and service include the actual outage interval.",
                        "Collect stderr, reverse-proxy, or database logs for the affected timeframe.",
                    ],
                    alternative_explanation="The outage may be occurring in an upstream or external component not captured in these logs.",
                )
            )
            debugging_steps.append(
                DebuggingStep(
                    priority="medium",
                    action="Expand the log time window or collect logs from adjacent services/proxies",
                    reason="No error/critical events were present in the submitted log snippet.",
                    expected_result="Capture of actual failure entries if an incident occurred.",
                )
            )
        else:
            top_err_pats = [p for p in patterns if p.severity in {"critical", "error", "warning"}][:3]
            hypotheses.append(
                RootCauseHypothesis(
                    rank=1,
                    title=f"Unclassified Service Failure in {service_name}",
                    explanation=(
                        "Errors or warnings were detected in the logs, but they did not match a narrow "
                        "predefined signature cleanly. Inspect the top grouped error patterns and timestamps below."
                    ),
                    confidence=45,
                    confidence_basis="Rule-based heuristic match score (Demo Mode — generic error pattern fallback)",
                    supporting_evidence=[
                        f"[{p.severity.upper()} x{p.count}] {p.pattern[:160]}" for p in top_err_pats
                    ],
                    related_timestamps=[p.first_occurrence for p in top_err_pats if p.first_occurrence],
                    affected_components=preprocessing.services_detected or [service_name],
                    why_plausible="Error and warning patterns recurred during the incident window.",
                    verification_steps=[
                        "Inspect the raw sample log and stack trace for the highest-frequency error pattern.",
                        "Check recent deployments, resource utilization, and upstream dependencies.",
                    ],
                    alternative_explanation="Enable AI Analysis Mode with a Gemini API key for deeper semantic correlation across novel logs.",
                )
            )
            debugging_steps.extend(
                [
                    DebuggingStep(
                        priority="high",
                        action="Inspect the highest-frequency error pattern and full sample log entry",
                        reason="Pinpoints the exact failing operation even when the error format is custom.",
                        expected_result="Clear identification of the failing endpoint, dependency, or module.",
                    ),
                    DebuggingStep(
                        priority="medium",
                        action="Check recent deployment changes and upstream dependency health",
                        reason="Most unclassified production failures correlate with recent releases or external outages.",
                        expected_result="Timeline correlation between a change/outage and error onset.",
                    ),
                ]
            )

    primary_title = hypotheses[0].title
    summary_text = (
        f"[Demo Rule-Based Analysis] Analyzed {preprocessing.original_line_count} log lines "
        f"for {service_name} ({environment}), condensed into {preprocessing.unique_patterns_count} unique patterns "
        f"({preprocessing.token_metrics.token_reduction_percent}% estimated token reduction). "
        f"Detected {preprocessing.severity_counts.get('critical', 0)} critical, "
        f"{preprocessing.severity_counts.get('error', 0)} error, and "
        f"{preprocessing.severity_counts.get('warning', 0)} warning events. "
        f"Top heuristic match: {primary_title}."
    )

    return LLMAnalysisPayload(
        incident_summary=summary_text,
        overall_severity=overall_severity,
        timeline=timeline_items,
        root_cause_hypotheses=hypotheses,
        next_debugging_steps=debugging_steps,
    )


def _build_pattern_corpus(patterns: List[ErrorPattern]) -> str:
    return "\n".join(f"{p.pattern} {p.exception_name or ''} {p.error_code or ''}" for p in patterns)


def _infer_overall_severity(severity_counts: Dict[str, int]) -> SeverityLevel:
    if severity_counts.get("critical", 0) > 0:
        return "critical"
    if severity_counts.get("error", 0) > 0:
        return "error"
    if severity_counts.get("warning", 0) > 0:
        return "warning"
    if severity_counts.get("info", 0) > 0:
        return "info"
    return "debug"


def _build_timeline_items(preprocessing: PreprocessingSummary) -> List[LLMTimelineItem]:
    return [
        LLMTimelineItem(
            timestamp=ev.timestamp,
            event=ev.event,
            severity=ev.severity,
            evidence=ev.evidence,
            service=ev.service,
            related_pattern=ev.related_pattern,
        )
        for ev in preprocessing.timeline_preview
    ]
