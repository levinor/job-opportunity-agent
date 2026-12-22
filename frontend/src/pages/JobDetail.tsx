import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, useApi } from "../api";
import { FeedbackButtons } from "../components/FeedbackButtons";
import { StageSelect } from "../components/StageSelect";
import { Collapsible } from "../components/Collapsible";
import { EvaluationDebug } from "../components/EvaluationDebug";
import { EvaluationFeedback } from "../components/EvaluationFeedback";
import { recommendationTone } from "../components/JobTable";
import { CareerProjectionSection, HardConstraints, LocationAlert, LocationAssessmentSection, ScoreBreakdown } from "../components/LocationAssessment";
import { Badge, Card, ErrorBox, Loading, PageHeader, ScoreBadge } from "../components/ui";
import { formatDate, formatDuration, workModeLabel } from "../format";
import { useStats } from "../stats";
import { CandidateProfile, Completeness, EvaluationReasoning, RankedJob, StoredEvaluation } from "../types";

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

function LeverageSection({ reasoning }: { reasoning: Partial<EvaluationReasoning> }) {
  const leverage = reasoning.leverage_assessment;
  if (!leverage || !leverage.category) return null;
  const tone = leverage.category === "C" ? "good" : leverage.category === "B" ? "info" : "warn";
  return (
    <section className="verdict">
      <h3>Leverage Assessment</h3>
      <p>
        <Badge tone={tone}>{leverage.category} · {leverage.category_label}</Badge>
      </p>
      {leverage.reasoning && <p className="verdict-text">{leverage.reasoning}</p>}
      <Findings title="Evidence of influence" items={leverage.evidence_for_influence ?? []} tone="good" />
      <Findings title="Evidence of implementation" items={leverage.evidence_for_implementation ?? []} tone="warn" />
      {leverage.operational_load_note && <p><strong>Operational load.</strong> {leverage.operational_load_note}</p>}
      {leverage.career_direction && <p><strong>Career direction.</strong> {leverage.career_direction}</p>}
    </section>
  );
}

function CareerPath({ reasoning }: { reasoning: Partial<EvaluationReasoning> }) {
  const path = reasoning.career_path_alignment;
  if (!path) return null;
  const lines: [string, string | undefined][] = [
    ["Fit with the path", path.fit_with_path],
    ["Influence vs depth", path.influence_vs_depth],
    ["Breadth vs specialization", path.breadth_vs_specialization],
    ["Leadership vs individual work", path.leadership_vs_individual],
    ["Platform vs consulting", path.platform_vs_consulting],
    ["In 3-5 years", path.outlook_3_5_years],
  ];
  return (
    <section className="verdict">
      <h3>Career Path Alignment</h3>
      <Findings title="Strong Alignment" items={path.strong_alignment ?? []} tone="good" />
      <Findings title="Potential Misalignment" items={path.potential_misalignment ?? []} tone="warn" />
      <Findings title="Skills developed" items={path.skills_developed ?? []} tone="info" />
      {lines.map(([label, value]) => value && <p key={label}><strong>{label}.</strong> {value}</p>)}
      {path.trajectory_assessment && (
        <p className="verdict-text"><strong>Career Trajectory Assessment.</strong> {path.trajectory_assessment}</p>
      )}
    </section>
  );
}

function WouldIApply({ reasoning }: { reasoning: Partial<EvaluationReasoning> }) {
  const decision = reasoning.would_i_apply;
  if (!decision) return null;
  return (
    <section className="verdict">
      <h3>Would I Apply?</h3>
      <Findings title="Reasons to Apply" items={decision.reasons_to_apply ?? []} tone="good" />
      <Findings title="Reasons Not to Apply" items={decision.reasons_not_to_apply ?? []} tone="bad" />
      <Findings title="Unknowns" items={decision.unknowns ?? []} tone="info" />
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
        subtitle={`${job.company ?? "Unknown company"} · ${job.location ?? "No location"} · ${workModeLabel(job.work_mode)}`}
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
                <ScoreBadge score={job.score} label="Final score" />
                <Badge tone={recommendationTone(evaluation.recommendation)}>{evaluation.recommendation}</Badge>
                <span className="muted small">
                  AI fit {evaluation.match_score} · {evaluation.model || "model"} · {formatDate(evaluation.evaluated_at)}
                </span>
              </div>
              <LocationAlert job={job} />
              <HardConstraints job={job} />
              <ScoreBreakdown job={job} />
              <p>{evaluation.summary}</p>
              <Findings title="Strengths" items={evaluation.strengths} tone="good" />
              <Findings title="Concerns" items={evaluation.concerns} tone="warn" />
              <Findings title="Red flags" items={evaluation.red_flags} tone="bad" />
              <Findings title="Key questions to ask" items={evaluation.key_questions} tone="info" />
              <LeverageSection reasoning={evaluation.evaluation_reasoning as Partial<EvaluationReasoning>} />
              <CareerPath reasoning={evaluation.evaluation_reasoning as Partial<EvaluationReasoning>} />
              {evaluation.verdict && (
                <section className="verdict">
                  <h3>Career coach verdict</h3>
                  <p className="verdict-text">{evaluation.verdict}</p>
                </section>
              )}
              <WouldIApply reasoning={evaluation.evaluation_reasoning as Partial<EvaluationReasoning>} />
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
              {job.ai_evaluated ? "Based on the AI evaluation" : "Heuristic score"} · profile match {job.match_percentage}%
            </p>
            <ScoreBreakdown job={job} />
            <LocationAssessmentSection assessment={job.location_assessment} score={job.score} />
            <CareerProjectionSection projection={job.career_projection} />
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
              onChange={(feedback, reasons, stage) =>
                patch({ feedback, feedback_reasons: reasons, ...(stage && { stage, stage_seconds: 0 }) })
              }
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
