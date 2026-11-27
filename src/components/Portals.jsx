import { useEffect, useState } from "react";
import { api } from "../api.js";

function openPortal(url) {
  if (window.copilot?.openExternal) window.copilot.openExternal(url);
  else window.open(url, "_blank", "noopener");
}

export default function Portals() {
  const [portals, setPortals] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api
      .get("/api/portals")
      .then(setPortals)
      .catch((e) => setError(e.message));
  }, []);

  return (
    <div className="panel" style={{ marginTop: 18 }}>
      <div className="panel-head">
        <h2>GCC job portals</h2>
        <span className="filter-count mono">
          {portals ? portals.length : "…"} portals
        </span>
      </div>
      <p className="empty-hint" style={{ marginTop: 0 }}>
        One-click shortcuts to Gulf job boards. You search and apply yourself —
        the app never submits for you.
      </p>
      {error && <p className="empty-hint">Couldn't load portals: {error}</p>}
      {!portals && !error && <p className="empty-hint">Loading…</p>}
      {portals && (
        <div className="portal-grid">
          {portals.map((p) => (
            <div key={p.url} className="portal-card">
              <div className="portal-card-head">
                <span className="portal-name">{p.name}</span>
                <span className="portal-country">{p.country}</span>
              </div>
              <p className="portal-focus">{p.focus}</p>
              <button
                className="btn-secondary btn-sm"
                onClick={() => openPortal(p.url)}
              >
                Open
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
