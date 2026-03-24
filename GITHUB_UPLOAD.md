# تعليمات رفع المشروع على GitHub

## الخطوات المطلوبة:

### 1. تثبيت Git (إذا لم يكن مثبتاً)
- قم بتحميل Git من: https://git-scm.com/download/win
- أو استخدم: `winget install Git.Git`

### 2. تهيئة Git Repository

افتح PowerShell أو Command Prompt في مجلد المشروع وقم بتنفيذ:

```bash
# تهيئة Git repository
git init

# إضافة جميع الملفات
git add .

# عمل commit أولي
git commit -m "Initial commit: VFS Appointment Bot with GPM and Firefox support"

# إضافة remote repository (استبدل YOUR_USERNAME و YOUR_REPO_NAME)
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git

# رفع المشروع
git branch -M main
git push -u origin main
```

### 3. إنشاء Repository جديد على GitHub

1. اذهب إلى https://github.com
2. اضغط على زر "+" في الأعلى واختر "New repository"
3. أدخل اسم المشروع (مثلاً: `vfs-appointment-bot`)
4. اختر Public أو Private
5. **لا** تضع علامة على "Initialize this repository with a README"
6. اضغط "Create repository"
7. انسخ رابط الـ repository (مثلاً: `https://github.com/YOUR_USERNAME/vfs-appointment-bot.git`)

### 4. ربط المشروع بالـ Repository

```bash
# استبدل الرابط برابط repository الخاص بك
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git

# رفع المشروع
git push -u origin main
```

### 5. إذا كان لديك repository موجود بالفعل

```bash
# إضافة remote
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git

# رفع المشروع
git push -u origin main
```

## ملاحظات مهمة:

- تم إنشاء ملف `.gitignore` لتجاهل الملفات الحساسة مثل:
  - `config/vfs-credential.ini` (بيانات الدخول)
  - `config/gpm.ini` (إعدادات GPM)
  - `accounts.json` (حسابات)
  - `*.log` (ملفات السجلات)

- **لا ترفع الملفات الحساسة** مثل:
  - كلمات المرور
  - API keys
  - بيانات الحسابات الشخصية

## إذا واجهت مشاكل:

### خطأ: "remote origin already exists"
```bash
git remote remove origin
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
```

### خطأ: "failed to push some refs"
```bash
git pull origin main --allow-unrelated-histories
git push -u origin main
```

### خطأ: "authentication failed"
- استخدم Personal Access Token بدلاً من كلمة المرور
- أو استخدم GitHub Desktop










