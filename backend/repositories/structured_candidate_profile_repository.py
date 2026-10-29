import json
from datetime import datetime

from models.evaluation_pipeline import StructuredCandidateProfile
from repositories import database


class StructuredCandidateProfileRepository:
    """Single-row cache (id = 1) of the normalised candidate profile and the input hash it came from."""

    def __init__(self, db_path: str = database.DEFAULT_DB_FILE) -> None:
        self.db_path = db_path

    def get(self) -> tuple[str, StructuredCandidateProfile] | None:
        with database.reader(self.db_path) as connection:
            row = connection.execute(
                "SELECT source_hash, data FROM structured_candidate_profile WHERE id = 1"
            ).fetchone()
        if row is None:
            return None
        return row["source_hash"], StructuredCandidateProfile.model_validate(json.loads(row["data"]))

    def save(self, source_hash: str, profile: StructuredCandidateProfile) -> None:
        with database.transaction(self.db_path) as connection:
            connection.execute(
                "INSERT INTO structured_candidate_profile (id, source_hash, data, updated_at) "
                "VALUES (1, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET source_hash = excluded.source_hash, "
                "data = excluded.data, updated_at = excluded.updated_at",
                (source_hash, profile.model_dump_json(), datetime.now().astimezone().isoformat()),
            )
