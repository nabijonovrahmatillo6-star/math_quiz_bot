"""Matematika Quiz Bot — 1–11 sinflar uchun Telegram o'quv boti.

Tashqi kutubxonalarsiz, faqat Python 3 standart kutubxonasi yordamida ishlaydi
(`urllib.request`, `sqlite3`, `json`, `html`, `random`).

Imkoniyatlari:
- Har bir sinf (1–11) uchun alohida dastur, mavzular va dinamik testlar.
- Har bir savolda 4 ta takrorlanmas variant (A, B, C, D), maslahat (💡) va
  qadam-baqadam o'zbekcha tushuntirish.
- Telegram native Quiz Poll rejimi (`/poll`) — guruhlarda ham ishlaydi.
- SQLite baza: foydalanuvchilar, sinf tanlovi, faol sessiya, XP/daraja,
  ketma-ket to'g'ri javoblar (streak), sinflar kesimida statistika va reyting.

Ishga tushirish:
    1. .env fayl yarating: BOT_TOKEN=sizning_tokeningiz
    2. python bot.py
"""

from __future__ import annotations

import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
from pathlib import Path
import random
import sys
import threading
import time
from typing import Any
from urllib import error as urlerror
from urllib import request as urlrequest

try:
    from .db import QuizDB
    from .questions import (
        GRADE_INFO,
        Question,
        generate_question,
        generate_quiz,
        get_grade_topics,
    )
except ImportError:
    from db import QuizDB
    from questions import (
        GRADE_INFO,
        Question,
        generate_question,
        generate_quiz,
        get_grade_topics,
    )


# =============================================================================
# SOZLAMALAR VA MATNLAR
# =============================================================================

DEFAULT_DB_PATH = Path("data") / "math_quiz_bot.db"
LETTERS = ("A", "B", "C", "D")

BTN_GRADES = "🎓 Sinf tanlash"
BTN_QUICK_QUIZ = "⚡️ Tez quiz"
BTN_TOPICS = "🧩 Mavzular"
BTN_POLL = "🎯 Poll quiz"
BTN_STATS = "📊 Natijalarim"
BTN_LEADERBOARD = "🏆 Reyting"
BTN_HELP = "📖 Yordam"

BOT_COMMANDS: list[dict[str, str]] = [
    {"command": "start", "description": "Botni ishga tushirish va asosiy menyu"},
    {"command": "sinf", "description": "Sinfni tanlash (1–11 sinflar)"},
    {"command": "quiz", "description": "Tanlangan sinf bo'yicha quiz boshlash"},
    {"command": "mavzular", "description": "Sinf mavzulari bo'yicha alohida test"},
    {"command": "poll", "description": "Telegram Quiz Poll (viktorina) yuborish"},
    {"command": "natija", "description": "Shaxsiy statistika, XP va daraja"},
    {"command": "reyting", "description": "Eng faol o'quvchilar reytingi"},
    {"command": "bekor", "description": "Faol testni bekor qilish"},
    {"command": "yordam", "description": "Qo'llanma va buyruqlar ro'yxati"},
]


def esc(value: object) -> str:
    """HTML formatlash uchun xavfsiz qochirish."""
    return html.escape(str(value), quote=False)


def _progress_bar(current: int, total: int, width: int = 5) -> str:
    if total <= 0:
        return "⬜" * width
    filled = round((current / total) * width)
    filled = max(0, min(width, filled))
    return "🟩" * filled + "⬜" * (width - filled)


def _grade_label(grade: int | None) -> str:
    if grade is None:
        return "tanlanmagan"
    return GRADE_INFO[grade][0]


def _score_feedback(correct: int, total: int) -> str:
    pct = round((correct / total) * 100) if total else 0
    if pct == 100:
        return "🥇 <b>Mukammal natija!</b> Barcha savollarga bexato javob berdingiz!"
    if pct >= 80:
        return "🌟 <b>A'lo natija!</b> Mavzularni juda yaxshi o'zlashtirgansiz."
    if pct >= 60:
        return "👍 <b>Yaxshi harakat!</b> Yana biroz mashq qilsangiz, a'lo bo'ladi."
    if pct >= 40:
        return "📘 <b>Boshlanishi yomon emas.</b> Tushuntirishlarga e'tibor berib qayta urinib ko'ring."
    return "💪 <b>Taslim bo'lmang!</b> Maslahat (💡) va tushuntirishlardan foydalanib mashq qiling."


# =============================================================================
# .ENV YUKLOVCHI (tashqi kutubxonasiz)
# =============================================================================

def load_dotenv_file(env_path: Path | None = None) -> None:
    """Oddiy `.env` faylidan muhit o'zgaruvchilarini yuklaydi."""
    candidates = [env_path] if env_path else [
        Path.cwd() / ".env",
        Path(__file__).resolve().parent / ".env",
        Path(__file__).resolve().parent.parent / ".env",
    ]
    for path in candidates:
        if path is None or not path.is_file():
            continue
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
        break


# =============================================================================
# TELEGRAM BOT API MIJOZI (urllib.request)
# =============================================================================

class TelegramAPI:
    """Telegram Bot API bilan tashqi kutubxonasiz aloqa qiladi."""

    def __init__(self, token: str) -> None:
        self._base_url = f"https://api.telegram.org/bot{token}/"

    def call(self, method: str, payload: dict[str, Any] | None = None, timeout: int = 35) -> Any:
        url = self._base_url + method
        data = json.dumps(payload or {}).encode("utf-8")
        req = urlrequest.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlrequest.urlopen(req, timeout=timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urlerror.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Telegram API HTTP xato ({method}, {exc.code}): {detail}") from exc
        except urlerror.URLError as exc:
            raise RuntimeError(f"Telegram API ulanish xatosi ({method}): {exc.reason}") from exc

        if not body.get("ok"):
            raise RuntimeError(f"Telegram API xato ({method}): {body.get('description', body)}")
        return body.get("result")

    def set_my_commands(self, commands: list[dict[str, str]]) -> None:
        self.call("setMyCommands", {"commands": commands})

    def get_updates(self, offset: int | None = None, timeout: int = 25) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {
            "timeout": timeout,
            "allowed_updates": ["message", "callback_query", "poll_answer"],
        }
        if offset is not None:
            payload["offset"] = offset
        return self.call("getUpdates", payload, timeout=timeout + 10)

    def send_message(
        self,
        chat_id: int,
        text: str,
        reply_markup: dict[str, Any] | None = None,
        parse_mode: str = "HTML",
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": parse_mode,
        }
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        return self.call("sendMessage", payload)

    def edit_message_text(
        self,
        chat_id: int,
        message_id: int,
        text: str,
        reply_markup: dict[str, Any] | None = None,
        parse_mode: str = "HTML",
    ) -> Any:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": parse_mode,
        }
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        try:
            return self.call("editMessageText", payload)
        except RuntimeError as exc:
            if "message is not modified" in str(exc).lower():
                return None
            raise

    def answer_callback_query(
        self,
        callback_query_id: str,
        text: str = "",
        show_alert: bool = False,
    ) -> Any:
        payload: dict[str, Any] = {"callback_query_id": callback_query_id}
        if text:
            payload["text"] = text
        if show_alert:
            payload["show_alert"] = True
        return self.call("answerCallbackQuery", payload)

    def send_poll(
        self,
        chat_id: int,
        question: str,
        options: list[str],
        correct_option_id: int,
        explanation: str = "",
        is_anonymous: bool = False,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "question": question[:300],
            "options": [opt[:100] for opt in options],
            "type": "quiz",
            "correct_option_id": correct_option_id,
            "is_anonymous": is_anonymous,
        }
        if explanation:
            payload["explanation"] = explanation[:200]
        return self.call("sendPoll", payload)


# =============================================================================
# KLAVIATURA YASOVCHILAR
# =============================================================================

def main_reply_keyboard() -> dict[str, Any]:
    return {
        "keyboard": [
            [{"text": BTN_GRADES}, {"text": BTN_QUICK_QUIZ}],
            [{"text": BTN_TOPICS}, {"text": BTN_POLL}],
            [{"text": BTN_STATS}, {"text": BTN_LEADERBOARD}],
            [{"text": BTN_HELP}],
        ],
        "resize_keyboard": True,
        "is_persistent": True,
    }


def grades_inline_keyboard(selected_grade: int | None = None) -> dict[str, Any]:
    rows: list[list[dict[str, str]]] = []
    current_row: list[dict[str, str]] = []
    for grade in range(1, 12):
        prefix = "✅ " if selected_grade == grade else ""
        current_row.append(
            {"text": f"{prefix}{grade}-sinf", "callback_data": f"grade:{grade}"}
        )
        if len(current_row) == 3:
            rows.append(current_row)
            current_row = []
    if current_row:
        rows.append(current_row)
    return {"inline_keyboard": rows}


def grade_menu_inline_keyboard(grade: int) -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [
                {"text": "⚡️ 5 ta savol", "callback_data": f"start:{grade}:5"},
                {"text": "📝 10 ta savol", "callback_data": f"start:{grade}:10"},
                {"text": "🔥 15 ta savol", "callback_data": f"start:{grade}:15"},
            ],
            [
                {"text": "🧩 Mavzu bo'yicha", "callback_data": f"topics:{grade}"},
                {"text": "🎯 Telegram Poll", "callback_data": f"poll:{grade}"},
            ],
            [
                {"text": "🏆 Sinf reytingi", "callback_data": f"lb:{grade}"},
                {"text": "⬅️ Sinfni o'zgartirish", "callback_data": "grades"},
            ],
        ]
    }


def topics_inline_keyboard(grade: int) -> dict[str, Any]:
    topics = get_grade_topics(grade)
    rows: list[list[dict[str, str]]] = []
    for idx, name in enumerate(topics):
        rows.append(
            [{"text": f"📌 {name}", "callback_data": f"topic:{grade}:{idx}:5"}]
        )
    rows.append([{"text": "⬅️ Orqaga", "callback_data": f"grade:{grade}"}])
    return {"inline_keyboard": rows}


def question_inline_keyboard(q_index: int) -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [
                {"text": "A", "callback_data": f"ans:{q_index}:0"},
                {"text": "B", "callback_data": f"ans:{q_index}:1"},
            ],
            [
                {"text": "C", "callback_data": f"ans:{q_index}:2"},
                {"text": "D", "callback_data": f"ans:{q_index}:3"},
            ],
            [
                {"text": "💡 Maslahat", "callback_data": f"hint:{q_index}"},
                {"text": "❌ Bekor qilish", "callback_data": "cancel"},
            ],
        ]
    }


def after_answer_inline_keyboard(q_index: int, total: int) -> dict[str, Any]:
    if q_index + 1 < total:
        next_btn = {"text": "➡️ Keyingi savol", "callback_data": f"next:{q_index + 1}"}
    else:
        next_btn = {"text": "🏁 Natijani ko'rish", "callback_data": "finish"}
    return {
        "inline_keyboard": [
            [next_btn],
            [{"text": "❌ Bekor qilish", "callback_data": "cancel"}],
        ]
    }


def finish_inline_keyboard(grade: int, total: int) -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [
                {"text": f"🔁 Yana ({total} ta)", "callback_data": f"start:{grade}:{total}"},
                {"text": "🧩 Mavzular", "callback_data": f"topics:{grade}"},
            ],
            [
                {"text": "🎓 Boshqa sinf", "callback_data": "grades"},
                {"text": "📊 Natijalarim", "callback_data": "stats"},
            ],
        ]
    }


def leaderboard_inline_keyboard(selected_grade: int | None) -> dict[str, Any]:
    row = [{"text": "🌍 Umumiy", "callback_data": "lb:all"}]
    if selected_grade is not None:
        row.append({"text": f"🎓 {selected_grade}-sinf", "callback_data": f"lb:{selected_grade}"})
    return {"inline_keyboard": [row]}


# =============================================================================
# BOT MANTIG'I (API'dan ajratilgan — offline testlash oson)
# =============================================================================

class MathQuizBotApp:
    """1–11 sinflar Matematika Quiz botining barcha mantiqlari."""

    def __init__(
        self,
        api: Any,
        db: QuizDB,
        rng: random.Random | None = None,
    ) -> None:
        self.api = api
        self.db = db
        self.rng = rng or random.Random()

    def handle_update(self, update: dict[str, Any]) -> None:
        if "callback_query" in update:
            self.handle_callback(update["callback_query"])
        elif "poll_answer" in update:
            self.handle_poll_answer(update["poll_answer"])
        elif "message" in update:
            self.handle_message(update["message"])

    def _register_user(self, user: dict[str, Any]) -> tuple[int, str, str]:
        user_id = int(user["id"])
        username = str(user.get("username") or "")
        first = str(user.get("first_name") or "").strip()
        last = str(user.get("last_name") or "").strip()
        full_name = f"{first} {last}".strip() or "O'quvchi"
        self.db.upsert_user(user_id, username, full_name)
        return user_id, username, full_name

    # -------------------------------------------------------------------------
    # XABARLAR VA BUYRUQLAR
    # -------------------------------------------------------------------------

    def handle_message(self, message: dict[str, Any]) -> None:
        user = message.get("from")
        chat = message.get("chat")
        if not user or not chat:
            return
        user_id, _, full_name = self._register_user(user)
        chat_id = int(chat["id"])
        text = str(message.get("text") or "").strip()
        if not text:
            return

        # Buyruq nomini ajratish (/quiz@MyBot 5 -> /quiz)
        parts = text.split()
        raw_cmd = parts[0].split("@")[0].lower() if parts[0].startswith("/") else ""

        if raw_cmd == "/start":
            self._send_welcome(chat_id, user_id, full_name)
            return
        if raw_cmd in ("/help", "/yordam") or text == BTN_HELP:
            self._send_help(chat_id)
            return
        if raw_cmd in ("/sinf", "/grades") or text == BTN_GRADES:
            self._send_grade_selector(chat_id, user_id)
            return
        if raw_cmd == "/quiz" or text == BTN_QUICK_QUIZ:
            grade_arg = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None
            if grade_arg is not None and 1 <= grade_arg <= 11:
                self.db.set_selected_grade(user_id, grade_arg)
                self._start_quiz(chat_id, user_id, grade_arg, count=5)
                return
            grade = self.db.get_selected_grade(user_id)
            if grade is None:
                self._send_grade_selector(chat_id, user_id, prompt="Avval sinfingizni tanlang 👇")
                return
            self._start_quiz(chat_id, user_id, grade, count=5)
            return
        if raw_cmd in ("/mavzular", "/topics") or text == BTN_TOPICS:
            grade = self.db.get_selected_grade(user_id)
            if grade is None:
                self._send_grade_selector(chat_id, user_id, prompt="Mavzularni ko'rish uchun avval sinfingizni tanlang 👇")
                return
            self._send_topics_menu(chat_id, grade)
            return
        if raw_cmd == "/poll" or text == BTN_POLL:
            grade_arg = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None
            grade = grade_arg if (grade_arg and 1 <= grade_arg <= 11) else self.db.get_selected_grade(user_id)
            if grade is None:
                self._send_grade_selector(chat_id, user_id, prompt="Poll quiz uchun avval sinfingizni tanlang 👇")
                return
            if grade_arg and 1 <= grade_arg <= 11:
                self.db.set_selected_grade(user_id, grade_arg)
            self._send_poll_quiz(chat_id, user_id, grade)
            return
        if raw_cmd in ("/natija", "/stats") or text == BTN_STATS:
            self._send_stats(chat_id, user_id)
            return
        if raw_cmd in ("/reyting", "/top") or text == BTN_LEADERBOARD:
            grade = self.db.get_selected_grade(user_id)
            self._send_leaderboard(chat_id, grade=None, user_grade=grade)
            return
        if raw_cmd in ("/bekor", "/cancel"):
            self._cancel_session(chat_id, user_id)
            return

        # Agar foydalanuvchi to'g'ridan-to'g'ri "7" yoki "7-sinf" deb yozsa
        cleaned = text.lower().replace("-sinf", "").replace("sinf", "").strip()
        if cleaned.isdigit():
            num = int(cleaned)
            if 1 <= num <= 11:
                self.db.set_selected_grade(user_id, num)
                self._send_grade_menu(chat_id, num)
                return

        self.api.send_message(
            chat_id,
            "Pastdagi tugmalardan foydalaning yoki sinf raqamini yozing (masalan: <code>7</code>).\n"
            "Yordam uchun /yordam buyrug'ini yuboring.",
            reply_markup=main_reply_keyboard(),
        )

    # -------------------------------------------------------------------------
    # CALLBACK QUERY HANDLER
    # -------------------------------------------------------------------------

    def handle_callback(self, callback: dict[str, Any]) -> None:
        callback_id = str(callback.get("id", ""))
        user = callback.get("from")
        message = callback.get("message")
        data = str(callback.get("data") or "")
        if not user or not message:
            self.api.answer_callback_query(callback_id)
            return

        user_id, _, _ = self._register_user(user)
        chat_id = int(message["chat"]["id"])
        message_id = int(message["message_id"])

        parts = data.split(":")
        action = parts[0]

        if action == "grades":
            self.api.answer_callback_query(callback_id)
            selected = self.db.get_selected_grade(user_id)
            self.api.edit_message_text(
                chat_id,
                message_id,
                "🎓 <b>Sinfingizni tanlang (1–11 sinflar):</b>\n"
                "Har bir sinfda o'z dasturiga mos alohida testlar va tushuntirishlar bor.",
                reply_markup=grades_inline_keyboard(selected),
            )
            return

        if action == "grade" and len(parts) == 2 and parts[1].isdigit():
            grade = int(parts[1])
            if not (1 <= grade <= 11):
                self.api.answer_callback_query(callback_id, "Noto'g'ri sinf!", show_alert=True)
                return
            self.db.set_selected_grade(user_id, grade)
            self.api.answer_callback_query(callback_id, f"{grade}-sinf tanlandi!")
            self._send_grade_menu(chat_id, grade, edit_message_id=message_id)
            return

        if action == "topics" and len(parts) == 2 and parts[1].isdigit():
            grade = int(parts[1])
            if not (1 <= grade <= 11):
                self.api.answer_callback_query(callback_id, "Noto'g'ri sinf!", show_alert=True)
                return
            self.api.answer_callback_query(callback_id)
            self._send_topics_menu(chat_id, grade, edit_message_id=message_id)
            return

        if action == "start" and len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
            grade, count = int(parts[1]), int(parts[2])
            if not (1 <= grade <= 11) or not (1 <= count <= 20):
                self.api.answer_callback_query(callback_id, "Noto'g'ri parametr!", show_alert=True)
                return
            self.db.set_selected_grade(user_id, grade)
            self.api.answer_callback_query(callback_id, f"{grade}-sinf, {count} ta savol boshlandi!")
            self._start_quiz(chat_id, user_id, grade, count=count, edit_message_id=message_id)
            return

        if action == "topic" and len(parts) == 4 and all(p.isdigit() for p in parts[1:]):
            grade, topic_idx, count = int(parts[1]), int(parts[2]), int(parts[3])
            topics = get_grade_topics(grade) if 1 <= grade <= 11 else []
            if not (0 <= topic_idx < len(topics)):
                self.api.answer_callback_query(callback_id, "Mavzu topilmadi!", show_alert=True)
                return
            self.db.set_selected_grade(user_id, grade)
            self.api.answer_callback_query(callback_id, f"Mavzu: {topics[topic_idx]}")
            self._start_quiz(
                chat_id,
                user_id,
                grade,
                count=count,
                topic_index=topic_idx,
                edit_message_id=message_id,
            )
            return

        if action == "poll" and len(parts) == 2 and parts[1].isdigit():
            grade = int(parts[1])
            if not (1 <= grade <= 11):
                self.api.answer_callback_query(callback_id, "Noto'g'ri sinf!", show_alert=True)
                return
            self.db.set_selected_grade(user_id, grade)
            self.api.answer_callback_query(callback_id, f"{grade}-sinf Quiz Poll yuborildi!")
            self._send_poll_quiz(chat_id, user_id, grade)
            return

        if action == "hint" and len(parts) == 2 and parts[1].isdigit():
            q_idx = int(parts[1])
            session = self.db.get_session(user_id)
            if not session or int(session["current_index"]) != q_idx:
                self.api.answer_callback_query(callback_id, "Bu savol eskirgan.", show_alert=True)
                return
            question: Question = session["questions"][q_idx]
            self.db.mark_hint_used(user_id)
            self.api.answer_callback_query(
                callback_id,
                f"💡 Maslahat:\n{question.hint}",
                show_alert=True,
            )
            return

        if action == "ans" and len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
            q_idx, chosen_idx = int(parts[1]), int(parts[2])
            self._handle_answer_callback(callback_id, chat_id, message_id, user_id, q_idx, chosen_idx)
            return

        if action == "next" and len(parts) == 2 and parts[1].isdigit():
            next_idx = int(parts[1])
            session = self.db.get_session(user_id)
            if not session:
                self.api.answer_callback_query(callback_id, "Faol test topilmadi.", show_alert=True)
                return
            if not session["answered_current"]:
                self.api.answer_callback_query(callback_id, "Avval joriy savolga javob bering.", show_alert=True)
                return
            if next_idx != int(session["current_index"]) + 1:
                self.api.answer_callback_query(callback_id, "Savol tartibi eskirgan.")
                return
            self.db.advance_session(user_id)
            self.api.answer_callback_query(callback_id)
            self._show_current_question(chat_id, user_id, edit_message_id=message_id)
            return

        if action == "finish":
            self.api.answer_callback_query(callback_id)
            self._finish_quiz(chat_id, user_id, edit_message_id=message_id)
            return

        if action == "cancel":
            self.db.clear_session(user_id)
            self.api.answer_callback_query(callback_id, "Test bekor qilindi.")
            self.api.edit_message_text(
                chat_id,
                message_id,
                "❌ Test bekor qilindi. Yangi test boshlash uchun <b>🎓 Sinf tanlash</b> yoki <b>⚡️ Tez quiz</b> tugmasini bosing.",
            )
            return

        if action == "stats":
            self.api.answer_callback_query(callback_id)
            self._send_stats(chat_id, user_id)
            return

        if action == "lb" and len(parts) == 2:
            self.api.answer_callback_query(callback_id)
            user_grade = self.db.get_selected_grade(user_id)
            lb_grade = None if parts[1] == "all" else (int(parts[1]) if parts[1].isdigit() else None)
            self._send_leaderboard(chat_id, grade=lb_grade, user_grade=user_grade, edit_message_id=message_id)
            return

        self.api.answer_callback_query(callback_id)

    # -------------------------------------------------------------------------
    # TELEGRAM QUIZ POLL JAVOBLARI
    # -------------------------------------------------------------------------

    def handle_poll_answer(self, poll_answer: dict[str, Any]) -> None:
        poll_id = str(poll_answer.get("poll_id") or "")
        user = poll_answer.get("user")
        option_ids = poll_answer.get("option_ids") or []
        if not poll_id or not user or not option_ids:
            return
        meta = self.db.get_poll_question(poll_id)
        if not meta:
            return
        user_id, _, _ = self._register_user(user)
        chosen = int(option_ids[0])
        is_correct = chosen == int(meta["correct_option_id"])
        self.db.record_standalone_answer(
            user_id=user_id,
            grade=int(meta["grade"]),
            topic=str(meta["topic"]),
            is_correct=is_correct,
        )

    # -------------------------------------------------------------------------
    # ICHKI KO'RINISHLAR VA OQIMLAR
    # -------------------------------------------------------------------------

    def _send_welcome(self, chat_id: int, user_id: int, full_name: str) -> None:
        selected = self.db.get_selected_grade(user_id)
        grade_line = (
            f"📌 Hozirgi tanlangan sinfingiz: <b>{_grade_label(selected)}</b>\n"
            if selected
            else "👇 Boshlash uchun sinfingizni tanlang (1–11 sinflar):\n"
        )
        text = (
            f"👋 Assalomu alaykum, <b>{esc(full_name)}</b>!\n\n"
            "🧮 <b>Matematika Quiz Bot</b>ga xush kelibsiz!\n"
            "Bu yerda 1-sinfdan 11-sinfgacha har bir sinf uchun alohida "
            "testlar, 💡 maslahatlar va 📖 qadam-baqadam tushuntirishlar bor.\n\n"
            f"{grade_line}"
        )
        self.api.send_message(chat_id, text, reply_markup=main_reply_keyboard())
        self.api.send_message(
            chat_id,
            "🎓 <b>Sinfni tanlang:</b>",
            reply_markup=grades_inline_keyboard(selected),
        )

    def _send_help(self, chat_id: int) -> None:
        text = (
            "📖 <b>Matematika Quiz Bot — Qo'llanma</b>\n\n"
            "<b>Asosiy buyruqlar:</b>\n"
            "/start — Boshlash va asosiy menyu\n"
            "/sinf — Sinfni tanlash (1–11)\n"
            "/quiz — Tanlangan sinf bo'yicha 5 ta savollik test\n"
            "/quiz 7 — To'g'ridan-to'g'ri 7-sinf testini boshlash\n"
            "/mavzular — Sinf mavzulari bo'yicha alohida test\n"
            "/poll — Telegram native Quiz Poll (viktorina)\n"
            "/natija — Shaxsiy statistika, XP va daraja\n"
            "/reyting — Eng yaxshi o'quvchilar reytingi\n"
            "/bekor — Joriy testni bekor qilish\n\n"
            "<b>Ball (XP) tizimi:</b>\n"
            "• To'g'ri javob: <b>+10 XP</b>\n"
            "• Maslahat (💡) bilan to'g'ri javob: <b>+6 XP</b>\n"
            "• Ketma-ket 3+ to'g'ri javob (streak): <b>+2 bonus XP</b>"
        )
        self.api.send_message(chat_id, text, reply_markup=main_reply_keyboard())

    def _send_grade_selector(
        self,
        chat_id: int,
        user_id: int,
        prompt: str = "🎓 <b>Qaysi sinf testlarini yechmoqchisiz?</b>",
    ) -> None:
        selected = self.db.get_selected_grade(user_id)
        self.api.send_message(
            chat_id,
            f"{prompt}\nHar bir sinfda alohida mavzular va cheksiz dinamik masalalar bor.",
            reply_markup=grades_inline_keyboard(selected),
        )

    def _send_grade_menu(
        self,
        chat_id: int,
        grade: int,
        edit_message_id: int | None = None,
    ) -> None:
        title, desc = GRADE_INFO[grade]
        topics = get_grade_topics(grade)
        topics_text = "\n".join(f"• {esc(t)}" for t in topics)
        text = (
            f"🎓 <b>{title} — Matematika</b>\n"
            f"<i>{esc(desc)}</i>\n\n"
            f"<b>Mavzular:</b>\n{topics_text}\n\n"
            "Test hajmini yoki rejimini tanlang 👇"
        )
        markup = grade_menu_inline_keyboard(grade)
        if edit_message_id is not None:
            self.api.edit_message_text(chat_id, edit_message_id, text, reply_markup=markup)
        else:
            self.api.send_message(chat_id, text, reply_markup=markup)

    def _send_topics_menu(
        self,
        chat_id: int,
        grade: int,
        edit_message_id: int | None = None,
    ) -> None:
        title, _ = GRADE_INFO[grade]
        text = (
            f"🧩 <b>{title} — Mavzu bo'yicha testlar</b>\n"
            "O'zingiz mashq qilmoqchi bo'lgan mavzuni tanlang (har biri 5 ta savol):"
        )
        markup = topics_inline_keyboard(grade)
        if edit_message_id is not None:
            self.api.edit_message_text(chat_id, edit_message_id, text, reply_markup=markup)
        else:
            self.api.send_message(chat_id, text, reply_markup=markup)

    def _start_quiz(
        self,
        chat_id: int,
        user_id: int,
        grade: int,
        count: int = 5,
        topic_index: int | None = None,
        edit_message_id: int | None = None,
    ) -> None:
        questions = generate_quiz(grade=grade, count=count, topic_index=topic_index, rng=self.rng)
        topic_name = ""
        if topic_index is not None:
            topic_name = get_grade_topics(grade)[topic_index]
        self.db.create_session(user_id, chat_id, grade, questions, topic_name=topic_name)
        self._show_current_question(chat_id, user_id, edit_message_id=edit_message_id)

    def _format_question_text(
        self,
        grade: int,
        question: Question,
        q_index: int,
        total: int,
        topic_filter: str = "",
    ) -> str:
        bar = _progress_bar(q_index, total)
        header = f"🎓 <b>{grade}-sinf</b>"
        if topic_filter:
            header += f" • <b>{esc(topic_filter)}</b>"
        else:
            header += f" • {esc(question.topic)}"
        opts_lines = "\n".join(
            f"<b>{LETTERS[i]})</b> {esc(opt)}"
            for i, opt in enumerate(question.options)
        )
        return (
            f"{header}\n"
            f"Savol <b>{q_index + 1}/{total}</b>  {bar}\n\n"
            f"❓ <b>{esc(question.text)}</b>\n\n"
            f"{opts_lines}"
        )

    def _show_current_question(
        self,
        chat_id: int,
        user_id: int,
        edit_message_id: int | None = None,
    ) -> None:
        session = self.db.get_session(user_id)
        if not session:
            return
        questions: list[Question] = session["questions"]
        q_idx = int(session["current_index"])
        total = len(questions)
        if q_idx >= total:
            self._finish_quiz(chat_id, user_id, edit_message_id=edit_message_id)
            return

        question = questions[q_idx]
        text = self._format_question_text(
            int(session["grade"]),
            question,
            q_idx,
            total,
            topic_filter=str(session["topic_name"]),
        )
        markup = question_inline_keyboard(q_idx)
        if edit_message_id is not None:
            self.api.edit_message_text(chat_id, edit_message_id, text, reply_markup=markup)
        else:
            self.api.send_message(chat_id, text, reply_markup=markup)

    def _handle_answer_callback(
        self,
        callback_id: str,
        chat_id: int,
        message_id: int,
        user_id: int,
        q_idx: int,
        chosen_idx: int,
    ) -> None:
        session = self.db.get_session(user_id)
        if not session:
            self.api.answer_callback_query(callback_id, "Faol test topilmadi. Yangi quiz boshlang.", show_alert=True)
            return
        if int(session["current_index"]) != q_idx or session["answered_current"]:
            self.api.answer_callback_query(callback_id, "Bu savolga allaqachon javob berilgan.")
            return
        if not (0 <= chosen_idx < 4):
            self.api.answer_callback_query(callback_id, "Noto'g'ri variant!", show_alert=True)
            return

        questions: list[Question] = session["questions"]
        question = questions[q_idx]
        total = len(questions)
        is_correct = chosen_idx == question.correct_index
        used_hint = bool(session["hint_used"])

        xp_gain = self.db.record_session_answer(
            user_id=user_id,
            grade=int(session["grade"]),
            topic=question.topic,
            is_correct=is_correct,
            used_hint=used_hint,
        )

        if is_correct:
            self.api.answer_callback_query(callback_id, f"✅ To'g'ri! +{xp_gain} XP")
            verdict = f"✅ <b>To'g'ri javob!</b>  (+{xp_gain} XP)"
        else:
            correct_letter = LETTERS[question.correct_index]
            correct_text = question.options[question.correct_index]
            self.api.answer_callback_query(
                callback_id,
                f"❌ Noto'g'ri. To'g'ri javob: {correct_letter}) {correct_text}",
            )
            verdict = (
                f"❌ <b>Noto'g'ri.</b> Siz tanladingiz: <b>{LETTERS[chosen_idx]})</b> "
                f"{esc(question.options[chosen_idx])}\n"
                f"To'g'ri javob: <b>{correct_letter}) {esc(correct_text)}</b>"
            )

        opts_lines = "\n".join(
            (
                f"✅ <b>{LETTERS[i]}) {esc(opt)}</b>"
                if i == question.correct_index
                else (
                    f"❌ <b>{LETTERS[i]})</b> {esc(opt)}"
                    if i == chosen_idx
                    else f"▫️ {LETTERS[i]}) {esc(opt)}"
                )
            )
            for i, opt in enumerate(question.options)
        )
        bar = _progress_bar(q_idx + 1, total)
        text = (
            f"🎓 <b>{session['grade']}-sinf</b> • {esc(question.topic)}\n"
            f"Savol <b>{q_idx + 1}/{total}</b>  {bar}\n\n"
            f"❓ <b>{esc(question.text)}</b>\n\n"
            f"{opts_lines}\n\n"
            f"{verdict}\n"
            f"📖 <b>Tushuntirish:</b> {esc(question.explanation)}"
        )
        self.api.edit_message_text(
            chat_id,
            message_id,
            text,
            reply_markup=after_answer_inline_keyboard(q_idx, total),
        )

    def _finish_quiz(
        self,
        chat_id: int,
        user_id: int,
        edit_message_id: int | None = None,
    ) -> None:
        session = self.db.get_session(user_id)
        if not session:
            self.api.send_message(
                chat_id,
                "Hozir faol test yo'q. Yangi test boshlash uchun /quiz buyrug'ini bosing.",
                reply_markup=main_reply_keyboard(),
            )
            return

        grade = int(session["grade"])
        total = len(session["questions"])
        correct = int(session["correct_count"])
        topic_name = str(session["topic_name"])
        pct = round((correct / total) * 100) if total else 0
        self.db.clear_session(user_id)

        stats = self.db.get_user_stats(user_id)
        scope = f"{grade}-sinf ({esc(topic_name)})" if topic_name else f"{grade}-sinf"
        text = (
            f"🏁 <b>Quiz yakunlandi — {scope}</b>\n\n"
            f"{_score_feedback(correct, total)}\n\n"
            f"🎯 Natija: <b>{correct} / {total}</b> ({pct}%)\n"
            f"⭐ Jami XP: <b>{stats['xp']}</b>  ({esc(stats['level_title'])})\n"
            f"🔥 Joriy seriya (streak): <b>{stats['current_streak']}</b>  "
            f"(Eng yaxshi: <b>{stats['best_streak']}</b>)"
        )
        markup = finish_inline_keyboard(grade, total)
        if edit_message_id is not None:
            self.api.edit_message_text(chat_id, edit_message_id, text, reply_markup=markup)
        else:
            self.api.send_message(chat_id, text, reply_markup=markup)

    def _send_poll_quiz(self, chat_id: int, user_id: int, grade: int) -> None:
        q = generate_question(grade, rng=self.rng)
        poll_question = f"[{grade}-sinf • {q.topic}] {q.text}"
        result = self.api.send_poll(
            chat_id=chat_id,
            question=poll_question,
            options=list(q.options),
            correct_option_id=q.correct_index,
            explanation=q.explanation,
            is_anonymous=False,
        )
        if isinstance(result, dict) and result.get("id"):
            self.db.save_poll_question(
                poll_id=str(result["id"]),
                user_id=user_id,
                grade=grade,
                topic=q.topic,
                correct_option_id=q.correct_index,
            )

    def _send_stats(self, chat_id: int, user_id: int) -> None:
        stats = self.db.get_user_stats(user_id)
        grade_text = _grade_label(stats["selected_grade"])
        lines = [
            "📊 <b>Shaxsiy natijalaringiz</b>",
            "",
            f"🎓 Tanlangan sinf: <b>{grade_text}</b>",
            f"🏅 Daraja: <b>{esc(stats['level_title'])}</b> (Lv. {stats['level']})",
            f"⭐ XP: <b>{stats['xp']}</b>",
            f"✅ To'g'ri javoblar: <b>{stats['correct']} / {stats['total']}</b> ({stats['accuracy']}%)",
            f"🔥 Seriya (streak): <b>{stats['current_streak']}</b> (Rekord: <b>{stats['best_streak']}</b>)",
        ]
        if stats["by_grade"]:
            lines.append("\n<b>Sinflar kesimida:</b>")
            for row in stats["by_grade"]:
                lines.append(
                    f"• <b>{row['grade']}-sinf:</b> {row['correct']}/{row['total']} ({row['accuracy']}%)"
                )
        else:
            lines.append("\nHali birorta ham savol yechmagansiz. /quiz bilan boshlang!")

        self.api.send_message(chat_id, "\n".join(lines), reply_markup=main_reply_keyboard())

    def _send_leaderboard(
        self,
        chat_id: int,
        grade: int | None,
        user_grade: int | None,
        edit_message_id: int | None = None,
    ) -> None:
        rows = self.db.get_leaderboard(grade=grade, limit=10)
        title = f"🏆 <b>{grade}-sinf reytingi</b>" if grade else "🏆 <b>Umumiy reyting (Top-10)</b>"
        if not rows:
            text = f"{title}\n\nHali bu ro'yxatda o'quvchilar yo'q. Birinchi bo'ling! 🚀"
        else:
            medals = ("🥇", "🥈", "🥉")
            lines = [title, ""]
            for i, row in enumerate(rows):
                rank = medals[i] if i < 3 else f"{i + 1}."
                lines.append(
                    f"{rank} <b>{esc(row['full_name'])}</b> — "
                    f"<b>{row['xp']} XP</b> ({row['correct']}/{row['total']}, {row['accuracy']}%)"
                )
            text = "\n".join(lines)
        markup = leaderboard_inline_keyboard(user_grade)
        if edit_message_id is not None:
            self.api.edit_message_text(chat_id, edit_message_id, text, reply_markup=markup)
        else:
            self.api.send_message(chat_id, text, reply_markup=markup)

    def _cancel_session(self, chat_id: int, user_id: int) -> None:
        session = self.db.get_session(user_id)
        if not session:
            self.api.send_message(
                chat_id,
                "Hozir bekor qilinadigan faol test yo'q.",
                reply_markup=main_reply_keyboard(),
            )
            return
        self.db.clear_session(user_id)
        self.api.send_message(
            chat_id,
            "❌ Faol test bekor qilindi. Yangi test uchun <b>⚡️ Tez quiz</b> ni bosing.",
            reply_markup=main_reply_keyboard(),
        )


# =============================================================================
# ISHGA TUSHIRISH (MAHALLIY FONDA VA 24/7 BULUTDA)
# =============================================================================

DEFAULT_PID_PATH = Path("data") / "bot.pid"
DEFAULT_LOG_PATH = Path("data") / "bot.log"


def _setup_logging(log_path: Path) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    handlers: list[logging.Handler] = [
        logging.FileHandler(str(log_path), encoding="utf-8"),
    ]
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler(sys.stderr))
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=handlers,
        force=True,
    )


def _start_health_server(port: int) -> None:
    """Bulut hostinglari (Render/Koyeb/Railway) uchun ixtiyoriy HTTP tekshiruv serveri."""

    class HealthHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            body = json.dumps({"status": "ok", "service": "math-quiz-bot"}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

    server = ThreadingHTTPServer(("0.0.0.0", port), HealthHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    logging.info("Health server ishga tushdi: 0.0.0.0:%d", port)


def _write_pid(pid_path: Path) -> None:
    pid_path.parent.mkdir(parents=True, exist_ok=True)
    pid_path.write_text(str(os.getpid()), encoding="utf-8")


def _remove_pid(pid_path: Path) -> None:
    try:
        if pid_path.is_file() and pid_path.read_text(encoding="utf-8").strip() == str(os.getpid()):
            pid_path.unlink(missing_ok=True)
    except OSError:
        pass


def run_polling() -> None:
    base_dir = Path(__file__).resolve().parent
    load_dotenv_file()

    log_path = Path(os.getenv("MATH_QUIZ_LOG_PATH", str(base_dir / DEFAULT_LOG_PATH)))
    pid_path = Path(os.getenv("MATH_QUIZ_PID_PATH", str(base_dir / DEFAULT_PID_PATH)))
    _setup_logging(log_path)

    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        msg = (
            "XATO: BOT_TOKEN topilmadi!\n"
            "1. Telegram'da @BotFather orqali bot yarating va token oling.\n"
            "2. .env faylini ochib yozing: BOT_TOKEN=sizning_tokeningiz\n"
            "   (namuna uchun .env.example fayliga qarang)\n"
            "3. So'ng qayta ishga tushiring: python bot.py"
        )
        logging.error(msg)
        if sys.stderr is not None:
            print(msg, file=sys.stderr)
        raise SystemExit(1)

    db_path = os.getenv("MATH_QUIZ_DB_PATH", str(base_dir / DEFAULT_DB_PATH))
    port_raw = os.getenv("PORT", "").strip()
    if port_raw.isdigit():
        _start_health_server(int(port_raw))

    api = TelegramAPI(token)
    db = QuizDB(db_path)
    app = MathQuizBotApp(api=api, db=db)

    _write_pid(pid_path)
    try:
        me = api.call("getMe")
        api.set_my_commands(BOT_COMMANDS)
        logging.info("Matematika Quiz Bot ishga tushdi: @%s (PID=%d)", me.get("username"), os.getpid())

        offset: int | None = None
        while True:
            try:
                updates = api.get_updates(offset=offset, timeout=25)
                for upd in updates:
                    offset = int(upd["update_id"]) + 1
                    try:
                        app.handle_update(upd)
                    except Exception:  # noqa: BLE001
                        logging.exception("Update qayta ishlashda xato")
            except KeyboardInterrupt:
                logging.info("Bot to'xtatildi.")
                break
            except Exception as exc:  # noqa: BLE001
                logging.warning("Polling xatosi: %s — 3 soniyadan keyin qayta uriniladi", exc)
                time.sleep(3)
    finally:
        _remove_pid(pid_path)


if __name__ == "__main__":
    run_polling()
