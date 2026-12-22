from pydantic import BaseModel


class HardConstraint(BaseModel):
    """A requirement that can rule an offer out whatever the technical fit is.

    ``evidence`` is a verbatim quote of the description (verified by the pipeline).
    ``penalty`` is this constraint's share of the Constraint Risk, kept apart from the AI fit.
    """

    category: str
    label: str
    requirement: str = ""
    evidence: str
    region: str = ""
    value: int | None = None  # e.g. the travel percentage
    # "blocking" (may make the job impossible) | "serious" (costs the candidate) | "verify" (to check)
    severity: str = "verify"
    penalty: int = 0
    warning: str = ""
