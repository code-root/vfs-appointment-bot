"""
مدير البروفايلات - تتبع البروفايلات المستخدمة
"""
import json
import logging
from pathlib import Path
from typing import List, Optional, Set
import requests

PROFILES_TRACKING_FILE = "used_profiles.json"

def load_used_profiles() -> Set[str]:
    """تحميل قائمة البروفايلات المستخدمة"""
    tracking_file = Path(PROFILES_TRACKING_FILE)
    if tracking_file.exists():
        try:
            with open(tracking_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return set(data.get("used_profiles", []))
        except Exception as e:
            logging.debug(f"Error loading used profiles: {e}")
    return set()

def save_used_profiles(used_profiles: Set[str]) -> None:
    """حفظ قائمة البروفايلات المستخدمة"""
    tracking_file = Path(PROFILES_TRACKING_FILE)
    try:
        # التأكد من إنشاء المجلد إذا لم يكن موجوداً
        tracking_file.parent.mkdir(parents=True, exist_ok=True)
        
        # تحويل Set إلى list مرتب
        profiles_list = sorted(list(used_profiles))
        
        data = {
            "used_profiles": profiles_list,
            "total_used": len(profiles_list)
        }
        
        with open(tracking_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        logging.info(f"✅ Saved {len(profiles_list)} used profiles to {tracking_file}")
        logging.debug(f"File path: {tracking_file.absolute()}")
    except Exception as e:
        logging.error(f"❌ Error saving used profiles: {e}")
        import traceback
        logging.error(traceback.format_exc())

def mark_profile_as_used(profile_id: str) -> None:
    """تحديد بروفايل كمستخدم"""
    if not profile_id or str(profile_id).strip() == "":
        logging.warning("⚠️ Cannot mark empty profile_id as used")
        return
    
    used_profiles = load_used_profiles()
    profile_id_str = str(profile_id).strip()
    
    if profile_id_str in used_profiles:
        logging.debug(f"Profile {profile_id_str} already marked as used")
        return
    
    used_profiles.add(profile_id_str)
    save_used_profiles(used_profiles)
    logging.info(f"✅ Marked profile {profile_id_str} as used (Total: {len(used_profiles)})")

def get_group_id_by_name(gpm_url: str, group_name: str) -> Optional[int]:
    """
    الحصول على group_id من اسم المجموعة
    
    Args:
        gpm_url: عنوان GPM API
        group_name: اسم المجموعة
        
    Returns:
        group_id أو None إذا لم يوجد
    """
    try:
        # محاولة الحصول على قائمة المجموعات
        endpoints = [
            "/api/v3/groups",
            "/api/v3/profile-groups",
        ]
        
        for endpoint in endpoints:
            try:
                response = requests.get(f"{gpm_url}{endpoint}", timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    groups = []
                    if isinstance(data, dict) and data.get("success", False):
                        groups = data.get("data", [])
                    elif isinstance(data, list):
                        groups = data
                    
                    for group in groups:
                        if isinstance(group, dict):
                            g_name = group.get("name") or group.get("group_name")
                            g_id = group.get("id") or group.get("group_id")
                            if g_name == group_name and g_id:
                                logging.debug(f"Found group_id {g_id} for group '{group_name}'")
                                return int(g_id)
            except Exception:
                continue
        
        # إذا لم نجد المجموعة، جرب البحث في البروفايلات
        response = requests.get(f"{gpm_url}/api/v3/profiles", params={"per_page": 1000}, timeout=30)
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, dict) and data.get("success", False):
                profiles = data.get("data", [])
                if isinstance(profiles, list):
                    for profile in profiles:
                        if isinstance(profile, dict):
                            # البحث عن بروفايل يحتوي على الاسم في name
                            profile_name = profile.get("name", "")
                            if group_name.lower() in profile_name.lower():
                                group_id = profile.get("group_id")
                                if group_id:
                                    logging.debug(f"Found group_id {group_id} from profile name '{profile_name}'")
                                    return int(group_id)
    except Exception as e:
        logging.debug(f"Error getting group_id: {e}")
    
    logging.warning(f"⚠️ Could not find group_id for group '{group_name}'")
    return None

def get_profiles_from_group(gpm_url: str, group_name: str = "VFS_Bot") -> List[str]:
    """
    الحصول على قائمة بروفايلات من مجموعة محددة
    
    Args:
        gpm_url: عنوان GPM API
        group_name: اسم المجموعة أو group_id (رقم)
        
    Returns:
        قائمة بمعرفات البروفايلات
    """
    try:
        # التحقق من أن group_name هو رقم (group_id) أو اسم
        group_id = None
        if isinstance(group_name, str) and group_name.isdigit():
            # إذا كان group_name رقم، استخدمه مباشرة كـ group_id
            group_id = int(group_name)
            logging.info(f"Using group_id directly: {group_id}")
        else:
            # محاولة الحصول على group_id من اسم المجموعة
            group_id = get_group_id_by_name(gpm_url, group_name)
        
        # محاولة استخدام group_id في API مباشرة (الطريقة الموصى بها حسب الوثائق)
        if group_id:
            try:
                # استخدام group_id كمعامل في API
                response = requests.get(
                    f"{gpm_url}/api/v3/profiles",
                    params={"group_id": group_id, "per_page": 1000},
                    timeout=30
                )
                if response.status_code == 200:
                    data = response.json()
                    if isinstance(data, dict) and data.get("success", False):
                        profiles = data.get("data", [])
                        if isinstance(profiles, list) and profiles:
                            group_profiles = []
                            for profile in profiles:
                                if isinstance(profile, dict):
                                    profile_id = str(profile.get("id") or profile.get("profile_id") or "")
                                    if profile_id and profile_id != "None":
                                        group_profiles.append(profile_id)
                            
                            if group_profiles:
                                logging.info(f"✅ Found {len(group_profiles)} profiles using group_id={group_id}")
                                return group_profiles
            except Exception as e:
                logging.debug(f"Error using group_id parameter: {e}")
        
        # إذا فشل استخدام group_id، جرب الطريقة القديمة (الحصول على جميع البروفايلات والتصفية)
        response = requests.get(f"{gpm_url}/api/v3/profiles", params={"per_page": 1000}, timeout=30)
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, dict) and data.get("success", False):
                profiles = data.get("data", [])
                if isinstance(profiles, list):
                    group_profiles = []
                    for profile in profiles:
                        if isinstance(profile, dict):
                            # محاولة التصفية حسب group_id أو الاسم
                            profile_group_id = profile.get("group_id")
                            profile_name = profile.get("name", "")
                            
                            # التصفية حسب group_id أو group_name أو الاسم
                            matches = False
                            
                            # التصفية حسب group_id إذا كان متاحاً
                            if group_id and profile_group_id:
                                try:
                                    if int(profile_group_id) == int(group_id):
                                        matches = True
                                except (ValueError, TypeError):
                                    pass
                            
                            # التصفية حسب الاسم (إذا كان اسم البروفايل يحتوي على اسم المجموعة)
                            if not matches and isinstance(group_name, str) and group_name.lower() in profile_name.lower():
                                matches = True
                            
                            if matches:
                                profile_id = str(profile.get("id") or profile.get("profile_id") or "")
                                if profile_id and profile_id != "None":
                                    group_profiles.append(profile_id)
                    
                    if group_profiles:
                        logging.info(f"✅ Found {len(group_profiles)} profiles in group '{group_name}' (group_id: {group_id})")
                    return group_profiles
    except Exception as e:
        logging.error(f"❌ Error getting profiles from group: {e}")
        import traceback
        logging.debug(traceback.format_exc())
    
    return []

def cleanup_used_profiles(gpm_url: str, group_name: str = "VFS_Bot") -> None:
    """
    تنظيف البروفايلات المستخدمة التي لم تعد موجودة في GPM
    
    Args:
        gpm_url: عنوان GPM API
        group_name: اسم المجموعة أو group_id
    """
    try:
        used_profiles = load_used_profiles()
        all_profiles = get_profiles_from_group(gpm_url, group_name)
        all_profiles_set = set(all_profiles)
        
        # إزالة البروفايلات التي لم تعد موجودة
        cleaned_profiles = {p for p in used_profiles if p in all_profiles_set}
        removed_count = len(used_profiles) - len(cleaned_profiles)
        
        if removed_count > 0:
            save_used_profiles(cleaned_profiles)
            logging.info(f"🧹 Cleaned {removed_count} non-existent profiles from used_profiles.json")
    except Exception as e:
        logging.debug(f"Error cleaning used profiles: {e}")

def get_unused_profile_from_group(gpm_url: str, group_name: str = "VFS_Bot") -> Optional[str]:
    """
    الحصول على بروفايل غير مستخدم من مجموعة محددة
    
    Args:
        gpm_url: عنوان GPM API
        group_name: اسم المجموعة أو group_id (رقم)
        
    Returns:
        معرف البروفايل أو None إذا لم يوجد بروفايلات غير مستخدمة
    """
    # تنظيف البروفايلات المستخدمة أولاً
    cleanup_used_profiles(gpm_url, group_name)
    
    used_profiles = load_used_profiles()
    all_profiles = get_profiles_from_group(gpm_url, group_name)
    
    logging.info(f"📋 Profile status in group '{group_name}':")
    logging.info(f"   Total profiles found: {len(all_profiles)}")
    logging.info(f"   Used profiles: {len(used_profiles)}")
    
    # تصفية البروفايلات غير المستخدمة
    unused_profiles = [p for p in all_profiles if p not in used_profiles]
    
    logging.info(f"   Unused profiles available: {len(unused_profiles)}")
    
    if unused_profiles:
        # إرجاع أول بروفايل غير مستخدم
        selected_profile = unused_profiles[0]
        logging.info(f"✅ Selected unused profile: {selected_profile}")
        return selected_profile
    
    logging.warning(f"⚠️ No unused profiles found in group '{group_name}'")
    return None

def reset_used_profiles() -> None:
    """إعادة تعيين قائمة البروفايلات المستخدمة"""
    save_used_profiles(set())
    logging.info("✅ Reset used profiles list")

def get_used_profiles_count() -> int:
    """الحصول على عدد البروفايلات المستخدمة"""
    return len(load_used_profiles())

