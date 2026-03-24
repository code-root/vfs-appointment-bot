#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
أداة إنشاء بروفايل GPM باستخدام Selenium
"""
import sys
from pathlib import Path

# جذر المشروع (تشغيل من المجلد الجذر: python scripts/create_gpm_profile.py)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from utils.gpm_selenium_client import GpmSeleniumClient, GpmSeleniumClientError
import logging

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s: %(message)s",
)


def main():
    """إنشاء بروفايل جديد في GPM"""
    print("=" * 60)
    print("أداة إنشاء بروفايل GPM")
    print("=" * 60 + "\n")

    # إعدادات GPM
    gpm_url = "http://127.0.0.1:14517"

    # بيانات البروفايل
    print("أدخل بيانات البروفايل الجديد:")
    profile_name = input("اسم البروفايل: ").strip()
    if not profile_name:
        print("❌ يجب إدخال اسم البروفايل!")
        return

    notes = input("ملاحظات (اختياري): ").strip() or None
    user_agent = input("User Agent مخصص (اختياري): ").strip() or None
 
    resolution_input = input("دقة الشاشة (مثال: 1920x1080) (اختياري): ").strip()
    resolution = None
    if resolution_input:
        try:
            width, height = map(int, resolution_input.split("x"))
            resolution = {"width": width, "height": height}
        except ValueError:
            print("⚠️ تنسيق الدقة غير صحيح، سيتم استخدام القيمة الافتراضية")

    try:
        # إنشاء البروفايل
        with GpmSeleniumClient(gpm_url) as gpm_client:
            print(f"\n🔄 جاري الاتصال بـ GPM على {gpm_url}...")
            gpm_client.connect()

            print(f"🔄 جاري إنشاء البروفايل '{profile_name}'...")
            profile_id = gpm_client.create_profile(
                name=profile_name,
                notes=notes,
                user_agent=user_agent,
                resolution=resolution,
            )

            print("\n" + "=" * 60)
            print("✅ تم إنشاء البروفايل بنجاح!")
            print("=" * 60)
            print(f"اسم البروفايل: {profile_name}")
            print(f"معرف البروفايل: {profile_id}")
            print("\n💡 قم بتحديث ملف config/gpm.ini بإضافة:")
            print(f"   profile_id = {profile_id}")
            print("=" * 60)

    except GpmSeleniumClientError as e:
        print(f"\n❌ خطأ: {e}")
        print("\nتأكد من:")
        print("1. تشغيل GPM على العنوان الصحيح")
        print("2. تثبيت ChromeDriver")
        print("3. إمكانية الوصول إلى GPM من المتصفح")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ حدث خطأ غير متوقع: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()






