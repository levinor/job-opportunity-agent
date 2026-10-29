"""Caches the normalised candidate profile so it is generated consistently.

Why it exists: an LLM normalising the same profile twice can differ slightly, which would make
two evaluations of similar offers inconsistent. The structured profile is therefore generated once
per distinct profile (hash of the stable profile text + the stage prompt) and reused until the
user edits the profile. Feedback and learned preferences are NOT part of the hash: they travel as
``EvaluationSignals`` straight to the coach.
"""
import hashlib

from agents.candidate_profile_agent import CandidateProfileAgent
from agents.candidate_rendering import render_profile
from models.candidate_context import CandidateContext
from models.evaluation_pipeline import StructuredCandidateProfile
from prompts.loader import load_prompt
from repositories.structured_candidate_profile_repository import StructuredCandidateProfileRepository


class StructuredCandidateProfileService:
    def __init__(
        self, agent: CandidateProfileAgent, repository: StructuredCandidateProfileRepository
    ) -> None:
        self.agent = agent
        self.repository = repository

    def get_or_build(self, context: CandidateContext) -> StructuredCandidateProfile:
        text = render_profile(context)
        digest = hashlib.sha256((load_prompt("candidate_profile_system") + "\n" + text).encode()).hexdigest()
        cached = self.repository.get()
        if cached and cached[0] == digest:
            return cached[1]
        profile = self.agent.build(text)
        self.repository.save(digest, profile)
        return profile
