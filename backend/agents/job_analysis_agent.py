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
from services.hard_constraints import CATEGORIES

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
            location_eligibility=JobAnalysisAgent._eligibility(payload.get("location_eligibility"), description),
            hard_constraints=JobAnalysisAgent._constraints(payload.get("hard_constraints"), description),
            unknowns=string_list(payload.get("unknowns")),
        )

    @staticmethod
    def _constraints(raw, description: str) -> list[dict]:
        """A hard constraint survives only with a known category and a quote really in the text."""
        if not isinstance(raw, list):
            return []
        result = []
        for item in raw:
            if not isinstance(item, dict) or item.get("category") not in CATEGORIES:
                continue
            quotes = item.get("evidence")
            quotes = verified_quotes([quotes] if isinstance(quotes, str) else string_list(quotes), description)
            if not quotes:
                continue
            value = item.get("value")
            result.append(
                {
                    "category": item["category"],
                    "requirement": str(item.get("requirement") or "").strip(),
                    "evidence": quotes[0],
                    "region": str(item.get("region") or "").strip(),
                    "value": clamp_int(value, 0, 100) if isinstance(value, (int, float)) else None,
                }
            )
        return result

    @staticmethod
    def _eligibility(raw, description: str) -> dict:
        """An "explicit" restriction survives only with a quote really present in the text."""
        none_found = {"restriction": "none_found", "evidence": [], "regions": []}
        if not isinstance(raw, dict):
            return none_found
        result = {
            "restriction": "none_found",
            "type": str(raw.get("type") or "").strip().lower(),
            "regions": string_list(raw.get("regions")),
            "evidence": verified_quotes(string_list(raw.get("evidence")), description),
            "inferred_signals": string_list(raw.get("inferred_signals")),
            "visa_sponsorship": str(raw.get("visa_sponsorship") or "unknown").strip().lower(),
        }
        if str(raw.get("restriction", "")).lower() == "explicit" and result["evidence"] and result["regions"]:
            result["restriction"] = "explicit"
        return result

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
