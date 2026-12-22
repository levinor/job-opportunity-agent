# Job Opportunity Agent

[![CI](https://github.com/levinor/job-opportunity-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/levinor/job-opportunity-agent/actions/workflows/ci.yml)

A local-first assistant that turns a mailbox full of job alerts into a ranked, explainable shortlist.
It reads job emails from Gmail, extracts the offers with an LLM, ranks them against a candidate
profile, learns from 👍/👎 feedback, and runs a three-stage AI evaluation of the offers worth a
closer look.

The question it tries to answer is not "do I match this job?" but **"does this job move me towards
the career I want, and can I actually take it?"**

**Stack:** Python, FastAPI, Pydantic, SQLite · React, TypeScript, Vite · OpenAI · Gmail API

## How it works

```mermaid
flowchart LR
    Gmail -->|incremental sync| Extract[LLM extraction<br/>+ link verification]
    Extract --> DB[(SQLite)]
    DB --> Rank[Ranking<br/>deterministic]
    Profile[Candidate profile] --> Rank
    Feedback[👍 / 👎 feedback] --> Rank
    Rank --> UI[React UI]
    UI -->|paste a description| Eval[AI evaluation<br/>3 stages]
    Eval --> DB
    Eval -.-> Traces[(LLM traces)]
```

The AI evaluation separates *reading* the offer from *judging* it:

```mermaid
flowchart LR
    D[Job description] --> A[1. Job analysis<br/>signals + quotes]
    A --> V{Quotes really<br/>in the text?}
    V -->|yes| C[3. Career coach]
    V -->|no: downgraded<br/>to unknown| C
    P[Candidate profile + CV] --> B[2. Candidate profile<br/>normalised, cached]
    B --> C
    F[Learned preferences] --> C
    C --> R[Verdict, scores,<br/>trade-offs, questions]
```

## Design decisions

| Decision | Why | Trade-off |
| --- | --- | --- |
| **Three agents instead of one prompt** | In a single prompt, the job title and the tone of the ad biased the verdict. The analysis stage never sees the candidate, and the coach never sees the raw ad. | Up to three calls per evaluation; the candidate stage is cached until the profile changes. |
| **Evidence is checked in code** | Every quote the model returns is searched for in the original description. If it isn't there, it is dropped, and a signal left without quotes becomes "unknown". | A correct but paraphrased quote is lost too. |
| **The final score is deterministic** | The LLM supplies the professional fit; plain, tested code blends it with location, career projection and learned preferences. The UI shows the weight of each part. | The weights are hand-tuned. |
| **Missing data is left out, not guessed** | A component with no data hands its weight to the others instead of adding a fake neutral 50. | Scores of sparse offers rest on fewer signals. |
| **Hard constraints are separate from fit** | On-call duty, work authorization or clearance become a visible, capped penalty, so "great role, difficult conditions" does not look like "poor fit". | One more concept to explain in the UI. |
| **Idempotent sync** | The jobs of an email and its "processed" mark are committed in one transaction. A crash neither loses jobs nor skips emails, and failed emails are retried. | An email that fails mid-way costs a second LLM call. |
| **Agents depend on an `LLMClient` protocol** | Provider and model are settings, changed at runtime. Prompts, tokens, latency and errors of every agent call are traced. | Email extraction still calls OpenAI directly (see [limitations](#known-limitations)). |
| **SQLite, one process** | It is a single-user tool holding personal data: nothing to deploy, and a backup is a file copy. | Not meant for several users. |

### Final score

| Component | Weight | Source |
| --- | --- | --- |
| Professional fit | 40% | AI evaluation, or title keywords until there is one |
| Location feasibility | 20% | Work mode, office days, explicit residency requirements |
| Career projection | 20% | Seniority of the role against the target |
| Learned preferences | 20% | 👍/👎 history and reasons |

The constraint risk (up to 15 points) is then subtracted.

## Getting started

You need Python 3.14 (the version it is developed and tested on), Node.js 22 or later, an OpenAI API
key, and a Google Cloud OAuth client of type *Desktop app* with the Gmail API enabled.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then set OPENAI_API_KEY
```

1. Save the OAuth client file as `backend/auth/credentials.json`.
2. In Gmail, label your job alerts `JobSearch` (configurable in `backend/config/config.json`).
3. Start it:

```bash
python run.py
```

This builds the frontend when needed, serves everything on <http://127.0.0.1:8000> and starts a
sync. The first one opens the browser to ask for Gmail permission. To look around without Gmail, use
`python run.py --no-sync`.

### Development

```bash
python run.py --no-sync --no-browser          # API on :8000
cd frontend && npm run dev                    # UI with hot reload, proxies /api
python -m unittest discover -s backend/tests  # tests: no network, no API key
```

## Project layout

```
backend/
├── routes/         HTTP layer, no business logic
├── services/       ranking, location, constraints, learning, sync
├── agents/         the evaluation stages and the LLM client
├── ai/             LLM providers and email extraction
├── prompts/        prompts as versioned Markdown files
├── repositories/   SQLite schema and data access
├── models/         domain models
├── tests/
└── dependencies.py composition root
frontend/src/       React single-page app
docs/REFERENCE.md   detailed behaviour, API and scoring rules
```

## Privacy and security

- Data stays in a local SQLite file, except what is sent to OpenAI:
  - **on every sync**, the first 10,000 characters of each new job email, plus its links;
  - **when you upload a CV or request an evaluation**, the CV, profile and job description involved.
- The server listens on `127.0.0.1` only and rejects unknown `Host` headers (DNS rebinding).
- Gmail access uses the `gmail.modify` scope, needed to mark processed emails as read.
- Links proposed by the model are accepted only if they appear in the email.
- Credentials, the database and LLM traces are git-ignored. Traces contain CV text; their retention
  is configurable in Settings → Diagnostics.

## Known limitations

- **Location rules assume a candidate living in Valencia, Spain**, and the career coach prompt assumes
  a senior engineer aiming for Principal or Staff roles. Both belong in the candidate profile.
- **There is no evaluation set for the prompts.** Tests cover the deterministic code and the
  handling of model output, not the quality of the model's judgement.
- **Email extraction bypasses the provider abstraction**: it uses a fixed OpenAI model and is not traced.
- **The local API has no authentication or CSRF protection**, so it must not be exposed to a network.
- Job descriptions are pasted by hand, because most job boards block automated access.

Planned work is in the [roadmap](docs/ROADMAP.md).

## License

[MIT](LICENSE)
