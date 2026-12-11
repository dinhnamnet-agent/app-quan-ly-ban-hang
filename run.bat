@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ============================================================
echo   SALESCORE LOCAL - QUAN LY BAN HANG, CRM ^& MARKETING (SQLite)
echo ============================================================

where python >nul 2>&1
if errorlevel 1 (
    echo [LOI] Khong tim thay Python 3.11+ trong PATH.
    echo Vui long cai dat Python 3.11+ tai https://www.python.org/downloads/
    pause
    exit /b 1
)

python -c "import fastapi, uvicorn, openpyxl, multipart" >nul 2>&1
if errorlevel 1 (
    echo [INFO] Dang cai dat cac thu vien can thiet tu requirements.txt...
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [LOI] Khong the cai dat thu vien. Kiem tra ket noi mang.
        pause
        exit /b 1
    )
)

echo [INFO] Khoi tao CSDL SQLite va mo trinh duyet tai http://127.0.0.1:8000 ...
python run.py
pause
