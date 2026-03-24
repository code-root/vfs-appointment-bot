"""
سكربت لملء ملف used_profiles.json بجميع البروفايلات الموجودة في مجموعة VFS_Bot
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import logging
from utils.config_reader import get_config_section, initialize_config
from utils.profile_manager import (
    get_profiles_from_group,
    save_used_profiles,
    load_used_profiles
)

# إعدادات التسجيل
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

def main():
    """ملء ملف used_profiles.json بجميع البروفايلات"""
    try:
        initialize_config()
        gpm_section = get_config_section("gpm", {})
        gpm_url = gpm_section.get("api_url", "http://127.0.0.1:14517")
        
        if not gpm_url.startswith(("http://", "https://")):
            gpm_url = f"http://{gpm_url}"
        gpm_url = gpm_url.rstrip("/")
        
        group_name = gpm_section.get("group_name", "VFS_Bot")
        
        logging.info(f"🚀 Starting to populate used_profiles.json")
        logging.info(f"   GPM URL: {gpm_url}")
        logging.info(f"   Group Name: {group_name}")
        
        # التحقق من توفر GPM
        import requests
        try:
            response = requests.get(f"{gpm_url}/api/v3/profiles", timeout=5)
            if response.status_code != 200:
                logging.error(f"❌ GPM is not accessible at {gpm_url} (Status: {response.status_code})")
                logging.error(f"   Please ensure GPM is running and accessible")
                return
        except Exception as e:
            logging.error(f"❌ Cannot connect to GPM at {gpm_url}: {e}")
            logging.error(f"   Please ensure GPM is running and accessible")
            return
        
        # الحصول على جميع البروفايلات من المجموعة
        logging.info("📋 Getting all profiles from group...")
        all_profiles = get_profiles_from_group(gpm_url, group_name)
        
        if not all_profiles:
            logging.warning(f"⚠️ No profiles found in group '{group_name}'")
            logging.info("   Trying to debug...")
            
            # محاولة الحصول على جميع البروفايلات بدون تصفية
            try:
                response = requests.get(f"{gpm_url}/api/v3/profiles", timeout=30)
                if response.status_code == 200:
                    data = response.json()
                    logging.info(f"   API Response success: {data.get('success', False) if isinstance(data, dict) else 'N/A'}")
                    if isinstance(data, dict) and data.get("success", False):
                        profiles = data.get("data", [])
                        logging.info(f"   Total profiles from API: {len(profiles) if isinstance(profiles, list) else 'Not a list'}")
                        if isinstance(profiles, list) and profiles:
                            # عرض أول بروفايل لمعرفة البنية
                            first_profile = profiles[0]
                            if isinstance(first_profile, dict):
                                logging.info(f"   First profile keys: {list(first_profile.keys())[:10]}")
                                logging.info(f"   First profile group_name: {first_profile.get('group_name')}")
                                logging.info(f"   First profile group: {first_profile.get('group')}")
                                logging.info(f"   First profile id: {first_profile.get('id')}")
            except Exception as e:
                logging.error(f"   Error debugging: {e}")
            
            logging.info("   Make sure profiles exist in GPM and group name is correct")
            return
        
        logging.info(f"   Found {len(all_profiles)} profiles in group '{group_name}'")
        
        # تحميل البروفايلات المستخدمة الحالية
        current_used = load_used_profiles()
        logging.info(f"   Current used profiles: {len(current_used)}")
        
        # دمج البروفايلات الموجودة مع المستخدمة
        all_profiles_set = set(all_profiles)
        combined_profiles = current_used.union(all_profiles_set)
        
        # حفظ جميع البروفايلات
        logging.info(f"💾 Saving profiles to used_profiles.json...")
        save_used_profiles(combined_profiles)
        
        # التحقق من أن الملف تم حفظه بشكل صحيح
        from pathlib import Path
        tracking_file = Path("used_profiles.json")
        if tracking_file.exists():
            import json
            with open(tracking_file, 'r', encoding='utf-8') as f:
                saved_data = json.load(f)
                saved_count = len(saved_data.get("used_profiles", []))
                logging.info(f"   Verified: File contains {saved_count} profiles")
        
        logging.info(f"\n{'='*60}")
        logging.info(f"✅ Successfully populated used_profiles.json!")
        logging.info(f"   Total profiles in group: {len(all_profiles)}")
        logging.info(f"   Previously used: {len(current_used)}")
        logging.info(f"   New profiles added: {len(combined_profiles) - len(current_used)}")
        logging.info(f"   Total in file: {len(combined_profiles)}")
        logging.info(f"{'='*60}")
        
        # عرض أول 10 بروفايلات كمثال
        if all_profiles:
            logging.info(f"\n📝 Sample profiles (first 10):")
            for i, profile_id in enumerate(all_profiles[:10], 1):
                logging.info(f"   {i}. {profile_id}")
    except Exception as e:
        logging.error(f"❌ Error: {e}")
        import traceback
        logging.error(traceback.format_exc())

if __name__ == "__main__":
    main()

