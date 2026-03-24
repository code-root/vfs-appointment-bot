# VFS Appointment Bot - بوت مواعيد VFS

بوت تلقائي للتحقق من مواعيد VFS وحجز المواعيد المتاحة تلقائياً.

## المميزات

- ✅ دعم متعدد البلدان (ألمانيا، إيطاليا، البرتغال)
- ✅ دعم GPM (GoLogin Profile Manager) مع Firefox و Chromium
- ✅ إشعارات تلقائية عبر Telegram, Email, Twilio
- ✅ إدارة تلقائية للبروفايلات والبروكسيات
- ✅ واجهة سهلة الاستخدام

## المتطلبات

- Python 3.8 أو أحدث
- GPM (GoLogin Profile Manager) - اختياري
- حساب VFS Global

## التثبيت

### 1. استنساخ المشروع

```bash
git clone https://github.com/YOUR_USERNAME/vfs-appointment-bot.git
cd vfs-appointment-bot
```

### 2. تثبيت المكتبات المطلوبة

```bash
pip install -r requirements.txt
playwright install chromium firefox
```

### 3. إعداد الملفات

انسخ ملفات الإعدادات من الأمثلة:

```bash
# Windows
copy config_gpm_example.ini config\gpm.ini

# Linux/Mac
cp config_gpm_example.ini config/gpm.ini
```

قم بتعديل الملفات في مجلد `config/`:
- `vfs-credential.ini` - بيانات الدخول
- `gpm.ini` - إعدادات GPM (اختياري)
- `notification.ini` - إعدادات الإشعارات

## الاستخدام

### تشغيل البوت

```bash
# Windows
run.bat

# Linux/Mac
python run_vfs_bot.py
```

### مع GPM

1. شغّل GPM
2. أنشئ بروفايل جديد:
   ```bash
   python create_gpm_profile.py
   ```
3. حدّث `config/gpm.ini` بإضافة `profile_id`
4. شغّل البوت

## الإعدادات

### إعداد GPM

راجع [README_GPM.md](README_GPM.md) للتفاصيل الكاملة.

### إعداد الإشعارات

راجع `config/notification.ini` لإعداد:
- Telegram Bot
- Email
- Twilio SMS

## البلدان المدعومة

- 🇩🇪 ألمانيا (DE)
- 🇮🇹 إيطاليا (IT)
- 🇵🇹 البرتغال (PT)

## التحسينات الأخيرة

- ✅ دمج وتبسيط كود الاتصال بـ GPM
- ✅ تحسين دعم Firefox مع CDP
- ✅ تحسين استخراج المنافذ من GPM API
- ✅ تقليل الكود بأكثر من 300 سطر
- ✅ تحسين الأداء والموثوقية

## المساهمة

نرحب بالمساهمات! يرجى:
1. عمل Fork للمشروع
2. إنشاء branch جديد (`git checkout -b feature/AmazingFeature`)
3. عمل Commit للتغييرات (`git commit -m 'Add some AmazingFeature'`)
4. رفع التغييرات (`git push origin feature/AmazingFeature`)
5. فتح Pull Request

## الترخيص

هذا المشروع مفتوح المصدر.

## الدعم

إذا واجهت أي مشاكل:
1. راجع ملفات README في المشروع
2. افتح Issue على GitHub
3. راجع السجلات في `app.log`

## شكر خاص

- GoLogin Profile Manager (GPM)
- Playwright
- جميع المساهمين










