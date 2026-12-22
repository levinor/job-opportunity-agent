import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useApi } from "../api";
import { JobDrawer } from "../components/JobDrawer";
import { JobTable } from "../components/JobTable";
import { Card, ErrorBox, Loading, PageHeader } from "../components/ui";
import { usePatchableJobs } from "../hooks";
import { DEFAULT_SORT, nextSort, Sort, SortKey } from "../sorting";
import { useSync } from "../syncStatus";
import { RankedJob, STAGE_LABELS, STAGES } from "../types";

interface JobsResponse {
  total: number;
  items: RankedJob[];
  facets: { countries: string[] };
}

const PAGE = 100;
const SORT_KEYS: SortKey[] = ["score", "match", "job", "location", "recommendation", "stage", "feedback"];

// Filters live in the URL, so the header search and shared links work.
export function Rankings() {
  const [params, setParams] = useSearchParams();
  const [limit, setLimit] = useState(PAGE);
  const { version } = useSync();

  const sortParam = params.get("sort") as SortKey | null;
  const sort: Sort = {
    key: sortParam && SORT_KEYS.includes(sortParam) ? sortParam : DEFAULT_SORT.key,
    order: params.get("order") === "asc" ? "asc" : params.get("sort") ? "desc" : DEFAULT_SORT.order,
  };

  const path = useMemo(() => {
    const query = new URLSearchParams();
    for (const key of ["q", "work_mode", "country", "company", "stage", "min_score", "sort", "order"]) {
      const value = params.get(key);
      if (value) query.set(key, value);
    }
    // Jobs marked 👎 are hidden unless the user asks for them ("all").
    const feedback = params.get("feedback") ?? "not_disliked";
    if (feedback !== "all") query.set("feedback", feedback);
    query.set("limit", String(limit));
    return `/api/jobs?${query.toString()}`;
  }, [params, limit]);

  const { data, error, loading } = useApi<JobsResponse>(path, version);
  const { jobs, patch, selected, select } = usePatchableJobs(data?.items);

  function setFilter(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
    setLimit(PAGE);
  }

  function onSort(key: SortKey) {
    const next = nextSort(sort, key);
    const query = new URLSearchParams(params);
    query.set("sort", next.key);
    query.set("order", next.order);
    setParams(query, { replace: true });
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
        <option value="unknown_work_mode">Unknown</option>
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
        <option value="">Hide 👎 (default)</option>
        <option value="all">All decisions</option>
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
      <PageHeader title="Job Rankings" subtitle="Sorted by score by default: professional fit (40%), location feasibility (20%), career projection (20%) and what you have learned to like (20%). Click a column header to sort." />
      <Card actions={data && <span className="muted small">{data.total} jobs</span>}>
        {filters}
        {error && <ErrorBox message={error} />}
        {loading && !data ? <Loading /> : <JobTable jobs={jobs} onSelect={select} onPatch={patch} sort={sort} onSort={onSort} />}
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
