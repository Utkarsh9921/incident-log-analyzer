import React from "react";
import { CheckCircle2, Loader2 } from "lucide-react";

const PIPELINE_STEPS = [
  { id: "reading", label: "Reading logs" },
  { id: "preprocessing", label: "Preprocessing" },
  { id: "grouping", label: "Grouping patterns" },
  { id: "summarizing", label: "Preparing incident summary" },
  { id: "analyzing", label: "AI / Rule-based analysis" },
  { id: "rendering", label: "Rendering results" },
];

export default function AnalysisStatusBar({ currentStage, isRunning }) {
  if (!isRunning && !currentStage) return null;

  const activeIdx = PIPELINE_STEPS.findIndex((s) => s.id === currentStage);

  return (
    <div className="no-print rounded-xl border border-sky-500/30 bg-slate-900/90 p-4 shadow-lg shadow-sky-950/20">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-sky-400">
          {isRunning ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <CheckCircle2 className="h-4 w-4 text-emerald-400" />
          )}
          <span>
            {isRunning ? "Incident Investigation Pipeline Running..." : "Investigation Pipeline Complete"}
          </span>
        </div>
        <span className="text-xs text-slate-400">
          Stage {Math.max(1, activeIdx + 1)} of {PIPELINE_STEPS.length}
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
        {PIPELINE_STEPS.map((step, idx) => {
          const isDone = !isRunning || idx < activeIdx;
          const isActive = isRunning && idx === activeIdx;

          return (
            <div
              key={step.id}
              className={`flex items-center gap-2 rounded-lg border px-2.5 py-2 text-xs transition-all ${
                isActive
                  ? "border-sky-500/60 bg-sky-500/15 text-sky-200"
                  : isDone
                    ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                    : "border-slate-800 bg-slate-950/60 text-slate-500"
              }`}
            >
              {isActive ? (
                <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-sky-400" />
              ) : isDone ? (
                <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
              ) : (
                <span className="h-2 w-2 shrink-0 rounded-full bg-slate-700" />
              )}
              <span className="truncate font-medium">{step.label}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
