from abc import ABC, abstractmethod

from models.job_analysis import JobAnalysis
from models.job_opportunity import JobOpportunity


class JobAnalyzer(ABC):

    @abstractmethod
    def analyze(self, job: JobOpportunity) -> JobAnalysis:
        """Return the deep analysis for a SELECTED job."""


class OpenAIJobAnalyzer(JobAnalyzer):
    """Placeholder for the future OpenAI deep analysis; makes no API calls."""

    ANALYSIS_VERSION = "1"

    def analyze(self, job: JobOpportunity) -> JobAnalysis:
        raise NotImplementedError("OpenAI deep analysis is not implemented yet.")
