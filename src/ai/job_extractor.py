from abc import ABC, abstractmethod

from models.email_model import Email
from models.job_opportunity import JobOpportunity


class JobExtractor(ABC):

    @abstractmethod
    def extract_jobs(
        self,
        email: Email
    ) -> list[JobOpportunity]:
        pass