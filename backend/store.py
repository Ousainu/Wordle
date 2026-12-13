"""SQLite persistence for games and guesses.

SQLite fits this app: zero setup, ships with Python, survives server restarts
and hot reloads, and its transactions keep two simultaneous guesses on the same
game from both being accepted.
"""

from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import uuid

from game import GameStatus, LetterState

SCHEMA = """
CREATE TABLE IF NOT EXISTS games (
    id           TEXT PRIMARY KEY,
    word_length  INTEGER NOT NULL,
    max_guesses  INTEGER NOT NULL,
    answer       TEXT    NOT NULL,
    status       TEXT    NOT NULL,
    created_at   TEXT    NOT NULL,
    updated_at   TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS guesses (
    game_id     TEXT    NOT NULL REFERENCES games(id) ON DELETE CASCADE,
    position    INTEGER NOT NULL,
    word        TEXT    NOT NULL,
    feedback    TEXT    NOT NULL,  -- JSON list of LetterState values
    created_at  TEXT    NOT NULL,
    PRIMARY KEY (game_id, position)
);
CREATE INDEX IF NOT EXISTS idx_games_updated ON games(updated_at DESC);
"""


@dataclass
class GuessRecord:
    word: str
    feedback: list[LetterState]


@dataclass
class GameRecord:
    id: str
    word_length: int
    max_guesses: int
    answer: str
    status: GameStatus
    created_at: str
    updated_at: str
    guesses: list[GuessRecord] = field(default_factory=list)
    guess_count: int = 0


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class GameStore:
    def __init__(self, db_path: str | os.PathLike):
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def transaction(self):
        """A write transaction that takes the lock up front (BEGIN IMMEDIATE)."""
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
                conn.execute("COMMIT")
            except BaseException:
                conn.execute("ROLLBACK")
                raise

    def create_game(self, word_length: int, max_guesses: int, answer: str) -> GameRecord:
        now = _now()
        game = GameRecord(
            id=uuid.uuid4().hex,
            word_length=word_length,
            max_guesses=max_guesses,
            answer=answer,
            status=GameStatus.IN_PROGRESS,
            created_at=now,
            updated_at=now,
        )
        with self.transaction() as conn:
            conn.execute(
                "INSERT INTO games (id, word_length, max_guesses, answer, status, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (game.id, word_length, max_guesses, answer, game.status.value, now, now),
            )
        return game

    def get_game(self, game_id: str, conn: sqlite3.Connection | None = None) -> GameRecord | None:
        if conn is None:
            with self._connect() as conn:
                return self.get_game(game_id, conn)
        row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
        if row is None:
            return None
        guesses = [
            GuessRecord(word=g["word"], feedback=[LetterState(s) for s in json.loads(g["feedback"])])
            for g in conn.execute(
                "SELECT word, feedback FROM guesses WHERE game_id = ? ORDER BY position", (game_id,)
            )
        ]
        return GameRecord(
            id=row["id"],
            word_length=row["word_length"],
            max_guesses=row["max_guesses"],
            answer=row["answer"],
            status=GameStatus(row["status"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            guesses=guesses,
            guess_count=len(guesses),
        )

    def list_games(self, limit: int = 50) -> list[GameRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT g.*, (SELECT COUNT(*) FROM guesses WHERE game_id = g.id) AS guess_count"
                " FROM games g ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            GameRecord(
                id=row["id"],
                word_length=row["word_length"],
                max_guesses=row["max_guesses"],
                answer=row["answer"],
                status=GameStatus(row["status"]),
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                guess_count=row["guess_count"],  # summaries skip loading guesses
            )
            for row in rows
        ]

    def add_guess(
        self,
        conn: sqlite3.Connection,
        game: GameRecord,
        word: str,
        feedback: list[LetterState],
        status: GameStatus,
    ) -> None:
        now = _now()
        conn.execute(
            "INSERT INTO guesses (game_id, position, word, feedback, created_at) VALUES (?, ?, ?, ?, ?)",
            (game.id, game.guess_count, word, json.dumps([s.value for s in feedback]), now),
        )
        conn.execute(
            "UPDATE games SET status = ?, updated_at = ? WHERE id = ?",
            (status.value, now, game.id),
        )

    def delete_game(self, game_id: str) -> bool:
        with self.transaction() as conn:
            return conn.execute("DELETE FROM games WHERE id = ?", (game_id,)).rowcount > 0
