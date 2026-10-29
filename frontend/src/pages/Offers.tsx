import { useApi } from "../api";
import { JobDrawer } from "../components/JobDrawer";
import { JobTable } from "../components/JobTable";
import { Card, EmptyState, ErrorBox, Loading, PageHeader } from "../components/ui";
import { usePatchableJobs } from "../hooks";
import { RankedJob } from "../types";

// Offers in hand (stage OFFER or ACCEPTED), ready to compare side by side.
export function Offers() {
  const { data, error } = useApi<RankedJob[]>("/api/offers");
  const { jobs, patch, selected, select } = usePatchableJobs(data ?? undefined);

  return (
    <>
      <PageHeader title="Offers" subtitle="Jobs in the Offer or Accepted stage. Move a job there from the Pipeline." />
      <Card>
        {error && <ErrorBox message={error} />}
        {!data && !error && <Loading />}
        {data && jobs.length === 0 && <EmptyState>No offers yet. Keep going, they will show up here.</EmptyState>}
        {jobs.length > 0 && <JobTable jobs={jobs} onSelect={select} onPatch={patch} />}
      </Card>
      {selected && <JobDrawer job={selected} onClose={() => select(null)} onPatch={patch} />}
    </>
  );
}
