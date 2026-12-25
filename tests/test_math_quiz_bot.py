"""Matematika Quiz Bot (1–11 sinflar) uchun offline unittest testlari."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import random
import sys
import tempfile
import unittest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BOT_DIR = PROJECT_ROOT


def _load_math_bot_modules():
    """`math-quiz-bot` papkasidagi modullarni (defisli nom sababli) yuklaydi."""
    if str(BOT_DIR) not in sys.path:
        sys.path.insert(0, str(BOT_DIR))

    def load(mod_name: str, filename: str):
        spec = importlib.util.spec_from_file_location(mod_name, BOT_DIR / filename)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        sys.modules[mod_name] = mod
        spec.loader.exec_module(mod)
        return mod

    questions_mod = load("math_quiz_questions", "questions.py")
    # bot.py va db.py `from questions import ...` / `from db import ...` ga tayanishi mumkin
    sys.modules["questions"] = questions_mod
    db_mod = load("math_quiz_db", "db.py")
    sys.modules["db"] = db_mod
    bot_mod = load("math_quiz_bot", "bot.py")
    return questions_mod, db_mod, bot_mod


questions_mod, db_mod, bot_mod = _load_math_bot_modules()


class FakeTelegramAPI:
    """Tarmoqqa chiqmasdan Telegram API chaqiruvlarini yozib boradi."""

    def __init__(self) -> None:
        self.sent_messages: list[dict] = []
        self.edited_messages: list[dict] = []
        self.callback_answers: list[dict] = []
        self.sent_polls: list[dict] = []
        self._next_msg_id = 100
        self._next_poll_id = 1

    def send_message(self, chat_id: int, text: str, reply_markup=None, parse_mode: str = "HTML"):
        self._next_msg_id += 1
        rec = {
            "message_id": self._next_msg_id,
            "chat_id": chat_id,
            "text": text,
            "reply_markup": reply_markup,
            "parse_mode": parse_mode,
        }
        self.sent_messages.append(rec)
        return rec

    def edit_message_text(self, chat_id: int, message_id: int, text: str, reply_markup=None, parse_mode: str = "HTML"):
        rec = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "reply_markup": reply_markup,
            "parse_mode": parse_mode,
        }
        self.edited_messages.append(rec)
        return rec

    def answer_callback_query(self, callback_query_id: str, text: str = "", show_alert: bool = False):
        rec = {
            "callback_query_id": callback_query_id,
            "text": text,
            "show_alert": show_alert,
        }
        self.callback_answers.append(rec)
        return True

    def send_poll(
        self,
        chat_id: int,
        question: str,
        options: list[str],
        correct_option_id: int,
        explanation: str = "",
        is_anonymous: bool = False,
    ):
        poll_id = f"poll_{self._next_poll_id}"
        self._next_poll_id += 1
        rec = {
            "id": poll_id,
            "chat_id": chat_id,
            "question": question,
            "options": options,
            "correct_option_id": correct_option_id,
            "explanation": explanation,
            "is_anonymous": is_anonymous,
        }
        self.sent_polls.append(rec)
        return rec


class TestQuestionBank(unittest.TestCase):
    def test_all_grades_1_to_11_exist_with_topics(self) -> None:
        self.assertEqual(sorted(questions_mod.GRADE_INFO.keys()), list(range(1, 12)))
        self.assertEqual(sorted(questions_mod.GRADE_GENERATORS.keys()), list(range(1, 12)))
        for grade in range(1, 12):
            topics = questions_mod.get_grade_topics(grade)
            self.assertGreaterEqual(len(topics), 5, f"{grade}-sinfda kamida 5 ta mavzu bo'lishi kerak")

    def test_generated_questions_invariants_across_all_grades(self) -> None:
        rng = random.Random(42)
        for grade in range(1, 12):
            topics = questions_mod.get_grade_topics(grade)
            for topic_idx in range(len(topics)):
                for _ in range(15):
                    q = questions_mod.generate_question(grade, topic_index=topic_idx, rng=rng)
                    self.assertEqual(q.grade, grade)
                    self.assertTrue(q.topic.strip())
                    self.assertTrue(q.text.strip())
                    self.assertTrue(q.hint.strip())
                    self.assertTrue(q.explanation.strip())
                    self.assertEqual(len(q.options), 4)
                    self.assertEqual(len(set(q.options)), 4, f"Dublikat variant: {grade}-sinf {q.topic}: {q.options}")
                    self.assertIn(q.correct_index, (0, 1, 2, 3))
                    for opt in q.options:
                        self.assertTrue(opt.strip())

    def test_generate_quiz_diversity_and_serialization(self) -> None:
        rng = random.Random(123)
        quiz = questions_mod.generate_quiz(grade=7, count=10, rng=rng)
        self.assertEqual(len(quiz), 10)
        self.assertEqual(len({q.text for q in quiz}), 10)
        # Round-trip JSON dict serialization
        for q in quiz:
            restored = questions_mod.Question.from_dict(q.to_dict())
            self.assertEqual(restored, q)

    def test_invalid_grade_raises(self) -> None:
        with self.assertRaises(ValueError):
            questions_mod.generate_question(0)
        with self.assertRaises(ValueError):
            questions_mod.generate_question(12)
        with self.assertRaises(ValueError):
            questions_mod.get_grade_topics(99)


class TestQuizBotApp(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "test_math_quiz.db"
        self.db = db_mod.QuizDB(self.db_path)
        self.api = FakeTelegramAPI()
        self.app = bot_mod.MathQuizBotApp(api=self.api, db=self.db, rng=random.Random(7))

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def _msg(self, text: str, user_id: int = 1001, first_name: str = "Ali", chat_id: int = 1001) -> dict:
        return {
            "message": {
                "message_id": 1,
                "from": {"id": user_id, "first_name": first_name, "username": f"user{user_id}"},
                "chat": {"id": chat_id, "type": "private"},
                "text": text,
            }
        }

    def _cb(self, data: str, user_id: int = 1001, message_id: int = 101, cb_id: str = "cb1", chat_id: int = 1001) -> dict:
        return {
            "callback_query": {
                "id": cb_id,
                "from": {"id": user_id, "first_name": "Ali", "username": f"user{user_id}"},
                "message": {"message_id": message_id, "chat": {"id": chat_id, "type": "private"}},
                "data": data,
            }
        }

    def test_start_sends_grade_selector_and_reply_keyboard(self) -> None:
        self.app.handle_update(self._msg("/start", first_name="<b>Xavfli</b>"))
        self.assertEqual(len(self.api.sent_messages), 2)
        welcome = self.api.sent_messages[0]
        # HTML escaping xavfsizligi
        self.assertNotIn("<b>Xavfli</b>", welcome["text"])
        self.assertIn("&lt;b&gt;Xavfli&lt;/b&gt;", welcome["text"])
        self.assertIn("keyboard", welcome["reply_markup"])

        grade_msg = self.api.sent_messages[1]
        all_callbacks = [
            btn["callback_data"]
            for row in grade_msg["reply_markup"]["inline_keyboard"]
            for btn in row
        ]
        self.assertEqual(all_callbacks, [f"grade:{g}" for g in range(1, 12)])

    def test_full_quiz_flow_with_hint_streak_and_stats(self) -> None:
        self.app.handle_update(self._msg("/start"))
        # 5-sinfni tanlash
        self.app.handle_update(self._cb("grade:5", cb_id="cb_grade"))
        self.assertEqual(self.db.get_selected_grade(1001), 5)
        self.assertIn("5-sinf", self.api.edited_messages[-1]["text"])

        # 5 ta savollik quiz boshlash
        self.app.handle_update(self._cb("start:5:5", cb_id="cb_start"))
        session = self.db.get_session(1001)
        self.assertIsNotNone(session)
        assert session is not None
        self.assertEqual(len(session["questions"]), 5)

        # 1-savolda maslahat (hint) ishlatamiz va to'g'ri javob beramiz (+6 XP)
        q0 = session["questions"][0]
        self.app.handle_update(self._cb("hint:0", cb_id="cb_hint"))
        self.assertTrue(self.api.callback_answers[-1]["show_alert"])
        self.assertIn("Maslahat", self.api.callback_answers[-1]["text"])
        self.app.handle_update(self._cb(f"ans:0:{q0.correct_index}", cb_id="cb_a0"))
        self.assertIn("To'g'ri javob", self.api.edited_messages[-1]["text"])
        self.assertIn("Tushuntirish", self.api.edited_messages[-1]["text"])

        # Qayta javob berish bloklanganini tekshiramiz
        self.app.handle_update(self._cb(f"ans:0:{(q0.correct_index + 1) % 4}", cb_id="cb_dup"))
        self.assertIn("allaqachon", self.api.callback_answers[-1]["text"])

        # 2-savolga o'tamiz va to'g'ri javob (+10 XP)
        self.app.handle_update(self._cb("next:1", cb_id="cb_n1"))
        q1 = self.db.get_session(1001)["questions"][1]
        self.app.handle_update(self._cb(f"ans:1:{q1.correct_index}", cb_id="cb_a1"))

        # 3-savolga o'tamiz va to'g'ri javob (+10 XP + 2 streak bonus = +12 XP)
        self.app.handle_update(self._cb("next:2", cb_id="cb_n2"))
        q2 = self.db.get_session(1001)["questions"][2]
        self.app.handle_update(self._cb(f"ans:2:{q2.correct_index}", cb_id="cb_a2"))

        # 4-savolga o'tamiz va noto'g'ri javob (streak nolga tushadi)
        self.app.handle_update(self._cb("next:3", cb_id="cb_n3"))
        q3 = self.db.get_session(1001)["questions"][3]
        wrong_idx = (q3.correct_index + 1) % 4
        self.app.handle_update(self._cb(f"ans:3:{wrong_idx}", cb_id="cb_a3"))
        self.assertIn("Noto'g'ri", self.api.edited_messages[-1]["text"])

        # 5-savolga o'tamiz va to'g'ri javob (+10 XP)
        self.app.handle_update(self._cb("next:4", cb_id="cb_n4"))
        q4 = self.db.get_session(1001)["questions"][4]
        self.app.handle_update(self._cb(f"ans:4:{q4.correct_index}", cb_id="cb_a4"))

        # Quiz yakuni
        self.app.handle_update(self._cb("finish", cb_id="cb_fin"))
        self.assertIsNone(self.db.get_session(1001))
        summary = self.api.edited_messages[-1]["text"]
        self.assertIn("4 / 5", summary)
        self.assertIn("80%", summary)

        stats = self.db.get_user_stats(1001)
        self.assertEqual(stats["total"], 5)
        self.assertEqual(stats["correct"], 4)
        self.assertEqual(stats["xp"], 6 + 10 + 12 + 0 + 10)
        self.assertEqual(stats["best_streak"], 3)
        self.assertEqual(stats["current_streak"], 1)
        self.assertEqual(stats["by_grade"], [{"grade": 5, "total": 5, "correct": 4, "accuracy": 80}])

    def test_topic_quiz_and_poll_answer_and_leaderboard(self) -> None:
        # 1-foydalanuvchi 9-sinf mavzu testini tanlaydi
        self.app.handle_update(self._msg("/quiz 9", user_id=2001, first_name="Dilnoza", chat_id=2001))
        self.assertEqual(self.db.get_selected_grade(2001), 9)
        self.app.handle_update(self._cb("topic:9:0:5", user_id=2001, cb_id="cb_t1", chat_id=2001))
        sess = self.db.get_session(2001)
        assert sess is not None
        self.assertEqual(sess["topic_name"], questions_mod.get_grade_topics(9)[0])

        # Telegram Poll Quiz yuborish va poll_answer qayd etish
        self.app.handle_update(self._msg("/poll 11", user_id=2002, first_name="Sardor", chat_id=2002))
        self.assertEqual(len(self.api.sent_polls), 1)
        poll = self.api.sent_polls[0]
        self.assertEqual(len(poll["options"]), 4)
        self.assertIn("11-sinf", poll["question"])

        self.app.handle_update(
            {
                "poll_answer": {
                    "poll_id": poll["id"],
                    "user": {"id": 2002, "first_name": "Sardor", "username": "sardor"},
                    "option_ids": [poll["correct_option_id"]],
                }
            }
        )
        sardor_stats = self.db.get_user_stats(2002)
        self.assertEqual(sardor_stats["correct"], 1)
        self.assertEqual(sardor_stats["xp"], 10)
        self.assertEqual(sardor_stats["by_grade"][0]["grade"], 11)

        # Reytingni tekshirish
        self.app.handle_update(self._msg("/reyting", user_id=2002, first_name="Sardor", chat_id=2002))
        lb_text = self.api.sent_messages[-1]["text"]
        self.assertIn("Sardor", lb_text)
        self.assertIn("10 XP", lb_text)

    def test_cancel_and_direct_grade_number(self) -> None:
        self.app.handle_update(self._msg("8-sinf"))
        self.assertEqual(self.db.get_selected_grade(1001), 8)
        self.assertIn("8-sinf", self.api.sent_messages[-1]["text"])

        self.app.handle_update(self._msg("/quiz"))
        self.assertIsNotNone(self.db.get_session(1001))
        self.app.handle_update(self._msg("/bekor"))
        self.assertIsNone(self.db.get_session(1001))


if __name__ == "__main__":
    unittest.main()
