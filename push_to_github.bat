@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ============================================================
echo   DAY REPO 'APP - QUAN LY BAN HANG' LEN GITHUB (1-CLICK)
echo ============================================================
echo.
echo Mac dinh: https://github.com/dinhnamnet-agent/app-quan-ly-ban-hang.git
echo (Nhan Enter de dung mac dinh, hoac dan URL repo khac)
echo.
set "REMOTE_URL=https://github.com/dinhnamnet-agent/app-quan-ly-ban-hang.git"
set /p REMOTE_URL="Dan URL GitHub Repo [Enter = mac dinh]: "

git remote remove origin >nul 2>&1
git remote add origin "%REMOTE_URL%"
echo [INFO] Dang day toan bo Repo len nhanh main (trinh duyet se mo dang nhap GitHub neu chua login)...
git push -u origin main
if errorlevel 1 (
    echo.
    echo [LOI] Day len GitHub chua thanh cong. Kiem tra lai quyen truy cap hoac URL repo.
) else (
    echo.
    echo [THANH CONG] Da day toan bo Repo, Plugin, Skill & Cong cu len GitHub!
)
pause
