import { useEffect, useState } from "react";
import { api, useApi } from "../api";
import { Badge, Card, ErrorBox, Loading } from "../components/ui";
import { formatDate } from "../format";
import { DiagnosticsSettings, RunDetail, RunPage, RunSummary, TraceRecord, TraceStats } from "../types";

const PAGE = 25;

function Block({ label, text }: { label: string; text: string }) {
  if (!text) return null;
  return (
    <details className="trace-block">
      <summary>
        {label} <span className="muted small">({text.length.toLocaleString()} chars)</span>
      </summary>
      <pre>{text}</pre>
    </details>
  );
}

function TraceView({ trace }: { trace: TraceRecord }) {
  return (
    <div className="trace">
      <div className="row">
        <strong>{trace.stage || "call"}</strong>
        <Badge tone={trace.success ? "good" : "bad"}>{trace.success ? "ok" : "failed"}</Badge>
        <span className="muted small">
          {trace.provider}/{trace.model} · {(trace.duration_ms / 1000).toFixed(1)}s · {trace.input_tokens ?? "?"} in /{" "}
          {trace.output_tokens ?? "?"} out tokens
        </span>
      </div>
      {trace.error_message && <p className="error-text">{trace.error_message}</p>}
      <Block label="System prompt" text={trace.system_prompt} />
      <Block label="User prompt" text={trace.user_prompt} />
      <Block label="Raw input" text={trace.raw_input} />
      <Block label="Raw model output" text={trace.raw_output} />
      <Block
        label="Parsed output"
        text={trace.parsed_output ? JSON.stringify(trace.parsed_output, null, 2) : ""}
      />
    </div>
  );
}

function RunRow({ run }: { run: RunSummary }) {
  const [open, setOpen] = useState(false);
  const [detail, setDetail] = useState<RunDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (open && !detail) {
      api<RunDetail>(`/api/diagnostics/runs/${run.evaluation_id}`)
        .then(setDetail)
        .catch((e) => setError(e instanceof Error ? e.message : "Could not load the run"));
    }
  }, [open, detail, run.evaluation_id]);

  return (
    <li className="run">
      <button type="button" className="run-head" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="chevron">{open ? "▾" : "▸"}</span>
        <span className="run-time">{formatDate(run.timestamp)}</span>
        <span className="run-title">{run.job_title ?? "CV / other"}</span>
        <Badge tone={run.success ? "good" : "bad"}>{run.success ? "ok" : "failed"}</Badge>
        <span className="muted small">
          {run.stages} calls · {(run.duration_ms / 1000).toFixed(1)}s · {(run.input_tokens + run.output_tokens).toLocaleString()} tokens ·{" "}
          {run.model}
        </span>
        {run.helpful !== null && <span>{run.helpful ? "👍" : "👎"}</span>}
      </button>
      {open && (
        <div className="run-body">
          {error && <ErrorBox message={error} />}
          {!detail && !error && <Loading />}
          {detail?.traces.map((trace) => <TraceView key={trace.id} trace={trace} />)}
        </div>
      )}
    </li>
  );
}

export function SettingsDiagnostics() {
  const [offset, setOffset] = useState(0);
  const [onlyFailed, setOnlyFailed] = useState(false);
  const runs = useApi<RunPage>(`/api/diagnostics/runs?limit=${PAGE}&offset=${offset}&only_failed=${onlyFailed}`);
  const settings = useApi<DiagnosticsSettings>("/api/diagnostics/settings");
  const stats = useApi<TraceStats>("/api/diagnostics/stats");
  const [form, setForm] = useState<DiagnosticsSettings | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => setForm(settings.data), [settings.data]);

  function refresh() {
    runs.reload();
    stats.reload();
  }

  async function run(action: () => Promise<string>) {
    try {
      setMessage(await action());
      refresh();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Failed");
    }
  }

  if (runs.error) return <ErrorBox message={runs.error} />;
  if (!runs.data || !form) return <Loading />;
  const total = runs.data.total;

  return (
    <>
      <div className="grid-2">
        <Card title="Retention">
          <label className="field">
            Keep the last N evaluation runs
            <input
              type="number"
              min={1}
              max={10000}
              value={form.keep_last}
              onChange={(event) => setForm({ ...form, keep_last: Number(event.target.value) })}
            />
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={form.auto_cleanup}
              onChange={(event) => setForm({ ...form, auto_cleanup: event.target.checked })}
            />
            Clean up automatically after every evaluation
          </label>
          <p className="muted small">
            A run groups all the LLM calls of one evaluation. {stats.data && `Stored: ${stats.data.runs} runs, ${stats.data.traces} calls, ~${Math.round(stats.data.size_bytes / 1024)} KB.`}
          </p>
          <div className="row">
            <button
              type="button"
              className="button"
              onClick={() =>
                run(async () => {
                  await api("/api/diagnostics/settings", { method: "PUT", body: JSON.stringify(form) });
                  settings.reload();
                  return "Settings saved.";
                })
              }
            >
              Save
            </button>
            <button
              type="button"
              className="button ghost"
              onClick={() =>
                run(async () => {
                  const r = await api<{ deleted: number }>("/api/diagnostics/cleanup", { method: "POST" });
                  return `Cleanup removed ${r.deleted} calls.`;
                })
              }
            >
              Clean up now
            </button>
            <button
              type="button"
              className="button ghost"
              onClick={() => {
                if (!window.confirm("Delete ALL stored traces?")) return;
                run(async () => {
                  const r = await api<{ deleted: number }>("/api/diagnostics/traces", { method: "DELETE" });
                  return `Deleted ${r.deleted} calls.`;
                });
              }}
            >
              Clear all
            </button>
          </div>
          {message && <p className="muted small">{message}</p>}
        </Card>
        <Card title="About traces">
          <p className="muted small">
            Every LLM call is recorded with its prompts, raw answer, parsed result, token usage and duration. Use it to
            see why an evaluation went wrong. Prompts contain your CV and profile, so they stay in your local database.
          </p>
        </Card>
      </div>

      <Card title="Evaluation timeline">
        <div className="row">
          <label className="check">
            <input
              type="checkbox"
              checked={onlyFailed}
              onChange={(event) => {
                setOffset(0);
                setOnlyFailed(event.target.checked);
              }}
            />
            Only failed
          </label>
          <button type="button" className="button ghost" onClick={refresh}>
            Refresh
          </button>
        </div>
        {runs.data.runs.length === 0 ? (
          <p className="muted">No traces yet. Evaluate an offer and it will show up here.</p>
        ) : (
          <ul className="runs">
            {runs.data.runs.map((item) => <RunRow key={item.evaluation_id} run={item} />)}
          </ul>
        )}
        <div className="row">
          <button type="button" className="button ghost" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>
            Newer
          </button>
          <span className="muted small">
            {total === 0 ? 0 : offset + 1}–{Math.min(offset + PAGE, total)} of {total}
          </span>
          <button type="button" className="button ghost" disabled={offset + PAGE >= total} onClick={() => setOffset(offset + PAGE)}>
            Older
          </button>
        </div>
      </Card>
    </>
  );
}
