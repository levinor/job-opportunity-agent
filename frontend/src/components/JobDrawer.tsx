import { useEffect } from "react";
import { Link } from "react-router-dom";
import { useApi } from "../api";
import { formatDate, formatDuration } from "../format";
import { RankedJob, StageChange, STAGE_LABELS } from "../types";
import { FeedbackButtons } from "./FeedbackButtons";
import { CareerProjectionSection, LocationAlert, LocationAssessmentSection, ScoreBreakdown } from "./LocationAssessment";
import { StageSelect } from "./StageSelect";
import { Badge, ScoreBadge } from "./ui";

interface Props {
  job: RankedJob;
  onClose: () => void;
  onPatch: (jobId: string, patch: Partial<RankedJob>) => void;
}

function Bullets({ title, items, tone }: { title: string; items: string[]; tone: "good" | "warn" | "bad" }) {
  if (items.length === 0) return null;
  return (
    <section className="drawer-section">
      <h3>
        <Badge tone={tone}>{title}</Badge>
      </h3>
      <ul>
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </section>
  );
}

// Side panel with everything known about one job: explanation, stage history, feedback.
export function JobDrawer({ job, onClose, onPatch }: Props) {
  const history = useApi<StageChange[]>(`/api/pipeline/${encodeURIComponent(job.job_id)}/history?v=${job.stage}`);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <>
      <div className="drawer-backdrop" onClick={onClose} />
      <aside className="drawer" aria-label="Job details">
        <header className="drawer-header">
          <div>
            <h2>{job.title}</h2>
            <p className="muted">
              {job.company ?? "Unknown company"} · {job.location ?? "No location"}
            </p>
          </div>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Close">
            ×
          </button>
        </header>

        <div className="drawer-scores">
          <ScoreBadge score={job.score} />
          <span className="muted small">
            {job.ai_evaluated ? `AI fit ${job.ai_score ?? "-"}` : `keyword ${job.original_score ?? "-"}`} · preference {job.preference_score ?? "-"} · profile match {job.match_percentage}%
          </span>
        </div>
        <ScoreBreakdown job={job} />
        <LocationAlert job={job} />
        <p>
          <Badge tone="info">{job.recommendation}</Badge>
        </p>
        <p>
          <Link className="button primary" to={`/jobs/${encodeURIComponent(job.job_id)}`}>
            {job.ai_evaluated ? "Open full details" : "Evaluate with AI"} →
          </Link>
        </p>
        {job.url && (
          <p>
            <a className="button" href={job.url} target="_blank" rel="noreferrer noopener">
              Open offer on source site ↗
            </a>
          </p>
        )}

        <LocationAssessmentSection assessment={job.location_assessment} score={job.score} />
        <CareerProjectionSection projection={job.career_projection} />
        <Bullets title="Strengths" items={job.strengths} tone="good" />
        <Bullets title="Concerns" items={job.concerns} tone="warn" />
        <Bullets title="Red flags" items={job.red_flags} tone="bad" />

        <section className="drawer-section">
          <h3>Your decision</h3>
          <FeedbackButtons
            jobId={job.job_id}
            feedback={job.feedback}
            reasons={job.feedback_reasons}
            onChange={(feedback, reasons, stage) =>
              onPatch(job.job_id, { feedback, feedback_reasons: reasons, ...(stage && { stage, stage_seconds: 0 }) })
            }
          />
        </section>

        <section className="drawer-section">
          <h3>Pipeline</h3>
          <StageSelect jobId={job.job_id} stage={job.stage} onChange={(stage) => onPatch(job.job_id, { stage, stage_seconds: 0 })} />
          <ol className="timeline">
            {(history.data ?? []).map((change, index) => (
              <li key={index}>
                <strong>
                  {change.from_stage ? `${STAGE_LABELS[change.from_stage]} → ` : ""}
                  {STAGE_LABELS[change.to_stage]}
                </strong>
                <span className="muted small">
                  {formatDate(change.changed_at)} · {formatDuration(change.duration_seconds)} in previous stage
                </span>
                {change.note && <span className="small">{change.note}</span>}
              </li>
            ))}
            {history.data?.length === 0 && <li className="muted small">No stage changes yet.</li>}
          </ol>
        </section>
      </aside>
    </>
  );
}
