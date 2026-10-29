import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useApi } from "../api";
import { JobDrawer } from "../components/JobDrawer";
import { JobTable } from "../components/JobTable";
import { Card, ErrorBox, Loading, PageHeader } from "../components/ui";
import { usePatchableJobs } from "../hooks";
import { RankedJob, STAGE_LABELS, STAGES } from "../types";

interface JobsResponse {
  total: number;
  items: RankedJob[];
  facets: { countries: string[] };
}

const PAGE = 100;

// Filters live in the URL, so the header search and shared links work.
export function Rankings() {
  const [params, setParams] = useSearchParams();
  const [limit, setLimit] = useState(PAGE);

  const path = useMemo(() => {
    const query = new URLSearchParams();
    for (const key of ["q", "work_mode", "country", "company", "stage", "min_score", "feedback"]) {
      const value = params.get(key);
      if (value) query.set(key, value);
    }
    query.set("limit", String(limit));
    return `/api/jobs?${query.toString()}`;
  }, [params, limit]);

  const { data, error, loading } = useApi<JobsResponse>(path);
  const { jobs, patch, selected, select } = usePatchableJobs(data?.items);

  function setFilter(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
    setLimit(PAGE);
  }

  const filters = (
    <div className="filters">
      <input className="input" placeholder="Search" value={params.get("q") ?? ""} onChange={(event) => setFilter("q", event.target.value)} />
      <select className="select" value={params.get("work_mode") ?? ""} onChange={(event) => setFilter("work_mode", event.target.value)}>
        <option value="">Any work mode</option>
        <option value="remote">Remote</option>
        <option value="hybrid">Hybrid</option>
        <option value="onsite">On-site</option>
      </select>
      <select className="select" value={params.get("country") ?? ""} onChange={(event) => setFilter("country", event.target.value)}>
        <option value="">Any country</option>
        {(data?.facets.countries ?? []).map((country) => (
          <option key={country}>{country}</option>
        ))}
      </select>
      <input className="input" placeholder="Company" value={params.get("company") ?? ""} onChange={(event) => setFilter("company", event.target.value)} />
      <select className="select" value={params.get("stage") ?? ""} onChange={(event) => setFilter("stage", event.target.value)}>
        <option value="">Any status</option>
        {STAGES.map((stage) => (
          <option key={stage} value={stage}>
            {STAGE_LABELS[stage]}
          </option>
        ))}
      </select>
      <select className="select" value={params.get("min_score") ?? ""} onChange={(event) => setFilter("min_score", event.target.value)}>
        <option value="">Any score</option>
        <option value="75">Score 75+</option>
        <option value="50">Score 50+</option>
        <option value="25">Score 25+</option>
      </select>
      <select className="select" value={params.get("feedback") ?? ""} onChange={(event) => setFilter("feedback", event.target.value)}>
        <option value="">All decisions</option>
        <option value="unrated">Not rated</option>
        <option value="INTERESTING">👍 Interesting</option>
        <option value="NOT_INTERESTING">👎 Not interesting</option>
      </select>
      {params.size > 0 && (
        <button type="button" className="button ghost" onClick={() => setParams({}, { replace: true })}>
          Clear
        </button>
      )}
    </div>
  );

  return (
    <>
      <PageHeader title="Job Rankings" subtitle="Sorted by score: keyword match blended with what you have learned to like (70% / 30%)." />
      <Card actions={data && <span className="muted small">{data.total} jobs</span>}>
        {filters}
        {error && <ErrorBox message={error} />}
        {loading && !data ? <Loading /> : <JobTable jobs={jobs} onSelect={select} onPatch={patch} />}
        {data && data.total > jobs.length && (
          <button type="button" className="button" onClick={() => setLimit((value) => value + PAGE)}>
            Show more ({data.total - jobs.length} left)
          </button>
        )}
      </Card>
      {selected && <JobDrawer job={selected} onClose={() => select(null)} onPatch={patch} />}
    </>
  );
}
