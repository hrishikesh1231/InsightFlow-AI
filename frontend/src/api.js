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
  workspaces: () => request("/api/v1/workspaces"),
  createWorkspace: (data) => request("/api/v1/workspaces", { method: "POST", body: JSON.stringify(data) }),
  workspace: (id) => request(`/api/v1/workspaces/${encodeURIComponent(id)}`),
  draftWorkspaceSQL: (id, question) => request(`/api/v1/workspaces/${encodeURIComponent(id)}/sql/draft`, { method: "POST", body: JSON.stringify({ question }) }),
  executeWorkspaceSQL: (id, sql) => request(`/api/v1/workspaces/${encodeURIComponent(id)}/sql/execute`, { method: "POST", body: JSON.stringify({ sql }) }),
  discoverWorkspaceRelationships: (id) => request(`/api/v1/workspaces/${encodeURIComponent(id)}/relationships/discover`, { method: "POST" }),
  addDatasetToWorkspace: (id, datasetId) => request(`/api/v1/workspaces/${encodeURIComponent(id)}/datasets`, { method: "POST", body: JSON.stringify({ dataset_id: datasetId }) }),
  removeDatasetFromWorkspace: (id, datasetId) => request(`/api/v1/workspaces/${encodeURIComponent(id)}/datasets/${encodeURIComponent(datasetId)}`, { method: "DELETE" }),
  profile: (id) => request(`/api/v1/datasets/${encodeURIComponent(id)}/profile`),
  semanticCatalog: (id) => request(`/api/v1/datasets/${encodeURIComponent(id)}/semantic-catalog`),
  discoverRelationships: (id) => request(`/api/v1/datasets/${encodeURIComponent(id)}/relationships/discover`, { method: "POST" }),
  deleteDataset: (id) => request(`/api/v1/datasets/${encodeURIComponent(id)}`, { method: "DELETE" }),
  preview: (data) => request("/api/v1/datasets/preview", { method: "POST", body: JSON.stringify(data) }),
  importDataset: (data) => request("/api/v1/datasets/import", { method: "POST", body: JSON.stringify(data) })
};
