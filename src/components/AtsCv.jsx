import { useEffect, useState } from "react";
import { api } from "../api.js";

// "Your CV in the ATS format": builds a CV from the profile below in the one
// standard ATS layout. Upload a CV (top right) or fill the profile in by hand
// first -- either way the result uses the same layout. The AI model chosen in
// Settings (free Ollama, or your own API key) tidies the wording; it may not
// add or change facts or numbers.
export default function AtsCv() {
  const [ai, setAi] = useState(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.get("/api/ai/status").then(setAi).catch(() => setAi(null));
  }, []);

  async function generate() {
    setBusy(true);
    setError(null);
    try {
      setResult(await api.post("/api/profile/cv", { answers: {} }));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  function reveal(path) {
    if (window.copilot?.showItem) window.copilot.showItem(path);
  }

  const aiReady = ai && (ai.reachable || ai.enabled);
  const aiLabel = !ai
    ? "checking AI…"
    : aiReady
    ? ai.provider === "ollama"
      ? `AI: local Ollama (${ai.model || "model"})`
      : `AI: your API (${ai.model || ai.provider})`
    : "AI not set up — your own wording is used";

  return (
    <div className="panel ats-cv">
      <div className="panel-head">
        <h2>Your CV in the ATS format</h2>
        <span className={`cv-badge ${aiReady ? "ai" : ""}`}>{aiLabel}</span>
      </div>
      <p className="empty-hint" style={{ marginTop: 0 }}>
        Builds a clean, single-column CV that applicant tracking systems read correctly:
        standard section names, real text, simple bullets, bold results. It uses only the
        facts in your profile below — upload a CV with <strong>Upload résumé</strong> or fill
        the sections in yourself. The AI only tidies wording into one-line, verb-first
        bullets and groups your skills; it never adds or changes facts or numbers.
      </p>
      <div className="form-actions">
        <button onClick={generate} disabled={busy}>
          {busy ? "Building your CV…" : result ? "Build again" : "Build my CV"}
        </button>
        {busy && aiReady && <span className="muted">A local model can take a minute or two.</span>}
      </div>
      {error && (
        <div className="banner error" style={{ marginTop: 10 }}>
          {error.includes("409") ? "Fill in your profile (or upload a CV) first." : error}
        </div>
      )}
      {result && (
        <div className="ats-cv-result">
          <div className="cv-item-main">
            <span className="cv-name mono">{result.filename}</span>
            <span className={`cv-badge ${result.used_ai ? "ai" : ""}`}>
              {result.used_ai ? "AI-tidied" : "your wording"}
            </span>
            {result.flags.length === 0 && <span className="cv-verified">✓ all traceable to your profile</span>}
          </div>
          <div className="ats-cv-links">
            <a className="link-btn" href={api.fileUrl(`/api/profile/cv/file/${encodeURIComponent(result.filename)}`)}>
              Download PDF
            </a>
            <a
              className="link-btn"
              href={api.fileUrl(`/api/profile/cv/file/${encodeURIComponent(result.docx_filename)}`)}
            >
              Download Word
            </a>
            {window.copilot?.showItem && (
              <button className="btn-secondary btn-sm" onClick={() => reveal(result.file_path)}>
                Reveal in folder
              </button>
            )}
          </div>
          {result.flags.length > 0 && (
            <ul className="ats-cv-flags">
              {result.flags.map((f, i) => (
                <li key={i}>{f}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
