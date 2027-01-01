const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...options.headers }
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message = typeof payload.detail === "string" ? payload.detail : "Request failed. Check that the backend is running.";
    throw new Error(message);
  }
  return payload;
}

export const api = {
  health: () => request("/health/db"),
  connectors: () => request("/api/v1/connectors"),
  datasets: () => request("/api/v1/datasets"),
  profile: (id) => request(`/api/v1/datasets/${encodeURIComponent(id)}/profile`),
  semanticCatalog: (id) => request(`/api/v1/datasets/${encodeURIComponent(id)}/semantic-catalog`),
  typeConversionPreview: (id) => request(`/api/v1/datasets/${encodeURIComponent(id)}/type-conversion/preview`),
  applyTypeConversion: (id) => request(`/api/v1/datasets/${encodeURIComponent(id)}/type-conversion/apply`, { method: "POST" }),
  saveSemanticCatalog: (id, data) => request(`/api/v1/datasets/${encodeURIComponent(id)}/semantic-catalog`, { method: "POST", body: JSON.stringify(data) }),
  deleteDataset: (id) => request(`/api/v1/datasets/${encodeURIComponent(id)}`, { method: "DELETE" }),
  preview: (data) => request("/api/v1/datasets/preview", { method: "POST", body: JSON.stringify(data) }),
  importDataset: (data) => request("/api/v1/datasets/import", { method: "POST", body: JSON.stringify(data) })
};
