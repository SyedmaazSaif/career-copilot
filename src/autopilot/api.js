// Autopilot's own fetch helpers, layered on the existing api layer.
import { api } from "../api.js";

export const autopilotApi = {
  settings: () => api.get("/api/autopilot/settings"),
  saveSettings: (s) => api.put("/api/autopilot/settings", s),
  status: () => api.get("/api/autopilot/status"),
  run: () => api.post("/api/autopilot/run"),
  today: () => api.get("/api/autopilot/today"),
  eligible: () => api.get("/api/autopilot/eligible"),
  prepare: (id) => api.post(`/api/autopilot/jobs/${id}/prepare`),
  prepareToday: () => api.post("/api/autopilot/prepare-today"),
  skip: (id) => api.post(`/api/autopilot/jobs/${id}/skip`),
  applied: (id) => api.post(`/api/autopilot/jobs/${id}/applied`),
  restore: (id) => api.post(`/api/autopilot/jobs/${id}/restore`),
  done: () => api.get("/api/autopilot/done"),
  pack: (id) => api.get(`/api/autopilot/jobs/${id}/pack`),
  answers: () => api.get("/api/autopilot/answers"),
  addAnswer: (a) => api.post("/api/autopilot/answers", a),
  updateAnswer: (id, a) => api.put(`/api/autopilot/answers/${id}`, a),
  deleteAnswer: (id) => api.del(`/api/autopilot/answers/${id}`),
};
