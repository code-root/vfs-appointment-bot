#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
أداة اختبار الاتصال بـ GPM
"""
import requests
import sys
from pathlib import Path

# إضافة المسار الحالي
current_dir = Path(__file__).parent
sys.path.insert(0, str(current_dir))

from utils.config_reader import initialize_config, get_config_section

def test_gpm_connection():
    """اختبار الاتصال بـ GPM"""
    print("=" * 60)
    print("اختبار الاتصال بـ GPM")
    print("=" * 60)
    
    # قراءة الإعدادات
    initialize_config()
    gpm_section = get_config_section("gpm", {})
    api_url = gpm_section.get("api_url", "http://127.0.0.1:14517")
    
    print(f"\n📡 العنوان المحدد في الإعدادات: {api_url}")
    
    # تنظيف العنوان
    if not api_url.startswith("http://") and not api_url.startswith("https://"):
        api_url = f"http://{api_url}"
    api_url = api_url.rstrip("/")
    
    print(f"📡 العنوان بعد التنظيف: {api_url}")
    
    # محاولة الاتصال
    test_urls = [
        f"{api_url}/api/v3/profiles",
        f"{api_url}/api/v3/profiles?page=1&per_page=10",
    ]
    
    # أيضاً جرب المنافذ الشائعة
    common_ports = [14517, 19995, 16690, 9222]
    base_ip = api_url.split("://")[1].split(":")[0] if "://" in api_url else "127.0.0.1"
    
    print(f"\n🔍 جاري اختبار الاتصال...")
    print(f"   IP: {base_ip}")
    print(f"   المنفذ الحالي: {api_url.split(':')[-1] if ':' in api_url else 'غير محدد'}")
    
    success = False
    working_url = None
    
    # اختبار العنوان المحدد أولاً
    for test_url in test_urls:
        try:
            print(f"\n🔄 جاري اختبار: {test_url}")
            response = requests.get(test_url, timeout=3)
            if response.status_code == 200:
                data = response.json()
                if data.get("success", False):
                    print(f"✅ نجح الاتصال!")
                    print(f"   Status: {response.status_code}")
                    print(f"   Response: {data.get('message', 'OK')}")
                    success = True
                    working_url = api_url
                    break
                else:
                    print(f"⚠️  الاتصال نجح لكن API أرجعت خطأ: {data.get('message', 'Unknown')}")
            else:
                print(f"❌ فشل الاتصال: HTTP {response.status_code}")
        except requests.exceptions.ConnectionError as e:
            print(f"❌ فشل الاتصال: {str(e)[:100]}")
        except Exception as e:
            print(f"❌ خطأ: {type(e).__name__}: {str(e)[:100]}")
    
    # إذا فشل، جرب المنافذ الأخرى
    if not success:
        print(f"\n🔍 جاري تجربة المنافذ الشائعة...")
        for port in common_ports:
            if str(port) in api_url:
                continue  # تخطي المنفذ الحالي
            test_url = f"http://{base_ip}:{port}/api/v3/profiles"
            try:
                print(f"\n🔄 جاري اختبار: {test_url}")
                response = requests.get(test_url, timeout=2)
                if response.status_code == 200:
                    data = response.json()
                    if data.get("success", False):
                        print(f"✅ نجح الاتصال على المنفذ {port}!")
                        print(f"   Status: {response.status_code}")
                        success = True
                        working_url = f"http://{base_ip}:{port}"
                        break
            except:
                pass
    
    print("\n" + "=" * 60)
    if success:
        print("✅ تم العثور على GPM!")
        print(f"   العنوان الصحيح: {working_url}")
        print(f"\n💡 قم بتحديث config/gpm.ini:")
        print(f"   api_url = {working_url}")
    else:
        print("❌ لم يتم العثور على GPM على أي من المنافذ المختبرة")
        print("\n💡 تأكد من:")
        print("   1. تشغيل GPM")
        print("   2. فتح GPM في المتصفح والتحقق من العنوان")
        print("   3. تحديث api_url في config/gpm.ini بالعنوان الصحيح")
    print("=" * 60)

if __name__ == "__main__":
    test_gpm_connection()


