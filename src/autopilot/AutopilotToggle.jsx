import { useEffect, useState } from "react";
import { autopilotApi } from "./api.js";

// The single on/off switch shown in Settings. When it flips, the app's sidebar
// learns about it through a window event so the Autopilot tab appears/disappears.
export default function AutopilotToggle() {
  const [enabled, setEnabled] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    autopilotApi
      .settings()
      .then((s) => setEnabled(!!s.enabled))
      .catch((e) => setError(e.message));
  }, []);

  async function toggle() {
    const next = !enabled;
    setBusy(true);
    setError(null);
    try {
      const s = await autopilotApi.saveSettings({ enabled: next });
      setEnabled(!!s.enabled);
      window.dispatchEvent(new CustomEvent("cc-autopilot", { detail: !!s.enabled }));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="panel" style={{ marginTop: 18 }}>
      <div className="panel-head">
        <h2>Autopilot (Beta)</h2>
        <button
          type="button"
          className={`board-toggle ${enabled ? "on" : ""}`}
          onClick={toggle}
          disabled={busy}
          aria-pressed={enabled}
        >
          <input type="checkbox" checked={enabled} readOnly />
          <span>{enabled ? "On" : "Off"}</span>
        </button>
      </div>
      <p className="empty-hint" style={{ marginTop: 0 }}>
        Turns the jobs your scan already finds into a short daily ready-to-apply
        list. Off by default — with it off, nothing else changes.
      </p>
      {error && <div className="banner error">{error}</div>}
    </div>
  );
}
