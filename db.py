"""Matematika Quiz Bot uchun SQLite ma'lumotlar bazasi qatlami.

Barcha so'rovlar faqat parametrli (`?` placeholder) tarzda bajariladi va
har bir ulanish kontekst menejeri orqali yopiladi.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Iterator

try:
    from .questions import Question
except ImportError:
    from questions import Question


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def calculate_level(xp: int) -> tuple[int, str]:
    """XP bo'yicha daraja va unvon qaytaradi."""
    if xp >= 1000:
        return 6, "🏆 Matematika ustasi"
    if xp >= 600:
        return 5, "🥇 Olimpiadachi"
    if xp >= 350:
        return 4, "🎓 Bilimdon"
    if xp >= 180:
        return 3, "🚀 Izlanuvchi"
    if xp >= 60:
        return 2, "📘 O'quvchi"
    return 1, "🌱 Boshlovchi"


class QuizDB:
    """Foydalanuvchilar, faol sessiyalar, urinishlar va reyting uchun SQLite baza."""

    def __init__(self, db_path: str | Path = "data/math_quiz_bot.db") -> None:
        self.db_path = Path(db_path)
        if str(self.db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT NOT NULL DEFAULT '',
                    full_name TEXT NOT NULL DEFAULT '',
                    selected_grade INTEGER CHECK (selected_grade IS NULL OR (selected_grade >= 1 AND selected_grade <= 11)),
                    xp INTEGER NOT NULL DEFAULT 0,
                    current_streak INTEGER NOT NULL DEFAULT 0,
                    best_streak INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS active_sessions (
                    user_id INTEGER PRIMARY KEY,
                    chat_id INTEGER NOT NULL,
                    grade INTEGER NOT NULL CHECK (grade >= 1 AND grade <= 11),
                    topic_name TEXT NOT NULL DEFAULT '',
                    questions_json TEXT NOT NULL,
                    current_index INTEGER NOT NULL DEFAULT 0,
                    correct_count INTEGER NOT NULL DEFAULT 0,
                    hint_used INTEGER NOT NULL DEFAULT 0,
                    answered_current INTEGER NOT NULL DEFAULT 0,
                    started_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS answers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    grade INTEGER NOT NULL CHECK (grade >= 1 AND grade <= 11),
                    topic TEXT NOT NULL,
                    is_correct INTEGER NOT NULL CHECK (is_correct IN (0, 1)),
                    used_hint INTEGER NOT NULL DEFAULT 0 CHECK (used_hint IN (0, 1)),
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                )
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_answers_user_grade
                ON answers(user_id, grade)
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS poll_questions (
                    poll_id TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    grade INTEGER NOT NULL,
                    topic TEXT NOT NULL,
                    correct_option_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )

    # -------------------------------------------------------------------------
    # Foydalanuvchilar
    # -------------------------------------------------------------------------

    def upsert_user(self, user_id: int, username: str, full_name: str) -> None:
        now = _utc_now()
        clean_username = (username or "").strip()[:64]
        clean_name = (full_name or "O'quvchi").strip()[:120]
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO users (user_id, username, full_name, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    username = excluded.username,
                    full_name = excluded.full_name,
                    updated_at = excluded.updated_at
                """,
                (user_id, clean_username, clean_name, now, now),
            )

    def get_user(self, user_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        return dict(row) if row is not None else None

    def set_selected_grade(self, user_id: int, grade: int) -> None:
        if not (1 <= grade <= 11):
            raise ValueError("Sinf 1 dan 11 gacha bo'lishi kerak")
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                "UPDATE users SET selected_grade = ?, updated_at = ? WHERE user_id = ?",
                (grade, now, user_id),
            )

    def get_selected_grade(self, user_id: int) -> int | None:
        user = self.get_user(user_id)
        if not user or user["selected_grade"] is None:
            return None
        return int(user["selected_grade"])

    # -------------------------------------------------------------------------
    # Faol quiz sessiyalari
    # -------------------------------------------------------------------------

    def create_session(
        self,
        user_id: int,
        chat_id: int,
        grade: int,
        questions: list[Question],
        topic_name: str = "",
    ) -> None:
        if not (1 <= grade <= 11):
            raise ValueError("Sinf 1 dan 11 gacha bo'lishi kerak")
        if not questions:
            raise ValueError("Sessiya uchun kamida 1 ta savol kerak")
        payload = json.dumps([q.to_dict() for q in questions], ensure_ascii=False)
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO active_sessions (
                    user_id, chat_id, grade, topic_name, questions_json,
                    current_index, correct_count, hint_used, answered_current, started_at
                )
                VALUES (?, ?, ?, ?, ?, 0, 0, 0, 0, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    chat_id = excluded.chat_id,
                    grade = excluded.grade,
                    topic_name = excluded.topic_name,
                    questions_json = excluded.questions_json,
                    current_index = 0,
                    correct_count = 0,
                    hint_used = 0,
                    answered_current = 0,
                    started_at = excluded.started_at
                """,
                (user_id, chat_id, grade, topic_name[:100], payload, now),
            )

    def get_session(self, user_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM active_sessions WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        if row is None:
            return None
        data = dict(row)
        raw_qs = json.loads(data["questions_json"])
        data["questions"] = [Question.from_dict(item) for item in raw_qs]
        data["hint_used"] = bool(data["hint_used"])
        data["answered_current"] = bool(data["answered_current"])
        return data

    def mark_hint_used(self, user_id: int) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE active_sessions SET hint_used = 1 WHERE user_id = ?",
                (user_id,),
            )

    def record_session_answer(
        self,
        user_id: int,
        grade: int,
        topic: str,
        is_correct: bool,
        used_hint: bool,
    ) -> int:
        """Javobni qayd etadi, XP va streak ni yangilaydi hamda olingan XP ni qaytaradi."""
        now = _utc_now()
        xp_gain = 0
        if is_correct:
            xp_gain = 6 if used_hint else 10
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO answers (user_id, grade, topic, is_correct, used_hint, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, grade, topic[:100], 1 if is_correct else 0, 1 if used_hint else 0, now),
            )
            user_row = conn.execute(
                "SELECT xp, current_streak, best_streak FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            if user_row is not None:
                if is_correct:
                    new_streak = int(user_row["current_streak"]) + 1
                    new_best = max(int(user_row["best_streak"]), new_streak)
                    if new_streak >= 3:
                        xp_gain += 2
                    new_xp = int(user_row["xp"]) + xp_gain
                else:
                    new_streak = 0
                    new_best = int(user_row["best_streak"])
                    new_xp = int(user_row["xp"])
                conn.execute(
                    """
                    UPDATE users
                    SET xp = ?, current_streak = ?, best_streak = ?, updated_at = ?
                    WHERE user_id = ?
                    """,
                    (new_xp, new_streak, new_best, now, user_id),
                )
            conn.execute(
                """
                UPDATE active_sessions
                SET answered_current = 1,
                    correct_count = correct_count + ?
                WHERE user_id = ?
                """,
                (1 if is_correct else 0, user_id),
            )
        return xp_gain

    def advance_session(self, user_id: int) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE active_sessions
                SET current_index = current_index + 1,
                    hint_used = 0,
                    answered_current = 0
                WHERE user_id = ?
                """,
                (user_id,),
            )

    def clear_session(self, user_id: int) -> None:
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM active_sessions WHERE user_id = ?",
                (user_id,),
            )

    # -------------------------------------------------------------------------
    # Telegram Quiz Poll kuzatuvi
    # -------------------------------------------------------------------------

    def save_poll_question(
        self,
        poll_id: str,
        user_id: int,
        grade: int,
        topic: str,
        correct_option_id: int,
    ) -> None:
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO poll_questions (
                    poll_id, user_id, grade, topic, correct_option_id, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (poll_id, user_id, grade, topic[:100], correct_option_id, now),
            )

    def get_poll_question(self, poll_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM poll_questions WHERE poll_id = ?",
                (poll_id,),
            ).fetchone()
        return dict(row) if row is not None else None

    def record_standalone_answer(
        self,
        user_id: int,
        grade: int,
        topic: str,
        is_correct: bool,
    ) -> int:
        """Poll quiz javobini sessiyaga tegmasdan yozib boradi."""
        now = _utc_now()
        xp_gain = 10 if is_correct else 0
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO answers (user_id, grade, topic, is_correct, used_hint, created_at)
                VALUES (?, ?, ?, ?, 0, ?)
                """,
                (user_id, grade, topic[:100], 1 if is_correct else 0, now),
            )
            user_row = conn.execute(
                "SELECT xp, current_streak, best_streak FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            if user_row is not None:
                if is_correct:
                    new_streak = int(user_row["current_streak"]) + 1
                    new_best = max(int(user_row["best_streak"]), new_streak)
                    if new_streak >= 3:
                        xp_gain += 2
                    new_xp = int(user_row["xp"]) + xp_gain
                else:
                    new_streak = 0
                    new_best = int(user_row["best_streak"])
                    new_xp = int(user_row["xp"])
                conn.execute(
                    """
                    UPDATE users
                    SET xp = ?, current_streak = ?, best_streak = ?, updated_at = ?
                    WHERE user_id = ?
                    """,
                    (new_xp, new_streak, new_best, now, user_id),
                )
        return xp_gain

    # -------------------------------------------------------------------------
    # Statistika va reyting
    # -------------------------------------------------------------------------

    def get_user_stats(self, user_id: int) -> dict[str, Any]:
        with self._connect() as conn:
            user = conn.execute(
                "SELECT * FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            if user is None:
                return {
                    "total": 0,
                    "correct": 0,
                    "accuracy": 0,
                    "xp": 0,
                    "level": 1,
                    "level_title": calculate_level(0)[1],
                    "current_streak": 0,
                    "best_streak": 0,
                    "selected_grade": None,
                    "by_grade": [],
                }

            totals = conn.execute(
                """
                SELECT COUNT(*) AS total, COALESCE(SUM(is_correct), 0) AS correct
                FROM answers
                WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()
            by_grade_rows = conn.execute(
                """
                SELECT grade,
                       COUNT(*) AS total,
                       COALESCE(SUM(is_correct), 0) AS correct
                FROM answers
                WHERE user_id = ?
                GROUP BY grade
                ORDER BY grade ASC
                """,
                (user_id,),
            ).fetchall()

        total = int(totals["total"]) if totals else 0
        correct = int(totals["correct"]) if totals else 0
        accuracy = round((correct / total) * 100) if total > 0 else 0
        xp = int(user["xp"])
        level, title = calculate_level(xp)
        by_grade = [
            {
                "grade": int(r["grade"]),
                "total": int(r["total"]),
                "correct": int(r["correct"]),
                "accuracy": round((int(r["correct"]) / int(r["total"])) * 100) if int(r["total"]) else 0,
            }
            for r in by_grade_rows
        ]
        return {
            "total": total,
            "correct": correct,
            "accuracy": accuracy,
            "xp": xp,
            "level": level,
            "level_title": title,
            "current_streak": int(user["current_streak"]),
            "best_streak": int(user["best_streak"]),
            "selected_grade": int(user["selected_grade"]) if user["selected_grade"] is not None else None,
            "by_grade": by_grade,
        }

    def get_leaderboard(self, grade: int | None = None, limit: int = 10) -> list[dict[str, Any]]:
        safe_limit = max(1, min(limit, 25))
        with self._connect() as conn:
            if grade is None:
                rows = conn.execute(
                    """
                    SELECT u.user_id, u.full_name, u.username, u.xp,
                           COUNT(a.id) AS total,
                           COALESCE(SUM(a.is_correct), 0) AS correct
                    FROM users u
                    LEFT JOIN answers a ON a.user_id = u.user_id
                    GROUP BY u.user_id
                    HAVING u.xp > 0 OR total > 0
                    ORDER BY u.xp DESC, correct DESC, u.user_id ASC
                    LIMIT ?
                    """,
                    (safe_limit,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT u.user_id, u.full_name, u.username, u.xp,
                           COUNT(a.id) AS total,
                           COALESCE(SUM(a.is_correct), 0) AS correct
                    FROM users u
                    JOIN answers a ON a.user_id = u.user_id AND a.grade = ?
                    GROUP BY u.user_id
                    ORDER BY correct DESC, (CAST(SUM(a.is_correct) AS REAL) / COUNT(a.id)) DESC, u.xp DESC
                    LIMIT ?
                    """,
                    (grade, safe_limit),
                ).fetchall()

        return [
            {
                "user_id": int(r["user_id"]),
                "full_name": str(r["full_name"]),
                "username": str(r["username"]),
                "xp": int(r["xp"]),
                "total": int(r["total"]),
                "correct": int(r["correct"]),
                "accuracy": round((int(r["correct"]) / int(r["total"])) * 100) if int(r["total"]) else 0,
            }
            for r in rows
        ]
