"""
سكربت لإنشاء 100 بروفايل GPM في مجموعة VFS_Bot
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests
import time
import logging
import random
from datetime import datetime
from utils.config_reader import get_config_section, initialize_config
from utils.proxy_manager import load_proxies, format_proxy_for_gpm

# إعدادات التسجيل
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

def create_gpm_profile(gpm_url: str, profile_number: int, group_name: str = "VFS_Bot", proxy: str = None) -> str:
    """
    إنشاء بروفايل GPM واحد
    
    Args:
        gpm_url: عنوان GPM API
        profile_number: رقم البروفايل
        group_name: اسم المجموعة
        proxy: بروكسي للبروفايل (اختياري)
        
    Returns:
        معرف البروفايل أو None إذا فشل
    """
    profile_name = f"VFS_Bot_Profile_{profile_number:03d}"
    
    # تنسيق البروكسي إذا كان متوفراً
    raw_proxy = ""
    if proxy:
        raw_proxy = format_proxy_for_gpm(proxy)
        logging.debug(f"Using proxy for {profile_name}: {raw_proxy[:50]}...")
    
    payload = {
        "profile_name": profile_name,
        "group_name": group_name,
        "browser_core": "firefox",
        "browser_name": "firefox",
        "raw_proxy": raw_proxy,
        "is_random_os": True,
        "is_random_browser_version": True,
        # "browser_version": "137.0",
        "user_agent": "Mozilla/5.0 (Windows NT 6.2; Win64; x64; rv:134.0) Gecko/20100101 Firefox/142.0",

    }
    
    try:
        response = requests.post(
            f"{gpm_url}/api/v3/profiles/create",
            json=payload,
            timeout=60,
            headers={"Content-Type": "application/json"}
        )
        
        if response.status_code in [200, 201]:
            data = response.json()
            if isinstance(data, dict) and data.get("success", False):
                profile_data = data.get("data", {})
                if isinstance(profile_data, dict):
                    profile_id = str(profile_data.get("id") or profile_data.get("profile_id") or "")
                    if profile_id and profile_id != "None":
                        logging.info(f"✅ Created profile {profile_number}/100: {profile_name} (ID: {profile_id})")
                        return profile_id
                    else:
                        logging.error(f"❌ Profile ID not found in response for {profile_name}")
                else:
                    logging.error(f"❌ Invalid data format for {profile_name}")
            else:
                error_msg = data.get("message", "Unknown error") if isinstance(data, dict) else "Unknown error"
                logging.error(f"❌ Failed to create {profile_name}: {error_msg}")
        else:
            error_text = response.text[:200] if response.text else "No error message"
            logging.error(f"❌ HTTP {response.status_code} for {profile_name}: {error_text}")
    except Exception as e:
        logging.error(f"❌ Exception creating {profile_name}: {e}")
    
    return None

def get_existing_profiles(gpm_url: str, group_name: str = "VFS_Bot") -> list:
    """
    الحصول على قائمة البروفايلات الموجودة في المجموعة
    
    Returns:
        قائمة بمعرفات البروفايلات
    """
    try:
        response = requests.get(f"{gpm_url}/api/v3/profiles", timeout=30)
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, dict) and data.get("success", False):
                profiles = data.get("data", [])
                if isinstance(profiles, list):
                    # تصفية البروفايلات حسب اسم المجموعة أو اسم البروفايل
                    group_profiles = []
                    for profile in profiles:
                        if isinstance(profile, dict):
                            profile_group = profile.get("group_name") or profile.get("group")
                            profile_name = profile.get("name", "")
                            
                            # التصفية حسب group_name أو اسم البروفايل
                            if profile_group == group_name or group_name.lower() in profile_name.lower():
                                profile_id = str(profile.get("id") or profile.get("profile_id") or "")
                                if profile_id and profile_id != "None":
                                    group_profiles.append(profile_id)
                    return group_profiles
    except Exception as e:
        logging.error(f"Error getting existing profiles: {e}")
    
    return []

def main():
    """الدالة الرئيسية لإنشاء 100 بروفايل"""
    initialize_config()
    gpm_section = get_config_section("gpm", {})
    gpm_url = gpm_section.get("api_url", "http://127.0.0.1:14517")
    
    if not gpm_url.startswith(("http://", "https://")):
        gpm_url = f"http://{gpm_url}"
    gpm_url = gpm_url.rstrip("/")
    
    group_name = "VFS_Bot"
    target_count = 3
    
    # تحميل البروكسيات من الملف
    proxy_file = Path("proxies.txt")
    proxies_list = []
    if proxy_file.exists() and proxy_file.stat().st_size > 0:
        proxies_list = load_proxies("proxies.txt")
        random.shuffle(proxies_list)  # خلط البروكسيات بشكل عشوائي
        logging.info(f"📡 Loaded {len(proxies_list)} proxies from proxies.txt")
    else:
        logging.warning(f"⚠️ Proxies file not found or empty. Profiles will be created without proxies.")
    
    logging.info(f"🚀 Starting GPM profile creation script")
    logging.info(f"   GPM URL: {gpm_url}")
    logging.info(f"   Group Name: {group_name}")
    logging.info(f"   Target: {target_count} profiles")
    logging.info(f"   Available proxies: {len(proxies_list)}")
    
    # التحقق من توفر GPM
    try:
        response = requests.get(f"{gpm_url}/api/v3/profiles", timeout=5)
        if response.status_code != 200:
            logging.error(f"❌ GPM is not accessible at {gpm_url}")
            logging.error(f"   Please ensure GPM is running and accessible")
            return
    except Exception as e:
        logging.error(f"❌ Cannot connect to GPM at {gpm_url}: {e}")
        logging.error(f"   Please ensure GPM is running and accessible")
        return
    
    # الحصول على البروفايلات الموجودة
    logging.info("📋 Checking existing profiles...")
    existing_profiles = get_existing_profiles(gpm_url, group_name)
    existing_count = len(existing_profiles)
    logging.info(f"   Found {existing_count} existing profiles in group '{group_name}'")
    
    # حساب عدد البروفايلات المطلوب إنشاؤها
    profiles_to_create = max(0, target_count - existing_count)
    
    if profiles_to_create == 0:
        logging.info(f"✅ Already have {existing_count} profiles. No need to create more.")
        return
    
    logging.info(f"📝 Need to create {profiles_to_create} more profiles")
    
    # إنشاء البروفايلات
    created_count = 0
    failed_count = 0
    start_number = existing_count + 1
    
    for i in range(profiles_to_create):
        profile_number = start_number + i
        
        # اختيار بروكسي عشوائي من القائمة (إذا كانت متوفرة)
        proxy = None
        if proxies_list:
            # استخدام بروكسي مختلف لكل بروفايل (دوران في القائمة)
            proxy = proxies_list[i % len(proxies_list)]
        
        logging.info(f"\n[{i+1}/{profiles_to_create}] Creating profile {profile_number}...")
        if proxy:
            logging.info(f"   Using proxy: {proxy[:50]}...")
        
        profile_id = create_gpm_profile(gpm_url, profile_number, group_name, proxy)
        
        if profile_id:
            created_count += 1
        else:
            failed_count += 1
        
        # انتظار قصير بين البروفايلات لتجنب الحمل الزائد
        if i < profiles_to_create - 1:
            time.sleep(2)
        
        # عرض التقدم كل 10 بروفايلات
        if (i + 1) % 10 == 0:
            logging.info(f"\n📊 Progress: {i+1}/{profiles_to_create} | Created: {created_count} | Failed: {failed_count}")
    
    # ملخص النتائج
    logging.info(f"\n{'='*60}")
    logging.info(f"✅ Profile creation completed!")
    logging.info(f"   Total requested: {profiles_to_create}")
    logging.info(f"   Successfully created: {created_count}")
    logging.info(f"   Failed: {failed_count}")
    logging.info(f"   Total profiles in group '{group_name}': {existing_count + created_count}")
    logging.info(f"{'='*60}")
    
    # ملء ملف used_profiles.json بجميع البروفايلات الموجودة
    if created_count > 0 or existing_count > 0:
        logging.info(f"\n📝 Populating used_profiles.json with all profiles...")
        try:
            from utils.profile_manager import (
                get_profiles_from_group,
                save_used_profiles,
                load_used_profiles
            )
            
            # الحصول على جميع البروفايلات من المجموعة
            all_profiles = get_profiles_from_group(gpm_url, group_name)
            
            if all_profiles:
                # تحميل البروفايلات المستخدمة الحالية
                current_used = load_used_profiles()
                
                # دمج البروفايلات الموجودة مع المستخدمة
                all_profiles_set = set(all_profiles)
                combined_profiles = current_used.union(all_profiles_set)
                
                # حفظ جميع البروفايلات
                save_used_profiles(combined_profiles)
                
                logging.info(f"✅ Successfully populated used_profiles.json!")
                logging.info(f"   Total profiles added: {len(all_profiles)}")
                logging.info(f"   Previously used: {len(current_used)}")
                logging.info(f"   Total in file: {len(combined_profiles)}")
            else:
                logging.warning(f"⚠️ No profiles found to populate")
        except Exception as e:
            logging.error(f"❌ Error populating used_profiles.json: {e}")
            import traceback
            logging.debug(traceback.format_exc())

if __name__ == "__main__":
    main()

