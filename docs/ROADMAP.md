# Roadmap

Improvements in order of impact. Each entry stands on its own: why it matters, where to look, a
suggested approach, and what "done" means. File references date from December 2026.

| # | Item | Size | Status |
| --- | --- | --- | --- |
| 1 | [Evaluation set for the prompts](#1-evaluation-set-for-the-prompts) | L | To do |
| 2 | [Demo data and README screenshot](#2-demo-data-and-readme-screenshot) | M | To do |
| 3 | [CSRF protection for the local API](#3-csrf-protection-for-the-local-api) | S | To do |
| 4 | [Vite and React Router upgrades](#4-vite-and-react-router-upgrades) | S–M | To do |
| 5 | [Smaller items](#5-smaller-items) | – | To do |

Items 1 to 4 are independent. Checks for any change:

```bash
python -m unittest discover -s backend/tests
cd frontend && npm run build
```

## 1. Evaluation set for the prompts

**Why.** Tests cover the deterministic code and the parsing of model output, but nothing measures the
model's judgement. Today a prompt or model change cannot be shown to be an improvement.

**Where to look**
- `backend/agents/job_evaluator.py`: `JobEvaluatorAgent.evaluate()` runs the three stages and can be
  called without the API or the database.
- `backend/agents/llm_client.py`: `LLMClient` protocol. `ConfiguredLLMClient` accepts `traces=None`,
  but reads its model from the settings stored in the database.
- `backend/agents/job_analysis_agent.py`: `verified_quotes()` drops quotes that are not in the text.
- `backend/prompts/`: the prompts under test.

**Approach**
1. Create `evals/cases/` with 15–20 **synthetic** job descriptions and one fictional profile. Cover:
   clear promotion, inflated title, implementation role with a senior title, hard constraints, remote
   with a residency requirement, US benefits without a restriction, and text that is not a job ad.
2. Label each case with ranges and categories rather than exact scores: accepted recommendations,
   score range, expected hard constraints, expected `is_job_description`.
3. Write a runner that reports, per model: recommendation accuracy, scores within range, precision and
   recall of hard constraints, share of quotes that fail verification, tokens and latency.
4. Repeat each case about three times, because the output varies between runs.

**Watch out**
- Never build cases from the real database: it holds personal data.
- It costs money and needs an API key, so run it on demand and keep it out of the CI for each push.
- `parse()` discards unverified quotes silently; compare against the raw output to count them.

**Done when** one command produces a results table, and the README shows it for at least two models.

## 2. Demo data and README screenshot

**Why.** The README has diagrams but shows no product, and a visitor cannot try the app without Gmail
and an API key.

**Where to look**
- `backend/repositories/database.py`: `DEFAULT_DB_FILE` and the schema.
- `run.py`: command-line flags (`--no-sync`, `--no-browser`).
- `backend/services/ranking_service.py`: what an evaluation must contain to be displayed.

**Approach**
1. Let an environment variable such as `JOB_AGENT_DB` override `DEFAULT_DB_FILE`.
2. Add a seed script with about 25 fictional offers, a profile, feedback, pipeline stages and two or
   three stored evaluations.
3. Add `python run.py --demo`: demo database, no sync.
4. Capture the rankings and the evaluation detail into `docs/images/` and add them to the README.

**Watch out**
- Repositories take `DEFAULT_DB_FILE` as a default argument, so it is fixed at import time. The
  variable must be set before anything from `backend/` is imported.
- Check in Settings that the demo database is the one in use before taking any screenshot.

**Done when** a fresh clone shows a populated app with `python run.py --demo` and no credentials.

## 3. CSRF protection for the local API

**Why.** While the app is running, a page open in the same browser can send it requests. Those that
need no CORS preflight go through: `POST /api/sync/run`, `POST /api/sync/repair-links`,
`POST /api/profile/cv` (multipart, replaces the CV) and other `POST` routes without a JSON body. The
page cannot read the responses. `TrustedHostMiddleware` does not help, as the `Host` header is valid.

**Where to look:** `backend/app.py` (middleware), `frontend/src/api.ts` (the only `fetch` wrapper),
`frontend/vite.config.ts` (development proxy).

`backend/routes/analysis.py` already refuses `Sec-Fetch-Site: cross-site` on its own route; the
middleware should replace that check so the rule lives in one place.

**Approach.** Add a middleware that answers 403 to `POST`, `PUT`, `PATCH` and `DELETE` when the
`Origin` header is present and not allowed. Allow requests without `Origin`, which come from
command-line clients.

**Watch out:** in development the origin is Vite's (`http://localhost:5173`), so allow it as well as
`http://127.0.0.1:8000` and `http://localhost:8000`.

**Done when** tests cover a foreign origin (403), the app's own origin, the Vite origin and no origin,
and the limitation is updated in the README.

## 4. Vite and React Router upgrades

**Why.** `npm audit` reported 5 advisories in December 2026: Vite (critical), React Router (high),
esbuild, react-router-dom and semver (moderate). Vite and esbuild affect the development server only.

**Where to look**
- Installed: `vite` 5.4.21, `react-router-dom` 6.30.6, `@vitejs/plugin-react` 4.7.0, React 18.3.1.
- The fixes proposed then were `vite` 8.4.5 and `react-router-dom` 7.18.8, both major versions.
- Router usage is basic (`BrowserRouter`, `Routes`, `Link`, `NavLink`, `useParams`,
  `useSearchParams`, `useNavigate`, `Outlet`) and lives in seven files under `frontend/src`.

**Approach.** One commit each: `npm audit fix` for semver, then React Router, then Vite together with
its React plugin. Read each migration guide first, and run `npm audit` again because advisories change.

**Watch out:** there are no frontend tests. Check by hand every page, reloading on a nested URL such
as `/jobs/<id>`, the filters kept in the Rankings URL, and the development proxy. Confirm that the
Node.js version in `ci.yml` and the README still meets Vite's minimum.

**Done when** `npm audit` reports nothing high or critical, and CI passes.

## 5. Smaller items

- **Move personal assumptions into the profile.** The home region is hardcoded in
  `backend/services/location_feasibility.py` (`_HOME_RE`, `_MADRID_RE`, `_BARCELONA_RE`) and the
  eligible regions in `location_evidence.py`. The *Leverage assessment* section of
  `backend/prompts/career_coach_system.md` describes one specific candidate. Do item 1 first, so that
  the effect of the prompt change can be measured.
- **Bring email extraction under `LLMClient`.** `backend/ai/openai_job_extractor.py` and
  `openai_job_analyzer.py` call OpenAI directly with a fixed model and leave no trace.
- **Remove `backend/test_gmail.py`.** Obsolete script that starts an OAuth flow on import.
- **Update the GitHub Actions versions.** CI warns that `checkout@v4`, `setup-node@v4` and
  `setup-python@v5` target the deprecated Node.js 20.
