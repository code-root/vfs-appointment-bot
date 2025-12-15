import argparse
import json
import logging
import math
import random
import time
import os
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime

import playwright
from playwright.sync_api import sync_playwright
try:
    from playwright_stealth import stealth_sync
except ImportError:
    # الإصدارات الجديدة من playwright-stealth تستخدم stealth بدلاً من stealth_sync
    from playwright_stealth import stealth as stealth_sync

import sys
from pathlib import Path

# إضافة المسار الحالي إلى sys.path للسماح بالاستيراد
current_dir = Path(__file__).parent.parent
if str(current_dir) not in sys.path:
    sys.path.insert(0, str(current_dir))

from utils.config_reader import (
    get_config_section,
    get_config_value,
    initialize_config,
)
from notification.notification_client_factory import (
    get_notification_client,
)
from utils.gpm_client import GpmClient, GpmClientError
try:
    from utils.gpm_selenium_client import GpmSeleniumClient, GpmSeleniumClientError
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False
    GpmSeleniumClient = None
    GpmSeleniumClientError = Exception


REALISTIC_BROWSER_PROFILES: List[Dict[str, Any]] = [
    {
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
        "viewport": {"width": 1920, "height": 1080},
        "locale": "en-US",
        "timezone_id": "Europe/Berlin",
        "languages": ["en-US", "en"],
        "platform": "Win32",
        "hardware_concurrency": 8,
        "device_memory": 8,
        "color_scheme": "light",
        "device_scale_factor": 1,
    },
    {
        "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_6) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
        "viewport": {"width": 1728, "height": 1117},
        "locale": "en-GB",
        "timezone_id": "Europe/London",
        "languages": ["en-GB", "en"],
        "platform": "MacIntel",
        "hardware_concurrency": 10,
        "device_memory": 16,
        "color_scheme": "light",
        "device_scale_factor": 2,
    },
    {
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "viewport": {"width": 1600, "height": 900},
        "locale": "en-CA",
        "timezone_id": "America/Toronto",
        "languages": ["en-CA", "en"],
        "platform": "Win32",
        "hardware_concurrency": 12,
        "device_memory": 16,
        "color_scheme": "light",
        "device_scale_factor": 1,
    },
]

CHROMIUM_STEALTH_ARGS = [
    "--disable-blink-features=AutomationControlled",
    "--disable-dev-shm-usage",
    "--disable-web-security",  # تعطيل CORS
    "--disable-setuid-sandbox",
    "--disable-features=IsolateOrigins,site-per-process",
    "--disable-site-isolation-trials",
    "--disable-infobars",
    "--start-maximized",
    "--no-sandbox",
    "--disable-features=VizDisplayCompositor",  # إضافة إعدادات إضافية لتجنب مشاكل CORS
]

# إعدادات OMO Captcha Extension
OMOCAPTCHA_EXTENSION_ID = "dfjghhjachoacpgpkmbpdlpppeagojhe"
OMOCAPTCHA_KEY = os.environ.get(
    "OMOCAPTCHA_KEY",
    "OMO_IIVGP6TSCKOANJDRBOTZWKJJMS2JIHOTFJAKDVRENA1GD2GVHSF6GULCPFNSIZ1756818806",
)

class LoginError(Exception):
    """Exception raised when login fails."""


class VfsBot(ABC):
    """
    Abstract base class for VfsBot

    Provides common functionalities like login, pre-login steps, appointment checking, and notification.
    Subclasses are responsible for implementing country-specific login and appointment checking logic.
    """

    def _click_start_new_booking_button(self, page, context_name: str = "main") -> bool:
        """
        النقر على زر "Start New Booking" - حل جذري محسّن
        
        Args:
            page: صفحة Playwright
            context_name: اسم السياق للـ logging
        
        Returns:
            True إذا نجح النقر، False إذا فشل
        """
        import random
        
        logging.info(f"🔍 [{context_name}] Searching for 'Start New Booking' button...")
        page.wait_for_load_state("networkidle", timeout=10000)
        page.wait_for_timeout(2000)
        
        # استخدام JavaScript للعثور على الزر والنقر عليه مباشرة
        js_find_and_click = """
            (function() {
                try {
                    let btn = null;
                    
                    // محاولة 1: XPath المحدد من المستخدم
                    const xpathResult = document.evaluate(
                        '/html/body/app-root/div/main/div/app-dashboard/section[1]/div/div[1]/div[2]/button',
                        document,
                        null,
                        XPathResult.FIRST_ORDERED_NODE_TYPE,
                        null
                    );
                    if (xpathResult.singleNodeValue) {
                        btn = xpathResult.singleNodeValue;
                    }
                    
                    // محاولة 2: البحث عن الزر للشاشات الكبيرة
                    if (!btn) {
                        btn = document.querySelector('button.btn-brand-orange.custom-height-button.d-lg-inline-block');
                    }
                    
                    // محاولة 3: البحث عن أي زر btn-brand-orange يحتوي على النص
                    if (!btn) {
                        const buttons = Array.from(document.querySelectorAll('button.btn-brand-orange'));
                        for (let b of buttons) {
                            const label = b.querySelector('.mdc-button__label');
                            if (label && label.textContent.includes('Start New Booking')) {
                                btn = b;
                                break;
                            }
                        }
                    }
                    
                    // محاولة 4: البحث عن أي زر يحتوي على النص
                    if (!btn) {
                        const allButtons = Array.from(document.querySelectorAll('button'));
                        for (let b of allButtons) {
                            if (b.textContent && b.textContent.includes('Start New Booking')) {
                                btn = b;
                                break;
                            }
                        }
                    }
                    
                    if (!btn) {
                        return { found: false, error: 'Button not found' };
                    }
                    
                    // جعل الزر مرئياً وقابلاً للنقر
                    btn.style.cssText = 'display: block !important; visibility: visible !important; opacity: 1 !important; pointer-events: auto !important; position: relative !important; z-index: 9999 !important;';
                    btn.classList.remove('d-none');
                    
                    // Scroll إلى الزر
                    btn.scrollIntoView({ behavior: 'instant', block: 'center', inline: 'center' });
                    
                    // الحصول على الإحداثيات الدقيقة
                    const rect = btn.getBoundingClientRect();
                    const x = rect.left + rect.width / 2;
                    const y = rect.top + rect.height / 2;
                    
                    // محاكاة events متعددة بشكل متسلسل مع انتظار بينها
                    const eventSequence = [
                        { type: 'mouseenter', bubbles: true, cancelable: true },
                        { type: 'mouseover', bubbles: true, cancelable: true },
                        { type: 'mousedown', bubbles: true, cancelable: true, buttons: 1, button: 0 },
                        { type: 'focus', bubbles: true, cancelable: true },
                        { type: 'mouseup', bubbles: true, cancelable: true, buttons: 1, button: 0 },
                        { type: 'click', bubbles: true, cancelable: true, buttons: 1, button: 0 }
                    ];
                    
                    eventSequence.forEach((eventConfig) => {
                        const evt = new MouseEvent(eventConfig.type, {
                            view: window,
                            bubbles: eventConfig.bubbles,
                            cancelable: eventConfig.cancelable,
                            clientX: x,
                            clientY: y,
                            buttons: eventConfig.buttons || 0,
                            button: eventConfig.button || 0
                        });
                        btn.dispatchEvent(evt);
                    });
                    
                    // النقر المباشر على الزر
                    btn.click();
                    
                    // محاولة النقر على span داخل الزر
                    const span = btn.querySelector('.mdc-button__label');
                    if (span) {
                        span.click();
                    }
                    
                    return { found: true, clicked: true };
                } catch(e) {
                    return { found: false, error: e.toString() };
                }
            })();
        """
        
        # محاولة النقر باستخدام JavaScript مع محاولات متعددة
        for attempt in range(5):
            try:
                logging.info(f"🔄 [{context_name}] Click attempt {attempt + 1}/5 using JavaScript...")
                
                # انتظار تحميل الصفحة قبل كل محاولة
                page.wait_for_load_state("networkidle", timeout=10000)
                page.wait_for_timeout(random.randint(1000, 2000))
                
                result = page.evaluate(js_find_and_click)
                
                if not result.get('found'):
                    logging.warning(f"⚠️ [{context_name}] Button not found in attempt {attempt + 1}")
                    page.wait_for_timeout(3000)
                    continue
                
                if result.get('clicked'):
                    # انتظار أطول للتحقق من النجاح
                    page.wait_for_timeout(5000)
                    
                    # التحقق من نجاح النقر - محاولات متعددة
                    for check_attempt in range(3):
                        try:
                            # التحقق من وجود عناصر صفحة الحجز
                            page.wait_for_selector("mat-form-field", timeout=8000, state="visible")
                            logging.info(f"✅ [{context_name}] Successfully clicked 'Start New Booking' button - form appeared")
                            return True
                        except:
                            # التحقق من تغيير URL
                            current_url = page.url
                            if "appointment" in current_url.lower() or "application-detail" in current_url.lower() or "#/appointment-details" in current_url or "appointment-details" in current_url:
                                logging.info(f"✅ [{context_name}] Successfully clicked 'Start New Booking' button - URL changed")
                                return True
                            
                            # انتظار إضافي قبل المحاولة التالية
                            if check_attempt < 2:
                                page.wait_for_timeout(3000)
                    
                    # إذا لم ينجح التحقق، محاولة أخرى
                    logging.debug(f"[{context_name}] Click executed but verification failed, retrying...")
                    page.wait_for_timeout(3000)
                    continue
                
                # إذا لم ينجح، محاولة أخرى
                page.wait_for_timeout(3000)
                
            except Exception as e:
                logging.debug(f"[{context_name}] Attempt {attempt + 1} failed: {e}")
                page.wait_for_timeout(3000)
                continue
        
        # إذا فشلت جميع المحاولات، محاولة استخدام Playwright مباشرة
        logging.info(f"🔄 [{context_name}] JavaScript failed, trying Playwright direct click...")
        for playwright_attempt in range(3):
            try:
                # استخدام XPath المحدد من المستخدم
                button = page.locator('/html/body/app-root/div/main/div/app-dashboard/section[1]/div/div[1]/div[2]/button')
                if button.count() > 0:
                    button.scroll_into_view_if_needed()
                    page.wait_for_timeout(1000)
                    button.hover(timeout=5000)
                    page.wait_for_timeout(500)
                    button.click(timeout=15000)
                    page.wait_for_timeout(5000)
                    
                    # التحقق من النجاح
                    for check_attempt in range(3):
                        try:
                            page.wait_for_selector("mat-form-field", timeout=8000, state="visible")
                            logging.info(f"✅ [{context_name}] Successfully clicked 'Start New Booking' button using Playwright")
                            return True
                        except:
                            current_url = page.url
                            if "appointment" in current_url.lower() or "application-detail" in current_url.lower() or "#/appointment-details" in current_url:
                                logging.info(f"✅ [{context_name}] Successfully clicked 'Start New Booking' button using Playwright - URL changed")
                                return True
                            if check_attempt < 2:
                                page.wait_for_timeout(3000)
                
                # محاولة أخرى
                page.wait_for_timeout(3000)
                
            except Exception as e:
                logging.debug(f"[{context_name}] Playwright attempt {playwright_attempt + 1} failed: {e}")
                page.wait_for_timeout(3000)
                continue
        
        logging.warning(f"⚠️ [{context_name}] Could not click 'Start New Booking' button after all attempts")
        return False

    def __init__(self):
        """
        Initializes a VfsBot instance for a specific country.

        """
        self.source_country_code = None
        self.destination_country_code = None
        self.appointment_param_keys: List[str] = []

    def run(self, args: argparse.Namespace = None, continuous_check: bool = False, check_interval: int = 5, window_number: int = 1, total_windows: int = 1) -> bool:
        """
        Starts the VFS bot for appointment checking and notification.

        This method reads configuration values, performs login, checks for
        appointments based on provided arguments, and sends notifications if
        appointments are found.

        Args:
            args (argparse.Namespace, optional): Namespace object containing parsed
                command-line arguments. Defaults to None.

        Returns:
            bool: True if appointments were found, False otherwise.
        """

        logging.info(
            f"Starting VFS Bot for {self.source_country_code.upper()}-{self.destination_country_code.upper()}"
        )

        browser_section = get_config_section("browser", {})
        gpm_section = get_config_section("gpm", {})
        browser_type = browser_section.get("type", "chromium")
        headless_raw = browser_section.get("headless", "True")
        headless = str(headless_raw).lower() == "true"
        use_gpm_profile = str(gpm_section.get("enabled", "False")).lower() == "true"

        url_key = f"{self.source_country_code}-{self.destination_country_code}"
        vfs_url = get_config_value("vfs-url", url_key)
        if not vfs_url:
            logging.error(f"No VFS URL configured for key {url_key}")
            return False

        appointment_params = self.get_appointment_params(args)
        profile = None if use_gpm_profile else self._select_browser_profile(browser_section)
        appointment_found = False

        with sync_playwright() as playwright_runner:
            browser = None
            started_profile_id: Optional[str] = None
            try:
                if use_gpm_profile:
                    # إنشاء بروفايل جديد والاتصال بـ GPM
                    (
                        browser,
                        context,
                        started_profile_id,
                    ) = self._connect_to_gpm(playwright_runner, gpm_section, window_number, total_windows)
                else:
                    browser = self._launch_browser(
                        playwright_runner, browser_type, headless, browser_section
                    )
                    context = self._create_context(browser, profile)
                
                # تشغيل إضافة OMO Captcha قبل أي تنقل
                try:
                    self._setup_omo_captcha_extension(context)
                except Exception as e:
                    logging.debug(f"OMO extension setup skipped: {e}")
                
                page = context.new_page()
                
                # ترتيب النوافذ بجانب بعضها البعض (بعد إنشاء الصفحة)
                if not use_gpm_profile and browser and total_windows > 1:
                    try:
                        # حساب حجم وموضع النافذة
                        window_width = profile["viewport"]["width"] + 100  # إضافة مساحة للأزرار
                        window_height = profile["viewport"]["height"] + 150  # إضافة مساحة للشريط العلوي
                        
                        # حساب عدد الأعمدة والصفوف بناءً على عدد النوافذ
                        cols = math.ceil(math.sqrt(total_windows))
                        rows = math.ceil(total_windows / cols)
                        
                        # حساب موضع النافذة الحالية
                        col = (window_number - 1) % cols
                        row = (window_number - 1) // cols
                        
                        x_position = col * window_width
                        y_position = row * window_height
                        
                        # استخدام CDP لضبط موضع وحجم النافذة
                        try:
                            # الحصول على CDP session من الصفحة
                            cdp = page.context.new_cdp_session(page)
                            
                            # محاولة استخدام Browser.getWindowForTarget للحصول على window ID
                            try:
                                # الحصول على target ID
                                target_id = page._target_id if hasattr(page, '_target_id') else None
                                if target_id:
                                    # محاولة الحصول على window ID
                                    window_info = cdp.send('Browser.getWindowForTarget', {'targetId': target_id})
                                    window_id = window_info.get('windowId', 1)
                                else:
                                    window_id = 1
                                
                                # استخدام Browser.setWindowBounds
                                cdp.send('Browser.setWindowBounds', {
                                    'windowId': window_id,
                                    'bounds': {
                                        'left': x_position,
                                        'top': y_position,
                                        'width': window_width,
                                        'height': window_height,
                                        'windowState': 'normal'
                                    }
                                })
                                logging.info(f"🪟 النافذة #{window_number}: تم ضبط الموضع ({x_position}, {y_position}), الحجم ({window_width}x{window_height})")
                            except Exception as cdp_error:
                                # طريقة بديلة: استخدام JavaScript
                                try:
                                    page.evaluate(f"""
                                        try {{
                                            if (window.moveTo && window.resizeTo) {{
                                                window.moveTo({x_position}, {y_position});
                                                window.resizeTo({window_width}, {window_height});
                                            }}
                                        }} catch(e) {{
                                            console.log('Window positioning not supported');
                                        }}
                                    """)
                                    logging.info(f"🪟 النافذة #{window_number}: تم ضبط الموضع باستخدام JavaScript ({x_position}, {y_position})")
                                except Exception as js_error:
                                    logging.debug(f"Could not set window position via CDP or JS: {cdp_error}, {js_error}")
                                    logging.info(f"🪟 النافذة #{window_number}: الموضع المخطط ({x_position}, {y_position}), الحجم ({window_width}x{window_height})")
                        except Exception as cdp_init_error:
                            # إذا فشل إنشاء CDP session، استخدام JavaScript فقط
                            try:
                                page.evaluate(f"""
                                    try {{
                                        if (window.moveTo && window.resizeTo) {{
                                            window.moveTo({x_position}, {y_position});
                                            window.resizeTo({window_width}, {window_height});
                                        }}
                                    }} catch(e) {{
                                        console.log('Window positioning not supported');
                                    }}
                                """)
                                logging.info(f"🪟 النافذة #{window_number}: تم ضبط الموضع باستخدام JavaScript ({x_position}, {y_position})")
                            except Exception as js_error:
                                logging.debug(f"Could not set window position: {cdp_init_error}, {js_error}")
                                logging.info(f"🪟 النافذة #{window_number}: الموضع المخطط ({x_position}, {y_position}), الحجم ({window_width}x{window_height})")
                    except Exception as e:
                        logging.debug(f"Error setting window position: {e}")
                
                # تجاهل أخطاء CORS في console (لن تظهر في السجلات)
                def handle_console(msg):
                    msg_text = str(msg.text) if hasattr(msg, 'text') else str(msg)
                    if "CORS" in msg_text or "Access-Control-Allow" in msg_text or "blocked by CORS policy" in msg_text:
                        # تجاهل أخطاء CORS - لا تسجلها
                        return
                
                page.on("console", handle_console)
                
                # تجاهل أخطاء request failed بسبب CORS
                def handle_request_failed(request):
                    failure_text = str(request.failure) if hasattr(request, 'failure') and request.failure else ""
                    if "CORS" in failure_text or "Access-Control" in failure_text or "ERR_FAILED" in failure_text:
                        # تجاهل أخطاء CORS
                        return
                
                page.on("requestfailed", handle_request_failed)
                
                # تطبيق stealth حتى عند استخدام GPM لضمان عدم الكشف
                try:
                    stealth_sync(page)
                except Exception as e:
                    logging.debug(f"Stealth sync failed (may not be critical): {e}")
                
                # تسجيل حساب جديد
                logging.info("Registering new account...")
                register_url = "https://visa.vfsglobal.com/are/en/prt/register"
                registration_success = self.register_and_activate_account(page, register_url)
                
                if not registration_success:
                    logging.error("Failed to register and activate account")
                    return False
                
                # الحصول على بيانات الحساب المسجل من نفس الجلسة
                from utils.account_manager import get_latest_account
                session_id = getattr(self, 'current_session_id', None)
                account_data = get_latest_account(session_id=session_id)
                if not account_data:
                    logging.error("Failed to get registered account data")
                    return False
                
                email_id = account_data.get('email')
                password = account_data.get('password')
                
                if not email_id or not password:
                    logging.error("Missing account credentials")
                    return False
                
                logging.info(f"Using registered account: {email_id}")
                
                # التحقق من أننا لم نسجل الدخول بالفعل من صفحة التفعيل
                skip_normal_login = getattr(self, 'skip_normal_login', False)
                
                if not skip_normal_login:
                    # تسجيل الدخول
                    self._navigate_to_portal(page, vfs_url)
                    self.pre_login_steps(page)

                    try:
                        self.login(page, email_id, password)
                        logging.info("Logged in successfully")
                    except Exception as exc:
                        raise LoginError(
                            "\033[1;31mLogin failed. "
                            "Please verify your username and password by logging in manually and try again.\033[0m"
                        ) from exc
                    
                    # الضغط على "Start New Booking" بعد تسجيل الدخول (استخدام الدالة المحسنة)
                    logging.info("🔄 Searching for 'Start New Booking' button after login...")
                    start_booking_clicked = self._click_start_new_booking_button(page, "after login")
                    
                    if not start_booking_clicked:
                        logging.warning("⚠️ Could not click 'Start New Booking' button after multiple attempts. Continuing anyway...")
                else:
                    logging.info("✅ Already logged in from activation page, skipping normal login flow...")
                    # إعادة تعيين العلامة
                    self.skip_normal_login = False
                
                # التحقق من رسالة "This account is currently inactive" بعد تسجيل الدخول
                try:
                    inactive_selectors = [
                        'text=This account is currently inactive',
                        'text=click here',
                        '.activate-email',
                        'span.activate-email',
                        'div.Warning',
                        '.alert:has-text("inactive")'
                    ]
                    inactive_found = False
                    for selector in inactive_selectors:
                        try:
                            inactive_element = page.locator(selector).first
                            if inactive_element.is_visible(timeout=5000):
                                logging.warning("⚠ Account is inactive. Checking email for activation link...")
                                inactive_found = True
                                break
                        except Exception:
                            continue
                    
                    # حلقة للتحقق من رسالة inactive وإعادة التفعيل إذا لزم الأمر
                    max_activation_retries = 3
                    activation_retry_count = 0
                    
                    while inactive_found and activation_retry_count < max_activation_retries:
                        # البحث عن رابط التفعيل الأخير من الإيميل
                        from utils.email_reader import get_activation_link_from_email
                        logging.info(f"Searching for latest activation email (attempt {activation_retry_count + 1}/{max_activation_retries})...")
                        activation_link = get_activation_link_from_email(
                            sender="donotreply@vfsglobal.com",
                            subject_keyword="Welcome",
                            timeout=300,
                            email_to=email_id  # البحث عن رسالة موجهة لهذا الحساب تحديداً
                        )
                        
                        if activation_link:
                            logging.info(f"Found activation link, opening: {activation_link[:100]}...")
                            
                            # فتح رابط التفعيل في تبويب جديد
                            activation_page = context.new_page()
                            activation_page.goto(activation_link, wait_until="domcontentloaded", timeout=90000)
                            
                            # انتظار تحميل الصفحة بالكامل
                            try:
                                activation_page.wait_for_load_state("networkidle", timeout=60000)
                                logging.info("Activation page loaded successfully")
                            except Exception:
                                logging.debug("Networkidle timeout during activation, waiting additional time...")
                            
                            # انتظار عشوائي بين 20-30 ثانية لضمان اكتمال التفعيل (تقليل الوقت)
                            wait_time = random.randint(20, 30)  # تقليل من 25-35 إلى 20-30
                            logging.info(f"Waiting {wait_time} seconds for activation to complete...")
                            activation_page.wait_for_timeout(wait_time * 1000)
                            
                            # الانتظار حتى يظهر فورم تسجيل الدخول بعد التفعيل (حتى 30 ثانية)
                            logging.info("Waiting for login form to appear after activation...")
                            login_form_selectors = [
                                '#email',
                                '#password',
                                'input[formcontrolname="username"]',
                                'input[formcontrolname="password"]',
                                '#mat-input-0',
                                '#mat-input-1',
                                'input[id="inputEmail"]',
                                'button:has-text("Sign In")',
                                'button[type="submit"]'
                            ]
                            
                            login_form_found = False
                            max_wait_time = 15  # تقليل من 30 إلى 15 ثانية
                            wait_start = time.time()
                            
                            while (time.time() - wait_start) < max_wait_time:
                                for selector in login_form_selectors:
                                    try:
                                        element = activation_page.locator(selector).first
                                        if element.is_visible(timeout=1000):  # تقليل من 2000 إلى 1000
                                            logging.info(f"✅ Login form detected after activation (found: {selector})")
                                            login_form_found = True
                                            break
                                    except Exception:
                                        continue
                                
                                if login_form_found:
                                    break
                                
                                # انتظار قليل قبل المحاولة التالية
                                activation_page.wait_for_timeout(1000)  # تقليل من 2000 إلى 1000
                            
                            # التحقق من أن الصفحة تطلب تسجيل دخول (حتى لو لم يظهر الفورم بعد)
                            # قد تكون الصفحة قد انتقلت إلى صفحة تسجيل الدخول مباشرة
                            current_url = activation_page.url
                            requires_login = False
                            
                            # التحقق من URL أو محتوى الصفحة
                            if "login" in current_url.lower() or "signin" in current_url.lower():
                                requires_login = True
                                logging.info("🔐 Activation page redirected to login page. Login required.")
                            
                            # إذا لم يظهر فورم تسجيل الدخول، التحقق مرة أخرى بعد الانتظار
                            if not login_form_found:
                                logging.info("🔄 Login form not found immediately. Checking if login is required...")
                                activation_page.wait_for_timeout(2000)
                                
                                # محاولة أخرى للعثور على فورم تسجيل الدخول
                                for selector in login_form_selectors:
                                    try:
                                        element = activation_page.locator(selector).first
                                        if element.is_visible(timeout=3000):
                                            logging.info(f"✅ Login form detected after additional wait (found: {selector})")
                                            login_form_found = True
                                            requires_login = True
                                            break
                                    except Exception:
                                        continue
                            
                            # إذا ظهر فورم تسجيل الدخول أو تطلب تسجيل الدخول، تسجيل الدخول مباشرة من نفس الصفحة
                            if login_form_found or requires_login:
                                logging.info("🔐 Login required! Attempting to login from activation page...")
                                try:
                                    # تنفيذ خطوات ما قبل تسجيل الدخول
                                    self.pre_login_steps(activation_page)
                                    
                                    # تسجيل الدخول مباشرة من نفس الصفحة
                                    self.login(activation_page, email_id, password)
                                    logging.info("✅ Successfully logged in from activation page!")
                                    
                                    # الضغط على "Start New Booking" بعد تسجيل الدخول من صفحة التفعيل
                                    logging.info("🔄 Searching for 'Start New Booking' button after login from activation page...")
                                    start_booking_clicked = self._click_start_new_booking_button(activation_page, "after login from activation page")
                                    
                                    if not start_booking_clicked:
                                        logging.warning("⚠️ Could not click 'Start New Booking' button after login from activation page")
                                    
                                    # استخدام صفحة التفعيل (التي أصبحت الآن صفحة تسجيل الدخول) بدلاً من الصفحة القديمة
                                    page.close()
                                    page = activation_page
                                    
                                    # تحديث حالة الحساب
                                    from utils.account_manager import update_account
                                    update_account(email_id, {
                                        'activated': True,
                                        'activated_at': datetime.now().isoformat()
                                    })
                                    
                                    logging.info(f"✅ Account {email_id} activated and logged in successfully!")
                                    
                                    # التحقق بسرعة من رسالة inactive بعد تسجيل الدخول (تقليل الوقت)
                                    inactive_found = False
                                    for selector in inactive_selectors:
                                        try:
                                            inactive_element = page.locator(selector).first
                                            if inactive_element.is_visible(timeout=2000):  # تقليل من 5000 إلى 2000
                                                logging.warning("⚠ Account still inactive after activation. Retrying...")
                                                inactive_found = True
                                                activation_retry_count += 1
                                                break
                                        except Exception:
                                            continue
                                    
                                    # إذا لم تظهر رسالة inactive، نخرج من الحلقة (لا حاجة لإعادة تسجيل الدخول)
                                    if not inactive_found:
                                        logging.info("✅ Account is now active and logged in!")
                                        # تخطي تسجيل الدخول مرة أخرى - نحن بالفعل مسجلين دخول
                                        self.skip_normal_login = True
                                        break
                                    else:
                                        continue
                                        
                                except Exception as login_error:
                                    logging.warning(f"Login from activation page failed: {login_error}")
                                    # إغلاق تبويب التفعيل والمحاولة من صفحة جديدة
                                    activation_page.close()
                                    
                                    # تحديث حالة الحساب
                                    from utils.account_manager import update_account
                                    update_account(email_id, {
                                        'activated': True,
                                        'activated_at': datetime.now().isoformat()
                                    })
                                    
                                    logging.info(f"✅ Account {email_id} activated successfully!")
                                    
                                    # إعادة تسجيل الدخول من صفحة جديدة
                                    logging.info("Re-logging in after activation...")
                                    login_page = context.new_page()
                                    self._navigate_to_portal(login_page, vfs_url)
                                    self.pre_login_steps(login_page)
                                    
                                    try:
                                        self.login(login_page, email_id, password)
                                        logging.info("Re-logged in successfully after activation")
                                        
                                        # الضغط على "Start New Booking" بعد إعادة تسجيل الدخول
                                        logging.info("🔄 Searching for 'Start New Booking' button after re-login...")
                                        start_booking_clicked = self._click_start_new_booking_button(login_page, "after re-login")
                                        
                                        if not start_booking_clicked:
                                            logging.warning("⚠️ Could not click 'Start New Booking' button after re-login")
                                        
                                        # استخدام الصفحة الجديدة
                                        page.close()
                                        page = login_page
                                        
                                        # التحقق مرة أخرى من رسالة inactive
                                        inactive_found = False
                                        for selector in inactive_selectors:
                                            try:
                                                inactive_element = page.locator(selector).first
                                                if inactive_element.is_visible(timeout=5000):
                                                    logging.warning("⚠ Account still inactive after activation. Retrying...")
                                                    inactive_found = True
                                                    activation_retry_count += 1
                                                    break
                                            except Exception:
                                                continue
                                        
                                        if not inactive_found:
                                            logging.info("✅ Account is now active!")
                                            break
                                        else:
                                            continue
                                            
                                    except Exception as login_exc:
                                        logging.warning(f"Login failed after activation: {login_exc}")
                                        login_page.close()
                                        activation_retry_count += 1
                                        if activation_retry_count < max_activation_retries:
                                            logging.info("Retrying activation...")
                                            continue
                                        else:
                                            raise LoginError(
                                                "\033[1;31mLogin failed after activation. "
                                                "Please verify your account manually.\033[0m"
                                            ) from login_exc
                            else:
                                # لم يظهر فورم تسجيل الدخول، إغلاق تبويب التفعيل والمتابعة بالطريقة العادية
                                logging.info("Login form not found after activation, proceeding with normal login flow...")
                                activation_page.close()
                                
                                # تحديث حالة الحساب
                                from utils.account_manager import update_account
                                update_account(email_id, {
                                    'activated': True,
                                    'activated_at': datetime.now().isoformat()
                                })
                                
                                logging.info(f"✅ Account {email_id} activated successfully!")
                                
                                # إعادة تسجيل الدخول
                                logging.info("Re-logging in after activation...")
                                login_page = context.new_page()
                                self._navigate_to_portal(login_page, vfs_url)
                                self.pre_login_steps(login_page)
                                
                                try:
                                    self.login(login_page, email_id, password)
                                    logging.info("Re-logged in successfully after activation")
                                    
                                    # الضغط على "Start New Booking" بعد إعادة تسجيل الدخول
                                    logging.info("🔄 Searching for 'Start New Booking' button after re-login...")
                                    start_booking_clicked = False
                                    
                                    # استخدام نفس قائمة selectors المتعددة
                                    start_booking_selectors = [
                                        ('xpath', '/html/body/app-root/div/main/div/app-dashboard/section[1]/div/div[1]/div[2]/button'),
                                        ('role', 'button', {'name': 'Start New Booking'}),
                                        ('xpath', '//app-dashboard//section[1]//button'),
                                        ('xpath', '//button[contains(text(), "Start New Booking")]'),
                                        ('xpath', '//button[contains(@class, "btn-brand-orange") and contains(., "Start New Booking")]'),
                                        ('text', 'Start New Booking'),
                                        ('button', 'text=Start New Booking'),
                                        ('button:has-text("Start New Booking")'),
                                        ('button[aria-label*="Start New Booking"]'),
                                        ('button[aria-label*="start new booking"]'),
                                    ]
                                    
                                    for attempt in range(5):  # زيادة عدد المحاولات إلى 5
                                        try:
                                            logging.info(f"🔄 Attempt {attempt + 1}/5 to find and click 'Start New Booking' button after re-login...")
                                            
                                            # انتظار تحميل الصفحة أولاً
                                            login_page.wait_for_load_state("networkidle", timeout=8000)
                                            login_page.wait_for_timeout(1500)
                                            
                                            # محاولة استخدام selectors مختلفة
                                            for selector_item in start_booking_selectors:
                                                try:
                                                    selector_type = selector_item[0]
                                                    selector_value = selector_item[1] if len(selector_item) > 1 else None
                                                    
                                                    button = None
                                                    if selector_type == 'role':
                                                        role_name = selector_value
                                                        role_options = selector_item[2] if len(selector_item) > 2 else {}
                                                        button = login_page.get_by_role(role_name, **role_options, timeout=8000)
                                                    elif selector_type == 'xpath':
                                                        button = login_page.locator(selector_value, timeout=8000)
                                                    elif selector_type == 'text':
                                                        button = login_page.get_by_text(selector_value, timeout=8000)
                                                    else:
                                                        button = login_page.locator(selector_value, timeout=8000)
                                                    
                                                    if button and button.is_visible(timeout=8000):
                                                        selector_display = selector_value[:50] + '...' if selector_value and len(str(selector_value)) > 50 else selector_value
                                                        logging.info(f"✅ Found 'Start New Booking' button using {selector_type}: {selector_display}")
                                                        
                                                        # محاولة النقر على الزر
                                                        button.click(timeout=15000)
                                                        login_page.wait_for_timeout(3000)
                                                        logging.info("✅ Successfully clicked 'Start New Booking' button after re-login")
                                                        start_booking_clicked = True
                                                        break
                                                except Exception as selector_exc:
                                                    logging.debug(f"Selector {selector_item} failed: {selector_exc}")
                                                    continue
                                            
                                            if start_booking_clicked:
                                                break
                                                
                                            # انتظار قليل قبل المحاولة التالية
                                            login_page.wait_for_timeout(2500)
                                            
                                        except Exception as attempt_exc:
                                            logging.debug(f"Attempt {attempt + 1} failed: {attempt_exc}")
                                            login_page.wait_for_timeout(2000)
                                            continue
                                    
                                    if not start_booking_clicked:
                                        logging.warning("⚠️ Could not click 'Start New Booking' button after re-login")
                                    
                                    # استخدام الصفحة الجديدة
                                    page.close()
                                    page = login_page
                                    
                                    # التحقق مرة أخرى من رسالة inactive بعد إعادة تسجيل الدخول
                                    inactive_found = False
                                    for selector in inactive_selectors:
                                        try:
                                            inactive_element = page.locator(selector).first
                                            if inactive_element.is_visible(timeout=5000):
                                                logging.warning("⚠ Account still inactive after activation. Retrying...")
                                                inactive_found = True
                                                activation_retry_count += 1
                                                break
                                        except Exception:
                                            continue
                                    
                                    # إذا لم تظهر رسالة inactive، نخرج من الحلقة
                                    if not inactive_found:
                                        logging.info("✅ Account is now active!")
                                        break
                                    else:
                                        continue
                                        
                                except Exception as login_exc:
                                    logging.warning(f"Login failed after activation: {login_exc}")
                                    login_page.close()
                                    activation_retry_count += 1
                                    if activation_retry_count < max_activation_retries:
                                        logging.info("Retrying activation...")
                                        continue
                                    else:
                                        raise LoginError(
                                            "\033[1;31mLogin failed after activation. "
                                            "Please verify your account manually.\033[0m"
                                        ) from login_exc
                            
                            # التحقق مرة أخرى من رسالة inactive بعد إعادة تسجيل الدخول
                            inactive_found = False
                            for selector in inactive_selectors:
                                try:
                                    inactive_element = page.locator(selector).first
                                    if inactive_element.is_visible(timeout=5000):
                                        logging.warning("⚠ Account still inactive after activation. Retrying...")
                                        inactive_found = True
                                        activation_retry_count += 1
                                        break
                                except Exception:
                                    continue
                            
                            # إذا لم تظهر رسالة inactive، نخرج من الحلقة
                            if not inactive_found:
                                logging.info("✅ Account is now active!")
                                break
                        else:
                            logging.error("Could not find activation link in email. Please activate manually.")
                            if activation_retry_count < max_activation_retries - 1:
                                activation_retry_count += 1
                                logging.info(f"Retrying... (attempt {activation_retry_count + 1}/{max_activation_retries})")
                                time.sleep(5)
                                continue
                            else:
                                return False
                    
                    if inactive_found and activation_retry_count >= max_activation_retries:
                        logging.error("Failed to activate account after multiple attempts.")
                        return False
                except Exception as e:
                    logging.debug(f"Error checking inactive account message: {e}")

                logging.info(f"Checking appointments for {appointment_params}")

                # حلقة مستمرة للتحقق من الحجز كل 5 ثواني
                if continuous_check:
                    check_count = 0
                    # استخدام email_id و profile_id من النطاق الخارجي
                    current_email = email_id  # email_id معرف في السطر 231
                    current_profile = started_profile_id if started_profile_id else "N/A"
                    
                    logging.info(f"🔄 بدء حلقة التحقق المستمرة (كل {check_interval} ثواني)...")
                    while True:
                        check_count += 1
                        try:
                            # في كل محاولة، نتحقق من الرابط الحالي ونعود إلى صفحة المواعيد
                            # ثم نعيد اختيار جميع الخيارات (visa center, category, sub-category)
                            logging.info(f"🔄 إعادة اختيار الخيارات للمحاولة #{check_count}...")
                            
                            # التحقق من الرابط الحالي والتأكد من أننا على صفحة المواعيد
                            current_url = page.url
                            target_urls = [
                                "https://visa.vfsglobal.com/are/en/prt/dashboard#/appointment-details",
                                "https://visa.vfsglobal.com/are/en/prt/application-detail"
                            ]
                            
                            # التحقق من أننا على إحدى الصفحات الصحيحة
                            is_on_correct_page = (
                                "#/appointment-details" in current_url and "dashboard" in current_url
                            ) or "application-detail" in current_url
                            
                            # التحقق من وجود زر "Start New Booking" والضغط عليه إذا كان موجوداً (احتياطي)
                            try:
                                logging.info("🔍 التحقق من وجود زر 'Start New Booking' قبل بدء التحقق...")
                                start_booking_clicked = self._click_start_new_booking_button(page, f"before check #{check_count}")
                                if start_booking_clicked:
                                    logging.info("✅ تم الضغط على 'Start New Booking' بنجاح قبل التحقق")
                                    page.wait_for_timeout(2000)  # انتظار تحميل الصفحة
                                else:
                                    logging.debug("⚠️ لم يتم العثور على زر 'Start New Booking' أو فشل الضغط - المتابعة")
                            except Exception as btn_check_error:
                                logging.debug(f"خطأ في التحقق من زر 'Start New Booking': {btn_check_error} - المتابعة")
                            
                            if not is_on_correct_page:
                                logging.info(f"📍 الرابط الحالي: {current_url}")
                                # لا نعمل refresh - فقط نحاول الضغط على زر "Start New Booking" للانتقال
                                # محاولة البحث عن زر "Start New Booking" للانتقال إلى صفحة الحجز
                                navigation_success = False
                                try:
                                    logging.info("🔍 البحث عن زر 'Start New Booking' للانتقال إلى صفحة الحجز...")
                                    start_booking_clicked = self._click_start_new_booking_button(page, f"navigation before check #{check_count}")
                                    if start_booking_clicked:
                                        logging.info("✅ تم الانتقال إلى صفحة المواعيد بنجاح عبر زر 'Start New Booking'")
                                        navigation_success = True
                                        page.wait_for_timeout(2000)
                                except Exception as nav_exc:
                                    logging.debug(f"⚠️ فشل العثور على زر 'Start New Booking': {nav_exc}")
                                
                                if not navigation_success:
                                    logging.warning("⚠️ لم يتم العثور على زر 'Start New Booking' - المتابعة على الصفحة الحالية")
                            else:
                                logging.info(f"✅ الرابط الحالي صحيح: {current_url}")
                                # التأكد من أن الصفحة محملة بشكل صحيح (بدون refresh)
                                try:
                                    page.wait_for_load_state("networkidle", timeout=10000)
                                except Exception:
                                    pass
                            
                            # التحقق السريع من وجود زر "Start New Booking" والضغط عليه إذا كان موجوداً (احتياطي)
                            # هذا مهم لأن الصفحة قد ترجع أحياناً إلى الصفحة السابقة التي تحتوي على الزر
                            # نسريع العملية - محاولة واحدة فقط
                            try:
                                # محاولة سريعة جداً باستخدام JavaScript فقط
                                button_clicked = page.evaluate("""
                                    (function() {
                                        try {
                                            let btn = null;
                                            
                                            // محاولة 1: XPath المحدد
                                            const xpathResult = document.evaluate(
                                                '/html/body/app-root/div/main/div/app-dashboard/section[1]/div/div[1]/div[2]/button',
                                                document,
                                                null,
                                                XPathResult.FIRST_ORDERED_NODE_TYPE,
                                                null
                                            );
                                            if (xpathResult.singleNodeValue) {
                                                btn = xpathResult.singleNodeValue;
                                            }
                                            
                                            // محاولة 2: البحث بالكلاس
                                            if (!btn) {
                                                btn = document.querySelector('button.btn-brand-orange');
                                            }
                                            
                                            // محاولة 3: البحث بالنص
                                            if (!btn) {
                                                const allButtons = Array.from(document.querySelectorAll('button'));
                                                for (let b of allButtons) {
                                                    if (b.textContent && b.textContent.includes('Start New Booking')) {
                                                        btn = b;
                                                        break;
                                                    }
                                                }
                                            }
                                            
                                            if (btn) {
                                                // جعل الزر مرئياً
                                                btn.style.cssText = 'display: block !important; visibility: visible !important; opacity: 1 !important;';
                                                btn.classList.remove('d-none');
                                                
                                                // Scroll والنقر
                                                btn.scrollIntoView({ behavior: 'instant', block: 'center' });
                                                
                                                const rect = btn.getBoundingClientRect();
                                                const x = rect.left + rect.width / 2;
                                                const y = rect.top + rect.height / 2;
                                                
                                                // محاكاة events
                                                ['mouseenter', 'mouseover', 'mousedown', 'mouseup', 'click'].forEach(type => {
                                                    const evt = new MouseEvent(type, {
                                                        view: window,
                                                        bubbles: true,
                                                        cancelable: true,
                                                        clientX: x,
                                                        clientY: y,
                                                        buttons: 1
                                                    });
                                                    btn.dispatchEvent(evt);
                                                });
                                                
                                                btn.click();
                                                
                                                return true;
                                            }
                                            return false;
                                        } catch(e) {
                                            return false;
                                        }
                                    })();
                                """)
                                
                                if button_clicked:
                                    logging.info("✅ تم الضغط على 'Start New Booking' بنجاح (محاولة سريعة)")
                                    page.wait_for_timeout(1500)  # انتظار قصير
                                else:
                                    logging.debug("ℹ️ لم يتم العثور على زر 'Start New Booking' - المتابعة مباشرة")
                            except Exception as btn_check_error:
                                logging.debug(f"ℹ️ خطأ في التحقق السريع من زر 'Start New Booking': {btn_check_error} - المتابعة مباشرة")
                            
                            # التحقق من نافذة Cloudflare Captcha والضغط على زر Submit إذا ظهرت
                            try:
                                cloudflare_selectors = [
                                    'mat-dialog-container:has-text("Verify Captcha")',
                                    'app-cloudflare-dialog',
                                    'text=Verify Captcha',
                                    'mat-dialog-title:has-text("Verify Captcha")',
                                    'mat-dialog-container[role="dialog"]'
                                ]
                                
                                cloudflare_dialog_found = False
                                for selector in cloudflare_selectors:
                                    try:
                                        element = page.locator(selector).first
                                        if element.is_visible(timeout=3000):
                                            logging.info("🔍 تم اكتشاف نافذة Cloudflare Captcha - انتظار 5 ثوانٍ ثم الضغط على Submit...")
                                            cloudflare_dialog_found = True
                                            break
                                    except Exception:
                                        continue
                                
                                if cloudflare_dialog_found:
                                    # انتظار 5 ثوانٍ كما طلب المستخدم
                                    page.wait_for_timeout(5000)
                                    
                                    # محاولة الضغط على زر Submit
                                    submit_button_selectors = [
                                        '/html/body/div[4]/div[2]/div/mat-dialog-container/div/div/app-cloudflare-dialog/div/mat-dialog-actions/div/button',
                                        'mat-dialog-actions button:has-text("Submit")',
                                        'button.mat-mdc-raised-button:has-text("Submit")',
                                        'app-cloudflare-dialog button:has-text("Submit")',
                                        'mat-dialog-container button.btn-brand-orange'
                                    ]
                                    
                                    submit_clicked = False
                                    for submit_selector in submit_button_selectors:
                                        try:
                                            submit_button = page.locator(submit_selector).first
                                            if submit_button.is_visible(timeout=5000):
                                                submit_button.click(timeout=10000)
                                                logging.info("✅ تم الضغط على زر Submit في نافذة Cloudflare Captcha")
                                                submit_clicked = True
                                                page.wait_for_timeout(2000)  # انتظار بعد الضغط
                                                break
                                        except Exception:
                                            continue
                                    
                                    if not submit_clicked:
                                        logging.warning("⚠️ لم يتم العثور على زر Submit في نافذة Cloudflare Captcha")
                            except Exception as cf_error:
                                logging.debug(f"خطأ في التحقق من نافذة Cloudflare Captcha: {cf_error}")
                            
                            # التحقق من رسالة "Permission Issue (429201)" قبل التحقق من الحجز
                            permission_issue_detected = False
                            try:
                                # البحث عن رسالة Permission Issue
                                permission_selectors = [
                                    'text=Permission Issue',
                                    'text=429201',
                                    'text=Cooldown Period',
                                    'text=multiple requests within a short period',
                                    'app-not-found:has-text("Permission Issue")',
                                    'h2:has-text("Permission Issue")'
                                ]
                                
                                for selector in permission_selectors:
                                    try:
                                        permission_element = page.locator(selector).first
                                        if permission_element.is_visible(timeout=3000):
                                            logging.warning(f"⚠️ [النافذة #{window_number}] تم اكتشاف رسالة Permission Issue (429201)!")
                                            permission_issue_detected = True
                                            break
                                    except Exception:
                                        continue
                                
                                # التحقق أيضاً من محتوى الصفحة
                                if not permission_issue_detected:
                                    try:
                                        page_text = page.inner_text("body", timeout=3000)
                                        if "Permission Issue" in page_text and "429201" in page_text:
                                            logging.warning(f"⚠️ [النافذة #{window_number}] تم اكتشاف رسالة Permission Issue في محتوى الصفحة!")
                                            permission_issue_detected = True
                                    except Exception:
                                        pass
                                
                            except Exception as e:
                                logging.debug(f"Error checking for permission issue: {e}")
                            
                            # إذا ظهرت رسالة Permission Issue، إعادة إنشاء البروفايل والحساب
                            if permission_issue_detected:
                                logging.info(f"🔄 [النافذة #{window_number}] إعادة إنشاء البروفايل والحساب بسبب Permission Issue...")
                                
                                # إغلاق المتصفح الحالي
                                try:
                                    page.close()
                                    context.close()
                                    if browser:
                                        browser.close()
                                except Exception:
                                    pass
                                
                                # إيقاف وحذف البروفايل GPM إذا كان موجوداً
                                if use_gpm_profile and started_profile_id:
                                    try:
                                        import requests
                                        api_url = gpm_section.get("api_url", "http://127.0.0.1:14517")
                                        
                                        # إيقاف البروفايل أولاً
                                        try:
                                            stop_path = f"/api/v3/profiles/stop/{started_profile_id}"
                                            requests.get(f"{api_url}{stop_path}", timeout=10)
                                            logging.info(f"✅ [النافذة #{window_number}] تم إيقاف البروفايل {started_profile_id}")
                                        except Exception:
                                            pass
                                        
                                        # حذف البروفايل
                                        try:
                                            delete_path = f"/api/v3/profiles/{started_profile_id}"
                                            requests.delete(f"{api_url}{delete_path}", timeout=10)
                                            logging.info(f"🗑️ [النافذة #{window_number}] تم حذف البروفايل {started_profile_id}")
                                        except Exception:
                                            logging.warning(f"⚠️ [النافذة #{window_number}] فشل حذف البروفايل {started_profile_id}")
                                    except Exception as e:
                                        logging.warning(f"⚠️ [النافذة #{window_number}] خطأ في إدارة البروفايل: {e}")
                                
                                # إعادة تشغيل البوت (سيتم إنشاء بروفايل وحساب جديد)
                                logging.info(f"🔄 [النافذة #{window_number}] إعادة تشغيل البوت مع بروفايل جديد...")
                                
                                # تعيين browser و context إلى None لتجنب إغلاقهما مرة أخرى في finally
                                browser = None
                                context = None
                                page = None
                                
                                return False  # إرجاع False لإعادة المحاولة من run_vfs_bot.py
                            
                            # الآن نتحقق من الحجز (سيقوم check_for_appontment بإعادة اختيار الخيارات)
                            dates = self.check_for_appontment(page, appointment_params)
                            if dates:
                                logging.info(
                                    f"\033[1;32mFound appointments on: {', '.join(dates)} \033[0m"
                                )
                                # إرسال إشعار مع تفاصيل كاملة
                                self.notify_appointment(
                                    appointment_params, 
                                    dates,
                                    profile_id=current_profile,
                                    account_email=current_email
                                )
                                appointment_found = True
                                break
                            else:
                                logging.info(
                                    f"\033[1;33mNo appointments found (check #{check_count}). Waiting {check_interval} seconds...\033[0m"
                                )
                                page.wait_for_timeout(check_interval * 1000)
                        except Exception as exc:
                            logging.error(f"Appointment check failed: {exc}")
                            # في حالة الخطأ، ننتظر ثم نحاول مرة أخرى
                            page.wait_for_timeout(check_interval * 1000)
                else:
                    # التحقق مرة واحدة فقط (السلوك القديم)
                    # تعريف current_email و current_profile للاستخدام في notify_appointment
                    current_email = email_id  # email_id معرف في السطر 231
                    current_profile = started_profile_id if started_profile_id else "N/A"
                    
                    # التحقق من رسالة Permission Issue أولاً
                    permission_issue_detected = False
                    try:
                        permission_selectors = [
                            'text=Permission Issue',
                            'text=429201',
                            'text=Cooldown Period',
                            'app-not-found:has-text("Permission Issue")',
                            'h2:has-text("Permission Issue")'
                        ]
                        for selector in permission_selectors:
                            try:
                                if page.locator(selector).first.is_visible(timeout=3000):
                                    logging.warning("⚠️ تم اكتشاف رسالة Permission Issue (429201)!")
                                    permission_issue_detected = True
                                    break
                            except Exception:
                                continue
                        if not permission_issue_detected:
                            try:
                                page_text = page.inner_text("body", timeout=3000)
                                if "Permission Issue" in page_text and "429201" in page_text:
                                    logging.warning("⚠️ تم اكتشاف رسالة Permission Issue في محتوى الصفحة!")
                                    permission_issue_detected = True
                            except Exception:
                                pass
                    except Exception:
                        pass
                    
                    if permission_issue_detected:
                        logging.info("🔄 إعادة إنشاء البروفايل والحساب بسبب Permission Issue...")
                        # إغلاق المتصفح الحالي
                        try:
                            page.close()
                            context.close()
                            if browser:
                                browser.close()
                        except Exception:
                            pass
                        # إيقاف وحذف البروفايل GPM إذا كان موجوداً
                        if use_gpm_profile and started_profile_id:
                            try:
                                import requests
                                api_url = gpm_section.get("api_url", "http://127.0.0.1:14517")
                                try:
                                    requests.get(f"{api_url}/api/v3/profiles/stop/{started_profile_id}", timeout=10)
                                    logging.info(f"✅ تم إيقاف البروفايل {started_profile_id}")
                                except Exception:
                                    pass
                                try:
                                    requests.delete(f"{api_url}/api/v3/profiles/{started_profile_id}", timeout=10)
                                    logging.info(f"🗑️ تم حذف البروفايل {started_profile_id}")
                                except Exception:
                                    logging.warning(f"⚠️ فشل حذف البروفايل {started_profile_id}")
                            except Exception as e:
                                logging.warning(f"⚠️ خطأ في إدارة البروفايل: {e}")
                        
                        # تعيين browser و context إلى None لتجنب إغلاقهما مرة أخرى في finally
                        browser = None
                        context = None
                        page = None
                        
                        return False  # إرجاع False لإعادة المحاولة
                    
                    try:
                        dates = self.check_for_appontment(page, appointment_params)
                        if dates:
                            logging.info(
                                f"\033[1;32mFound appointments on: {', '.join(dates)} \033[0m"
                            )
                            # إرسال إشعار مع تفاصيل كاملة (profile_id و account_email)
                            self.notify_appointment(
                                appointment_params, 
                                dates,
                                profile_id=current_profile,
                                account_email=current_email
                            )
                            appointment_found = True
                        else:
                            logging.info(
                                "\033[1;33mNo appointments found for the specified criteria.\033[0m"
                            )
                    except Exception as exc:
                        logging.error(f"Appointment check failed: {exc}")
            finally:
                if browser is not None:
                    browser.close()
                if (
                    use_gpm_profile
                    and started_profile_id
                    and str(gpm_section.get("auto_stop", "true")).lower() == "true"
                ):
                    try:
                        # إيقاف البروفايل عبر API مباشرة (استخدام API الصحيح: /api/v3/profiles/stop/{id})
                        import requests
                        api_url = gpm_section.get("api_url", "http://127.0.0.1:14517")
                        stop_path = f"/api/v3/profiles/stop/{started_profile_id}"
                        requests.get(f"{api_url}{stop_path}", timeout=10)
                        logging.info(f"Stopped profile {started_profile_id}")
                    except Exception as exc:  # noqa: broad-exception-caught
                        logging.warning(
                            "Failed to stop GPM profile %s: %s",
                            started_profile_id,
                            exc,
                        )
        return appointment_found

    def _select_browser_profile(self, browser_section: Dict[str, str]) -> Dict[str, Any]:
        # Create a new dict copy instead of deepcopy for better performance
        base_profile = random.choice(REALISTIC_BROWSER_PROFILES)
        profile = {
            "user_agent": base_profile["user_agent"],
            "viewport": base_profile["viewport"].copy(),
            "locale": base_profile["locale"],
            "timezone_id": base_profile["timezone_id"],
            "languages": base_profile["languages"].copy(),
            "platform": base_profile["platform"],
            "hardware_concurrency": base_profile["hardware_concurrency"],
            "device_memory": base_profile["device_memory"],
            "color_scheme": base_profile["color_scheme"],
            "device_scale_factor": base_profile["device_scale_factor"],
        }

        user_agent_override = browser_section.get("user_agent")
        if user_agent_override:
            profile["user_agent"] = user_agent_override

        locale_override = browser_section.get("locale")
        if locale_override:
            profile["locale"] = locale_override
            language_base = locale_override.split("-")[0]
            secondary_language = browser_section.get("secondary_language", language_base)
            profile["languages"] = [locale_override, secondary_language]

        timezone_override = browser_section.get("timezone")
        if timezone_override:
            profile["timezone_id"] = timezone_override

        try:
            width = int(browser_section.get("viewport_width", 0))
            height = int(browser_section.get("viewport_height", 0))
            if width > 0 and height > 0:
                profile["viewport"] = {"width": width, "height": height}
        except (TypeError, ValueError):
            pass

        color_scheme = browser_section.get("color_scheme")
        if color_scheme in {"light", "dark"}:
            profile["color_scheme"] = color_scheme

        return profile

    def _launch_browser(
        self,
        playwright_runner,
        browser_type: str,
        headless: bool,
        browser_section: Dict[str, str],
    ):
        launch_args: Dict[str, Any] = {"headless": headless}
        
        # محاولة استخدام بروكسي من الملف إذا كان موجوداً
        from utils.proxy_manager import get_random_proxy, validate_proxy_format
        from pathlib import Path
        
        proxy_file = Path("proxies.txt")
        if proxy_file.exists() and proxy_file.stat().st_size > 0:
            proxy = get_random_proxy("proxies.txt")
            if proxy:
                proxy_settings = self._build_playwright_proxy(proxy.strip(), validate_proxy_format)
                if proxy_settings:
                    launch_args["proxy"] = proxy_settings
                    logging.info(f"Using proxy from file: {self._mask_proxy(proxy)}")
                else:
                    logging.warning(f"⚠️ Ignoring invalid proxy format: {proxy[:50]}...")

        browser_launcher = getattr(playwright_runner, browser_type, None)
        if browser_launcher is None:
            logging.warning(
                f"Browser type '{browser_type}' is not available. Falling back to chromium."
            )
            browser_launcher = playwright_runner.chromium
            browser_type = "chromium"

        if browser_type == "chromium":
            launch_args["args"] = CHROMIUM_STEALTH_ARGS

        return browser_launcher.launch(**launch_args)

    def _create_context(self, browser, profile: Dict[str, Any]):
        context = browser.new_context(
            viewport=profile["viewport"],
            user_agent=profile["user_agent"],
            locale=profile["locale"],
            timezone_id=profile["timezone_id"],
            permissions=["geolocation"],
            color_scheme=profile["color_scheme"],
            device_scale_factor=profile["device_scale_factor"],
            has_touch=False,
            is_mobile=False,
            java_script_enabled=True,
        )
        context.set_default_navigation_timeout(70000)
        context.set_default_timeout(45000)
        return context
    
    def _build_playwright_proxy(
        self, raw_proxy: str, validator
    ) -> Optional[Dict[str, str]]:
        """
        تحويل سطر البروكسي إلى إعدادات Playwright مع دعم بيانات الدخول
        الصيغ المدعومة: 
        - IP:Port
        - IP:Port:User:Pass
        - http(s)://IP:Port(:User:Pass)
        - socks5://IP:Port(:User:Pass)
        """
        if not raw_proxy:
            return None
        
        proxy = raw_proxy.strip()
        scheme = "http"
        
        # استخراج البروتوكول إن وجد
        if "://" in proxy:
            scheme, proxy = proxy.split("://", 1)
        
        parts = proxy.split(":")
        if len(parts) < 2:
            return None
        
        host, port = parts[0], parts[1]
        username = parts[2] if len(parts) >= 3 else None
        password = parts[3] if len(parts) >= 4 else None
        
        server = f"{scheme}://{host}:{port}"
        
        if not validator(f"{host}:{port}"):
            return None
        
        proxy_config: Dict[str, str] = {"server": server}
        if username and password:
            proxy_config["username"] = username
            proxy_config["password"] = password
        return proxy_config
    
    def _mask_proxy(self, proxy: str) -> str:
        """إخفاء بيانات الدخول عند التسجيل"""
        if not proxy:
            return ""
        if "@" in proxy:
            host_part, cred_part = proxy.split("@", 1)
            return f"{cred_part.split(':')[0]}@***"
        parts = proxy.split(":")
        if len(parts) >= 4:
            return f"{parts[0]}:{parts[1]}:@***"
        return proxy[:50] + ("..." if len(proxy) > 50 else "")
    
    def _get_or_create_context(self, browser, browser_type: str = "chromium") -> playwright.sync_api.BrowserContext:
        """
        الحصول على context موجود أو إنشاء واحد جديد مع إعدادات محسّنة
        
        Args:
            browser: Playwright browser instance
            browser_type: نوع المتصفح ("firefox" أو "chromium")
        
        Returns:
            BrowserContext configured with stealth settings
        """
        # الحصول على context موجود أو إنشاء واحد جديد
        if browser.contexts:
            context = browser.contexts[0]
            logging.info("Using existing browser context")
        else:
            # تحديد User-Agent حسب نوع المتصفح
            if browser_type == "firefox":
                user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:131.0) Gecko/20100101 Firefox/131.0"
            else:
                user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
            
            # إنشاء context جديد بدون headers مخصصة (طبيعي)
            context = browser.new_context(
                viewport={"width": 1920, "height": 1080},
                user_agent=user_agent,
                locale="en-US",
                timezone_id="America/New_York",
                permissions=["geolocation"],
                color_scheme="light",
                device_scale_factor=1,
                has_touch=False,
                is_mobile=False,
                java_script_enabled=True,
            )
            logging.info(f"Created new browser context with enhanced stealth settings for {browser_type}")
        
        context.set_default_navigation_timeout(70000)
        context.set_default_timeout(45000)
        
        return context

    def _navigate_to_portal(self, page: playwright.sync_api.Page, vfs_url: str) -> None:
        logging.info("Loading VFS Global portal...")
        page.goto(vfs_url, wait_until="domcontentloaded", timeout=50000)  # تقليل من 70000 إلى 50000

        logging.info("Waiting for security checks to finish...")
        try:
            page.wait_for_selector("#loader", state="hidden", timeout=20000)  # تقليل من 30000 إلى 20000
        except Exception:
            logging.debug("Loader element not found or still visible after timeout.")

        try:
            page.wait_for_selector("app-root", timeout=20000)  # تقليل من 30000 إلى 20000
            page.wait_for_load_state("networkidle", timeout=30000)  # تقليل من 45000 إلى 30000
        except Exception as exc:
            logging.debug(f"Angular shell did not fully stabilize: {exc}")

        human_pause = random.randint(800, 1500)  # تقليل من 1200-2200 إلى 800-1500
        page.wait_for_timeout(human_pause)

    def _connect_to_gpm(
        self, playwright_runner, gpm_section: Dict[str, str], window_number: int = 1, total_windows: int = 1
    ) -> Tuple[
        playwright.sync_api.Browser,
        playwright.sync_api.BrowserContext,
        Optional[str],
    ]:
        """إنشاء بروفايل جديد والاتصال بـ GPM"""
        import requests
        import time
        
        # إعداد عنوان GPM
        gpm_api_url = gpm_section.get("api_url", "http://127.0.0.1:14517")
        if not gpm_api_url.startswith(("http://", "https://")):
            gpm_api_url = f"http://{gpm_api_url}"
        gpm_api_url = gpm_api_url.rstrip("/")
        
        # التحقق من توفر GPM API
        try:
            response = requests.get(f"{gpm_api_url}/api/v3/profiles", timeout=5)
            if response.status_code != 200:
                raise requests.exceptions.RequestException(f"GPM API returned status {response.status_code}")
            data = response.json()
            if not data.get("success", False):
                raise requests.exceptions.RequestException(f"GPM API returned error: {data.get('message', 'Unknown error')}")
        except requests.exceptions.RequestException as e:
            raise GpmClientError(
                f"GPM is not available at {gpm_api_url}.\n"
                f"   Please:\n"
                f"   1. Start GPM on the correct address (current: {gpm_api_url})\n"
                f"   2. Open GPM in browser and check the address in the address bar\n"
                f"   3. Update api_url in config/gpm.ini if GPM is running on a different port\n"
                f"   4. Or disable GPM by setting enabled = False in config/gpm.ini"
            ) from e
        
        # إنشاء بروفايل جديد دائماً
        logging.info("Creating new GPM profile...")
        profile_id = self._create_and_save_gpm_profile(gpm_api_url, gpm_section)
        if not profile_id:
            raise GpmClientError("Failed to create new GPM profile")
        
        # بدء البروفايل
        max_retries = 1
        
        for retry_attempt in range(max_retries):
            try:
                # بدء البروفايل عبر API مع معاملات التصغير والموضع
                logging.info(f"Starting profile {profile_id} via GPM API...")
                
                # حساب معاملات التصغير والموضع
                win_scale = 0.6  # تصغير النافذة إلى النصف
                
                # حساب موضع النافذة بناءً على رقم النافذة وعدد النوافذ
                # افتراض أن حجم النافذة الكاملة هو 1920x1080 (بعد التصغير: 960x540)
                base_width = 900  # نصف 1920
                base_height = 800  # نصف 1080
                
                # حساب عدد الأعمدة والصفوف
                cols = math.ceil(math.sqrt(total_windows))
                rows = math.ceil(total_windows / cols)
                
                # حساب موضع النافذة الحالية
                col = (window_number - 1) % cols
                row = (window_number - 1) // cols
                
                x_position = col * base_width
                y_position = row * base_height
                win_pos = f"{x_position},{y_position}"
                
                # بناء URL مع معاملات Query
                start_url = f"{gpm_api_url}/api/v3/profiles/start/{profile_id}"
                params = {
                    "win_scale": str(win_scale),
                    "win_pos": win_pos
                }
                
                logging.info(f"🪟 [النافذة #{window_number}] فتح البروفايل بحجم {win_scale} وموضع {win_pos}")
                
                response = requests.get(
                    start_url,
                    params=params,
                    timeout=60,
                )
                
                if response.status_code != 200:
                    error_text = response.text[:200] if response.text else "No error message"
                    raise GpmClientError(f"Failed to start profile: HTTP {response.status_code} - {error_text}")
                
                data = response.json()
                
                # التحقق من رسالة الخطأ من GPM
                if isinstance(data, dict) and not data.get("success", False):
                    error_message = data.get("message", "")
                    
                    # معالجة حالة ALREADY_OPEN - البروفايل مفتوح بالفعل
                    if "already_open" in error_message.lower() or "already open" in error_message.lower():
                        logging.info(f"Profile {profile_id} is already open, getting profile info directly...")
                        # الحصول على معلومات البروفايل مباشرة
                        try:
                            profile_info_response = requests.get(
                                f"{gpm_api_url}/api/v3/profiles/{profile_id}",
                                timeout=10,
                            )
                            if profile_info_response.status_code == 200:
                                profile_info = profile_info_response.json()
                                if isinstance(profile_info, dict) and profile_info.get("success", False):
                                    profile_data_info = profile_info.get("data", {})
                                    if isinstance(profile_data_info, dict):
                                        remote_address = profile_data_info.get("remote_debugging_address")
                                        if remote_address:
                                            # استخدام المعلومات من البروفايل المفتوح
                                            browser_type = self._get_browser_type_from_gpm({"data": profile_data_info})
                                            browser_data = profile_data_info
                                            
                                            # تطبيع عنوان CDP
                                            if ":" not in remote_address or remote_address.endswith(":"):
                                                port = (browser_data.get("port") or 
                                                       browser_data.get("debug_port") or 
                                                       browser_data.get("remote_port") or
                                                       browser_data.get("cdp_port"))
                                                if port:
                                                    remote_address = f"{remote_address.rstrip(':')}:{port}"
                                            
                                            ws_endpoint = self._normalize_cdp_endpoint(remote_address, browser_data)
                                            logging.info(f"✅ Profile already open, connecting to existing session: {ws_endpoint}")
                                            
                                            # الاتصال عبر CDP
                                            browser, context = self._connect_cdp_with_retry(
                                                playwright_runner, ws_endpoint, browser_type, 6, 2
                                            )
                                            logging.info(f"✅ Successfully connected to already-open GPM profile {profile_id}")
                                            return browser, context, profile_id
                        except Exception as e:
                            logging.warning(f"Failed to get info for already-open profile: {e}")
                            # الاستمرار في المحاولة العادية
                    
                    if "update browser" in error_message.lower() or "update" in error_message.lower():
                        raise GpmClientError(
                            f"GPM requires browser update: {error_message}\n"
                            f"Please update GPM browser:\n"
                            f"1. Open GPM application\n"
                            f"2. Go to Settings > Browser Management\n"
                            f"3. Update the browser version\n"
                            f"4. Or change browser_version in config/gpm.ini to an available version"
                        )
                    
                    if error_message:
                        raise GpmClientError(f"GPM API error: {error_message}")
                
                # استخراج remote_debugging_address
                remote_address = self._extract_remote_address(data)
                if not remote_address:
                    error_msg = data.get("message", "Unknown error") if isinstance(data, dict) else "Unknown error"
                    raise GpmClientError(
                        f"remote_debugging_address not found in GPM response. "
                        f"Error: {error_msg}\n"
                        f"Please check:\n"
                        f"1. GPM is running and accessible\n"
                        f"2. Browser version is available in GPM\n"
                        f"3. Profile settings are correct"
                    )
                
                # تحديد نوع المتصفح
                browser_type = self._get_browser_type_from_gpm(data)
                browser_data = data.get("data", {}) if isinstance(data, dict) and data.get("success") else {}
                
                # محاولة الحصول على المنفذ من browser_data إذا كان العنوان بدون منفذ
                if (":" not in remote_address or remote_address.endswith(":")) and isinstance(browser_data, dict):
                    port = (browser_data.get("port") or 
                           browser_data.get("debug_port") or 
                           browser_data.get("remote_port") or
                           browser_data.get("cdp_port"))
                    if port:
                        remote_address = f"{remote_address.rstrip(':')}:{port}"
                        logging.info(f"Found port {port} in GPM response, updated address: {remote_address}")
                
                # تطبيع عنوان CDP
                ws_endpoint = self._normalize_cdp_endpoint(remote_address, browser_data)
                logging.info(f"Extracted remote address: {remote_address}, normalized to: {ws_endpoint} (Browser: {browser_type})")
                
                # انتظار بدء المتصفح
                wait_time = 8
                logging.info(f"Waiting {wait_time}s for {browser_type} browser to start...")
                time.sleep(wait_time)
                
                # محاولة الحصول على العنوان المحدث من GPM بعد بدء المتصفح
                for update_attempt in range(3):
                    try:
                        time.sleep(2)  # انتظار قصير قبل كل محاولة
                        profile_info_response = requests.get(
                            f"{gpm_api_url}/api/v3/profiles/{profile_id}",
                            timeout=10,
                        )
                        if profile_info_response.status_code == 200:
                            profile_info = profile_info_response.json()
                            if isinstance(profile_info, dict) and profile_info.get("success", False):
                                profile_data_info = profile_info.get("data", {})
                                if isinstance(profile_data_info, dict):
                                    updated_remote = profile_data_info.get("remote_debugging_address")
                                    if updated_remote:
                                        # إذا كان العنوان كاملاً مع المنفذ، استخدمه
                                        if ":" in updated_remote and not updated_remote.endswith(":"):
                                            ws_endpoint = self._normalize_cdp_endpoint(updated_remote, profile_data_info)
                                            logging.info(f"✅ Got updated CDP endpoint from GPM: {ws_endpoint}")
                                            break
                                        # إذا كان العنوان بدون منفذ، حاول الحصول على المنفذ من profile_data_info
                                        elif ":" not in updated_remote or updated_remote.endswith(":"):
                                            port = (profile_data_info.get("port") or 
                                                   profile_data_info.get("debug_port") or 
                                                   profile_data_info.get("remote_port") or
                                                   profile_data_info.get("cdp_port"))
                                            if port:
                                                updated_remote = f"{updated_remote.rstrip(':')}:{port}"
                                                ws_endpoint = self._normalize_cdp_endpoint(updated_remote, profile_data_info)
                                                logging.info(f"✅ Got CDP endpoint with port from GPM: {ws_endpoint}")
                                                break
                    except Exception as e:
                        if update_attempt < 2:
                            logging.debug(f"Failed to get updated profile info (attempt {update_attempt + 1}): {e}")
                        else:
                            logging.debug(f"Failed to get updated profile info after 3 attempts: {e}")
                
                # الاتصال عبر CDP
                max_cdp_retries = 6
                retry_delay = 2
                browser, context = self._connect_cdp_with_retry(
                    playwright_runner, ws_endpoint, browser_type, max_cdp_retries, retry_delay
                )
                
                logging.info(f"✅ Successfully connected to GPM profile {profile_id} via {browser_type.capitalize()}")
                return browser, context, profile_id
                
            except GpmClientError as e:
                if retry_attempt == max_retries - 1:
                    raise
                continue
        
        raise GpmClientError("Failed to connect to GPM after all retries")

    
    def _get_available_browser_versions(self, gpm_url: str, error_message: str = "") -> List[str]:
        """
        الحصول على قائمة إصدارات المتصفح المتاحة في GPM
        يحاول عدة طرق لضمان إرجاع الإصدارات المتاحة
        """
        import requests
        import re
        
        versions = []
        
        # محاولة استخراج الإصدارات من رسالة الخطأ أولاً
        if error_message:
            version_matches = re.findall(r'\[(\d+)\]', error_message)
            for match in version_matches:
                version_str = f"{match}.0"
                if version_str not in versions:
                    versions.append(version_str)
            # أيضاً البحث عن إصدارات في النص (مثل "137.0" أو "version 137")
            text_version_matches = re.findall(r'(\d{3,4})\.?\d*', error_message)
            for match in text_version_matches:
                version_str = f"{match}.0"
                if version_str not in versions:
                    versions.append(version_str)
        
        try:
            # محاولة الحصول على قائمة الإصدارات المتاحة من GPM API
            endpoints_to_try = [
                "/api/v3/browsers",
                "/api/v3/browser-versions",
                "/api/v3/browsers/firefox",
                "/api/v3/browsers?browser_core=firefox",
            ]
            
            for endpoint in endpoints_to_try:
                try:
                    response = requests.get(f"{gpm_url}{endpoint}", timeout=10)
                    if response.status_code == 200:
                        data = response.json()
                        # معالجة أشكال مختلفة من الاستجابة
                        browsers = []
                        if isinstance(data, dict):
                            if data.get("success", False):
                                browsers = data.get("data", [])
                            elif isinstance(data.get("data"), list):
                                browsers = data.get("data", [])
                        elif isinstance(data, list):
                            browsers = data
                        
                        if isinstance(browsers, list):
                            # البحث عن إصدارات المتصفحات
                            for browser in browsers:
                                if isinstance(browser, dict):
                                    browser_core = str(browser.get("browser_core", "")).lower()
                                    browser_name = str(browser.get("browser_name", "")).lower()
                                    version = browser.get("version") or browser.get("browser_version") or browser.get("browserVersion")
                                    
                                    if version:
                                        # البحث عن Firefox أو Chromium/Chrome
                                        if ("firefox" in browser_core or "firefox" in browser_name) or \
                                           ("chromium" in browser_core or "chrome" in browser_name or "chromium" in browser_name):
                                            version_str = str(version).strip()
                                            # تحويل إلى الشكل الصحيح (139 -> 139.0)
                                            if "." not in version_str:
                                                version_str = f"{version_str}.0"
                                            # إزالة أي أحرف غير رقمية إضافية
                                            version_str = re.sub(r'[^\d.]', '', version_str)
                                            if version_str and version_str not in versions:
                                                versions.append(version_str)
                            
                            if versions:
                                # ترتيب الإصدارات (من الأحدث إلى الأقدم)
                                try:
                                    versions.sort(key=lambda x: float(x.split('.')[0]) if x.split('.')[0].isdigit() else 0, reverse=True)
                                except Exception:
                                    pass
                                logging.debug(f"Found {len(versions)} browser versions via {endpoint}: {versions[:5]}")
                                return versions
                except requests.exceptions.Timeout:
                    logging.debug(f"Timeout while accessing {endpoint}")
                    continue
                except requests.exceptions.RequestException as e:
                    logging.debug(f"Request error for {endpoint}: {e}")
                    continue
                except Exception as e:
                    logging.debug(f"Error processing {endpoint}: {e}")
                    continue
            
            # إذا فشل الحصول على القائمة، حاول استخراج الإصدارات من البروفايلات الموجودة
            try:
                response = requests.get(f"{gpm_url}/api/v3/profiles", timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    profiles = []
                    if isinstance(data, dict):
                        if data.get("success", False):
                            profiles = data.get("data", [])
                        elif isinstance(data.get("data"), list):
                            profiles = data.get("data", [])
                    elif isinstance(data, list):
                        profiles = data
                    
                    if isinstance(profiles, list):
                        for profile in profiles:
                            if isinstance(profile, dict):
                                browser_version = profile.get("browser_version") or profile.get("version") or profile.get("browserVersion")
                                browser_core = str(profile.get("browser_core", "")).lower()
                                browser_name = str(profile.get("browser_name", "")).lower()
                                if browser_version and (("firefox" in browser_core or "firefox" in browser_name) or 
                                                       ("chromium" in browser_core or "chrome" in browser_name or "chromium" in browser_name)):
                                    version_str = str(browser_version).strip()
                                    # تحويل إلى الشكل الصحيح (139 -> 139.0)
                                    if "." not in version_str:
                                        version_str = f"{version_str}.0"
                                    # إزالة أي أحرف غير رقمية إضافية
                                    version_str = re.sub(r'[^\d.]', '', version_str)
                                    if version_str and version_str not in versions:
                                        versions.append(version_str)
                        
                        if versions:
                            try:
                                versions.sort(key=lambda x: float(x.split('.')[0]) if x.split('.')[0].isdigit() else 0, reverse=True)
                            except Exception:
                                pass
                            logging.debug(f"Found {len(versions)} browser versions from profiles: {versions[:5]}")
                            return versions
            except Exception as e:
                logging.debug(f"Failed to get versions from profiles: {e}")
            
        except Exception as e:
            logging.debug(f"Failed to get available browser versions: {e}")
        
        # إذا لم نجد أي إصدارات، حاول استخدام الإصدار من رسالة الخطأ أو إرجاع قائمة فارغة
        if versions:
            try:
                versions.sort(key=lambda x: float(x.split('.')[0]) if x.split('.')[0].isdigit() else 0, reverse=True)
            except Exception:
                pass
            return versions
        
        # كحل أخير، إذا كان هناك إصدار في رسالة الخطأ، استخدمه
        if error_message:
            logging.warning("Could not retrieve available browser versions from GPM API. Using version from error message if available.")
        
        return versions
    
    def _get_available_chrome_versions(self, gpm_url: str) -> List[str]:
        """الحصول على قائمة إصدارات Chrome المتاحة في GPM"""
        import requests
        import re
        
        versions = []
        
        try:
            endpoints_to_try = [
                "/api/v3/browsers",
                "/api/v3/browser-versions",
                "/api/v3/browsers/chromium",
                "/api/v3/browsers?browser_core=chromium",
            ]
            
            for endpoint in endpoints_to_try:
                try:
                    response = requests.get(f"{gpm_url}{endpoint}", timeout=10)
                    if response.status_code == 200:
                        data = response.json()
                        browsers = []
                        if isinstance(data, dict):
                            if data.get("success", False):
                                browsers = data.get("data", [])
                            elif isinstance(data.get("data"), list):
                                browsers = data.get("data", [])
                        elif isinstance(data, list):
                            browsers = data
                        
                        if isinstance(browsers, list):
                            for browser in browsers:
                                if isinstance(browser, dict):
                                    browser_core = str(browser.get("browser_core", "")).lower()
                                    browser_name = str(browser.get("browser_name", "")).lower()
                                    version = browser.get("version") or browser.get("browser_version") or browser.get("browserVersion")
                                    
                                    if version and ("chromium" in browser_core or "chrome" in browser_name or "chromium" in browser_name):
                                        version_str = str(version).strip()
                                        if "." not in version_str:
                                            version_str = f"{version_str}.0"
                                        version_str = re.sub(r'[^\d.]', '', version_str)
                                        if version_str and version_str not in versions:
                                            versions.append(version_str)
                            
                            if versions:
                                try:
                                    versions.sort(key=lambda x: float(x.split('.')[0]) if x.split('.')[0].isdigit() else 0, reverse=True)
                                except Exception:
                                    pass
                                logging.debug(f"Found {len(versions)} Chrome versions: {versions[:5]}")
                                return versions
                except Exception:
                    continue
        except Exception as e:
            logging.debug(f"Failed to get Chrome versions: {e}")
        
        return versions
    
    def _get_browser_type_from_gpm(self, data: Dict) -> str:
        """تحديد نوع المتصفح من استجابة GPM API"""
        browser_data = data.get("data", {}) if isinstance(data, dict) and data.get("success") else {}
        if not isinstance(browser_data, dict):
            browser_data = {}
        
        browser_location = browser_data.get("browser_location", "").lower()
        browser_type = browser_data.get("browser_type", "").lower()
        browser_core = browser_data.get("browser_core", "").lower()
        
        if "firefox" in browser_location or "firefox" in browser_type or browser_core == "firefox":
            return "firefox"
        return "chromium"
    
    def _connect_cdp_with_retry(
        self, 
        playwright_runner, 
        ws_endpoint: str, 
        browser_type: str,
        max_retries: int = 6,
        retry_delay: int = 2
    ) -> Tuple[playwright.sync_api.Browser, playwright.sync_api.BrowserContext]:
        """الاتصال عبر CDP مع إعادة المحاولة المبسطة"""
        possible_ports = [9222, 9223, 9224, 9225]
        
        tried_endpoints = {ws_endpoint}
        
        # استخراج IP من العنوان الحالي
        endpoint_parts = ws_endpoint.replace("http://", "").replace("https://", "").split(":")
        base_ip = endpoint_parts[0] if len(endpoint_parts) > 0 else "127.0.0.1"
        
        for attempt in range(1, max_retries + 1):
            browser = None
            last_error = None
            
            # محاولة الاتصال بالعنوان الحالي أولاً
            try:
                if browser_type == "firefox":
                    browser = playwright_runner.firefox.connect_over_cdp(ws_endpoint)
                else:
                    browser = playwright_runner.chromium.connect_over_cdp(ws_endpoint)
                
                context = self._get_or_create_context(browser, browser_type)
                logging.info(f"✅ Connected via {browser_type.capitalize()} CDP: {ws_endpoint}")
                return browser, context
                
            except Exception as e:
                last_error = e
                logging.debug(f"Connection to {ws_endpoint} failed: {e}")
            
            # إذا فشل الاتصال، جرب منافذ بديلة
            if attempt <= max_retries:
                for port in possible_ports:
                    alt_endpoint = f"http://{base_ip}:{port}"
                    if alt_endpoint not in tried_endpoints:
                        tried_endpoints.add(alt_endpoint)
                        try:
                            if browser_type == "firefox":
                                browser = playwright_runner.firefox.connect_over_cdp(alt_endpoint)
                            else:
                                browser = playwright_runner.chromium.connect_over_cdp(alt_endpoint)
                            
                            context = self._get_or_create_context(browser, browser_type)
                            logging.info(f"✅ Connected via {browser_type.capitalize()} CDP on alternative port {port}: {alt_endpoint}")
                            return browser, context
                        except Exception as alt_error:
                            logging.debug(f"Connection to {alt_endpoint} failed: {alt_error}")
                            continue
            
            # إذا فشلت جميع المحاولات، انتظر ثم أعد المحاولة
            if attempt < max_retries:
                logging.warning(f"Connection attempt {attempt}/{max_retries} failed. Retrying after {retry_delay}s...")
                time.sleep(retry_delay)
            else:
                error_msg = f"Failed to connect via CDP after {max_retries} attempts. Tried endpoints: {', '.join(list(tried_endpoints)[:5])}"
                if last_error:
                    error_msg += f"\nLast error: {last_error}"
                raise GpmClientError(error_msg) from last_error
        
        raise GpmClientError("Failed to connect via CDP")
    
    def _verify_gpm_profile(self, gpm_url: str, profile_id: str) -> bool:
        """التحقق من وجود بروفايل في GPM"""
        import requests
        try:
            # استخدام API الصحيح: /api/v3/profiles/{id} للحصول على بروفايل محدد (أسرع)
            response = requests.get(f"{gpm_url}/api/v3/profiles/{profile_id}", timeout=5)
            if response.status_code == 200:
                data = response.json()
                return data.get("success", False) and data.get("data") is not None
            # إذا فشل، جرب قائمة البروفايلات
            response = requests.get(f"{gpm_url}/api/v3/profiles", timeout=5)
            if response.status_code == 200:
                data = response.json()
                profiles = data.get("data", []) if data.get("success", False) else []
                return any(str(p.get("id") or p.get("profile_id")) == str(profile_id) for p in profiles)
            return False
        except Exception as e:
            logging.debug(f"Failed to verify profile: {e}")
            return False
    
    
    def _extract_remote_address(self, data: Dict) -> Optional[str]:
        """استخراج remote_debugging_address من استجابة GPM API"""
        if not isinstance(data, dict):
            return None
        
        # محاولة الحصول من data.success.data
        if data.get("success", False):
            profile_data = data.get("data", {})
            if isinstance(profile_data, dict):
                remote = profile_data.get("remote_debugging_address")
                if remote:
                    return str(remote).strip()
        
        # محاولة الحصول مباشرة
        remote = data.get("remote_debugging_address")
        if not remote and isinstance(data.get("data"), dict):
            remote = data.get("data", {}).get("remote_debugging_address")
        return str(remote).strip() if remote else None
    
    def _normalize_cdp_endpoint(self, remote_address: str, browser_data: Optional[Dict] = None) -> str:
        """تطبيع عنوان CDP للاتصال عبر Playwright"""
        remote_address = str(remote_address).strip()
        
        # إزالة أي بادئات موجودة
        for prefix in ["http://", "https://", "ws://", "wss://"]:
            remote_address = remote_address.replace(prefix, "")
        
        # استخراج المنفذ من browser_data أو استخدام الافتراضي
        port = None
        if browser_data and isinstance(browser_data, dict):
            port = (browser_data.get("port") or 
                   browser_data.get("debug_port") or 
                   browser_data.get("remote_port") or
                   browser_data.get("cdp_port"))
        
        # إصلاح المنفذ المفقود أو غير الصحيح
        if remote_address.endswith(":") or ":" not in remote_address:
            # إذا كان العنوان بدون منفذ، استخدم المنفذ من browser_data أو الافتراضي
            if port:
                default_port = str(port)
            else:
                # استخدام منفذ افتراضي حسب نوع المتصفح (Firefox قد يستخدم منافذ مختلفة)
                default_port = "9222"
            remote_address = f"{remote_address.rstrip(':')}:{default_port}"
        else:
            parts = remote_address.split(":")
            if len(parts) == 2 and not parts[1]:
                # إذا كان المنفذ فارغاً، استخدم المنفذ من browser_data أو الافتراضي
                if port:
                    default_port = str(port)
                else:
                    default_port = "9222"
                remote_address = f"{parts[0]}:{default_port}"
            elif len(parts) == 2 and parts[1]:
                # إذا كان المنفذ موجوداً، تأكد من صحته
                try:
                    int(parts[1])  # التحقق من أن المنفذ رقم صحيح
                except ValueError:
                    # إذا كان المنفذ غير صحيح، استخدم المنفذ من browser_data أو الافتراضي
                    if port:
                        default_port = str(port)
                    else:
                        default_port = "9222"
                    remote_address = f"{parts[0]}:{default_port}"
        
        return f"http://{remote_address}"
    
    def _extract_profile_id_from_response(self, data: Any) -> Optional[str]:
        """استخراج معرف البروفايل من استجابة GPM API"""
        if isinstance(data, dict):
            if data.get("success", False):
                profile_data = data.get("data", {})
                if isinstance(profile_data, dict):
                    return str(profile_data.get("id") or profile_data.get("profile_id") or "")
                elif isinstance(profile_data, list) and profile_data:
                    return str(profile_data[0].get("id") or profile_data[0].get("profile_id") or "")
            else:
                profile_id = str(data.get("id") or data.get("profile_id") or "")
                if profile_id == "None" and isinstance(data.get("data"), dict):
                    profile_id = str(data.get("data", {}).get("id") or data.get("data", {}).get("profile_id") or "")
                return profile_id if profile_id != "None" else None
        elif isinstance(data, list) and data:
            return str(data[0].get("id") or data[0].get("profile_id") or "")
        return None
    
    def _update_profile_proxy(self, gpm_url: str, profile_id: str, raw_proxy: str) -> bool:
        """تحديث بروكسي البروفايل في GPM"""
        import requests
        try:
            # الحصول على معلومات البروفايل الحالية
            response = requests.get(
                f"{gpm_url}/api/v3/profiles/{profile_id}",
                timeout=30,
            )
            if response.status_code != 200:
                logging.debug(f"Failed to get profile info: HTTP {response.status_code}")
                return False
            
            data = response.json()
            if not isinstance(data, dict) or not data.get("success", False):
                logging.debug(f"Failed to get profile info: {data.get('message', 'Unknown error')}")
                return False
            
            profile_data = data.get("data", {})
            if not isinstance(profile_data, dict):
                return False
            
            # تحديث البروكسي
            update_payload = {
                "raw_proxy": raw_proxy,
            }
            
            # إضافة الحقول الأخرى من البروفايل الحالي للحفاظ عليها
            for key in ["profile_name", "group_name", "browser_core", "browser_name", 
                       "browser_version", "startup_urls", "is_masked_font", "is_noise_canvas",
                       "is_noise_webgl", "is_noise_client_rect", "is_noise_audio_context",
                       "is_random_screen", "is_masked_webgl_data", "is_masked_media_device",
                       "is_random_browser_version", "is_random_os", "os", "webrtc_mode", "user_agent"]:
                if key in profile_data:
                    update_payload[key] = profile_data[key]
            
            # إرسال طلب التحديث
            update_response = requests.put(
                f"{gpm_url}/api/v3/profiles/{profile_id}",
                json=update_payload,
                timeout=30,
                headers={"Content-Type": "application/json"}
            )
            
            if update_response.status_code in [200, 201]:
                update_data = update_response.json()
                if isinstance(update_data, dict) and update_data.get("success", False):
                    logging.info(f"✅ Successfully updated profile {profile_id} proxy")
                    return True
                else:
                    logging.debug(f"Failed to update profile proxy: {update_data.get('message', 'Unknown error')}")
            else:
                logging.debug(f"Failed to update profile proxy: HTTP {update_response.status_code}")
            
            return False
        except Exception as e:
            logging.debug(f"Error updating profile proxy: {e}")
            return False
    
    def _create_and_save_gpm_profile(self, gpm_url: str, gpm_section: Dict[str, str]) -> Optional[str]:
        """إنشاء بروفايل جديد في GPM وحفظه في ملف الإعدادات"""
        from utils.config_writer import save_config_value
        from datetime import datetime
        import requests
        import time
        
        profile_name = f"VFS_Bot_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        logging.info(f"Creating new Chrome profile with name: {profile_name}")
        
        # تفعيل البروكسي من الملف (إن وجد)
        raw_proxy = self._get_proxy_for_profile(gpm_section)
        if raw_proxy:
            logging.info("Applying proxy to new GPM profile")
        else:
            logging.info("No proxy applied to GPM profile (file empty or invalid)")
        
        # الحصول على إصدار Chrome المتاح من GPM
        chrome_versions = self._get_available_chrome_versions(gpm_url)
        chrome_version = None
        if chrome_versions:
            chrome_version = chrome_versions[0]  # استخدام أحدث إصدار
            logging.info(f"Found Chrome version: {chrome_version}")
        else:
            logging.warning("Could not find Chrome versions, will let GPM choose automatically")
        
        # إعداد payload للبروفايل مع الإعدادات المحددة
        payload = {
            "profile_name": profile_name,
            "group_name": gpm_section.get("group_name", "VFS_Bot"),
            "browser_core": "chromium",  # Chrome
            "browser_name": "Chrome",
            "user_agent": f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{chrome_version.split('.')[0] if chrome_version else '142'}.0.0.0 Safari/537.36",
            "raw_proxy": raw_proxy,
            "os": "Windows 11",
            "is_random_os": False,
            "accept_language": "en-US",
            "hardware_concurrency": 4,  # CPU core: 4
            "device_memory": 8.0,
            "media_audio_inputs": 0,
            "media_audio_outputs": 0,
            "media_video_inputs": 1,
            "is_masked_font": True,  # Font list: Real
            "is_noise_canvas": False,  # Canvas: Off
            "is_noise_webgl": False,  # WebGL: Off
            "is_noise_client_rect": False,  # Client rect: Off
            "is_noise_audio_context": True,  # Audio Context: On
            "is_random_screen": True,  # Screen: -1x-1 (random)
            "is_masked_webgl_data": True,  # WebGL Meta: Masked
            "is_masked_media_device": True,
            "webrtc_mode": 2,  # WebRTC: Base on IP
            "timezone": "",  # Timezone: Base on IP (empty = auto)
        }
        
        # إضافة browser_version فقط إذا كان متاحاً
        if chrome_version:
            payload["browser_version"] = chrome_version
        
        logging.info(f"Creating browser profile with specified settings (Chrome {chrome_version or 'auto'}, Windows 11, CPU: 4, Memory: 8GB)")
        
        # محاولة إنشاء البروفايل عبر API
        logging.info("Attempting to create Chrome profile with specified settings...")
        max_create_retries = 1  # محاولة واحدة فقط (البروكسي معطل)
        
        for create_attempt in range(max_create_retries):
            try:
                
                response = requests.post(
                    f"{gpm_url}/api/v3/profiles/create",
                    json=payload,
                    timeout=60,
                    headers={"Content-Type": "application/json"}
                )
                
                if response.status_code in [200, 201]:
                    data = response.json()
                    
                    # التحقق من نجاح العملية
                    if isinstance(data, dict) and data.get("success", False):
                        # نجح! استخرج profile_id
                        profile_id = self._extract_profile_id_from_response(data)
                        
                        if profile_id:
                            config_file = "config/gpm.ini"
                            if save_config_value(config_file, "gpm", "profile_id", profile_id):
                                logging.info(f"✅ Successfully created and saved Chrome profile '{profile_name}' (ID: {profile_id}) with specified settings (no proxy)")
                                initialize_config()
                                # تحديث gpm_section للاستخدام اللاحق
                                gpm_section["profile_id"] = profile_id
                                time.sleep(2)  # تقليل وقت الانتظار
                                
                                # التحقق من أن البروفايل موجود في GPM
                                if self._verify_gpm_profile(gpm_url, profile_id):
                                    logging.info(f"✅ Profile {profile_id} verified in GPM")
                                else:
                                    logging.warning(f"⚠️ Profile {profile_id} could not be verified, but continuing...")
                                
                                return profile_id
                            else:
                                logging.error(f"Failed to save profile ID {profile_id} to config file")
                        else:
                            logging.warning(f"Profile ID not found in response: {str(data)[:300]}")
                    else:
                        error_msg = data.get("message", "Unknown error") if isinstance(data, dict) else "Unknown error"
                        logging.error(f"Failed to create profile: {error_msg}")
                        if create_attempt == max_create_retries - 1:
                            break
                else:
                    error_text = response.text[:500] if response.text else "No error message"
                    try:
                        error_data = response.json()
                        error_msg = error_data.get("message", error_text) if isinstance(error_data, dict) else error_text
                    except Exception:
                        error_msg = error_text
                    
                    logging.error(f"Failed to create profile (HTTP {response.status_code}): {error_msg}")
                    if create_attempt == max_create_retries - 1:
                        break
                            
            except requests.exceptions.Timeout:
                logging.error(f"Timeout while creating profile (attempt {create_attempt + 1}/{max_create_retries})")
                if create_attempt == max_create_retries - 1:
                    break
            except requests.exceptions.ConnectionError as e:
                logging.error(f"Connection error while creating profile: {e}")
                logging.error(f"Please ensure GPM is running at {gpm_url}")
                if create_attempt == max_create_retries - 1:
                    break
            except Exception as e:
                logging.error(f"Unexpected error while creating profile (attempt {create_attempt + 1}): {e}")
                if create_attempt == max_create_retries - 1:
                    import traceback
                    logging.debug(traceback.format_exc())
                    break
        
        # محاولة استخدام Selenium كبديل (اختياري)
        if SELENIUM_AVAILABLE:
            try:
                logging.info("Attempting to create profile via Selenium as fallback...")
                from utils.gpm_selenium_client import GpmSeleniumClient
                gpm_client = GpmSeleniumClient(gpm_url)
                try:
                    gpm_client.connect()
                    profile_id = gpm_client.create_profile(name=profile_name, notes="Auto-created by VFS Bot")
                    if profile_id and save_config_value("config/gpm.ini", "gpm", "profile_id", profile_id):
                        logging.info(f"✅ Successfully created profile '{profile_name}' (ID: {profile_id}) via Selenium")
                        initialize_config()
                        gpm_section["profile_id"] = profile_id
                        return profile_id
                finally:
                    gpm_client.close()
            except Exception as e:
                logging.error(f"Failed to create profile via Selenium: {e}")
        
        logging.error("❌ Failed to create browser profile using all available methods")
        logging.error("Please check:")
        logging.error("1. GPM is running and accessible")
        logging.error("2. Browser is installed/available in GPM")
        logging.error("3. Browser versions are downloaded in GPM (Settings > Browser Management)")
        logging.error("4. Try updating browser_version in config/gpm.ini to an available version")
        return None

    def get_appointment_params(self, args: argparse.Namespace) -> Dict[str, str]:
        """
        Collects appointment parameters from command-line arguments, config file, or user input.

        This method iterates through pre-defined `appointment_param_keys` and retrieves values
        from arguments, config file, or prompts the user for input if values are missing.

        Args:
            args (argparse.Namespace): Namespace object containing parsed command-line arguments.

        Returns:
            Dict[str, str]: A dictionary containing appointment parameters.
        """
        appointment_params = {}
        
        # محاولة الحصول من ملف الإعدادات أولاً
        config_key = f"{self.destination_country_code}-"
        
        for key in self.appointment_param_keys:
            # محاولة الحصول من args أولاً
            if (
                getattr(args, "appointment_params") is not None
                and args.appointment_params is not None
                and isinstance(args.appointment_params, dict)
                and key in args.appointment_params
                and args.appointment_params[key] is not None
            ):
                appointment_params[key] = args.appointment_params[key]
            else:
                # محاولة الحصول من ملف الإعدادات
                config_value = get_config_value("appointment-params", f"{self.destination_country_code}-{key}")
                if config_value:
                    appointment_params[key] = config_value
                else:
                    # إذا لم يوجد في الإعدادات، طلب من المستخدم
                    key_name = key.replace("_", " ")
                    appointment_params[key] = input(f"Enter the {key_name}: ")
        
        return appointment_params

    def notify_appointment(self, appointment_params: Dict[str, str], dates: List[str], profile_id: str = "N/A", account_email: str = "N/A"):
        """
        Sends appointment dates notification to the user with full details.

        This method is responsible for notifying the appointment dates to the user configured channels

        Args:
            dates (List[str]): A list of appointment dates.
            appointment_params (Dict[str, str]): A dictionary containing appointment search criteria.
            profile_id (str): The profile ID used for this check.
            account_email (str): The account email used for login.
        """
        from datetime import datetime
        
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # التحقق من حالة "APPOINTMENTS_AVAILABLE" (مواعيد متاحة لكن بدون تواريخ محددة)
        if "APPOINTMENTS_AVAILABLE" in dates:
            # التحقق من وجود رسالة خاصة عن نموذج "Your Details"
            your_details_found = any("Your Details" in str(date) for date in dates)
            if your_details_found:
                message = (
                    f"🎉🎉🎉 موعد متاح فعلاً! 🎉🎉🎉\n\n"
                    f"✅ تم اكتشاف نموذج 'Your Details' - موعد متاح للتسجيل!\n\n"
                    f"⏰ الوقت: {current_time}\n"
                    f"📅 الحالة: نموذج التسجيل ظهر - يمكنك المتابعة الآن!\n"
                    f"🌍 المعاملات: {', '.join(appointment_params.values())}\n"
                    f"👤 الحساب: {account_email}\n"
                    f"🆔 البروفايل: {profile_id}\n\n"
                    f"⚠️ مهم: يرجى تسجيل الدخول إلى الموقع فوراً لإكمال الحجز!"
                )
            else:
                message = (
                    f"✅ مواعيد متاحة!\n\n"
                    f"⏰ الوقت: {current_time}\n"
                    f"📅 التواريخ: {', '.join(dates)}\n"
                    f"🌍 المعاملات: {', '.join(appointment_params.values())}\n"
                    f"👤 الحساب: {account_email}\n"
                    f"🆔 البروفايل: {profile_id}\n\n"
                    f"تم تغيير رسالة 'لا توجد مواعيد' - Appointments available!"
                )
        else:
            message = (
                f"🎉 تم العثور على موعد متاح!\n\n"
                f"⏰ الوقت: {current_time}\n"
                f"📅 التواريخ: {', '.join(dates)}\n"
                f"🌍 المعاملات: {', '.join(appointment_params.values())}\n"
                f"👤 الحساب: {account_email}\n"
                f"🆔 البروفايل: {profile_id}\n\n"
                f"Found appointment(s) for {', '.join(appointment_params.values())} on {', '.join(dates)}"
            )
        
        channels = get_config_value("notification", "channels")
        if len(channels) == 0:
            logging.warning(
                "No notification channels configured. Skipping notification."
            )
            return

        for channel in channels.split(","):
            client = get_notification_client(channel)
            try:
                client.send_notification(message)
                logging.info(f"✅ Notification sent via {channel}")
            except Exception as e:
                logging.error(f"Failed to send {channel} notification: {e}")

    @abstractmethod
    def login(
        self, page: playwright.sync_api.Page, email_id: str, password: str
    ) -> None:
        """
        Performs login steps specific to the VFS website for the bot's country.

        This abstract method needs to be implemented by subclasses to handle
        country-specific login procedures (e.g., filling login form elements, handling
        CAPTCHAs). It should interact with the Playwright `page` object to achieve
        login functionality.

        Args:
            page (playwright.sync_api.Page): The Playwright page object used for browser interaction.
            email_id (str): The user's email address for VFS login.
            password (str): The user's password for VFS login.

        Raises:
            Exception: If login fails due to unexpected errors.
        """
        raise NotImplementedError("Subclasses must implement login logic")

    @abstractmethod
    def pre_login_steps(self, page: playwright.sync_api.Page) -> None:
        """
        Performs any pre-login steps required by the VFS website for the bot's country.

        This abstract method allows subclasses to implement country-specific actions
        that need to be done before login (e.g., cookie acceptance, language selection).
        It should interact with the Playwright `page` object to perform these actions.

        Args:
            page (playwright.sync_api.Page): The Playwright page object used for browser interaction.
        """

    @abstractmethod
    def check_for_appontment(
        self, page: playwright.sync_api.Page, appointment_params: Dict[str, str]
    ) -> List[str]:
        """
        Checks for appointments based on provided parameters on the VFS website.

        This abstract method needs to be implemented by subclasses to interact with
        the VFS website and search for appointments based on the given `appointment_params`
        dictionary. It should use the Playwright `page` object to navigate the website
        and extract appointment dates.

        Args:
            page (playwright.sync_api.Page): The Playwright page object used for browser interaction.
            appointment_params (Dict[str, str]): A dictionary containing appointment search criteria.

        Returns:
            List[str]: A list of available appointment dates (empty list if none found).
        """
        raise NotImplementedError(
            "Subclasses must implement appointment checking logic"
        )
    
    def _get_proxy_for_profile(self, gpm_section: Dict[str, str]) -> str:
        """
        الحصول على بروكسي للبروفايل من الملف إذا كان موجوداً
        
        Returns:
            سلسلة البروكسي بصيغة GPM أو سلسلة فارغة إذا لم يكن متاحاً
        """
        from utils.proxy_manager import load_proxies, format_proxy_for_gpm, validate_proxy_format
        from pathlib import Path
        import random
        import requests
        from urllib.parse import quote
        from typing import Optional, Dict
        
        # التحقق من وجود ملف البروكسي وقراءته
        proxy_file = Path("proxies.txt")
        if proxy_file.exists() and proxy_file.stat().st_size > 0:
            proxies_list = load_proxies("proxies.txt")
            random.shuffle(proxies_list)
            
            def to_requests_proxy(raw: str) -> Optional[Dict[str, str]]:
                """تحويل صيغة البروكسي إلى شكل requests مع دعم بيانات الدخول."""
                if raw.startswith(("tm://", "tin://", "tinsoft://")):
                    return None  # هذه الأنواع لا يمكن اختبارها هنا
                
                scheme = "http"
                proxy_body = raw
                if "://" in raw:
                    scheme, proxy_body = raw.split("://", 1)
                
                parts = proxy_body.split(":")
                if len(parts) < 2:
                    return None
                
                host, port = parts[0], parts[1]
                username = parts[2] if len(parts) >= 3 else None
                password = parts[3] if len(parts) >= 4 else None
                
                if username and password:
                    # تأكد من ترميز بيانات الدخول تجنباً للمحارف الخاصة
                    user_pass = f"{quote(username)}:{quote(password)}@"
                else:
                    user_pass = ""
                
                proxy_uri = f"{scheme}://{user_pass}{host}:{port}"
                return {"http": proxy_uri, "https": proxy_uri}
            
            fast_candidate = None
            best_latency = 10.0
            max_checks = min(5, len(proxies_list))
            
            for proxy in proxies_list[:max_checks]:
                formatted_proxy = format_proxy_for_gpm(proxy)
                if not validate_proxy_format(formatted_proxy):
                    logging.warning(f"⚠️ Invalid proxy format from file: {proxy[:50]}... Skipping.")
                    continue
                
                req_proxy = to_requests_proxy(formatted_proxy)
                if not req_proxy:
                    # قبول الأنواع الخاصة مباشرة
                    fast_candidate = formatted_proxy
                    break
                
                try:
                    resp = requests.get(
                        "https://www.google.com/generate_204",
                        proxies=req_proxy,
                        timeout=3,
                    )
                    latency = resp.elapsed.total_seconds()
                    if resp.status_code in (200, 204) and latency < best_latency:
                        best_latency = latency
                        fast_candidate = formatted_proxy
                        if latency <= 1.2:
                            break  # سريع بما فيه الكفاية
                except Exception:
                    continue
            
            if fast_candidate:
                logging.info(f"Using proxy from file (latency≈{best_latency:.2f}s): {str(fast_candidate)[:30]}...")
                return fast_candidate
            else:
                logging.warning("⚠️ No fast/valid proxy found, continuing without proxy.")
        
        # إذا لم يوجد بروكسي في الملف، إرجاع سلسلة فارغة
        return ""

    def _generate_password_sofa_style(self) -> str:
        """
        توليد كلمة مرور عشوائية بنفس النمط العام لـ SoFa100200@@
        
        النمط: مقطعان حرفيان بحالة Title (حرف كبير ثم صغير لكل مقطع) +
               6 أرقام عشوائية +
               لاحقة ثابتة "@@" للحفاظ على رمز خاصين.
        مثال خرج: AbCd123456@@
        """
        import string
        first_chunk = random.choice(string.ascii_uppercase) + random.choice(string.ascii_lowercase)
        second_chunk = random.choice(string.ascii_uppercase) + random.choice(string.ascii_lowercase)
        digit_chunk = "".join(random.choices(string.digits, k=6))
        return f"{first_chunk}{second_chunk}{digit_chunk}@@"

    # ======================= OMO Captcha Extension Helpers ======================= #
    def _setup_omo_captcha_extension(self, context: playwright.sync_api.BrowserContext) -> bool:
        """فتح وتشغيل إضافة OMO Captcha إذا كانت مثبّتة في البروفايل."""
        try:
            ext_page = context.new_page()
            if not self._open_omo_extension(ext_page):
                logging.warning("OMO extension not accessible; attempting key entry on current page anyway.")
            # لا إعادة تحميل؛ افتح مرة واحدة، اكتب الكي، انتظر، ثم تابع
            key_ok = self._enter_omo_key(ext_page)
            ext_page.wait_for_timeout(2000)  # انتظار ثانيتين بعد إدخال الكي
            refresh_ok = self._click_omo_refresh(ext_page)
            ext_page.close()
            if key_ok:
                logging.info("OMO Captcha extension is set up and ready.")
            if not refresh_ok:
                logging.warning("OMO refresh button not clicked; extension may still work.")
            return True
        except Exception as e:
            logging.debug(f"OMO extension setup failed: {e}")
            return False

    def _open_omo_extension(self, page: playwright.sync_api.Page) -> bool:
        base = f"chrome-extension://{OMOCAPTCHA_EXTENSION_ID}"
        target_url = f"{base}/index.html"
        try:
            page.goto(target_url, wait_until="domcontentloaded", timeout=12000)
            page.wait_for_timeout(1800)
            current = page.url()
            if "chrome-extension://" in current and OMOCAPTCHA_EXTENSION_ID in current:
                logging.info(f"Opened OMO extension URL: {current}")
                return True
        except Exception as e:
            logging.debug(f"Extension nav failed for {target_url}: {e}")
        return False

    def _enter_omo_key(self, page: playwright.sync_api.Page) -> bool:
        """إدخال مفتاح OMO في صفحة الإضافة."""
        key_preview = OMOCAPTCHA_KEY[:8] + "..." if OMOCAPTCHA_KEY else "(empty)"
        logging.info(f"Entering OMO key: {key_preview}")
        xpath = '/html/body/div[1]/div/div[1]/div[2]/div[4]/input'
        selectors = [
            'input.chakra-input[placeholder*="client key" i]',
            'input.css-1dksk0v',
            'input[placeholder*="key" i]',
            'input[placeholder*="api" i]',
            'input[type="text"]',
            xpath,
            'input',
        ]
        for selector in selectors:
            try:
                if selector.startswith('/'):
                    el = page.wait_for_selector(f"xpath={selector}", timeout=6000)
                else:
                    el = page.wait_for_selector(selector, timeout=6000)
                if not el:
                    continue
                el.click()
                page.wait_for_timeout(150)
                try:
                    el.fill("")
                except Exception:
                    pass
                page.wait_for_timeout(100)
                el.fill(OMOCAPTCHA_KEY)
                page.wait_for_timeout(200)
                val = el.input_value() if hasattr(el, "input_value") else ""
                if val and val[: len(OMOCAPTCHA_KEY)] == OMOCAPTCHA_KEY:
                    logging.info(f"OMO key set via selector: {selector}")
                    return True
                # قبول حتى لو لم يُرجع نفس القيمة بالضبط
                return True
            except Exception:
                continue
        logging.warning("Failed to enter OMO key.")
        return False

    def _click_omo_refresh(self, page: playwright.sync_api.Page) -> bool:
        """النقر على زر التحديث في الإضافة."""
        selectors = [
            'button.chakra-button',
            'button[type="button"]',
            'button svg[viewBox="0 0 512 512"]',
            'button:has(svg[viewBox="0 0 512 512"])',
            'div.css-ls19pz button',
            'button:has(path[d*="M400 54.1"])',
        ]
        for selector in selectors:
            try:
                btn = page.wait_for_selector(selector, timeout=3000)
                if not btn:
                    continue
                btn.click()
                page.wait_for_timeout(300)
                btn.click()
                logging.info(f"Clicked OMO refresh button via selector: {selector}")
                page.wait_for_timeout(500)
                return True
            except Exception:
                continue
        # محاولة XPath
        try:
            xpath = '//button[.//svg[@viewBox="0 0 512 512"]]'
            btn = page.wait_for_selector(f"xpath={xpath}", timeout=3000)
            if btn:
                btn.click()
                page.wait_for_timeout(300)
                btn.click()
                logging.info("Clicked OMO refresh button via XPath.")
                page.wait_for_timeout(500)
                return True
        except Exception:
            pass
        logging.warning("Could not click OMO refresh button.")
        return False
    
    def register_and_activate_account(
        self,
        page: playwright.sync_api.Page,
        register_url: str = "https://visa.vfsglobal.com/are/en/prt/register",
        email_domain: str = "@storage-te.com"
    ) -> bool:
        """
        التسجيل في VFS وتفعيل الحساب
        
        Args:
            page: صفحة Playwright
            register_url: رابط التسجيل
            email_domain: نطاق الإيميل
        
        Returns:
            True إذا نجح التسجيل والتفعيل
        """
        import random
        import string
        import time
        from datetime import datetime
        
        try:
            from utils.account_manager import save_account, get_unused_account
            from utils.email_reader import get_activation_link_from_email
            from utils.config_reader import get_config_value, initialize_config
            
            # تهيئة الإعدادات
            initialize_config()
            
            # قراءة إعدادات إنشاء الإيميل
            email_generation_mode = get_config_value("email-generation", "email_generation_mode", "random").lower()
            fixed_email_base = get_config_value("email-generation", "fixed_email_base", "")
            email_domain_from_config = get_config_value("email-generation", "email_domain", email_domain)
            
            # استخدام email_domain من الإعدادات إذا كان متوفراً
            if email_domain_from_config and email_domain_from_config != email_domain:
                email_domain = email_domain_from_config
            
            # إنشاء الإيميل بناءً على الوضع المحدد
            if email_generation_mode == "fixed" and fixed_email_base:
                # استخدام إيميل ثابت مع إضافة نقطة بناءً على عدد الأحرف
                # وإضافة نص عشوائي لضمان أن الإيميل فريد في كل مرة
                from utils.account_manager import get_account_by_email
                
                max_attempts = 10  # محاولات قصوى لإنشاء إيميل فريد
                email = None
                
                for attempt in range(max_attempts):
                    # حساب عدد الأحرف قبل @
                    if "@" in fixed_email_base:
                        local_part, domain_part = fixed_email_base.split("@", 1)
                        # إضافة نص عشوائي قصير (3-4 أحرف) في نهاية الجزء المحلي لضمان التفرد
                        random_suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=4))
                        
                        # حساب عدد النقاط المطلوبة بناءً على طول الجزء المحلي
                        num_chars = len(local_part)
                        if num_chars > 1:
                            # حساب عدد النقاط: نقطة واحدة لكل حرفين تقريباً
                            num_dots = max(1, num_chars // 2)  # على الأقل نقطة واحدة إذا كان هناك أكثر من حرفين
                            
                            # إضافة النقاط بشكل عشوائي في مواضع مختلفة
                            local_chars = list(local_part)
                            # إنشاء قائمة بمواضع محتملة للنقاط (ولكن ليس في البداية أو النهاية)
                            possible_dot_positions = [i for i in range(1, len(local_chars) - 1)]
                            
                            # اختيار مواضع عشوائية للنقاط
                            if len(possible_dot_positions) > 0:
                                num_dots_to_add = min(num_dots, len(possible_dot_positions))
                                selected_positions = random.sample(possible_dot_positions, num_dots_to_add)
                                selected_positions.sort(reverse=True)  # ترتيب عكسي لإدراج النقاط من النهاية للبداية
                                
                                # إضافة النقاط في المواضع المختارة
                                for pos in selected_positions:
                                    local_chars.insert(pos, '.')
                            
                            local_part_with_dots = ''.join(local_chars)
                            # التأكد من عدم وجود نقطة في البداية أو النهاية
                            local_part_with_dots = local_part_with_dots.strip('.')
                            # التأكد من عدم وجود نقطة قبل @ مباشرة
                            if local_part_with_dots.endswith('.'):
                                local_part_with_dots = local_part_with_dots[:-1]
                            
                            # إضافة النص العشوائي قبل @ مباشرة
                            email = f"{local_part_with_dots}.{random_suffix}@{domain_part}"
                        else:
                            # إذا كان الجزء المحلي قصيراً جداً، نضيف النص العشوائي فقط
                            email = f"{local_part}.{random_suffix}@{domain_part}"
                    else:
                        # إذا لم يكن هناك @، نستخدم الإيميل كما هو مع إضافة نص عشوائي
                        random_suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=4))
                        email = f"{fixed_email_base}.{random_suffix}"
                    
                    # التحقق من أن الإيميل غير مستخدم مسبقاً
                    existing_account = get_account_by_email(email)
                    if not existing_account:
                        # الإيميل فريد، يمكن استخدامه
                        logging.info(f"📧 استخدام إيميل ثابت فريد مع نقاط: {email}")
                        break
                    else:
                        # الإيميل مستخدم مسبقاً، محاولة أخرى
                        logging.debug(f"⚠️ الإيميل {email} مستخدم مسبقاً، محاولة أخرى...")
                        if attempt == max_attempts - 1:
                            # إذا فشلت جميع المحاولات، نستخدم إيميل عشوائي كبديل
                            logging.warning(f"⚠️ فشل إنشاء إيميل فريد بعد {max_attempts} محاولات، استخدام إيميل عشوائي كبديل")
                            random_name = ''.join(random.choices(string.ascii_lowercase, k=8))
                            email = f"{random_name}{email_domain}"
                            logging.info(f"📧 استخدام إيميل عشوائي كبديل: {email}")
                
                # إذا لم يتم إنشاء إيميل بعد جميع المحاولات، نستخدم الإيميل الأساسي مع نص عشوائي
                if not email:
                    random_suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=4))
                    if "@" in fixed_email_base:
                        local_part, domain_part = fixed_email_base.split("@", 1)
                        email = f"{local_part}.{random_suffix}@{domain_part}"
                    else:
                        email = f"{fixed_email_base}.{random_suffix}"
                    logging.info(f"📧 استخدام إيميل ثابت مع نص عشوائي: {email}")
            else:
                # إنشاء إيميل عشوائي (السلوك الافتراضي)
                random_name = ''.join(random.choices(string.ascii_lowercase, k=8))
                email = f"{random_name}{email_domain}"
                logging.info(f"📧 استخدام إيميل عشوائي: {email}")
            
            # Password ثابت حسب طلب المستخدم (مع تحقق السياسة)
            FIXED_PASSWORD = "SoFa100200@@"
            
            # Password generation: 8-15 chars, must include upper/lower/digit/symbol ($@#!%*?&)
            uppercase = string.ascii_uppercase
            lowercase = string.ascii_lowercase
            digits = string.digits
            symbols = "$@#!%*?&"  # السماح بـ & بالإضافة إلى الرموز السابقة
            allowed = uppercase + lowercase + digits + symbols

            def validate_password(pwd: str) -> bool:
                """Validate VFS password policy exactly."""
                if not pwd or len(pwd) < 8 or len(pwd) > 15:
                    return False
                return (
                    any(c in uppercase for c in pwd) and
                    any(c in lowercase for c in pwd) and
                    any(c in digits for c in pwd) and
                    any(c in symbols for c in pwd) and
                    all(c in allowed for c in pwd)
                )
            
            def generate_password() -> str:
                """Generate a compliant password in one pass."""
                length = random.randint(8, 15)
                base = [
                    random.choice(uppercase),
                    random.choice(lowercase),
                    random.choice(digits),
                    random.choice(symbols),
                ]
                remaining = length - 4
                if remaining > 0:
                    base += random.choices(allowed, k=remaining)
                random.shuffle(base)
                return "".join(base)
            
            # توليد كلمة مرور عشوائية كل مرة
            password = FIXED_PASSWORD
            # استخدام الباسورد الثابت دائماً (مع تسجيل تنبيه إذا خالف السياسة)
            if not validate_password(password):
                logging.warning("⚠ كلمة المرور الثابتة لا تطابق سياسة الطول/الرموز، قد يرفضها الموقع.")
            logging.info(f"Using fixed password as requested: {password}")
            
            # إنشاء رقم هاتف صحيح (مصري أو إماراتي)
            # مصر (+20): يبدأ بـ 1 ثم 9 أرقام (إجمالي 10 أرقام)
            # الإمارات (+971): يبدأ بـ 5 ثم 8 أرقام (إجمالي 9 أرقام)
            country_choice = random.choice(['egypt', 'uae'])
            
            if country_choice == 'egypt':
                # رقم هاتف مصري صحيح: يبدأ بـ 1 ثم 9 أرقام
                # الأرقام المصرية للجوال تبدأ بـ 1 (مثل: 10xx, 11xx, 12xx, 15xx)
                first_digit = '1'
                second_digit = random.choice(['0', '1', '2', '5'])  # الأرقام الشائعة بعد 1
                remaining_digits = ''.join(random.choices(string.digits, k=8))
                phone_number = first_digit + second_digit + remaining_digits
                dial_code = '+20'
                logging.info(f"Generated Egyptian phone number: {dial_code} {phone_number}")
            else:
                # رقم هاتف إماراتي صحيح: يبدأ بـ 5 ثم 8 أرقام
                # الأرقام الإماراتية للجوال تبدأ بـ 5
                first_digit = '5'
                # الرقم الثاني عادة يكون 0, 4, 5, 6, 7, 8, 9
                second_digit = random.choice(['0', '4', '5', '6', '7', '8', '9'])
                remaining_digits = ''.join(random.choices(string.digits, k=7))
                phone_number = first_digit + second_digit + remaining_digits
                dial_code = '+971'
                logging.info(f"Generated UAE phone number: {dial_code} {phone_number}")
            
            # إنشاء session_id فريد لهذه الجلسة/النافذة
            import uuid
            session_id = str(uuid.uuid4())[:8]
            # حفظ session_id في self للاستخدام لاحقاً
            if not hasattr(self, 'current_session_id'):
                self.current_session_id = session_id
            
            # حفظ البيانات مع session_id منفصل
            account_data = {
                'email': email,
                'password': password,
                'phone_number': phone_number,
                'dial_code': dial_code,
                'activated': False,
                'session_id': session_id
            }
            save_account(account_data, session_id=session_id)
            logging.info(f"Created new account and saved: {email} (session: {session_id})")
            
            logging.info(f"Navigating to registration page: {register_url}")
            
            # محاولة الوصول إلى الصفحة الرئيسية أولاً
            try:
                logging.info("Visiting main page first to establish session...")
                page.goto(
                    "https://visa.vfsglobal.com/are/en/prt",
                    wait_until="domcontentloaded",
                    timeout=60000,
                )
                page.wait_for_timeout(int(random.uniform(1, 2) * 1000))
            except Exception as e:
                logging.debug(f"Could not visit main page first: {e}")
            
            # استخدام إعدادات محسّنة للتنقل
            # فتح صفحة التسجيل بدون تعيين Referer مخصص لتقليل أي تباطؤ متعلق بالهيدرز
            page.goto(
                register_url,
                wait_until="domcontentloaded",
                timeout=90000,
            )
            
            # محاكاة سلوك بشري - تحريك الماوس
            try:
                page.mouse.move(random.randint(100, 500), random.randint(100, 500))
                page.wait_for_timeout(int(random.uniform(0.3, 0.8) * 1000))
            except Exception:
                pass
            
            # التحقق من وجود Cloudflare challenge وانتظار حله
            # تسريع: تقليل عدد محاولات Cloudflare
            max_cloudflare_attempts = 5
            for cf_attempt in range(max_cloudflare_attempts):
                try:
                    cloudflare_selectors = [
                        'text=Checking your browser',
                        'text=Just a moment',
                        '#challenge-form',
                        '.cf-browser-verification',
                        'text=Please wait',
                        'text=Verifying you are human'
                    ]
                    cf_detected = False
                    for selector in cloudflare_selectors:
                        try:
                            element = page.locator(selector).first
                            if element.is_visible(timeout=3000):
                                logging.info(f"Cloudflare challenge detected (attempt {cf_attempt + 1}/{max_cloudflare_attempts}), waiting...")
                                cf_detected = True
                                page.wait_for_selector(selector, state="hidden", timeout=60000)
                                page.wait_for_timeout(int(random.uniform(1, 2) * 1000))
                                break
                        except Exception:
                            continue
                    
                    if not cf_detected:
                        break
                except Exception:
                    pass
            
            # التحقق من وجود خطأ 403201 ومحاولة حله
            max_403_attempts = 3
            for attempt_403 in range(max_403_attempts):
                try:
                    page_content = page.content()
                    if '"code":"403201"' in page_content or '"code": "403201"' in page_content:
                        logging.warning(f"⚠️ 403201 error detected (attempt {attempt_403 + 1}/{max_403_attempts}), trying alternative approach...")
                        
                        # انتظار أطول
                        page.wait_for_timeout(int(random.uniform(2, 4) * 1000))
                        
                        # محاولة إعادة تحميل الصفحة
                        page.reload(wait_until="domcontentloaded", timeout=90000)
                        page.wait_for_timeout(int(random.uniform(2, 3) * 1000))
                        
                        # محاكاة سلوك بشري بعد إعادة التحميل
                        try:
                            page.mouse.move(random.randint(100, 500), random.randint(100, 500))
                            page.wait_for_timeout(int(random.uniform(1, 2) * 1000))
                            page.mouse.move(random.randint(200, 600), random.randint(200, 600))
                            page.wait_for_timeout(int(random.uniform(1, 2) * 1000))
                        except Exception:
                            pass
                        
                        # التحقق مرة أخرى
                        page_content = page.content()
                        if '"code":"403201"' not in page_content and '"code": "403201"' not in page_content:
                            logging.info("✅ 403201 error resolved")
                            break
                    else:
                        break
                except Exception as e:
                    logging.debug(f"Error checking 403201: {e}")
                    if attempt_403 < max_403_attempts - 1:
                        page.wait_for_timeout(int(random.uniform(3, 5) * 1000))
            
            # انتظار تحميل الصفحة بالكامل
            logging.info("Waiting for page to fully load...")
            try:
                page.wait_for_load_state("networkidle", timeout=60000)
            except Exception:
                logging.debug("Networkidle timeout, continuing anyway...")
            
            # انتظار إضافي لتحميل العناصر الديناميكية
            page.wait_for_timeout(int(random.uniform(2, 3) * 1000))
            
            # التحقق من ظهور الكوكيز كل 3 ثواني لمدة 60 ثانية (60 ثانية / 3 ثواني = 20 محاولة)
            logging.info("Checking for cookie banner (checking every 3 seconds for 60 seconds)...")
            cookie_selectors = [
                '#onetrust-accept-btn-handler',
                'button#onetrust-accept-btn-handler',
                'button:has-text("Accept All Cookies")',
                'button[aria-label*="Accept All"]',
                '#onetrust-button-group button:last-child',
                '.onetrust-banner-options button:last-child',
                '#onetrust-banner-sdk',
                '.otFloatingRounded'
            ]
            
            cookie_accepted = False
            # تسريع: تقليل الزمن الإجمالي لفحص الكوكيز
            max_attempts = 10  # ~30 ثانية إذا فاصل 3 ثوانٍ
            check_interval = 3  # ثواني
            
            for attempt in range(max_attempts):
                try:
                    # التحقق من وجود الكوكيز
                    cookie_found = False
                    cookie_button = None
                    
                    for selector in cookie_selectors:
                        try:
                            element = page.locator(selector).first
                            if element.is_visible(timeout=2000):
                                cookie_found = True
                                # إذا كان selector زر، احفظه
                                if 'button' in selector or 'onetrust-accept' in selector:
                                    cookie_button = element
                                break
                        except Exception:
                            continue
                    
                    if cookie_found:
                        logging.info(f"✅ Cookie banner detected (attempt {attempt + 1}/{max_attempts})")
                        
                        # إذا لم نجد الزر مباشرة، ابحث عنه
                        if not cookie_button:
                            for selector in cookie_selectors[:6]:  # فقط selectors الأزرار
                                try:
                                    cookie_button = page.locator(selector).first
                                    if cookie_button.is_visible(timeout=2000):
                                        break
                                except Exception:
                                    continue
                        
                        if cookie_button and cookie_button.is_visible():
                            # انتظار قصير قبل النقر
                            page.wait_for_timeout(int(random.uniform(300, 600)))
                            cookie_button.click()
                            logging.info("✅ Cookies accepted successfully")
                            cookie_accepted = True
                            
                            # انتظار أقصر بعد قبول الكوكيز
                            wait_time = int(random.uniform(2, 4) * 1000)
                            logging.info(f"Waiting {wait_time/1000:.1f} seconds after accepting cookies...")
                            page.wait_for_timeout(wait_time)
                            break
                        else:
                            logging.debug("Cookie banner found but button not clickable yet, waiting...")
                    
                    if attempt < max_attempts - 1:
                        logging.debug(f"Cookie banner not found yet (attempt {attempt + 1}/{max_attempts}), checking again in {check_interval} seconds...")
                        page.wait_for_timeout(check_interval * 1000)
                    
                except Exception as e:
                    logging.debug(f"Error checking for cookies (attempt {attempt + 1}): {e}")
                    if attempt < max_attempts - 1:
                        page.wait_for_timeout(check_interval * 1000)
            
            if not cookie_accepted:
                logging.warning("⚠️ Cookie button not found after 60 seconds, continuing anyway...")
            
            # محاكاة سلوك بشري - تحريك الماوس والتمرير
            try:
                page.mouse.move(random.randint(100, 500), random.randint(100, 500))
                page.wait_for_timeout(int(random.uniform(300, 600)))
                page.evaluate("window.scrollTo(0, 200)")
                page.wait_for_timeout(int(random.uniform(500, 800)))
                page.evaluate("window.scrollTo(0, 0)")
                page.wait_for_timeout(int(random.uniform(500, 800)))
            except Exception:
                pass
            
            # ملء بيانات التسجيل
            logging.info(f"Filling registration form with email: {email}")
            
            # محاولة العثور على حقول النموذج مع إعادة المحاولة
            max_form_attempts = 3
            email_input = None
            
            for form_attempt in range(max_form_attempts):
                # Email - محاولة عدة selectors
                email_selectors = [
                    'input[id="inputEmail"]',
                    'input[formcontrolname="email"]',
                    'input[type="email"]',
                    'input[name="email"]',
                    'input[placeholder*="email" i]',
                    'input[placeholder*="Email" i]',
                    'input.mat-input-element[formcontrolname="email"]',
                    'input[ng-reflect-name="email"]',
                    'input[data-placeholder*="email" i]'
                ]
                
                for selector in email_selectors:
                    try:
                        email_input = page.locator(selector).first
                        if email_input.is_visible(timeout=10000):
                            logging.info(f"✅ Found email input field using selector: {selector}")
                            break
                    except Exception:
                        continue
                
                if email_input and email_input.is_visible():
                    break
                
                # إذا لم نجد الحقل، انتظر ثم أعد المحاولة
                if form_attempt < max_form_attempts - 1:
                    logging.warning(f"Email input field not found (attempt {form_attempt + 1}/{max_form_attempts}), waiting and retrying...")
                    page.wait_for_timeout(int(random.uniform(2, 4) * 1000))
                    
                    # محاولة إعادة تحميل الصفحة
                    try:
                        page.reload(wait_until="domcontentloaded", timeout=90000)
                        page.wait_for_timeout(int(random.uniform(2, 3) * 1000))
                        page.wait_for_load_state("networkidle", timeout=60000)
                    except Exception:
                        pass
            
            if not email_input or not email_input.is_visible():
                logging.error("❌ Email input field not found after all attempts")
                # محاولة التقاط screenshot للمساعدة في التشخيص
                try:
                    page.screenshot(path="error_email_field_not_found.png")
                    logging.info("Screenshot saved to error_email_field_not_found.png")
                except Exception:
                    pass
                return False
            
            # ملء الإيميل مع محاكاة الكتابة البشرية
            try:
                email_input.click()
                page.wait_for_timeout(int(random.uniform(200, 400)))
                email_input.fill(email, timeout=10000)
                page.wait_for_timeout(int(random.uniform(300, 600)))
            except Exception as e:
                logging.warning(f"Error filling email: {e}, retrying after reload...")
                try:
                    page.reload(wait_until="domcontentloaded", timeout=90000)
                    page.wait_for_load_state("networkidle", timeout=60000)
                    page.wait_for_timeout(int(random.uniform(1, 2) * 1000))
                    
                    # إعادة العثور على حقل البريد بعد إعادة التحميل
                    email_input_retry = None
                    for selector in [
                        'input[id="inputEmail"]',
                        'input[formcontrolname="email"]',
                        'input[type="email"]',
                        'input[name="email"]',
                        'input[placeholder*="email" i]',
                        'input[placeholder*="Email" i]',
                        'input.mat-input-element[formcontrolname="email"]',
                        'input[ng-reflect-name="email"]',
                        'input[data-placeholder*="email" i]'
                    ]:
                        try:
                            email_input_retry = page.locator(selector).first
                            if email_input_retry.is_visible(timeout=8000):
                                break
                        except Exception:
                            continue
                    
                    if email_input_retry and email_input_retry.is_visible():
                        email_input_retry.click()
                        page.wait_for_timeout(int(random.uniform(200, 400)))
                        email_input_retry.fill(email, timeout=10000)
                        page.wait_for_timeout(int(random.uniform(300, 600)))
                        logging.info("✓ Retried email fill after reload successfully.")
                        email_input = email_input_retry
                    else:
                        logging.warning("Email input not found after reload retry.")
                except Exception as e2:
                    logging.warning(f"Alternative email fill after reload failed: {e2}")
                    try:
                        email_input.fill(email)
                    except Exception:
                        pass
            
            page.wait_for_timeout(int(random.uniform(500, 1000)))
            
            # Password - محاولة عدة selectors
            password_input = None
            password_selectors = [
                'input[formcontrolname="password"]',
                'input[type="password"]',
                'input[name="password"]',
                'input[placeholder*="password" i]',
                'input[placeholder*="Password" i]'
            ]
            
            for selector in password_selectors:
                try:
                    password_input = page.locator(selector).first
                    if password_input.is_visible(timeout=10000):
                        break
                except Exception:
                    continue
            
            if not password_input or not password_input.is_visible():
                logging.error("Password input field not found")
                return False
            
            try:
                password_input.click()
                page.wait_for_timeout(int(random.uniform(200, 400)))
                # مسح الحقل أولاً
                password_input.clear()
                page.wait_for_timeout(int(random.uniform(100, 200)))
                # كتابة كلمة المرور حرفاً بحرف (typing) بدلاً من اللصق
                logging.info("Typing password character by character...")
                for char in password:
                    password_input.type(char, delay=random.uniform(50, 150))
                page.wait_for_timeout(int(random.uniform(300, 600)))
            except Exception as e:
                logging.warning(f"Error typing password: {e}, trying alternative method...")
                try:
                    password_input.clear()
                    for char in password:
                        password_input.type(char, delay=random.uniform(50, 150))
                except Exception as e2:
                    logging.warning(f"Alternative typing method failed: {e2}, using fill as last resort...")
                    password_input.fill(password)
            
            page.wait_for_timeout(int(random.uniform(500, 1000)))
            
            # Confirm Password - محاولة عدة selectors
            confirm_password_input = None
            confirm_password_selectors = [
                'input[formcontrolname="confirmPassword"]',
                'input[formcontrolname="confirm_password"]',
                'input[name="confirmPassword"]',
                'input[name="confirm_password"]',
                'input[placeholder*="confirm" i]',
                'input[placeholder*="Confirm" i]'
            ]
            
            for selector in confirm_password_selectors:
                try:
                    confirm_password_input = page.locator(selector).first
                    if confirm_password_input.is_visible(timeout=10000):
                        break
                except Exception:
                    continue
            
            if not confirm_password_input or not confirm_password_input.is_visible():
                logging.error("Confirm password input field not found")
                return False
            
            try:
                confirm_password_input.click()
                page.wait_for_timeout(int(random.uniform(200, 400)))
                # مسح الحقل أولاً
                confirm_password_input.clear()
                page.wait_for_timeout(int(random.uniform(100, 200)))
                # كتابة كلمة المرور حرفاً بحرف (typing) بدلاً من اللصق
                logging.info("Typing confirm password character by character...")
                for char in password:
                    confirm_password_input.type(char, delay=random.uniform(50, 150))
                page.wait_for_timeout(int(random.uniform(300, 600)))
            except Exception as e:
                logging.warning(f"Error typing confirm password: {e}, trying alternative method...")
                try:
                    confirm_password_input.clear()
                    for char in password:
                        confirm_password_input.type(char, delay=random.uniform(50, 150))
                except Exception as e2:
                    logging.warning(f"Alternative typing method failed: {e2}, using fill as last resort...")
                    confirm_password_input.fill(password)
            
            page.wait_for_timeout(int(random.uniform(500, 1000)))
            
            # Dial Code (اختيار حسب dial_code المحفوظ)
            try:
                dial_code_select = page.locator('mat-select[formcontrolname="dialcode"]').first
                if dial_code_select.is_visible(timeout=5000):
                    dial_code_select.click()
                    page.wait_for_timeout(1000)
                    
                    # تحديد نص البحث حسب dial_code
                    # في القائمة المنسدلة النص يكون مثل "Egypt(20)" أو "United Arab Emirates(971)"
                    search_text = None
                    if dial_code == '+20':
                        # البحث عن مصر: يمكن البحث عن "(20)" أو "Egypt"
                        search_text = '(20)'
                        country_name = 'Egypt'
                    elif dial_code == '+971':
                        # البحث عن الإمارات: يمكن البحث عن "(971)" أو "United Arab Emirates"
                        search_text = '(971)'
                        country_name = 'United Arab Emirates'
                    else:
                        # للدول الأخرى، استخدم dial_code بدون علامة +
                        search_text = f'({dial_code[1:]})'  # إزالة علامة +
                    
                    # محاولة البحث عن dial_code في النص
                    dial_code_option = None
                    if search_text:
                        dial_code_option = page.locator('mat-option').filter(has_text=search_text).first
                        if dial_code_option.is_visible(timeout=3000):
                            dial_code_option.click()
                            logging.info(f"Selected dial code: {dial_code} using search text: {search_text}")
                            page.wait_for_timeout(1000)
                    
                    # إذا لم يُعثر، جرب البحث عن اسم البلد
                    if not dial_code_option or not dial_code_option.is_visible():
                        if dial_code == '+20':
                            dial_code_option = page.locator('mat-option').filter(has_text='Egypt').first
                        elif dial_code == '+971':
                            dial_code_option = page.locator('mat-option').filter(has_text='United Arab Emirates').first
                        
                        if dial_code_option and dial_code_option.is_visible(timeout=3000):
                            dial_code_option.click()
                            logging.info(f"Selected dial code: {dial_code} using country name: {country_name}")
                            page.wait_for_timeout(1000)
                        else:
                            # إذا لم يُعثر، جرب +20 كبديل افتراضي
                            logging.warning(f"Dial code {dial_code} not found, trying Egypt(20) as fallback...")
                            dial_code_option = page.locator('mat-option').filter(has_text='(20)').first
                            if dial_code_option.is_visible(timeout=3000):
                                dial_code_option.click()
                                page.wait_for_timeout(1000)
            except Exception as e:
                logging.debug(f"Could not select dial code: {e}")
            
            # Mobile Number
            mobile_input = page.locator('input[formcontrolname="contact"]').first
            mobile_input.wait_for(state="visible", timeout=15000)
            mobile_input.fill(phone_number)
            page.wait_for_timeout(500)
            
            # الموافقة على الشروط - تحديد جميع الـ checkboxes
            page.wait_for_timeout(1000)
            logging.info("Checking all required checkboxes...")
            
            # قائمة بجميع الـ checkboxes المطلوبة
            checkboxes = [
                {
                    'name': 'Privacy Notice',
                    'formcontrolname': 'processPerDataAgreed',
                    'selector': 'mat-checkbox[formcontrolname="processPerDataAgreed"]',
                    'input_selector': 'input[type="checkbox"][id*="mat-mdc-checkbox-0"]',
                    'xpath': '/html/body/app-root/div/main/div/app-on-boarding/section/div/div/mat-card/form/div[5]/div[1]/mat-checkbox/div/div/input'
                },
                {
                    'name': 'Data Transfer',
                    'formcontrolname': 'intTransPerDataAgreed',
                    'selector': 'mat-checkbox[formcontrolname="intTransPerDataAgreed"]',
                    'input_selector': 'input[type="checkbox"][id*="mat-mdc-checkbox-1"]',
                    'xpath': '/html/body/app-root/div/main/div/app-on-boarding/section/div/div/mat-card/form/div[5]/div[2]/mat-checkbox/div/div/input'
                },
                {
                    'name': 'Terms & Conditions',
                    'formcontrolname': 'termAndConditionAgreed',
                    'selector': 'mat-checkbox[formcontrolname="termAndConditionAgreed"]',
                    'input_selector': 'input[type="checkbox"][id*="mat-mdc-checkbox-2"]',
                    'xpath': '/html/body/app-root/div/main/div/app-on-boarding/section/div/div/mat-card/form/div[5]/div[3]/mat-checkbox/div/div/input'
                }
            ]
            
            for checkbox_info in checkboxes:
                checkbox_name = checkbox_info['name']
                checkbox_selector = checkbox_info['selector']
                input_selector = checkbox_info['input_selector']
                xpath_selector = checkbox_info.get('xpath')
                
                try:
                    # محاولة 1: استخدام mat-checkbox
                    checkbox = page.locator(checkbox_selector).first
                    if checkbox.is_visible(timeout=5000):
                        # التحقق من حالة الـ checkbox مع حماية من أخطاء النوع
                        try:
                            is_checked = checkbox.is_checked()
                        except Exception:
                            aria_checked = checkbox.get_attribute("aria-checked")
                            is_checked = str(aria_checked).lower() == "true"
                        if not is_checked:
                            # النقر على الـ checkbox
                            checkbox.click()
                            page.wait_for_timeout(int(random.uniform(300, 600)))
                            
                            # التحقق من أن الـ checkbox تم تحديده
                            try:
                                post_checked = checkbox.is_checked()
                            except Exception:
                                aria_checked = checkbox.get_attribute("aria-checked")
                                post_checked = str(aria_checked).lower() == "true"
                            if post_checked:
                                logging.info(f"✓ {checkbox_name} checkbox checked successfully")
                            else:
                                # محاولة 2: النقر على الـ input مباشرة
                                try:
                                    input_element = page.locator(input_selector).first
                                    if input_element.is_visible(timeout=3000):
                                        try:
                                            already = input_element.is_checked()
                                        except Exception:
                                            aria_checked = input_element.get_attribute("aria-checked")
                                            already = str(aria_checked).lower() == "true"
                                        if not already:
                                            input_element.click()
                                            page.wait_for_timeout(int(random.uniform(300, 600)))
                                            logging.info(f"✓ {checkbox_name} checkbox checked via input element")
                                        else:
                                            logging.info(f"✓ {checkbox_name} checkbox already checked (input)")
                                except Exception:
                                    # محاولة 3: استخدام JavaScript
                                    try:
                                        page.evaluate(f"""
                                            const checkbox = document.querySelector('{checkbox_selector}');
                                            if (checkbox) {{
                                                const input = checkbox.querySelector('input[type="checkbox"]') || checkbox.querySelector('input');
                                                if (input && !input.checked) {{
                                                    input.click();
                                                }}
                                            }}
                                        """)
                                        page.wait_for_timeout(int(random.uniform(300, 600)))
                                        logging.info(f"✓ {checkbox_name} checkbox checked via JavaScript")
                                    except Exception as js_e:
                                        logging.warning(f"Failed to check {checkbox_name} checkbox via JavaScript: {js_e}")
                        else:
                            logging.info(f"✓ {checkbox_name} checkbox already checked")
                    else:
                        logging.warning(f"{checkbox_name} checkbox not visible")
                except Exception as e:
                    logging.warning(f"Could not check {checkbox_name} checkbox: {e}")
                    # محاولة بديلة: البحث عن الـ checkbox باستخدام النص
                    try:
                        if checkbox_name == 'Privacy Notice':
                            alt_checkbox = page.locator('mat-checkbox').filter(has_text='consent to the processing').first
                        elif checkbox_name == 'Data Transfer':
                            alt_checkbox = page.locator('mat-checkbox').filter(has_text='international transfer').first
                        elif checkbox_name == 'Terms & Conditions':
                            alt_checkbox = page.locator('mat-checkbox').filter(has_text='terms and conditions').first
                        else:
                            alt_checkbox = None
                        
                        if alt_checkbox and alt_checkbox.is_visible(timeout=3000):
                            if not alt_checkbox.is_checked():
                                alt_checkbox.click()
                                page.wait_for_timeout(int(random.uniform(300, 600)))
                                logging.info(f"✓ {checkbox_name} checkbox checked via alternative method")
                        else:
                            # محاولة أخيرة عبر XPath محدد
                            try:
                                if xpath_selector:
                                    input_el = page.wait_for_selector(f"xpath={xpath_selector}", timeout=3000)
                                    if input_el:
                                        input_el.click()
                                        page.wait_for_timeout(int(random.uniform(300, 600)))
                                        logging.info(f"✓ {checkbox_name} checkbox checked via XPath")
                            except Exception:
                                pass
                    except Exception as alt_e:
                        logging.debug(f"Alternative method failed for {checkbox_name}: {alt_e}")
            
            # التحقق النهائي من أن جميع الـ checkboxes محددة
            page.wait_for_timeout(500)
            all_checked = True
            for checkbox_info in checkboxes:
                try:
                    checkbox = page.locator(checkbox_info['selector']).first
                    if checkbox.is_visible(timeout=3000):
                        if not checkbox.is_checked():
                            all_checked = False
                            logging.warning(f"⚠ {checkbox_info['name']} checkbox is not checked!")
                except Exception:
                    pass
            
            if all_checked:
                logging.info("✓ All checkboxes are checked successfully")
            else:
                logging.warning("⚠ Some checkboxes may not be checked properly")
            
            # انتظار حل Cloudflare Turnstile (إن وجد)
            logging.info("Waiting for CAPTCHA/Turnstile to be solved...")
            page.wait_for_timeout(5000)
            
            # الضغط على حقل الباسورد قبل الضغط على زر التسجيل
            try:
                password_selectors_for_click = [
                    'input[formcontrolname="password"]',
                    'input[type="password"]',
                    'input[name="password"]',
                ]
                password_clicked = False
                for selector in password_selectors_for_click:
                    try:
                        pwd_field = page.locator(selector).first
                        if pwd_field.is_visible(timeout=3000):
                            pwd_field.click()
                            page.wait_for_timeout(int(random.uniform(200, 400)))
                            logging.info("Clicked password field before registration button")
                            password_clicked = True
                            break
                    except Exception:
                        continue
                if not password_clicked:
                    logging.debug("Could not click password field, continuing anyway...")
            except Exception as e:
                logging.debug(f"Error clicking password field: {e}")
            
            # النقر على زر التسجيل
            register_button = page.locator('button[type="submit"]').first
            register_button.wait_for(state="visible", timeout=15000)
            
            # التحقق من أن الزر مفعّل
            max_wait_attempts = 10
            for attempt in range(max_wait_attempts):
                if register_button.is_enabled():
                    register_button.click()
                    logging.info("Registration form submitted")
                    break
                else:
                    logging.debug(f"Register button is disabled, waiting... (attempt {attempt+1}/{max_wait_attempts})")
                    page.wait_for_timeout(2000)
            else:
                logging.warning("Register button remained disabled, retyping password and confirm password...")
                
                # إعادة كتابة كلمة المرور وتأكيد كلمة المرور
                try:
                    # إعادة كتابة كلمة المرور
                    if password_input and password_input.is_visible():
                        password_input.click()
                        password_input.clear()
                        page.wait_for_timeout(300)
                        logging.info("Retyping password character by character...")
                        for char in password:
                            password_input.type(char, delay=random.uniform(50, 150))
                        page.wait_for_timeout(300)
                        logging.info("✅ Password retyped successfully")
                    else:
                        # محاولة إيجاد حقل كلمة المرور مرة أخرى
                        password_selectors = [
                            'input[formcontrolname="password"]',
                            'input[type="password"]',
                            'input[name="password"]',
                            'input[id*="password" i]'
                        ]
                        for selector in password_selectors:
                            try:
                                pwd_field = page.locator(selector).first
                                if pwd_field.is_visible(timeout=3000):
                                    pwd_field.click()
                                    pwd_field.clear()
                                    page.wait_for_timeout(300)
                                    logging.info("Retyping password character by character...")
                                    for char in password:
                                        pwd_field.type(char, delay=random.uniform(50, 150))
                                    page.wait_for_timeout(300)
                                    logging.info("✅ Password retyped successfully")
                                    break
                            except Exception:
                                continue
                    
                    # إعادة كتابة تأكيد كلمة المرور
                    if confirm_password_input and confirm_password_input.is_visible():
                        confirm_password_input.click()
                        confirm_password_input.clear()
                        page.wait_for_timeout(300)
                        logging.info("Retyping confirm password character by character...")
                        for char in password:
                            confirm_password_input.type(char, delay=random.uniform(50, 150))
                        page.wait_for_timeout(500)
                        logging.info("✅ Confirm password retyped successfully")
                    else:
                        # محاولة إيجاد حقل تأكيد كلمة المرور مرة أخرى
                        confirm_password_selectors = [
                            'input[formcontrolname="confirmPassword"]',
                            'input[formcontrolname="confirm_password"]',
                            'input[name="confirmPassword"]',
                            'input[name="confirm_password"]',
                            'input[id*="confirm" i]'
                        ]
                        for selector in confirm_password_selectors:
                            try:
                                confirm_pwd_field = page.locator(selector).first
                                if confirm_pwd_field.is_visible(timeout=3000):
                                    confirm_pwd_field.click()
                                    confirm_pwd_field.clear()
                                    page.wait_for_timeout(300)
                                    logging.info("Retyping confirm password character by character...")
                                    for char in password:
                                        confirm_pwd_field.type(char, delay=random.uniform(50, 150))
                                    page.wait_for_timeout(500)
                                    logging.info("✅ Confirm password retyped successfully")
                                    break
                            except Exception:
                                continue
                    
                    # انتظار قليل بعد إعادة الكتابة
                    page.wait_for_timeout(1000)
                    
                    # محاولة النقر على زر التسجيل مرة أخرى
                    if register_button.is_enabled():
                        register_button.click()
                        logging.info("✅ Registration form submitted after retyping passwords")
                    else:
                        logging.warning("Register button still disabled after retyping, clicking anyway...")
                        register_button.click()
                except Exception as retype_error:
                    logging.warning(f"Error retyping passwords: {retype_error}, clicking register button anyway...")
                    register_button.click()
            
            # التحقق من رسالة تطابق كلمة المرور وإعادة المحاولة عند الحاجة
            # إضافة حلقة للتحقق من رسالة الخطأ وإعادة المحاولة حتى 3 مرات
            max_password_retry = 3
            password_retry_count = 0
            
            while password_retry_count < max_password_retry:
                try:
                    # التحقق من رسالة الخطأ بعد النقر على زر التسجيل
                    page.wait_for_timeout(1500)  # انتظار قليل لظهور رسالة الخطأ إن وجدت
                    
                    error_selectors = [
                        'text=The password and confirm password do not match',
                        '#errorConfirmPassword',
                        '.errorMessage:has-text("password and confirm password do not match")',
                        'div.errorMessage.c-brand-error:has-text("password and confirm password")',
                        'div[id="errorConfirmPassword"]',
                    ]
                    
                    error_visible = False
                    for error_selector in error_selectors:
                        try:
                            error_element = page.locator(error_selector).first
                            if error_element.is_visible(timeout=3000):
                                logging.warning(f"⚠️ Password mismatch error detected: {error_selector}")
                                error_visible = True
                                break
                        except Exception:
                            continue
                    
                    if error_visible:
                        password_retry_count += 1
                        logging.warning(f"🔄 Password mismatch error detected (attempt {password_retry_count}/{max_password_retry}). Retyping passwords and resubmitting...")
                        
                        # إعادة كتابة كلمة المرور والتأكيد بشكل صحيح
                        if password_input and password_input.is_visible():
                            password_input.click()
                            password_input.clear()
                            page.wait_for_timeout(300)
                            # كتابة كلمة المرور حرفاً بحرف
                            logging.info("Retyping password character by character...")
                            for char in password:
                                password_input.type(char, delay=random.uniform(50, 150))
                            page.wait_for_timeout(300)
                        
                        if confirm_password_input and confirm_password_input.is_visible():
                            confirm_password_input.click()
                            confirm_password_input.clear()
                            page.wait_for_timeout(300)
                            # كتابة كلمة المرور التأكيد حرفاً بحرف
                            logging.info("Retyping confirm password character by character...")
                            for char in password:
                                confirm_password_input.type(char, delay=random.uniform(50, 150))
                            page.wait_for_timeout(500)
                        
                        # إعادة النقر على زر التسجيل
                        try:
                            register_button = page.locator('button[type="submit"]').first
                            if register_button.is_visible():
                                register_button.click()
                                logging.info(f"✅ Resubmitted registration after password mismatch (attempt {password_retry_count}).")
                                page.wait_for_timeout(2000)  # انتظار بعد إعادة الإرسال
                                
                                # التحقق مرة أخرى من رسالة الخطأ بعد إعادة الإرسال
                                page.wait_for_timeout(1500)
                                error_still_visible = False
                                for error_selector in error_selectors:
                                    try:
                                        error_element = page.locator(error_selector).first
                                        if error_element.is_visible(timeout=2000):
                                            error_still_visible = True
                                            logging.warning(f"⚠️ Password mismatch error still present after retry {password_retry_count}.")
                                            break
                                    except Exception:
                                        continue
                                
                                # إذا لم تظهر رسالة الخطأ، نجحت العملية
                                if not error_still_visible:
                                    logging.info("✅ Password mismatch resolved! Registration should proceed.")
                                    break
                                else:
                                    # إذا كانت هذه آخر محاولة، تسجيل تحذير
                                    if password_retry_count >= max_password_retry:
                                        logging.error(f"❌ Password mismatch error persists after {max_password_retry} attempts.")
                                        break
                        except Exception as e:
                            logging.warning(f"⚠️ Could not resubmit after password mismatch: {e}")
                            break
                    else:
                        # لا توجد رسالة خطأ، نجحت العملية
                        logging.info("✅ No password mismatch error detected. Registration should proceed.")
                        break
                        
                except Exception as e:
                    logging.debug(f"Password mismatch handling error: {e}")
                    break
            
            # انتظار رسالة النجاح
            logging.info("Waiting for registration success message...")
            try:
                # محاولة عدة رسائل نجاح محتملة
                success_selectors = [
                    'text=Almost Done',
                    'text=almost done',
                    'text=Registration successful',
                    'text=Check your email'
                ]
                success_found = False
                for selector in success_selectors:
                    try:
                        page.locator(selector).first.wait_for(state="visible", timeout=30000)
                        logging.info("Registration successful! Waiting for activation email...")
                        success_found = True
                        break
                    except Exception:
                        continue
                
                if not success_found:
                    logging.warning("Success message not found, but continuing...")
            except Exception as e:
                logging.warning(f"Could not verify success message: {e}")
            
            # قراءة رابط التفعيل من الإيميل مع انتظار أطول
            # البحث عن آخر رسالة موجهة لنفس الإيميل المسجل
            logging.info(f"Reading activation email for {email} (waiting up to 10 minutes)...")
            activation_link = get_activation_link_from_email(
                sender="donotreply@vfsglobal.com",
                subject_keyword="Welcome",
                timeout=600,
                email_to=email  # البحث عن رسالة موجهة لهذا الحساب تحديداً
            )
            
            if not activation_link:
                logging.error("Failed to get activation link from email after waiting.")
                return False
            
            # فتح رابط التفعيل
            logging.info(f"Opening activation link: {activation_link[:100]}...")
            page.goto(activation_link, wait_until="domcontentloaded", timeout=90000)
            try:
                page.wait_for_load_state("networkidle", timeout=45000)
            except Exception:
                logging.debug("Networkidle timeout during activation, continuing...")
            
            # انتظار عشوائي بين 25-35 ثانية لضمان اكتمال التفعيل
            wait_time = random.randint(25, 35)
            logging.info(f"Waiting {wait_time} seconds for activation to complete...")
            page.wait_for_timeout(wait_time * 1000)
            
            # الانتظار حتى يظهر فورم تسجيل الدخول بعد التفعيل (حتى 30 ثانية)
            logging.info("Waiting for login form to appear after activation...")
            login_form_selectors = [
                '#email',
                '#password',
                'input[formcontrolname="username"]',
                'input[formcontrolname="password"]',
                '#mat-input-0',
                '#mat-input-1',
                'input[id="inputEmail"]',
                'button:has-text("Sign In")',
                'button[type="submit"]'
            ]
            
            login_form_found = False
            max_wait_time = 30  # انتظار حتى 30 ثانية
            wait_start = time.time()
            
            while (time.time() - wait_start) < max_wait_time:
                for selector in login_form_selectors:
                    try:
                        element = page.locator(selector).first
                        if element.is_visible(timeout=2000):
                            logging.info(f"✅ Login form detected after activation (found: {selector})")
                            login_form_found = True
                            break
                    except Exception:
                        continue
                
                if login_form_found:
                    break
                
                # انتظار قليل قبل المحاولة التالية
                page.wait_for_timeout(2000)
            
            if not login_form_found:
                logging.warning("Login form did not appear after waiting. Continuing anyway...")
            
            # إذا ظهر فورم تسجيل الدخول، تسجيل الدخول مباشرة من نفس الصفحة
            if login_form_found:
                logging.info("Login form found! Attempting to login from activation page...")
                try:
                    # تنفيذ خطوات ما قبل تسجيل الدخول
                    self.pre_login_steps(page)
                    
                    # تسجيل الدخول مباشرة من نفس الصفحة
                    self.login(page, email, password)
                    logging.info("✅ Successfully logged in from activation page!")
                except Exception as login_error:
                    logging.warning(f"Login from activation page failed: {login_error}")
                    logging.info("Continuing anyway - account should be activated")
            
            # تحديث حالة الحساب في الملف
            from utils.account_manager import update_account
            update_account(email, {
                'activated': True,
                'activated_at': datetime.now().isoformat()
            })
            
            logging.info(f"✅ Account {email} activated successfully!")
            return True
            
        except Exception as e:
            logging.error(f"❌ Error during registration: {e}")
            import traceback
            logging.debug(traceback.format_exc())
            return False
    
