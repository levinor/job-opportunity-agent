"""JobAnalysisAgent (stage 1): raw job description → evidence-backed StructuredJobProfile.

Why it exists: reading the offer and judging it are different jobs. Doing them in one prompt
let the title and the tone of the text bias the verdict. This stage knows nothing about the
candidate; it only extracts what the text says, with a score, a confidence and verbatim quotes.
The pipeline then *verifies* every quote against the original description: a quote that is not
really there is dropped and the signal is downgraded to low confidence ("unknown"), so the coach
cannot build conclusions on invented evidence.
"""
import re

from agents.common import clamp_int, parse_json_object, parse_traced, string_list
from agents.llm_client import LLMClient
from models.evaluation_pipeline import (
    JOB_DIMENSIONS,
    NO_EVIDENCE,
    ScoredSignal,
    StructuredJobProfile,
)
from prompts.loader import load_prompt

_SCOPES = ("single_team", "multi_team", "organizational", "unknown")
_CONFIDENCES = ("high", "medium", "low")
_MIN_QUOTE_PART = 12  # shorter fragments (e.g. "...") are not meaningful evidence


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[\"'“”‘’`*_]", "", text)).strip().lower()


def verified_quotes(quotes: list[str], description: str) -> list[str]:
    """Keeps the quotes that really appear in the description (ellipses allowed)."""
    haystack = _norm(description)
    kept = []
    for quote in quotes:
        parts = [p for p in re.split(r"…|\.\.\.", quote) if len(_norm(p)) >= _MIN_QUOTE_PART]
        if parts and all(_norm(p) in haystack for p in parts):
            kept.append(quote)
    return kept


class JobAnalysisAgent:
    def __init__(self, client: LLMClient) -> None:
        self.client = client

    def analyze(
        self, title: str, company: str | None, location: str | None, description: str
    ) -> StructuredJobProfile:
        user_prompt = (
            f"Title: {title}\nCompany: {company or 'unknown'}\nLocation: {location or 'unknown'}\n\n"
            f"JOB DESCRIPTION\n{description}"
        )
        raw = self.client.complete_json(
            load_prompt("job_analysis_system"), user_prompt, stage="job_analysis", raw_input=description
        )
        return parse_traced(self.client, lambda: self.parse(raw, description))

    @staticmethod
    def parse(raw: str, description: str) -> StructuredJobProfile:
        payload = parse_json_object(raw, "Job analysis")
        if payload.get("is_job_description") is False:
            return StructuredJobProfile(
                is_job_description=False,
                insufficient_reason=str(payload.get("insufficient_reason") or "Not a job description"),
            )

        raw_signals = payload.get("signals") if isinstance(payload.get("signals"), dict) else {}
        signals = {name: JobAnalysisAgent._signal(raw_signals.get(name), description) for name in JOB_DIMENSIONS}

        scope = str(payload.get("scope", "unknown")).strip().lower()
        return StructuredJobProfile(
            role_summary=str(payload.get("role_summary", "")).strip(),
            title_level=str(payload.get("title_level", "")).strip(),
            career_level=str(payload.get("career_level", "")).strip(),
            scope=scope if scope in _SCOPES else "unknown",
            scope_evidence=verified_quotes(string_list(payload.get("scope_evidence")), description),
            signals=signals,
            unknowns=string_list(payload.get("unknowns")),
        )

    @staticmethod
    def _signal(raw, description: str) -> ScoredSignal:
        if not isinstance(raw, dict):
            return ScoredSignal()
        evidence = verified_quotes(string_list(raw.get("evidence")), description)
        confidence = str(raw.get("confidence", "low")).lower()
        confidence = confidence if confidence in _CONFIDENCES else "low"
        reason = str(raw.get("reason", "")).strip()
        if not evidence:
            # No quote survived verification: whatever the model "felt" is a guess.
            if confidence != "low":
                reason = f"{reason} (downgraded: no verifiable quote in the description)".strip()
            confidence = "low"
            reason = reason or NO_EVIDENCE
        return ScoredSignal(
            score=clamp_int(raw.get("score"), 0, 10),
            confidence=confidence,
            reason=reason,
            evidence=evidence,
        )
