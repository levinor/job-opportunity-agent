# job-opportunity-agent
Creating an IA agent to review job opportunity emails from Gmail account

## Structure

```
job-opportunity-agent/
├── run.py             # single entry point: API + sync + pages + browser
├── sync.py            # Gmail -> extract -> score -> persist (future scheduled use)
├── analyze.py         # placeholder for the future AI analysis process
├── migrate.py         # imports legacy CSV files into SQLite (also automatic)
├── src/api/           # minimal FastAPI backend (review + analysis pages, review API)
├── src/services/      # sync, selection, dashboard state, page and analysis services
├── src/reporting/     # SQLite access and repositories (jobs and analyses)
├── data/job_opportunities.db  # SQLite database: the only source of truth
├── reports/           # optional local HTML output (git-ignored, private)
├── requirements.txt
└── README.md
```

## Storage

All data lives in `data/job_opportunities.db` (SQLite, tables `jobs` and
`analysis`). `JobRepository` and `AnalysisRepository` keep their public API;
write sequences use `BEGIN IMMEDIATE` transactions (`repository.transaction()`),
so the API and a sync running at the same time cannot lose updates.

Legacy `data/jobs.csv` and `data/analysis.csv` are imported automatically the
first time the database is opened (or with `python migrate.py`) and renamed to
`*.csv.migrated`. Nothing reads CSV files afterwards; delete the `.migrated`
files once you have checked the data. The database holds personal job-search
data and is git-ignored.

## Pipeline

Each job in the `jobs` table has a persistent `status`:

```
DISCOVERED -> SELECTED -> ANALYZED -> APPLIED | REJECTED
DISCOVERED -> REVIEWED_OUT
```

- New jobs are always created as `DISCOVERED`. Reappearing jobs only update
  `last_seen` and `score`; their status is never reset.
- `REVIEWED_OUT`: the user reviewed the job and decided not to send it to AI.
  It never shows up in the review page again.
- The review page lists **only** `DISCOVERED` jobs.
- The analysis page lists **only** `ANALYZED` jobs, ordered by `deep_score` desc
  (Apply / Reject buttons are visual placeholders for now).
- Analyses live in the `analysis` table (one row per `job_id`), managed by
  `AnalysisRepository`. `OpenAIJobAnalyzer` is a placeholder: no OpenAI analysis
  is implemented yet.

## Usage

```
pip install -r requirements.txt

python run.py
```

`run.py` starts the FastAPI backend on `127.0.0.1:8000` (unless it is already
running), runs the Gmail sync, regenerates `reports/*.html` and opens
`http://127.0.0.1:8000/review`. A failing sync is reported but does not prevent
reviewing the stored jobs. Options: `--no-sync`, `--no-browser`. Press Ctrl+C to
stop the API.

```
python sync.py      # only Gmail -> extract -> score -> persist
python analyze.py   # placeholder: lists SELECTED jobs, no AI call yet
```

Pages are served by the API so that "Send to AI" can call the real endpoint on
the same origin; opening a saved copy through `file://` cannot save the review.

### `POST /review/complete`

```json
{ "selected": ["job_id_1", "job_id_2"], "reviewed": ["..."] }
```

- `selected` DISCOVERED jobs become `SELECTED`.
- The remaining DISCOVERED jobs become `REVIEWED_OUT`.
- `reviewed` is optional (the review page sends the ids it displayed). When
  given, only those are closed out, so jobs discovered by a sync after the page
  was rendered stay `DISCOVERED`. When omitted, every other DISCOVERED job is closed.
- Response: `{"selected": n, "reviewed_out": n, "ignored": ["ids not DISCOVERED"]}`.

## Planned: Daily Job Sync (GitHub Actions, not implemented)

A scheduled workflow would run `python sync.py` every day at 07:00 (Spain:
cron `0 5 * * *` UTC in summer, `0 6 * * *` in winter, as cron has no time zone):
Gmail -> extract -> score -> persist. It must not start a review or an
analysis. Requirements before enabling it: Gmail OAuth and OpenAI credentials as
repository secrets, and private storage to persist `data/job_opportunities.db`
(it is git-ignored and holds personal job-search data).

## Planned: asynchronous analysis queue (not implemented)

`JobStatus` already reserves the states for a non-blocking AI analysis:

```
SELECTED -> QUEUED_FOR_ANALYSIS -> ANALYZING -> ANALYZED
```

A worker would take `SELECTED` jobs, mark them `QUEUED_FOR_ANALYSIS`/`ANALYZING`
via `JobRepository.update_status`, call `OpenAIJobAnalyzer`, store the result with
`JobAnalysisService.record_analysis` and finish in `ANALYZED`. The UI only reads
statuses, so a long analysis never blocks it.

## Privacy

Generated pages and CSV files contain personal job-search information. Do not
publish them (no public GitHub Pages or other public hosting). Serve them only
from the local backend or keep them as private artifacts. `reports/` is
git-ignored.
