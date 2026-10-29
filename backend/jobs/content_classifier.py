import re

from models.job_opportunity import ContentType

# Signs of a newsletter / alert / recommendation email.
LIST_MARKERS = (
    "empleos similares", "similar jobs", "ver todos los empleos",
    "view all jobs", "see all jobs", "buscar otros empleos relacionados",
    "tu alerta de empleo", "alerta de empleo", "job alert", "nuevas vacantes",
    "está contratando personal", "newsletter",
)

# Signs of a real job description.
DESCRIPTION_MARKERS = (
    "responsibilities", "responsabilidades", "requirements", "requisitos",
    "about the role", "about the job", "sobre el puesto", "qualifications",
    "what you'll do", "what you’ll do", "what you will do", "job description",
    "descripción del puesto", "funciones",
)

SEPARATOR_LINE = re.compile(r"^\s*[-_=*]{5,}\s*$", re.MULTILINE)
# "I've found 17 new jobs", "5 nuevos empleos"
JOB_COUNT_PHRASE = re.compile(r"\b\d+\s+(?:new\s+jobs|nuevos?\s+empleos|nuevas?\s+vacantes)", re.IGNORECASE)
MIN_SEPARATORS = 3
LONG_DESCRIPTION_CHARS = 1500


def classify_email_content(text: str | None, job_count: int = 1) -> ContentType:
    """Tell a listing/newsletter email from one holding a real job description.

    job_count is the number of offers found in the same email.
    """
    lowered = (text or "").lower()
    description_hits = sum(marker in lowered for marker in DESCRIPTION_MARKERS)

    # A single offer with several description sections is a real description.
    if job_count <= 1 and description_hits >= 2:
        return ContentType.JOB_DESCRIPTION

    is_list = (
        job_count >= 2
        or any(marker in lowered for marker in LIST_MARKERS)
        or JOB_COUNT_PHRASE.search(text or "") is not None
        or len(SEPARATOR_LINE.findall(text or "")) >= MIN_SEPARATORS
    )
    if is_list:
        return ContentType.JOB_LIST

    if description_hits >= 1 and len(lowered) >= LONG_DESCRIPTION_CHARS:
        return ContentType.JOB_DESCRIPTION
    return ContentType.UNKNOWN
