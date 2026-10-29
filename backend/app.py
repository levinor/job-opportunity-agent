"""FastAPI application: JSON API under /api plus the built React frontend.

The frontend (``/frontend``) is a separate Vite + React project. In production
its build output (``frontend/dist``) is served from here so one process serves
both; during development Vite runs on its own port and proxies /api to this app.
"""
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from routes import ai, analysis, diagnostics, evaluation, feedback, jobs, overview, pipeline, profile, review, sync

FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"

# Azure OpenAI credentials live in the git-ignored .env at the project root.
load_dotenv(FRONTEND_DIST.parent.parent / ".env")

app = FastAPI(title="AI Career Assistant", docs_url=None, redoc_url=None)

# Local-only backend: reject foreign Host headers (DNS rebinding). No CORS,
# the frontend is served by this same app (or proxied by Vite in development).
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

for module in (ai, jobs, evaluation, diagnostics, pipeline, profile, feedback, overview, review, analysis, sync):
    app.include_router(module.router)


@app.get("/health")
def health() -> dict[str, str]:
    # Lets run.py tell whether this very app is already serving on the port.
    return {"app": "job-opportunity-agent", "status": "ok"}


if (FRONTEND_DIST / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        # Client-side routes (/rankings, /pipeline...) all return the app shell.
        if path.startswith("api/"):
            raise HTTPException(status_code=404)
        candidate = (FRONTEND_DIST / path).resolve()
        if path and candidate.is_file() and FRONTEND_DIST in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html", headers={"Cache-Control": "no-store"})
