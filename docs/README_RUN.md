# أوامر تشغيل بوت مواعيد VFS

للدليل الكامل: [README_AR.md](README_AR.md) (عربي) · [README_EN.md](README_EN.md) (English)

## الطريقة الأولى: استخدام ملف التشغيل (الأسهل)

### على Windows:
```bash
run.bat
```
أو انقر نقراً مزدوجاً على ملف `run.bat`

### على Linux/Mac:
```bash
chmod +x run.sh
./run.sh
```

---

## الطريقة الثانية: الأوامر المباشرة

### 1. تثبيت المكتبات المطلوبة (للمرة الأولى فقط):
```bash
pip install -r requirements.txt
playwright install chromium
```

### 2. تشغيل البوت:
```bash
python run_vfs_bot.py
```

أو على Linux/Mac:
```bash
python3 run_vfs_bot.py
```

---

## المتطلبات الأساسية:

1. **Python 3.8 أو أحدث**
   - للتحقق: `python --version`

2. **GPM (GoLogin Profile Manager)** - اختياري
   - يجب تشغيل GPM قبل تشغيل البوت إذا كنت تريد استخدامه
   - العنوان الافتراضي: `http://127.0.0.1:14517`

3. **ملفات الإعدادات:**
   - `config/vfs-credential.ini` - بيانات الاعتماد
   - `config/vfs-url.ini` - روابط VFS
   - `config/gpm.ini` - إعدادات GPM (اختياري)

---

## إعدادات سريعة:

### تعديل البلدان في `run_vfs_bot.py`:
```python
source_country_code = "AE"  # البلد المصدر
destination_country_code = "PT"  # البلد الوجهة
```

### تعديل معاملات الموعد:
```python
appointment_params = {
    "visa_center": "Dubai",
    "visa_category": "Long Term Visa",
    "visa_sub_category": "National Visa (Category D/E) Long Term",
}
```

---

## ملاحظات مهمة:

- ⏱️ مدة الانتظار بين المحاولات: **1-50 ثانية عشوائياً**
- 🔄 البوت يتحقق تلقائياً من **دبي وأبوظبي** عند عدم توفر مواعيد
- 📧 تأكد من إعداد قنوات الإشعارات في `config/notification.ini` (اختياري)
- 🛑 لإيقاف البوت: اضغط `Ctrl+C`

---

## استكشاف الأخطاء:

### خطأ: "Python غير مثبت"
- قم بتثبيت Python من [python.org](https://www.python.org/downloads/)

### خطأ: "ModuleNotFoundError"
- قم بتشغيل: `pip install -r requirements.txt`

### خطأ: "GPM غير متاح"
- تأكد من تشغيل GPM
- أو قم بتعطيل GPM في `config/gpm.ini` بضبط `enabled = False`

---

## سكربتات المساعدة (`scripts/`)

من **جذر المشروع**:

```bash
python scripts/test_gpm_connection.py
python scripts/create_gpm_profile.py
```

راجع أيضاً `docs/README_GPM.md` و`docs/PROFILE_MANAGEMENT_README.md`.

## الدعم:

للمزيد من المساعدة، راجع ملفات الإعدادات في مجلد `config/` ومجلد `docs/`.


















