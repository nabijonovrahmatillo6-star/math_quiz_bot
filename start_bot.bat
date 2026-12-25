@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "PYTHONW=C:\Users\LENOVO PC\AppData\Local\Python\bin\pythonw.exe"
set "BOT_SCRIPT=%~dp0bot.py"
set "PID_FILE=%~dp0data\bot.pid"

if not exist "%PYTHONW%" (
    echo XATO: pythonw.exe topilmadi: %PYTHONW%
    pause
    exit /b 1
)

rem Agar oldingi nusxasi ishlayotgan bo'lsa, to'qnashmaslik uchun avval to'xtatamiz
call "%~dp0stop_bot.bat" --silent >nul 2>&1

start "" "%PYTHONW%" "%BOT_SCRIPT%"
timeout /t 2 /nobreak >nul

if exist "%PID_FILE%" (
    echo [OK] Matematika Quiz boti fonda ishga tushdi!
    echo Endi bu oynani bemalol yopishingiz mumkin.
    echo To'xtatish uchun stop_bot.bat faylini bosing.
    echo Loglar: data\bot.log
) else (
    echo [OGOHLANTIRISH] Bot ishga tushgani tasdiqlanmadi.
    echo Xato sababini ko'rish uchun data\bot.log faylini oching.
)
echo.
pause
