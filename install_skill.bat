@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ============================================================
echo   CAI DAT SKILL ^& PLUGIN: APP - QUAN LY BAN HANG
echo ============================================================
echo   1. Cai dat Global Skill (Khuyen dung cho Antigravity + Javis)
echo   2. Cai dat tron goi Antigravity Plugin (kem Rules + Logo)
echo.
set /p CHOICE="Chon 1 hoac 2 (Enter = 1): "
if "%CHOICE%"=="2" (
    python tools\install_skill.py --mode plugin
) else (
    python tools\install_skill.py --mode skill
)
pause
