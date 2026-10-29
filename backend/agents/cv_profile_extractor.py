"""CvProfileExtractorAgent: derives "Current position" and "Professional story" from the CV text.

Why it exists: typing those sections by hand is tedious and the CV already holds
the facts. The agent only *proposes* values (nothing is saved here); the UI puts
them in the form so the user can review and save. Prompts live in /prompts and the
provider in llm_client, like every other agent.
"""
import json

from pydantic import BaseModel, Field, ValidationError

from agents.common import parse_traced
from agents.llm_client import LLMClient
from models.candidate_profile import CurrentPosition
from prompts.loader import load_prompt

MAX_CV_CHARS = 12_000
MIN_CV_CHARS = 200


class CvProfileSuggestion(BaseModel):
    current_position: CurrentPosition = Field(default_factory=CurrentPosition)
    professional_story: str = ""


class CvExtractionError(ValueError):
    """The CV is too short or the model answer was unusable."""


class CvProfileExtractorAgent:
    def __init__(self, client: LLMClient) -> None:
        self.client = client

    def extract(self, cv_text: str) -> CvProfileSuggestion:
        cv = cv_text.strip()
        if len(cv) < MIN_CV_CHARS:
            raise CvExtractionError("Upload a CV first (it is empty or too short).")
        raw = self.client.complete_json(
            load_prompt("cv_profile_system"), f"CV\n{cv[:MAX_CV_CHARS]}", stage="cv_extraction", raw_input=cv[:MAX_CV_CHARS]
        )

        def parse() -> CvProfileSuggestion:
            try:
                return CvProfileSuggestion.model_validate(json.loads(raw))
            except (ValueError, TypeError, ValidationError):
                raise CvExtractionError("The model returned an unusable answer. Try again.") from None

        return parse_traced(self.client, parse)
