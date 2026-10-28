from fastapi import FastAPI
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from api.routers import analysis, feedback, pages, review, sync

app = FastAPI(title="Job opportunity agent", docs_url=None, redoc_url=None)

# Local-only backend: reject foreign Host headers (DNS rebinding). No CORS,
# the pages are served by this same app.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

app.include_router(review.router)
app.include_router(pages.router)
app.include_router(analysis.router)
app.include_router(sync.router)
app.include_router(feedback.router)


@app.get("/health")
def health() -> dict[str, str]:
    # Lets run.py tell whether this very app is already serving on the port.
    return {"app": "job-opportunity-agent", "status": "ok"}
