@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ============================================================
echo   DAY REPO 'APP - QUAN LY BAN HANG' LEN GITHUB (1-CLICK)
echo ============================================================
echo.
echo Huong dan nhanh:
echo   1. Mo https://github.com/new va tao 1 repo trong ten: app-quan-ly-ban-hang
echo      (KHONG tick Add README / .gitignore vi repo da co san).
echo   2. Copy duong dan HTTPS cua repo (VD: https://github.com/username/app-quan-ly-ban-hang.git)
echo.
set /p REMOTE_URL="Dan URL GitHub Repo tai day: "
if "%REMOTE_URL%"=="" (
    echo [HUY] Ban chua nhap URL GitHub.
    pause
    exit /b 1
)

git remote remove origin >nul 2>&1
git remote add origin "%REMOTE_URL%"
echo [INFO] Dang day toan bo 57 file len nhanh main (trinh duyet se mo dang nhap GitHub neu chua login)...
git push -u origin main
if errorlevel 1 (
    echo.
    echo [LOI] Day len GitHub chua thanh cong. Kiem tra lai quyen truy cap hoac URL repo.
) else (
    echo.
    echo [THANH CONG] Da day toan bo Repo, Plugin, Skill & Cong cu len GitHub!
)
pause
