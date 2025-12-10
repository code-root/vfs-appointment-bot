@echo off
chcp 65001 >nul
echo ========================================
echo VFS Appointment Bot - بوت مواعيد VFS
echo ========================================
echo.

REM التحقق من وجود Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python غير مثبت! يرجى تثبيت Python أولاً
    pause
    exit /b 1
)

REM التحقق من تثبيت المكتبات
echo التحقق من المكتبات المطلوبة...
python -c "import playwright" >nul 2>&1
if errorlevel 1 (
    echo تثبيت المكتبات المطلوبة...
    pip install -r requirements.txt
    playwright install chromium
)

REM تشغيل البوت
echo.
echo 🚀 بدء تشغيل البوت...
echo.
python run_vfs_bot.py

pause




