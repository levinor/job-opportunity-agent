# job-opportunity-agent
Creating an IA agent to review job opportunity emails from Gmail account

## Structure

```
job-opportunity-agent/
├── run.py             # single entry point: API + sync + pages + browser
├── sync.py            # Gmail -> extract -> score -> persist (future scheduled use)
├── analyze.py         # legacy deep analysis of SELECTED jobs (fetch page + OpenAI)
├── migrate.py         # imports legacy CSV files into SQLite (also automatic)
├── src/api/           # minimal FastAPI backend (review + preferences pages, feedback API)
├── src/services/      # sync, selection, dashboard state, page and analysis services
├── src/reporting/     # SQLite access and repositories (jobs and analyses)
├── data/job_opportunities.db  # SQLite database: the only source of truth
├── reports/           # optional local HTML output (git-ignored, private)
├── requirements.txt
└── README.md
```

## Storage

All data lives in `data/job_opportunities.db` (SQLite, tables `jobs`, `analysis`
and `processed_emails`). `JobRepository` and `AnalysisRepository` keep their public API;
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
DISCOVERED -> SELECTED -> ANALYZING -> ANALYZED -> APPLIED | REJECTED
DISCOVERED -> REVIEWED_OUT
```

- New jobs are always created as `DISCOVERED`. Reappearing jobs only update
  `last_seen` and `score`; their status is never reset.
- `REVIEWED_OUT`: the user reviewed the job and decided not to send it to AI.
  It never shows up in the review page again.
- The review page (`/review`) lists **only** `DISCOVERED` jobs, pre-filtered by
  title keywords (`JobScorer`), and is the main screen: every card has
  👍 Interesting / 👎 Not Interesting buttons (stored in `job_feedback`), a
  "Why this job was recommended" explanation, and the `preference_score` /
  final score learned from that feedback. Feedback never changes a job's status.
  Each decision can carry optional reason tags (e.g. Too hands-on, Consulting,
  Company, Location, Stack / Right level, Remote…). With tags, the decision only
  teaches the matching features (title family, company, location/remote, stack
  words); without tags it teaches all of them.
- `/preferences` shows the profile learned from the feedback (liked / rejected
  titles, companies, locations, role families, remote ratio, accept rate).
- The deep analysis (`python analyze.py`, `POST /analysis/run`) is **legacy**:
  job sites block automatic access to descriptions, so the UI no longer uses it
  and there is no analysis page. For every `SELECTED` job it still runs
  `ANALYZING` -> download the offer URL -> `OpenAIJobAnalyzer` -> save in
  `analysis` -> `ANALYZED`. Needs `OPENAI_API_KEY`.

## Usage

```
pip install -r requirements.txt

python run.py
```

`run.py` starts the FastAPI backend on `127.0.0.1:8000` (unless it is already
running), regenerates `reports/*.html` and opens `http://127.0.0.1:8000/review`
immediately. The Gmail sync then runs in a background thread; refresh the page to
see the new jobs. A failing sync is only reported and does not affect the stored
jobs. Options: `--no-sync`, `--no-browser`. Press Ctrl+C to stop the API.

### Incremental sync

Every processed Gmail message is stored in the `processed_emails` table
(`message_id`, `processed_at`). A sync lists the label's message ids (cheap, no
bodies), ignores the ones already stored and only downloads/extracts the new ones.
Each email's jobs and its `message_id` are committed in one transaction, so an
email is either fully processed or retried next run (e.g. after an OpenAI error).
`gmail.max_results` in `config.json` is the maximum number of **new** emails
processed per run (newest first); any remainder is picked up by the next run.

Each successfully processed email is also marked as **read** in Gmail (the
`UNREAD` label is removed), so the label's unread counter empties. Failed emails
stay unread. This needs the `gmail.modify` scope: regenerate the token once with
`python getToken.py` from `src/auth/` (replace `src/auth/token.json`). With the
old read-only token the sync still works and just reports that marking failed.

```
python sync.py      # only Gmail -> extract -> score -> persist
python analyze.py   # legacy: deep analysis of SELECTED jobs
```

Pages are served by the API so that the 👍 / 👎 buttons can call the real
endpoint (`POST /feedback/{job_id}`) on the same origin; a saved copy opened
through `file://` cannot save feedback.

### `POST /review/complete` (legacy)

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
