from dataclasses import dataclass, field
from enum import Enum


class Feedback(str, Enum):
    INTERESTING = "INTERESTING"
    NOT_INTERESTING = "NOT_INTERESTING"


class Reason(str, Enum):
    # Negative reasons (NOT_INTERESTING)
    HANDS_ON = "HANDS_ON"
    CONSULTING = "CONSULTING"
    LOCATION = "LOCATION"
    ONSITE = "ONSITE"
    TOO_JUNIOR = "TOO_JUNIOR"
    SALARY = "SALARY"
    CLOSED = "CLOSED"  # not about taste: the posting no longer accepts applications
    # Positive reasons (INTERESTING)
    LEVEL = "LEVEL"
    REMOTE = "REMOTE"
    # Valid for both
    COMPANY = "COMPANY"
    STACK = "STACK"


REASONS_BY_FEEDBACK: dict[Feedback, tuple[Reason, ...]] = {
    Feedback.NOT_INTERESTING: (
        Reason.HANDS_ON,
        Reason.CONSULTING,
        Reason.COMPANY,
        Reason.LOCATION,
        Reason.ONSITE,
        Reason.TOO_JUNIOR,
        Reason.SALARY,
        Reason.STACK,
        Reason.CLOSED,
    ),
    Feedback.INTERESTING: (
        Reason.LEVEL,
        Reason.COMPANY,
        Reason.REMOTE,
        Reason.STACK,
    ),
}

REASON_LABELS: dict[Reason, dict[Feedback, str]] = {
    Reason.HANDS_ON: {Feedback.NOT_INTERESTING: "Too hands-on"},
    Reason.CONSULTING: {Feedback.NOT_INTERESTING: "Consultancy / body-shop"},
    Reason.LOCATION: {Feedback.NOT_INTERESTING: "Location / not remote"},
    Reason.ONSITE: {Feedback.NOT_INTERESTING: "On-site / hybrid required"},
    Reason.TOO_JUNIOR: {Feedback.NOT_INTERESTING: "Too junior"},
    Reason.SALARY: {Feedback.NOT_INTERESTING: "Salary"},
    Reason.CLOSED: {Feedback.NOT_INTERESTING: "No longer accepting applications"},
    Reason.LEVEL: {Feedback.INTERESTING: "Right level"},
    Reason.REMOTE: {Feedback.INTERESTING: "Remote"},
    Reason.COMPANY: {
        Feedback.NOT_INTERESTING: "Company",
        Feedback.INTERESTING: "Company",
    },
    Reason.STACK: {
        Feedback.NOT_INTERESTING: "Tech stack",
        Feedback.INTERESTING: "Tech stack I like",
    },
}


def reason_label(reason: Reason, feedback: Feedback) -> str:
    return REASON_LABELS[reason].get(feedback, reason.value)


def valid_reasons(feedback: Feedback, reasons: list[Reason]) -> list[Reason]:
    """Drops duplicates and tags that do not apply to this kind of feedback."""
    allowed = REASONS_BY_FEEDBACK[feedback]
    return [reason for reason in allowed if reason in set(reasons)]


@dataclass(frozen=True)
class FeedbackEntry:
    feedback: Feedback
    reasons: tuple[Reason, ...] = field(default_factory=tuple)
