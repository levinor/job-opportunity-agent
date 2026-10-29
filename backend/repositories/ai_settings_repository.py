import json
from datetime import datetime

from models.ai_settings import AISettings
from repositories import database


class AISettingsRepository:
    """Single-row store (id = 1) for the AI configuration."""

    def __init__(self, db_path: str = database.DEFAULT_DB_FILE) -> None:
        self.db_path = db_path

    def get(self) -> AISettings:
        with database.reader(self.db_path) as connection:
            row = connection.execute("SELECT data FROM ai_settings WHERE id = 1").fetchone()
        return AISettings() if row is None else AISettings.model_validate(json.loads(row["data"]))

    def save(self, settings: AISettings) -> AISettings:
        with database.transaction(self.db_path) as connection:
            connection.execute(
                "INSERT INTO ai_settings (id, data, updated_at) VALUES (1, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET data = excluded.data, "
                "updated_at = excluded.updated_at",
                (settings.model_dump_json(), datetime.now().astimezone().isoformat()),
            )
        return settings
