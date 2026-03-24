# سكريبت رفع المشروع على GitHub
# استخدم: .\upload_to_github.ps1

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "رفع المشروع على GitHub" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# التحقق من تثبيت Git
Write-Host "التحقق من تثبيت Git..." -ForegroundColor Yellow
try {
    $gitVersion = git --version
    Write-Host "✅ Git مثبت: $gitVersion" -ForegroundColor Green
} catch {
    Write-Host "❌ Git غير مثبت!" -ForegroundColor Red
    Write-Host "يرجى تثبيت Git من: https://git-scm.com/download/win" -ForegroundColor Yellow
    exit 1
}

# التحقق من وجود repository
Write-Host ""
Write-Host "التحقق من وجود Git repository..." -ForegroundColor Yellow
if (Test-Path .git) {
    Write-Host "✅ Git repository موجود" -ForegroundColor Green
} else {
    Write-Host "تهيئة Git repository..." -ForegroundColor Yellow
    git init
    Write-Host "✅ تم تهيئة Git repository" -ForegroundColor Green
}

# إضافة الملفات
Write-Host ""
Write-Host "إضافة الملفات..." -ForegroundColor Yellow
git add .
Write-Host "✅ تم إضافة الملفات" -ForegroundColor Green

# التحقق من وجود تغييرات
$status = git status --porcelain
if (-not $status) {
    Write-Host "⚠️ لا توجد تغييرات للرفع" -ForegroundColor Yellow
    $continue = Read-Host "هل تريد المتابعة؟ (y/n)"
    if ($continue -ne "y") {
        exit 0
    }
}

# عمل Commit
Write-Host ""
Write-Host "عمل Commit..." -ForegroundColor Yellow
$commitMessage = Read-Host "أدخل رسالة Commit (أو اضغط Enter للاستخدام الافتراضي)"
if ([string]::IsNullOrWhiteSpace($commitMessage)) {
    $commitMessage = "Initial commit: VFS Appointment Bot with GPM and Firefox support"
}
git commit -m $commitMessage
Write-Host "✅ تم عمل Commit" -ForegroundColor Green

# إضافة Remote Repository
Write-Host ""
Write-Host "إعداد Remote Repository..." -ForegroundColor Yellow
$repoUrl = Read-Host "أدخل رابط GitHub Repository (مثال: https://github.com/username/repo-name.git)"

if ([string]::IsNullOrWhiteSpace($repoUrl)) {
    Write-Host "❌ يجب إدخال رابط Repository" -ForegroundColor Red
    exit 1
}

# التحقق من وجود remote
$existingRemote = git remote get-url origin 2>$null
if ($existingRemote) {
    Write-Host "⚠️ Remote موجود بالفعل: $existingRemote" -ForegroundColor Yellow
    $update = Read-Host "هل تريد تحديثه؟ (y/n)"
    if ($update -eq "y") {
        git remote set-url origin $repoUrl
        Write-Host "✅ تم تحديث Remote" -ForegroundColor Green
    }
} else {
    git remote add origin $repoUrl
    Write-Host "✅ تم إضافة Remote Repository" -ForegroundColor Green
}

# رفع المشروع
Write-Host ""
Write-Host "رفع المشروع على GitHub..." -ForegroundColor Yellow
Write-Host "هذا قد يستغرق بضع دقائق..." -ForegroundColor Yellow

# إنشاء branch main إذا لم يكن موجوداً
$currentBranch = git branch --show-current
if (-not $currentBranch) {
    git branch -M main
}

# رفع المشروع
try {
    git push -u origin main
    Write-Host ""
    Write-Host "✅ تم رفع المشروع بنجاح!" -ForegroundColor Green
    Write-Host "يمكنك الآن رؤية المشروع على: $repoUrl" -ForegroundColor Cyan
} catch {
    Write-Host ""
    Write-Host "❌ فشل رفع المشروع" -ForegroundColor Red
    Write-Host "الخطأ: $_" -ForegroundColor Red
    Write-Host ""
    Write-Host "حلول محتملة:" -ForegroundColor Yellow
    Write-Host "1. تأكد من صحة رابط Repository" -ForegroundColor Yellow
    Write-Host "2. تأكد من أن Repository موجود على GitHub" -ForegroundColor Yellow
    Write-Host "3. تأكد من صلاحيات الوصول (Authentication)" -ForegroundColor Yellow
    Write-Host "4. جرب: git push -u origin main --force" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "اكتمل!" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan










