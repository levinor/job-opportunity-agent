import json
from datetime import datetime

from models.learning_profile import LearningProfile
from repositories import database


class LearningProfileRepository:
    """Single-row store (id = 1) for the inferred learning profile."""

    def __init__(self, db_path: str = database.DEFAULT_DB_FILE) -> None:
        self.db_path = db_path

    def get(self) -> LearningProfile:
        with database.reader(self.db_path) as connection:
            row = connection.execute("SELECT data FROM learning_profile WHERE id = 1").fetchone()
        return LearningProfile.model_validate(json.loads(row["data"])) if row else LearningProfile()

    def save(self, profile: LearningProfile) -> LearningProfile:
        profile = profile.model_copy(update={"updated_at": datetime.now().astimezone().isoformat()})
        with database.transaction(self.db_path) as connection:
            connection.execute(
                "INSERT INTO learning_profile (id, data, updated_at) VALUES (1, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET data = excluded.data, updated_at = excluded.updated_at",
                (profile.model_dump_json(), profile.updated_at),
            )
        return profile
