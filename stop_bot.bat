@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "PID_FILE=%~dp0data\bot.pid"
set "SILENT=0"
if /i "%~1"=="--silent" set "SILENT=1"

if exist "%PID_FILE%" (
    for /f "usebackq tokens=*" %%p in ("%PID_FILE%") do (
        taskkill /PID %%p /F >nul 2>&1
    )
    del /f /q "%PID_FILE%" >nul 2>&1
)

powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -in @('python.exe','pythonw.exe') -and $_.CommandLine -like '*math-quiz-bot*bot.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" >nul 2>&1

if "%SILENT%"=="0" (
    echo [OK] Matematika Quiz boti to'xtatildi.
    echo.
    pause
)
