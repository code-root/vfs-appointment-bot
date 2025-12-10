"""إدارة الحسابات المحفوظة"""
import json
import logging
from pathlib import Path
from typing import Dict, Optional, List
from datetime import datetime


ACCOUNTS_FILE = "accounts.json"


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


def save_account(account_data: Dict) -> bool:
    """حفظ حساب جديد في الملف"""
    try:
        accounts = load_accounts()
        
        # التحقق من عدم وجود حساب بنفس الإيميل
        if any(acc.get('email') == account_data.get('email') for acc in accounts):
            logging.warning(f"Account with email {account_data.get('email')} already exists")
            return False
        
        # إضافة تاريخ الإنشاء
        account_data['created_at'] = datetime.now().isoformat()
        
        accounts.append(account_data)
        
        # حفظ الملف
        file_path = Path(ACCOUNTS_FILE)
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(accounts, f, indent=2, ensure_ascii=False)
        
        logging.info(f"Account saved: {account_data.get('email')}")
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

