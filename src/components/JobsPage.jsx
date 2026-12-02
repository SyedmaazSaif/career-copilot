import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api.js";
import { countryOf } from "../countries.js";
import MatchMeter from "./MatchMeter.jsx";
import JobDetail from "./JobDetail.jsx";
import FeedsPanel from "./FeedsPanel.jsx";

// One list, four tabs. The app can only ever know whether you applied -- not
// what happened after -- so there is no pipeline, no analytics and no
// follow-up nagging. Remote roles get their own tab because they are the ones
// you can take from anywhere.
const TABS = [
  { id: "remote", label: "Remote" },
  { id: "jobs", label: "Jobs" },
  { id: "applied", label: "Applied" },
  { id: "removed", label: "Removed" },
];

// Auto-refresh the listing when the page opens if the last scan is older than
// this. A scan takes a few minutes and hits external boards.
const AUTO_REFRESH_HOURS = 3;
const UNDO_MS = 6000;
const REASONS = ["Not relevant", "Wrong location", "Already closed", "Hide this company"];
const PREFS_KEY = "cc-job-filters";

function loadPrefs() {
  try {
    return JSON.parse(localStorage.getItem(PREFS_KEY)) || {};
  } catch {
    return {};
  }
}

function jobCountry(job) {
  return job.country || countryOf(job.location);
}

// "$120k", "$120k–$150k", or null when unknown.
function fmtSalary(job) {
  const lo = job.salary_min;
  const hi = job.salary_max;
  if (!lo && !hi) return null;
  const k = (n) => "$" + Math.round(n / 1000) + "k";
  if (lo && hi && lo !== hi) return k(lo) + "–" + k(hi);
  return k(hi || lo);
}

function ago(iso) {
  if (!iso) return "";
  const ms = Date.now() - new Date(iso).getTime();
  const min = Math.round(ms / 60000);
  if (min < 1) return "just now";
  if (min < 60) return `${min} min ago`;
  const h = Math.round(min / 60);
  if (h < 24) return `${h} hour${h === 1 ? "" : "s"} ago`;
  const d = Math.round(h / 24);
  return `${d} day${d === 1 ? "" : "s"} ago`;
}

function appliedLabel(job) {
  if (!job.applied_at) return "Applied";
  const d = Math.floor((Date.now() - new Date(job.applied_at).getTime()) / 86400000);
  if (d <= 0) return "Applied today";
  if (d === 1) return "Applied yesterday";
  return `Applied ${d} days ago`;
}

export default function JobsPage() {
  const prefs = useMemo(loadPrefs, []);
  const [tab, setTab] = useState(prefs.tab || "remote");
  const [jobs, setJobs] = useState(null);
  const [dismissed, setDismissed] = useState(null);
  const [error, setError] = useState(null);
  const [status, setStatus] = useState(null); // {running, run}
  const [selectedId, setSelectedId] = useState(null);
  const [feedsOpen, setFeedsOpen] = useState(false);
  const [showAddUrl, setShowAddUrl] = useState(false);
  const [addUrl, setAddUrl] = useState("");
  const [addingUrl, setAddingUrl] = useState(false);
  const [companies, setCompanies] = useState([]);
  const [companiesOpen, setCompaniesOpen] = useState(false);

  // filters (strict: a job shows only if it matches every active one)
  const [search, setSearch] = useState("");
  const [newOnly, setNewOnly] = useState(false);
  const [hasSalary, setHasSalary] = useState(!!prefs.hasSalary);
  const [topOnly, setTopOnly] = useState(!!prefs.topOnly);
  const [moreOpen, setMoreOpen] = useState(false);
  const [country, setCountry] = useState(prefs.country || "");
  const [source, setSource] = useState("");
  const [empType, setEmpType] = useState("");
  const [minSalary, setMinSalary] = useState(prefs.minSalary || 0);
  const [flagsOnly, setFlagsOnly] = useState(false);
  const [hideStale, setHideStale] = useState(prefs.hideStale ?? true);

  const [toast, setToast] = useState(null); // {kind, text, jobs?, reason?}
  const [ask, setAsk] = useState(null); // job we may have just applied to
  const pendingRemoval = useRef(null); // {jobs, reason, timer}
  const applyWatch = useRef(null); // {job, blurred}
  const wasRunning = useRef(false);
  const poll = useRef(null);

  // remember the light-weight preferences between visits
  useEffect(() => {
    try {
      localStorage.setItem(
        PREFS_KEY,
        JSON.stringify({ tab, hasSalary, topOnly, country, minSalary, hideStale })
      );
    } catch {
      /* ignore -- preferences just will not persist */
    }
  }, [tab, hasSalary, topOnly, country, minSalary, hideStale]);

  const loadJobs = useCallback(async () => {
    try {
      const list = await api.get(
        `/api/jobs?limit=2000${hideStale ? "" : "&hide_stale=false"}`
      );
      setJobs(list);
      setError(null);
    } catch (e) {
      setError(e.message);
    }
  }, [hideStale]);

  const loadDismissed = useCallback(async () => {
    try {
      setDismissed(await api.get("/api/jobs/dismissed"));
    } catch {
      setDismissed([]);
    }
  }, []);

  useEffect(() => {
    loadJobs();
  }, [loadJobs]);
  useEffect(() => {
    if (tab === "removed") loadDismissed();
  }, [tab, loadDismissed]);
  useEffect(() => {
    api.get("/api/settings/companies").then(setCompanies).catch(() => {});
  }, []);

  // ---------- scanning ----------
  const refreshStatus = useCallback(async () => {
    try {
      const st = await api.get("/api/jobs/scan/status");
      setStatus(st);
      if (wasRunning.current && !st.running) loadJobs(); // a scan just finished
      wasRunning.current = st.running;
    } catch {
      /* backend briefly away; App shows that */
    }
  }, [loadJobs]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const st = await api.get("/api/jobs/scan/status").catch(() => null);
      if (cancelled || !st) return;
      setStatus(st);
      wasRunning.current = st.running;
      const finished =
        st.run?.status === "done" && st.run?.finished_at
          ? new Date(st.run.finished_at).getTime()
          : null;
      if (!st.running && finished !== null && Date.now() - finished > AUTO_REFRESH_HOURS * 3600e3) {
        startScan();
      }
    })();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (status?.running && !poll.current) poll.current = setInterval(refreshStatus, 2000);
    if (!status?.running && poll.current) {
      clearInterval(poll.current);
      poll.current = null;
    }
    return () => {
      if (poll.current) {
        clearInterval(poll.current);
        poll.current = null;
      }
    };
  }, [status?.running, refreshStatus]);

  async function startScan() {
    try {
      const st = await api.post("/api/jobs/scan", {});
      setStatus(st);
      wasRunning.current = true;
    } catch (err) {
      setToast({ kind: "error", text: `Could not start the scan: ${err.message}` });
    }
  }

  async function addByUrl() {
    const url = addUrl.trim();
    if (!url) return;
    setAddingUrl(true);
    try {
      const job = await api.post("/api/jobs/add-by-url", { url });
      setAddUrl("");
      setShowAddUrl(false);
      await loadJobs();
      if (job?.id) setSelectedId(job.id);
      setToast({ kind: "info", text: "Job added." });
    } catch (err) {
      setToast({ kind: "error", text: `Could not add that job: ${err.message}` });
    } finally {
      setAddingUrl(false);
    }
  }

  // ---------- applied / not applied ----------
  async function setStage(job, stage) {
    setJobs((prev) =>
      prev?.map((j) =>
        j.id === job.id
          ? { ...j, stage, applied_at: stage === "Applied" ? j.applied_at || new Date().toISOString() : j.applied_at }
          : j
      )
    );
    try {
      const updated = await api.patch(`/api/jobs/${job.id}`, { stage });
      setJobs((prev) => prev?.map((j) => (j.id === job.id ? updated : j)));
    } catch (err) {
      setToast({ kind: "error", text: `Could not update that job: ${err.message}` });
      loadJobs();
    }
  }

  // ---------- removing, with undo ----------
  // The job disappears at once; the real (permanent) remove is sent only when
  // the undo window closes, so Undo needs nothing from the backend.
  const commitRemoval = useCallback(async () => {
    const p = pendingRemoval.current;
    if (!p) return;
    pendingRemoval.current = null;
    clearTimeout(p.timer);
    try {
      if (p.reason === "Hide this company" && p.jobs.length === 1 && p.jobs[0].company) {
        const res = await api.post("/api/jobs/block-company", { company: p.jobs[0].company });
        const name = (res?.blocked || "").toLowerCase();
        setJobs((prev) =>
          prev?.filter((j) => !(j.stage === "Sourced" && (j.company || "").toLowerCase() === name))
        );
      } else {
        await Promise.all(p.jobs.map((j) => api.post(`/api/jobs/${j.id}/dismiss`, {})));
      }
    } catch (err) {
      setToast({ kind: "error", text: `Could not remove: ${err.message}` });
      loadJobs();
    }
  }, [loadJobs]);

  // send any pending removal if the page goes away mid-undo
  useEffect(() => {
    const flush = () => commitRemoval();
    window.addEventListener("beforeunload", flush);
    return () => {
      window.removeEventListener("beforeunload", flush);
      flush();
    };
  }, [commitRemoval]);

  function removeJobs(list, text) {
    commitRemoval(); // a new removal settles the previous one
    const ids = new Set(list.map((j) => j.id));
    setJobs((prev) => prev?.filter((j) => !ids.has(j.id)));
    if (ids.has(selectedId)) setSelectedId(null);
    const timer = setTimeout(() => {
      commitRemoval();
      setToast((t) => (t?.kind === "removed" ? null : t));
    }, UNDO_MS);
    pendingRemoval.current = { jobs: list, reason: null, timer };
    setToast({ kind: "removed", text, jobs: list, reason: null });
  }

  function removeOne(job) {
    removeJobs([job], `Removed “${job.title}”${job.company ? ` at ${job.company}` : ""}`);
  }

  function undoRemoval() {
    const p = pendingRemoval.current;
    if (!p) return;
    clearTimeout(p.timer);
    pendingRemoval.current = null;
    setJobs((prev) => {
      const have = new Set((prev || []).map((j) => j.id));
      return [...(prev || []), ...p.jobs.filter((j) => !have.has(j.id))];
    });
    setToast(null);
  }

  function pickReason(reason) {
    const p = pendingRemoval.current;
    if (!p) return;
    p.reason = reason;
    // give the user a moment to read the note, then settle
    clearTimeout(p.timer);
    p.timer = setTimeout(() => {
      commitRemoval();
      setToast((t) => (t?.kind === "removed" ? null : t));
    }, UNDO_MS);
    setToast((t) => (t ? { ...t, reason } : t));
  }

  async function undismiss(entry) {
    try {
      await api.del(`/api/jobs/dismissed/${entry.id}`);
      setDismissed((prev) => prev?.filter((r) => r.id !== entry.id));
      setToast({ kind: "info", text: "Put back — the next scan can show it again." });
    } catch (err) {
      setToast({ kind: "error", text: `Could not undo: ${err.message}` });
    }
  }

  async function clearPossiblyClosed() {
    try {
      const res = await api.post("/api/jobs/close-stale", {});
      await loadJobs();
      setToast({ kind: "info", text: `Cleared ${res?.closed ?? 0} possibly-closed job(s).` });
    } catch (err) {
      setToast({ kind: "error", text: err.message });
    }
  }

  // ---------- "Did you apply?" ----------
  // Apply opens the job in another window. When focus comes back to this one
  // afterwards, ask -- so the Applied list stays true without extra clicks.
  function onApplyOpened(job) {
    if (job.stage !== "Sourced") return;
    applyWatch.current = { job, blurred: false };
  }
  useEffect(() => {
    const onBlur = () => {
      if (applyWatch.current) applyWatch.current.blurred = true;
    };
    const onFocus = () => {
      const w = applyWatch.current;
      if (w && w.blurred) {
        applyWatch.current = null;
        setAsk(w.job);
      }
    };
    window.addEventListener("blur", onBlur);
    window.addEventListener("focus", onFocus);
    return () => {
      window.removeEventListener("blur", onBlur);
      window.removeEventListener("focus", onFocus);
    };
  }, []);

  // auto-hide plain info toasts
  useEffect(() => {
    if (!toast || toast.kind === "removed") return;
    const t = setTimeout(() => setToast(null), toast.kind === "error" ? 8000 : 4000);
    return () => clearTimeout(t);
  }, [toast]);

  // ---------- derived lists ----------
  const run = status?.run;
  const running = status?.running;
  const scanAt = !running && run?.status === "done" ? run.started_at : null;
  const isStale = (j) =>
    scanAt && j.last_seen_at && j.stage === "Sourced" &&
    new Date(j.last_seen_at).getTime() < new Date(scanAt).getTime();

  const all = jobs || [];
  const buckets = useMemo(() => {
    const remote = [];
    const other = [];
    const applied = [];
    for (const j of all) {
      if (j.stage !== "Sourced") applied.push(j);
      else if (j.work_type === "remote") remote.push(j);
      else other.push(j);
    }
    return { remote, jobs: other, applied };
  }, [all]);

  const options = useMemo(() => {
    const uniq = (arr) => [...new Set(arr.filter(Boolean))].sort();
    return {
      countries: uniq(all.map(jobCountry)),
      sources: uniq(all.map((j) => j.source)),
      empTypes: uniq(all.map((j) => j.employment_type).filter((t) => t !== "unknown")),
    };
  }, [all]);

  const activeFilters = [
    newOnly && { label: "New this scan", clear: () => setNewOnly(false) },
    hasSalary && { label: "Has salary", clear: () => setHasSalary(false) },
    topOnly && { label: "Match 70+", clear: () => setTopOnly(false) },
    country && { label: country, clear: () => setCountry("") },
    source && { label: source, clear: () => setSource("") },
    empType && { label: empType, clear: () => setEmpType("") },
    minSalary > 0 && { label: `$${minSalary}k+`, clear: () => setMinSalary(0) },
    flagsOnly && { label: "Red flags", clear: () => setFlagsOnly(false) },
  ].filter(Boolean);

  function clearAll() {
    setNewOnly(false);
    setHasSalary(false);
    setTopOnly(false);
    setCountry("");
    setSource("");
    setEmpType("");
    setMinSalary(0);
    setFlagsOnly(false);
    setSearch("");
  }

  const rows = useMemo(() => {
    if (tab === "removed") return [];
    const tokens = search.toLowerCase().split(/\s+/).filter(Boolean);
    const list = buckets[tab].filter((j) => {
      if (tokens.length) {
        const hay = [j.title, j.company, j.location, (j.tags || []).join(" "), j.description]
          .join(" ")
          .toLowerCase();
        if (!tokens.every((t) => hay.includes(t))) return false;
      }
      if (newOnly && !j.is_new) return false;
      if (hasSalary && !(j.salary_max || j.salary_min)) return false;
      if (topOnly && j.score < 70) return false;
      if (country && jobCountry(j) !== country) return false;
      if (source && j.source !== source) return false;
      if (empType && j.employment_type !== empType) return false;
      if (minSalary > 0 && (j.salary_max ?? j.salary_min ?? 0) < minSalary * 1000) return false;
      if (flagsOnly && !(j.red_flags || []).length) return false;
      return true;
    });
    if (tab === "applied") {
      const t = (j) => (j.applied_at ? new Date(j.applied_at).getTime() : 0);
      return list.sort((a, b) => t(b) - t(a));
    }
    return list.sort((a, b) => b.score - a.score);
  }, [tab, buckets, search, newOnly, hasSalary, topOnly, country, source, empType, minSalary, flagsOnly]);

  const grouped = tab === "remote" || tab === "jobs";
  const freshRows = grouped ? rows.filter((j) => j.is_new && !isStale(j)) : [];
  const earlierRows = grouped ? rows.filter((j) => !(j.is_new && !isStale(j))) : rows;
  const staleCount = [...buckets.remote, ...buckets.jobs].filter(isStale).length;
  const totalInTab = tab === "removed" ? (dismissed || []).length : buckets[tab].length;
  const scannedTotal = run?.source_counts
    ? Object.values(run.source_counts).reduce((a, b) => a + b, 0)
    : 0;
  const enabledCompanies = companies.filter((c) => c.enabled);
  const selected = selectedId ? all.find((j) => j.id === selectedId) : null;

  const counts = {
    remote: buckets.remote.length,
    jobs: buckets.jobs.length,
    applied: buckets.applied.length,
    removed: dismissed ? dismissed.length : null,
  };

  function renderRow(job) {
    const pay = fmtSalary(job);
    const stale = isStale(job);
    const active = job.id === selectedId;
    return (
      <div key={job.id} className={`jx-row ${active ? "active" : ""}`}>
        <button
          className="jx-row-main"
          onClick={() => setSelectedId(active ? null : job.id)}
          aria-pressed={active}
        >
          <MatchMeter score={job.score} size={44} stroke={5} />
          <span className="jx-row-text">
            <span className="jx-row-title">
              {job.title}
              {job.is_new && !stale && tab !== "applied" && <span className="new-pill">New</span>}
            </span>
            <span className="jx-row-sub">
              {[job.company || job.source, job.location].filter(Boolean).join(" · ")}
            </span>
          </span>
          <span className="jx-row-meta">
            {tab === "applied" ? (
              <span className="jx-tag ok">{appliedLabel(job)}</span>
            ) : stale ? (
              <span className="jx-tag warn" title="Not seen in the latest scan — likely closed">
                Possibly closed
              </span>
            ) : (
              <>
                {job.work_type && job.work_type !== "unknown" && tab !== "remote" && (
                  <span className={`work-pill work-${job.work_type}`}>{job.work_type}</span>
                )}
                {pay && (
                  <span className="pay-pill mono" title={job.salary_text}>
                    {pay}
                  </span>
                )}
                {(job.red_flags || []).length > 0 && (
                  <span className="flag-pill" title={job.red_flags.join(" · ")}>
                    {job.red_flags.length}
                  </span>
                )}
              </>
            )}
          </span>
        </button>
        <div className="jx-row-actions">
          {job.stage === "Sourced" ? (
            <button className="jx-btn primary" onClick={() => setStage(job, "Applied")}>
              Mark applied
            </button>
          ) : (
            <button className="jx-btn soft" onClick={() => setStage(job, "Sourced")}>
              Move back
            </button>
          )}
          {job.stage === "Sourced" && (
            <button
              className="jx-btn danger icon"
              aria-label={`Remove ${job.title}`}
              title="Remove — it won't come back in future scans"
              onClick={() => removeOne(job)}
            >
              ✕
            </button>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="page page-wide jx-page">
      <header className="page-head" style={{ marginBottom: 12 }}>
        <div>
          <h1>Jobs</h1>
          <p className="page-sub">
            Scanned from your boards, companies and feeds, best match first. You apply
            yourself — the app never submits for you.
          </p>
        </div>
        <div className="head-actions">
          <button className="btn-secondary" onClick={() => setShowAddUrl((v) => !v)}>
            Add job by URL
          </button>
        </div>
      </header>

      {ask && (
        <div className="jx-ask" role="status">
          <div className="jx-ask-text">
            <strong>
              Did you apply to {ask.title}
              {ask.company ? ` at ${ask.company}` : ""}?
            </strong>
            <span>You just came back from the apply page. Yes moves it to Applied with today's date.</span>
          </div>
          <button
            className="jx-btn light"
            onClick={() => {
              setStage(ask, "Applied");
              setAsk(null);
              setToast({ kind: "info", text: "Moved to Applied." });
            }}
          >
            Yes, I applied
          </button>
          <button className="jx-btn ghost" onClick={() => setAsk(null)}>
            Not yet
          </button>
        </div>
      )}

      {showAddUrl && (
        <div className="add-url-row">
          <input
            placeholder="Paste a job posting URL"
            value={addUrl}
            onChange={(e) => setAddUrl(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && addByUrl()}
            autoFocus
          />
          <button onClick={addByUrl} disabled={addingUrl || !addUrl.trim()}>
            {addingUrl ? "Adding…" : "Add"}
          </button>
          <button className="btn-secondary" onClick={() => setShowAddUrl(false)}>
            Cancel
          </button>
        </div>
      )}

      {/* Scan strip */}
      <div className="jx-strip">
        <div className="jx-strip-row">
          <span
            className={`status-dot ${running ? "pending" : run?.status === "error" ? "error" : "ok"}`}
          />
          {running ? (
            <>
              <strong>Scanning your sources…</strong>
              <span className="muted">{scannedTotal} found so far</span>
            </>
          ) : run?.status === "done" ? (
            <>
              <strong>Last scan {ago(run.finished_at || run.started_at)}</strong>
              <span className="muted">
                {run.total_found} listings checked ·{" "}
                {run.total_new > 0 ? (
                  <button className="link-inline" onClick={() => setNewOnly(true)}>
                    {run.total_new} new
                  </button>
                ) : (
                  "0 new"
                )}
              </span>
            </>
          ) : run?.status === "error" ? (
            <strong className="jx-err">Last scan failed: {run.error}</strong>
          ) : (
            <strong>No scan yet — press Scan now to pull today's roles.</strong>
          )}
          {enabledCompanies.length > 0 && (
            <button className="jx-btn soft small" onClick={() => setCompaniesOpen((v) => !v)}>
              Tracking {enabledCompanies.length} companies
            </button>
          )}
          <span className="jx-spacer" />
          <button className="btn-secondary" onClick={() => setFeedsOpen((v) => !v)}>
            {feedsOpen ? "Close feeds" : "Custom feeds"}
          </button>
          <button onClick={startScan} disabled={running}>
            {running ? "Scanning…" : "Scan now"}
          </button>
        </div>
        {running && (
          <>
            <div className="jx-progress">
              <div />
            </div>
            {run?.source_counts && Object.keys(run.source_counts).length > 0 && (
              <div className="mono jx-sources">
                {Object.entries(run.source_counts)
                  .map(([s, n]) => `${s} ${n}`)
                  .join("  ·  ")}
              </div>
            )}
          </>
        )}
        {companiesOpen && (
          <div className="jx-companies">
            {enabledCompanies.map((c) => (
              <span key={c.id} className="jx-chip">
                {c.name}
              </span>
            ))}
            <span className="muted small">Edit this list in Settings › Companies.</span>
          </div>
        )}
      </div>

      {feedsOpen && <FeedsPanel />}

      {/* Tabs */}
      <div className="jx-tabs" role="tablist">
        {TABS.map((t) => (
          <button
            key={t.id}
            role="tab"
            aria-selected={tab === t.id}
            className={`jx-tab ${tab === t.id ? "active" : ""}`}
            onClick={() => {
              setTab(t.id);
              setSelectedId(null);
            }}
          >
            {t.label}
            {counts[t.id] != null && <span className="jx-count">{counts[t.id]}</span>}
          </button>
        ))}
      </div>

      {/* Filters */}
      {tab !== "removed" && (
        <>
          <div className="jx-filters">
            <label className="jx-search">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden="true">
                <circle cx="11" cy="11" r="7" />
                <path d="M20 20l-3.5-3.5" />
              </svg>
              <input
                aria-label="Search jobs"
                placeholder="Search role, company, skill"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </label>
            {[
              ["New this scan", newOnly, setNewOnly],
              ["Has salary", hasSalary, setHasSalary],
              ["Match 70+", topOnly, setTopOnly],
            ].map(([label, on, set]) => (
              <button
                key={label}
                className={`jx-chipbtn ${on ? "on" : ""}`}
                aria-pressed={on}
                onClick={() => set(!on)}
              >
                {label}
              </button>
            ))}
            <button className="jx-chipbtn dark" onClick={() => setMoreOpen((v) => !v)}>
              {moreOpen ? "Fewer filters" : "More filters"}
            </button>
          </div>

          {moreOpen && (
            <div className="jx-more">
              <label className="field">
                <span className="field-label">Country</span>
                <select value={country} onChange={(e) => setCountry(e.target.value)}>
                  <option value="">Any country</option>
                  {options.countries.map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </label>
              <label className="field">
                <span className="field-label">Source</span>
                <select value={source} onChange={(e) => setSource(e.target.value)}>
                  <option value="">All sources</option>
                  {options.sources.map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </select>
              </label>
              <label className="field">
                <span className="field-label">Job type</span>
                <select value={empType} onChange={(e) => setEmpType(e.target.value)}>
                  <option value="">Any type</option>
                  {options.empTypes.map((t) => (
                    <option key={t}>{t}</option>
                  ))}
                </select>
              </label>
              <label className="field">
                <span className="field-label">Min salary ($k / year)</span>
                <input
                  type="number"
                  min="0"
                  step="10"
                  placeholder="e.g. 80"
                  value={minSalary || ""}
                  onChange={(e) => setMinSalary(Number(e.target.value) || 0)}
                />
              </label>
              <label className="jx-check">
                <input type="checkbox" checked={hideStale} onChange={(e) => setHideStale(e.target.checked)} />
                Hide postings older than 30 days
              </label>
              <label className="jx-check">
                <input type="checkbox" checked={flagsOnly} onChange={(e) => setFlagsOnly(e.target.checked)} />
                Only jobs with red flags
              </label>
            </div>
          )}

          <div className="jx-active">
            <span className="muted">
              {rows.length} of {totalInTab} jobs
              {activeFilters.length > 0 ? " — matching all of:" : ""}
            </span>
            {activeFilters.map((f) => (
              <button key={f.label} className="jx-chipbtn on small" onClick={f.clear} aria-label={`Clear ${f.label}`}>
                {f.label} ✕
              </button>
            ))}
            {(activeFilters.length > 0 || search) && (
              <button className="link-btn" onClick={clearAll}>
                Clear all
              </button>
            )}
            {staleCount > 0 && tab !== "applied" && (
              <button className="jx-btn warn small" style={{ marginLeft: "auto" }} onClick={clearPossiblyClosed}>
                Clear {staleCount} possibly closed
              </button>
            )}
          </div>
        </>
      )}

      {error && <div className="banner error">{error}</div>}

      <div className={`jx-split ${selected ? "has-detail" : ""}`}>
        <div className="jx-list">
          {tab === "removed" ? (
            <>
              <p className="empty-hint" style={{ marginTop: 0 }}>
                Removed jobs never come back in scans. Undo takes one off this list so the next
                scan can show it again.
              </p>
              {dismissed === null && <div className="muted">Loading…</div>}
              {dismissed && dismissed.length === 0 && <p className="empty-hint">Nothing removed yet.</p>}
              {(dismissed || []).map((r) => (
                <div key={r.id} className="jx-row">
                  <div className="jx-row-main static">
                    <span className="jx-row-text">
                      <span className="jx-row-title">{r.title || "Untitled role"}</span>
                      <span className="jx-row-sub">
                        {[r.company, r.source].filter(Boolean).join(" · ")}
                      </span>
                    </span>
                  </div>
                  <div className="jx-row-actions">
                    <button className="jx-btn soft" onClick={() => undismiss(r)}>
                      Undo remove
                    </button>
                  </div>
                </div>
              ))}
            </>
          ) : jobs === null ? (
            <div className="muted">Loading jobs…</div>
          ) : rows.length === 0 ? (
            <div className="empty-panel">
              <p>
                {totalInTab === 0
                  ? tab === "applied"
                    ? "Nothing applied yet. Press “Mark applied” on a job once you've sent it."
                    : "No jobs here yet. Press Scan now to pull today's roles."
                  : "No jobs match all of these filters. Clear one to see more."}
              </p>
            </div>
          ) : grouped ? (
            <>
              {freshRows.length > 0 && (
                <>
                  <div className="jx-group">
                    New since last scan <span className="jx-count ok">{freshRows.length}</span>
                  </div>
                  {freshRows.map(renderRow)}
                </>
              )}
              {earlierRows.length > 0 && (
                <>
                  {freshRows.length > 0 && <div className="jx-group">Earlier</div>}
                  {earlierRows.map(renderRow)}
                </>
              )}
            </>
          ) : (
            rows.map(renderRow)
          )}
        </div>

        {selected && (
          <JobDetail
            key={selected.id}
            jobId={selected.id}
            stage={selected.stage}
            onClose={() => setSelectedId(null)}
            onStage={setStage}
            onRemove={removeOne}
            onApplyOpened={onApplyOpened}
          />
        )}
      </div>

      {toast && (
        <div className={`jx-toast ${toast.kind}`} role="status">
          <div className="jx-toast-row">
            <span className="jx-toast-text">{toast.text}</span>
            {toast.kind === "removed" && (
              <button className="jx-btn light" onClick={undoRemoval}>
                Undo
              </button>
            )}
            <button
              className="jx-btn ghost icon"
              aria-label="Dismiss"
              onClick={() => {
                if (toast.kind === "removed") commitRemoval();
                setToast(null);
              }}
            >
              ✕
            </button>
          </div>
          {toast.kind === "removed" && (
            <div className="jx-toast-row">
              <span className="jx-toast-why">Why? (optional)</span>
              {REASONS.filter((r) => r !== "Hide this company" || (toast.jobs?.length === 1 && toast.jobs[0].company)).map((r) => (
                <button
                  key={r}
                  className={`jx-reason ${toast.reason === r ? "on" : ""}`}
                  onClick={() => pickReason(r)}
                >
                  {r}
                </button>
              ))}
            </div>
          )}
          {toast.reason === "Hide this company" && (
            <span className="jx-toast-note">
              Jobs from {toast.jobs[0].company} won't show again (Settings › Companies to never
              show).
            </span>
          )}
        </div>
      )}
    </div>
  );
}
