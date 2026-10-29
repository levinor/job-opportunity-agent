import { DragEvent, useMemo, useState } from "react";
import { api, useApi } from "../api";
import { JobDrawer } from "../components/JobDrawer";
import { StageSelect } from "../components/StageSelect";
import { Badge, Card, ErrorBox, Loading, PageHeader, ScoreBadge } from "../components/ui";
import { formatDuration } from "../format";
import { usePatchableJobs } from "../hooks";
import { Board, RankedJob, Stage, STAGE_LABELS, STAGES } from "../types";

export function Pipeline() {
  const { data, error, reload } = useApi<Board>("/api/pipeline");
  const allJobs = useMemo(() => data?.columns.flatMap((column) => column.jobs), [data]);
  const { jobs, patch, selected, select } = usePatchableJobs(allJobs);
  const [overColumn, setOverColumn] = useState<string | null>(null);

  function onPatch(jobId: string, change: Partial<RankedJob>) {
    patch(jobId, change);
    if (change.stage) reload();
  }

  async function drop(event: DragEvent, target: Stage) {
    event.preventDefault();
    setOverColumn(null);
    const jobId = event.dataTransfer.getData("text/plain");
    const job = jobs.find((item) => item.job_id === jobId);
    if (!job || job.stage === target) return;
    try {
      await api(`/api/pipeline/${encodeURIComponent(jobId)}`, { method: "PUT", body: JSON.stringify({ stage: target }) });
      onPatch(jobId, { stage: target, stage_seconds: 0 });
    } catch {
      window.alert("Could not move the job. Try again.");
    }
  }

  if (error) return <ErrorBox message={error} />;
  if (!data) return <Loading />;

  return (
    <>
      <PageHeader title="Job Pipeline" subtitle="Drag a card between columns, or use the stage selector for the exact step." />

      <Card title="Jobs per stage">
        <div className="stage-counts">
          {STAGES.map((stage) => (
            <div key={stage} className="stage-count">
              <span className="stat-value">{data.counts[stage]}</span>
              <span className="stat-label">{STAGE_LABELS[stage]}</span>
              <span className="muted small">avg {formatDuration(data.average_seconds_per_stage[stage])}</span>
            </div>
          ))}
        </div>
      </Card>

      <div className="kanban">
        {data.columns.map((column) => {
          const cards = jobs.filter((job) => column.stages.includes(job.stage));
          return (
            <section
              key={column.key}
              className={`column ${overColumn === column.key ? "over" : ""}`}
              onDragOver={(event) => {
                event.preventDefault();
                setOverColumn(column.key);
              }}
              onDragLeave={() => setOverColumn(null)}
              onDrop={(event) => drop(event, column.stages[0])}
            >
              <header className="column-header">
                <h3>{column.label}</h3>
                <Badge>{column.count}</Badge>
              </header>
              <div className="column-body">
                {cards.map((job) => (
                  <article
                    key={job.job_id}
                    className="kcard"
                    draggable
                    onDragStart={(event) => event.dataTransfer.setData("text/plain", job.job_id)}
                    onClick={() => select(job)}
                  >
                    <div className="kcard-top">
                      <ScoreBadge score={job.score} />
                      <strong>{job.title}</strong>
                    </div>
                    <div className="muted small">{job.company ?? "Unknown company"}</div>
                    <div className="kcard-bottom">
                      <span className="muted small">{formatDuration(job.stage_seconds)} here</span>
                      {column.stages.length > 1 && (
                        <StageSelect jobId={job.job_id} stage={job.stage} onChange={(stage) => onPatch(job.job_id, { stage, stage_seconds: 0 })} />
                      )}
                    </div>
                  </article>
                ))}
                {column.count > column.jobs.length && (
                  <p className="muted small">+{column.count - column.jobs.length} more (see Job Rankings)</p>
                )}
                {column.count === 0 && <p className="muted small">Empty</p>}
              </div>
            </section>
          );
        })}
      </div>
      {selected && <JobDrawer job={selected} onClose={() => select(null)} onPatch={onPatch} />}
    </>
  );
}
