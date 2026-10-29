from fastapi import APIRouter, Depends, HTTPException, UploadFile

from agents.cv_profile_extractor import (
    CvExtractionError,
    CvProfileExtractorAgent,
    CvProfileSuggestion,
)
from agents.llm_client import ai_configured, build_llm_client
from dependencies import (
    get_candidate_context_service,
    get_learning_profile_service,
    get_profile_history_service,
    get_profile_repository,
)
from models.candidate_context import CandidateContext
from models.candidate_profile import PRIORITIES, CandidateProfile
from models.learning_profile import LearningProfileStatus
from repositories.profile_repository import ProfileRepository
from services.candidate_context_service import CandidateContextService
from services.cv_extractor import MAX_CV_BYTES, CvError, extract_cv_text
from services.learning_profile_service import LearningProfileService
from services.profile_completeness import Completeness, compute_completeness
from services.profile_history_service import EvaluationHistory, ProfileHistoryService

router = APIRouter(prefix="/api", tags=["profile"])


@router.get("/profile", response_model=CandidateProfile)
def get_profile(repository: ProfileRepository = Depends(get_profile_repository)) -> CandidateProfile:
    return repository.get()


@router.get("/profile/priorities")
def get_priorities() -> dict[str, str]:
    """Career priority keys and their labels (so the UI never hardcodes them)."""
    return PRIORITIES


@router.put("/profile", response_model=CandidateProfile)
def put_profile(
    profile: CandidateProfile,
    repository: ProfileRepository = Depends(get_profile_repository),
) -> CandidateProfile:
    # Text and lists are cleaned by the model itself. The CV is managed only by
    # the CV endpoints, so a profile save never overwrites it.
    return repository.save(profile.model_copy(update={"cv_text": repository.get().cv_text}))


@router.get("/profile/completeness", response_model=Completeness)
def get_completeness(repository: ProfileRepository = Depends(get_profile_repository)) -> Completeness:
    return compute_completeness(repository.get())


@router.get("/profile/learning", response_model=LearningProfileStatus)
def get_learning(service: LearningProfileService = Depends(get_learning_profile_service)):
    return service.status()


@router.post("/profile/learning/refresh", response_model=LearningProfileStatus)
def refresh_learning(service: LearningProfileService = Depends(get_learning_profile_service)):
    service.refresh()
    return service.status()


@router.get("/profile/history", response_model=EvaluationHistory)
def get_history(service: ProfileHistoryService = Depends(get_profile_history_service)):
    return service.history()


@router.get("/profile/context", response_model=CandidateContext)
def get_context(service: CandidateContextService = Depends(get_candidate_context_service)):
    """The exact context object future AI agents receive (useful to inspect/debug)."""
    return service.build_candidate_context()


@router.post("/profile/cv", response_model=CandidateProfile)
async def upload_cv(
    file: UploadFile,
    repository: ProfileRepository = Depends(get_profile_repository),
) -> CandidateProfile:
    data = await file.read(MAX_CV_BYTES + 1)
    try:
        text = extract_cv_text(file.filename or "", data)
    except CvError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    return repository.save(repository.get().model_copy(update={"cv_text": text}))


@router.post("/profile/cv/extract", response_model=CvProfileSuggestion)
def extract_from_cv(repository: ProfileRepository = Depends(get_profile_repository)):
    """Proposes Current position + Professional story from the stored CV (does not save)."""
    if not ai_configured():
        raise HTTPException(
            status_code=503,
            detail="The AI provider is not configured. Check Settings → AI and the API key in .env.",
        )
    try:
        return CvProfileExtractorAgent(build_llm_client()).extract(repository.get().cv_text)
    except CvExtractionError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    except Exception as error:  # provider/network failures: report, never crash the API
        raise HTTPException(
            status_code=502, detail=f"The AI request failed ({type(error).__name__}): {error}"
        ) from None


@router.delete("/profile/cv", response_model=CandidateProfile)
def delete_cv(repository: ProfileRepository = Depends(get_profile_repository)) -> CandidateProfile:
    return repository.save(repository.get().model_copy(update={"cv_text": ""}))
