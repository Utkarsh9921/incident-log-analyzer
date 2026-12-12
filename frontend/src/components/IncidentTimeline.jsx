import React, { useState } from "react";
import { ChevronDown, ChevronUp, Clock } from "lucide-react";
import { getSeverityStyle } from "../utils/formatters";

export default function IncidentTimeline({ timeline }) {
  const [collapsed, setCollapsed] = useState(false);
  const [filter, setFilter] = useState("all");

  if (!timeline || timeline.length === 0) return null;

  const filtered = timeline.filter((item) => {
    if (filter === "all") return true;
    if (filter === "recovery") return item.category === "recovery";
    return item.severity === filter;
  });

  return (
    <section className="print-card rounded-xl border border-slate-800 bg-[#0f172a]/90 p-5 shadow-lg">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          type="button"
          onClick={() => setCollapsed((prev) => !prev)}
          className="flex items-center gap-2 text-left"
        >
          <Clock className="h-4 w-4 text-sky-400" />
          <h3 className="text-sm font-semibold text-slate-100">
            Chronological Incident Timeline ({filtered.length} events)
          </h3>
          {collapsed ? (
            <ChevronDown className="h-4 w-4 text-slate-400" />
          ) : (
            <ChevronUp className="h-4 w-4 text-slate-400" />
          )}
        </button>

        {!collapsed && (
          <div className="no-print flex flex-wrap gap-1.5">
            {["all", "critical", "error", "warning", "info", "recovery"].map((lvl) => (
              <button
                key={lvl}
                type="button"
                onClick={() => setFilter(lvl)}
                className={`rounded-md px-2.5 py-1 text-[11px] font-medium capitalize transition ${
                  filter === lvl
                    ? "bg-sky-500 text-slate-950"
                    : "border border-slate-700 bg-slate-900 text-slate-300 hover:border-slate-600"
                }`}
              >
                {lvl}
              </button>
            ))}
          </div>
        )}
      </div>

      {!collapsed && (
        <div className="mt-4 space-y-3 border-l border-slate-800 pl-4">
          {filtered.map((item, idx) => {
            const effectiveSev = item.category === "recovery" ? "recovery" : item.severity;
            const style = getSeverityStyle(effectiveSev);

            return (
              <div
                key={`${item.timestamp}-${idx}`}
                className="relative rounded-lg border border-slate-800/90 bg-slate-950/60 p-3"
              >
                <span
                  className={`absolute -left-[21px] top-4 h-2.5 w-2.5 rounded-full ring-4 ring-[#0f172a] ${style.dot}`}
                />
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs text-slate-300">{item.timestamp}</span>
                    <span className={`rounded px-2 py-0.5 text-[10px] font-bold uppercase ${style.badge}`}>
                      {item.category === "recovery" ? "recovery" : item.severity}
                    </span>
                    <span className="rounded border border-slate-700 bg-slate-900 px-2 py-0.5 text-[10px] text-slate-300">
                      {item.service}
                    </span>
                  </div>
                  {item.component && (
                    <span className="text-[11px] text-slate-400">component: {item.component}</span>
                  )}
                </div>

                <p className="mt-1.5 text-xs font-medium text-slate-100">{item.event}</p>

                {item.related_pattern && (
                  <p className="mt-1 font-mono text-[11px] text-slate-400">
                    Pattern: {item.related_pattern}
                  </p>
                )}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
