import json
import os
from abc import ABC, abstractmethod
from datetime import datetime

from dotenv import load_dotenv
from openai import OpenAI

from jobs import debug_trace
from models.job_analysis import JobAnalysis
from models.job_opportunity import JobOpportunity

load_dotenv()

DEFAULT_MODEL = "gpt-4o-mini"

# First version of the prompt: the goal is reasonable results, not tuning.
PROMPT = """You are an assistant that evaluates job offers for a candidate.

Candidate profile: senior software engineer / architect with a .NET and Azure
background, looking for Principal, Staff, Tech Lead or Architect level roles
(cloud-native, microservices, software architecture, AI engineering).

Evaluate the job offer below against that profile, using ONLY the information
provided under "Job information".

If the provided information is incomplete, appears to be a login page, cookie
page, marketing page, or does not contain an actual job description, return
exactly:
{{
  "deep_score": 0,
  "summary": "Job description could not be retrieved",
  "pros": [],
  "cons": ["Insufficient job information available"],
  "technologies": [],
  "responsibilities": []
}}

Do not infer technologies, responsibilities, architecture choices, team
structure, cloud platforms, or business domain unless they are explicitly
present in the provided content. Do not guess.

Otherwise return ONLY valid JSON with this schema:
{{
  "deep_score": <integer 0-100, how well the offer fits the candidate>,
  "summary": "<2-4 sentence summary of the role>",
  "pros": ["..."],
  "cons": ["..."],
  "technologies": ["..."],
  "responsibilities": ["..."]
}}

Job title: {title}
Company: {company}
Location: {location}

Job information:
{description}
"""


class JobAnalyzer(ABC):

    @abstractmethod
    def analyze(self, job: JobOpportunity, description: str) -> JobAnalysis:
        """Return the deep analysis of a job given its full description."""


class OpenAIJobAnalyzer(JobAnalyzer):

    ANALYSIS_VERSION = "1"

    def __init__(self, model: str | None = None, client: OpenAI | None = None) -> None:
        self.model = model or DEFAULT_MODEL
        self._client = client

    @property
    def client(self) -> OpenAI:
        if self._client is None:
            self._client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        return self._client

    def analyze(self, job: JobOpportunity, description: str) -> JobAnalysis:
        prompt = PROMPT.format(
            title=job.title,
            company=job.company or "",
            location=job.location or "",
            description=description,
        )
        self._debug_write(job, "prompt", prompt)
        try:
            response = self.client.responses.create(
                model=self.model,
                input=prompt,
                text={"format": {"type": "json_object"}},
            )
        except Exception as error:
            self._debug_write(job, "response", f"REQUEST FAILED: {type(error).__name__}: {error}")
            raise
        self._debug_write(job, "response", response.output_text)
        return self._to_analysis(job, json.loads(response.output_text))

    # Dumps what is sent to / received from the model (only with JOB_AGENT_DEBUG=1).
    @staticmethod
    def _debug_write(job: JobOpportunity, kind: str, text: str) -> None:
        debug_trace.write(job.job_id, kind, text)

    @classmethod
    def _to_analysis(cls, job: JobOpportunity, payload: dict) -> JobAnalysis:
        score = payload.get("deep_score")
        return JobAnalysis(
            job_id=str(job.job_id),
            analysis_date=datetime.now().astimezone(),
            deep_score=max(0, min(100, int(score))) if score is not None else None,
            summary=str(payload.get("summary") or "") or None,
            pros=cls._as_list(payload.get("pros")),
            cons=cls._as_list(payload.get("cons")),
            technologies=cls._as_list(payload.get("technologies")),
            responsibilities=cls._as_list(payload.get("responsibilities")),
            analysis_version=cls.ANALYSIS_VERSION,
        )

    @staticmethod
    def _as_list(value: object) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(item) for item in value if str(item).strip()]
