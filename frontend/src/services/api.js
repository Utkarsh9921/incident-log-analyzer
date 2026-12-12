const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

function apiUrl(path) {
  return `${API_BASE}${path}`;
}

async function handleResponse(res) {
  const contentType = res.headers.get("content-type") || "";
  const isJson = contentType.includes("application/json");
  const data = isJson ? await res.json() : await res.text();

  if (!res.ok) {
    const detail =
      typeof data === "object" && data !== null && data.detail
        ? data.detail
        : typeof data === "string" && data
          ? data
          : `Request failed with status ${res.status}`;
    throw new Error(detail);
  }
  return data;
}

export async function fetchHealth() {
  const res = await fetch(apiUrl("/api/health"));
  return handleResponse(res);
}

export async function fetchSamples() {
  const res = await fetch(apiUrl("/api/samples"));
  return handleResponse(res);
}

export async function fetchSampleDetail(sampleId) {
  const res = await fetch(apiUrl(`/api/samples/${encodeURIComponent(sampleId)}`));
  return handleResponse(res);
}

export async function preprocessLogs(payload) {
  const res = await fetch(apiUrl("/api/preprocess"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse(res);
}

export async function preprocessUploadedFile(file, config) {
  const form = new FormData();
  form.append("file", file);
  form.append("service_name", config.service_name || "unknown-service");
  form.append("environment", config.environment || "Production");
  form.append("time_window", config.time_window || "all");
  form.append("top_n", String(config.top_n || 10));
  if (config.severity_filter) {
    form.append("severity_filter", config.severity_filter);
  }

  const res = await fetch(apiUrl("/api/preprocess/upload"), {
    method: "POST",
    body: form,
  });
  return handleResponse(res);
}

export async function analyzeIncident(payload) {
  const res = await fetch(apiUrl("/api/analyze"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse(res);
}

export async function analyzeUploadedFile(file, config) {
  const form = new FormData();
  form.append("file", file);
  form.append("service_name", config.service_name || "unknown-service");
  form.append("environment", config.environment || "Production");
  form.append("time_window", config.time_window || "all");
  form.append("top_n", String(config.top_n || 10));
  form.append("analysis_mode", config.analysis_mode || "auto");
  form.append("save_history", "true");
  if (config.severity_filter) {
    form.append("severity_filter", config.severity_filter);
  }

  const res = await fetch(apiUrl("/api/analyze/upload"), {
    method: "POST",
    body: form,
  });
  return handleResponse(res);
}

export async function fetchHistory() {
  const res = await fetch(apiUrl("/api/history"));
  return handleResponse(res);
}

export async function fetchHistoryDetail(incidentId) {
  const res = await fetch(apiUrl(`/api/history/${encodeURIComponent(incidentId)}`));
  return handleResponse(res);
}

export async function deleteHistoryItem(incidentId) {
  const res = await fetch(apiUrl(`/api/history/${encodeURIComponent(incidentId)}`), {
    method: "DELETE",
  });
  return handleResponse(res);
}

export async function fetchRecurringPatterns() {
  const res = await fetch(apiUrl("/api/history/patterns"));
  return handleResponse(res);
}
