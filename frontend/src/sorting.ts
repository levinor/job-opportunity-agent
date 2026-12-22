import { RankedJob, STAGES } from "./types";

export type SortKey = "score" | "match" | "job" | "location" | "recommendation" | "stage" | "feedback";
export type SortOrder = "asc" | "desc";
export interface Sort {
  key: SortKey;
  order: SortOrder;
}

export const DEFAULT_SORT: Sort = { key: "score", order: "desc" };

// Same keys the API accepts in /api/jobs?sort=, so both lists sort alike.
const VALUES: Record<SortKey, (job: RankedJob) => number | string> = {
  score: (job) => job.score,
  match: (job) => job.match_percentage,
  job: (job) => job.title.toLowerCase(),
  location: (job) => (job.location ?? "").toLowerCase(),
  recommendation: (job) => job.recommendation.toLowerCase(),
  stage: (job) => STAGES.indexOf(job.stage),
  feedback: (job) => job.feedback ?? "",
};

export function sortJobs(jobs: RankedJob[], { key, order }: Sort): RankedJob[] {
  const value = VALUES[key];
  const direction = order === "asc" ? 1 : -1;
  // Array.sort is stable: ties keep the incoming order (best score first).
  return [...jobs].sort((a, b) => {
    const left = value(a);
    const right = value(b);
    return left < right ? -direction : left > right ? direction : 0;
  });
}

// First click sorts text A-Z and numbers high-first; clicking again flips it.
export function nextSort(current: Sort, key: SortKey): Sort {
  if (current.key === key) return { key, order: current.order === "asc" ? "desc" : "asc" };
  return { key, order: key === "score" || key === "match" ? "desc" : "asc" };
}
