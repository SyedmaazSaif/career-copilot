import { useEffect, useState } from "react";
import { api } from "../api.js";

// Custom feeds: any job feed URL (RSS, Atom or JSON) the user wants included
// in every scan. Test first, so a broken feed never silently adds nothing.
// Job boards and target companies keep their own settings in Settings.
const KIND_LABEL = {
  feed: "Feed",
  rss: "RSS",
  greenhouse: "Greenhouse",
  lever: "Lever",
  ashby: "Ashby",
  company: "Careers page",
  url: "Web page",
};

export default function FeedsPanel() {
  const [sources, setSources] = useState(null);
  const [url, setUrl] = useState("");
  const [name, setName] = useState("");
  const [test, setTest] = useState(null); // {count, sample, ok} | null
  const [busy, setBusy] = useState(null); // "test" | "add" | null
  const [error, setError] = useState(null);

  async function load() {
    try {
      setSources(await api.get("/api/settings/sources"));
    } catch (e) {
      setError(e.message);
    }
  }
  useEffect(() => {
    load();
  }, []);

  async function runTest() {
    if (!url.trim()) return;
    setBusy("test");
    setError(null);
    setTest(null);
    try {
      setTest(await api.post("/api/settings/sources/test", { kind: "feed", value: url.trim(), label: name.trim() }));
    } catch (e) {
      setError(`Test failed: ${e.message}`);
    } finally {
      setBusy(null);
    }
  }

  async function add() {
    if (!url.trim()) return;
    setBusy("add");
    setError(null);
    try {
      await api.post("/api/settings/sources", {
        kind: "feed",
        value: url.trim(),
        label: name.trim() || hostOf(url),
        enabled: true,
      });
      setUrl("");
      setName("");
      setTest(null);
      await load();
    } catch (e) {
      setError(e.message.includes("409") || e.message.includes("already") ? "That feed is already in your list." : e.message);
    } finally {
      setBusy(null);
    }
  }

  async function toggle(src) {
    try {
      await api.put(`/api/settings/sources/${src.id}`, { ...src, enabled: !src.enabled });
      await load();
    } catch (e) {
      setError(e.message);
    }
  }

  async function remove(src) {
    try {
      await api.del(`/api/settings/sources/${src.id}`);
      await load();
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <section className="jx-feeds" aria-label="Custom feeds">
      <div className="jx-feeds-head">
        <h2>Custom feeds</h2>
        <span className="muted small">
          Added to every scan, next to your job boards and companies (those stay in Settings).
        </span>
      </div>

      <div className="jx-feed-form">
        <label className="field" style={{ flex: "2 1 320px" }}>
          <span className="field-label">Feed URL (RSS, Atom or JSON)</span>
          <input
            placeholder="https://weworkremotely.com/categories/remote-product-jobs.rss"
            value={url}
            onChange={(e) => {
              setUrl(e.target.value);
              setTest(null);
            }}
            onKeyDown={(e) => e.key === "Enter" && runTest()}
          />
        </label>
        <label className="field" style={{ flex: "1 1 160px" }}>
          <span className="field-label">Name (optional)</span>
          <input placeholder="e.g. WWR product" value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <div className="jx-feed-buttons">
          <button className="btn-secondary" onClick={runTest} disabled={!url.trim() || busy}>
            {busy === "test" ? "Testing…" : "Test"}
          </button>
          <button onClick={add} disabled={!url.trim() || busy || (test && !test.ok)}>
            {busy === "add" ? "Adding…" : "Add feed"}
          </button>
        </div>
      </div>

      {test && (
        <div className={`jx-feed-test ${test.ok ? "ok" : "bad"}`}>
          {test.ok ? (
            <>
              <strong>Works — {test.count} job{test.count === 1 ? "" : "s"} found.</strong>
              <ul>
                {test.sample.map((s, i) => (
                  <li key={i}>
                    {s.title}
                    {s.company ? ` — ${s.company}` : ""}
                    {s.location ? ` · ${s.location}` : ""}
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <strong>No jobs found at that address. Check it's a job feed (RSS, Atom or JSON), not a normal web page.</strong>
          )}
        </div>
      )}
      {error && <div className="banner error">{error}</div>}

      <div className="jx-feed-list">
        {sources === null && <span className="muted">Loading…</span>}
        {sources && sources.length === 0 && <span className="muted">No custom feeds yet.</span>}
        {(sources || []).map((s) => (
          <div key={s.id} className={`jx-feed-item ${s.enabled ? "" : "off"}`}>
            <span className="jx-chip">{KIND_LABEL[s.kind] || s.kind}</span>
            <span className="jx-feed-name">{s.label || s.value}</span>
            <span className="mono jx-feed-url" title={s.value}>
              {s.value}
            </span>
            <label className="jx-check">
              <input type="checkbox" checked={s.enabled} onChange={() => toggle(s)} />
              In scans
            </label>
            <button className="jx-btn danger icon" aria-label={`Remove ${s.label || s.value}`} onClick={() => remove(s)}>
              ✕
            </button>
          </div>
        ))}
      </div>
    </section>
  );
}

function hostOf(u) {
  try {
    return new URL(u).hostname.replace(/^www\./, "");
  } catch {
    return u.slice(0, 30);
  }
}
