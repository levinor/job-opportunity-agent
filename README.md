# AI Career Assistant

Reads job-opportunity emails from Gmail, scores them, learns from your 👍/👎
feedback and tracks your applications. React SPA + FastAPI JSON API + SQLite.

## Structure

```
run.py / sync.py / analyze.py / migrate.py / reset_for_feedback_testing.py   # CLI entry points
backend/
├── app.py            # FastAPI app; serves frontend/dist and the /api routes
├── dependencies.py   # composition root (builds services)
├── routes/           # thin HTTP layer: jobs, pipeline, profile, feedback, overview, legacy
├── services/         # ranking, pipeline, feedback learning, sync, evaluation orchestration
├── repositories/     # SQLite schema + data access
├── models/           # pydantic/dataclass models (pipeline, candidate profile, ranked job)
├── agents/           # JobEvaluatorAgent + LLMClient (reads Settings → AI)
├── prompts/          # prompt templates (never inline in routes)
└── config/           # config.json
frontend/             # React + Vite + TypeScript (persistent sidebar layout, dark theme)
data/job_opportunities.db   # SQLite, git-ignored
```

## Run

```
pip install -r requirements.txt
python run.py            # prepares the frontend, then starts API + UI
```

On the first run, or after frontend changes, `run.py` installs the locked npm
dependencies when needed and builds the React app. Node.js (including npm) is
required only when a frontend build is needed.

Frontend dev mode (hot reload, proxies `/api` to port 8000):
`python run.py` in one terminal and `cd frontend && npm run dev` in another.

## Views

Dashboard, Job Rankings (filters + global search), Job Pipeline (Kanban, stage
counts, time per stage, history), Offers, Feedback Learning, Profile, Settings.

## API (all under `/api`)

- `GET /api/jobs`, `GET /api/jobs/{id}` – ranked jobs with filters and facets
- `GET /api/pipeline`, `PUT /api/pipeline/{id}`, `GET /api/pipeline/{id}/history`, `GET /api/offers`
- `GET|PUT /api/profile` – rich candidate profile (see "Profile" below)
- `GET /api/profile/completeness|learning|history|context`, `POST /api/profile/learning/refresh`
- `POST|DELETE /api/profile/cv` – upload (PDF/DOCX/TXT/MD) or remove the CV; only the extracted text is stored
- `POST /api/profile/cv/extract` – the AI proposes *Current position* and *Professional story* from the stored CV (`CvProfileExtractorAgent`); nothing is saved until you press Save profile. The UI runs it after every CV upload (filling only empty fields) and offers "Regenerate profile from CV" (overwrites)
- `GET|POST|DELETE /api/jobs/{id}/evaluation` – AI evaluation of a pasted description; `GET /api/ai/status`
- `POST /api/feedback/{id}`, `GET /api/learning`
- `GET /api/stats`, `/api/dashboard`, `/api/settings`
- Legacy: `POST /api/analysis/run`, `POST /api/review/complete`, sync routes

Pipeline stages (`pipeline_stage` / `pipeline_history`) are independent of the
legacy `jobs.status`.

## Scoring and learning

Without AI, `score` blends keyword score (70%) and a preference score learned
from feedback (30%); `match_percentage` measures fit with the stored candidate
profile. Feedback is stored in `job_feedback` (`feedback`, `reasons`,
`created_at`, `ai_score_when_rated`) and feeds pattern detection
(`learning_patterns.py`). Rejection reasons such as "Salary" or "No longer
accepting applications" count as decisions but teach no title/company/stack taste.

## Profile (intelligence center)

The profile is one JSON document (`candidate_profile`) with collapsible sections in the UI:
current position, career goals (target roles, seniority, timeline, 11 weighted priorities 1-10),
preferences (company stage/size/industries, work style, locations), **hard and soft red flags**,
compensation, career direction (open questions), professional story and CV. Two read-only
sections are generated: *Learning profile* (inferences from your 👍/👎, stored in `learning_profile`)
and *Evaluation history* (liked/disliked, applications, interviews, offers).

- Migration is automatic: the old `avoid_signals` list is split on load into `hard_red_flags`
  (staff augmentation, body shopping, outsourcing) and `soft_red_flags`; every other field keeps
  loading thanks to defaults. Nothing is lost.
- Heuristic scoring is unchanged except red flags: each hard flag found in title/company/location
  takes −30 (max −50), each soft flag −8 (max −20) from the keyword/profile score. AI scores are not penalised.
- `services/profile_completeness.py` computes the completeness % and the missing important data;
  the AI prompt tells the model to note reduced precision when something important is missing.
- `CandidateContextService.build_candidate_context()` combines CV, story, priorities, direction,
  roles, learned inferences and feedback into one `CandidateContext` (inspect it at
  `GET /api/profile/context`). It is the single input of `JobEvaluatorAgent`.

## AI evaluation (OpenAI)

Open a job (`/jobs/:id`), paste its description and press **Evaluate with AI**.
`JobEvaluatorAgent` compares it with your profile, growth expectations and CV
(Profile page) plus the patterns learned from your feedback, and returns
`match_score`, `recommendation`, `summary`, `strengths`, `concerns`, `red_flags`,
`key_questions` (3-5 interview questions) and `verdict` (career coach verdict).
The prompt (`prompts/job_evaluator_system.md`) asks for a holistic, career-coach judgement
(trajectory, scope of influence, ownership vs management, business alignment, title vs scope;
hands-on coding is judged by whether it enables technical leadership) instead of a weighted score.
`recommendation` holds the career classification: Strong Promotion, Promotion, Growth Opportunity,
Lateral Move, Lateral Move With Concerns or Step Backwards. The result is stored in `job_evaluation`; for evaluated jobs that
score **replaces** the heuristic one in the ranking (the keyword and preference
scores stay visible in the detail). Prompts live in `backend/prompts/`.

Create a git-ignored `.env` in the project root:

```
OPENAI_API_KEY=...
```

Provider, model and parameters are chosen in **Settings → AI** and saved in the database
(`ai_settings`); the next evaluation uses them without a restart. Models are fetched live
from the provider (`GET /api/ai/models`), nothing is hardcoded in the frontend. Pick a
quality preset (Cheap / Balanced / Premium, each mapped to a configurable model) or
override the model manually under Advanced, plus temperature and max tokens.
`OPENAI_MODEL` only sets the default model of a fresh install.

Providers live in `backend/ai/providers` behind the `AIProvider` contract
(`OpenAIProvider`; `FutureAzureProvider` / `FutureAnthropicProvider` are placeholders).
To add one (Azure, Anthropic, Gemini): implement `is_configured`, `list_models` and
`complete_json`, set `available = True` and `default_presets`, and register it in
`registry.py`. Agents depend only on `LLMClient`, so no agent or UI change is needed.
Your CV text and the description are sent to the provider only when you press the button.

## Testing helper

`python reset_for_feedback_testing.py` reopens all jobs as DISCOVERED without
touching `processed_emails`, scores or feedback.
