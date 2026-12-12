import React, { useRef, useState } from "react";
import {
  FileText,
  Filter,
  Play,
  SlidersHorizontal,
  Sparkles,
  Terminal,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { formatBytes } from "../utils/formatters";

export default function LogInputPanel({
  rawLogs,
  onChangeRawLogs,
  uploadedFile,
  onSelectFile,
  onRemoveFile,
  config,
  onChangeConfig,
  samples,
  selectedSampleId,
  onSelectSample,
  onPreprocess,
  onAnalyze,
  isRunning,
}) {
  const fileInputRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);

  const handleFiles = (files) => {
    if (!files || files.length === 0) return;
    const file = files[0];
    onSelectFile(file);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    handleFiles(e.dataTransfer.files);
  };

  const hasInput = Boolean(rawLogs.trim() || uploadedFile);

  return (
    <section className="no-print grid grid-cols-1 gap-5 lg:grid-cols-12">
      {/* Left 8 cols: Sample selector + Log textarea + Drag & drop upload */}
      <div className="flex flex-col gap-4 rounded-xl border border-slate-800 bg-[#0f172a]/90 p-5 shadow-lg lg:col-span-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Terminal className="h-4 w-4 text-sky-400" />
            <h2 className="text-sm font-semibold text-slate-100">Raw Log Input</h2>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="sample-select" className="text-xs font-medium text-slate-400">
              Load Sample Incident:
            </label>
            <select
              id="sample-select"
              value={selectedSampleId}
              onChange={(e) => onSelectSample(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-200 outline-none transition focus:border-sky-500"
            >
              <option value="">-- Select a sample dataset --</option>
              {samples.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.title} ({s.line_count} lines)
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Drag-and-drop file upload zone */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          className={`flex flex-wrap items-center justify-between gap-3 rounded-lg border border-dashed px-4 py-3 transition ${
            isDragging
              ? "border-sky-400 bg-sky-500/10"
              : "border-slate-700 bg-slate-950/50 hover:border-slate-600"
          }`}
        >
          <div className="flex items-center gap-3">
            <UploadCloud className="h-5 w-5 text-sky-400" />
            <div className="text-xs">
              <p className="font-medium text-slate-200">
                Drag & drop a log file here, or{" "}
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="text-sky-400 underline underline-offset-2 hover:text-sky-300"
                >
                  browse files
                </button>
              </p>
              <p className="text-slate-400">Supports .log, .txt, and .json files (up to 5 MB)</p>
            </div>
          </div>

          <input
            ref={fileInputRef}
            type="file"
            accept=".log,.txt,.json,text/plain,application/json"
            className="hidden"
            onChange={(e) => handleFiles(e.target.files)}
          />

          {uploadedFile && (
            <div className="flex items-center gap-2 rounded-lg border border-emerald-500/35 bg-emerald-500/10 px-3 py-1.5 text-xs text-emerald-300">
              <FileText className="h-3.5 w-3.5" />
              <span className="max-w-[180px] truncate font-medium">{uploadedFile.name}</span>
              <span className="text-emerald-400/80">({formatBytes(uploadedFile.size)})</span>
              <button
                type="button"
                onClick={onRemoveFile}
                title="Remove uploaded file"
                className="ml-1 rounded p-0.5 text-emerald-300 hover:bg-rose-500/20 hover:text-rose-300"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          )}
        </div>

        {/* Raw log textarea */}
        <textarea
          value={rawLogs}
          onChange={(e) => onChangeRawLogs(e.target.value)}
          rows={12}
          spellCheck={false}
          placeholder="Paste raw application, Nginx, PostgreSQL, Python traceback, or JSON logs here..."
          className="w-full rounded-lg border border-slate-800 bg-[#070b14] p-3.5 font-mono text-xs leading-relaxed text-slate-200 placeholder-slate-500 outline-none transition focus:border-sky-500/70"
        />

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="text-xs text-slate-400">
            {rawLogs.trim()
              ? `${rawLogs.split(/\r?\n/).filter((l) => l.trim()).length} non-empty lines ready`
              : "No logs entered yet"}
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              disabled={!hasInput || isRunning}
              onClick={onPreprocess}
              className="flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800/80 px-4 py-2 text-xs font-semibold text-slate-200 transition hover:border-sky-500/50 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-45"
            >
              <Filter className="h-3.5 w-3.5 text-sky-400" />
              <span>Preview Preprocessing</span>
            </button>

            <button
              type="button"
              disabled={!hasInput || isRunning}
              onClick={onAnalyze}
              className="flex items-center gap-2 rounded-lg bg-sky-500 px-5 py-2 text-xs font-semibold text-slate-950 shadow-md shadow-sky-500/20 transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-45"
            >
              <Play className="h-3.5 w-3.5 fill-current" />
              <span>{isRunning ? "Analyzing..." : "Analyze Incident"}</span>
            </button>
          </div>
        </div>
      </div>

      {/* Right 4 cols: Incident Configuration Panel */}
      <div className="flex flex-col justify-between gap-4 rounded-xl border border-slate-800 bg-[#0f172a]/90 p-5 shadow-lg lg:col-span-4">
        <div className="space-y-4">
          <div className="flex items-center gap-2 border-b border-slate-800 pb-3">
            <SlidersHorizontal className="h-4 w-4 text-sky-400" />
            <h2 className="text-sm font-semibold text-slate-100">Incident Configuration</h2>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-300">
              Service Name
            </label>
            <input
              type="text"
              value={config.service_name}
              onChange={(e) => onChangeConfig({ ...config, service_name: e.target.value })}
              placeholder="e.g. checkout-api"
              className="w-full rounded-lg border border-slate-700/90 bg-slate-950/70 px-3 py-2 text-xs text-slate-100 outline-none transition focus:border-sky-500"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">
                Environment
              </label>
              <select
                value={config.environment}
                onChange={(e) => onChangeConfig({ ...config, environment: e.target.value })}
                className="w-full rounded-lg border border-slate-700/90 bg-slate-950/70 px-3 py-2 text-xs text-slate-100 outline-none transition focus:border-sky-500"
              >
                <option value="Production">Production</option>
                <option value="Staging">Staging</option>
                <option value="Development">Development</option>
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">
                Time Window
              </label>
              <select
                value={config.time_window}
                onChange={(e) => onChangeConfig({ ...config, time_window: e.target.value })}
                className="w-full rounded-lg border border-slate-700/90 bg-slate-950/70 px-3 py-2 text-xs text-slate-100 outline-none transition focus:border-sky-500"
              >
                <option value="all">All Logs</option>
                <option value="15m">Last 15 minutes</option>
                <option value="1h">Last 1 hour</option>
                <option value="6h">Last 6 hours</option>
                <option value="24h">Last 24 hours</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">
                Top N Patterns
              </label>
              <select
                value={config.top_n}
                onChange={(e) => onChangeConfig({ ...config, top_n: Number(e.target.value) })}
                className="w-full rounded-lg border border-slate-700/90 bg-slate-950/70 px-3 py-2 text-xs text-slate-100 outline-none transition focus:border-sky-500"
              >
                <option value={5}>Top 5</option>
                <option value={10}>Top 10</option>
                <option value={15}>Top 15</option>
                <option value={20}>Top 20</option>
                <option value={30}>Top 30</option>
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">
                Severity Filter
              </label>
              <select
                value={config.severity_filter}
                onChange={(e) => onChangeConfig({ ...config, severity_filter: e.target.value })}
                className="w-full rounded-lg border border-slate-700/90 bg-slate-950/70 px-3 py-2 text-xs text-slate-100 outline-none transition focus:border-sky-500"
              >
                <option value="">All Severities</option>
                <option value="critical">Critical Only</option>
                <option value="error">Error & Critical</option>
                <option value="warning">Warning & Above</option>
                <option value="info">Info & Above</option>
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium text-slate-300">
              <Sparkles className="h-3.5 w-3.5 text-sky-400" />
              <span>Analysis Engine Mode</span>
            </label>
            <select
              value={config.analysis_mode}
              onChange={(e) => onChangeConfig({ ...config, analysis_mode: e.target.value })}
              className="w-full rounded-lg border border-slate-700/90 bg-slate-950/70 px-3 py-2 text-xs text-slate-100 outline-none transition focus:border-sky-500"
            >
              <option value="auto">Auto (AI if configured, else Demo)</option>
              <option value="demo">Demo / Rule-Based (Offline)</option>
              <option value="ai">AI Mode (Gemini API Required)</option>
            </select>
          </div>
        </div>

        <div className="rounded-lg border border-slate-800/90 bg-slate-950/60 p-3 text-[11px] leading-relaxed text-slate-400">
          <strong className="text-slate-300">Privacy & Token Optimization:</strong> Raw logs are
          deduplicated, grouped into normalized patterns, and sanitized locally before any LLM call.
          Logs are framed strictly as untrusted diagnostic evidence.
        </div>
      </div>
    </section>
  );
}
