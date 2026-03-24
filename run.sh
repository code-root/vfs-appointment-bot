#!/bin/bash

echo "========================================"
echo "VFS Appointment Bot - بوت مواعيد VFS"
echo "========================================"
echo ""

# التحقق من وجود Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python غير مثبت! يرجى تثبيت Python أولاً"
    exit 1
fi

# التحقق من تثبيت المكتبات
echo "التحقق من المكتبات المطلوبة..."
if ! python3 -c "import playwright" &> /dev/null; then
    echo "تثبيت المكتبات المطلوبة..."
    pip3 install -r requirements.txt
    playwright install chromium
fi

# تشغيل البوت
echo ""
echo "🚀 بدء تشغيل البوت..."
echo ""
python3 run_vfs_bot.py


















