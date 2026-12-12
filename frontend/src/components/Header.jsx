import React from "react";
import {
  Activity,
  Cpu,
  History,
  Moon,
  RotateCcw,
  ShieldAlert,
  Sparkles,
  Sun,
} from "lucide-react";

export default function Header({
  health,
  analysisMode,
  onOpenHistory,
  historyCount,
  onReset,
  theme,
  onToggleTheme,
}) {
  const backendOnline = health?.status === "ok";
  const aiReady = Boolean(health?.has_gemini_api_key);
  const effectiveLabel =
    analysisMode === "demo"
      ? "Demo / Rule-Based"
      : analysisMode === "ai"
        ? aiReady
          ? `AI (${health?.gemini_model || "Gemini"})`
          : "AI Key Missing"
        : aiReady
          ? `Auto → AI (${health?.gemini_model || "Gemini"})`
          : "Auto → Demo Mode";

  return (
    <header className="no-print sticky top-0 z-30 border-b border-slate-800/90 bg-[#070b14]/95 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3.5 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-sky-500/30 bg-sky-500/10 text-sky-400 shadow-sm shadow-sky-500/10">
            <ShieldAlert className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-lg font-semibold tracking-tight text-slate-100">
                Incident Log Analyzer
              </h1>
              <span className="hidden rounded-full border border-slate-700 bg-slate-800/80 px-2 py-0.5 text-[11px] font-medium text-slate-300 sm:inline-block">
                SRE Workbench
              </span>
            </div>
            <p className="text-xs text-slate-400">
              AI-powered incident investigation
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {/* Backend Status */}
          <div
            className="flex items-center gap-1.5 rounded-lg border border-slate-800 bg-slate-900/90 px-2.5 py-1.5 text-xs"
            title="FastAPI Backend Status"
          >
            <span
              className={`h-2 w-2 rounded-full ${
                backendOnline ? "bg-emerald-400 shadow-[0_0_8px_#34d399]" : "bg-rose-500"
              }`}
            />
            <Activity className="h-3.5 w-3.5 text-slate-400" />
            <span className="text-slate-300">
              {backendOnline ? "Backend Online" : "Backend Offline"}
            </span>
          </div>

          {/* AI / Rule-Based Mode Indicator */}
          <div
            className={`flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs ${
              aiReady && analysisMode !== "demo"
                ? "border-sky-500/30 bg-sky-500/10 text-sky-300"
                : "border-amber-500/30 bg-amber-500/10 text-amber-300"
            }`}
            title="Configured Incident Analysis Engine"
          >
            {aiReady && analysisMode !== "demo" ? (
              <Sparkles className="h-3.5 w-3.5" />
            ) : (
              <Cpu className="h-3.5 w-3.5" />
            )}
            <span>{effectiveLabel}</span>
          </div>

          {/* History Button */}
          <button
            type="button"
            onClick={onOpenHistory}
            className="flex items-center gap-1.5 rounded-lg border border-slate-700/80 bg-slate-800/70 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-sky-500/50 hover:bg-slate-800"
          >
            <History className="h-3.5 w-3.5 text-sky-400" />
            <span>History</span>
            {historyCount > 0 && (
              <span className="rounded-full bg-slate-700 px-1.5 py-0.2 text-[11px] text-slate-200">
                {historyCount}
              </span>
            )}
          </button>

          {/* Theme Toggle */}
          <button
            type="button"
            onClick={onToggleTheme}
            className="flex items-center justify-center rounded-lg border border-slate-700/80 bg-slate-800/70 p-1.5 text-slate-300 transition hover:border-slate-600 hover:text-white"
            title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>

          {/* Reset Workspace */}
          <button
            type="button"
            onClick={onReset}
            className="flex items-center gap-1.5 rounded-lg border border-slate-700/80 bg-slate-800/70 px-3 py-1.5 text-xs font-medium text-slate-300 transition hover:border-rose-500/40 hover:bg-rose-500/10 hover:text-rose-300"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            <span>Reset</span>
          </button>
        </div>
      </div>
    </header>
  );
}
