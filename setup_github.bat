@echo off
chcp 65001 >nul
echo ========================================
echo إعداد Git Repository ورفع المشروع على GitHub
echo ========================================
echo.

REM التحقق من تثبيت Git
git --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Git غير مثبت! يرجى تثبيت Git أولاً
    echo قم بتحميل Git من: https://git-scm.com/download/win
    pause
    exit /b 1
)

echo ✅ Git مثبت
echo.

REM تهيئة Git repository
echo تهيئة Git repository...
git init
if errorlevel 1 (
    echo ❌ فشل تهيئة Git repository
    pause
    exit /b 1
)
echo ✅ تم تهيئة Git repository
echo.

REM إضافة الملفات
echo إضافة الملفات...
git add .
if errorlevel 1 (
    echo ❌ فشل إضافة الملفات
    pause
    exit /b 1
)
echo ✅ تم إضافة الملفات
echo.

REM عمل Commit
echo عمل Commit...
git commit -m "Initial commit: VFS Appointment Bot with GPM and Firefox support"
if errorlevel 1 (
    echo ⚠️ قد لا توجد تغييرات للرفع أو تم عمل commit مسبقاً
)
echo ✅ تم عمل Commit
echo.

REM إضافة Remote Repository
echo إضافة Remote Repository...
git remote add origin https://github.com/code-root/vfs-appointment-bot.git
if errorlevel 1 (
    echo ⚠️ Remote موجود بالفعل، سيتم تحديثه...
    git remote set-url origin https://github.com/code-root/vfs-appointment-bot.git
)
echo ✅ تم إضافة Remote Repository
echo.

REM إنشاء branch main
echo إنشاء branch main...
git branch -M main
echo ✅ تم إنشاء branch main
echo.

REM رفع المشروع
echo ========================================
echo رفع المشروع على GitHub...
echo ========================================
echo.
echo ⚠️ تأكد من:
echo 1. أن Repository موجود على GitHub: https://github.com/code-root/vfs-appointment-bot
echo 2. أن لديك صلاحيات الوصول (Authentication)
echo.
echo جاري الرفع...
echo.

git push -u origin main

if errorlevel 1 (
    echo.
    echo ❌ فشل رفع المشروع
    echo.
    echo حلول محتملة:
    echo 1. تأكد من إنشاء Repository على GitHub أولاً
    echo 2. تأكد من صلاحيات الوصول (Authentication)
    echo 3. جرب استخدام Personal Access Token بدلاً من كلمة المرور
    echo 4. أو استخدم: git push -u origin main --force
    echo.
) else (
    echo.
    echo ✅ تم رفع المشروع بنجاح!
    echo.
    echo يمكنك الآن رؤية المشروع على:
    echo https://github.com/code-root/vfs-appointment-bot
    echo.
)

pause










