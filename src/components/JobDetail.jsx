import { useEffect, useState } from "react";
import { api } from "../api.js";
import MatchMeter from "./MatchMeter.jsx";
import CoverLetterSection from "./CoverLetter.jsx";
import KeywordCheck from "./KeywordCheck.jsx";

// "$120k", "$120k–$150k", or null when unknown.
function fmtSalary(job) {
  const lo = job.salary_min;
  const hi = job.salary_max;
  if (!lo && !hi) return null;
  const k = (n) => "$" + Math.round(n / 1000) + "k";
  if (lo && hi && lo !== hi) return k(lo) + "–" + k(hi);
  return k(hi || lo);
}

// Prefer the native in-app browser (Electron). In the dev web build, fall back
// to a new tab.
function openToApply(url, cvPath) {
  if (window.copilot?.openApply) window.copilot.openApply(url, cvPath);
  else window.open(url, "_blank", "noreferrer");
}

// The system default browser, so a login-gated listing opens in a session you
// are already signed into. The web dev build has no shell, so it opens a tab.
function openInBrowser(url) {
  if (window.copilot?.openExternal) window.copilot.openExternal(url);
  else window.open(url, "_blank", "noreferrer");
}

// The link the main Apply button should open: the resolved company/ATS link
// when we have one, otherwise the original listing.
function applyUrl(job) {
  return job.direct_url || job.company_url || job.url;
}
function applyLabel(job) {
  if (job.direct_url || job.company_url) {
    return job.link_type === "careers_page" ? "Open careers page" : "Apply on company site";
  }
  return "Open listing to apply";
}
function linkKind(job) {
  if (job.direct_url || job.company_url) {
    return job.link_type === "careers_page" ? "Careers page" : "Company site";
  }
  return "Original link";
}

const FOLD_KEY = "cc-detail-folds";
function loadFolds() {
  try {
    return { prepare: false, about: false, ...JSON.parse(localStorage.getItem(FOLD_KEY)) };
  } catch {
    return { prepare: false, about: false };
  }
}

// Job details sit in a pane beside the list. Order follows the decision:
// the actions first, then "should I apply?", then the tools to prepare, and
// the full posting last.
export default function JobDetail({ jobId, stage, onClose, onStage, onRemove, onApplyOpened }) {
  const [job, setJob] = useState(null);
  const [error, setError] = useState(null);
  const [latestCvPath, setLatestCvPath] = useState(null);
  const [folds, setFolds] = useState(loadFolds);

  useEffect(() => {
    let alive = true;
    api
      .get(`/api/jobs/${jobId}`)
      .then((j) => alive && setJob(j))
      .catch((err) => alive && setError(err.message));
    // the newest tailored CV is what "Attach CV" in the apply window offers
    api
      .get(`/api/jobs/${jobId}/cv`)
      .then((p) => alive && setLatestCvPath(p && p.length ? p[0] : null))
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [jobId]);

  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  function toggleFold(name) {
    setFolds((f) => {
      const next = { ...f, [name]: !f[name] };
      try {
        localStorage.setItem(FOLD_KEY, JSON.stringify(next));
      } catch {
        /* ignore */
      }
      return next;
    });
  }

  function setStage(next) {
    setJob((j) => ({ ...j, stage: next }));
    onStage?.(job, next);
  }

  if (error) {
    return (
      <aside className="jx-detail">
        <div className="banner error">{error}</div>
      </aside>
    );
  }
  if (!job) {
    return (
      <aside className="jx-detail">
        <div className="muted">Loading…</div>
      </aside>
    );
  }

  const pay = fmtSalary(job);
  // the list may change the stage (its own Mark applied button); prefer that
  const applied = (stage ?? job.stage) !== "Sourced";
  const flags = job.red_flags || [];

  return (
    <aside className="jx-detail" aria-label="Job details">
      <header className="jx-detail-head">
        <MatchMeter score={job.score} size={64} stroke={6} />
        <div className="jx-detail-title">
          <h2>{job.title}</h2>
          <div className="jx-detail-sub">
            {[job.company || "Unknown company", job.location, job.posted].filter(Boolean).join(" · ")}
          </div>
        </div>
        <button className="icon-btn" onClick={onClose} aria-label="Close details">
          ✕
        </button>
      </header>

      <div className="jx-actions">
        <button
          onClick={() => {
            openToApply(applyUrl(job), latestCvPath);
            onApplyOpened?.(job);
          }}
        >
          {applyLabel(job)}
        </button>
        {applied ? (
          <button className="jx-btn ok" onClick={() => setStage("Sourced")} title="Move back to not applied">
            Applied ✓ — move back
          </button>
        ) : (
          <button className="jx-btn soft" onClick={() => setStage("Applied")}>
            Mark applied
          </button>
        )}
        {!applied && (
          <button className="jx-btn danger" onClick={() => onRemove?.(job)}>
            Remove
          </button>
        )}
      </div>
      <p className="jx-note">
        {job.direct_url || job.company_url
          ? "Opens the company's own page — no paywalled job board."
          : "Original listing — may be paywalled. Use “Find company site” below."}{" "}
        You apply yourself; the app never submits for you.
      </p>

      <ApplicationLinks job={job} onSaved={setJob} />

      <div className="jx-facts">
        <div className="jx-fact">
          <span>Pay</span>
          <strong>{pay || "Not listed"}</strong>
        </div>
        <div className="jx-fact">
          <span>Work</span>
          <strong>{job.work_type && job.work_type !== "unknown" ? job.work_type : "Not stated"}</strong>
        </div>
        <div className="jx-fact">
          <span>Type</span>
          <strong>
            {job.employment_type && job.employment_type !== "unknown" ? job.employment_type : "Not stated"}
          </strong>
        </div>
        <div className="jx-fact">
          <span>Link</span>
          <strong>{linkKind(job)}</strong>
        </div>
      </div>

      <div className={`jx-why-grid ${flags.length ? "" : "single"}`}>
        <WhyThisMatch job={job} />
        {flags.length > 0 && (
          <section className="jx-card warn">
            <span className="jx-card-label">Watch out</span>
            <ul>
              {flags.map((f) => (
                <li key={f}>{f}</li>
              ))}
            </ul>
          </section>
        )}
      </div>

      <button className="jx-fold" aria-expanded={folds.prepare} onClick={() => toggleFold("prepare")}>
        <span>
          <strong>Prepare</strong>
          <small>Tailored CV · Cover letter · Keyword check</small>
        </span>
        <span className="jx-fold-mark">{folds.prepare ? "Hide" : "Show"}</span>
      </button>
      {folds.prepare && (
        <div className="jx-fold-body">
          <CVSection job={job} onLatestCv={setLatestCvPath} />
          <CoverLetterSection job={job} />
          <KeywordCheck jobId={job.id} />
        </div>
      )}

      <button className="jx-fold" aria-expanded={folds.about} onClick={() => toggleFold("about")}>
        <span>
          <strong>About the job</strong>
          <small>Requirements · Full description · Score breakdown</small>
        </span>
        <span className="jx-fold-mark">{folds.about ? "Hide" : "Show"}</span>
      </button>
      {folds.about && (
        <div className="jx-fold-body">
          {(job.requirements || []).length > 0 && (
            <section className="detail-section">
              <h3>Requirements</h3>
              <ul className="req-list">
                {job.requirements.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            </section>
          )}
          <section className="detail-section">
            <h3>Full description</h3>
            <div className="job-desc">{job.description || "No description captured."}</div>
          </section>
          <ScoreBreakdown reason={job.score_reason} />
        </div>
      )}
    </aside>
  );
}

// "LinkedIn", "Indeed", "Remotive"... from the listing's address, so the row
// says which job board it came from.
const BOARD_NAMES = {
  "linkedin.com": "LinkedIn", "indeed.com": "Indeed", "glassdoor.com": "Glassdoor",
  "bayt.com": "Bayt", "naukrigulf.com": "Naukri Gulf", "rozee.pk": "Rozee",
  "remotive.com": "Remotive", "weworkremotely.com": "We Work Remotely",
  "remoteok.com": "Remote OK", "himalayas.app": "Himalayas", "wellfound.com": "Wellfound",
  "jobicy.com": "Jobicy", "workingnomads.com": "Working Nomads", "themuse.com": "The Muse",
  "greenhouse.io": "Greenhouse", "lever.co": "Lever", "ashbyhq.com": "Ashby", "workable.com": "Workable",
};
function boardName(url) {
  try {
    const host = new URL(url).hostname.replace(/^www\./, "");
    const key = Object.keys(BOARD_NAMES).find((d) => host === d || host.endsWith("." + d));
    return `Job board (${key ? BOARD_NAMES[key] : host})`;
  } catch {
    return "Job board";
  }
}

// One URL row: the link as selectable text, plus copy / open in your own
// browser (the Mac's default browser, where you are already signed in).
function LinkRow({ label, url, onCopy, copied }) {
  return (
    <div className="link-row">
      <span className="link-row-label">{label}</span>
      <span className="link-row-url mono" title={url}>
        {url}
      </span>
      <button className="btn-secondary btn-sm" onClick={() => onCopy(url)}>
        {copied ? "Copied" : "Copy"}
      </button>
      <button className="btn-secondary btn-sm" onClick={() => openInBrowser(url)}>
        Open in my browser
      </button>
    </div>
  );
}

// Boards paywall or expire their listings, so the company's own careers page is
// often the only way to actually apply. It is resolved best-effort, and always
// editable — a wrong guess should cost one paste to fix.
function ApplicationLinks({ job, onSaved }) {
  const [copied, setCopied] = useState(null);
  const [finding, setFinding] = useState(false);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(job.direct_url || job.company_url || "");
  const [note, setNote] = useState(null);

  const directUrl = job.direct_url || job.company_url || null;
  const directLabel = job.link_type === "careers_page" ? "Company careers page" : "Company job page";
  const boardLabel = boardName(job.url);

  async function copy(url) {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(url);
      setTimeout(() => setCopied((c) => (c === url ? null : c)), 1500);
    } catch {
      setNote("Could not copy — select the link and copy it manually.");
    }
  }

  async function findSite() {
    setFinding(true);
    setNote(null);
    try {
      const res = await api.post(`/api/jobs/${job.id}/find-company-site`, {});
      if (res.direct_url) {
        onSaved({ ...job, direct_url: res.direct_url, link_type: res.link_type, company_url: res.direct_url });
      } else {
        setNote("Couldn't find it — paste the company's careers link yourself.");
        setEditing(true);
      }
    } catch (err) {
      setNote(`Lookup failed: ${err.message}`);
    } finally {
      setFinding(false);
    }
  }

  async function saveDraft() {
    try {
      const updated = await api.patch(`/api/jobs/${job.id}`, { direct_url: draft.trim() });
      onSaved(updated);
      setEditing(false);
      setNote(null);
    } catch (err) {
      setNote(`Could not save: ${err.message}`);
    }
  }

  return (
    <section className="detail-section jx-links">
      <h3>Links</h3>
      <div className="link-rows">
        <LinkRow label={boardLabel} url={job.url} onCopy={copy} copied={copied === job.url} />
        {directUrl && !editing && (
          <LinkRow label={directLabel} url={directUrl} onCopy={copy} copied={copied === directUrl} />
        )}
        {editing ? (
          <div className="link-row">
            <span className="link-row-label">Company site</span>
            <input
              className="link-row-input"
              placeholder="https://company.com/careers"
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && saveDraft()}
              autoFocus
            />
            <button className="btn-secondary btn-sm" onClick={saveDraft}>
              Save
            </button>
            <button
              className="btn-secondary btn-sm"
              onClick={() => {
                setDraft(directUrl || "");
                setEditing(false);
              }}
            >
              Cancel
            </button>
          </div>
        ) : (
          <div className="link-row link-row-actions">
            {!directUrl && (
              <button className="btn-secondary btn-sm" onClick={findSite} disabled={finding}>
                {finding ? "Looking…" : "Find company site"}
              </button>
            )}
            <button
              className="link-btn"
              onClick={() => {
                setDraft(directUrl || "");
                setEditing(true);
              }}
            >
              {directUrl ? "Edit company link" : "Paste it yourself"}
            </button>
          </div>
        )}
      </div>
      {note && <p className="empty-hint">{note}</p>}
    </section>
  );
}

function CVSection({ job, onLatestCv }) {
  const [packs, setPacks] = useState(null);
  const [emphasis, setEmphasis] = useState("");
  const [length, setLength] = useState("concise");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function load() {
    try {
      const p = await api.get(`/api/jobs/${job.id}/cv`);
      setPacks(p);
      onLatestCv?.(p && p.length ? p[0] : null);
    } catch {
      setPacks([]);
    }
  }

  function revealCv(path) {
    if (!path) return;
    if (window.copilot?.showItem) window.copilot.showItem(path);
    else setError("Saved here: " + path);
  }
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [job.id]);

  async function generate() {
    setBusy(true);
    setError(null);
    try {
      await api.post(`/api/jobs/${job.id}/cv`, { answers: { emphasis, length } });
      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="detail-section">
      <h3>Tailored CV</h3>
      <p className="empty-hint" style={{ marginTop: 0 }}>
        An ATS-friendly PDF in the standard layout, built from your profile facts only and
        ordered for this job. Nothing is invented.
      </p>
      <div className="cv-form">
        <label className="field">
          <span className="field-label">What to emphasize (optional)</span>
          <input value={emphasis} onChange={(e) => setEmphasis(e.target.value)} placeholder="e.g. monetization, partnerships" />
        </label>
        <label className="field">
          <span className="field-label">Length</span>
          <select value={length} onChange={(e) => setLength(e.target.value)}>
            <option value="concise">Concise (top 3 bullets/role)</option>
            <option value="detailed">Detailed (up to 6)</option>
          </select>
        </label>
      </div>
      <div className="form-actions">
        <button onClick={generate} disabled={busy}>
          {busy ? "Generating…" : "Generate CV"}
        </button>
      </div>
      {error && <div className="banner error" style={{ marginTop: 10 }}>{error}</div>}
      {packs && packs.length > 0 && (
        <ul className="cv-list">
          {packs.map((p) => (
            <li key={p.id} className="cv-item">
              <div className="cv-item-main">
                <span className="cv-name mono">{p.filename}</span>
                <span className={`cv-badge ${p.used_ai ? "ai" : ""}`}>{p.used_ai ? "AI-worded" : "standard"}</span>
                {p.flags.length > 0 ? (
                  <span className="flag-pill" title={p.flags.join(" | ")}>
                    {p.flags.length} claim{p.flags.length > 1 ? "s" : ""} to check
                  </span>
                ) : (
                  <span className="cv-verified">✓ all traceable</span>
                )}
              </div>
              <a className="link-btn" href={api.fileUrl(`/api/cv/${p.id}/download`)}>
                Download
              </a>
              <button className="btn-secondary btn-sm" onClick={() => revealCv(p.file_path)} title={p.file_path}>
                Reveal in folder
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

// The explanation people actually read: a sentence naming the evidence is
// trusted far more than a number.
function WhyThisMatch({ job }) {
  const lines = job.explanations || [];
  const staleDays = staleAge(job);
  if (lines.length === 0 && !staleDays) return <div />;
  return (
    <section className="jx-card good">
      <span className="jx-card-label">Why this match</span>
      <ul>
        {lines.map((line, i) => (
          <li key={i}>{line}</li>
        ))}
        {staleDays && (
          <li className="why-stale">
            Posted {staleDays} days ago — postings this old are often no longer being filled.
          </li>
        )}
      </ul>
    </section>
  );
}

// Days since the board said it was posted, or null when unknown or recent.
function staleAge(job) {
  if (!job.posted_at) return null;
  const days = Math.floor((Date.now() - new Date(job.posted_at)) / 86400000);
  return days >= 30 ? days : null;
}

function ScoreBreakdown({ reason }) {
  if (!reason || !reason.skills) return null;
  const arrangement = reason.arrangement || reason.remote;
  const role = reason.role || reason.title;
  const eligibility = reason.eligibility || reason.visa;
  const rows = [
    { key: "skills", label: "Skill overlap", cell: reason.skills, matched: reason.skills.matched },
    { key: "role", label: "Role fit", cell: role, note: role?.label },
    { key: "text", label: "Résumé similarity", cell: reason.text },
    { key: "arrangement", label: "Work arrangement", cell: arrangement, note: arrangement?.label },
    { key: "eligibility", label: "Eligibility", cell: eligibility, note: eligibility?.label },
    { key: "domain", label: "Domain overlap", cell: reason.domain, matched: reason.domain?.matched },
  ];
  return (
    <section className="detail-section">
      <h3>Score breakdown</h3>
      {reason.provisional && (
        <p className="score-provisional">Provisional — upload your résumé to score against your real skills.</p>
      )}
      <div className="score-rows">
        {rows.map((r) => {
          const c = r.cell;
          if (!c || typeof c.score !== "number") return null;
          return (
            <div className="score-row" key={r.key}>
              <span className="score-row-label">{r.label}</span>
              <div className="score-row-track">
                <div className="score-row-fill" style={{ width: `${(c.score / c.of) * 100}%` }} />
              </div>
              <span className="score-row-num mono">
                {c.score}/{c.of}
              </span>
              <span className="score-row-note">
                {r.note || (r.matched && r.matched.length > 0 ? r.matched.slice(0, 4).join(", ") : "")}
              </span>
            </div>
          );
        })}
      </div>
    </section>
  );
}
