import { Badge, EmptyState, ScoreBadge } from "./ui";
import { FeedbackButtons } from "./FeedbackButtons";
import { StageSelect } from "./StageSelect";
import { formatDuration, workModeLabel } from "../format";
import { Sort, SortKey } from "../sorting";
import { RankedJob } from "../types";

interface Props {
  jobs: RankedJob[];
  onSelect: (job: RankedJob) => void;
  onPatch: (jobId: string, patch: Partial<RankedJob>) => void;
  // When given, the column headers become sort buttons.
  sort?: Sort;
  onSort?: (key: SortKey) => void;
}

const COLUMNS: { key: SortKey; label: string }[] = [
  { key: "score", label: "Score" },
  { key: "match", label: "Match" },
  { key: "job", label: "Job" },
  { key: "location", label: "Location" },
  { key: "recommendation", label: "Recommendation" },
  { key: "stage", label: "Stage" },
  { key: "feedback", label: "Feedback" },
];

export function recommendationTone(text: string): "good" | "info" | "warn" | "bad" | "neutral" {
  // Heuristic recommendations and AI career classifications share this badge.
  if (text.startsWith("Strong") || text === "Promotion") return "good";
  if (text.startsWith("Worth") || text === "Growth Opportunity") return "info";
  if (text.startsWith("Low") || text.startsWith("Lateral Move With")) return "warn";
  if (text === "Step Backwards") return "bad";
  return "neutral";
}

export function JobTable({ jobs, onSelect, onPatch, sort, onSort }: Props) {
  if (jobs.length === 0) return <EmptyState>No jobs match the current filters.</EmptyState>;
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            {COLUMNS.map((column) => (
              <th key={column.key} aria-sort={sort?.key === column.key ? (sort.order === "asc" ? "ascending" : "descending") : undefined}>
                {onSort ? (
                  <button type="button" className="th-sort" onClick={() => onSort(column.key)}>
                    {column.label}
                    <span className="th-arrow">{sort?.key === column.key ? (sort.order === "asc" ? "▲" : "▼") : ""}</span>
                  </button>
                ) : (
                  column.label
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {jobs.map((job) => (
            <tr key={job.job_id} className={`job-row feedback-${job.feedback ?? "none"}`} onClick={() => onSelect(job)}>
              <td>
                <ScoreBadge
                  score={job.score}
                  label={
                    `${job.ai_evaluated ? "AI evaluation" : `Keyword ${job.original_score ?? "-"}`} · Preference ${job.preference_score ?? "-"}` +
                    (job.location_assessment
                      ? job.location_assessment.neutral
                        ? " · Location not counted"
                        : ` · Location ${job.location_assessment.score} (${job.location_assessment.impact >= 0 ? "+" : ""}${job.location_assessment.impact})`
                      : "")
                  }
                />
                {job.ai_evaluated && <Badge tone="info">AI</Badge>}              </td>
              <td>
                <span className="muted">{job.match_percentage}%</span>
              </td>
              <td className="job-cell">
                {job.url ? (
                  <a href={job.url} target="_blank" rel="noreferrer noopener" onClick={(event) => event.stopPropagation()}>
                    {job.title}
                  </a>
                ) : (
                  <span>{job.title}</span>
                )}
                <div className="muted small">
                  {job.company ?? "Unknown company"}
                  {job.red_flags.length > 0 && <Badge tone="bad">{job.red_flags.length} red flag(s)</Badge>}
                </div>
              </td>
              <td>
                <div>{job.location ?? "-"}</div>
                <div className="muted small">
                  {workModeLabel(job.work_mode)} · {job.country}
                </div>
              </td>
              <td>
                <Badge tone={recommendationTone(job.recommendation)}>{job.recommendation}</Badge>
              </td>
              <td>
                <StageSelect jobId={job.job_id} stage={job.stage} onChange={(stage) => onPatch(job.job_id, { stage, stage_seconds: 0 })} />
                <div className="muted small">{formatDuration(job.stage_seconds)} in stage</div>
              </td>
              <td>
                <FeedbackButtons
                  jobId={job.job_id}
                  feedback={job.feedback}
                  reasons={job.feedback_reasons}
                  showReasons={false}
                  onChange={(feedback, reasons, stage) =>
                    onPatch(job.job_id, { feedback, feedback_reasons: reasons, ...(stage && { stage, stage_seconds: 0 }) })
                  }
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
