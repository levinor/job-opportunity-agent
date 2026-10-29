from datetime import datetime

from repositories import database


class ProcessedEmailRepository:
    """Gmail message ids whose jobs were already extracted and stored."""

    def __init__(self, db_path: str = database.DEFAULT_DB_FILE) -> None:
        self.db_path = db_path

    def get_all_ids(self) -> set[str]:
        with database.reader(self.db_path) as connection:
            rows = connection.execute("SELECT message_id FROM processed_emails")
            return {row["message_id"] for row in rows}

    def exists(self, message_id: str) -> bool:
        with database.reader(self.db_path) as connection:
            return connection.execute(
                "SELECT 1 FROM processed_emails WHERE message_id = ?",
                (message_id,),
            ).fetchone() is not None

    def mark_processed(self, message_id: str) -> None:
        # Joins the caller's transaction when there is one.
        with database.transaction(self.db_path) as connection:
            connection.execute(
                "INSERT OR IGNORE INTO processed_emails (message_id, processed_at) "
                "VALUES (?, ?)",
                (message_id, datetime.now().astimezone().isoformat()),
            )
