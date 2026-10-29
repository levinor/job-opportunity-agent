import { Link } from "react-router-dom";
import { useApi } from "../api";
import { JobDrawer } from "../components/JobDrawer";
import { JobTable } from "../components/JobTable";
import { Badge, Card, ErrorBox, Loading, PageHeader, Stat } from "../components/ui";
import { usePatchableJobs } from "../hooks";
import { useStats } from "../stats";
import { RankedJob, Stage, STAGE_LABELS, STAGES } from "../types";

interface DashboardData {
  top_jobs: RankedJob[];
  stage_counts: Partial<Record<Stage, number>>;
  sync: { state?: string; message?: string; [key: string]: unknown };
}

export function Dashboard() {
  const { data, error } = useApi<DashboardData>("/api/dashboard");
  const { stats } = useStats();
  const { jobs, patch, selected, select } = usePatchableJobs(data?.top_jobs);

  if (error) return <ErrorBox message={error} />;
  if (!data) return <Loading />;

  return (
    <>
      <PageHeader title="Dashboard" subtitle="What deserves your attention today." />

      <div className="stat-grid">
        <Card>
          <Stat label="Jobs tracked" value={stats?.total ?? "-"} />
        </Card>
        <Card>
          <Stat label="Strong matches" value={stats?.strong_matches ?? "-"} hint="score 75+" />
        </Card>
        <Card>
          <Stat label="Waiting for your opinion" value={stats?.unrated ?? "-"} />
        </Card>
        <Card>
          <Stat label="Active applications" value={stats?.active_applications ?? "-"} />
        </Card>
      </div>

      <Card
        title="Best jobs you have not rated yet"
        actions={
          <Link to="/rankings?feedback=unrated" className="muted small">
            See all →
          </Link>
        }
      >
        <JobTable jobs={jobs} onSelect={select} onPatch={patch} />
      </Card>

      <Card title="Pipeline" actions={<Link to="/pipeline" className="muted small">Open board →</Link>}>
        <div className="stage-counts">
          {STAGES.map((stage) => (
            <div key={stage} className="stage-count">
              <span className="stat-value">{data.stage_counts[stage] ?? 0}</span>
              <span className="stat-label">{STAGE_LABELS[stage]}</span>
            </div>
          ))}
        </div>
      </Card>

      <Card title="Gmail sync">
        <Badge tone="neutral">{String(data.sync.state ?? "idle")}</Badge>{" "}
        <span className="muted">{String(data.sync.message ?? "")}</span>
      </Card>
      {selected && <JobDrawer job={selected} onClose={() => select(null)} onPatch={patch} />}
    </>
  );
}
