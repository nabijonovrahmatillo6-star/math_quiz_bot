"""1–11 sinflar uchun matematika savollar banki va dinamik generatori.

Har bir sinf (1 dan 11 gacha) O'zbekiston maktab dasturiga mos ravishda alohida
mavzular, dinamik masalalar, nazariy savollar, maslahat (hint) va qadam-baqadam
o'zbekcha tushuntirish (explanation) bilan ta'minlangan.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math
import random
from typing import Callable


@dataclass(frozen=True)
class Question:
    """Bitta matematika quiz savoli."""

    grade: int
    topic: str
    text: str
    options: tuple[str, str, str, str]
    correct_index: int
    hint: str
    explanation: str

    def to_dict(self) -> dict[str, object]:
        return {
            "grade": self.grade,
            "topic": self.topic,
            "text": self.text,
            "options": list(self.options),
            "correct_index": self.correct_index,
            "hint": self.hint,
            "explanation": self.explanation,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "Question":
        raw_options = data["options"]
        if not isinstance(raw_options, list) or len(raw_options) != 4:
            raise ValueError("Savolda aynan 4 ta variant bo'lishi kerak")
        return cls(
            grade=int(data["grade"]),  # type: ignore[arg-type]
            topic=str(data["topic"]),
            text=str(data["text"]),
            options=(
                str(raw_options[0]),
                str(raw_options[1]),
                str(raw_options[2]),
                str(raw_options[3]),
            ),
            correct_index=int(data["correct_index"]),  # type: ignore[arg-type]
            hint=str(data["hint"]),
            explanation=str(data["explanation"]),
        )


GRADE_INFO: dict[int, tuple[str, str]] = {
    1: ("1-sinf", "Qo'shish, ayirish, taqqoslash, sodda masalalar"),
    2: ("2-sinf", "100 ichida hisob, 2–5 karra, perimetr, vaqt"),
    3: ("3-sinf", "To'liq karra jadvali, 1000 ichida amallar, yuz va tenglama"),
    4: ("4-sinf", "Ko'p xonali sonlar, qoldiqli bo'lish, tezlik, kasrlar"),
    5: ("5-sinf", "Oddiy va o'nli kasrlar, foiz, burchaklar, hajm"),
    6: ("6-sinf", "Manfiy sonlar, EKUB/EKUK, proporsiya, doira"),
    7: ("7-sinf", "Chiziqli tenglama, daraja, qisqa ko'paytirish, funksiya"),
    8: ("8-sinf", "Ildizlar, kvadrat tenglama, Pifagor, sistema"),
    9: ("9-sinf", "Progressiyalar, parabola, trigonometriya, ehtimollik"),
    10: ("10-sinf", "Logarifm, ko'rsatkichli tenglama, kombinatorika, prizma"),
    11: ("11-sinf", "Hosila, integral, limit, stereometriya"),
}

GeneratorFn = Callable[[random.Random], Question]


# =============================================================================
# YORDAMCHI FUNKSIYALAR
# =============================================================================

def _make_question(
    rng: random.Random,
    grade: int,
    topic: str,
    text: str,
    correct: str,
    distractors: list[str],
    hint: str,
    explanation: str,
) -> Question:
    """To'g'ri javob va 3 ta takrorlanmas noto'g'ri variantni aralashtirib qaytaradi."""
    unique_wrong: list[str] = []
    seen = {correct}
    for item in distractors:
        s = str(item).strip()
        if s and s not in seen:
            seen.add(s)
            unique_wrong.append(s)
        if len(unique_wrong) == 3:
            break

    # Zaxira noto'g'ri variantlar (agar tasodifan dublikat chiqib qolsa)
    fallback_step = 1
    while len(unique_wrong) < 3:
        candidate = f"{correct}?"
        try:
            num = int(correct.replace(" ", ""))
            candidate = str(num + fallback_step * 7)
            fallback_step += 1
        except ValueError:
            candidate = f"{correct} ({fallback_step})"
            fallback_step += 1
        if candidate not in seen:
            seen.add(candidate)
            unique_wrong.append(candidate)

    options = [correct] + unique_wrong
    rng.shuffle(options)
    correct_index = options.index(correct)
    return Question(
        grade=grade,
        topic=topic,
        text=text,
        options=(options[0], options[1], options[2], options[3]),
        correct_index=correct_index,
        hint=hint,
        explanation=explanation,
    )


def _int_distractors(
    rng: random.Random,
    correct: int,
    offsets: list[int] | None = None,
    min_value: int | None = None,
) -> list[str]:
    """Butun sonli javobga yaqin, ishonchli 3 ta noto'g'ri variant yaratadi."""
    pool = offsets[:] if offsets else [-3, -2, -1, 1, 2, 3, -5, 5, -10, 10]
    rng.shuffle(pool)
    result: list[str] = []
    seen = {correct}
    for off in pool:
        val = correct + off
        if min_value is not None and val < min_value:
            continue
        if val not in seen:
            seen.add(val)
            result.append(str(val))
        if len(result) == 3:
            return result
    step = 1
    while len(result) < 3:
        val = correct + step
        if (min_value is None or val >= min_value) and val not in seen:
            seen.add(val)
            result.append(str(val))
        step += 1
    return result


def _fmt_frac(fr: Fraction) -> str:
    if fr.denominator == 1:
        return str(fr.numerator)
    return f"{fr.numerator}/{fr.denominator}"


def _fmt_num(val: float) -> str:
    if abs(val - round(val)) < 1e-9:
        return str(int(round(val)))
    return f"{val:.2f}".rstrip("0").rstrip(".")


# =============================================================================
# 1-SINF GENERATORLARI
# =============================================================================

def _g1_add_sub_20(rng: random.Random) -> Question:
    if rng.random() < 0.5:
        a = rng.randint(2, 12)
        b = rng.randint(2, 20 - a)
        ans = a + b
        return _make_question(
            rng, 1, "20 ichida qo'shish",
            f"Hisoblang: {a} + {b} = ?",
            str(ans),
            _int_distractors(rng, ans, [-2, -1, 1, 2, 3], min_value=0),
            f"{a} sonidan {b} qadam o'ngga sanang.",
            f"{a} + {b} = {ans}.",
        )
    a = rng.randint(6, 20)
    b = rng.randint(1, a - 1)
    ans = a - b
    return _make_question(
        rng, 1, "20 ichida ayirish",
        f"Hisoblang: {a} - {b} = ?",
        str(ans),
        _int_distractors(rng, ans, [-2, -1, 1, 2, 3], min_value=0),
        f"{a} sonidan {b} qadam chapga sanang.",
        f"{a} - {b} = {ans}.",
    )


def _g1_tens(rng: random.Random) -> Question:
    a = rng.randint(1, 7) * 10
    b = rng.randint(1, 9 - a // 10) * 10
    if rng.random() < 0.5:
        ans = a + b
        return _make_question(
            rng, 1, "O'nliklar bilan amallar",
            f"Hisoblang: {a} + {b} = ?",
            str(ans),
            _int_distractors(rng, ans, [-20, -10, 10, 20], min_value=0),
            f"O'nliklarni qo'shing: {a // 10} o'nlik + {b // 10} o'nlik.",
            f"{a // 10} + {b // 10} = {ans // 10} o'nlik, ya'ni {ans}.",
        )
    big, small = max(a, b), min(a, b)
    if big == small:
        big += 20
    ans = big - small
    return _make_question(
        rng, 1, "O'nliklar bilan amallar",
        f"Hisoblang: {big} - {small} = ?",
        str(ans),
        _int_distractors(rng, ans, [-20, -10, 10, 20], min_value=0),
        f"O'nliklarni ayiring: {big // 10} o'nlik - {small // 10} o'nlik.",
        f"{big // 10} - {small // 10} = {ans // 10} o'nlik, ya'ni {ans}.",
    )


def _g1_compare(rng: random.Random) -> Question:
    a = rng.randint(1, 19)
    b = rng.randint(1, 19)
    if a < b:
        ans = "<"
    elif a > b:
        ans = ">"
    else:
        ans = "="
    return _make_question(
        rng, 1, "Sonlarni taqqoslash",
        f"Bo'sh joyga qaysi belgi qo'yiladi?\n{a}  ___  {b}",
        ans,
        ["<", ">", "=", "+"],
        "Qaysi son kattaroq? Ochilgan tomon katta songa qaraydi.",
        f"{a} va {b} ni taqqoslasak: {a} {ans} {b}.",
    )


def _g1_word_problem(rng: random.Random) -> Question:
    items = [("olma", "ta"), ("qalam", "ta"), ("daftar", "ta"), ("shar", "ta"), ("anor", "ta")]
    names = ["Ali", "Malika", "Jasur", "Dilnoza", "Sardor", "Madina"]
    item, unit = rng.choice(items)
    name = rng.choice(names)
    if rng.random() < 0.5:
        a = rng.randint(3, 10)
        b = rng.randint(2, 9)
        ans = a + b
        return _make_question(
            rng, 1, "Sodda matnli masala",
            f"{name}da {a} {unit} {item} bor edi. Yana {b} {unit} oldi. Jami nechta {item} bo'ldi?",
            str(ans),
            _int_distractors(rng, ans, [-2, -1, 1, 2], min_value=1),
            "\"Yana oldi\" degani qo'shish kerakligini bildiradi.",
            f"{a} + {b} = {ans} {unit} {item}.",
        )
    a = rng.randint(8, 18)
    b = rng.randint(2, a - 2)
    ans = a - b
    return _make_question(
        rng, 1, "Sodda matnli masala",
        f"{name}da {a} {unit} {item} bor edi. {b} {unit}sini do'stiga berdi. Nechta {item} qoldi?",
        str(ans),
        _int_distractors(rng, ans, [-2, -1, 1, 2], min_value=0),
        "\"Berdi, qoldi\" degani ayirish kerakligini bildiradi.",
        f"{a} - {b} = {ans} {unit} {item}.",
    )


def _g1_sequence(rng: random.Random) -> Question:
    step = rng.choice([1, 2, 5, 10])
    start = rng.randint(1, 10) if step <= 2 else rng.choice([5, 10, 15, 20])
    seq = [start + i * step for i in range(4)]
    ans = start + 4 * step
    return _make_question(
        rng, 1, "Ketma-ketlik",
        f"Ketma-ketlikdagi keyingi sonni toping:\n{seq[0]}, {seq[1]}, {seq[2]}, {seq[3]}, ?",
        str(ans),
        _int_distractors(rng, ans, [-step, -1, 1, step, step * 2], min_value=0),
        "Har bir keyingi son oldingisidan necha taga katta?",
        f"Har qadamda +{step} qo'shilmoqda: {seq[3]} + {step} = {ans}.",
    )


# =============================================================================
# 2-SINF GENERATORLARI
# =============================================================================

def _g2_add_sub_100(rng: random.Random) -> Question:
    if rng.random() < 0.5:
        a = rng.randint(15, 65)
        b = rng.randint(12, 99 - a)
        ans = a + b
        return _make_question(
            rng, 2, "100 ichida qo'shish/ayirish",
            f"Hisoblang: {a} + {b} = ?",
            str(ans),
            _int_distractors(rng, ans, [-10, -2, -1, 1, 2, 10], min_value=0),
            "Avval o'nliklarni, keyin birliklarni qo'shing.",
            f"({a // 10 * 10} + {b // 10 * 10}) + ({a % 10} + {b % 10}) = {ans}.",
        )
    a = rng.randint(35, 99)
    b = rng.randint(11, a - 5)
    ans = a - b
    return _make_question(
        rng, 2, "100 ichida qo'shish/ayirish",
        f"Hisoblang: {a} - {b} = ?",
        str(ans),
        _int_distractors(rng, ans, [-10, -2, -1, 1, 2, 10], min_value=0),
        f"{a} dan avval {b // 10 * 10} ni, keyin {b % 10} ni ayiring.",
        f"{a} - {b // 10 * 10} = {a - b // 10 * 10}, so'ng - {b % 10} = {ans}.",
    )


def _g2_mult_div(rng: random.Random) -> Question:
    a = rng.choice([2, 3, 4, 5])
    b = rng.randint(2, 9)
    if rng.random() < 0.55:
        ans = a * b
        return _make_question(
            rng, 2, "2–5 karra jadvali",
            f"Ko'paytmani toping: {a} × {b} = ?",
            str(ans),
            _int_distractors(rng, ans, [-a, -2, -1, 1, 2, a], min_value=0),
            f"{b} sonini {a} marta qo'shing.",
            f"{a} × {b} = {ans}.",
        )
    prod = a * b
    return _make_question(
        rng, 2, "2–5 karra jadvali",
        f"Bo'linmani toping: {prod} : {a} = ?",
        str(b),
        _int_distractors(rng, b, [-2, -1, 1, 2, 3], min_value=1),
        f"{a} ni nechaga ko'paytirsak {prod} chiqadi?",
        f"{a} × {b} = {prod} bo'lgani uchun {prod} : {a} = {b}.",
    )


def _g2_perimeter(rng: random.Random) -> Question:
    if rng.random() < 0.45:
        a = rng.randint(3, 15)
        ans = 4 * a
        return _make_question(
            rng, 2, "Perimetr",
            f"Tomoni {a} sm bo'lgan kvadratning perimetrini toping.",
            f"{ans} sm",
            [f"{x} sm" for x in _int_distractors(rng, ans, [-a, -2, 2, a, 4], min_value=1)],
            "Kvadratning 4 ta teng tomoni bor: P = 4 × a.",
            f"P = 4 × {a} = {ans} sm.",
        )
    a = rng.randint(3, 12)
    b = rng.randint(a + 1, 18)
    ans = 2 * (a + b)
    return _make_question(
        rng, 2, "Perimetr",
        f"To'g'ri to'rtburchakning bo'yi {b} sm, eni {a} sm. Perimetrini toping.",
        f"{ans} sm",
        [f"{x} sm" for x in [a + b, a * b, ans + 4, ans - 2] if x != ans and x > 0],
        "Perimetr formulasi: P = 2 × (a + b).",
        f"P = 2 × ({a} + {b}) = 2 × {a + b} = {ans} sm.",
    )


def _g2_units_time(rng: random.Random) -> Question:
    kind = rng.choice(["hour_min", "dm_sm", "m_sm"])
    if kind == "hour_min":
        h = rng.choice([1, 2, 3])
        m = rng.choice([10, 15, 20, 25, 30, 45])
        ans = h * 60 + m
        return _make_question(
            rng, 2, "Vaqt va uzunlik birliklari",
            f"{h} soat {m} daqiqa necha daqiqa bo'ladi?",
            f"{ans} daqiqa",
            [f"{x} daqiqa" for x in _int_distractors(rng, ans, [-60, -15, -10, 10, 15, 60], min_value=10)],
            "1 soat = 60 daqiqa.",
            f"{h} × 60 + {m} = {h * 60} + {m} = {ans} daqiqa.",
        )
    if kind == "dm_sm":
        dm = rng.randint(2, 9)
        sm = rng.randint(1, 9)
        ans = dm * 10 + sm
        return _make_question(
            rng, 2, "Vaqt va uzunlik birliklari",
            f"{dm} dm {sm} sm necha sm bo'ladi?",
            f"{ans} sm",
            [f"{x} sm" for x in _int_distractors(rng, ans, [-10, -1, 1, 10, 20], min_value=1)],
            "1 dm = 10 sm.",
            f"{dm} × 10 + {sm} = {ans} sm.",
        )
    m = rng.randint(1, 6)
    sm = rng.choice([10, 20, 25, 50, 75])
    ans = m * 100 + sm
    return _make_question(
        rng, 2, "Vaqt va uzunlik birliklari",
        f"{m} m {sm} sm necha sm bo'ladi?",
        f"{ans} sm",
        [f"{x} sm" for x in _int_distractors(rng, ans, [-100, -10, 10, 50, 100], min_value=1)],
        "1 m = 100 sm.",
        f"{m} × 100 + {sm} = {ans} sm.",
    )


def _g2_two_step(rng: random.Random) -> Question:
    a = rng.randint(12, 30)
    b = rng.randint(8, 25)
    c = rng.randint(5, a + b - 5)
    ans = a + b - c
    return _make_question(
        rng, 2, "Ikki bosqichli masala",
        f"Savatda {a} ta olma bor edi. Yana {b} ta solindi va {c} tasi olindi. Savatda nechta olma qoldi?",
        str(ans),
        _int_distractors(rng, ans, [-5, -2, -1, 1, 2, 5], min_value=0),
        "Avval jami olmalarni toping, keyin olinganini ayiring.",
        f"1) {a} + {b} = {a + b}\n2) {a + b} - {c} = {ans} ta.",
    )


# =============================================================================
# 3-SINF GENERATORLARI
# =============================================================================

def _g3_full_mult(rng: random.Random) -> Question:
    a = rng.randint(6, 9)
    b = rng.randint(3, 9)
    if rng.random() < 0.55:
        ans = a * b
        return _make_question(
            rng, 3, "To'liq karra jadvali",
            f"Hisoblang: {a} × {b} = ?",
            str(ans),
            _int_distractors(rng, ans, [-a, -b, -2, 2, b, a], min_value=1),
            f"{a} karra jadvalini eslang: {a} × {b - 1} = {a * (b - 1)}.",
            f"{a} × {b} = {ans}.",
        )
    prod = a * b
    return _make_question(
        rng, 3, "To'liq karra jadvali",
        f"Hisoblang: {prod} : {a} = ?",
        str(b),
        _int_distractors(rng, b, [-2, -1, 1, 2, 3], min_value=1),
        f"Qaysi sonni {a} ga ko'paytirganda {prod} hosil bo'ladi?",
        f"{a} × {b} = {prod}, demak {prod} : {a} = {b}.",
    )


def _g3_add_sub_1000(rng: random.Random) -> Question:
    if rng.random() < 0.5:
        a = rng.randint(120, 650)
        b = rng.randint(110, 999 - a)
        ans = a + b
        return _make_question(
            rng, 3, "1000 ichida amallar",
            f"Hisoblang: {a} + {b} = ?",
            str(ans),
            _int_distractors(rng, ans, [-100, -10, -1, 1, 10, 100], min_value=0),
            "Yuzlik, o'nlik va birliklarni alohida qo'shing.",
            f"{a} + {b} = {ans}.",
        )
    a = rng.randint(350, 990)
    b = rng.randint(120, a - 50)
    ans = a - b
    return _make_question(
        rng, 3, "1000 ichida amallar",
        f"Hisoblang: {a} - {b} = ?",
        str(ans),
        _int_distractors(rng, ans, [-100, -10, -1, 1, 10, 100], min_value=0),
        "Yuzliklardan boshlab ayirib chiqing.",
        f"{a} - {b} = {ans}.",
    )


def _g3_order_ops(rng: random.Random) -> Question:
    b = rng.randint(3, 9)
    c = rng.randint(2, 8)
    a = rng.randint(10, 40)
    if rng.random() < 0.5:
        ans = a + b * c
        return _make_question(
            rng, 3, "Amallar tartibi",
            f"Ifoda qiymatini toping: {a} + {b} × {c}",
            str(ans),
            [(str((a + b) * c)), str(ans + b), str(ans - c)],
            "Avval ko'paytirish, keyin qo'shish bajariladi.",
            f"1) {b} × {c} = {b * c}\n2) {a} + {b * c} = {ans}.",
        )
    x = rng.randint(4, 15)
    y = rng.randint(2, 10)
    k = rng.randint(2, 5)
    ans = (x + y) * k
    return _make_question(
        rng, 3, "Amallar tartibi",
        f"Ifoda qiymatini toping: ({x} + {y}) × {k}",
        str(ans),
        [str(x + y * k), str(ans + k), str(ans - k)],
        "Avval qavs ichidagi amal bajariladi.",
        f"1) {x} + {y} = {x + y}\n2) {x + y} × {k} = {ans}.",
    )


def _g3_area(rng: random.Random) -> Question:
    a = rng.randint(4, 12)
    b = rng.randint(3, 15)
    if a == b:
        ans = a * a
        return _make_question(
            rng, 3, "Yuz va perimetr",
            f"Tomoni {a} sm bo'lgan kvadratning yuzini toping.",
            f"{ans} sm²",
            [f"{x} sm²" for x in [4 * a, ans + a, ans - a] if x != ans and x > 0],
            "Kvadrat yuzi formulasi: S = a × a.",
            f"S = {a} × {a} = {ans} sm².",
        )
    ans = a * b
    return _make_question(
        rng, 3, "Yuz va perimetr",
        f"To'g'ri to'rtburchakning tomonlari {a} sm va {b} sm. Yuzini toping.",
        f"{ans} sm²",
        [f"{x} sm²" for x in [2 * (a + b), a + b, ans + a, ans - b] if x != ans and x > 0],
        "To'g'ri to'rtburchak yuzi: S = a × b.",
        f"S = {a} × {b} = {ans} sm².",
    )


def _g3_simple_eq(rng: random.Random) -> Question:
    kind = rng.choice(["add", "sub", "mul"])
    if kind == "add":
        x = rng.randint(10, 60)
        a = rng.randint(15, 45)
        b = x + a
        return _make_question(
            rng, 3, "Oddiy tenglamalar",
            f"Tenglamani yeching: x + {a} = {b}",
            f"x = {x}",
            [f"x = {v}" for v in _int_distractors(rng, x, [-10, -2, 2, 10, a], min_value=0)],
            "Noma'lum qo'shiluvchini topish uchun yig'indidan ma'lum qo'shiluvchini ayiring.",
            f"x = {b} - {a} = {x}.",
        )
    if kind == "sub":
        x = rng.randint(25, 90)
        a = rng.randint(10, x - 5)
        b = x - a
        return _make_question(
            rng, 3, "Oddiy tenglamalar",
            f"Tenglamani yeching: x - {a} = {b}",
            f"x = {x}",
            [f"x = {v}" for v in _int_distractors(rng, x, [-10, -2, 2, 10, -a], min_value=0)],
            "Kamayuvchini topish uchun ayirmaga ayriluvchini qo'shing.",
            f"x = {b} + {a} = {x}.",
        )
    a = rng.randint(3, 9)
    x = rng.randint(4, 12)
    b = a * x
    return _make_question(
        rng, 3, "Oddiy tenglamalar",
        f"Tenglamani yeching: {a} × x = {b}",
        f"x = {x}",
        [f"x = {v}" for v in _int_distractors(rng, x, [-2, -1, 1, 2, 3], min_value=1)],
        "Noma'lum ko'paytuvchini topish uchun ko'paytmani ma'lum ko'paytuvchiga bo'ling.",
        f"x = {b} : {a} = {x}.",
    )


# =============================================================================
# 4-SINF GENERATORLARI
# =============================================================================

def _g4_remainder(rng: random.Random) -> Question:
    d = rng.randint(4, 9)
    q = rng.randint(5, 18)
    r = rng.randint(1, d - 1)
    n = d * q + r
    return _make_question(
        rng, 4, "Qoldiqli bo'lish",
        f"{n} sonini {d} ga bo'lganda qoldiq nechaga teng bo'ladi?",
        str(r),
        _int_distractors(rng, r, [-2, -1, 1, 2, 3], min_value=0),
        f"{d} ga karra bo'lgan {n} dan kichik eng katta sonni toping.",
        f"{n} = {d} × {q} + {r}. Demak bo'linma {q}, qoldiq {r}.",
    )


def _g4_speed(rng: random.Random) -> Question:
    v = rng.choice([40, 45, 50, 60, 65, 70, 80, 90])
    t = rng.randint(2, 6)
    s = v * t
    mode = rng.choice(["S", "v", "t"])
    if mode == "S":
        return _make_question(
            rng, 4, "Tezlik, vaqt, masofa",
            f"Avtomobil {v} km/soat tezlik bilan {t} soat yurdi. U qancha masofa bosib o'tdi?",
            f"{s} km",
            [f"{x} km" for x in _int_distractors(rng, s, [-v, -20, 20, v], min_value=10)],
            "Formula: S = v × t.",
            f"S = {v} × {t} = {s} km.",
        )
    if mode == "v":
        return _make_question(
            rng, 4, "Tezlik, vaqt, masofa",
            f"Poyezd {t} soatda {s} km yo'l bosdi. Poyezdning tezligini toping.",
            f"{v} km/soat",
            [f"{x} km/soat" for x in _int_distractors(rng, v, [-10, -5, 5, 10], min_value=5)],
            "Formula: v = S : t.",
            f"v = {s} : {t} = {v} km/soat.",
        )
    return _make_question(
        rng, 4, "Tezlik, vaqt, masofa",
        f"Avtobus {v} km/soat tezlik bilan {s} km masofani necha soatda bosib o'tadi?",
        f"{t} soat",
        [f"{x} soat" for x in _int_distractors(rng, t, [-2, -1, 1, 2, 3], min_value=1)],
        "Formula: t = S : v.",
        f"t = {s} : {v} = {t} soat.",
    )


def _g4_fraction_of_num(rng: random.Random) -> Question:
    den = rng.choice([2, 3, 4, 5, 6, 8])
    num = rng.randint(1, den - 1)
    k = rng.randint(3, 15)
    total = den * k
    ans = num * k
    return _make_question(
        rng, 4, "Sonning kasr qismi",
        f"{total} sonining {num}/{den} qismini toping.",
        str(ans),
        _int_distractors(rng, ans, [-k, -2, 2, k, 2 * k], min_value=1),
        f"Avval {total} ni {den} ga bo'ling, so'ng {num} ga ko'paytiring.",
        f"({total} : {den}) × {num} = {k} × {num} = {ans}.",
    )


def _g4_multidigit(rng: random.Random) -> Question:
    a = rng.randint(120, 480)
    b = rng.randint(3, 9)
    ans = a * b
    return _make_question(
        rng, 4, "Ko'p xonali sonlar",
        f"Hisoblang: {a} × {b} = ?",
        str(ans),
        _int_distractors(rng, ans, [-a, -100, -10, 10, 100, a], min_value=1),
        f"{a} ni yuzlik, o'nlik va birlikka ajratib ko'paytiring.",
        f"{a} × {b} = {ans}.",
    )


def _g4_units(rng: random.Random) -> Question:
    kind = rng.choice(["t_kg", "km_m", "kg_g"])
    if kind == "t_kg":
        t = rng.randint(1, 5)
        kg = rng.choice([50, 120, 250, 400, 750])
        ans = t * 1000 + kg
        return _make_question(
            rng, 4, "O'lchov birliklari",
            f"{t} t {kg} kg necha kilogramm?",
            f"{ans} kg",
            [f"{x} kg" for x in _int_distractors(rng, ans, [-500, -100, 100, 500, 1000], min_value=1)],
            "1 tonna = 1000 kg.",
            f"{t} × 1000 + {kg} = {ans} kg.",
        )
    if kind == "km_m":
        km = rng.randint(1, 7)
        m = rng.choice([80, 150, 250, 500, 650])
        ans = km * 1000 + m
        return _make_question(
            rng, 4, "O'lchov birliklari",
            f"{km} km {m} m necha metr?",
            f"{ans} m",
            [f"{x} m" for x in _int_distractors(rng, ans, [-500, -100, 100, 500, 1000], min_value=1)],
            "1 km = 1000 m.",
            f"{km} × 1000 + {m} = {ans} m.",
        )
    kg = rng.randint(2, 6)
    g = rng.choice([100, 250, 500, 750])
    ans = kg * 1000 + g
    return _make_question(
        rng, 4, "O'lchov birliklari",
        f"{kg} kg {g} g necha gramm?",
        f"{ans} g",
        [f"{x} g" for x in _int_distractors(rng, ans, [-500, -100, 100, 500, 1000], min_value=1)],
        "1 kg = 1000 g.",
        f"{kg} × 1000 + {g} = {ans} g.",
    )


# =============================================================================
# 5-SINF GENERATORLARI
# =============================================================================

def _g5_fractions_add(rng: random.Random) -> Question:
    d1, d2 = rng.choice([(2, 3), (2, 5), (3, 4), (3, 6), (4, 6), (5, 10), (3, 5), (4, 8)])
    n1 = rng.randint(1, d1 - 1)
    n2 = rng.randint(1, d2 - 1)
    f1 = Fraction(n1, d1)
    f2 = Fraction(n2, d2)
    ans = f1 + f2
    wrong = [
        _fmt_frac(Fraction(n1 + n2, d1 + d2)),
        _fmt_frac(abs(f1 - f2) if f1 != f2 else ans + Fraction(1, d1)),
        _fmt_frac(ans + Fraction(1, max(d1, d2))),
        _fmt_frac(ans + Fraction(1, ans.denominator)),
    ]
    lcm_d = math.lcm(d1, d2)
    return _make_question(
        rng, 5, "Oddiy kasrlar",
        f"Hisoblang: {n1}/{d1} + {n2}/{d2} = ?",
        _fmt_frac(ans),
        wrong,
        f"Umumiy maxrajni toping: EKUK({d1}, {d2}) = {lcm_d}.",
        f"{n1}/{d1} + {n2}/{d2} = {n1 * (lcm_d // d1)}/{lcm_d} + {n2 * (lcm_d // d2)}/{lcm_d} = {_fmt_frac(ans)}.",
    )


def _g5_decimals(rng: random.Random) -> Question:
    a = rng.randint(11, 95) / 10
    b = rng.randint(11, 65) / 10
    if rng.random() < 0.55:
        ans = round(a + b, 1)
        return _make_question(
            rng, 5, "O'nli kasrlar",
            f"Hisoblang: {a:.1f} + {b:.1f} = ?",
            _fmt_num(ans),
            [_fmt_num(round(ans + d, 1)) for d in [-1.0, -0.1, 0.1, 1.0, 0.2]],
            "Vergulni vergul tagiga qo'yib qo'shing.",
            f"{a:.1f} + {b:.1f} = {_fmt_num(ans)}.",
        )
    big, small = max(a, b), min(a, b)
    if big == small:
        big = round(big + 1.4, 1)
    ans = round(big - small, 1)
    return _make_question(
        rng, 5, "O'nli kasrlar",
        f"Hisoblang: {big:.1f} - {small:.1f} = ?",
        _fmt_num(ans),
        [_fmt_num(round(ans + d, 1)) for d in [-1.0, -0.1, 0.1, 1.0, 0.5] if ans + d > 0],
        "Vergulni vergul tagiga qo'yib ayiring.",
        f"{big:.1f} - {small:.1f} = {_fmt_num(ans)}.",
    )


def _g5_percent(rng: random.Random) -> Question:
    p = rng.choice([10, 20, 25, 30, 40, 50, 75])
    base = rng.choice([40, 60, 80, 120, 160, 200, 240, 300, 400])
    ans = (base * p) // 100
    return _make_question(
        rng, 5, "Foizlar",
        f"{base} sonining {p}% ini toping.",
        str(ans),
        _int_distractors(rng, ans, [-20, -10, -5, 5, 10, 20], min_value=1),
        f"p% ni topish uchun sonni {p} ga ko'paytirib, 100 ga bo'ling.",
        f"{base} × {p} : 100 = {ans}.",
    )


def _g5_angles(rng: random.Random) -> Question:
    angle = rng.choice([25, 45, 70, 89, 90, 91, 120, 150, 180])
    if angle < 90:
        ans = "O'tkir burchak"
    elif angle == 90:
        ans = "To'g'ri burchak"
    elif angle < 180:
        ans = "O'tmas burchak"
    else:
        ans = "Yoyiq burchak"
    return _make_question(
        rng, 5, "Burchaklar",
        f"{angle}° li burchak qanday burchak deyiladi?",
        ans,
        ["O'tkir burchak", "To'g'ri burchak", "O'tmas burchak", "Yoyiq burchak"],
        "90° dan kichik — o'tkir, 90° — to'g'ri, 90°–180° — o'tmas, 180° — yoyiq.",
        f"{angle}° burchak — {ans.lower()}.",
    )


def _g5_volume(rng: random.Random) -> Question:
    a = rng.randint(2, 8)
    b = rng.randint(2, 7)
    c = rng.randint(2, 6)
    ans = a * b * c
    return _make_question(
        rng, 5, "Parallelepiped hajmi",
        f"To'g'ri burchakli parallelepipedning o'lchamlari {a} sm, {b} sm va {c} sm. Hajmini toping.",
        f"{ans} sm³",
        [f"{x} sm³" for x in [a * b + c, 2 * (a * b + b * c + a * c), ans + a * b, ans - b * c] if x != ans and x > 0],
        "Hajm formulasi: V = a × b × c.",
        f"V = {a} × {b} × {c} = {ans} sm³.",
    )


# =============================================================================
# 6-SINF GENERATORLARI
# =============================================================================

def _g6_negatives(rng: random.Random) -> Question:
    a = rng.randint(-20, -2)
    b = rng.randint(-15, 25)
    if b == 0:
        b = 7
    op = rng.choice(["+", "-", "×"])
    if op == "+":
        ans = a + b
        text = f"Hisoblang: ({a}) + ({b}) = ?"
        expl = f"({a}) + ({b}) = {ans}."
    elif op == "-":
        ans = a - b
        text = f"Hisoblang: ({a}) - ({b}) = ?"
        expl = f"({a}) - ({b}) = ({a}) + ({-b}) = {ans}."
    else:
        b = rng.choice([-6, -5, -4, -3, -2, 2, 3, 4, 5])
        ans = a * b
        text = f"Hisoblang: ({a}) × ({b}) = ?"
        expl = "Ikki manfiy son ko'paytmasi musbat, har xil ishorali sonlar ko'paytmasi manfiy: " + f"({a}) × ({b}) = {ans}."
    return _make_question(
        rng, 6, "Manfiy sonlar",
        text,
        str(ans),
        [str(-ans), str(ans + 2), str(ans - 2), str(ans + 4)],
        "Ishoralar qoidasiga e'tibor bering!",
        expl,
    )


def _g6_gcd_lcm(rng: random.Random) -> Question:
    pairs = [(12, 18), (16, 24), (15, 20), (18, 24), (14, 21), (20, 30), (24, 36), (12, 16)]
    a, b = rng.choice(pairs)
    if rng.random() < 0.5:
        ans = math.gcd(a, b)
        return _make_question(
            rng, 6, "EKUB va EKUK",
            f"EKUB({a}, {b}) ni toping.",
            str(ans),
            _int_distractors(rng, ans, [-2, -1, 1, 2, 4, 6], min_value=1),
            f"{a} va {b} ni ikkalasi ham bo'linadigan eng katta natural sonni toping.",
            f"{a} va {b} ning eng katta umumiy bo'luvchisi EKUB({a}, {b}) = {ans}.",
        )
    ans = math.lcm(a, b)
    return _make_question(
        rng, 6, "EKUB va EKUK",
        f"EKUK({a}, {b}) ni toping.",
        str(ans),
        [str(x) for x in [a * b, ans // 2, ans + a, ans - b] if x != ans and x > 0],
        "EKUK(a, b) = (a × b) / EKUB(a, b).",
        f"EKUB({a}, {b}) = {math.gcd(a, b)}, demak EKUK({a}, {b}) = ({a}×{b})/{math.gcd(a, b)} = {ans}.",
    )


def _g6_proportion(rng: random.Random) -> Question:
    k = rng.randint(2, 6)
    a = rng.randint(2, 7)
    b = rng.randint(3, 9)
    c = a * k
    ans = b * k
    return _make_question(
        rng, 6, "Proporsiya",
        f"Proporsiyadan x ni toping:\n{a} : {b} = {c} : x",
        f"x = {ans}",
        [f"x = {v}" for v in _int_distractors(rng, ans, [-k, -b, b, k, 2], min_value=1)],
        "Proporsiya asosiy xossasi: chetki hadlar ko'paytmasi o'rta hadlar ko'paytmasiga teng.",
        f"{a}·x = {b}·{c} = {b * c} ⇒ x = {b * c} : {a} = {ans}.",
    )


def _g6_discount(rng: random.Random) -> Question:
    price = rng.choice([50_000, 80_000, 100_000, 120_000, 150_000, 200_000])
    pct = rng.choice([10, 15, 20, 25, 30])
    discount = price * pct // 100
    ans = price - discount
    return _make_question(
        rng, 6, "Foizli masalalar",
        f"Narxi {price:,} so'm bo'lgan kitobga {pct}% chegirma berildi. Yangi narx qancha?".replace(",", " "),
        f"{ans:,} so'm".replace(",", " "),
        [
            f"{discount:,} so'm".replace(",", " "),
            f"{(price + discount):,} so'm".replace(",", " "),
            f"{(ans - 5_000):,} so'm".replace(",", " "),
            f"{(ans + 10_000):,} so'm".replace(",", " "),
        ],
        f"Avval {price:,} so'mning {pct}% ini toping, keyin asosiy narxdan ayiring.".replace(",", " "),
        f"Chegirma: {discount:,} so'm.\nYangi narx: {price:,} - {discount:,} = {ans:,} so'm.".replace(",", " "),
    )


def _g6_circle(rng: random.Random) -> Question:
    r = rng.randint(2, 9)
    if rng.random() < 0.5:
        ans = f"{2 * r}π"
        wrong = [f"{r}π", f"{r * r}π", f"{4 * r}π"]
        return _make_question(
            rng, 6, "Aylana va doira",
            f"Radiusi R = {r} sm bo'lgan aylana uzunligini (π orqali) toping.",
            ans,
            wrong,
            "Aylana uzunligi formulasi: L = 2πR.",
            f"L = 2·π·{r} = {2 * r}π sm.",
        )
    ans = f"{r * r}π"
    wrong = [f"{2 * r}π", f"{r}π", f"{2 * r * r}π"]
    return _make_question(
        rng, 6, "Aylana va doira",
        f"Radiusi R = {r} sm bo'lgan doira yuzini (π orqali) toping.",
        ans,
        wrong,
        "Doira yuzi formulasi: S = πR².",
        f"S = π·{r}² = {r * r}π sm².",
    )


# =============================================================================
# 7-SINF GENERATORLARI
# =============================================================================

def _g7_linear_eq(rng: random.Random) -> Question:
    x = rng.randint(-6, 10)
    a = rng.randint(3, 8)
    c = rng.randint(1, a - 1)
    b = rng.randint(-12, 12)
    d = (a - c) * x + b
    b_str = f"+ {b}" if b >= 0 else f"- {abs(b)}"
    d_str = f"+ {d}" if d >= 0 else f"- {abs(d)}"
    return _make_question(
        rng, 7, "Chiziqli tenglamalar",
        f"Tenglamani yeching:\n{a}x {b_str} = {c}x {d_str}",
        f"x = {x}",
        [f"x = {v}" for v in _int_distractors(rng, x, [-3, -2, -1, 1, 2, 3])],
        "x li hadlarni chapga, sonlarni o'ngga ishoralarini o'zgartirib o'tkazing.",
        f"{a - c}x = {d - b} ⇒ x = {d - b} / {a - c} = {x}.",
    )


def _g7_powers(rng: random.Random) -> Question:
    base = rng.choice(["a", "x", "2", "3"])
    m = rng.randint(2, 6)
    n = rng.randint(2, 5)
    kind = rng.choice(["mul", "div", "pow"])
    if kind == "mul":
        ans = f"{base}^{m + n}"
        return _make_question(
            rng, 7, "Daraja xossalari",
            f"Soddalashtiring: {base}^{m} · {base}^{n}",
            ans,
            [f"{base}^{m * n}", f"{base}^{abs(m - n) + 1}", f"{base}^{m + n + 1}", f"2{base}^{m + n}"],
            "Asoslar bir xil bo'lganda ko'paytirishda daraja ko'rsatkichlari qo'shiladi.",
            f"{base}^{m} · {base}^{n} = {base}^({m}+{n}) = {base}^{m + n}.",
        )
    if kind == "div":
        big = m + n
        ans = f"{base}^{m}"
        return _make_question(
            rng, 7, "Daraja xossalari",
            f"Soddalashtiring: {base}^{big} : {base}^{n}",
            ans,
            [f"{base}^{big + n}", f"{base}^{m + 1}", f"{base}^{n}" if n != m else f"{base}^{m + 2}"],
            "Asoslar bir xil bo'lganda bo'lishda daraja ko'rsatkichlari ayiriladi.",
            f"{base}^{big} : {base}^{n} = {base}^({big}-{n}) = {base}^{m}.",
        )
    ans = f"{base}^{m * n}"
    return _make_question(
        rng, 7, "Daraja xossalari",
        f"Soddalashtiring: ({base}^{m})^{n}",
        ans,
        [f"{base}^{m + n}", f"{base}^{m * n + 1}", f"{base}^{m * n - 1}"],
        "Darajaning darajasini olishda ko'rsatkichlar ko'paytiriladi.",
        f"({base}^{m})^{n} = {base}^({m}·{n}) = {base}^{m * n}.",
    )


def _g7_identities(rng: random.Random) -> Question:
    a = rng.randint(1, 7)
    kind = rng.choice(["sq_plus", "sq_minus", "diff_sq"])
    if kind == "sq_plus":
        ans = f"x² + {2 * a}x + {a * a}"
        wrong = [
            f"x² + {a * a}",
            f"x² + {a}x + {a * a}",
            f"x² - {2 * a}x + {a * a}",
        ]
        return _make_question(
            rng, 7, "Qisqa ko'paytirish formulalari",
            f"Qavsni oching: (x + {a})²",
            ans,
            wrong,
            "Formula: (u + v)² = u² + 2uv + v².",
            f"(x + {a})² = x² + 2·x·{a} + {a}² = {ans}.",
        )
    if kind == "sq_minus":
        ans = f"x² - {2 * a}x + {a * a}"
        wrong = [
            f"x² - {a * a}",
            f"x² + {2 * a}x + {a * a}",
            f"x² - {2 * a}x - {a * a}",
        ]
        return _make_question(
            rng, 7, "Qisqa ko'paytirish formulalari",
            f"Qavsni oching: (x - {a})²",
            ans,
            wrong,
            "Formula: (u - v)² = u² - 2uv + v².",
            f"(x - {a})² = x² - 2·x·{a} + {a}² = {ans}.",
        )
    ans = f"x² - {a * a}"
    wrong = [
        f"x² + {a * a}",
        f"x² - {2 * a}x + {a * a}",
        f"x² - {a}",
    ]
    return _make_question(
        rng, 7, "Qisqa ko'paytirish formulalari",
        f"Ko'paytmani soddalashtiring: (x - {a})(x + {a})",
        ans,
        wrong,
        "Formula: (u - v)(u + v) = u² - v².",
        f"(x - {a})(x + {a}) = x² - {a}² = {ans}.",
    )


def _g7_linear_func(rng: random.Random) -> Question:
    k = rng.choice([-4, -3, -2, 2, 3, 4, 5])
    b = rng.randint(-9, 9)
    x = rng.randint(-4, 6)
    y = k * x + b
    b_str = f"+ {b}" if b >= 0 else f"- {abs(b)}"
    return _make_question(
        rng, 7, "Chiziqli funksiya",
        f"y = {k}x {b_str} funksiyaning x = {x} nuqtadagi qiymatini toping.",
        str(y),
        _int_distractors(rng, y, [-4, -2, -1, 1, 2, 4, k]),
        f"x o'rniga {x} sonini qo'yib hisoblang.",
        f"y({x}) = {k}·({x}) {b_str} = {k * x} {b_str} = {y}.",
    )


def _g7_triangle_angles(rng: random.Random) -> Question:
    a = rng.randint(25, 80)
    b = rng.randint(25, 130 - a)
    c = 180 - a - b
    return _make_question(
        rng, 7, "Uchburchak burchaklari",
        f"Uchburchakning ikkita burchagi {a}° va {b}° ga teng. Uchinchi burchagini toping.",
        f"{c}°",
        [f"{x}°" for x in _int_distractors(rng, c, [-20, -10, -5, 5, 10, 20], min_value=5)],
        "Uchburchak ichki burchaklari yig'indisi 180° ga teng.",
        f"180° - ({a}° + {b}°) = 180° - {a + b}° = {c}°.",
    )


# =============================================================================
# 8-SINF GENERATORLARI
# =============================================================================

def _g8_roots(rng: random.Random) -> Question:
    a = rng.randint(2, 12)
    b = rng.randint(2, 10)
    if rng.random() < 0.5:
        ans = a + b
        return _make_question(
            rng, 8, "Kvadrat ildizlar",
            f"Hisoblang: √{a * a} + √{b * b} = ?",
            str(ans),
            [str(abs(a - b)), str(ans + 2), str(ans - 2), str(round(math.sqrt(a * a + b * b)))],
            "Har bir ildizni alohida hisoblab, keyin qo'shing.",
            f"√{a * a} = {a}, √{b * b} = {b}. Natija: {a} + {b} = {ans}.",
        )
    prod = a * b
    return _make_question(
        rng, 8, "Kvadrat ildizlar",
        f"Hisoblang: √{a * a} · √{b * b} = ?",
        str(prod),
        _int_distractors(rng, prod, [-a, -b, a, b, 2], min_value=1),
        f"√{a * a} va √{b * b} qiymatlarini topib ko'paytiring.",
        f"√{a * a} · √{b * b} = {a} · {b} = {prod}.",
    )


def _g8_quadratic(rng: random.Random) -> Question:
    r1 = rng.randint(-6, 7)
    r2 = rng.randint(-6, 7)
    while r1 == r2:
        r2 = rng.randint(-6, 7)
    b = -(r1 + r2)
    c = r1 * r2
    b_str = f"+ {b}x" if b > 0 else (f"- {abs(b)}x" if b < 0 else "")
    c_str = f"+ {c}" if c > 0 else (f"- {abs(c)}" if c < 0 else "")
    eq = f"x² {b_str} {c_str} = 0".replace("  ", " ").strip()
    if rng.random() < 0.5:
        ans = r1 + r2
        return _make_question(
            rng, 8, "Kvadrat tenglama (Viyet)",
            f"{eq} tenglama ildizlari yig'indisini toping.",
            str(ans),
            [str(-ans), str(c), str(ans + 2), str(ans - 2)],
            "Viyet teoremasi: x₁ + x₂ = -b/a.",
            f"Viyet teoremasiga ko'ra: x₁ + x₂ = {r1 + r2} (ildizlar: {r1} va {r2}).",
        )
    ans = c
    return _make_question(
        rng, 8, "Kvadrat tenglama (Viyet)",
        f"{eq} tenglama ildizlari ko'paytmasini toping.",
        str(ans),
        [str(-ans), str(r1 + r2), str(ans + 2), str(ans - 2)],
        "Viyet teoremasi: x₁ · x₂ = c/a.",
        f"Viyet teoremasiga ko'ra: x₁ · x₂ = {c} (ildizlar: {r1} va {r2}).",
    )


def _g8_pythagoras(rng: random.Random) -> Question:
    triples = [(3, 4, 5), (6, 8, 10), (5, 12, 13), (9, 12, 15), (8, 15, 17), (12, 16, 20)]
    a, b, c = rng.choice(triples)
    if rng.random() < 0.55:
        return _make_question(
            rng, 8, "Pifagor teoremasi",
            f"To'g'ri burchakli uchburchakning katetlari {a} sm va {b} sm. Gipotenuzasini toping.",
            f"{c} sm",
            [f"{x} sm" for x in _int_distractors(rng, c, [-2, -1, 1, 2, 3], min_value=1)],
            "Pifagor teoremasi: c² = a² + b².",
            f"c = √({a}² + {b}²) = √({a * a} + {b * b}) = √{c * c} = {c} sm.",
        )
    return _make_question(
        rng, 8, "Pifagor teoremasi",
        f"To'g'ri burchakli uchburchakning gipotenuzasi {c} sm, bir kateti {a} sm. Ikkinchi katetini toping.",
        f"{b} sm",
        [f"{x} sm" for x in _int_distractors(rng, b, [-2, -1, 1, 2, 3], min_value=1)],
        "Pifagor teoremasi: b² = c² - a².",
        f"b = √({c}² - {a}²) = √({c * c} - {a * a}) = √{b * b} = {b} sm.",
    )


def _g8_system(rng: random.Random) -> Question:
    x = rng.randint(1, 10)
    y = rng.randint(1, 9)
    while x == y:
        y = rng.randint(1, 9)
    s = x + y
    d = x - y
    ask_x = rng.random() < 0.5
    ans = x if ask_x else y
    var = "x" if ask_x else "y"
    return _make_question(
        rng, 8, "Tenglamalar sistemasi",
        f"Sistemadan {var} ni toping:\nx + y = {s}\nx - y = {d}",
        f"{var} = {ans}",
        [f"{var} = {v}" for v in _int_distractors(rng, ans, [-3, -1, 1, 2, 3], min_value=0)],
        "Ikkala tenglamani hadma-had qo'shsangiz y qisqaradi!",
        f"Qo'shish: 2x = {s + d} ⇒ x = {x}.\nKeyin y = {s} - {x} = {y}.",
    )


def _g8_inequality(rng: random.Random) -> Question:
    a = rng.randint(2, 6)
    k = rng.randint(-4, 6)
    b = a * k
    return _make_question(
        rng, 8, "Chiziqli tengsizliklar",
        f"Tengsizlikni yeching: {a}x > {b}",
        f"x > {k}",
        [f"x < {k}", f"x > {-k if k != 0 else k + 1}", f"x ≥ {k + 1}", f"x < {k + 1}"],
        f"Tengsizlikning ikkala tomonini musbat {a} soniga bo'ling.",
        f"{a}x > {b} ⇒ x > {b}/{a} ⇒ x > {k}.",
    )


# =============================================================================
# 9-SINF GENERATORLARI
# =============================================================================

def _g9_arith_prog(rng: random.Random) -> Question:
    a1 = rng.randint(-5, 12)
    d = rng.randint(2, 7)
    n = rng.randint(5, 15)
    if rng.random() < 0.55:
        an = a1 + (n - 1) * d
        return _make_question(
            rng, 9, "Arifmetik progressiya",
            f"Arifmetik progressiyada a₁ = {a1}, d = {d}. a_{n} hadini toping.",
            str(an),
            [str(a1 + n * d), str(an - d), str(an + 2), str(an - 2)],
            "Formula: a_n = a₁ + (n - 1)·d.",
            f"a_{n} = {a1} + ({n} - 1)·{d} = {a1} + {(n - 1) * d} = {an}.",
        )
    n = rng.choice([6, 8, 10])
    an = a1 + (n - 1) * d
    sn = (a1 + an) * n // 2
    return _make_question(
        rng, 9, "Arifmetik progressiya",
        f"Arifmetik progressiyada a₁ = {a1}, d = {d}. Dastlabki {n} ta hadi yig'indisini (S_{n}) toping.",
        str(sn),
        _int_distractors(rng, sn, [-n, -d, d, n, 2 * d]),
        "Formula: S_n = (a₁ + a_n) · n / 2.",
        f"a_{n} = {an}.\nS_{n} = ({a1} + {an})·{n}/2 = {sn}.",
    )


def _g9_geom_prog(rng: random.Random) -> Question:
    b1 = rng.randint(1, 5)
    q = rng.choice([2, 3])
    n = rng.randint(3, 5)
    bn = b1 * (q ** (n - 1))
    return _make_question(
        rng, 9, "Geometrik progressiya",
        f"Geometrik progressiyada b₁ = {b1}, q = {q}. b_{n} hadini toping.",
        str(bn),
        [str(b1 * (q ** n)), str(b1 + (n - 1) * q), str(bn // q if bn >= q else bn + 1), str(bn + q)],
        "Formula: b_n = b₁ · q^(n-1).",
        f"b_{n} = {b1} · {q}^{n - 1} = {b1} · {q ** (n - 1)} = {bn}.",
    )


def _g9_parabola_vertex(rng: random.Random) -> Question:
    x0 = rng.randint(-5, 5)
    a = rng.choice([1, 2, -1])
    b = -2 * a * x0
    c = rng.randint(-6, 8)
    a_str = "" if a == 1 else ("-" if a == -1 else str(a))
    b_str = f"+ {b}x" if b > 0 else (f"- {abs(b)}x" if b < 0 else "")
    c_str = f"+ {c}" if c > 0 else (f"- {abs(c)}" if c < 0 else "")
    expr = f"y = {a_str}x² {b_str} {c_str}".replace("  ", " ").strip()
    return _make_question(
        rng, 9, "Kvadrat funksiya (parabola)",
        f"{expr} parabolaning uchi x₀ koordinatasini toping.",
        f"x₀ = {x0}",
        [f"x₀ = {v}" for v in _int_distractors(rng, x0, [-2 * x0 if x0 != 0 else 2, -2, -1, 1, 2])],
        "Parabola uchi formulasi: x₀ = -b / (2a).",
        f"x₀ = -({b}) / (2·{a}) = {x0}.",
    )


def _g9_trig_values(rng: random.Random) -> Question:
    table = [
        ("sin 30°", "1/2", ["√3/2", "√2/2", "1"], "30° burchak sinusi 1/2 ga teng."),
        ("cos 60°", "1/2", ["√3/2", "√2/2", "0"], "60° burchak kosinusi 1/2 ga teng."),
        ("sin 90°", "1", ["0", "1/2", "√2/2"], "90° burchak sinusi 1 ga teng."),
        ("cos 0°", "1", ["0", "1/2", "-1"], "0° burchak kosinusi 1 ga teng."),
        ("tg 45°", "1", ["0", "√3", "1/2"], "tg 45° = sin 45° / cos 45° = 1."),
        ("sin 60°", "√3/2", ["1/2", "√2/2", "√3"], "60° burchak sinusi √3/2 ga teng."),
        ("cos 45°", "√2/2", ["1/2", "√3/2", "1"], "45° burchak kosinusi √2/2 ga teng."),
        ("ctg 45°", "1", ["0", "√3", "√2/2"], "ctg 45° = cos 45° / sin 45° = 1."),
    ]
    expr, ans, wrong, expl = rng.choice(table)
    return _make_question(
        rng, 9, "Trigonometriya asoslari",
        f"Qiymatini toping: {expr} = ?",
        ans,
        wrong,
        "Asosiy burchaklar (0°, 30°, 45°, 60°, 90°) jadvalini eslang.",
        expl,
    )


def _g9_probability(rng: random.Random) -> Question:
    red = rng.randint(2, 6)
    blue = rng.randint(2, 6)
    total = red + blue
    fr = Fraction(red, total)
    wrong_fr = [
        Fraction(blue, total) if blue != red else Fraction(1, total),
        Fraction(red, blue) if red < blue else Fraction(red + 1, total),
        Fraction(1, 2) if fr != Fraction(1, 2) else Fraction(1, 3),
        Fraction(red, total + 1),
    ]
    return _make_question(
        rng, 9, "Ehtimollik",
        f"Qutida {red} ta qizil va {blue} ta ko'k shar bor. Tasodifiy olingan shar qizil bo'lish ehtimolligini toping.",
        _fmt_frac(fr),
        [_fmt_frac(w) for w in wrong_fr],
        "Klassik ehtimollik: P(A) = qulay hodisalar / jami hodisalar.",
        f"Jami sharlar: {red} + {blue} = {total}.\nP = {red}/{total} = {_fmt_frac(fr)}.",
    )


# =============================================================================
# 10-SINF GENERATORLARI
# =============================================================================

def _g10_logarithm(rng: random.Random) -> Question:
    base = rng.choice([2, 3, 4, 5, 10])
    k = rng.randint(1, 4 if base <= 3 else 3)
    val = base ** k
    return _make_question(
        rng, 10, "Logarifmlar",
        f"Hisoblang: log_{base}({val}) = ?",
        str(k),
        _int_distractors(rng, k, [-2, -1, 1, 2, 3], min_value=0),
        f"{base} ni nechanchi darajaga ko'tarsak {val} hosil bo'ladi?",
        f"{base}^{k} = {val} bo'lgani uchun log_{base}({val}) = {k}.",
    )


def _g10_exp_eq(rng: random.Random) -> Question:
    base = rng.choice([2, 3, 5])
    x = rng.randint(1, 4)
    shift = rng.randint(-2, 3)
    rhs = base ** (x + shift)
    shift_str = f"+ {shift}" if shift > 0 else (f"- {abs(shift)}" if shift < 0 else "")
    exp_str = f"x {shift_str}".strip()
    return _make_question(
        rng, 10, "Ko'rsatkichli tenglama",
        f"Tenglamani yeching: {base}^({exp_str}) = {rhs}",
        f"x = {x}",
        [f"x = {v}" for v in _int_distractors(rng, x, [-2, -1, 1, 2, 3])],
        f"{rhs} ni {base} ning darajasi ko'rinishida yozing.",
        f"{base}^({exp_str}) = {base}^{x + shift} ⇒ {exp_str} = {x + shift} ⇒ x = {x}.",
    )


def _g10_combinatorics(rng: random.Random) -> Question:
    kind = rng.choice(["P", "C", "A"])
    if kind == "P":
        n = rng.randint(3, 6)
        ans = math.factorial(n)
        return _make_question(
            rng, 10, "Kombinatorika",
            f"O'rin almashtirishlar sonini toping: P_{n} = {n}!",
            str(ans),
            [str(n * n), str(math.factorial(n - 1)), str(ans + n), str(ans * 2)],
            "n! = 1 · 2 · 3 · ... · n.",
            f"P_{n} = {n}! = {ans}.",
        )
    if kind == "C":
        n = rng.randint(5, 8)
        k = rng.choice([2, 3])
        ans = math.comb(n, k)
        return _make_question(
            rng, 10, "Kombinatorika",
            f"Kombinatsiyalar sonini toping: C({n}, {k}) = ?",
            str(ans),
            [str(math.perm(n, k)), str(ans + k), str(ans - 1), str(n * k)],
            "Formula: C(n, k) = n! / (k! · (n - k)!).",
            f"C({n}, {k}) = {n}! / ({k}! · {n - k}!) = {ans}.",
        )
    n = rng.randint(4, 7)
    k = 2
    ans = math.perm(n, k)
    return _make_question(
        rng, 10, "Kombinatorika",
        f"O'rinlashtirishlar sonini toping: A({n}, {k}) = ?",
        str(ans),
        [str(math.comb(n, k)), str(n * n), str(ans + n), str(ans - n)],
        "Formula: A(n, k) = n! / (n - k)!.",
        f"A({n}, {k}) = {n} · {n - 1} = {ans}.",
    )


def _g10_trig_identity(rng: random.Random) -> Question:
    items = [
        ("sin²α + cos²α", "1", ["0", "2", "sin 2α"], "Asosiy trigonometrik ayniyat: sin²α + cos²α = 1."),
        ("2 sin α cos α", "sin 2α", ["cos 2α", "2 sin α", "1"], "Ikki burchak sinus formulasi: sin 2α = 2 sin α cos α."),
        ("cos²α - sin²α", "cos 2α", ["sin 2α", "1", "0"], "Ikki burchak kosinus formulasi: cos 2α = cos²α - sin²α."),
        ("sin α / cos α", "tg α", ["ctg α", "1", "sin 2α"], "Tangens ta'rifi: tg α = sin α / cos α."),
        ("tg α · ctg α", "1", ["0", "sin α", "2"], "tg α va ctg α o'zaro teskari funksiyalar: ko'paytmasi 1."),
    ]
    expr, ans, wrong, expl = rng.choice(items)
    return _make_question(
        rng, 10, "Trigonometrik ayniyatlar",
        f"Soddalashtiring: {expr}",
        ans,
        wrong,
        "Asosiy trigonometrik ayniyatlarni eslang.",
        expl,
    )


def _g10_cube(rng: random.Random) -> Question:
    a = rng.randint(2, 7)
    if rng.random() < 0.5:
        ans = a ** 3
        return _make_question(
            rng, 10, "Fazoviy geometriya (kub)",
            f"Qirrasi {a} sm bo'lgan kubning hajmini toping.",
            f"{ans} sm³",
            [f"{6 * a * a} sm³", f"{a * a} sm³", f"{12 * a} sm³"],
            "Kub hajmi: V = a³.",
            f"V = {a}³ = {ans} sm³.",
        )
    ans = 6 * a * a
    return _make_question(
        rng, 10, "Fazoviy geometriya (kub)",
        f"Qirrasi {a} sm bo'lgan kubning to'la sirt yuzini toping.",
        f"{ans} sm²",
        [f"{a ** 3} sm²", f"{4 * a * a} sm²", f"{12 * a} sm²"],
        "Kubning 6 ta kvadrat yoq yuzi bor: S = 6a².",
        f"S = 6 · {a}² = 6 · {a * a} = {ans} sm².",
    )


# =============================================================================
# 11-SINF GENERATORLARI
# =============================================================================

def _g11_derivative(rng: random.Random) -> Question:
    a = rng.randint(1, 5)
    b = rng.randint(-6, 6)
    n = rng.choice([2, 3])
    x0 = rng.randint(-2, 4)
    if n == 2:
        ans = 2 * a * x0 + b
        func = f"f(x) = {a}x²" + (f" + {b}x" if b > 0 else (f" - {abs(b)}x" if b < 0 else ""))
        deriv = f"f'(x) = {2 * a}x" + (f" + {b}" if b > 0 else (f" - {abs(b)}" if b < 0 else ""))
    else:
        ans = 3 * a * x0 * x0 + b
        func = f"f(x) = {a}x³" + (f" + {b}x" if b > 0 else (f" - {abs(b)}x" if b < 0 else ""))
        deriv = f"f'(x) = {3 * a}x²" + (f" + {b}" if b > 0 else (f" - {abs(b)}" if b < 0 else ""))
    return _make_question(
        rng, 11, "Hosila",
        f"{func} funksiyaning x₀ = {x0} nuqtadagi hosilasini toping: f'({x0}) = ?",
        str(ans),
        _int_distractors(rng, ans, [-4, -2, -1, 1, 2, 4]),
        "Qoida: (xⁿ)' = n · xⁿ⁻¹.",
        f"{deriv}\nf'({x0}) = {ans}.",
    )


def _g11_integral(rng: random.Random) -> Question:
    n = rng.choice([1, 2])
    a = rng.randint(0, 2)
    b = a + rng.choice([2, 3] if n == 1 else [1, 2])
    if n == 1:
        k = rng.choice([2, 4, 6])
        ans = (k // 2) * (b * b - a * a)
        return _make_question(
            rng, 11, "Aniq integral",
            f"Aniq integralni hisoblang:\n∫({a} dan {b} gacha) {k}x dx",
            str(ans),
            _int_distractors(rng, ans, [-k, -2, 2, k, 2 * k], min_value=0),
            f"{k}x ning boshlang'ich funksiyasi F(x) = {k // 2}x².",
            f"F({b}) - F({a}) = {k // 2}·{b}² - {k // 2}·{a}² = {ans}.",
        )
    k = 3
    ans = (b ** 3) - (a ** 3)
    return _make_question(
        rng, 11, "Aniq integral",
        f"Aniq integralni hisoblang:\n∫({a} dan {b} gacha) {k}x² dx",
        str(ans),
        _int_distractors(rng, ans, [-6, -3, -1, 1, 3, 6], min_value=0),
        "3x² ning boshlang'ich funksiyasi F(x) = x³.",
        f"F({b}) - F({a}) = {b}³ - {a}³ = {b ** 3} - {a ** 3} = {ans}.",
    )


def _g11_limit(rng: random.Random) -> Question:
    a = rng.randint(2, 8)
    b = rng.randint(1, 5)
    c = rng.randint(1, 7)
    fr = Fraction(a, b)
    return _make_question(
        rng, 11, "Limitlar",
        f"Limitni toping:\nlim(x → ∞) ({a}x² + {c}x) / ({b}x² - 1)",
        _fmt_frac(fr),
        [
            _fmt_frac(Fraction(c, b)) if Fraction(c, b) != fr else _fmt_frac(fr + 1),
            "0",
            "∞",
            _fmt_frac(Fraction(b, a)) if b != a else "2",
        ],
        "Surat va maxrajdagi eng katta daraja (x²) koeffitsientlariga qarang.",
        f"Eng katta darajalar teng bo'lgani uchun limit koeffitsientlar nisbatiga teng: {a}/{b} = {_fmt_frac(fr)}.",
    )


def _g11_log_eq(rng: random.Random) -> Question:
    base = rng.choice([2, 3, 4, 5])
    k = rng.randint(1, 3)
    shift = rng.randint(1, 5)
    val = base ** k
    x = val + shift
    return _make_question(
        rng, 11, "Logarifmik tenglama",
        f"Tenglamani yeching: log_{base}(x - {shift}) = {k}",
        f"x = {x}",
        [f"x = {v}" for v in [val - shift, val, x + shift, x + 2] if v != x],
        f"Ta'rifga ko'ra: x - {shift} = {base}^{k}.",
        f"x - {shift} = {base}^{k} = {val} ⇒ x = {val} + {shift} = {x}.",
    )


def _g11_stereometry(rng: random.Random) -> Question:
    r = rng.randint(2, 5)
    h = rng.randint(3, 8)
    if rng.random() < 0.5:
        ans = f"{r * r * h}π"
        wrong = [f"{2 * r * h}π", f"{r * h}π", f"{r * r * h * 2}π"]
        return _make_question(
            rng, 11, "Stereometriya (silindr/konus)",
            f"Asosining radiusi R = {r}, balandligi H = {h} bo'lgan silindr hajmini toping.",
            ans,
            wrong,
            "Silindr hajmi formulasi: V = πR²H.",
            f"V = π · {r}² · {h} = {r * r * h}π.",
        )
    h = rng.choice([3, 6, 9])
    v_coeff = r * r * h // 3
    ans = f"{v_coeff}π"
    wrong = [f"{r * r * h}π", f"{r * h}π", f"{v_coeff + r}π"]
    return _make_question(
        rng, 11, "Stereometriya (silindr/konus)",
        f"Asosining radiusi R = {r}, balandligi H = {h} bo'lgan konus hajmini toping.",
        ans,
        wrong,
        "Konus hajmi formulasi: V = (1/3)πR²H.",
        f"V = (1/3) · π · {r}² · {h} = {v_coeff}π.",
    )


# =============================================================================
# SINF BO'YICHA GENERATORLAR XARITASI
# =============================================================================

GRADE_GENERATORS: dict[int, list[tuple[str, GeneratorFn]]] = {
    1: [
        ("20 ichida qo'shish/ayirish", _g1_add_sub_20),
        ("O'nliklar bilan amallar", _g1_tens),
        ("Sonlarni taqqoslash", _g1_compare),
        ("Sodda matnli masala", _g1_word_problem),
        ("Ketma-ketlik", _g1_sequence),
    ],
    2: [
        ("100 ichida qo'shish/ayirish", _g2_add_sub_100),
        ("2–5 karra jadvali", _g2_mult_div),
        ("Perimetr", _g2_perimeter),
        ("Vaqt va uzunlik birliklari", _g2_units_time),
        ("Ikki bosqichli masala", _g2_two_step),
    ],
    3: [
        ("To'liq karra jadvali", _g3_full_mult),
        ("1000 ichida amallar", _g3_add_sub_1000),
        ("Amallar tartibi", _g3_order_ops),
        ("Yuz va perimetr", _g3_area),
        ("Oddiy tenglamalar", _g3_simple_eq),
    ],
    4: [
        ("Qoldiqli bo'lish", _g4_remainder),
        ("Tezlik, vaqt, masofa", _g4_speed),
        ("Sonning kasr qismi", _g4_fraction_of_num),
        ("Ko'p xonali sonlar", _g4_multidigit),
        ("O'lchov birliklari", _g4_units),
    ],
    5: [
        ("Oddiy kasrlar", _g5_fractions_add),
        ("O'nli kasrlar", _g5_decimals),
        ("Foizlar", _g5_percent),
        ("Burchaklar", _g5_angles),
        ("Parallelepiped hajmi", _g5_volume),
    ],
    6: [
        ("Manfiy sonlar", _g6_negatives),
        ("EKUB va EKUK", _g6_gcd_lcm),
        ("Proporsiya", _g6_proportion),
        ("Foizli masalalar", _g6_discount),
        ("Aylana va doira", _g6_circle),
    ],
    7: [
        ("Chiziqli tenglamalar", _g7_linear_eq),
        ("Daraja xossalari", _g7_powers),
        ("Qisqa ko'paytirish formulalari", _g7_identities),
        ("Chiziqli funksiya", _g7_linear_func),
        ("Uchburchak burchaklari", _g7_triangle_angles),
    ],
    8: [
        ("Kvadrat ildizlar", _g8_roots),
        ("Kvadrat tenglama (Viyet)", _g8_quadratic),
        ("Pifagor teoremasi", _g8_pythagoras),
        ("Tenglamalar sistemasi", _g8_system),
        ("Chiziqli tengsizliklar", _g8_inequality),
    ],
    9: [
        ("Arifmetik progressiya", _g9_arith_prog),
        ("Geometrik progressiya", _g9_geom_prog),
        ("Kvadrat funksiya (parabola)", _g9_parabola_vertex),
        ("Trigonometriya asoslari", _g9_trig_values),
        ("Ehtimollik", _g9_probability),
    ],
    10: [
        ("Logarifmlar", _g10_logarithm),
        ("Ko'rsatkichli tenglama", _g10_exp_eq),
        ("Kombinatorika", _g10_combinatorics),
        ("Trigonometrik ayniyatlar", _g10_trig_identity),
        ("Fazoviy geometriya (kub)", _g10_cube),
    ],
    11: [
        ("Hosila", _g11_derivative),
        ("Aniq integral", _g11_integral),
        ("Limitlar", _g11_limit),
        ("Logarifmik tenglama", _g11_log_eq),
        ("Stereometriya (silindr/konus)", _g11_stereometry),
    ],
}


def get_grade_topics(grade: int) -> list[str]:
    """Berilgan sinfning mavzular ro'yxatini qaytaradi."""
    if grade not in GRADE_GENERATORS:
        raise ValueError(f"Sinf 1 dan 11 gacha bo'lishi kerak (keldi: {grade})")
    return [name for name, _ in GRADE_GENERATORS[grade]]


def generate_question(
    grade: int,
    topic_index: int | None = None,
    rng: random.Random | None = None,
) -> Question:
    """Berilgan sinf (va ixtiyoriy mavzu indeksi) uchun bitta savol yaratadi."""
    if grade not in GRADE_GENERATORS:
        raise ValueError(f"Sinf 1 dan 11 gacha bo'lishi kerak (keldi: {grade})")
    r = rng or random.Random()
    gens = GRADE_GENERATORS[grade]
    if topic_index is not None:
        if not (0 <= topic_index < len(gens)):
            raise ValueError(f"Noto'g'ri mavzu indeksi: {topic_index}")
        _, fn = gens[topic_index]
        return fn(r)
    _, fn = r.choice(gens)
    return fn(r)


def generate_quiz(
    grade: int,
    count: int = 5,
    topic_index: int | None = None,
    rng: random.Random | None = None,
) -> list[Question]:
    """Berilgan sinf uchun takrorlanmas savollar to'plamini yaratadi."""
    if grade not in GRADE_GENERATORS:
        raise ValueError(f"Sinf 1 dan 11 gacha bo'lishi kerak (keldi: {grade})")
    if count < 1 or count > 30:
        raise ValueError("Savollar soni 1 dan 30 gacha bo'lishi kerak")

    r = rng or random.Random()
    gens = GRADE_GENERATORS[grade]
    questions: list[Question] = []
    seen_texts: set[str] = set()

    # Har xil mavzulardan navbat bilan savol olish (agar mavzu tanlanmagan bo'lsa)
    indices: list[int] = list(range(len(gens)))
    r.shuffle(indices)
    cursor = 0
    attempts = 0
    max_attempts = count * 12

    while len(questions) < count and attempts < max_attempts:
        attempts += 1
        if topic_index is not None:
            q = generate_question(grade, topic_index=topic_index, rng=r)
        else:
            idx = indices[cursor % len(indices)]
            cursor += 1
            if cursor % len(indices) == 0:
                r.shuffle(indices)
            q = gens[idx][1](r)

        if q.text not in seen_texts:
            seen_texts.add(q.text)
            questions.append(q)

    # Agar juda kam noyob matn bo'lsa (masalan bitta nazariy mavzu) to'ldirib qo'yamiz
    while len(questions) < count:
        q = generate_question(grade, topic_index=topic_index, rng=r)
        questions.append(q)

    return questions
