import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { BarChart3, Cpu, Gauge } from "lucide-react";

export default function AnalysisMetricsCharts({ analysis }) {
  if (!analysis) return null;

  const pre = analysis.preprocessing;
  const tm = pre.token_metrics;
  const sevCounts = pre.severity_counts || {};

  const severityChartData = [
    { name: "Critical", count: sevCounts.critical || 0, color: "#f43f5e" },
    { name: "Error", count: sevCounts.error || 0, color: "#ef4444" },
    { name: "Warning", count: sevCounts.warning || 0, color: "#f59e0b" },
    { name: "Info", count: sevCounts.info || 0, color: "#38bdf8" },
    { name: "Debug", count: sevCounts.debug || 0, color: "#64748b" },
  ];

  const tokenChartData = [
    { name: "Original Est.", tokens: tm.original_estimated_tokens, color: "#64748b" },
    { name: "Condensed Est.", tokens: tm.condensed_estimated_tokens, color: "#10b981" },
  ];

  const metricRows = [
    { label: "Original Log Lines", value: pre.original_line_count },
    { label: "Condensed Unique Lines", value: pre.processed_line_count },
    { label: "Duplicates Removed", value: pre.duplicate_lines_removed },
    { label: "Patterns Retained (Top N)", value: `${pre.retained_patterns_count} / ${pre.unique_patterns_count}` },
    { label: "Est. Token Reduction", value: `${tm.token_reduction_percent}%` },
    { label: "Analysis Duration", value: `${analysis.analysis_duration_ms} ms` },
    { label: "Hypotheses Generated", value: analysis.root_cause_hypotheses?.length || 0 },
  ];

  const hasActualUsage =
    tm.actual_provider_total_tokens !== null && tm.actual_provider_total_tokens !== undefined;

  return (
    <section className="print-card grid grid-cols-1 gap-5 lg:grid-cols-12">
      {/* Left: Detailed Metrics */}
      <div className="rounded-xl border border-slate-800 bg-[#0f172a]/90 p-5 shadow-lg lg:col-span-5">
        <div className="mb-4 flex items-center gap-2">
          <Gauge className="h-4 w-4 text-emerald-400" />
          <h3 className="text-sm font-semibold text-slate-100">
            Preprocessing & Analysis Metrics
          </h3>
        </div>

        <div className="divide-y divide-slate-800/80">
          {metricRows.map((row) => (
            <div key={row.label} className="flex items-center justify-between py-2 text-xs">
              <span className="text-slate-400">{row.label}</span>
              <span className="font-mono font-semibold text-slate-100">{row.value}</span>
            </div>
          ))}
        </div>

        <div className="mt-4 rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs">
          <div className="mb-1 flex items-center gap-1.5 font-semibold text-slate-200">
            <Cpu className="h-3.5 w-3.5 text-sky-400" />
            <span>Estimated vs. Provider Token Usage</span>
          </div>
          <p className="text-[11px] text-slate-400">
            <strong>Estimated (local heuristic):</strong> {tm.original_estimated_tokens} raw →{" "}
            {tm.condensed_estimated_tokens} condensed tokens.
          </p>
          <p className="mt-1 text-[11px] text-slate-400">
            <strong>Actual provider-reported usage:</strong>{" "}
            {hasActualUsage
              ? `${tm.actual_provider_prompt_tokens ?? "?"} prompt + ${tm.actual_provider_completion_tokens ?? "?"} completion = ${tm.actual_provider_total_tokens} total tokens`
              : "Not applicable (Demo Rule-Based Mode or provider usage metadata unavailable)."}
          </p>
        </div>
      </div>

      {/* Right: Recharts Visualizations */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:col-span-7">
        <div className="rounded-xl border border-slate-800 bg-[#0f172a]/90 p-5 shadow-lg">
          <div className="mb-3 flex items-center gap-2">
            <BarChart3 className="h-4 w-4 text-sky-400" />
            <h3 className="text-sm font-semibold text-slate-100">Severity Distribution</h3>
          </div>
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={severityChartData} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fill: "#94a3b8", fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "#334155",
                    borderRadius: "8px",
                    fontSize: "12px",
                    color: "#f1f5f9",
                  }}
                />
                <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                  {severityChartData.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#0f172a]/90 p-5 shadow-lg">
          <div className="mb-3 flex items-center gap-2">
            <BarChart3 className="h-4 w-4 text-emerald-400" />
            <h3 className="text-sm font-semibold text-slate-100">
              Est. Token Reduction ({tm.token_reduction_percent}%)
            </h3>
          </div>
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={tokenChartData} margin={{ top: 8, right: 8, left: -10, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fill: "#94a3b8", fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "#334155",
                    borderRadius: "8px",
                    fontSize: "12px",
                    color: "#f1f5f9",
                  }}
                />
                <Bar dataKey="tokens" radius={[4, 4, 0, 0]}>
                  {tokenChartData.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </section>
  );
}
