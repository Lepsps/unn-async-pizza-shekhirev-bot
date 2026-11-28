import sqlite3
from pathlib import Path

from bot.storage import OrderDraft


class SQLiteStorage:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(path)
        with self._connection:
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS order_drafts (
                    user_id INTEGER PRIMARY KEY,
                    pizza TEXT,
                    size TEXT
                )
                """
            )

    def close(self) -> None:
        self._connection.close()

    def get(self, user_id: int) -> OrderDraft | None:
        row = self._connection.execute(
            "SELECT pizza, size FROM order_drafts WHERE user_id = ?", (user_id,)
        ).fetchone()
        return OrderDraft(*row) if row is not None else None

    def save(self, user_id: int, draft: OrderDraft) -> None:
        with self._connection:
            self._connection.execute(
                """
                INSERT INTO order_drafts (user_id, pizza, size) VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    pizza = excluded.pizza,
                    size = excluded.size
                """,
                (user_id, draft.pizza, draft.size),
            )

    def remove(self, user_id: int) -> None:
        with self._connection:
            self._connection.execute(
                "DELETE FROM order_drafts WHERE user_id = ?", (user_id,)
            )
