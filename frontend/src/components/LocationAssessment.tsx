import { CareerProjection, LocationAssessment as Assessment, RankedJob } from "../types";

const ICONS: Record<Assessment["verdict"], string> = { good: "✅", warn: "⚠️", bad: "❌", unknown: "❔" };
const CONFIDENCE: Record<Assessment["confidence"], string> = { high: "High", medium: "Medium", low: "Low" };

function signed(value: number): string {
  return value > 0 ? `+${value}` : `${value}`;
}

// Why the final score is what it is: every part with its weight, so the number in each
// card adds up to the same final score.
export function ScoreBreakdown({ job }: { job: RankedJob }) {
  if (job.score_breakdown.length === 0) return null;
  return (
    <table className="score-breakdown small">
      <tbody>
        {job.score_breakdown.map((part) => (
          <tr key={part.key} className={part.score < 40 ? "low" : undefined}>
            <td>{part.label}</td>
            <td>{part.score}/100</td>
            <td className="muted">× {part.weight}%</td>
          </tr>
        ))}
        {job.constraint_risk > 0 && (
          <tr className="low">
            <td>Constraint risk</td>
            <td>−{job.constraint_risk}</td>
            <td className="muted">points</td>
          </tr>
        )}
        <tr className="total">
          <td>Final score</td>
          <td colSpan={2}>{job.score}</td>
        </tr>
      </tbody>
    </table>
  );
}

const IMPACT = "Candidate should verify eligibility and willingness before investing time in this opportunity.";

// Requirements quoted from the description that can rule the offer out whatever the fit is.
export function HardConstraints({ job }: { job: RankedJob }) {
  if (job.hard_constraints.length === 0) return null;
  return (
    <section className="hard-constraints" role="alert">
      <h3>🚧 Hard Constraints</h3>
      {job.hard_constraints.map((constraint) => (
        <div key={constraint.category} className={`constraint ${constraint.severity}`}>
          <strong>{constraint.label}:</strong>
          <q>{constraint.evidence}</q>
          <span className="muted small">
            {constraint.warning}
            {constraint.penalty > 0 && ` Constraint risk −${constraint.penalty}.`}
          </span>
        </div>
      ))}
      <p className="small">
        <strong>Impact:</strong> {IMPACT}
        {job.constraint_risk > 0 && ` Constraint risk applied to the final score: −${job.constraint_risk}.`}
      </p>
    </section>
  );
}

// Loud warning for the AI evaluation card when the location hurts the offer.
export function LocationAlert({ job }: { job: RankedJob }) {
  const assessment = job.location_assessment;
  if (!assessment) return null;
  if (assessment.neutral) {
    return (
      <div className="location-alert warn" role="note">
        <strong>❔ {assessment.label}</strong>
        <span>
          {assessment.inferred_signals[0]} {assessment.uncertainty} Confidence: {CONFIDENCE[assessment.confidence]}. Not
          counted in the score.
        </span>
      </div>
    );
  }
  if (assessment.verdict !== "bad" && assessment.verdict !== "warn") return null;
  const impact = assessment.impact < 0 ? ` It lowers the final score by ${-assessment.impact} (${assessment.score_without_location} → ${job.score}).` : "";
  return (
    <div className={`location-alert ${assessment.verdict}`} role="alert">
      <strong>
        {ICONS[assessment.verdict]} {assessment.label}
      </strong>
      <span>
        Location feasibility {assessment.score}/100.{impact}
      </span>
    </div>
  );
}

export function CareerProjectionSection({ projection }: { projection: CareerProjection | null }) {
  if (!projection) return null;
  return (
    <section className="drawer-section">
      <h3>Career projection</h3>
      <p className="small">
        {projection.label} · <strong>{projection.score}/100</strong> (20% of the final score)
      </p>
    </section>
  );
}

// "Location assessment" section of the job explanation, with its effect on the final score.
export function LocationAssessmentSection({ assessment, score }: { assessment: Assessment | null; score: number }) {
  if (!assessment) return null;
  const before = assessment.score_without_location;
  return (
    <section className="drawer-section location-assessment">
      <h3>Location assessment</h3>
      <p className={`location-label ${assessment.verdict}`}>
        {ICONS[assessment.verdict]} {assessment.label}
      </p>
      <ul className="small muted location-evidence">
        {assessment.evidence.map((item) => (
          <li key={item}>{item.startsWith("No explicit") ? `✓ ${item}` : item}</li>
        ))}
        {assessment.inferred_signals.map((item) => (
          <li key={item}>⚠ {item}</li>
        ))}
        {assessment.uncertainty && <li>❔ {assessment.uncertainty}</li>}
      </ul>
      <p className="small">
        Confidence: <strong>{CONFIDENCE[assessment.confidence]}</strong>
        {" · "}
        {assessment.neutral ? (
          <>
            Location feasibility not counted. Impact on score: <strong>None</strong>
          </>
        ) : (
          <>
            Location feasibility <strong>{assessment.score}/100</strong> (20% of the final score)
            {before !== null && (
              <>
                {" · "}impact on final score:{" "}
                <strong className={assessment.impact < 0 ? "impact-negative" : "impact-positive"}>
                  {signed(assessment.impact)}
                </strong>{" "}
                ({before} → {score})
              </>
            )}
          </>
        )}
      </p>
    </section>
  );
}
