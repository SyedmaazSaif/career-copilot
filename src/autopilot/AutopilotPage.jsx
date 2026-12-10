import { useCallback, useEffect, useState } from "react";
import { autopilotApi } from "./api.js";
import "./autopilot.css";

const VIEWS = [
  { id: "today", label: "Today" },
  { id: "eligible", label: "All eligible" },
  { id: "done", label: "Applied & skipped" },
  { id: "answers", label: "Answer bank" },
  { id: "settings", label: "Autopilot settings" },
];

function copy(text) {
  try {
    navigator.clipboard?.writeText(text);
  } catch {
    /* clipboard unavailable — the user can select the text */
  }
}

function JobCard({ job, onAction, onOpenApply, busy }) {
  const [showAnswers, setShowAnswers] = useState(false);
  const [pack, setPack] = useState(null);
  const ready = job.status === "pack_ready" && !!job.cv_pack_id;

  async function toggleAnswers() {
    if (showAnswers) {
      setShowAnswers(false);
      return;
    }
    try {
      setPack(await autopilotApi.pack(job.job_id));
      setShowAnswers(true);
    } catch {
      /* the card stays; answers just don't load */
    }
  }

  return (
    <article className={`ap-card ${ready ? "ready" : ""}`}>
      <div className="ap-card-top">
        <div className="ap-card-title">
          <strong>{job.title}</strong>
          <span className="ap-card-company">{job.company}</span>
        </div>
        <span className="ap-score">{job.final_score}</span>
      </div>

      <div className="ap-tags">
        <span className={`ap-tag ap-${job.eligibility}`}>
          {job.eligibility === "blocked"
            ? "blocked"
            : job.eligibility === "open"
              ? "open to you"
              : "unclear location"}
        </span>
        {job.salary_text && <span className="ap-tag ap-pay">{job.salary_text}</span>}
        {job.country && <span className="ap-tag">{job.country}</span>}
      </div>

      {job.ai_reasons?.length > 0 && (
        <ul className="ap-reasons">
          {job.ai_reasons.map((r, i) => (
            <li key={i}>{r}</li>
          ))}
        </ul>
      )}
      {job.ai_gaps?.length > 0 && (
        <ul className="ap-gaps">
          {job.ai_gaps.map((g, i) => (
            <li key={i}>{g}</li>
          ))}
        </ul>
      )}
      {!job.ai_review && job.ai_reasons?.length === 0 && (
        <p className="ap-note">AI review off — using the normal match score.</p>
      )}
      {job.ai_review && !job.ai_reviewed && (
        <p className="ap-note">Not AI-reviewed yet — ranked by the normal match score.</p>
      )}

      <div className="ap-card-actions">
        {(job.status === "applied" || job.status === "skipped") ? (
          <>
            <span className="ap-note">{job.status === "applied" ? "Marked applied" : "Skipped"}</span>
            <button onClick={() => onAction("restore", job)}>Put back on my list</button>
          </>
        ) : !ready ? (
          busy === `prepare-${job.job_id}` || busy === "prepare-today" ? (
            <span className="ap-working" role="status">
              <span className="ap-spinner" aria-hidden="true" />
              Preparing CV, cover letter and answers… this takes about a minute
            </span>
          ) : (
            <button onClick={() => onAction("prepare", job)} disabled={!!busy}>Prepare</button>
          )
        ) : (
          <>
            <button className="primary" onClick={() => onOpenApply(job)}>
              Open &amp; apply
            </button>
            <button className="ok" onClick={() => onAction("applied", job)}>
              I applied
            </button>
            <button className="ghost" onClick={toggleAnswers}>
              {showAnswers ? "Hide answers" : "Answers"}
            </button>
          </>
        )}
        <button className="danger ghost" onClick={() => onAction("skip", job)}>
          Skip
        </button>
      </div>

      {showAnswers && pack && (
        <div className="ap-answers">
          {pack.why_answer && (
            <div className="ap-answer-row">
              <span className="ap-answer-q">Why this role/company</span>
              <span className="ap-answer-a">{pack.why_answer}</span>
              <button onClick={() => copy(pack.why_answer)}>Copy</button>
            </div>
          )}
          {pack.answers.map((a, i) => (
            <div className="ap-answer-row" key={i}>
              <span className="ap-answer-q">{a.question}</span>
              <span className="ap-answer-a">{a.answer}</span>
              <button onClick={() => copy(a.answer)}>Copy</button>
            </div>
          ))}
        </div>
      )}
    </article>
  );
}

export default function AutopilotPage() {
  const [view, setView] = useState("today");
  const [status, setStatus] = useState(null);
  const [today, setToday] = useState(null);
  const [eligible, setEligible] = useState(null);
  const [done, setDone] = useState(null);
  const [answers, setAnswers] = useState(null);
  const [settings, setSettings] = useState(null);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const [toast, setToast] = useState(null);

  const load = useCallback(async () => {
    try {
      const [st, t, e, d] = await Promise.all([
        autopilotApi.status(),
        autopilotApi.today(),
        autopilotApi.eligible(),
        autopilotApi.done(),
      ]);
      setStatus(st);
      setToday(t);
      setEligible(e);
      setDone(d);
      setError(null);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  const loadAnswers = useCallback(async () => {
    try {
      setAnswers(await autopilotApi.answers());
    } catch (err) {
      setError(err.message);
    }
  }, []);

  const loadSettings = useCallback(async () => {
    try {
      setSettings(await autopilotApi.settings());
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (view === "answers") loadAnswers();
    if (view === "settings") loadSettings();
  }, [view, loadAnswers, loadSettings]);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), toast.undoJob ? 10000 : 4000);
    return () => clearTimeout(t);
  }, [toast]);

  async function run() {
    setBusy("run");
    try {
      await autopilotApi.run();
      await load();
      setToast({ text: "Autopilot run finished." });
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(null);
    }
  }

  async function onAction(action, job) {
    setBusy(`${action}-${job.job_id}`);
    try {
      if (action === "prepare") await autopilotApi.prepare(job.job_id);
      if (action === "applied") await autopilotApi.applied(job.job_id);
      if (action === "skip") await autopilotApi.skip(job.job_id);
      if (action === "restore") await autopilotApi.restore(job.job_id);
      await load();
      if (action === "applied" || action === "skip") {
        setToast({
          text: `${action === "applied" ? "Marked applied" : "Skipped"}: ${job.title}`,
          undoJob: job,
        });
      } else if (action === "prepare") {
        setToast({ text: `Ready to apply: ${job.title}` });
      } else if (action === "restore") {
        setToast({ text: `Back on your list: ${job.title}` });
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(null);
    }
  }

  async function openApply(job) {
    try {
      const pack = await autopilotApi.pack(job.job_id);
      const url = job.direct_url || job.url || "";
      const cvPath = pack.cv_path || "";
      // Open the job in the laptop's own browser (Chrome/Safari, with the
      // user's logins), not the in-app window. The tailored CV is shown in
      // Finder at the same time so it is one drag into the application form.
      if (window.copilot?.openExternal) {
        window.copilot.openExternal(url);
        if (cvPath && window.copilot.showItem) window.copilot.showItem(cvPath);
      } else {
        window.open(url, "_blank", "noopener");
      }
    } catch (e) {
      setError(e.message);
    }
  }

  async function prepareToday() {
    setBusy("prepare-today");
    try {
      await autopilotApi.prepareToday();
      await load();
      setToast({ text: "Packs ready for today's list." });
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(null);
    }
  }

  const jobs =
    view === "today" ? (today?.jobs || []) : view === "done" ? (done?.jobs || []) : (eligible?.jobs || []);
  const funnel = (view === "today" ? today?.funnel : eligible?.funnel) || status?.funnel;

  return (
    <div className="page ap">
      <header className="page-head">
        <div>
          <h1>Autopilot</h1>
          <p className="page-sub">
            {funnel
              ? `Remote jobs ${funnel.remote} → you can take ${funnel.take} → strong fit ${funnel.strong}`
              : "Run the Autopilot to build today's list."}
            {status?.last_run_at && (
              <span className="muted"> · last run {new Date(status.last_run_at).toLocaleString()}</span>
            )}
          </p>
        </div>
        <div className="ap-head-actions">
          {status && !status.ai_review && (
            <span className="ap-note">AI review off</span>
          )}
          <button onClick={run} disabled={busy === "run"}>
            {busy === "run" ? "Running…" : "Run now"}
          </button>
        </div>
      </header>

      {error && <div className="banner error">{error}</div>}
      {toast && (
        <div className="banner ok">
          {toast.text}
          {toast.undoJob && (
            <button
              className="link-btn"
              style={{ marginLeft: 12 }}
              onClick={() => {
                const j = toast.undoJob;
                setToast(null);
                onAction("restore", j);
              }}
            >
              Undo
            </button>
          )}
        </div>
      )}

      <div className="jx-tabs" role="tablist" aria-label="Autopilot views">
        {VIEWS.map((v) => (
          <button
            key={v.id}
            role="tab"
            aria-selected={view === v.id}
            className={`jx-tab ${view === v.id ? "active" : ""}`}
            onClick={() => setView(v.id)}
          >
            {v.label}
          </button>
        ))}
      </div>

      {(view === "today" || view === "eligible" || view === "done") && (
        <>
          {view === "today" && (
            <div className="ap-toolbar">
              <button className="btn-secondary" onClick={prepareToday} disabled={busy === "prepare-today"}>
                {busy === "prepare-today" ? `Preparing ${jobs.filter((j) => j.status !== "pack_ready").length} jobs… a few minutes` : "Prepare all"}
              </button>
            </div>
          )}
          {jobs.length === 0 ? (
            <div className="ap-empty">
              {view === "done"
                ? "Nothing applied or skipped from Autopilot yet."
                : status && !status.enabled
                ? "Autopilot is off — turn it on in Settings."
                : "Nothing here yet — run a scan on the Jobs page, then press Run now."}
            </div>
          ) : (
            <div className="ap-list">
              {jobs.map((j) => (
                <JobCard key={j.job_id} job={j} onAction={onAction} onOpenApply={openApply} busy={busy} />
              ))}
            </div>
          )}
        </>
      )}

      {view === "answers" && <AnswerBank answers={answers} onChanged={loadAnswers} />}
      {view === "settings" && (
        <AutopilotSettings settings={settings} onSaved={() => { loadSettings(); load(); }} />
      )}
    </div>
  );
}

function AnswerBank({ answers, onChanged }) {
  const [q, setQ] = useState("");
  const [a, setA] = useState("");

  async function add() {
    if (!q.trim()) return;
    await autopilotApi.addAnswer({ question: q.trim(), answer: a });
    setQ("");
    setA("");
    onChanged();
  }
  async function remove(id) {
    await autopilotApi.deleteAnswer(id);
    onChanged();
  }
  async function update(id, answer) {
    await autopilotApi.updateAnswer(id, { question: answer.question, answer: answer.answer, sort_order: answer.sort_order });
    onChanged();
  }
  async function move(row, dir) {
    const list = [...answers].sort((x, y) => x.sort_order - y.sort_order);
    const idx = list.findIndex((x) => x.id === row.id);
    const swap = list[idx + dir];
    if (!swap) return;
    await autopilotApi.updateAnswer(row.id, { question: row.question, answer: row.answer, sort_order: swap.sort_order });
    await autopilotApi.updateAnswer(swap.id, { question: swap.question, answer: swap.answer, sort_order: row.sort_order });
    onChanged();
  }

  const list = [...(answers || [])].sort((x, y) => x.sort_order - y.sort_order);

  return (
    <div className="ap-answers-bank">
      <div className="ap-add-row">
        <input
          placeholder="Question (e.g. Notice period)"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <input
          placeholder="Your answer"
          value={a}
          onChange={(e) => setA(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && add()}
        />
        <button onClick={add} disabled={!q.trim()}>Add</button>
      </div>
      {!answers && <span className="muted">Loading…</span>}
      {answers && list.length === 0 && <span className="muted">No answers yet.</span>}
      {list.map((row) => (
        <div className="ap-answer-edit" key={row.id}>
          <input
            value={row.question}
            onChange={(e) => update(row.id, { ...row, question: e.target.value })}
          />
          <textarea
            value={row.answer}
            onChange={(e) => update(row.id, { ...row, answer: e.target.value })}
            rows={2}
          />
          <button onClick={() => move(row, -1)} aria-label="Move up">↑</button>
          <button onClick={() => move(row, 1)} aria-label="Move down">↓</button>
          <button className="danger" onClick={() => remove(row.id)}>✕</button>
        </div>
      ))}
    </div>
  );
}

function AutopilotSettings({ settings, onSaved }) {
  const [form, setForm] = useState(null);
  const [region, setRegion] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (settings) setForm({ ...settings });
  }, [settings]);

  if (!form) return <div className="muted">Loading settings…</div>;

  function set(k, v) {
    setForm((f) => ({ ...f, [k]: v }));
  }
  function addRegion() {
    const r = region.trim().toLowerCase();
    if (!r || (form.accepted_regions || []).includes(r)) return;
    set("accepted_regions", [...(form.accepted_regions || []), r]);
    setRegion("");
  }
  function removeRegion(r) {
    set("accepted_regions", (form.accepted_regions || []).filter((x) => x !== r));
  }

  async function save() {
    setSaving(true);
    try {
      await autopilotApi.saveSettings({
        home_country: form.home_country,
        accepted_regions: form.accepted_regions,
        min_score: Number(form.min_score) || 0,
        daily_limit: Number(form.daily_limit) || 10,
        min_monthly_usd: form.min_monthly_usd === "" || form.min_monthly_usd == null
          ? null
          : Number(form.min_monthly_usd),
        ai_review: !!form.ai_review,
      });
      onSaved();
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="ap-settings">
      <label className="field">
        <span className="field-label">Home country</span>
        <input value={form.home_country || ""} onChange={(e) => set("home_country", e.target.value)} />
      </label>

      <div className="field">
        <span className="field-label">Regions that include you</span>
        <div className="term-chips">
          {(form.accepted_regions || []).map((r) => (
            <span className="term-chip" key={r}>
              {r}
              <button className="term-remove" onClick={() => removeRegion(r)} aria-label={`Remove ${r}`}>✕</button>
            </span>
          ))}
        </div>
        <div className="term-add">
          <input
            placeholder="e.g. middle east, apac"
            value={region}
            onChange={(e) => setRegion(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && addRegion()}
          />
          <button className="btn-secondary" onClick={addRegion} disabled={!region.trim()}>Add region</button>
        </div>
      </div>

      <div className="ap-settings-grid">
        <label className="field">
          <span className="field-label">Minimum score</span>
          <input type="number" min="0" max="100" value={form.min_score} onChange={(e) => set("min_score", e.target.value)} />
        </label>
        <label className="field">
          <span className="field-label">Daily limit</span>
          <input type="number" min="1" value={form.daily_limit} onChange={(e) => set("daily_limit", e.target.value)} />
        </label>
        <label className="field">
          <span className="field-label">Minimum pay (monthly USD, blank = none)</span>
          <input
            type="number"
            min="0"
            value={form.min_monthly_usd ?? ""}
            onChange={(e) => set("min_monthly_usd", e.target.value)}
          />
        </label>
      </div>

      <label className="jx-check">
        <input type="checkbox" checked={!!form.ai_review} onChange={(e) => set("ai_review", e.target.checked)} />
        AI fit review (uses your chosen AI provider)
      </label>

      <button onClick={save} disabled={saving}>
        {saving ? "Saving…" : "Save settings"}
      </button>
    </div>
  );
}
