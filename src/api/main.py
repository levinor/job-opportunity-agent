from fastapi import FastAPI
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from api.routers import pages, review

app = FastAPI(title="Job opportunity agent", docs_url=None, redoc_url=None)

# Local-only backend: reject foreign Host headers (DNS rebinding). No CORS,
# the pages are served by this same app.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

app.include_router(review.router)
app.include_router(pages.router)


@app.get("/health")
def health() -> dict[str, str]:
    # Lets run.py tell whether this very app is already serving on the port.
    return {"app": "job-opportunity-agent", "status": "ok"}
