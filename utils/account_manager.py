"""إدارة الحسابات المحفوظة"""
import json
import logging
from pathlib import Path
from typing import Dict, Optional, List
from datetime import datetime
import os


# مجلد الحسابات
ACCOUNTS_DIR = Path("accounts")
ACCOUNTS_DIR.mkdir(exist_ok=True)  # إنشاء المجلد إذا لم يكن موجوداً

ACCOUNTS_FILE = ACCOUNTS_DIR / "accounts.json"

# نقل الملفات القديمة إلى المجلد الجديد (إذا كانت موجودة في المجلد الرئيسي)
def _migrate_old_accounts_files():
    """نقل ملفات الحسابات القديمة من المجلد الرئيسي إلى مجلد accounts"""
    try:
        old_accounts_file = Path("accounts.json")
        if old_accounts_file.exists() and not ACCOUNTS_FILE.exists():
            import shutil
            shutil.move(str(old_accounts_file), str(ACCOUNTS_FILE))
            logging.info(f"✅ تم نقل ملف accounts.json إلى مجلد accounts/")
        
        # نقل ملفات accounts_*.json القديمة
        for old_file in Path(".").glob("accounts_*.json"):
            if old_file.is_file():
                new_file = ACCOUNTS_DIR / old_file.name
                if not new_file.exists():
                    import shutil
                    shutil.move(str(old_file), str(new_file))
                    logging.info(f"✅ تم نقل ملف {old_file.name} إلى مجلد accounts/")
    except Exception as e:
        logging.debug(f"خطأ في نقل الملفات القديمة: {e}")

# تنفيذ النقل عند استيراد الوحدة
_migrate_old_accounts_files()


def load_accounts() -> List[Dict]:
    """قراءة الحسابات المحفوظة من الملف"""
    file_path = Path(ACCOUNTS_FILE)
    
    if not file_path.exists():
        return []
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            accounts = json.load(f)
            return accounts if isinstance(accounts, list) else []
    except Exception as e:
        logging.error(f"Failed to load accounts: {e}")
        return []


def save_account(account_data: Dict, session_id: Optional[str] = None) -> bool:
    """حفظ حساب جديد في الملف مع session_id منفصل لكل نافذة/جلسة"""
    try:
        import uuid
        # إنشاء session_id فريد إذا لم يكن موجوداً
        if not session_id:
            session_id = str(uuid.uuid4())[:8]
        
        # إضافة session_id إلى بيانات الحساب
        account_data['session_id'] = session_id
        
        # حفظ في ملف منفصل لكل session داخل مجلد accounts
        session_file = ACCOUNTS_DIR / f"accounts_{session_id}.json"
        
        # قراءة الحسابات الموجودة في ملف الجلسة
        session_accounts = []
        if session_file.exists():
            try:
                with open(session_file, 'r', encoding='utf-8') as f:
                    session_accounts = json.load(f)
                    if not isinstance(session_accounts, list):
                        session_accounts = []
            except Exception as e:
                logging.warning(f"Failed to load session accounts: {e}")
        
        # التحقق من عدم وجود حساب بنفس الإيميل في نفس الجلسة
        if any(acc.get('email') == account_data.get('email') for acc in session_accounts):
            logging.warning(f"Account with email {account_data.get('email')} already exists in session {session_id}")
            return False
        
        # إضافة تاريخ الإنشاء
        account_data['created_at'] = datetime.now().isoformat()
        
        session_accounts.append(account_data)
        
        # حفظ ملف الجلسة
        with open(session_file, 'w', encoding='utf-8') as f:
            json.dump(session_accounts, f, indent=2, ensure_ascii=False)
        
        # أيضاً حفظ في الملف الرئيسي للتوافق مع الكود القديم
        accounts = load_accounts()
        if not any(acc.get('email') == account_data.get('email') and acc.get('session_id') == session_id for acc in accounts):
            accounts.append(account_data)
            file_path = Path(ACCOUNTS_FILE)
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(accounts, f, indent=2, ensure_ascii=False)
        
        logging.info(f"Account saved: {account_data.get('email')} (session: {session_id})")
        return True
    except Exception as e:
        logging.error(f"Failed to save account: {e}")
        return False


def get_account_by_email(email: str) -> Optional[Dict]:
    """الحصول على حساب بواسطة الإيميل"""
    accounts = load_accounts()
    for account in accounts:
        if account.get('email') == email:
            return account
    return None


def get_unused_account() -> Optional[Dict]:
    """الحصول على حساب غير مستخدم (لم يتم تفعيله)"""
    accounts = load_accounts()
    for account in accounts:
        if not account.get('activated', False):
            return account
    return None


def update_account(email: str, updates: Dict) -> bool:
    """تحديث حساب موجود"""
    try:
        accounts = load_accounts()
        for i, account in enumerate(accounts):
            if account.get('email') == email:
                accounts[i].update(updates)
                accounts[i]['updated_at'] = datetime.now().isoformat()
                
                # حفظ التحديث
                file_path = Path(ACCOUNTS_FILE)
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(accounts, f, indent=2, ensure_ascii=False)
                
                logging.info(f"Account {email} updated successfully")
                return True
        
        logging.warning(f"Account {email} not found")
        return False
    except Exception as e:
        logging.error(f"Failed to update account: {e}")
        return False


def get_latest_account(session_id: Optional[str] = None) -> Optional[Dict]:
    """الحصول على آخر حساب تم إنشاؤه (الأحدث) - من نفس الجلسة إذا كان session_id محدداً"""
    if session_id:
        # البحث في ملف الجلسة المحدد داخل مجلد accounts
        session_file = ACCOUNTS_DIR / f"accounts_{session_id}.json"
        if session_file.exists():
            try:
                with open(session_file, 'r', encoding='utf-8') as f:
                    session_accounts = json.load(f)
                    if isinstance(session_accounts, list) and session_accounts:
                        # ترتيب حسب تاريخ الإنشاء (الأحدث أولاً)
                        sorted_accounts = sorted(
                            session_accounts,
                            key=lambda x: x.get('created_at', ''),
                            reverse=True
                        )
                        return sorted_accounts[0] if sorted_accounts else None
            except Exception as e:
                logging.warning(f"Failed to load session accounts: {e}")
    
    # البحث في الملف الرئيسي
    accounts = load_accounts()
    if not accounts:
        return None
    
    # إذا كان session_id محدداً، فلنبحث فقط في حسابات هذه الجلسة
    if session_id:
        session_accounts = [acc for acc in accounts if acc.get('session_id') == session_id]
        if session_accounts:
            sorted_accounts = sorted(
                session_accounts,
                key=lambda x: x.get('created_at', ''),
                reverse=True
            )
            return sorted_accounts[0] if sorted_accounts else None
        return None
    
    # ترتيب الحسابات حسب تاريخ الإنشاء (الأحدث أولاً)
    sorted_accounts = sorted(
        accounts,
        key=lambda x: x.get('created_at', ''),
        reverse=True
    )
    
    return sorted_accounts[0] if sorted_accounts else None

