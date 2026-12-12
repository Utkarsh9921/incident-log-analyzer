import React from "react";
import { CheckSquare, ListChecks, Square } from "lucide-react";
import { getPriorityStyle } from "../utils/formatters";

export default function DebuggingChecklist({ steps, completedIndices, onToggleStep }) {
  if (!steps || steps.length === 0) return null;

  const doneCount = completedIndices.length;
  const pct = Math.round((doneCount / steps.length) * 100);

  return (
    <section className="print-card rounded-xl border border-slate-800 bg-[#0f172a]/90 p-5 shadow-lg">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
        <div className="flex items-center gap-2">
          <ListChecks className="h-4 w-4 text-emerald-400" />
          <h3 className="text-sm font-semibold text-slate-100">
            Suggested Next Debugging Steps
          </h3>
        </div>

        <div className="flex items-center gap-3 text-xs text-slate-300">
          <span>
            {doneCount} / {steps.length} completed ({pct}%)
          </span>
          <div className="h-2 w-24 overflow-hidden rounded-full bg-slate-800">
            <div
              className="h-full rounded-full bg-emerald-500 transition-all"
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>
      </div>

      <div className="space-y-3">
        {steps.map((step, idx) => {
          const isDone = completedIndices.includes(idx);
          return (
            <div
              key={idx}
              onClick={() => onToggleStep(idx)}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  onToggleStep(idx);
                }
              }}
              className={`cursor-pointer rounded-lg border p-3.5 transition ${
                isDone
                  ? "border-emerald-500/35 bg-emerald-500/5 opacity-80"
                  : "border-slate-800 bg-slate-950/60 hover:border-slate-700"
              }`}
            >
              <div className="flex items-start gap-3">
                <div className="mt-0.5 text-sky-400">
                  {isDone ? (
                    <CheckSquare className="h-4 w-4 text-emerald-400" />
                  ) : (
                    <Square className="h-4 w-4 text-slate-500" />
                  )}
                </div>
                <div className="flex-1 space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span
                      className={`text-sm font-semibold ${
                        isDone ? "line-through text-slate-400" : "text-slate-100"
                      }`}
                    >
                      {step.action}
                    </span>
                    <span
                      className={`rounded px-2 py-0.5 text-[10px] font-bold uppercase ${getPriorityStyle(
                        step.priority
                      )}`}
                    >
                      {step.priority} priority
                    </span>
                  </div>
                  <p className="text-xs text-slate-300">
                    <strong className="text-slate-400">Why:</strong> {step.reason}
                  </p>
                  <p className="text-xs text-slate-400">
                    <strong className="text-slate-300">Expected result:</strong>{" "}
                    {step.expected_result}
                  </p>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
