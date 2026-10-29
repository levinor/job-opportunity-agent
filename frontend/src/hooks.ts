import { useCallback, useEffect, useState } from "react";
import { useStats } from "./stats";
import { RankedJob } from "./types";

// Keeps a list of jobs editable in place: after a feedback or stage change the
// row is patched locally (no refetch, no scroll jump) and the header stats refresh.
export function usePatchableJobs(source: RankedJob[] | undefined) {
  const { refreshStats } = useStats();
  const [jobs, setJobs] = useState<RankedJob[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  useEffect(() => {
    if (source) setJobs(source);
  }, [source]);

  const patch = useCallback(
    (jobId: string, change: Partial<RankedJob>) => {
      setJobs((current) => current.map((job) => (job.job_id === jobId ? { ...job, ...change } : job)));
      refreshStats();
    },
    [refreshStats],
  );

  const selected = jobs.find((job) => job.job_id === selectedId) ?? null;
  return { jobs, patch, selected, select: (job: RankedJob | null) => setSelectedId(job?.job_id ?? null) };
}
