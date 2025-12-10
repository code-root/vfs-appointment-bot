import argparse
import json
import logging
import random
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple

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
    "--disable-web-security",
    "--disable-setuid-sandbox",
    "--disable-features=IsolateOrigins,site-per-process",
    "--disable-site-isolation-trials",
    "--disable-infobars",
    "--start-maximized",
    "--no-sandbox",
]

BASE_EXTRA_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Encoding": "gzip, deflate, br, zstd",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Upgrade-Insecure-Requests": "1",
    "Connection": "keep-alive",
}


class LoginError(Exception):
    """Exception raised when login fails."""


class VfsBot(ABC):
    """
    Abstract base class for VfsBot

    Provides common functionalities like login, pre-login steps, appointment checking, and notification.
    Subclasses are responsible for implementing country-specific login and appointment checking logic.
    """

    def __init__(self):
        """
        Initializes a VfsBot instance for a specific country.

        """
        self.source_country_code = None
        self.destination_country_code = None
        self.appointment_param_keys: List[str] = []

    def run(self, args: argparse.Namespace = None) -> bool:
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

        email_id = get_config_value("vfs-credential", "email")
        password = get_config_value("vfs-credential", "password")
        if not email_id or not password:
            logging.error("Missing VFS credentials in configuration")
            return False

        appointment_params = self.get_appointment_params(args)
        profile = None if use_gpm_profile else self._select_browser_profile(browser_section)
        appointment_found = False

        with sync_playwright() as playwright_runner:
            browser = None
            gpm_client: Optional[GpmClient] = None
            started_profile_id: Optional[str] = None
            try:
                if use_gpm_profile:
                    # استخدام GPM فقط - دالة موحدة مبسطة
                    (
                        browser,
                        context,
                        gpm_client,
                        started_profile_id,
                    ) = self._connect_to_gpm(playwright_runner, gpm_section)
                else:
                    browser = self._launch_browser(
                        playwright_runner, browser_type, headless, browser_section
                    )
                    context = self._create_context(browser, profile)
                # إذا كان use_gpm_profile مفعّل، افتح رابط التسجيل بعد إنشاء البروفايل
                if use_gpm_profile:
                    try:
                        # فتح رابط التسجيل في نافذة جديدة
                        logging.info("Opening registration page after profile creation...")
                        self.open_registration_after_profile_creation(
                            context,
                            register_url="https://visa.vfsglobal.com/are/en/prt/register"
                        )
                        # فتح نوافذ أخرى للتسجيل والتفعيل التلقائي
                        logging.info("Starting automatic registration and activation...")
                        self.open_registration_and_activate(
                            context,
                            register_url="https://visa.vfsglobal.com/are/en/prt/register",
                            num_windows=4
                        )
                    except Exception as e:
                        logging.warning(f"Registration process encountered an error: {e}")
                        import traceback
                        logging.debug(traceback.format_exc())
                
                page = context.new_page()
                # تطبيق stealth حتى عند استخدام GPM لضمان عدم الكشف
                try:
                    stealth_sync(page)
                except Exception as e:
                    logging.debug(f"Stealth sync failed (may not be critical): {e}")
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

                logging.info(f"Checking appointments for {appointment_params}")

                try:
                    dates = self.check_for_appontment(page, appointment_params)
                    if dates:
                        logging.info(
                            f"\033[1;32mFound appointments on: {', '.join(dates)} \033[0m"
                        )
                        self.notify_appointment(appointment_params, dates)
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
                        
                        # إذا كان gpm_client موجوداً، أغلق الاتصال
                        if gpm_client:
                            # gpm_client هو GpmClient وليس GpmSeleniumClient بعد الدمج
                            pass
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
        proxy_server = browser_section.get("proxy")
        if proxy_server:
            launch_args["proxy"] = {"server": proxy_server}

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
            extra_http_headers=self._build_extra_http_headers(profile),
        )
        context.set_default_navigation_timeout(70000)
        context.set_default_timeout(45000)
        self._apply_stealth_scripts(context, profile)
        return context
    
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
            # تحديد User-Agent و Headers حسب نوع المتصفح
            if browser_type == "firefox":
                user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:131.0) Gecko/20100101 Firefox/131.0"
                accept_header = "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"
            else:
                user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
                accept_header = "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8"
            
            # إنشاء context جديد مع إعدادات محسّنة لتجنب الكشف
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
                extra_http_headers={
                    "Accept": accept_header,
                    "Accept-Language": "en-US,en;q=0.9",
                    "Accept-Encoding": "gzip, deflate, br, zstd",
                    "Cache-Control": "no-cache",
                    "Pragma": "no-cache",
                    "Sec-Fetch-Dest": "document",
                    "Sec-Fetch-Mode": "navigate",
                    "Sec-Fetch-Site": "none",
                    "Sec-Fetch-User": "?1",
                    "Upgrade-Insecure-Requests": "1",
                    "Connection": "keep-alive",
                }
            )
            logging.info(f"Created new browser context with enhanced stealth settings for {browser_type}")
        
        context.set_default_navigation_timeout(70000)
        context.set_default_timeout(45000)
        
        # تطبيق إعدادات Stealth محسّنة على context
        self._apply_enhanced_stealth_to_context(context)
        
        return context

    def _build_extra_http_headers(self, profile: Dict[str, Any]) -> Dict[str, str]:
        headers = BASE_EXTRA_HEADERS.copy()
        languages = profile["languages"]
        if languages:
            trailing = [f"{lang};q=0.9" for lang in languages[1:]]
            headers["Accept-Language"] = ",".join([languages[0], *trailing])
        return headers

    def _apply_stealth_scripts(self, context, profile: Dict[str, Any]) -> None:
        languages = json.dumps(profile["languages"])
        platform = json.dumps(profile["platform"])
        hardware = profile["hardware_concurrency"]
        device_memory = profile["device_memory"]

        context.add_init_script(
            f"""
            (() => {{
                const navigatorProto = navigator.__proto__;
                Object.defineProperty(navigatorProto, 'webdriver', {{ get: () => undefined }});
                Object.defineProperty(navigatorProto, 'languages', {{ get: () => {languages} }});
                Object.defineProperty(navigatorProto, 'platform', {{ get: () => {platform} }});
                Object.defineProperty(navigatorProto, 'hardwareConcurrency', {{ get: () => {hardware} }});
                Object.defineProperty(navigatorProto, 'deviceMemory', {{ get: () => {device_memory} }});
                Object.defineProperty(navigatorProto, 'maxTouchPoints', {{ get: () => 0 }});

                const plugins = [{{
                    name: 'Chrome PDF Viewer',
                    filename: 'internal-pdf-viewer',
                    description: 'Portable Document Format'
                }}];
                Object.defineProperty(navigatorProto, 'plugins', {{ get: () => plugins }});

                window.chrome = window.chrome || {{ runtime: {{}} }};

                if (navigator.permissions && navigator.permissions.query) {{
                    const originalQuery = navigator.permissions.query.bind(navigator.permissions);
                    navigator.permissions.query = parameters => (
                        parameters && parameters.name === 'notifications'
                            ? Promise.resolve({{ state: Notification.permission }})
                            : originalQuery(parameters)
                    );
                }}
            }})();
            """
        )
    
    def _apply_enhanced_stealth_to_context(self, context) -> None:
        """تطبيق إعدادات Stealth محسّنة على context عند استخدام GPM"""
        context.add_init_script(
            """
            (() => {
                // إخفاء webdriver property
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => undefined
                });
                delete navigator.__proto__.webdriver;
                
                // إضافة Chrome runtime object
                window.chrome = window.chrome || { runtime: {} };
                
                // إخفاء automation indicators من window و document و navigator
                const automationProps = [
                    '$cdc_asdjflasutopfhvcZLmcfl_',
                    '$chrome_asyncScriptInfo',
                    '__webdriver_evaluate',
                    '__webdriver_script_function',
                    '__webdriver_script_fn',
                    '__selenium_unwrapped',
                    '__selenium_evaluate',
                    '__selenium_evaluateAndWait',
                    '__selenium_callFunction',
                    '__fxdriver_unwrapped',
                    '__fxdriver_evaluate',
                    '__driver_unwrapped',
                    '__driver_evaluate',
                    '__webdriver_unwrapped'
                ];
                
                automationProps.forEach(prop => {
                    try {
                        if (window[prop]) delete window[prop];
                        if (document[prop]) delete document[prop];
                        if (navigator[prop]) delete navigator[prop];
                        Object.defineProperty(window, prop, {
                            get: () => undefined,
                            configurable: true
                        });
                        Object.defineProperty(document, prop, {
                            get: () => undefined,
                            configurable: true
                        });
                        Object.defineProperty(navigator, prop, {
                            get: () => undefined,
                            configurable: true
                        });
                    } catch(e) {}
                });
                
                // إخفاء CDP indicators
                if (window.outerHeight === 0 && window.outerWidth === 0) {
                    Object.defineProperty(window, 'outerHeight', { get: () => 1080 });
                    Object.defineProperty(window, 'outerWidth', { get: () => 1920 });
                }
                
                // إخفاء Playwright indicators
                Object.defineProperty(navigator, 'plugins', {
                    get: () => [{
                        name: 'Chrome PDF Viewer',
                        filename: 'internal-pdf-viewer',
                        description: 'Portable Document Format'
                    }]
                });
            })();
            """
        )
    
    def _apply_enhanced_stealth_to_page(self, page: playwright.sync_api.Page) -> None:
        """تطبيق إعدادات Stealth محسّنة على صفحة محددة"""
        try:
            # إضافة scripts إضافية لتجنب الكشف
            page.add_init_script(
                """
                (() => {
                    // إخفاء Playwright indicators
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => false
                    });
                    
                    // إخفاء automation من window
                    Object.defineProperty(window, 'navigator', {
                        value: new Proxy(navigator, {
                            has: (target, key) => (key === 'webdriver' ? false : key in target),
                            get: (target, key) => (key === 'webdriver' ? undefined : target[key])
                        })
                    });
                    
                    // إخفاء Chrome automation
                    if (window.chrome) {
                        window.chrome.runtime = {};
                    }
                    
                    // إخفاء Permissions API automation
                    const originalQuery = window.navigator.permissions.query;
                    window.navigator.permissions.query = (parameters) => (
                        parameters.name === 'notifications' ?
                            Promise.resolve({ state: Notification.permission }) :
                            originalQuery(parameters)
                    );
                    
                    // إخفاء AutomationControlled
                    Object.defineProperty(navigator, 'plugins', {
                        get: () => [1, 2, 3, 4, 5]
                    });
                    
                    // إخفاء Automation من document
                    Object.defineProperty(document, '$cdc_asdjflasutopfhvcZLmcfl_', {
                        get: () => undefined,
                        configurable: true
                    });
                    
                    // إخفاء Automation من window
                    delete window.cdc_adoQpoasnfa76pfcZLmcfl_Array;
                    delete window.cdc_adoQpoasnfa76pfcZLmcfl_Promise;
                    delete window.cdc_adoQpoasnfa76pfcZLmcfl_Symbol;
                })();
                """
            )
        except Exception as e:
            logging.debug(f"Error applying enhanced stealth to page: {e}")

    def _navigate_to_portal(self, page: playwright.sync_api.Page, vfs_url: str) -> None:
        logging.info("Loading VFS Global portal...")
        page.goto(vfs_url, wait_until="domcontentloaded", timeout=70000)

        logging.info("Waiting for security checks to finish...")
        try:
            page.wait_for_selector("#loader", state="hidden", timeout=30000)
        except Exception:
            logging.debug("Loader element not found or still visible after timeout.")

        try:
            page.wait_for_selector("app-root", timeout=30000)
            page.wait_for_load_state("networkidle", timeout=45000)
        except Exception as exc:
            logging.debug(f"Angular shell did not fully stabilize: {exc}")

        human_pause = random.randint(1200, 2200)
        page.wait_for_timeout(human_pause)

    def _connect_to_gpm(
        self, playwright_runner, gpm_section: Dict[str, str]
    ) -> Tuple[
        playwright.sync_api.Browser,
        playwright.sync_api.BrowserContext,
        Optional[GpmClient],
        Optional[str],
    ]:
        """الاتصال بـ GPM عبر API مباشرة - دالة موحدة مبسطة"""
        import requests
        import time
        
        # إعداد عنوان GPM
        ws_endpoint = gpm_section.get("ws_endpoint")
        gpm_api_url = gpm_section.get("api_url", "http://127.0.0.1:14517")
        if not gpm_api_url.startswith(("http://", "https://")):
            gpm_api_url = f"http://{gpm_api_url}"
        gpm_api_url = gpm_api_url.rstrip("/")
        
        # إذا كان ws_endpoint موجوداً، استخدمه مباشرة
        if ws_endpoint:
            ws_endpoint = self._normalize_cdp_endpoint(ws_endpoint)
            browser_type = "firefox" if gpm_section.get("browser_core", "").lower() == "firefox" else "chromium"
            browser, context = self._connect_cdp_with_retry(playwright_runner, ws_endpoint, browser_type)
            return browser, context, None, None
        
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
        
        # التأكد من وجود البروفايل وإنشائه إذا لم يكن موجوداً
        profile_id = self._ensure_gpm_profile_exists(gpm_api_url, gpm_section)
        
        # بدء البروفايل مع معالجة أخطاء البروكسي
        max_retries = 2
        retry_without_proxy = False
        
        for retry_attempt in range(max_retries):
            try:
                # بدء البروفايل عبر API
                logging.info(f"Starting profile {profile_id} via GPM API...")
                response = requests.get(
                    f"{gpm_api_url}/api/v3/profiles/start/{profile_id}",
                    timeout=60,
                )
                
                if response.status_code != 200:
                    error_text = response.text[:200] if response.text else "No error message"
                    raise GpmClientError(f"Failed to start profile: HTTP {response.status_code} - {error_text}")
                
                data = response.json()
                
                # التحقق من رسالة الخطأ من GPM
                if isinstance(data, dict) and not data.get("success", False):
                    error_message = data.get("message", "")
                    if "update browser" in error_message.lower() or "update" in error_message.lower():
                        raise GpmClientError(
                            f"GPM requires browser update: {error_message}\n"
                            f"Please update GPM browser:\n"
                            f"1. Open GPM application\n"
                            f"2. Go to Settings > Browser Management\n"
                            f"3. Update the browser version\n"
                            f"4. Or change browser_version in config/gpm.ini to an available version"
                        )
                    
                    # معالجة أخطاء البروكسي
                    if error_message and ("proxy" in error_message.lower() or "can not connect" in error_message.lower()) and not retry_without_proxy:
                        logging.warning(f"⚠️ Proxy error detected: {error_message}")
                        logging.info("Attempting to update profile without proxy and retry...")
                        if self._update_profile_proxy(gpm_api_url, profile_id, ""):
                            retry_without_proxy = True
                            time.sleep(2)
                            continue
                    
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
                wait_time = 15 if browser_type == "firefox" else 8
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
                max_cdp_retries = 12 if browser_type == "firefox" else 6
                retry_delay = 4 if browser_type == "firefox" else 2
                browser, context = self._connect_cdp_with_retry(
                    playwright_runner, ws_endpoint, browser_type, max_cdp_retries, retry_delay
                )
                
                logging.info(f"✅ Successfully connected to GPM profile {profile_id} via {browser_type.capitalize()}")
                return browser, context, None, profile_id
                
            except GpmClientError as e:
                if ("proxy" in str(e).lower() or "can not connect" in str(e).lower()) and not retry_without_proxy:
                    logging.warning(f"⚠️ Proxy error detected: {e}")
                    logging.info("Attempting to update profile without proxy and retry...")
                    if self._update_profile_proxy(gpm_api_url, profile_id, ""):
                        retry_without_proxy = True
                        time.sleep(2)
                        continue
                if retry_attempt == max_retries - 1:
                    raise
                continue
        
        raise GpmClientError("Failed to connect to GPM after all retries")

    
    def _get_available_firefox_versions(self, gpm_url: str, error_message: str = "") -> List[str]:
        """
        الحصول على قائمة إصدارات Firefox المتاحة في GPM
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
                            # البحث عن إصدارات Firefox
                            for browser in browsers:
                                if isinstance(browser, dict):
                                    browser_core = str(browser.get("browser_core", "")).lower()
                                    browser_name = str(browser.get("browser_name", "")).lower()
                                    version = browser.get("version") or browser.get("browser_version") or browser.get("browserVersion")
                                    
                                    if ("firefox" in browser_core or "firefox" in browser_name) and version:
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
                                logging.debug(f"Found {len(versions)} Firefox versions via {endpoint}: {versions[:5]}")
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
                                if browser_version and "firefox" in browser_core:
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
                            logging.debug(f"Found {len(versions)} Firefox versions from profiles: {versions[:5]}")
                            return versions
            except Exception as e:
                logging.debug(f"Failed to get versions from profiles: {e}")
            
        except Exception as e:
            logging.debug(f"Failed to get available Firefox versions: {e}")
        
        # إذا لم نجد أي إصدارات، حاول استخدام الإصدار من رسالة الخطأ أو إرجاع قائمة فارغة
        if versions:
            try:
                versions.sort(key=lambda x: float(x.split('.')[0]) if x.split('.')[0].isdigit() else 0, reverse=True)
            except Exception:
                pass
            return versions
        
        # كحل أخير، إذا كان هناك إصدار في رسالة الخطأ، استخدمه
        if error_message:
            logging.warning("Could not retrieve available Firefox versions from GPM API. Using version from error message if available.")
        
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
        # Firefox يستخدم منافذ مختلفة، جرب نطاق أوسع
        if browser_type == "firefox":
            possible_ports = [6000, 6001, 6002, 6003, 6004, 6005, 9222, 9223, 9224, 9225]
        else:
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
                if browser_type == "firefox":
                    error_msg += (
                        "\nNote: Firefox CDP connection may require:\n"
                        "1. Ensure GPM Firefox profile has CDP enabled\n"
                        "2. Check that Firefox version supports CDP\n"
                        "3. Verify remote_debugging_address is correct\n"
                        "4. Try restarting GPM or updating Firefox version\n"
                        f"5. Check if Firefox is running on one of these ports: {', '.join(map(str, possible_ports))}"
                    )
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
    
    def _ensure_gpm_profile_exists(self, gpm_url: str, gpm_section: Dict[str, str]) -> str:
        """
        الحصول على بروفايل GPM من مجموعة VFS_Bot أو إنشاء جديد إذا لم يوجد
        
        Returns:
            معرف البروفايل
        """
        from utils.profile_manager import (
            get_unused_profile_from_group,
            mark_profile_as_used,
            get_used_profiles_count,
            get_profiles_from_group
        )
        import requests
        import time
        
        # محاولة استخدام group_id مباشرة إذا كان موجوداً
        group_id = gpm_section.get("group_id")
        group_name = gpm_section.get("group_name", "VFS_Bot")
        
        # استخدام group_id إذا كان موجوداً، وإلا استخدم group_name
        group_identifier = str(group_id) if group_id else group_name
        
        # محاولة الحصول على بروفايل غير مستخدم من المجموعة
        logging.info(f"🔍 Looking for unused profile in group '{group_identifier}'...")
        unused_profile = get_unused_profile_from_group(gpm_url, group_identifier)
        
        if unused_profile:
            # التحقق من أن البروفايل موجود وصالح
            if self._verify_gpm_profile(gpm_url, unused_profile):
                logging.info(f"✅ Found and verified unused profile: {unused_profile}")
                mark_profile_as_used(unused_profile)
                used_count = get_used_profiles_count()
                total_profiles = len(get_profiles_from_group(gpm_url, group_identifier))
                remaining = total_profiles - used_count
                logging.info(f"📊 Profile usage: {used_count}/{total_profiles} used | {remaining} remaining")
                
                # حفظ معرف البروفايل في الإعدادات
                from utils.config_writer import save_config_value
                save_config_value("config/gpm.ini", "gpm", "profile_id", unused_profile)
                
                return unused_profile
            else:
                logging.warning(f"⚠️ Profile {unused_profile} not found in GPM, marking as used and trying next...")
                mark_profile_as_used(unused_profile)
                # محاولة الحصول على بروفايل آخر
                unused_profile = get_unused_profile_from_group(gpm_url, group_identifier)
                if unused_profile and self._verify_gpm_profile(gpm_url, unused_profile):
                    logging.info(f"✅ Found alternative unused profile: {unused_profile}")
                    mark_profile_as_used(unused_profile)
                    from utils.config_writer import save_config_value
                    save_config_value("config/gpm.ini", "gpm", "profile_id", unused_profile)
                    return unused_profile
        
        # إذا لم يوجد بروفايلات غير مستخدمة
        total_profiles = len(get_profiles_from_group(gpm_url, group_identifier))
        if total_profiles > 0:
            # إذا كانت هناك بروفايلات موجودة لكن جميعها مستخدمة، أعد استخدامها من البداية
            logging.warning(f"⚠️ All {total_profiles} profiles in group '{group_identifier}' are marked as used.")
            logging.info("🔄 Resetting used profiles list to reuse existing profiles...")
            from utils.profile_manager import reset_used_profiles
            reset_used_profiles()
            
            # محاولة الحصول على بروفايل مرة أخرى بعد إعادة التعيين
            unused_profile = get_unused_profile_from_group(gpm_url, group_identifier)
            if unused_profile and self._verify_gpm_profile(gpm_url, unused_profile):
                logging.info(f"✅ Found unused profile after reset: {unused_profile}")
                mark_profile_as_used(unused_profile)
                used_count = get_used_profiles_count()
                logging.info(f"📊 Profile usage: {used_count}/{total_profiles} profiles used")
                
                # حفظ معرف البروفايل في الإعدادات
                from utils.config_writer import save_config_value
                save_config_value("config/gpm.ini", "gpm", "profile_id", unused_profile)
                
                return unused_profile
        
        # إذا لم يوجد بروفايلات على الإطلاق، إنشاء بروفايل جديد
        logging.info(f"No unused profiles found in group '{group_identifier}'. Creating new profile...")
        new_profile_id = self._create_and_save_gpm_profile(gpm_url, gpm_section)
        if not new_profile_id:
            raise GpmClientError("Failed to create new Firefox profile in GPM")
        
        # تحديد البروفايل الجديد كمستخدم
        mark_profile_as_used(new_profile_id)
        
        # التحقق من إنشاء البروفايل بنجاح
        max_verification_attempts = 5
        for attempt in range(1, max_verification_attempts + 1):
            if self._verify_gpm_profile(gpm_url, new_profile_id):
                logging.info(f"Firefox profile verified successfully: {new_profile_id}")
                break
            if attempt < max_verification_attempts:
                logging.warning(f"Profile verification attempt {attempt}/{max_verification_attempts} failed. Retrying...")
                time.sleep(2)
            else:
                logging.warning(f"Profile {new_profile_id} could not be verified, but continuing anyway...")
        
        return new_profile_id
    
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
        logging.info(f"Creating new Firefox profile with name: {profile_name}")
        
        # إجبار استخدام Firefox دائماً
        browser_core = "firefox"
        browser_name = "Firefox"
        
        # الحصول على الإصدارات المتاحة من GPM واختيار واحد عشوائياً
        import random
        available_versions = self._get_available_firefox_versions(gpm_url)
        firefox_version = None
        
        if available_versions:
            # اختيار إصدار عشوائي من المتاح
            firefox_version = random.choice(available_versions)
            logging.info(f"Selected random Firefox version from available versions: {firefox_version}")
            logging.info(f"Available versions: {', '.join(available_versions[:10])}")
        else:
            # إذا لم نتمكن من الحصول على الإصدارات، استخدم الإصدار العشوائي من GPM
            logging.info("Could not get available versions, using GPM random version selection")
        
        # الحصول على بروكسي للبروفايل
        raw_proxy = self._get_proxy_for_profile(gpm_section)
        
        # إعداد payload للبروفايل - استخدام الإصدار العشوائي
        payload = {
            "profile_name": profile_name,
            "group_name": gpm_section.get("group_name", "VFS_Bot"),
            # "browser_name":"Firefox",
            # "browser_version": "137.0",
            # "browser_core":"firefox",
            # "is_random_browser_version": True,
            "raw_proxy": raw_proxy,
            # "startup_urls": gpm_section.get("startup_urls", ""),
            # "is_masked_font": str(gpm_section.get("is_masked_font", "true")).lower() == "true",
            # "is_noise_canvas": str(gpm_section.get("is_noise_canvas", "true")).lower() == "true",
            # "is_noise_webgl": str(gpm_section.get("is_noise_webgl", "false")).lower() == "true",
            # "is_noise_client_rect": str(gpm_section.get("is_noise_client_rect", "false")).lower() == "true",
            # "is_noise_audio_context": str(gpm_section.get("is_noise_audio_context", "true")).lower() == "true",
            # "is_random_screen": str(gpm_section.get("is_random_screen", "false")).lower() == "true",
            # "is_masked_webgl_data": str(gpm_section.get("is_masked_webgl_data", "true")).lower() == "true",
            # "is_masked_media_device": str(gpm_section.get("is_masked_media_device", "true")).lower() == "true",
            # "is_random_os": str(gpm_section.get("is_random_os", "true")).lower() == "true",
            # "os": gpm_section.get("os", "Windows 11"),
            # "webrtc_mode": int(gpm_section.get("webrtc_mode", "2")),
        }
        
        # إذا كان هناك إصدار محدد من القائمة المتاحة، أضفه (لكن GPM سيختار عشوائياً)
        if firefox_version:
            payload["user_agent"] = gpm_section.get("user_agent", f"Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:{firefox_version.split('.')[0]}.0) Gecko/20100101 Firefox/{firefox_version.split('.')[0]}.0")
            logging.info(f"Creating Firefox profile with random version: {firefox_version}")
        else:
            # استخدام user agent عام لـ Firefox
            payload["user_agent"] = gpm_section.get("user_agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:131.0) Gecko/20100101 Firefox/131.0")
            logging.info("Creating Firefox profile with GPM random version selection")
        
        # محاولة إنشاء البروفايل عبر API مع معالجة أخطاء البروكسي
        logging.info(f"Attempting to create Firefox profile with random version selection...")
        max_create_retries = 2  # محاولة واحدة عادية + محاولة بدون بروكسي
        retry_without_proxy = False
        
        for create_attempt in range(max_create_retries):
            try:
                # إذا كانت محاولة إعادة بدون بروكسي، أزل البروكسي من payload
                if retry_without_proxy:
                    payload["raw_proxy"] = ""
                    logging.info("Retrying profile creation without proxy...")
                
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
                                version_info = f"random version {firefox_version}" if firefox_version else "random version (selected by GPM)"
                                proxy_info = "without proxy" if retry_without_proxy else f"with proxy: {raw_proxy[:30]}..." if raw_proxy else "without proxy"
                                logging.info(f"✅ Successfully created and saved Firefox profile '{profile_name}' (ID: {profile_id}) with {version_info} {proxy_info}")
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
                        # إذا كان الخطأ متعلق بالبروكسي ولم نحاول بعد بدون بروكسي
                        if ("proxy" in error_msg.lower() or "can not connect" in error_msg.lower()) and raw_proxy and not retry_without_proxy:
                            logging.warning(f"⚠️ Proxy error detected: {error_msg}")
                            retry_without_proxy = True
                            continue
                        else:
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
                    
                    # إذا كان الخطأ متعلق بالبروكسي ولم نحاول بعد بدون بروكسي
                    if ("proxy" in error_msg.lower() or "can not connect" in error_msg.lower()) and raw_proxy and not retry_without_proxy:
                        logging.warning(f"⚠️ Proxy error detected (HTTP {response.status_code}): {error_msg}")
                        retry_without_proxy = True
                        continue
                    else:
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
        
        logging.error("❌ Failed to create Firefox profile using all available methods")
        logging.error("Please check:")
        logging.error("1. GPM is running and accessible")
        logging.error("2. Firefox browser is installed/available in GPM")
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

    def notify_appointment(self, appointment_params: Dict[str, str], dates: List[str]):
        """
        Sends appointment dates notification to the user.

        This method is responsible for notifying the appointment dates to the user configured channels

        Args:
            dates (List[str]): A list of appointment dates.
            appointment_params (Dict[str, str]): A dictionary containing appointment search criteria.
        """
        # التحقق من حالة "APPOINTMENTS_AVAILABLE" (مواعيد متاحة لكن بدون تواريخ محددة)
        if "APPOINTMENTS_AVAILABLE" in dates:
            message = f"✅ مواعيد متاحة! تم تغيير رسالة 'لا توجد مواعيد' - Appointments available for {', '.join(appointment_params.values())}! The 'no slots available' message has changed."
        else:
            message = f"Found appointment(s) for {', '.join(appointment_params.values())} on {', '.join(dates)}"
        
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
            except Exception:
                logging.error(f"Failed to send {channel} notification")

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
        الحصول على بروكسي للبروفايل مع التحقق من صحته
        
        Returns:
            سلسلة البروكسي بصيغة GPM أو سلسلة فارغة إذا لم يكن متاحاً
        """
        from utils.proxy_manager import get_random_proxy, format_proxy_for_gpm, validate_proxy_format
        
        # إذا كان هناك بروكسي محدد في الإعدادات، استخدمه بعد التحقق من صحته
        raw_proxy = gpm_section.get("raw_proxy", "").strip()
        if raw_proxy:
            if validate_proxy_format(raw_proxy):
                return raw_proxy
            else:
                logging.warning(f"⚠️ Invalid proxy format in config: {raw_proxy[:50]}... Skipping proxy.")
                return ""
        
        # محاولة الحصول على بروكسي عشوائي من الملف
        proxy = get_random_proxy("proxies.txt")
        if proxy:
            formatted_proxy = format_proxy_for_gpm(proxy)
            if validate_proxy_format(formatted_proxy):
                return formatted_proxy
            else:
                logging.warning(f"⚠️ Invalid proxy format from file: {proxy[:50]}... Skipping proxy.")
        
        return ""
    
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
            
            # محاولة استخدام حساب محفوظ غير مستخدم
            unused_account = get_unused_account()
            if unused_account:
                email = unused_account.get('email')
                password = unused_account.get('password')
                phone_number = unused_account.get('phone_number')
                dial_code = unused_account.get('dial_code', '+20')
                logging.info(f"Using saved account: {email}")
            else:
                # إنشاء بيانات عشوائية جديدة
                random_name = ''.join(random.choices(string.ascii_lowercase, k=8))
                email = f"{random_name}{email_domain}"
                
                # إنشاء كلمة مرور قوية: حروف كبيرة وصغيرة ورموز
                uppercase = string.ascii_uppercase
                lowercase = string.ascii_lowercase
                digits = string.digits
                symbols = "!@#$%^&*"
                
                # التأكد من وجود حرف كبير وصغير ورقم ورمز
                password = (
                    random.choice(uppercase) +
                    random.choice(lowercase) +
                    random.choice(digits) +
                    random.choice(symbols) +
                    ''.join(random.choices(uppercase + lowercase + digits + symbols, k=8))
                )
                # خلط كلمة المرور عشوائياً
                password_list = list(password)
                random.shuffle(password_list)
                password = ''.join(password_list)
                
                # رقم هاتف مصري (10 أرقام تبدأ بـ 1)
                phone_number = '1' + ''.join(random.choices(string.digits, k=9))
                dial_code = '+20'
                
                # حفظ البيانات
                account_data = {
                    'email': email,
                    'password': password,
                    'phone_number': phone_number,
                    'dial_code': dial_code,
                    'activated': False
                }
                save_account(account_data)
                logging.info(f"Created new account and saved: {email}")
            
            logging.info(f"Navigating to registration page: {register_url}")
            
            # تطبيق stealth محسّن على الصفحة قبل التنقل
            self._apply_enhanced_stealth_to_page(page)
            
            # إضافة headers محسّنة لتجنب Cloudflare
            page.set_extra_http_headers({
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                "Accept-Language": "en-US,en;q=0.9",
                "Accept-Encoding": "gzip, deflate, br, zstd",
                "Cache-Control": "max-age=0",
                "Sec-Fetch-Dest": "document",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Site": "same-origin",
                "Sec-Fetch-User": "?1",
                "Upgrade-Insecure-Requests": "1",
                "Connection": "keep-alive",
            })
            
            # محاولة الوصول إلى الصفحة الرئيسية أولاً
            try:
                logging.info("Visiting main page first to establish session...")
                page.goto(
                    "https://visa.vfsglobal.com/are/en/prt",
                    wait_until="domcontentloaded",
                    timeout=60000,
                )
                page.wait_for_timeout(int(random.uniform(2, 4) * 1000))
            except Exception as e:
                logging.debug(f"Could not visit main page first: {e}")
            
            # استخدام إعدادات محسّنة للتنقل
            page.goto(
                register_url,
                wait_until="domcontentloaded",
                timeout=90000,
                referer="https://visa.vfsglobal.com/are/en/prt",
            )
            
            # محاكاة سلوك بشري - تحريك الماوس
            try:
                page.mouse.move(random.randint(100, 500), random.randint(100, 500))
                page.wait_for_timeout(int(random.uniform(0.3, 0.8) * 1000))
            except Exception:
                pass
            
            # التحقق من وجود Cloudflare challenge
            try:
                cloudflare_selectors = [
                    'text=Checking your browser',
                    'text=Just a moment',
                    '#challenge-form',
                    '.cf-browser-verification'
                ]
                for selector in cloudflare_selectors:
                    try:
                        element = page.locator(selector).first
                        if element.is_visible(timeout=5000):
                            logging.info("Cloudflare challenge detected, waiting...")
                            page.wait_for_selector(selector, state="hidden", timeout=30000)
                            page.wait_for_timeout(2000)
                    except Exception:
                        continue
            except Exception:
                pass
            
            # التحقق من وجود خطأ 403
            try:
                page_content = page.content()
                if '"code":"403201"' in page_content or '"code": "403201"' in page_content:
                    logging.warning("⚠️ 403201 error detected, trying alternative approach...")
                    # محاولة إعادة تحميل الصفحة
                    page.wait_for_timeout(int(random.uniform(3, 6) * 1000))
                    page.reload(wait_until="domcontentloaded", timeout=60000)
                    page.wait_for_timeout(int(random.uniform(2, 4) * 1000))
            except Exception:
                pass
            
            # انتظار تحميل الصفحة بالكامل
            logging.info("Waiting for page to fully load...")
            try:
                page.wait_for_load_state("networkidle", timeout=45000)
            except Exception:
                logging.debug("Networkidle timeout, continuing anyway...")
            
            page.wait_for_timeout(int(random.uniform(3, 6) * 1000))  # انتظار إضافي لتحميل العناصر الديناميكية
            
            # ملء بيانات التسجيل
            logging.info(f"Filling registration form with email: {email}")
            
            # Email - محاولة عدة selectors
            email_input = None
            email_selectors = [
                'input[id="inputEmail"]',
                'input[formcontrolname="email"]',
                'input[type="email"]',
                'input[name="email"]'
            ]
            for selector in email_selectors:
                try:
                    email_input = page.locator(selector).first
                    if email_input.is_visible(timeout=5000):
                        break
                except Exception:
                    continue
            
            if not email_input or not email_input.is_visible():
                logging.error("Email input field not found")
                return False
            
            email_input.fill(email)
            page.wait_for_timeout(1000)
            
            # Password
            password_input = page.locator('input[formcontrolname="password"]').first
            password_input.wait_for(state="visible", timeout=15000)
            password_input.fill(password)
            page.wait_for_timeout(1000)
            
            # Confirm Password
            confirm_password_input = page.locator('input[formcontrolname="confirmPassword"]').first
            confirm_password_input.wait_for(state="visible", timeout=15000)
            confirm_password_input.fill(password)
            page.wait_for_timeout(1000)
            
            # Dial Code (اختيار +20 لمصر)
            try:
                dial_code_select = page.locator('mat-select[formcontrolname="dialcode"]').first
                if dial_code_select.is_visible(timeout=5000):
                    dial_code_select.click()
                    page.wait_for_timeout(2000)
                    # اختيار +20 لمصر
                    dial_code_option = page.locator('mat-option').filter(has_text='+20').first
                    if dial_code_option.is_visible(timeout=5000):
                        dial_code_option.click()
                        page.wait_for_timeout(1000)
            except Exception as e:
                logging.debug(f"Could not select dial code: {e}")
            
            # Mobile Number
            mobile_input = page.locator('input[formcontrolname="contact"]').first
            mobile_input.wait_for(state="visible", timeout=15000)
            mobile_input.fill(phone_number)
            page.wait_for_timeout(1000)
            
            # الموافقة على الشروط
            page.wait_for_timeout(2000)
            
            # Privacy Notice checkbox
            try:
                privacy_checkbox = page.locator('mat-checkbox[formcontrolname="processPerDataAgreed"]').first
                if privacy_checkbox.is_visible(timeout=5000):
                    if not privacy_checkbox.is_checked():
                        privacy_checkbox.click()
                        page.wait_for_timeout(1000)
            except Exception as e:
                logging.debug(f"Could not check privacy checkbox: {e}")
            
            # Data Transfer checkbox
            try:
                data_transfer_checkbox = page.locator('mat-checkbox[formcontrolname="intTransPerDataAgreed"]').first
                if data_transfer_checkbox.is_visible(timeout=5000):
                    if not data_transfer_checkbox.is_checked():
                        data_transfer_checkbox.click()
                        page.wait_for_timeout(1000)
            except Exception as e:
                logging.debug(f"Could not check data transfer checkbox: {e}")
            
            # Terms & Conditions checkbox
            try:
                terms_checkbox = page.locator('mat-checkbox[formcontrolname="termAndConditionAgreed"]').first
                if terms_checkbox.is_visible(timeout=5000):
                    if not terms_checkbox.is_checked():
                        terms_checkbox.click()
                        page.wait_for_timeout(1000)
            except Exception as e:
                logging.debug(f"Could not check terms checkbox: {e}")
            
            # انتظار حل Cloudflare Turnstile (إن وجد)
            logging.info("Waiting for CAPTCHA/Turnstile to be solved...")
            page.wait_for_timeout(8000)
            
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
                logging.warning("Register button remained disabled, clicking anyway...")
                register_button.click()
            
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
            
            # قراءة رابط التفعيل من الإيميل
            logging.info("Reading activation email...")
            activation_link = get_activation_link_from_email(
                sender="donotreply@vfsglobal.com",
                subject_keyword="Welcome",
                timeout=300
            )
            
            if not activation_link:
                logging.error("Failed to get activation link from email")
                return False
            
            # فتح رابط التفعيل
            logging.info(f"Opening activation link: {activation_link[:100]}...")
            page.goto(activation_link, wait_until="domcontentloaded", timeout=90000)
            try:
                page.wait_for_load_state("networkidle", timeout=45000)
            except Exception:
                logging.debug("Networkidle timeout during activation, continuing...")
            
            page.wait_for_timeout(5000)
            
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
    
    def open_registration_and_activate(
        self,
        context: playwright.sync_api.BrowserContext,
        register_url: str = "https://visa.vfsglobal.com/are/en/prt/register",
        num_windows: int = 4
    ) -> List[playwright.sync_api.Page]:
        """
        فتح نوافذ متعددة للتسجيل والتفعيل
        
        Args:
            context: سياق المتصفح
            register_url: رابط التسجيل
            num_windows: عدد النوافذ المطلوبة
        
        Returns:
            قائمة بالصفحات المفتوحة
        """
        import time
        pages = []
        successful_registrations = 0
        
        for i in range(num_windows):
            logging.info(f"Opening registration window {i+1}/{num_windows}")
            try:
                page = context.new_page()
                pages.append(page)
                
                # انتظار قصير بين النوافذ لتجنب الحمل الزائد
                if i > 0:
                    import time
                    time.sleep(3)  # Keep time.sleep here as it's between different pages/contexts
                
                success = self.register_and_activate_account(page, register_url)
                if success:
                    successful_registrations += 1
                    logging.info(f"✅ Window {i+1}/{num_windows} registration and activation completed successfully")
                else:
                    logging.warning(f"⚠️ Window {i+1}/{num_windows} registration/activation failed")
            except Exception as e:
                logging.error(f"❌ Error in window {i+1}/{num_windows}: {e}")
                import traceback
                logging.debug(traceback.format_exc())
        
        logging.info(f"Registration process completed: {successful_registrations}/{num_windows} successful")
        return pages
    
    def open_registration_after_profile_creation(
        self,
        context: playwright.sync_api.BrowserContext,
        register_url: str = "https://visa.vfsglobal.com/are/en/prt/register"
    ) -> None:
        """
        فتح رابط التسجيل بعد إنشاء البروفايل
        
        Args:
            context: سياق المتصفح
            register_url: رابط التسجيل
        """
        import time
        try:
            page = context.new_page()
            
            # تطبيق stealth محسّن على الصفحة
            try:
                stealth_sync(page)
            except Exception as e:
                logging.debug(f"Stealth sync failed: {e}")
            
            # تطبيق إعدادات stealth إضافية
            self._apply_enhanced_stealth_to_page(page)
            
            # إضافة headers محسّنة لتجنب Cloudflare
            page.set_extra_http_headers({
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                "Accept-Language": "en-US,en;q=0.9",
                "Accept-Encoding": "gzip, deflate, br, zstd",
                "Cache-Control": "max-age=0",
                "Sec-Fetch-Dest": "document",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Site": "none",
                "Sec-Fetch-User": "?1",
                "Upgrade-Insecure-Requests": "1",
                "Connection": "keep-alive",
            })
            
            logging.info(f"Opening registration page: {register_url}")
            
            # محاولة الوصول إلى الصفحة الرئيسية أولاً لتجنب Cloudflare
            try:
                logging.info("Visiting main page first to establish session...")
                page.goto(
                    "https://visa.vfsglobal.com/are/en/prt",
                    wait_until="domcontentloaded",
                    timeout=60000,
                )
                page.wait_for_timeout(int(random.uniform(2, 4) * 1000))
            except Exception as e:
                logging.debug(f"Could not visit main page first: {e}")
            
            # استخدام إعدادات محسّنة للتنقل
            page.goto(
                register_url,
                wait_until="domcontentloaded",
                timeout=90000,
                referer="https://visa.vfsglobal.com/are/en/prt",
            )
            
            # محاكاة سلوك بشري - تحريك الماوس
            try:
                page.mouse.move(random.randint(100, 500), random.randint(100, 500))
                page.wait_for_timeout(int(random.uniform(0.5, 1.5) * 1000))
            except Exception:
                pass
            
            # انتظار تحميل الصفحة والتحقق من Cloudflare
            logging.info("Waiting for page to fully load...")
            try:
                page.wait_for_load_state("networkidle", timeout=45000)
            except Exception:
                logging.debug("Networkidle timeout, continuing anyway...")
            
            # التحقق من وجود Cloudflare challenge
            try:
                # انتظار اختفاء Cloudflare challenge
                cloudflare_selectors = [
                    'text=Checking your browser',
                    'text=Just a moment',
                    '#challenge-form',
                    '.cf-browser-verification'
                ]
                for selector in cloudflare_selectors:
                    try:
                        element = page.locator(selector).first
                        if element.is_visible(timeout=5000):
                            logging.info("Cloudflare challenge detected, waiting...")
                            page.wait_for_selector(selector, state="hidden", timeout=30000)
                            page.wait_for_timeout(2000)
                    except Exception:
                        continue
            except Exception:
                pass
            
            # التحقق من وجود خطأ 403
            try:
                page_content = page.content()
                if '"code":"403201"' in page_content or '"code": "403201"' in page_content:
                    logging.warning("⚠️ 403201 error detected, trying alternative approach...")
                    # محاولة إعادة تحميل الصفحة
                    page.wait_for_timeout(int(random.uniform(3, 6) * 1000))
                    page.reload(wait_until="domcontentloaded", timeout=60000)
                    page.wait_for_timeout(int(random.uniform(2, 4) * 1000))
            except Exception:
                pass
            
            # انتظار إضافي مع محاكاة سلوك بشري
            page.wait_for_timeout(int(random.uniform(2, 4) * 1000))
            
            logging.info("✅ Registration page opened successfully")
        except Exception as e:
            logging.error(f"❌ Error opening registration page: {e}")
            import traceback
            logging.debug(traceback.format_exc())
