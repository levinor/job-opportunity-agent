import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, useApi } from "../api";
import { FeedbackButtons } from "../components/FeedbackButtons";
import { StageSelect } from "../components/StageSelect";
import { Collapsible } from "../components/Collapsible";
import { EvaluationDebug } from "../components/EvaluationDebug";
import { EvaluationFeedback } from "../components/EvaluationFeedback";
import { recommendationTone } from "../components/JobTable";
import { Badge, Card, ErrorBox, Loading, PageHeader, ScoreBadge } from "../components/ui";
import { formatDate, formatDuration } from "../format";
import { useStats } from "../stats";
import { CandidateProfile, Completeness, RankedJob, StoredEvaluation } from "../types";

function Findings({ title, items, tone }: { title: string; items: string[]; tone: "good" | "warn" | "bad" | "info" }) {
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

// Full page for one offer. The main action is "Evaluate with AI": the user pastes the
// description (job sites block automatic downloads) and the model judges it against
// the CV, growth expectations and learned preferences stored in the Profile.
export function JobDetail() {
  const { jobId = "" } = useParams();
  const id = encodeURIComponent(jobId);
  const { refreshStats } = useStats();
  const jobResource = useApi<RankedJob>(`/api/jobs/${id}`);
  const evaluationResource = useApi<StoredEvaluation | null>(`/api/jobs/${id}/evaluation`);
  const profile = useApi<CandidateProfile>("/api/profile");
  const completeness = useApi<Completeness>("/api/profile/completeness");
  const aiStatus = useApi<{ configured: boolean }>("/api/ai/status");

  const [job, setJob] = useState<RankedJob | null>(null);
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);

  useEffect(() => {
    if (jobResource.data) setJob(jobResource.data);
  }, [jobResource.data]);

  const evaluation = evaluationResource.data;
  useEffect(() => {
    if (evaluation) setDescription(evaluation.description);
  }, [evaluation]);

  function patch(change: Partial<RankedJob>) {
    setJob((current) => (current ? { ...current, ...change } : current));
    refreshStats();
  }

  async function evaluate() {
    setBusy(true);
    setFailure(null);
    try {
      await api<StoredEvaluation>(`/api/jobs/${id}/evaluation`, {
        method: "POST",
        body: JSON.stringify({ description }),
      });
      evaluationResource.reload();
      jobResource.reload();
      refreshStats();
    } catch (error) {
      setFailure((error as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function removeEvaluation() {
    await api(`/api/jobs/${id}/evaluation`, { method: "DELETE" });
    setDescription("");
    evaluationResource.reload();
    jobResource.reload();
    refreshStats();
  }

  if (jobResource.error) return <ErrorBox message={jobResource.error} />;
  if (!job) return <Loading />;

  const missing = completeness.data?.missing_important ?? [];
  const hasCv = (profile.data?.cv_text ?? "").length > 0;
  const configured = aiStatus.data?.configured ?? true;

  return (
    <>
      <PageHeader
        title={job.title}
        subtitle={`${job.company ?? "Unknown company"} · ${job.location ?? "No location"} · ${job.work_mode}`}
        actions={
          <div className="actions">
            <Link className="button ghost" to="/rankings">
              ← Rankings
            </Link>
            {job.url && (
              <a className="button" href={job.url} target="_blank" rel="noreferrer noopener">
                Open offer ↗
              </a>
            )}
          </div>
        }
      />

      <div className="detail-grid">
        <div className="detail-main">
          <Card
            title="Evaluate with AI"
            actions={
              job.url ? (
                <a className="button" href={job.url} target="_blank" rel="noreferrer noopener">
                  Open offer on source site ↗
                </a>
              ) : undefined
            }
          >
            {!configured && (
              <div className="error-box">
                The AI provider is not configured. Set <code>OPENAI_API_KEY</code> in <code>.env</code> and
                restart the app.
              </div>
            )}
            {(!hasCv || missing.length > 0) && (
              <p className="notice-soft">
                Your profile is {completeness.data?.percent ?? 0}% complete, so this evaluation will be less
                precise{missing.length > 0 ? ` (missing: ${missing.join(", ")})` : ""}.{" "}
                <Link to="/profile">Complete your profile</Link>.
              </p>
            )}
            <p className="muted small">
              Open the offer on its source site (button above), copy its full description and paste it here. The model compares it with your CV, goals
              and the patterns learned from your decisions. When evaluated, this score replaces the keyword score in
              the ranking.
            </p>
            <textarea
              className="description-input"
              rows={12}
              placeholder="Paste the job description here..."
              value={description}
              onChange={(event) => setDescription(event.target.value)}
            />
            <div className="actions">
              <button
                type="button"
                className="button primary"
                onClick={evaluate}
                disabled={busy || description.trim().length === 0 || !configured}
              >
                {busy ? "Evaluating..." : evaluation ? "Re-evaluate" : "Evaluate with AI"}
              </button>
              {evaluation && (
                <button type="button" className="button ghost" onClick={removeEvaluation} disabled={busy}>
                  Remove evaluation
                </button>
              )}
              <span className="muted small">{description.trim().length} characters</span>
            </div>
            {failure && <ErrorBox message={failure} />}
          </Card>

          {evaluation && (
            <Card title="AI evaluation">
              <div className="drawer-scores">
                <ScoreBadge score={evaluation.match_score} />
                <Badge tone={recommendationTone(evaluation.recommendation)}>{evaluation.recommendation}</Badge>
                <span className="muted small">
                  {evaluation.model || "model"} · {formatDate(evaluation.evaluated_at)}
                </span>
              </div>
              <p>{evaluation.summary}</p>
              <Findings title="Strengths" items={evaluation.strengths} tone="good" />
              <Findings title="Concerns" items={evaluation.concerns} tone="warn" />
              <Findings title="Red flags" items={evaluation.red_flags} tone="bad" />
              <Findings title="Key questions to ask" items={evaluation.key_questions} tone="info" />
              {evaluation.verdict && (
                <section className="verdict">
                  <h3>Career coach verdict</h3>
                  <p>{evaluation.verdict}</p>
                </section>
              )}
              <EvaluationFeedback evaluationId={evaluation.evaluation_id} />
              <Collapsible title="Evaluation Debug">
                <EvaluationDebug evaluation={evaluation} />
              </Collapsible>
            </Card>
          )}
        </div>

        <div className="detail-side">
          <Card title="Ranking">
            <div className="drawer-scores">
              <ScoreBadge score={job.score} />
              <Badge tone={recommendationTone(job.recommendation)}>{job.recommendation}</Badge>
            </div>
            <p className="muted small">
              {job.ai_evaluated ? "Score from the AI evaluation. " : "Heuristic score. "}
              Keyword {job.original_score ?? "-"} · preference {job.preference_score ?? "-"} · profile match{" "}
              {job.match_percentage}%
            </p>
            {!job.ai_evaluated && (
              <>
                <Findings title="Strengths" items={job.strengths} tone="good" />
                <Findings title="Concerns" items={job.concerns} tone="warn" />
                <Findings title="Red flags" items={job.red_flags} tone="bad" />
              </>
            )}
          </Card>
          <Card title="Your decision">
            <FeedbackButtons
              jobId={job.job_id}
              feedback={job.feedback}
              reasons={job.feedback_reasons}
              onChange={(feedback, reasons) => patch({ feedback, feedback_reasons: reasons })}
            />
          </Card>
          <Card title="Pipeline">
            <StageSelect jobId={job.job_id} stage={job.stage} onChange={(stage) => patch({ stage, stage_seconds: 0 })} />
            <p className="muted small">{formatDuration(job.stage_seconds)} in this stage</p>
          </Card>
        </div>
      </div>
    </>
  );
}
