// Thin fetch layer over the local FastAPI backend.
const BASE = window.copilot?.backendUrl ?? "http://127.0.0.1:8000";

// Per-launch secret. In Electron it comes from the shell (via preload); in a
// plain `npm run web` dev browser it comes from the Vite env var
// VITE_COPILOT_TOKEN (set to the same value as COPILOT_TOKEN on the backend).
const TOKEN = window.copilot?.token ?? (import.meta.env?.VITE_COPILOT_TOKEN || "");

function headers(extra) {
  const h = { "X-Copilot-Token": TOKEN, ...(extra || {}) };
  return h;
}

async function req(method, path, body) {
  const opts = { method, headers: headers() };
  if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(`${BASE}${path}`, opts);
  if (!res.ok) {
    let detail = `${res.status}`;
    try {
      const data = await res.json();
      detail = data.detail ? JSON.stringify(data.detail) : detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  if (res.status === 204) return null;
  return res.json();
}

async function upload(path, file, fields = {}) {
  const form = new FormData();
  form.append("file", file);
  for (const [k, v] of Object.entries(fields)) {
    if (v != null && v !== "") form.append(k, v);
  }
  const res = await fetch(`${BASE}${path}`, {
    method: "POST",
    body: form,
    headers: headers(),
  });
  if (!res.ok) {
    let detail = `${res.status}`;
    try {
      const data = await res.json();
      detail = data.detail ? JSON.stringify(data.detail) : detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  get: (p) => req("GET", p),
  post: (p, b) => req("POST", p, b),
  put: (p, b) => req("PUT", p, b),
  patch: (p, b) => req("PATCH", p, b),
  del: (p) => req("DELETE", p),
  upload,
  health: () => req("GET", "/health"),
  // Absolute URL for a backend file (downloads open in the in-app browser).
  fileUrl: (p) => `${BASE}${p}`,
};
