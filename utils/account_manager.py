# -*- coding: utf-8 -*-
"""
Account Manager - إدارة الحسابات
يدير حفظ واسترجاع وتحديث الحسابات في ملفات JSON
"""

import json
import os
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional, List, Any


# مجلد الحسابات
ACCOUNTS_DIR = Path("accounts")
ACCOUNTS_DIR.mkdir(exist_ok=True)


def _get_account_file(session_id: str) -> Path:
    """الحصول على مسار ملف الحساب حسب session_id"""
    return ACCOUNTS_DIR / f"accounts_{session_id}.json"


def save_account(account_data: Dict[str, Any], session_id: Optional[str] = None) -> bool:
    """
    حفظ حساب جديد في ملف JSON
    
    Args:
        account_data: بيانات الحساب (email, password, phone_number, dial_code, activated, etc.)
        session_id: معرف الجلسة (إذا لم يُحدد، سيستخدم session_id من account_data)
    
    Returns:
        True إذا نجح الحفظ
    """
    try:
        # استخدام session_id من المعامل أو من account_data
        if session_id is None:
            session_id = account_data.get('session_id')
        
        if not session_id:
            logging.error("❌ session_id مطلوب لحفظ الحساب")
            return False
        
        # إضافة timestamp إذا لم يكن موجوداً
        if 'created_at' not in account_data:
            account_data['created_at'] = datetime.now().isoformat()
        
        # الحصول على مسار الملف
        account_file = _get_account_file(session_id)
        
        # قراءة الحسابات الموجودة أو إنشاء قائمة جديدة
        accounts = []
        if account_file.exists():
            try:
                with open(account_file, 'r', encoding='utf-8') as f:
                    accounts = json.load(f)
                    if not isinstance(accounts, list):
                        accounts = []
            except (json.JSONDecodeError, IOError) as e:
                logging.warning(f"⚠️ خطأ في قراءة ملف الحسابات {account_file}: {e}")
                accounts = []
        
        # إضافة الحساب الجديد
        accounts.append(account_data)
        
        # حفظ الملف
        with open(account_file, 'w', encoding='utf-8') as f:
            json.dump(accounts, f, indent=2, ensure_ascii=False)
        
        logging.info(f"✅ تم حفظ الحساب {account_data.get('email')} في {account_file}")
        return True
        
    except Exception as e:
        logging.error(f"❌ خطأ في حفظ الحساب: {e}")
        return False


def get_latest_account(session_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    الحصول على آخر حساب محفوظ
    
    Args:
        session_id: معرف الجلسة (اختياري) - إذا تم تحديده، سيتم البحث في ملفه فقط
    
    Returns:
        آخر حساب محفوظ أو None إذا لم يوجد
    """
    try:
        if session_id:
            # البحث في ملف session_id المحدد
            account_file = _get_account_file(session_id)
            if account_file.exists():
                try:
                    with open(account_file, 'r', encoding='utf-8') as f:
                        accounts = json.load(f)
                        if isinstance(accounts, list) and accounts:
                            # إرجاع آخر حساب في القائمة
                            return accounts[-1]
                except (json.JSONDecodeError, IOError) as e:
                    logging.warning(f"⚠️ خطأ في قراءة ملف الحسابات {account_file}: {e}")
        else:
            # البحث في جميع الملفات وإرجاع آخر حساب
            latest_account = None
            latest_time = None
            
            for account_file in ACCOUNTS_DIR.glob("accounts_*.json"):
                try:
                    with open(account_file, 'r', encoding='utf-8') as f:
                        accounts = json.load(f)
                        if isinstance(accounts, list):
                            for account in accounts:
                                created_at = account.get('created_at')
                                if created_at:
                                    try:
                                        account_time = datetime.fromisoformat(created_at)
                                        if latest_time is None or account_time > latest_time:
                                            latest_time = account_time
                                            latest_account = account
                                    except ValueError:
                                        pass
                except (json.JSONDecodeError, IOError):
                    continue
            
            if latest_account:
                return latest_account
        
        return None
        
    except Exception as e:
        logging.error(f"❌ خطأ في الحصول على آخر حساب: {e}")
        return None


def get_unused_account() -> Optional[Dict[str, Any]]:
    """
    الحصول على حساب غير مستخدم (غير مفعّل)
    
    Returns:
        حساب غير مستخدم أو None إذا لم يوجد
    """
    try:
        for account_file in ACCOUNTS_DIR.glob("accounts_*.json"):
            try:
                with open(account_file, 'r', encoding='utf-8') as f:
                    accounts = json.load(f)
                    if isinstance(accounts, list):
                        # البحث عن حساب غير مفعّل
                        for account in accounts:
                            if not account.get('activated', False):
                                return account
            except (json.JSONDecodeError, IOError):
                continue
        
        return None
        
    except Exception as e:
        logging.error(f"❌ خطأ في الحصول على حساب غير مستخدم: {e}")
        return None


def update_account(email: str, updates: Dict[str, Any]) -> bool:
    """
    تحديث حساب موجود
    
    Args:
        email: البريد الإلكتروني للحساب المراد تحديثه
        updates: القيم المراد تحديثها
    
    Returns:
        True إذا نجح التحديث
    """
    try:
        # البحث في جميع الملفات
        for account_file in ACCOUNTS_DIR.glob("accounts_*.json"):
            try:
                with open(account_file, 'r', encoding='utf-8') as f:
                    accounts = json.load(f)
                
                if not isinstance(accounts, list):
                    continue
                
                # البحث عن الحساب وتحديثه
                updated = False
                for account in accounts:
                    if account.get('email') == email:
                        account.update(updates)
                        updated = True
                        break
                
                # حفظ الملف إذا تم التحديث
                if updated:
                    with open(account_file, 'w', encoding='utf-8') as f:
                        json.dump(accounts, f, indent=2, ensure_ascii=False)
                    logging.info(f"✅ تم تحديث الحساب {email}")
                    return True
                    
            except (json.JSONDecodeError, IOError) as e:
                logging.warning(f"⚠️ خطأ في قراءة/كتابة ملف الحسابات {account_file}: {e}")
                continue
        
        logging.warning(f"⚠️ لم يتم العثور على الحساب {email} للتحديث")
        return False
        
    except Exception as e:
        logging.error(f"❌ خطأ في تحديث الحساب: {e}")
        return False


def get_all_accounts() -> List[Dict[str, Any]]:
    """
    الحصول على جميع الحسابات
    
    Returns:
        قائمة بجميع الحسابات
    """
    try:
        all_accounts = []
        
        for account_file in ACCOUNTS_DIR.glob("accounts_*.json"):
            try:
                with open(account_file, 'r', encoding='utf-8') as f:
                    accounts = json.load(f)
                    if isinstance(accounts, list):
                        all_accounts.extend(accounts)
            except (json.JSONDecodeError, IOError):
                continue
        
        return all_accounts
        
    except Exception as e:
        logging.error(f"❌ خطأ في الحصول على جميع الحسابات: {e}")
        return []
