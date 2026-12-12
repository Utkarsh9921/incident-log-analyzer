import React, { useMemo, useState } from "react";
import {
  ArrowUpDown,
  Check,
  ChevronDown,
  ChevronRight,
  Copy,
  Database,
  Search,
} from "lucide-react";
import { getSeverityStyle } from "../utils/formatters";

const SEV_ORDER = { critical: 5, error: 4, warning: 3, info: 2, debug: 1 };

export default function ErrorPatternExplorer({ patterns }) {
  const [search, setSearch] = useState("");
  const [severityFilter, setSeverityFilter] = useState("all");
  const [sortBy, setSortBy] = useState("count");
  const [sortDir, setSortDir] = useState("desc");
  const [expandedId, setExpandedId] = useState(null);
  const [copiedId, setCopiedId] = useState(null);

  const filteredAndSorted = useMemo(() => {
    if (!patterns) return [];
    const q = search.trim().toLowerCase();

    return patterns
      .filter((p) => {
        if (severityFilter !== "all" && p.severity !== severityFilter) return false;
        if (!q) return true;
        return (
          p.pattern.toLowerCase().includes(q) ||
          (p.service || "").toLowerCase().includes(q) ||
          (p.sample_log || "").toLowerCase().includes(q) ||
          (p.exception_name || "").toLowerCase().includes(q)
        );
      })
      .sort((a, b) => {
        let cmp = 0;
        if (sortBy === "count") cmp = a.count - b.count;
        else if (sortBy === "severity")
          cmp = (SEV_ORDER[a.severity] || 0) - (SEV_ORDER[b.severity] || 0);
        else if (sortBy === "first")
          cmp = (a.first_occurrence || "").localeCompare(b.first_occurrence || "");
        else if (sortBy === "last")
          cmp = (a.last_occurrence || "").localeCompare(b.last_occurrence || "");
        return sortDir === "desc" ? -cmp : cmp;
      });
  }, [patterns, search, severityFilter, sortBy, sortDir]);

  if (!patterns || patterns.length === 0) return null;

  const toggleSort = (col) => {
    if (sortBy === col) {
      setSortDir((prev) => (prev === "desc" ? "asc" : "desc"));
    } else {
      setSortBy(col);
      setSortDir("desc");
    }
  };

  const handleCopy = async (pat, e) => {
    e.stopPropagation();
    await navigator.clipboard.writeText(pat.pattern);
    setCopiedId(pat.pattern_id);
    setTimeout(() => setCopiedId(null), 1500);
  };

  return (
    <section className="print-card rounded-xl border border-slate-800 bg-[#0f172a]/90 p-5 shadow-lg">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Database className="h-4 w-4 text-sky-400" />
          <h3 className="text-sm font-semibold text-slate-100">
            Error Pattern Explorer ({filteredAndSorted.length} / {patterns.length} patterns)
          </h3>
        </div>

        <div className="no-print flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search pattern, service, exception..."
              className="w-56 rounded-lg border border-slate-700 bg-slate-950/70 py-1.5 pl-8 pr-3 text-xs text-slate-200 outline-none focus:border-sky-500"
            />
          </div>

          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950/70 px-2.5 py-1.5 text-xs text-slate-200 outline-none focus:border-sky-500"
          >
            <option value="all">All Severities</option>
            <option value="critical">Critical</option>
            <option value="error">Error</option>
            <option value="warning">Warning</option>
            <option value="info">Info</option>
            <option value="debug">Debug</option>
          </select>
        </div>
      </div>

      <div className="overflow-x-auto rounded-lg border border-slate-800">
        <table className="w-full border-collapse text-left text-xs">
          <thead className="bg-slate-950/90 text-[11px] uppercase tracking-wider text-slate-400">
            <tr>
              <th className="w-8 px-3 py-2.5"></th>
              <th className="px-3 py-2.5">Error Pattern</th>
              <th className="px-3 py-2.5">
                <button
                  type="button"
                  onClick={() => toggleSort("severity")}
                  className="inline-flex items-center gap-1 hover:text-white"
                >
                  Severity <ArrowUpDown className="h-3 w-3" />
                </button>
              </th>
              <th className="px-3 py-2.5">
                <button
                  type="button"
                  onClick={() => toggleSort("count")}
                  className="inline-flex items-center gap-1 hover:text-white"
                >
                  Count <ArrowUpDown className="h-3 w-3" />
                </button>
              </th>
              <th className="px-3 py-2.5">
                <button
                  type="button"
                  onClick={() => toggleSort("first")}
                  className="inline-flex items-center gap-1 hover:text-white"
                >
                  First Seen <ArrowUpDown className="h-3 w-3" />
                </button>
              </th>
              <th className="px-3 py-2.5">
                <button
                  type="button"
                  onClick={() => toggleSort("last")}
                  className="inline-flex items-center gap-1 hover:text-white"
                >
                  Last Seen <ArrowUpDown className="h-3 w-3" />
                </button>
              </th>
              <th className="px-3 py-2.5">Service</th>
              <th className="no-print px-3 py-2.5 text-right">Copy</th>
            </tr>
          </thead>

          <tbody className="divide-y divide-slate-800/80 bg-slate-900/40">
            {filteredAndSorted.map((pat) => {
              const isOpen = expandedId === pat.pattern_id;
              const style = getSeverityStyle(pat.severity);

              return (
                <React.Fragment key={pat.pattern_id}>
                  <tr
                    onClick={() => setExpandedId(isOpen ? null : pat.pattern_id)}
                    className="cursor-pointer transition hover:bg-slate-800/50"
                  >
                    <td className="px-3 py-2.5 text-slate-400">
                      {isOpen ? (
                        <ChevronDown className="h-4 w-4" />
                      ) : (
                        <ChevronRight className="h-4 w-4" />
                      )}
                    </td>
                    <td className="max-w-md px-3 py-2.5 font-mono text-[11px] text-slate-200">
                      <div className="line-clamp-2">{pat.pattern}</div>
                    </td>
                    <td className="px-3 py-2.5">
                      <span className={`rounded px-2 py-0.5 text-[10px] font-bold uppercase ${style.badge}`}>
                        {pat.severity}
                      </span>
                    </td>
                    <td className="px-3 py-2.5 font-mono font-bold text-slate-100">{pat.count}</td>
                    <td className="whitespace-nowrap px-3 py-2.5 font-mono text-[11px] text-slate-400">
                      {pat.first_occurrence || "N/A"}
                    </td>
                    <td className="whitespace-nowrap px-3 py-2.5 font-mono text-[11px] text-slate-400">
                      {pat.last_occurrence || "N/A"}
                    </td>
                    <td className="px-3 py-2.5 text-slate-300">{pat.service}</td>
                    <td className="no-print px-3 py-2.5 text-right">
                      <button
                        type="button"
                        onClick={(e) => handleCopy(pat, e)}
                        title="Copy normalized pattern"
                        className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2 py-1 text-[11px] text-slate-300 hover:border-sky-500/50"
                      >
                        {copiedId === pat.pattern_id ? (
                          <Check className="h-3 w-3 text-emerald-400" />
                        ) : (
                          <Copy className="h-3 w-3" />
                        )}
                      </button>
                    </td>
                  </tr>

                  {isOpen && (
                    <tr className="bg-slate-950/90">
                      <td colSpan={8} className="p-4">
                        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                          <div>
                            <div className="mb-1 text-[11px] font-semibold uppercase text-slate-400">
                              Sample Raw Log Entry
                            </div>
                            <pre className="overflow-auto whitespace-pre-wrap rounded border border-slate-800 bg-[#070b14] p-2.5 font-mono text-[11px] text-slate-300">
                              {pat.sample_log}
                            </pre>
                          </div>

                          <div className="space-y-2">
                            <div className="flex flex-wrap gap-3 text-[11px] text-slate-300">
                              <span>
                                <strong>Component:</strong> {pat.component || "N/A"}
                              </span>
                              <span>
                                <strong>Exception:</strong> {pat.exception_name || "N/A"}
                              </span>
                              <span>
                                <strong>Error Code:</strong> {pat.error_code || "N/A"}
                              </span>
                            </div>

                            {pat.stack_trace_snippet && (
                              <div>
                                <div className="mb-1 text-[11px] font-semibold uppercase text-rose-400">
                                  Extracted Stack Trace Snippet
                                </div>
                                <pre className="max-h-40 overflow-auto whitespace-pre-wrap rounded border border-rose-500/25 bg-[#070b14] p-2.5 font-mono text-[11px] text-rose-200">
                                  {pat.stack_trace_snippet}
                                </pre>
                              </div>
                            )}

                            {pat.timestamps?.length > 0 && (
                              <div className="text-[11px] text-slate-400">
                                <strong className="text-slate-300">Recorded timestamps:</strong>{" "}
                                <span className="font-mono">{pat.timestamps.slice(0, 6).join(", ")}</span>
                              </div>
                            )}
                          </div>
                        </div>
                      </td>
                    </tr>
                  )}
                </React.Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
