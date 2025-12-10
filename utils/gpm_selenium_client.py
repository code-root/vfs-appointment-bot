"""
GPM Selenium Client - للتحكم في GPM باستخدام Selenium
"""
import logging
import time
from typing import Dict, Optional
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException


class GpmSeleniumClientError(Exception):
    """Exception raised when GPM Selenium operations fail."""


class GpmSeleniumClient:
    """
    Client for interacting with GPM (GoLogin Profile Manager) using Selenium.
    يستخدم Selenium للتحكم في واجهة GPM وإنشاء وإدارة البروفايلات.
    """

    def __init__(self, gpm_url: str = "http://127.0.0.1:14517", timeout: int = 30):
        """
        Initialize GPM Selenium Client
        
        Args:
            gpm_url: عنوان GPM (افتراضي: http://127.0.0.1:14517)
            timeout: مهلة الانتظار بالثواني
        """
        self.gpm_url = gpm_url.rstrip("/")
        self.timeout = timeout
        self.driver: Optional[webdriver.Chrome] = None
        self.profile_id: Optional[str] = None

    def connect(self) -> None:
        """الاتصال بـ GPM عبر Selenium"""
        try:
            chrome_options = Options()
            chrome_options.add_argument("--disable-blink-features=AutomationControlled")
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            chrome_options.add_experimental_option('useAutomationExtension', False)
            
            # استخدام ChromeDriver
            self.driver = webdriver.Chrome(options=chrome_options)
            self.driver.get(self.gpm_url)
            self.driver.maximize_window()
            
            # انتظار تحميل الصفحة
            WebDriverWait(self.driver, self.timeout).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            logging.info(f"تم الاتصال بـ GPM على {self.gpm_url}")
            
        except Exception as e:
            raise GpmSeleniumClientError(f"فشل الاتصال بـ GPM: {e}")

    def create_profile(
        self,
        name: str,
        notes: Optional[str] = None,
        user_agent: Optional[str] = None,
        resolution: Optional[Dict[str, int]] = None,
    ) -> str:
        """
        إنشاء بروفايل جديد في GPM
        
        Args:
            name: اسم البروفايل
            notes: ملاحظات (اختياري)
            user_agent: User Agent مخصص (اختياري)
            resolution: دقة الشاشة {"width": 1920, "height": 1080} (اختياري)
            
        Returns:
            معرف البروفايل المُنشأ
        """
        if not self.driver:
            self.connect()

        try:
            # البحث عن زر إنشاء بروفايل (قد يختلف حسب واجهة GPM)
            # محاولة العثور على الأزرار الشائعة
            create_buttons = [
                "//button[contains(text(), 'Create Profile')]",
                "//button[contains(text(), 'New Profile')]",
                "//button[contains(text(), 'Add Profile')]",
                "//a[contains(text(), 'Create')]",
                "//button[@id='create-profile']",
                "//button[@class='create-profile']",
            ]

            create_button = None
            for xpath in create_buttons:
                try:
                    create_button = WebDriverWait(self.driver, 5).until(
                        EC.element_to_be_clickable((By.XPATH, xpath))
                    )
                    if create_button:
                        break
                except TimeoutException:
                    continue

            if not create_button:
                # محاولة استخدام API مباشرة إذا كانت متاحة
                return self._create_profile_via_api(name, notes, user_agent, resolution)

            create_button.click()
            time.sleep(2)

            # ملء بيانات البروفايل
            name_inputs = [
                "//input[@placeholder='Profile Name']",
                "//input[@name='name']",
                "//input[@id='profile-name']",
                "//input[@type='text']",
            ]

            name_input = None
            for xpath in name_inputs:
                try:
                    name_input = WebDriverWait(self.driver, 5).until(
                        EC.presence_of_element_located((By.XPATH, xpath))
                    )
                    if name_input:
                        break
                except TimeoutException:
                    continue

            if name_input:
                name_input.clear()
                name_input.send_keys(name)

            # حفظ البروفايل
            save_buttons = [
                "//button[contains(text(), 'Save')]",
                "//button[contains(text(), 'Create')]",
                "//button[@type='submit']",
            ]

            for xpath in save_buttons:
                try:
                    save_button = WebDriverWait(self.driver, 5).until(
                        EC.element_to_be_clickable((By.XPATH, xpath))
                    )
                    if save_button:
                        save_button.click()
                        time.sleep(3)
                        break
                except TimeoutException:
                    continue

            # الحصول على معرف البروفايل من الصفحة أو من API
            profile_id = self._get_profile_id_from_page(name)
            if profile_id:
                self.profile_id = profile_id
                logging.info(f"تم إنشاء البروفايل '{name}' برقم: {profile_id}")
                return profile_id
            else:
                raise GpmSeleniumClientError("فشل في الحصول على معرف البروفايل")

        except Exception as e:
            raise GpmSeleniumClientError(f"فشل في إنشاء البروفايل: {e}")

    def _create_profile_via_api(
        self,
        name: str,
        notes: Optional[str] = None,
        user_agent: Optional[str] = None,
        resolution: Optional[Dict[str, int]] = None,
    ) -> str:
        """إنشاء بروفايل عبر API مباشرة"""
        import requests

        payload = {"name": name}
        if notes:
            payload["note"] = notes  # GPM API يستخدم "note" وليس "notes"
        if user_agent:
            payload["userAgent"] = user_agent
        if resolution:
            payload["resolution"] = resolution
            payload["browser_name"] = "Firefox"
            payload["browser_version"] = "137.0"
            payload["is_random_browser_version"] = False

        try:
            response = requests.post(
                f"{self.gpm_url}/api/v3/profiles",
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
            profile_id = None
            
            # التحقق من تنسيق GPM API
            if isinstance(data, dict):
                if data.get("success", False):
                    profile_data = data.get("data", {})
                    if isinstance(profile_data, dict):
                        profile_id = profile_data.get("id") or profile_data.get("profile_id")
                    elif isinstance(profile_data, list) and len(profile_data) > 0:
                        profile_id = profile_data[0].get("id") or profile_data[0].get("profile_id")
                else:
                    profile_id = data.get("id") or data.get("profile_id")
            elif isinstance(data, list) and len(data) > 0:
                profile_id = data[0].get("id") or data[0].get("profile_id")
            
            if profile_id:
                self.profile_id = profile_id
                logging.info(f"تم إنشاء البروفايل '{name}' برقم: {profile_id}")
                return str(profile_id)
        except Exception as e:
            logging.warning(f"فشل إنشاء البروفايل عبر API: {e}")

        raise GpmSeleniumClientError("فشل في إنشاء البروفايل")

    def _get_profile_id_from_page(self, profile_name: str) -> Optional[str]:
        """الحصول على معرف البروفايل من الصفحة"""
        try:
            # البحث عن البروفايل في القائمة
            profile_elements = self.driver.find_elements(
                By.XPATH, f"//*[contains(text(), '{profile_name}')]"
            )

            for element in profile_elements:
                # محاولة استخراج المعرف من الـ data attributes أو href
                profile_id = (
                    element.get_attribute("data-profile-id")
                    or element.get_attribute("data-id")
                    or element.get_attribute("href")
                )
                if profile_id:
                    # تنظيف المعرف إذا كان URL
                    if "/" in profile_id:
                        profile_id = profile_id.split("/")[-1]
                    return profile_id

            # محاولة الحصول من API (استخدام API الصحيح)
            import requests
            response = requests.get(f"{self.gpm_url}/api/v3/profiles", timeout=self.timeout)
            if response.status_code == 200:
                data = response.json()
                # التحقق من تنسيق GPM API
                if data.get("success", False):
                    profiles = data.get("data", [])
                else:
                    profiles = data if isinstance(data, list) else []
                for profile in profiles:
                    if profile.get("name") == profile_name:
                        return str(profile.get("id") or profile.get("profile_id"))

        except Exception as e:
            logging.debug(f"فشل في الحصول على معرف البروفايل: {e}")

        return None

    def start_profile(self, profile_id: str) -> webdriver.Chrome:
        """
        بدء بروفايل GPM والحصول على متصفح Selenium
        
        Args:
            profile_id: معرف البروفايل
            
        Returns:
            متصفح Selenium متصل بالبروفايل
        """
        if not self.driver:
            self.connect()

        try:
            # البحث عن البروفايل والنقر عليه
            profile_selectors = [
                f"//*[@data-profile-id='{profile_id}']",
                f"//*[@data-id='{profile_id}']",
                f"//a[contains(@href, '{profile_id}')]",
            ]

            profile_element = None
            for xpath in profile_selectors:
                try:
                    profile_element = WebDriverWait(self.driver, 5).until(
                        EC.element_to_be_clickable((By.XPATH, xpath))
                    )
                    if profile_element:
                        break
                except TimeoutException:
                    continue

            if profile_element:
                profile_element.click()
                time.sleep(2)

                # البحث عن زر Start أو Launch
                start_buttons = [
                    "//button[contains(text(), 'Start')]",
                    "//button[contains(text(), 'Launch')]",
                    "//button[contains(text(), 'Open')]",
                ]

                for xpath in start_buttons:
                    try:
                        start_button = WebDriverWait(self.driver, 5).until(
                            EC.element_to_be_clickable((By.XPATH, xpath))
                        )
                        if start_button:
                            start_button.click()
                            time.sleep(3)
                            break
                    except TimeoutException:
                        continue

            # الحصول على remote_debugging_address من API (استخدام API الصحيح: /api/v3/profiles/start/{id})
            import requests
            response = requests.get(
                f"{self.gpm_url}/api/v3/profiles/start/{profile_id}",
                timeout=self.timeout,
            )

            if response.status_code == 200:
                data = response.json()
                # الحصول على remote_debugging_address
                profile_data = data.get("data", {}) if isinstance(data, dict) else {}
                remote_address = profile_data.get("remote_debugging_address")
                
                if remote_address:
                    # تحويل remote_debugging_address للاستخدام مع Selenium
                    # Selenium يحتاج إلى العنوان بدون http://
                    debugger_address = remote_address.replace("http://", "").replace("ws://", "").split("/")[0]
                    
                    # إنشاء متصفح Chrome متصل بـ GPM
                    chrome_options = Options()
                    chrome_options.add_experimental_option("debuggerAddress", debugger_address)
                    driver = webdriver.Chrome(options=chrome_options)
                    self.profile_id = profile_id
                    logging.info(f"تم بدء البروفايل {profile_id} عبر Selenium (debugger: {debugger_address})")
                    return driver

            raise GpmSeleniumClientError("فشل في بدء البروفايل: لم يتم العثور على remote_debugging_address")

        except Exception as e:
            raise GpmSeleniumClientError(f"فشل في بدء البروفايل: {e}")

    def stop_profile(self, profile_id: Optional[str] = None) -> None:
        """إيقاف بروفايل GPM"""
        profile_id = profile_id or self.profile_id
        if not profile_id:
            return

        try:
            import requests
            # استخدام API الصحيح: /api/v3/profiles/stop/{id}
            requests.get(
                f"{self.gpm_url}/api/v3/profiles/stop/{profile_id}",
                timeout=self.timeout,
            )
            logging.info(f"تم إيقاف البروفايل {profile_id}")
        except Exception as e:
            logging.warning(f"فشل في إيقاف البروفايل: {e}")

    def close(self) -> None:
        """إغلاق الاتصال"""
        if self.driver:
            self.driver.quit()
            self.driver = None

    def __enter__(self):
        """Context manager entry"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.close()

