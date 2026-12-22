import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useApi } from "../api";
import { JobDrawer } from "../components/JobDrawer";
import { JobTable } from "../components/JobTable";
import { Card, ErrorBox, Loading, PageHeader, Stat } from "../components/ui";
import { usePatchableJobs } from "../hooks";
import { DEFAULT_SORT, nextSort, Sort, sortJobs } from "../sorting";
import { useStats } from "../stats";
import { useSync } from "../syncStatus";
import { RankedJob, Stage, STAGE_LABELS, STAGES } from "../types";

interface DashboardData {
  top_jobs: RankedJob[];
  stage_counts: Partial<Record<Stage, number>>;
}

export function Dashboard() {
  const { version } = useSync();
  const { data, error, reload } = useApi<DashboardData>("/api/dashboard", version);
  const { stats } = useStats();
  const { jobs, patch: patchJob, selected, select } = usePatchableJobs(data?.top_jobs);
  // Feedback retrains the scoring and a stage change can discard a job: refetch the grid.
  // While the drawer is open the refetch is deferred until it closes.
  const [stale, setStale] = useState(false);
  const patch = (jobId: string, change: Partial<RankedJob>) => {
    patchJob(jobId, change);
    if (!("feedback" in change || "stage" in change)) return;
    if (selected) setStale(true);
    else reload();
  };
  const closeDrawer = () => {
    select(null);
    if (stale) {
      setStale(false);
      reload();
    }
  };
  const [sort, setSort] = useState<Sort>(DEFAULT_SORT);
  const [query, setQuery] = useState("");
  const [workMode, setWorkMode] = useState("");

  // Client-side: the dashboard only holds the best unrated jobs.
  const visible = useMemo(() => {
    const text = query.trim().toLowerCase();
    const matching = jobs.filter(
      (job) =>
        job.stage !== "DISCARDED" &&
        (!workMode || job.work_mode === workMode) &&
        (!text || `${job.title} ${job.company ?? ""} ${job.location ?? ""}`.toLowerCase().includes(text)),
    );
    return sortJobs(matching, sort);
  }, [jobs, query, workMode, sort]);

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
        <div className="filters">
          <input className="input" placeholder="Filter by title, company or location" value={query} onChange={(event) => setQuery(event.target.value)} />
          <select className="select" value={workMode} onChange={(event) => setWorkMode(event.target.value)}>
            <option value="">Any work mode</option>
            <option value="remote">Remote</option>
            <option value="hybrid">Hybrid</option>
            <option value="onsite">On-site</option>
            <option value="unknown_work_mode">Unknown</option>
          </select>
        </div>
        <JobTable jobs={visible} onSelect={select} onPatch={patch} sort={sort} onSort={(key) => setSort((current) => nextSort(current, key))} />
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
      {selected && <JobDrawer job={selected} onClose={closeDrawer} onPatch={patch} />}
    </>
  );
}
