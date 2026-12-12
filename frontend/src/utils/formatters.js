export function formatBytes(bytes) {
  if (!bytes || bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const idx = Math.min(units.length - 1, Math.floor(Math.log(bytes) / Math.log(1024)));
  const value = bytes / Math.pow(1024, idx);
  return `${value.toFixed(idx === 0 ? 0 : 1)} ${units[idx]}`;
}

export function getSeverityStyle(severity) {
  const sev = (severity || "info").toLowerCase();
  switch (sev) {
    case "critical":
      return {
        badge: "bg-rose-500/15 text-rose-400 border border-rose-500/40",
        dot: "bg-rose-500",
        text: "text-rose-400",
        borderLeft: "border-l-rose-500",
      };
    case "error":
      return {
        badge: "bg-red-500/15 text-red-400 border border-red-500/35",
        dot: "bg-red-500",
        text: "text-red-400",
        borderLeft: "border-l-red-500",
      };
    case "warning":
      return {
        badge: "bg-amber-500/15 text-amber-400 border border-amber-500/35",
        dot: "bg-amber-500",
        text: "text-amber-400",
        borderLeft: "border-l-amber-500",
      };
    case "recovery":
      return {
        badge: "bg-emerald-500/15 text-emerald-400 border border-emerald-500/35",
        dot: "bg-emerald-500",
        text: "text-emerald-400",
        borderLeft: "border-l-emerald-500",
      };
    case "debug":
      return {
        badge: "bg-slate-500/15 text-slate-400 border border-slate-500/35",
        dot: "bg-slate-400",
        text: "text-slate-400",
        borderLeft: "border-l-slate-500",
      };
    case "info":
    default:
      return {
        badge: "bg-sky-500/15 text-sky-400 border border-sky-500/35",
        dot: "bg-sky-500",
        text: "text-sky-400",
        borderLeft: "border-l-sky-500",
      };
  }
}

export function getPriorityStyle(priority) {
  const p = (priority || "medium").toLowerCase();
  if (p === "high") {
    return "bg-rose-500/15 text-rose-400 border border-rose-500/35";
  }
  if (p === "low") {
    return "bg-slate-500/15 text-slate-300 border border-slate-600/40";
  }
  return "bg-amber-500/15 text-amber-400 border border-amber-500/35";
}

export function formatIsoDate(iso) {
  if (!iso) return "N/A";
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

export function downloadTextFile(filename, content, mimeType = "application/json") {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
