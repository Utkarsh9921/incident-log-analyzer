import React, { useState } from "react";
import { ArrowRightLeft, History, Repeat, Trash2, X } from "lucide-react";
import { formatIsoDate, getSeverityStyle } from "../utils/formatters";

export default function HistoryDrawer({
  isOpen,
  onClose,
  historyItems,
  recurringPatterns,
  onLoadIncident,
  onDeleteIncident,
  onCompareIncidents,
  comparisonData,
}) {
  const [activeTab, setActiveTab] = useState("history");
  const [compareIds, setCompareIds] = useState([]);

  if (!isOpen) return null;

  const toggleCompare = (id) => {
    setCompareIds((prev) => {
      if (prev.includes(id)) return prev.filter((x) => x !== id);
      if (prev.length >= 2) return [prev[1], id];
      return [...prev, id];
    });
  };

  return (
    <div className="no-print fixed inset-0 z-50 flex justify-end bg-black/70 backdrop-blur-sm">
      <div className="flex h-full w-full max-w-2xl flex-col border-l border-slate-800 bg-[#0b1120] shadow-2xl">
        {/* Drawer Header */}
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
          <div className="flex items-center gap-2">
            <History className="h-5 w-5 text-sky-400" />
            <h2 className="text-base font-semibold text-slate-100">
              Incident History & Cross-Incident Patterns
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Tabs */}
        <div className="flex border-b border-slate-800 px-5">
          <button
            type="button"
            onClick={() => setActiveTab("history")}
            className={`border-b-2 px-4 py-2.5 text-xs font-semibold transition ${
              activeTab === "history"
                ? "border-sky-400 text-sky-400"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            Saved Analyses ({historyItems.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("recurring")}
            className={`flex items-center gap-1.5 border-b-2 px-4 py-2.5 text-xs font-semibold transition ${
              activeTab === "recurring"
                ? "border-sky-400 text-sky-400"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <Repeat className="h-3.5 w-3.5" />
            Recurring Patterns ({recurringPatterns.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("compare")}
            className={`flex items-center gap-1.5 border-b-2 px-4 py-2.5 text-xs font-semibold transition ${
              activeTab === "compare"
                ? "border-sky-400 text-sky-400"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <ArrowRightLeft className="h-3.5 w-3.5" />
            Compare Incidents
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5">
          {activeTab === "history" && (
            <div className="space-y-3">
              {compareIds.length === 2 && (
                <div className="flex items-center justify-between rounded-lg border border-sky-500/35 bg-sky-500/10 px-3 py-2 text-xs text-sky-200">
                  <span>2 incidents selected for comparison</span>
                  <button
                    type="button"
                    onClick={() => {
                      onCompareIncidents(compareIds[0], compareIds[1]);
                      setActiveTab("compare");
                    }}
                    className="rounded bg-sky-500 px-3 py-1 font-semibold text-slate-950 hover:bg-sky-400"
                  >
                    Compare Selected
                  </button>
                </div>
              )}

              {historyItems.length === 0 ? (
                <p className="py-10 text-center text-sm text-slate-500">
                  No saved incident analyses yet. Run an analysis to persist it in SQLite.
                </p>
              ) : (
                historyItems.map((item) => {
                  const style = getSeverityStyle(item.overall_severity);
                  const isChecked = compareIds.includes(item.incident_id);
                  return (
                    <div
                      key={item.incident_id}
                      className="rounded-xl border border-slate-800 bg-slate-900/70 p-3.5 transition hover:border-slate-700"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className={`rounded px-2 py-0.5 text-[10px] font-bold uppercase ${style.badge}`}>
                              {item.overall_severity}
                            </span>
                            <span className="text-xs font-semibold text-slate-100">
                              {item.incident_title}
                            </span>
                          </div>
                          <p className="text-[11px] text-slate-400">
                            {item.service_name} ({item.environment}) • {item.original_line_count} lines •{" "}
                            {item.token_reduction_percent}% est. token reduction •{" "}
                            {formatIsoDate(item.created_at)}
                          </p>
                        </div>

                        <div className="flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => toggleCompare(item.incident_id)}
                            className={`rounded border px-2 py-1 text-[11px] ${
                              isChecked
                                ? "border-sky-500 bg-sky-500/20 text-sky-300"
                                : "border-slate-700 text-slate-400 hover:text-slate-200"
                            }`}
                          >
                            {isChecked ? "Selected" : "Compare"}
                          </button>
                          <button
                            type="button"
                            onClick={() => onLoadIncident(item.incident_id)}
                            className="rounded bg-slate-800 px-2.5 py-1 text-[11px] font-medium text-sky-300 hover:bg-slate-700"
                          >
                            Load
                          </button>
                          <button
                            type="button"
                            onClick={() => onDeleteIncident(item.incident_id)}
                            title="Delete stored analysis"
                            className="rounded p-1 text-slate-400 hover:bg-rose-500/15 hover:text-rose-400"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          )}

          {activeTab === "recurring" && (
            <div className="space-y-3">
              {recurringPatterns.length === 0 ? (
                <p className="py-10 text-center text-sm text-slate-500">
                  Run multiple analyses to detect recurring error patterns across incidents.
                </p>
              ) : (
                recurringPatterns.map((rp, i) => {
                  const style = getSeverityStyle(rp.severity);
                  return (
                    <div
                      key={i}
                      className="rounded-lg border border-slate-800 bg-slate-900/70 p-3 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className={`rounded px-2 py-0.5 text-[10px] font-bold uppercase ${style.badge}`}>
                          {rp.severity}
                        </span>
                        <span className="text-slate-400">
                          Seen in <strong className="text-slate-200">{rp.incidents_affected}</strong>{" "}
                          incident(s) • Total <strong className="text-slate-200">{rp.total_occurrences}x</strong>
                        </span>
                      </div>
                      <p className="mt-2 font-mono text-[11px] text-slate-200">{rp.pattern}</p>
                      <p className="mt-1 text-[11px] text-slate-400">
                        Services: {rp.services.join(", ")}
                      </p>
                    </div>
                  );
                })
              )}
            </div>
          )}

          {activeTab === "compare" && (
            <div>
              {!comparisonData || comparisonData.length < 2 ? (
                <p className="py-10 text-center text-sm text-slate-500">
                  Go to the <strong>Saved Analyses</strong> tab, select 2 incidents using{" "}
                  <strong>Compare</strong>, and click <strong>Compare Selected</strong>.
                </p>
              ) : (
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  {comparisonData.map((inc) => (
                    <div
                      key={inc.incident_id}
                      className="rounded-xl border border-slate-800 bg-slate-900/80 p-4 text-xs space-y-2"
                    >
                      <div className="font-bold text-slate-100">{inc.incident_title}</div>
                      <div className="text-slate-400">
                        {inc.service_name} ({inc.environment})
                      </div>
                      <div className="divide-y divide-slate-800 pt-2">
                        <div className="flex justify-between py-1">
                          <span className="text-slate-400">Severity</span>
                          <span className="uppercase font-semibold text-slate-200">
                            {inc.overall_severity}
                          </span>
                        </div>
                        <div className="flex justify-between py-1">
                          <span className="text-slate-400">Original Lines</span>
                          <span className="font-mono text-slate-200">
                            {inc.preprocessing.original_line_count}
                          </span>
                        </div>
                        <div className="flex justify-between py-1">
                          <span className="text-slate-400">Unique Patterns</span>
                          <span className="font-mono text-slate-200">
                            {inc.preprocessing.unique_patterns_count}
                          </span>
                        </div>
                        <div className="flex justify-between py-1">
                          <span className="text-slate-400">Token Reduction</span>
                          <span className="font-mono text-emerald-400">
                            {inc.preprocessing.token_metrics.token_reduction_percent}%
                          </span>
                        </div>
                        <div className="flex justify-between py-1">
                          <span className="text-slate-400">Top Hypothesis</span>
                          <span className="text-right text-sky-300">
                            {inc.root_cause_hypotheses?.[0]?.title || "N/A"}
                          </span>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
