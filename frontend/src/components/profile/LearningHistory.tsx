import { api, useApi } from "../../api";
import { Badge, EmptyState, ErrorBox, Loading } from "../ui";
import { EvaluationHistory, LearningStatus } from "../../types";

// Read-only: what the system has inferred from the user's decisions (not editable by hand).
export function LearningSection() {
  const { data, error, reload } = useApi<LearningStatus>("/api/profile/learning");

  async function refresh() {
    await api("/api/profile/learning/refresh", { method: "POST" });
    reload();
  }

  if (error) return <ErrorBox message={error} />;
  if (!data) return <Loading />;

  return (
    <>
      <p className="muted small">
        Generated automatically from your 👍/👎 decisions ({data.current_decisions} so far). It cannot be edited; it
        will feed the AI evaluator.
      </p>
      {data.inferences.length === 0 ? (
        <EmptyState>
          Not enough decisions yet. Expected examples: "strongly prefers Principal-level opportunities", "values
          architecture ownership", "prefers remote-first environments".
        </EmptyState>
      ) : (
        <>
          <p>The system has inferred that you:</p>
          <ul className="inference-list">
            {data.inferences.map((item) => (
              <li key={item.text}>
                <Badge tone={item.kind === "positive" ? "good" : "bad"}>{item.kind === "positive" ? "likes" : "avoids"}</Badge>{" "}
                {item.text} <span className="muted small">({item.evidence} decisions)</span>
              </li>
            ))}
          </ul>
        </>
      )}
      <div className="actions">
        <button type="button" className={`button ${data.stale ? "primary" : ""}`} onClick={refresh}>
          {data.stale ? "Refresh (new decisions available)" : "Refresh"}
        </button>
      </div>
    </>
  );
}

function Bars({ rows }: { rows: { label: string; value: number; tone: string }[] }) {
  const max = Math.max(1, ...rows.map((row) => row.value));
  return (
    <div className="bars">
      {rows.map((row) => (
        <div className="bar-row" key={row.label}>
          <span>{row.label}</span>
          <div className="bar-track">
            <div className={`bar-fill ${row.tone}`} style={{ width: `${(100 * row.value) / max}%` }} />
          </div>
          <strong>{row.value}</strong>
        </div>
      ))}
    </div>
  );
}

export function HistorySection() {
  const { data, error } = useApi<EvaluationHistory>("/api/profile/history");
  if (error) return <ErrorBox message={error} />;
  if (!data) return <Loading />;
  const weekMax = Math.max(1, ...data.weekly_feedback.map((w) => w.liked + w.disliked));

  return (
    <>
      <Bars
        rows={[
          { label: "Offers liked", value: data.offers_liked, tone: "good" },
          { label: "Offers disliked", value: data.offers_disliked, tone: "bad" },
          { label: "Applications sent", value: data.applications_sent, tone: "info" },
          { label: "Interviews reached", value: data.interviews_reached, tone: "info" },
          { label: "Offers received", value: data.offers_received, tone: "good" },
        ]}
      />
      <h3>Decisions per week</h3>
      <div className="week-chart" role="img" aria-label="Decisions per week">
        {data.weekly_feedback.map((w) => (
          <div className="week" key={w.week} title={`Week of ${w.week}: ${w.liked} liked, ${w.disliked} disliked`}>
            <div className="week-stack" style={{ height: `${(100 * (w.liked + w.disliked)) / weekMax}%` }}>
              <div className="bar-fill bad" style={{ flex: w.disliked }} />
              <div className="bar-fill good" style={{ flex: w.liked }} />
            </div>
          </div>
        ))}
      </div>
    </>
  );
}
