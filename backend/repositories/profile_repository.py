import json
from datetime import datetime

from models.candidate_profile import DEFAULT_PROFILE, CandidateProfile
from repositories import database


class ProfileRepository:
    """Single-row store (id = 1) for the candidate profile."""

    def __init__(self, db_path: str = database.DEFAULT_DB_FILE) -> None:
        self.db_path = db_path

    def get(self) -> CandidateProfile:
        with database.reader(self.db_path) as connection:
            row = connection.execute(
                "SELECT data FROM candidate_profile WHERE id = 1"
            ).fetchone()
        if row is None:
            return DEFAULT_PROFILE.model_copy(deep=True)
        return CandidateProfile.model_validate(json.loads(row["data"]))

    def save(self, profile: CandidateProfile) -> CandidateProfile:
        with database.transaction(self.db_path) as connection:
            connection.execute(
                "INSERT INTO candidate_profile (id, data, updated_at) VALUES (1, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET data = excluded.data, "
                "updated_at = excluded.updated_at",
                (profile.model_dump_json(), datetime.now().astimezone().isoformat()),
            )
        return profile
