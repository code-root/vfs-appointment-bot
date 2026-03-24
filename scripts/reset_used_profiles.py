"""
سكربت لإعادة تعيين قائمة البروفايلات المستخدمة
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import logging
from utils.profile_manager import reset_used_profiles, cleanup_used_profiles
from utils.config_reader import get_config_section, initialize_config
import requests

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

def main():
    """إعادة تعيين قائمة البروفايلات المستخدمة"""
    initialize_config()
    gpm_section = get_config_section("gpm", {})
    gpm_url = gpm_section.get("api_url", "http://127.0.0.1:14517")
    
    if not gpm_url.startswith(("http://", "https://")):
        gpm_url = f"http://{gpm_url}"
    gpm_url = gpm_url.rstrip("/")
    
    group_id = gpm_section.get("group_id")
    group_name = gpm_section.get("group_name", "VFS_Bot")
    group_identifier = str(group_id) if group_id else group_name
    
    logging.info(f"🚀 Resetting used profiles list")
    logging.info(f"   GPM URL: {gpm_url}")
    logging.info(f"   Group: {group_identifier}")
    
    # تنظيف البروفايلات المستخدمة التي لم تعد موجودة
    logging.info("🧹 Cleaning non-existent profiles...")
    cleanup_used_profiles(gpm_url, group_identifier)
    
    # إعادة تعيين القائمة بالكامل
    logging.info("🔄 Resetting used profiles list...")
    reset_used_profiles()
    
    logging.info("✅ Done! All profiles are now available for use")

if __name__ == "__main__":
    main()













