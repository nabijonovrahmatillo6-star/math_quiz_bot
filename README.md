# Matematika Quiz Bot (1–11 sinflar)

O'quvchilarga matematikani o'rgatish uchun yaratilgan Telegram Quiz bot.
**Hech qanday tashqi kutubxona (`pip install`) kerak emas** — faqat Python 3 standart kutubxonasi (`urllib.request`, `sqlite3`, `json`, `html`, `random`) yordamida ishlaydi.

## Imkoniyatlari

- **Har bir sinf (1–11) uchun alohida dastur va testlar:**
  - **1-sinf:** 20 ichida qo'shish/ayirish, o'nliklar, taqqoslash, sodda matnli masalalar, ketma-ketlik.
  - **2-sinf:** 100 ichida hisob, 2–5 karra jadvali, perimetr, vaqt/uzunlik birliklari, 2 bosqichli masalalar.
  - **3-sinf:** To'liq karra jadvali, 1000 ichida amallar, amallar tartibi, yuz, oddiy tenglamalar.
  - **4-sinf:** Qoldiqli bo'lish, tezlik/vaqt/masofa, sonning kasr qismi, ko'p xonali sonlar, o'lchov birliklari.
  - **5-sinf:** Oddiy kasrlar, o'nli kasrlar, foizlar, burchaklar, parallelepiped hajmi.
  - **6-sinf:** Manfiy sonlar, EKUB/EKUK, proporsiya, foizli masalalar (chegirma), aylana va doira.
  - **7-sinf:** Chiziqli tenglamalar, daraja xossalari, qisqa ko'paytirish formulalari, chiziqli funksiya, uchburchak burchaklari.
  - **8-sinf:** Kvadrat ildizlar, kvadrat tenglama (Viyet), Pifagor teoremasi, tenglamalar sistemasi, chiziqli tengsizliklar.
  - **9-sinf:** Arifmetik va geometrik progressiyalar, parabola uchi, trigonometriya asoslari, ehtimollik.
  - **10-sinf:** Logarifmlar, ko'rsatkichli tenglama, kombinatorika (`P`, `A`, `C`), trigonometrik ayniyatlar, kub hajmi/sirti.
  - **11-sinf:** Hosila, aniq integral, limitlar, logarifmik tenglama, stereometriya (silindr, konus).
- **O'rgatuvchi format:** Har bir savolda:
  - 4 ta takrorlanmas variant (`A`, `B`, `C`, `D`)
  - `💡 Maslahat` tugmasi (yechish yo'nalishini ko'rsatadi)
  - `📖 Tushuntirish` (javobdan keyin qadam-baqadam yechim)
- **Telegram native Quiz Poll (`/poll`):** Haqiqiy Telegram viktorina ko'rinishida yuboriladi va javoblar bazada hisobga olinadi.
- **XP, daraja, seriya (streak) va reyting:**
  - To'g'ri javob: `+10 XP` (maslahat bilan: `+6 XP`)
  - Ketma-ket 3+ to'g'ri javob: `+2 bonus XP`
  - Sinflar kesimida shaxsiy statistika (`/natija`) va umumiy / sinf reytingi (`/reyting`)
- **SQLite saqlash:** Barcha foydalanuvchilar, natijalar va faol quiz sessiyalar `data/math_quiz_bot.db` da saqlanadi.

## Buyruqlar

| Buyruq | Vazifasi |
| --- | --- |
| `/start` | Botni ishga tushirish va sinf tanlash menyusi |
| `/sinf` | Sinfni tanlash yoki almashtirish (1–11) |
| `/quiz` | Tanlangan sinf bo'yicha 5 ta savollik test |
| `/quiz 8` | To'g'ridan-to'g'ri 8-sinf testini boshlash |
| `/mavzular` | Tanlangan sinf mavzulari bo'yicha alohida test |
| `/poll` | Telegram native Quiz Poll yuborish |
| `/natija` | Shaxsiy statistika, XP va daraja |
| `/reyting` | Eng yaxshi o'quvchilar reytingi |
| `/bekor` | Faol testni bekor qilish |
| `/yordam` | Qo'llanma |

## Ishga tushirish

1. Telegram'da `@BotFather` orqali yangi bot yarating va `BOT_TOKEN` oling.
2. `.env.example` faylidan nusxa olib `.env` yarating:

```powershell
cd C:\vibecoding\Botlar\math-quiz-bot
# .env faylini ochib, BOT_TOKEN=sizning_tokeningiz deb yozing
python bot.py
```

## Avtomatik testlarni ishga tushirish

```powershell
cd C:\vibecoding\Botlar\math-quiz-bot
python -m unittest discover -s tests -p "test_math_quiz_bot.py" -v
```

> **Eslatma:** `.env` va `*.db` fayllari `.gitignore` ga kiritilgan — ularni GitHub'ga yuklamang.
