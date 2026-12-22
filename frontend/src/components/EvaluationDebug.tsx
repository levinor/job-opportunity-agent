import { ReactNode } from "react";
import { EvaluationReasoning, JobAnalysis, ScoredSignal, StoredEvaluation } from "../types";
import { scoreTone } from "../format";
import { Badge } from "./ui";

// Which job-analysis signals back each fit dimension (the pipeline contract, see
// backend/models/evaluation_pipeline.py). Dimensions themselves come from the API.
const DIMENSION_SIGNALS: Record<string, string[]> = {
  career_progression: ["strategic_influence", "technical_leadership", "business_influence"],
  architecture_fit: ["architecture_ownership", "hands_on_level", "operational_load"],
  technical_leadership_fit: ["technical_leadership", "mentoring_expectation", "people_management"],
  organizational_influence_fit: ["cross_team_influence", "strategic_influence"],
  business_impact_fit: ["business_influence", "strategic_influence"],
  lifestyle_fit: ["remote_flexibility"],
};

const label = (key: string) => key.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
const confidenceTone = { high: "good", medium: "info", low: "warn" } as const;

function Signal({ name, signal }: { name: string; signal: ScoredSignal }) {
  return (
    <div className="signal">
      <div className="signal-head">
        <strong>{label(name)}</strong>
        <span className="signal-score">{signal.score}/10</span>
        <Badge tone={confidenceTone[signal.confidence]}>{signal.confidence} confidence</Badge>
      </div>
      <p className="muted small">{signal.reason}</p>
      {signal.evidence.map((quote) => (
        <blockquote key={quote} className="evidence">“{quote}”</blockquote>
      ))}
    </div>
  );
}

function Details({ summary, children }: { summary: ReactNode; children: ReactNode }) {
  return (
    <details className="why">
      <summary>{summary}</summary>
      <div className="why-body">{children}</div>
    </details>
  );
}

// "Evaluation Debug": the six fit dimensions, each expandable to the evidence behind it,
// plus the full job analysis and the coach reasoning. Only shown for pipeline evaluations.
export function EvaluationDebug({ evaluation }: { evaluation: StoredEvaluation }) {
  const dimensions = Object.entries(evaluation.dimension_scores ?? {});
  if (dimensions.length === 0) {
    return <p className="muted small">This evaluation predates the multi-stage pipeline: re-evaluate to see the dimension scores and the evidence.</p>;
  }
  const job = evaluation.job_analysis as JobAnalysis;
  const reasoning = evaluation.evaluation_reasoning as EvaluationReasoning;
  const signals = job.signals ?? {};

  return (
    <div className="eval-debug">
      {dimensions.map(([key, value]) => (
        <div className="dimension" key={key}>
          <div className="dimension-head">
            <span>{label(key.replace(/_fit$/, ""))}</span>
            <span className={`score score-${scoreTone(value)}`}>{value}</span>
          </div>
          <div className="bar-track">
            <div className={`bar-fill ${{ high: "good", mid: "warn", low: "bad" }[scoreTone(value)]}`} style={{ width: `${value}%` }} />
          </div>
          <Details summary="Why did AI reach this conclusion?">
            <p>{reasoning.dimension_notes?.[key] ?? "No explanation stored."}</p>
            {(DIMENSION_SIGNALS[key] ?? [])
              .filter((name) => signals[name])
              .map((name) => (
                <Signal key={name} name={name} signal={signals[name]} />
              ))}
          </Details>
        </div>
      ))}

      <Details summary="Coach reasoning">
        {reasoning.trajectory && <p><strong>Trajectory.</strong> {reasoning.trajectory}</p>}
        {reasoning.hands_on_assessment && <p><strong>Hands-on.</strong> {reasoning.hands_on_assessment}</p>}
        {reasoning.scope_vs_title && <p><strong>Scope vs title.</strong> {reasoning.scope_vs_title}</p>}
        {reasoning.management_assessment && <p><strong>Management.</strong> {reasoning.management_assessment}</p>}
        {reasoning.trade_offs?.length > 0 && (
          <>
            <strong>Trade-offs</strong>
            <ul>{reasoning.trade_offs.map((item) => <li key={item}>{item}</li>)}</ul>
          </>
        )}
        {reasoning.uncertainties?.length > 0 && (
          <>
            <strong>Uncertainties</strong>
            <ul>{reasoning.uncertainties.map((item) => <li key={item}>{item}</li>)}</ul>
          </>
        )}
      </Details>

      <Details summary={`Job analysis — title level ${job.title_level || "?"} → real level ${job.career_level || "?"}, scope ${job.scope}`}>
        {job.role_summary && <p>{job.role_summary}</p>}
        {Object.entries(signals).map(([name, signal]) => (
          <Signal key={name} name={name} signal={signal} />
        ))}
        {job.unknowns?.length > 0 && (
          <>
            <strong>Not stated in the description</strong>
            <ul>{job.unknowns.map((item) => <li key={item}>{item}</li>)}</ul>
          </>
        )}
      </Details>

      <Details summary="Candidate profile used">
        <pre className="cv-preview">{JSON.stringify(evaluation.candidate_profile, null, 2)}</pre>
      </Details>
    </div>
  );
}
