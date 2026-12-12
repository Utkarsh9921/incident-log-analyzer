import React, { useState } from "react";
import { ChevronDown, ChevronUp, Cpu, FileCheck2, Layers, Sparkles } from "lucide-react";

export default function PreprocessingPreview({ preprocessing }) {
  const [showCondensed, setShowCondensed] = useState(false);

  if (!preprocessing) return null;

  const tm = preprocessing.token_metrics;
  const stats = [
    {
      label: "Original Log Lines",
      value: preprocessing.original_line_count,
      accent: "text-slate-100",
    },
    {
      label: "Processed Unique Lines",
      value: preprocessing.processed_line_count,
      accent: "text-sky-400",
    },
    {
      label: "Duplicate Lines Removed",
      value: preprocessing.duplicate_lines_removed,
      accent: "text-amber-400",
    },
    {
      label: "Unique Patterns Detected",
      value: preprocessing.unique_patterns_count,
      accent: "text-indigo-400",
    },
    {
      label: "Stack Traces Detected",
      value: preprocessing.stack_traces_detected,
      accent: "text-rose-400",
    },
    {
      label: "Est. Input Token Reduction",
      value: `${tm.token_reduction_percent}%`,
      accent: "text-emerald-400",
    },
  ];

  return (
    <section className="rounded-xl border border-slate-800 bg-[#0f172a]/90 p-5 shadow-lg">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500/10 text-emerald-400">
            <Layers className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-slate-100">
              Preprocessing Preview (Before LLM Dispatch)
            </h2>
            <p className="text-xs text-slate-400">
              Estimated tokens: {tm.original_estimated_tokens.toLocaleString()} raw →{" "}
              {tm.condensed_estimated_tokens.toLocaleString()} condensed ({tm.estimation_method})
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={() => setShowCondensed((prev) => !prev)}
          className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/70 px-3 py-1.5 text-xs font-medium text-slate-300 transition hover:border-sky-500/40 hover:text-white"
        >
          <FileCheck2 className="h-3.5 w-3.5 text-sky-400" />
          <span>{showCondensed ? "Hide Condensed Dossier" : "View Condensed Dossier"}</span>
          {showCondensed ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
        </button>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {stats.map((item) => (
          <div
            key={item.label}
            className="rounded-lg border border-slate-800/90 bg-slate-950/60 p-3"
          >
            <div className="text-[11px] font-medium text-slate-400">{item.label}</div>
            <div className={`mt-1 text-xl font-bold tracking-tight ${item.accent}`}>
              {item.value}
            </div>
          </div>
        ))}
      </div>

      {showCondensed && (
        <div className="mt-4 rounded-lg border border-slate-800 bg-slate-950 p-3">
          <div className="mb-2 flex items-center gap-1.5 text-xs font-medium text-sky-400">
            <Sparkles className="h-3.5 w-3.5" />
            <span>Exact Condensed Summary Sent to Analysis Engine (Untrusted Log Framing Applied)</span>
          </div>
          <pre className="max-h-64 overflow-auto whitespace-pre-wrap font-mono text-xs leading-relaxed text-slate-300">
            {preprocessing.condensed_summary_text}
          </pre>
        </div>
      )}
    </section>
  );
}
