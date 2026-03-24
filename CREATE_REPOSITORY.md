# إنشاء Repository جديد على GitHub

## الخطأ: "Repository not found"

هذا يعني أن الـ repository غير موجود على GitHub. يجب إنشاؤه أولاً.

## خطوات إنشاء Repository:

### 1. اذهب إلى GitHub

افتح المتصفح واذهب إلى:
- https://github.com/code-root
- أو https://github.com/new

### 2. إنشاء Repository جديد

1. اضغط على زر **"+"** في الزاوية اليمنى العليا
2. اختر **"New repository"**

### 3. إعدادات Repository

- **Repository name**: `vfs-appointment-bot`
- **Description**: (اختياري) VFS Appointment Bot with GPM and Firefox support
- **Visibility**: 
  - ✅ **Public** (يمكن للجميع رؤيته)
  - أو **Private** (خاص بك فقط)
- **⚠️ مهم**: **لا تضع علامة** على:
  - ❌ Add a README file
  - ❌ Add .gitignore
  - ❌ Choose a license

### 4. إنشاء Repository

اضغط على زر **"Create repository"**

### 5. بعد الإنشاء

GitHub سيعرض لك الأوامر، لكن **لا تحتاجها** لأنك قمت بكل شيء محلياً.

## بعد إنشاء Repository:

ارجع إلى VS Code أو Terminal وقم بتنفيذ:

```bash
git push -u origin main
```

## إذا استمر الخطأ:

### التحقق من اسم المستخدم:

```bash
# عرض إعدادات Remote
git remote -v

# إذا كان الرابط خاطئاً، قم بتحديثه:
git remote set-url origin https://github.com/code-root/vfs-appointment-bot.git
```

### التحقق من Authentication:

إذا طُلب منك اسم المستخدم وكلمة المرور:

1. **استخدم Personal Access Token** بدلاً من كلمة المرور:
   - اذهب إلى: https://github.com/settings/tokens
   - اضغط "Generate new token (classic)"
   - اختر الصلاحيات: `repo` (كل الصلاحيات)
   - انسخ الـ Token واستخدمه ككلمة مرور

2. **أو استخدم GitHub Desktop**:
   - قم بتحميل GitHub Desktop
   - سهل الاستخدام ولا يحتاج إلى إعدادات معقدة

## رابط Repository المتوقع:

بعد الإنشاء، يجب أن يكون الرابط:
```
https://github.com/code-root/vfs-appointment-bot
```

## ملاحظات:

- تأكد من أن اسم المستخدم `code-root` صحيح
- تأكد من أن لديك صلاحيات إنشاء repositories في هذا الحساب
- إذا كان الحساب منظمة (Organization)، قد تحتاج إلى صلاحيات خاصة










