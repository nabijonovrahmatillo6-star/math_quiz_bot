# Matematika Quiz Botni 24/7 ishlatish qo'llanmasi

## 1-variant: Kompyuterda oynasiz (fon rejimida) ishlatish

Kompyuteringiz yoqilgan paytda oynani yopib qo'ysangiz ham ishlashi uchun:
- **Ishga tushirish:** `start_bot.bat` faylini ikki marta bosing.
- **To'xtatish:** `stop_bot.bat` faylini ikki marta bosing.
- **Loglar:** `data\bot.log`

> **Eslatma:** Kompyuter o'chsa yoki uyqu (sleep) rejimiga o'tsa, bot ham to'xtaydi.

---

## 2-variant: Haqiqiy 24/7 (kompyuter o'chsa ham ishlashi uchun)

Botda **tashqi kutubxona yo'q**, shuning uchun uni istalgan bulut serverga juda oson joylash mumkin.

### A) Railway / Render (eng oson yo'l)

1. `math-quiz-bot` papkasini **GitHub'dagi shaxsiy (private) repozitoriy**ga yuklang (`.env` va `data/` `.gitignore` da bo'lgani uchun yuklanmaydi!).
2. [Railway](https://railway.app) yoki [Render](https://render.com) ga GitHub orqali kiring va shu repozitoriyni ulang.
3. Muhit o'zgaruvchisi (**Environment Variable**) sifatida qo'shing:
   - `BOT_TOKEN` = `@BotFather` dan olgan tokeningiz
4. **Start command:** `python bot.py`
   - Agar **Render Free Web Service** tanlasangiz, `bot.py` `PORT` o'zgaruvchisini ko'rib avtomatik ravishda HTTP health-check serverini ham ishga tushiradi.

### B) Linux VPS (Ubuntu + systemd — eng barqaror 24/7)

Serverga fayllarni yuklab, `/etc/systemd/system/math-quiz-bot.service` faylini yarating:

```ini
[Unit]
Description=Matematika Quiz Telegram Bot
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/math-quiz-bot
ExecStart=/usr/bin/python3 /opt/math-quiz-bot/bot.py
Restart=always
RestartSec=5
EnvironmentFile=/opt/math-quiz-bot/.env

[Install]
WantedBy=multi-user.target
```

Keyin ishga tushiring:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now math-quiz-bot
sudo systemctl status math-quiz-bot
```
