const BASE = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1"
).replace(/\/$/, "");
export async function apiFetch(endpoint, options = {}) {
  const token = localStorage.getItem("forgeai_access_token");
  const form = options.body instanceof FormData;
  const headers = {
    ...(form ? {} : options.body ? { "Content-Type": "application/json" } : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...options.headers,
  };
  const response = await fetch(`${BASE}${endpoint}`, { ...options, headers });
  if (response.status === 204) return null;
  const ct = response.headers.get("content-type") || "";
  const data = ct.includes("application/json")
    ? await response.json()
    : await response.text();
  if (!response.ok)
    throw new Error(
      typeof data === "object" && data
        ? data.detail || data.message || JSON.stringify(data)
        : data || `Request failed (${response.status})`,
    );
  return data;
}
export const api = {
  register: (p) =>
    apiFetch("/auth/register", { method: "POST", body: JSON.stringify(p) }),
  login: (p) =>
    apiFetch("/auth/login", { method: "POST", body: JSON.stringify(p) }),
  me: () => apiFetch("/auth/me"),
  projects: () => apiFetch("/projects"),
  createProject: (p) =>
    apiFetch("/projects", { method: "POST", body: JSON.stringify(p) }),
  project: (id) => apiFetch(`/projects/${id}`),
  documents: (id) => apiFetch(`/projects/${id}/documents`),
  uploadDocument: (id, file) => {
    const f = new FormData();
    f.append("file", file);
    return apiFetch(`/projects/${id}/documents`, { method: "POST", body: f });
  },
  deleteDocument: (id, did) =>
    apiFetch(`/projects/${id}/documents/${did}`, { method: "DELETE" }),
  startIntake: (id) =>
    apiFetch(`/projects/${id}/intake/start`, { method: "POST" }),
  answerIntake: (id, rid, answer) =>
    apiFetch(`/projects/${id}/intake/${rid}/answer`, {
      method: "POST",
      body: JSON.stringify({ answer }),
    }),
  search: (id, query) =>
    apiFetch(`/projects/${id}/search`, {
      method: "POST",
      body: JSON.stringify({ query, match_count: 5, similarity_threshold: 0 }),
    }),
  reviewGroundability: (id) =>
    apiFetch(`/projects/${id}/intake/groundability/review`, {
      method: "POST",
    }),
  generateAgent: (id) =>
    apiFetch(`/projects/${id}/agents/generate`, {
      method: "POST",
    }),

  agents: (id) => apiFetch(`/projects/${id}/agents`),
  generateEvaluation: (projectId, agentVersionId) =>
    apiFetch(`/projects/${projectId}/evaluations/generate`, {
      method: "POST",
      body: JSON.stringify({
        agent_version_id: agentVersionId,
      }),
    }),

  generateEvaluations: (projectId, agentId, versionId) =>
    apiFetch(
      `/projects/${projectId}/agents/${agentId}/versions/${versionId}/evaluations/generate`,
      { method: "POST" },
    ),
  runEvaluations: (projectId, agentId, versionId, suiteId) =>
    apiFetch(
      `/projects/${projectId}/agents/${agentId}/versions/${versionId}/evaluations/suites/${suiteId}/run`,
      { method: "POST" },
    ),
  optimizeAgent: (
    projectId,
    agentId,
    versionId,
    suiteId,
    evaluationRunId,
    maxIterations = 3,
  ) =>
    apiFetch(
      `/projects/${projectId}/agents/${agentId}/versions/${versionId}/evaluations/suites/${suiteId}/optimize?evaluation_run_id=${encodeURIComponent(evaluationRunId)}&max_iterations=${maxIterations}`,
      { method: "POST" },
    ),
  chatWithAgent: (projectId, agentId, versionId, message, history = []) =>
    apiFetch(
      `/projects/${projectId}/agents/${agentId}/versions/${versionId}/chat`,
      {
        method: "POST",
        body: JSON.stringify({ message, history }),
      },
    ),
  getAgentReport: (projectId, agentId, versionId) =>
    apiFetch(
      `/projects/${projectId}/agents/${agentId}/versions/${versionId}/evaluations/report`,
    ),
  latestIntake: (id) => apiFetch(`/projects/${id}/intake/latest`),

  savedGroundability: (id) => apiFetch(`/projects/${id}/intake/groundability`),

  evaluationHistory: (projectId, agentId, versionId) =>
    apiFetch(
      `/projects/${projectId}/agents/${agentId}/versions/${versionId}/evaluations/history`,
    ),
  chatWithAgent: (
    projectId,
    agentId,
    versionId,
    message,
    history = [],
    conversationId = null,
  ) =>
    apiFetch(
      `/projects/${projectId}/agents/${agentId}/versions/${versionId}/chat`,
      {
        method: "POST",
        body: JSON.stringify({
          message,
          history,
          conversation_id: conversationId,
        }),
      },
    ),
  getAgentConversation: (projectId, agentId, versionId) =>
    apiFetch(
      `/projects/${projectId}/agents/${agentId}/versions/${versionId}/conversation`,
    ),
};
