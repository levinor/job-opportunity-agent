import re
from collections import Counter
from dataclasses import dataclass, field

from models.job_feedback import Feedback, FeedbackEntry, Reason, reason_label
from models.job_opportunity import ContentType, JobOpportunity
from models.stored_evaluation import StoredEvaluation
from repositories.evaluation_repository import EvaluationRepository
from repositories.feedback_repository import FeedbackRepository
from repositories.job_repository import JobRepository

from services.location_feasibility import assess_location
from services.location_utils import HYBRID, ONSITE, REMOTE
from services.score_blend import blend_without_location

NEUTRAL_PREFERENCE = 50
# Laplace-style smoothing: a single decision never yields a full-strength signal.
SMOOTHING = 2

KIND_WEIGHTS = {
    "family": 3.0,
    "company": 1.5,
    "flag": 1.5,
    "remote": 1.0,
    "token": 1.0,
    "location": 0.5,
}

# Feature kinds a decision counts for when the user gave reasons. Without
# reasons, a decision counts for every feature of the job.
REASON_KINDS: dict[Reason, frozenset[str]] = {
    Reason.HANDS_ON: frozenset({"family"}),
    Reason.LEVEL: frozenset({"family"}),
    Reason.CONSULTING: frozenset({"company", "flag"}),
    Reason.COMPANY: frozenset({"company"}),
    Reason.LOCATION: frozenset({"location", "remote"}),
    Reason.REMOTE: frozenset({"remote"}),
    Reason.ONSITE: frozenset({"remote"}),
    Reason.TOO_JUNIOR: frozenset({"family"}),
    # Salary and closed postings say nothing about title/company/stack taste.
    Reason.SALARY: frozenset(),
    Reason.CLOSED: frozenset(),
    Reason.STACK: frozenset({"token"}),
}

REMOTE_MARKERS = ("remote", "remoto", "teletrabajo", "anywhere", "home office", "work from home")
EUROPE_MARKERS = ("europe", "europa", "emea", "uk", "united kingdom", "spain", "españa", "germany", "netherlands")
CONSULTING_MARKERS = (
    "consultant", "consultor", "consulting", "consultoría", "consultoria",
    "outsourcing", "staffing", "staff augmentation", "body shop", "bodyshop",
)
STOPWORDS = frozenset(
    "and the for with con para del los las una de en of to at in a an or sr jr "
    "remote remoto hybrid hibrido híbrido m f d".split()
)

# Seniority/role words shared by most titles: the role family already captures them, so as
# separate tokens they only echo the family (or the volume of rejections) and teach nothing.
GENERIC_TOKENS = frozenset(
    {"engineer", "engineers", "developer", "developers", "principal", "senior", "lead", "staff"}
)
# Work modes the resolved classification can teach; an unknown mode is never guessed.
LEARNABLE_MODES = (REMOTE, HYBRID, ONSITE)

PRINCIPAL_ENGINEER = "Principal Engineer"
PRINCIPAL_ARCHITECT = "Principal Architect"
STAFF_ENGINEER = "Staff Engineer"
ARCHITECT = "Architect"
TECH_LEAD = "Tech Lead"
ENGINEERING_MANAGEMENT = "Engineering Management"
CONSULTANT = "Consultant"
SENIOR_DEVELOPER = "Senior Developer"
DEVELOPER = "Developer"
OTHER = "Other"

# Families that match the target profile / the roles to avoid.
TARGET_FAMILIES = (PRINCIPAL_ENGINEER, PRINCIPAL_ARCHITECT, STAFF_ENGINEER, ARCHITECT)
HANDS_ON_FAMILIES = (SENIOR_DEVELOPER, DEVELOPER)

_TOKEN_RE = re.compile(r"[a-z0-9#+][a-z0-9#+.]*")
_LOCATION_SPLIT_RE = re.compile(r"[,/|·()\-–]+")


_NON_TECH_RE = re.compile(
    r"\b(marketing|sales|account|accountant|payroll|recruit\w*|procurement|finance|legal|"
    r"product manager|product marketing|customer success|ventas|comercial)\b"
)


def role_family(title: str | None) -> str:
    text = (title or "").lower()
    if _NON_TECH_RE.search(text):
        return OTHER
    if "principal" in text and "architect" in text:
        return PRINCIPAL_ARCHITECT
    if "principal" in text:
        return PRINCIPAL_ENGINEER
    if "staff" in text:
        return STAFF_ENGINEER
    if "architect" in text or "arquitect" in text:
        return ARCHITECT
    if re.search(r"\b(head of|director|vp|cto|manager|responsable)\b", text):
        return ENGINEERING_MANAGEMENT
    if re.search(r"\b(tech lead|team lead|technical lead|lead)\b", text):
        return TECH_LEAD
    if any(marker in text for marker in ("consultant", "consultor")):
        return CONSULTANT
    if re.search(r"\b(developer|engineer|programmer|desarrollador|ingeniero)\b", text) or ".net" in text:
        if re.search(r"\b(senior|sr|ssr)\b", text):
            return SENIOR_DEVELOPER
        return DEVELOPER
    return OTHER


def resolve_work_mode(job: JobOpportunity, evaluation: StoredEvaluation | None = None) -> str:
    """Work mode as classified by assess_location (listing + the job's own description)."""
    description = (
        evaluation.description
        if evaluation is not None
        else job.email_content if job.content_type == ContentType.JOB_DESCRIPTION else None
    )
    ai = evaluation.job_analysis.get("location_eligibility") if evaluation is not None else None
    return assess_location(job.location, job.title, description, ai).work_mode


def _in_europe(job: JobOpportunity) -> bool:
    text = f"{job.location or ''}".lower()
    return any(re.search(rf"\b{re.escape(marker)}\b", text) for marker in EUROPE_MARKERS)


def _title_tokens(title: str | None) -> set[str]:
    tokens = {token.rstrip(".") for token in _TOKEN_RE.findall((title or "").lower())}
    return {token for token in tokens if len(token) >= 3 and token not in STOPWORDS}


def _learned_tokens(title: str | None) -> set[str]:
    return _title_tokens(title) - GENERIC_TOKENS


def _location_parts(location: str | None) -> set[str]:
    parts = {part.strip().lower() for part in _LOCATION_SPLIT_RE.split(location or "")}
    return {part for part in parts if part and part not in REMOTE_MARKERS}


def _company(job: JobOpportunity) -> str | None:
    company = (job.company or "").strip().lower()
    return company or None


def _has_consulting_signal(job: JobOpportunity) -> bool:
    text = f"{job.title or ''} {job.company or ''}".lower()
    return any(marker in text for marker in CONSULTING_MARKERS)


def job_features(job: JobOpportunity, work_mode: str | None = None) -> set[tuple[str, str]]:
    """``work_mode`` is the one resolved by assess_location; it is never recomputed here."""
    features: set[tuple[str, str]] = {("family", role_family(job.title))}
    if work_mode in LEARNABLE_MODES:
        features.add(("remote", work_mode))
    features.update(("token", token) for token in _learned_tokens(job.title))
    features.update(("location", part) for part in _location_parts(job.location))
    company = _company(job)
    if company:
        features.add(("company", company))
    if _has_consulting_signal(job):
        features.add(("flag", "consulting"))
    return features


def counted_features(
    job: JobOpportunity,
    reasons: tuple[Reason, ...] = (),
    work_mode: str | None = None,
) -> set[tuple[str, str]]:
    """Features a decision on this job teaches the model about."""
    features = job_features(job, work_mode)
    if not reasons:
        return features
    kinds = frozenset().union(*(REASON_KINDS[reason] for reason in reasons))
    return {feature for feature in features if feature[0] in kinds}


@dataclass
class PreferenceProfile:
    liked: Counter = field(default_factory=Counter)
    rejected: Counter = field(default_factory=Counter)
    liked_jobs: list[JobOpportunity] = field(default_factory=list)
    rejected_jobs: list[JobOpportunity] = field(default_factory=list)
    liked_reasons: Counter = field(default_factory=Counter)
    rejected_reasons: Counter = field(default_factory=Counter)
    # Reasons given when rejecting jobs of each company.
    company_rejection_reasons: dict[str, Counter] = field(default_factory=dict)
    # Work mode of every job as resolved by assess_location, by job id.
    work_modes: dict[str, str] = field(default_factory=dict)

    def mode_of(self, job: JobOpportunity) -> str | None:
        return self.work_modes.get(str(job.job_id))

    @property
    def interesting_count(self) -> int:
        return len(self.liked_jobs)

    @property
    def rejected_count(self) -> int:
        return len(self.rejected_jobs)

    @property
    def total_decisions(self) -> int:
        return self.interesting_count + self.rejected_count

    @property
    def accepted_pct(self) -> float:
        return 100 * self.interesting_count / self.total_decisions if self.total_decisions else 0.0

    @property
    def rejected_pct(self) -> float:
        return 100 * self.rejected_count / self.total_decisions if self.total_decisions else 0.0

    @property
    def remote_ratio(self) -> float:
        """Share of interesting jobs that are remote."""
        if not self.liked_jobs:
            return 0.0
        return sum(1 for job in self.liked_jobs if self.mode_of(job) == REMOTE) / len(self.liked_jobs)

    def _top(self, counter: Counter, kind: str, limit: int) -> list[tuple[str, int]]:
        items = [(key[1], count) for key, count in counter.items() if key[0] == kind]
        items.sort(key=lambda item: (-item[1], item[0]))
        return items[:limit]

    def top_liked(self, kind: str, limit: int = 10) -> list[tuple[str, int]]:
        return self._top(self.liked, kind, limit)

    def top_rejected(self, kind: str, limit: int = 10) -> list[tuple[str, int]]:
        return self._top(self.rejected, kind, limit)

    def top_titles(self, jobs: list[JobOpportunity], limit: int = 10) -> list[tuple[str, int]]:
        counts = Counter((job.title or "").strip() for job in jobs if (job.title or "").strip())
        return sorted(counts.items(), key=lambda item: (-item[1], item[0].casefold()))[:limit]

    def family_distribution(self) -> list[tuple[str, int, int]]:
        """(family, interesting, rejected) over all decisions, most decisions first."""
        liked = Counter(role_family(job.title) for job in self.liked_jobs)
        rejected = Counter(role_family(job.title) for job in self.rejected_jobs)
        rows = [
            (family, liked[family], rejected[family])
            for family in {*liked, *rejected}
        ]
        rows.sort(key=lambda row: (-(row[1] + row[2]), row[0]))
        return rows

    def learned_families(self) -> list[tuple[str, int, int]]:
        """(family, liked, rejected) as learned: decisions whose reasons excluded
        the role family are not counted."""
        families = {key[1] for key in [*self.liked, *self.rejected] if key[0] == "family"}
        return [
            (family, self.liked[("family", family)], self.rejected[("family", family)])
            for family in sorted(families)
        ]

    def top_reasons(self, rejected: bool, limit: int = 10) -> list[tuple[Reason, int]]:
        counter = self.rejected_reasons if rejected else self.liked_reasons
        return sorted(counter.items(), key=lambda item: (-item[1], item[0].value))[:limit]


@dataclass
class JobInsight:
    preference_score: int | None
    final_score: int
    reasons: list[str]
    cautions: list[str]
    feedback: Feedback | None = None
    feedback_reasons: tuple[Reason, ...] = ()


class PreferenceLearningService:
    """Heuristic (no AI) preference model learned from INTERESTING / NOT_INTERESTING."""

    def __init__(
        self,
        job_repository: JobRepository,
        feedback_repository: FeedbackRepository,
        evaluation_repository: EvaluationRepository | None = None,
    ) -> None:
        self.job_repository = job_repository
        self.feedback_repository = feedback_repository
        self.evaluation_repository = evaluation_repository

    def build_profile(self) -> PreferenceProfile:
        entries = self.feedback_repository.get_all_entries()
        profile = PreferenceProfile()
        if not entries:
            return profile
        jobs = self.job_repository.get_all_jobs()
        evaluations = self.evaluation_repository.get_all() if self.evaluation_repository else {}
        profile.work_modes = {
            str(job.job_id): resolve_work_mode(job, evaluations.get(str(job.job_id))) for job in jobs
        }
        for job in jobs:
            entry = entries.get(str(job.job_id))
            if entry is None:
                continue
            features = counted_features(job, entry.reasons, profile.mode_of(job))
            company = _company(job)
            if entry.feedback == Feedback.INTERESTING:
                profile.liked.update(features)
                profile.liked_jobs.append(job)
                profile.liked_reasons.update(entry.reasons)
            else:
                profile.rejected.update(features)
                profile.rejected_jobs.append(job)
                profile.rejected_reasons.update(entry.reasons)
                if company and entry.reasons:
                    profile.company_rejection_reasons.setdefault(company, Counter()).update(
                        entry.reasons
                    )
        return profile

    def insights_for(
        self,
        jobs: list[JobOpportunity],
        profile: PreferenceProfile | None = None,
    ) -> dict[str, JobInsight]:
        profile = profile or self.build_profile()
        entries = self.feedback_repository.get_all_entries()
        return {
            str(job.job_id): self.insight(job, profile, entries.get(str(job.job_id)))
            for job in jobs
        }

    def insight(
        self,
        job: JobOpportunity,
        profile: PreferenceProfile,
        entry: FeedbackEntry | None = None,
    ) -> JobInsight:
        original = job.score if job.score is not None else 0
        preference = self.preference_score(job, profile, entry)
        # Geography is added later by the ranking, which knows the description.
        final = blend_without_location(original, None, preference)
        reasons, cautions = self.explain(job, profile, entry)
        return JobInsight(
            preference,
            final,
            reasons,
            cautions,
            entry.feedback if entry else None,
            entry.reasons if entry else (),
        )

    def preference_score(
        self,
        job: JobOpportunity,
        profile: PreferenceProfile,
        entry: FeedbackEntry | None = None,
    ) -> int | None:
        """0-100, 50 = neutral. None until at least one decision exists.

        A job's own decision is left out of its score so decisions do not
        reinforce themselves.
        """
        if profile.total_decisions == 0:
            return None

        own = self._own_features(job, entry, profile)
        signals: dict[str, list[float]] = {}
        for feature in job_features(job, profile.mode_of(job)):
            liked = profile.liked[feature]
            rejected = profile.rejected[feature]
            if feature in own:
                if entry.feedback == Feedback.INTERESTING:
                    liked -= 1
                else:
                    rejected -= 1
            if liked + rejected <= 0:
                continue
            signals.setdefault(feature[0], []).append(
                (liked - rejected) / (liked + rejected + SMOOTHING)
            )

        if not signals:
            return NEUTRAL_PREFERENCE
        weight_total = sum(KIND_WEIGHTS[kind] for kind in signals)
        mean_signal = sum(
            KIND_WEIGHTS[kind] * (sum(values) / len(values))
            for kind, values in signals.items()
        ) / weight_total
        return max(0, min(100, round(NEUTRAL_PREFERENCE + 50 * mean_signal)))

    @staticmethod
    def _own_features(
        job: JobOpportunity,
        entry: FeedbackEntry | None,
        profile: PreferenceProfile,
    ) -> set[tuple[str, str]]:
        """Features this job's own decision added to the profile."""
        if entry is None:
            return set()
        return counted_features(job, entry.reasons, profile.mode_of(job))

    def explain(
        self,
        job: JobOpportunity,
        profile: PreferenceProfile,
        entry: FeedbackEntry | None = None,
    ) -> tuple[list[str], list[str]]:
        reasons: list[str] = []
        cautions: list[str] = []
        title = (job.title or "").lower()
        family = role_family(job.title)

        if family in (PRINCIPAL_ENGINEER, PRINCIPAL_ARCHITECT):
            reasons.append("Principal-level position")
        elif family == STAFF_ENGINEER:
            reasons.append("Staff-level position")
        if family in (PRINCIPAL_ARCHITECT, ARCHITECT) or "architecture" in title:
            reasons.append("Architecture-oriented title")
        if family == TECH_LEAD:
            reasons.append("Technical leadership role")
        if profile.mode_of(job) == REMOTE:
            reasons.append("Remote-friendly")
        if _in_europe(job):
            reasons.append("Europe-based location")

        own = self._own_features(job, entry, profile)
        liked_same, rejected_same = self._counts(profile, ("family", family), own, entry)
        if liked_same:
            reasons.append(f"Similar to {liked_same} previously liked job(s) ({family})")
        company = _company(job)
        liked_company, rejected_company = (
            self._counts(profile, ("company", company), own, entry) if company else (0, 0)
        )
        if liked_company:
            reasons.append(f"Company of {liked_company} previously liked job(s)")

        if family in HANDS_ON_FAMILIES:
            cautions.append("Primarily hands-on role")
        if _has_consulting_signal(job):
            cautions.append("Consultancy / staff-augmentation signal")
        if rejected_same:
            cautions.append(f"Similar to {rejected_same} previously rejected job(s) ({family})")
        if rejected_company:
            note = f"Company of {rejected_company} previously rejected job(s)"
            given = profile.company_rejection_reasons.get(company or "")
            if given:
                top = ", ".join(
                    reason_label(reason, Feedback.NOT_INTERESTING).lower()
                    for reason, _count in given.most_common(2)
                )
                note += f" (mainly: {top})"
            cautions.append(note)
        if family == OTHER:
            cautions.append("Role family not aligned with the target profile")
        return reasons, cautions

    @staticmethod
    def _counts(
        profile: PreferenceProfile,
        feature: tuple[str, str],
        own: set[tuple[str, str]],
        entry: FeedbackEntry | None,
    ) -> tuple[int, int]:
        """Liked / rejected counts for a feature, excluding the job's own decision."""
        liked = profile.liked[feature]
        rejected = profile.rejected[feature]
        if feature in own and entry is not None:
            if entry.feedback == Feedback.INTERESTING:
                liked -= 1
            else:
                rejected -= 1
        return max(0, liked), max(0, rejected)
