import React from "react";
import { AlertCircle, CheckCircle2, HelpCircle, Info, Layers, ShieldCheck } from "lucide-react";

export default function HypothesesPanel({ hypotheses, isAiGenerated }) {
  if (!hypotheses || hypotheses.length === 0) return null;

  const sorted = [...hypotheses].sort((a, b) => a.rank - b.rank);

  return (
    <section className="print-card rounded-xl border border-slate-800 bg-[#0f172a]/90 p-5 shadow-lg">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-sky-400" />
          <h3 className="text-sm font-semibold text-slate-100">
            Ranked Root Cause Hypotheses
          </h3>
        </div>

        <span className="flex items-center gap-1.5 rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1 text-[11px] text-slate-300">
          <Info className="h-3.5 w-3.5 text-amber-400" />
          <span>
            {isAiGenerated
              ? "AI-estimated confidence (not statistically validated probability; Rank #1 is a hypothesis, not guaranteed cause)"
              : "Rule-based heuristic score (Demo Mode; verify evidence before acting)"}
          </span>
        </span>
      </div>

      <div className="space-y-4">
        {sorted.map((hyp) => {
          const barColor =
            hyp.confidence >= 75
              ? "bg-emerald-500"
              : hyp.confidence >= 50
                ? "bg-amber-500"
                : "bg-sky-500";

          return (
            <article
              key={hyp.rank}
              className="rounded-xl border border-slate-800 bg-slate-950/65 p-4 transition hover:border-slate-700"
            >
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div className="flex items-start gap-3">
                  <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-sky-500/40 bg-sky-500/15 font-mono text-xs font-bold text-sky-300">
                    #{hyp.rank}
                  </span>
                  <div>
                    <h4 className="text-base font-semibold text-slate-100">{hyp.title}</h4>
                    <p className="text-[11px] text-slate-400">{hyp.confidence_basis}</p>
                  </div>
                </div>

                {/* Confidence meter */}
                <div className="w-full sm:w-52">
                  <div className="mb-1 flex items-center justify-between text-xs">
                    <span className="text-slate-400">
                      {isAiGenerated ? "AI-Estimated Confidence" : "Heuristic Match Score"}
                    </span>
                    <span className="font-mono font-bold text-slate-100">{hyp.confidence}%</span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800">
                    <div
                      className={`h-full rounded-full ${barColor}`}
                      style={{ width: `${Math.min(100, Math.max(0, hyp.confidence))}%` }}
                    />
                  </div>
                </div>
              </div>

              <p className="mt-3 text-sm leading-relaxed text-slate-300">{hyp.explanation}</p>

              <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
                {/* Supporting Evidence */}
                <div className="rounded-lg border border-slate-800/90 bg-slate-900/50 p-3">
                  <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-emerald-400">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    <span>Supporting Log Evidence</span>
                  </div>
                  {hyp.supporting_evidence?.length > 0 ? (
                    <ul className="space-y-1 font-mono text-[11px] text-slate-300">
                      {hyp.supporting_evidence.map((ev, i) => (
                        <li key={i} className="break-words">
                          • {ev}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-xs text-slate-500">No direct evidence snippets listed.</p>
                  )}

                  {hyp.related_timestamps?.length > 0 && (
                    <div className="mt-2 border-t border-slate-800 pt-2 text-[11px] text-slate-400">
                      <span className="font-semibold text-slate-300">Related timestamps: </span>
                      <span className="font-mono">{hyp.related_timestamps.join(", ")}</span>
                    </div>
                  )}
                </div>

                {/* Plausibility & Verification */}
                <div className="rounded-lg border border-slate-800/90 bg-slate-900/50 p-3 space-y-2">
                  {hyp.why_plausible && (
                    <div>
                      <div className="mb-0.5 flex items-center gap-1.5 text-xs font-semibold text-sky-400">
                        <HelpCircle className="h-3.5 w-3.5" />
                        <span>Why This Hypothesis Is Plausible</span>
                      </div>
                      <p className="text-xs text-slate-300">{hyp.why_plausible}</p>
                    </div>
                  )}

                  {hyp.verification_steps?.length > 0 && (
                    <div>
                      <div className="mb-0.5 flex items-center gap-1.5 text-xs font-semibold text-amber-400">
                        <AlertCircle className="h-3.5 w-3.5" />
                        <span>How to Confirm or Disprove</span>
                      </div>
                      <ul className="space-y-1 text-xs text-slate-300">
                        {hyp.verification_steps.map((step, i) => (
                          <li key={i}>• {step}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {hyp.alternative_explanation && (
                    <p className="text-[11px] text-slate-400">
                      <strong className="text-slate-300">Alternative explanation:</strong>{" "}
                      {hyp.alternative_explanation}
                    </p>
                  )}
                </div>
              </div>

              {hyp.affected_components?.length > 0 && (
                <div className="mt-3 flex flex-wrap items-center gap-1.5">
                  <Layers className="h-3.5 w-3.5 text-slate-400" />
                  <span className="text-xs text-slate-400">Affected components:</span>
                  {hyp.affected_components.map((comp) => (
                    <span
                      key={comp}
                      className="rounded-md border border-slate-700 bg-slate-900 px-2 py-0.5 font-mono text-[11px] text-slate-200"
                    >
                      {comp}
                    </span>
                  ))}
                </div>
              )}
            </article>
          );
        })}
      </div>
    </section>
  );
}
