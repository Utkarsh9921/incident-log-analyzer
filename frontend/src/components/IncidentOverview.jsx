import React, { useState } from "react";
import {
  AlertTriangle,
  Check,
  Clock,
  Copy,
  Download,
  FileText,
  Printer,
  Server,
  ShieldAlert,
} from "lucide-react";
import { downloadTextFile, getSeverityStyle } from "../utils/formatters";

export default function IncidentOverview({ analysis }) {
  const [copied, setCopied] = useState(false);

  if (!analysis) return null;

  const sevStyle = getSeverityStyle(analysis.overall_severity);
  const pre = analysis.preprocessing;
  const errCount = pre.severity_counts?.error || 0;
  const critCount = pre.severity_counts?.critical || 0;
  const warnCount = pre.severity_counts?.warning || 0;

  const handleCopySummary = async () => {
    const topHyp = analysis.root_cause_hypotheses?.[0];
    const summaryText = [
      `Incident: ${analysis.incident_title}`,
      `Service: ${analysis.service_name} (${analysis.environment})`,
      `Severity: ${analysis.overall_severity.toUpperCase()}`,
      `Mode: ${analysis.mode_label}`,
      `Lines: ${pre.original_line_count} -> ${pre.unique_patterns_count} unique patterns (${pre.token_metrics.token_reduction_percent}% est. token reduction)`,
      `Summary: ${analysis.incident_summary}`,
      topHyp ? `Top Hypothesis (#1, ${topHyp.confidence}%): ${topHyp.title}` : "",
    ]
      .filter(Boolean)
      .join("\n");

    await navigator.clipboard.writeText(summaryText);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const handleExportJson = () => {
    downloadTextFile(
      `${analysis.incident_id}-report.json`,
      JSON.stringify(analysis, null, 2),
      "application/json"
    );
  };

  const handleDownloadCondensed = () => {
    downloadTextFile(
      `${analysis.incident_id}-condensed-summary.txt`,
      pre.condensed_summary_text,
      "text/plain"
    );
  };

  return (
    <section className="print-card rounded-xl border border-slate-800 bg-[#0f172a]/90 p-5 shadow-lg">
      {/* Header & Export Toolbar */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-800 pb-4">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className={`rounded-md px-2.5 py-0.5 text-xs font-bold uppercase ${sevStyle.badge}`}>
              {analysis.overall_severity}
            </span>
            <span
              className={`rounded-md border px-2.5 py-0.5 text-xs font-medium ${
                analysis.is_ai_generated
                  ? "border-sky-500/35 bg-sky-500/10 text-sky-300"
                  : "border-amber-500/35 bg-amber-500/10 text-amber-300"
              }`}
            >
              {analysis.mode_label}
            </span>
            <span className="rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-xs font-medium text-emerald-300">
              {analysis.status === "completed_with_fallback"
                ? "Completed (Fallback)"
                : "Analysis Completed"}
            </span>
          </div>

          <h2 className="text-xl font-bold tracking-tight text-slate-100">
            {analysis.incident_title}
          </h2>

          <div className="flex flex-wrap items-center gap-4 text-xs text-slate-400">
            <span className="flex items-center gap-1.5">
              <Server className="h-3.5 w-3.5 text-sky-400" />
              <strong className="text-slate-200">{analysis.service_name}</strong> •{" "}
              {analysis.environment}
            </span>
            <span className="flex items-center gap-1.5">
              <Clock className="h-3.5 w-3.5 text-slate-400" />
              {pre.time_range_start || "Unknown start"} → {pre.time_range_end || "Unknown end"}
            </span>
          </div>
        </div>

        <div className="no-print flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleCopySummary}
            className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-sky-500/50"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
            <span>{copied ? "Copied" : "Copy Summary"}</span>
          </button>

          <button
            type="button"
            onClick={handleDownloadCondensed}
            className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-sky-500/50"
          >
            <FileText className="h-3.5 w-3.5" />
            <span>Condensed Log</span>
          </button>

          <button
            type="button"
            onClick={handleExportJson}
            className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-sky-500/50"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Export JSON</span>
          </button>

          <button
            type="button"
            onClick={() => window.print()}
            className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-sky-500/50"
          >
            <Printer className="h-3.5 w-3.5" />
            <span>Export PDF</span>
          </button>
        </div>
      </div>

      {/* Warnings or fallback notices */}
      {analysis.warnings_or_notes?.length > 0 && (
        <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-amber-500/30 bg-amber-500/10 px-3.5 py-2.5 text-xs text-amber-200">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
          <div className="space-y-1">
            {analysis.warnings_or_notes.map((w, i) => (
              <p key={i}>{w}</p>
            ))}
          </div>
        </div>
      )}

      {/* Executive Summary */}
      <div className="mt-4 rounded-lg border border-slate-800 bg-slate-950/60 p-4">
        <div className="mb-1 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
          <ShieldAlert className="h-3.5 w-3.5 text-sky-400" />
          <span>Incident Executive Summary</span>
        </div>
        <p className="text-sm leading-relaxed text-slate-200">{analysis.incident_summary}</p>
      </div>

      {/* Key KPI Cards */}
      <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
          <div className="text-[11px] text-slate-400">Total Log Lines</div>
          <div className="mt-1 text-xl font-bold text-slate-100">{pre.original_line_count}</div>
        </div>
        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
          <div className="text-[11px] text-slate-400">Unique Error Patterns</div>
          <div className="mt-1 text-xl font-bold text-sky-400">{pre.unique_patterns_count}</div>
        </div>
        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
          <div className="text-[11px] text-slate-400">Critical & Error Events</div>
          <div className="mt-1 text-xl font-bold text-rose-400">
            {critCount + errCount}{" "}
            <span className="text-xs font-normal text-slate-400">
              ({critCount} crit / {errCount} err)
            </span>
          </div>
        </div>
        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
          <div className="text-[11px] text-slate-400">Warning Events</div>
          <div className="mt-1 text-xl font-bold text-amber-400">{warnCount}</div>
        </div>
      </div>
    </section>
  );
}
