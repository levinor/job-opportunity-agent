# Reference

Detailed behaviour of each part. For the overview and the setup, see the [README](../README.md).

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

The header's **Repair links** action searches Gmail for stored jobs without a URL.
It first checks link text for the complete job title and company, and falls back
to extraction when no direct match exists. Ambiguous direct matches are not
assigned. It does not replace existing URLs or mark emails as read.

Pipeline stages (`pipeline_stage` / `pipeline_history`) are independent of the
legacy `jobs.status`.

## Scoring and learning

`score` is viability-first: 40% professional fit (keyword score, or the AI
evaluation when one exists), 20% `location_feasibility` (0-100, from the listed
location plus the description when it belongs to a single job: days per week in
office, "onsite", "hybrid", "based in <city>"…), 20% career projection (seniority
of the title versus the target seniority of the profile, or the AI evaluation's
`career_progression`) and 20% preferences learned from feedback. Weights live
in `services/score_blend.py`, the location rules in
`services/location_feasibility.py`, the career rules in
`services/career_projection.py`. A job whose work mode is not stated gets a
neutral regional location score instead of being assumed onsite. Location
restrictions need direct evidence (`services/location_evidence.py`): explicit
statements such as "must reside in the US" or "authorized to work in the UK"
(high confidence) lower the score; indirect hints (US benefits, USD salary, the
listing's country) are only shown as observations, and when they are all there
is, the location part is left out of the final score ("Impact on score: None").
The AI job analysis also returns a `location_eligibility` whose quotes are
verified against the description. Each ranked job
carries a `location_assessment` (label, evidence, inferred signals, confidence, impact on the final score) and
a `career_projection`, shown in the UI. `match_percentage` measures fit with the stored candidate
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
`JobEvaluatorAgent` runs a multi-stage pipeline (each stage is an agent with typed input/output in
`models/evaluation_pipeline.py` and its own prompt in `backend/prompts/`):

1. **JobAnalysisAgent** reads only the description and returns a structured job profile: scope,
   title level vs real career level, and ten 0-10 signals (hands-on, architecture ownership,
   technical leadership, people management, business/strategic/cross-team influence, mentoring,
   delivery focus, remote flexibility). Every signal has a confidence and verbatim quotes; quotes
   that are not really in the text are dropped and the signal becomes "low confidence" (unknown).
   Login/cookie/marketing text is rejected here.
2. **CandidateProfileAgent** normalises your profile into stable facts (desired level, prefers
   architecture / cross-team scope / people management, accepts hands-on with leadership...).
   It is cached (`structured_candidate_profile`) and regenerated only when the profile changes.
3. **CareerCoachAgent** receives both structured profiles plus *signals* (feedback history,
   learned preferences), reasons about trade-offs first, then scores six dimensions
   (career progression, architecture, technical leadership, organizational influence, business
   impact, lifestyle; 0-100 each) and gives the overall `match_score`, the career classification
   (`recommendation`: Strong Promotion ... Step Backwards), strengths, concerns, red flags,
   key questions and verdict.

Everything is stored in `job_evaluation` (`dimension_scores`, `job_analysis`, `candidate_profile`,
`evaluation_reasoning`) and shown under **Evaluation Debug** in the job detail, where every dimension
expands to "Why did AI reach this conclusion?" with the extracted evidence. Future inputs (liked /
disliked examples, comparables) go into `EvaluationSignals`, so the stages do not change. For evaluated
jobs the score **replaces** the heuristic one in the ranking. The three stages use the model selected in
Settings → AI; a stronger model (Balanced / Premium preset) reasons noticeably better than `gpt-4o-mini`.
Old evaluations stay valid; re-evaluate to get dimensions and evidence.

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

### Evaluation traces and feedback (Settings → Diagnostics)

Every LLM call is stored in `evaluation_traces` (evaluation_id, timestamp, provider, model,
system/user prompt, raw input, raw output, parsed output, tokens, duration, success, error).
One evaluation = one *run* (`evaluation_id`, also saved with the evaluation) of 2–3 calls
(job_analysis, candidate_profile, career_coach); CV extraction calls get their own run.
Retention (`diagnostics_settings`) keeps the last N **runs** (default 200) and can clean up
automatically after each evaluation; "Clean up now" and "Clear all" are also available.
Endpoints: `GET /api/diagnostics/runs[/{id}]`, `GET/PUT /api/diagnostics/settings`,
`GET /api/diagnostics/stats`, `POST /api/diagnostics/cleanup`, `DELETE /api/diagnostics/traces`.

The AI evaluation card asks "Was this evaluation helpful?" (👍/👎 + optional comment), stored in
`evaluation_feedback` linked to `evaluation_id` (`PUT/GET /api/evaluations/{id}/feedback`) for
future learning. Traces contain your CV/profile text; they stay in the local database.

## Testing helper

`python reset_for_feedback_testing.py` reopens all jobs as DISCOVERED without
touching `processed_emails`, scores or feedback.
