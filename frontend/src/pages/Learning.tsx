import { useApi } from "../api";
import { Badge, Card, EmptyState, ErrorBox, Loading, NamedList, PageHeader, Stat } from "../components/ui";
import { formatDate } from "../format";
import { Learning as LearningData } from "../types";

export function Learning() {
  const { data, error } = useApi<LearningData>("/api/learning");
  if (error) return <ErrorBox message={error} />;
  if (!data) return <Loading />;
  const { metrics } = data;

  return (
    <>
      <PageHeader
        title="Feedback Learning"
        subtitle="Patterns detected from your 👍 / 👎 decisions. They shape the preference score; no AI is involved yet."
      />

      <div className="stat-grid">
        <Card><Stat label="Decisions" value={metrics.total} /></Card>
        <Card><Stat label="Interesting" value={`${metrics.interesting} (${metrics.accepted_pct}%)`} /></Card>
        <Card><Stat label="Rejected" value={`${metrics.rejected} (${metrics.rejected_pct}%)`} /></Card>
        <Card><Stat label="Remote among liked" value={`${metrics.remote_ratio_pct}%`} /></Card>
        <Card>
          <Stat
            label="Avg score when rated"
            value={`👍 ${metrics.avg_score_when_rated.INTERESTING ?? "-"} · 👎 ${metrics.avg_score_when_rated.NOT_INTERESTING ?? "-"}`}
            hint="how well the ranking predicted you"
          />
        </Card>
      </div>

      <Card title="Detected patterns">
        {data.patterns.length === 0 ? (
          <EmptyState>Rate a few more jobs (patterns need at least 2 similar decisions).</EmptyState>
        ) : (
          <ul className="named-list">
            {data.patterns.map((pattern) => (
              <li key={pattern.text}>
                <span>{pattern.text}</span>
                <Badge tone={pattern.kind === "positive" ? "good" : "bad"}>{pattern.evidence}</Badge>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <div className="grid-2">
        <Card title="Most liked titles"><NamedList items={data.liked_titles} /></Card>
        <Card title="Most rejected titles"><NamedList items={data.rejected_titles} tone="bad" /></Card>
        <Card title="Most liked companies"><NamedList items={data.liked_companies} /></Card>
        <Card title="Most rejected companies"><NamedList items={data.rejected_companies} tone="bad" /></Card>
        <Card title="Why you like jobs"><NamedList items={data.liked_reasons} empty="No reasons tagged yet" /></Card>
        <Card title="Why you reject jobs"><NamedList items={data.rejected_reasons} tone="bad" empty="No reasons tagged yet" /></Card>
        <Card title="Preferred locations"><NamedList items={data.preferred_locations} /></Card>
        <Card title="Role families">
          {data.role_families.length === 0 ? (
            <EmptyState>No decisions yet</EmptyState>
          ) : (
            <table className="table compact">
              <thead><tr><th>Family</th><th>👍</th><th>👎</th></tr></thead>
              <tbody>
                {data.role_families.map((row) => (
                  <tr key={row.family}><td>{row.family}</td><td>{row.liked}</td><td>{row.rejected}</td></tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
      </div>

      <Card title="Recent decisions">
        {data.recent.length === 0 ? (
          <EmptyState>No decisions yet</EmptyState>
        ) : (
          <table className="table compact">
            <thead><tr><th>When</th><th>Job</th><th>Decision</th><th>Reasons</th><th>Score then</th></tr></thead>
            <tbody>
              {data.recent.map((row) => (
                <tr key={row.job_id}>
                  <td className="muted">{formatDate(row.timestamp)}</td>
                  <td>{row.title}<div className="muted small">{row.company}</div></td>
                  <td>{row.feedback === "INTERESTING" ? "👍" : "👎"}</td>
                  <td>{row.reasons.join(", ") || "-"}</td>
                  <td>{row.score_when_rated ?? "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </>
  );
}
