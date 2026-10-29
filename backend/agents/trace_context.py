"""Trace context: tells the LLM client which evaluation run the next call belongs to.

Why it exists: agents and providers know nothing about tracing. The service that starts an
evaluation opens ``trace_run(job_id)``; every LLM call made inside it (all stages) is recorded
under the same ``evaluation_id``, which is also stored with the evaluation so that the user's
feedback and the debug trace point to the exact same run. Calls made outside a run (e.g. CV
extraction) get their own id.
"""
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass


@dataclass(frozen=True)
class TraceRun:
    evaluation_id: str
    job_id: str | None = None


_current: ContextVar[TraceRun | None] = ContextVar("trace_run", default=None)


def new_evaluation_id() -> str:
    return uuid.uuid4().hex


def current_run() -> TraceRun | None:
    return _current.get()


@contextmanager
def trace_run(job_id: str | None = None):
    run = TraceRun(evaluation_id=new_evaluation_id(), job_id=job_id)
    token = _current.set(run)
    try:
        yield run
    finally:
        _current.reset(token)
