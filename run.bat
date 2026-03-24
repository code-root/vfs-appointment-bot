@echo off
REM ========================================
REM VFS Appointment Bot - بوت مواعيد VFS
REM ملف تشغيل البوت على Windows
REM ========================================

REM تعيين الترميز UTF-8 لدعم اللغة العربية
chcp 65001 >nul 2>&1
setlocal enabledelayedexpansion

REM الانتقال إلى مجلد السكريبت
cd /d "%~dp0"

REM ========================================
REM التحقق من وجود Python
REM ========================================
echo.
echo [1/4] التحقق من وجود Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo ❌ خطأ: Python غير مثبت أو غير موجود في PATH
    echo يرجى تثبيت Python من https://www.python.org/downloads/
    echo.
    pause
    exit /b 1
)

for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PYTHON_VERSION=%%i
echo ✓ Python موجود - الإصدار: !PYTHON_VERSION!

REM ========================================
REM التحقق من وجود ملفات المشروع
REM ========================================
echo.
echo [2/4] التحقق من ملفات المشروع...
if not exist "run_vfs_bot.py" (
    echo ❌ خطأ: ملف run_vfs_bot.py غير موجود
    pause
    exit /b 1
)
if not exist "requirements.txt" (
    echo ❌ خطأ: ملف requirements.txt غير موجود
    pause
    exit /b 1
)
if not exist "config" (
    echo ⚠️ تحذير: مجلد config غير موجود
    echo سيتم إنشاء المجلد تلقائياً عند التشغيل
)
echo ✓ جميع الملفات المطلوبة موجودة

REM ========================================
REM التحقق من المكتبات المطلوبة
REM ========================================
echo.
echo [3/4] التحقق من المكتبات المطلوبة...
python -c "import playwright" >nul 2>&1
if errorlevel 1 (
    echo.
    echo ⚠️ بعض المكتبات غير مثبتة
    echo تثبيت المكتبات المطلوبة...
    echo.
    python -m pip install --upgrade pip >nul 2>&1
    pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo ❌ خطأ: فشل تثبيت المكتبات
        pause
        exit /b 1
    )
    echo.
    echo تثبيت متصفح Chromium...
    playwright install chromium
    if errorlevel 1 (
        echo.
        echo ⚠️ تحذير: فشل تثبيت Chromium
        echo يمكنك تثبيته لاحقاً باستخدام: playwright install chromium
    )
) else (
    echo ✓ جميع المكتبات مثبتة
)

REM ========================================
REM تشغيل البوت
REM ========================================
echo.
echo [4/4] بدء تشغيل البوت...
echo.
echo ========================================
echo VFS Appointment Bot - بوت مواعيد VFS
echo ========================================
echo.

REM تعيين متغيرات البيئة لدعم UTF-8
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1

REM تشغيل البوت
python run_vfs_bot.py

REM التحقق من حالة الخروج
if errorlevel 1 (
    echo.
    echo ❌ انتهى البوت بخطأ
) else (
    echo.
    echo ✓ انتهى البوت بنجاح
)

echo.
pause
