import logging
from typing import Dict, List, Optional

from playwright.sync_api import Page

from utils.date_utils import extract_date_from_string
from vfs_bot.vfs_bot import VfsBot


class VfsBotPt(VfsBot):
    """Concrete implementation of VfsBot for Portugal (PT).

    This class inherits from the base `VfsBot` class and implements
    country-specific logic for interacting with the VFS website for Portugal.
    It overrides the following methods to handle Portuguese website specifics:

    - `login`: Fills the login form elements with email and password.
    - `pre_login_steps`: Rejects all cookie policies if presented.
    - `check_for_appontment`: Performs appointment search based on provided
        parameters and extracts available dates from the website.
    """

    def __init__(self, source_country_code: str):
        """
        Initializes a VfsBotPt instance for Portugal.

        This constructor sets the source country code and the destination country
        code "pt"(Portugal). It also defines appointment parameter keys specific
        to the destination country's VFS website.

        Args:
            source_country_code (str): The country code where you're applying from.
        """
        super().__init__()
        self.source_country_code = source_country_code
        self.destination_country_code = "PT"
        self.appointment_param_keys = [
            "visa_center",
            "visa_category",
            "visa_sub_category",
        ]

    def login(self, page: Page, email_id: str, password: str) -> None:
        """
        Performs login steps specific to the Portuguese VFS website.

        This method fills the email and password input fields on the login form
        and clicks the "Sign In" button. It raises an exception if the login fails
        (e.g., if the "Start New Booking" button is not found after login).

        Args:
            page (playwright.sync_api.Page): The Playwright page object used for browser interaction.
            email_id (str): The user's email address for VFS login.
            password (str): The user's password for VFS login.

        Raises:
            Exception: If login fails due to unexpected errors or missing "Start New Booking" button.
        """
        # استخدام ID الصحيح من HTML (id="email" و id="password")
        logging.info("Waiting for login form...")
        try:
            # محاولة استخدام ID مباشرة
            email_input = page.locator("#email")
            password_input = page.locator("#password")
            
            # انتظار ظهور العناصر (تقليل الوقت)
            email_input.wait_for(state="visible", timeout=10000)
            password_input.wait_for(state="visible", timeout=10000)
            
            # ملء الحقول
            logging.info("Filling login form...")
            email_input.fill(email_id)
            page.wait_for_timeout(300)  # تقليل وقت الانتظار
            password_input.fill(password)
            page.wait_for_timeout(500)  # انتظار قصير لتفعيل الزر
            
            # النقر على زر Sign In مباشرة
            logging.info("Clicking sign in button...")
            sign_in_button = page.get_by_role("button", name="Sign In")
            sign_in_button.wait_for(state="visible", timeout=5000)
            
            # محاولة انتظار تفعيل الزر (بوقت أقل)
            try:
                page.wait_for_function(
                    "() => { const btn = document.querySelector('button.mat-stroked-button'); return btn && !btn.disabled; }",
                    timeout=5000
                )
            except Exception:
                logging.debug("الزر قد يكون معطلاً، سيتم المحاولة على أي حال")
            
            sign_in_button.click()
            
        except Exception as e:
            logging.warning(f"فشل استخدام ID، جاري استخدام الطريقة البديلة: {e}")
            # استخدام الطريقة البديلة
            try:
                email_input = page.locator('input[formcontrolname="username"]:not(.d-none):not([aria-hidden="true"])')
                password_input = page.locator('input[formcontrolname="password"]')
                
                email_input.wait_for(state="visible", timeout=8000)
                password_input.wait_for(state="visible", timeout=8000)
                
                email_input.fill(email_id)
                page.wait_for_timeout(300)
                password_input.fill(password)
                page.wait_for_timeout(500)
                
                sign_in_button = page.get_by_role("button", name="Sign In")
                sign_in_button.click()
            except Exception as e2:
                logging.warning(f"فشل الطريقة البديلة، جاري استخدام الطريقة القديمة: {e2}")
                # استخدام الطريقة القديمة كبديل أخير
                email_input = page.locator("#mat-input-0")
                password_input = page.locator("#mat-input-1")
                
                email_input.wait_for(state="visible", timeout=8000)
                password_input.wait_for(state="visible", timeout=8000)
                
                email_input.fill(email_id)
                page.wait_for_timeout(300)
                password_input.fill(password)
                page.wait_for_timeout(500)
                
                page.get_by_role("button", name="Sign In").click()
        
        # انتظار نجاح تسجيل الدخول (تقليل الوقت)
        logging.info("Waiting for login to complete...")
        page.wait_for_selector("role=button >> text=Start New Booking", timeout=20000)

    def pre_login_steps(self, page: Page) -> None:
        """
        Performs pre-login steps specific to the Portuguese VFS website.

        This method checks for a "Reject All" button for cookie policies and
        clicks it if found. Also waits for the page to be fully ready.

        Args:
            page (playwright.sync_api.Page): The Playwright page object used for browser interaction.
        """
        try:
            # Wait for page to be fully interactive (تقليل الوقت)
            page.wait_for_load_state("networkidle", timeout=5000)  # تقليل من 10000 إلى 5000
            page.wait_for_timeout(300)  # تقليل من 500 إلى 300
            
            # Check if login form is ready
            try:
                # محاولة استخدام id="email" أولاً
                page.wait_for_selector("#email", timeout=5000, state="visible")
                logging.debug("Login form is ready")
            except Exception:
                try:
                    page.wait_for_selector("#mat-input-0", timeout=5000, state="visible")
                    logging.debug("Login form is ready (fallback)")
                except Exception:
                    logging.debug("Login form not found yet, page may still be loading")
            
            # Try to find and click cookie reject button with shorter timeout
            try:
                policies_reject_button = page.get_by_role("button", name="Reject All")
                if policies_reject_button.count() > 0:
                    policies_reject_button.click(timeout=3000)
                    page.wait_for_timeout(300)  # تقليل وقت الانتظار
                    logging.debug("Rejected all cookie policies")
            except Exception:
                logging.debug("Cookie policy button not found or already handled")
        except Exception as e:
            logging.debug(f"Pre-login steps error (continuing): {e}")

    def check_for_appontment(
        self, page: Page, appointment_params: Dict[str, str]
    ) -> Optional[List[str]]:
        """
        Checks for appointments on the Portuguese VFS website based on provided parameters.
        يتحقق تلقائياً من دبي وأبوظبي بالتناوب عند عدم توفر مواعيد.

        This method clicks the "Start New Booking" button, selects the specified
        visa center, category, and subcategory based on the `appointment_params`
        dictionary. If no appointments are found in the first center, it automatically
        tries the other center (Dubai/Abu Dhabi). It then extracts the available 
        appointment dates from the website and returns them as a list.

        Args:
            page (playwright.sync_api.Page): The Playwright page object used for browser interaction.
            appointment_params (Dict[str, str]): A dictionary containing appointment search criteria.

        Returns:
            Optional[List[str]]: A list of available appointment dates (empty list if none found),
                including a timestamp of the check, or None if no appointments found.
        """
        # قائمة المراكز للتحقق منها (دبي وأبوظبي)
        centers_to_check = ["Dubai", "Abu Dhabi"]
        
        # تحديد المركز الأول من الإعدادات
        initial_center = appointment_params.get("visa_center", "Dubai")
        if "Dubai" in initial_center or "dubai" in initial_center.lower():
            centers_to_check = ["Dubai", "Abu Dhabi"]
        elif "Abu" in initial_center or "abu" in initial_center.lower():
            centers_to_check = ["Abu Dhabi", "Dubai"]
        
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
        
        # التحقق من رسالة "No Application(s) Found." - إذا ظهرت، نحن في صفحة dashboard وليس في صفحة الحجز
        no_application_found = False
        try:
            no_app_selectors = [
                'text=No Application(s) Found',
                'text=No Application(s) Found.',
                'div:has-text("No Application(s) Found")',
                'mat-tab-body:has-text("No Application(s) Found")'
            ]
            
            for selector in no_app_selectors:
                try:
                    element = page.locator(selector).first
                    if element.is_visible(timeout=3000):
                        logging.info(f"⚠️ تم العثور على رسالة 'No Application(s) Found' - نحن في صفحة dashboard")
                        no_application_found = True
                        break
                except Exception:
                    continue
        except Exception:
            pass
        
        # إذا ظهرت رسالة "No Application(s) Found." أو لم نكن على الصفحة الصحيحة، نحاول الضغط على زر "Start New Booking"
        if not is_on_correct_page or no_application_found:
            if no_application_found:
                logging.info("📍 نحن في صفحة dashboard - نحتاج للضغط على 'Start New Booking' للانتقال إلى صفحة الحجز")
            else:
                logging.info(f"📍 الرابط الحالي: {current_url}")
            
            # لا نعمل refresh - فقط نحاول الضغط على زر "Start New Booking" للانتقال
            logging.info("🔍 البحث عن زر 'Start New Booking' للانتقال إلى صفحة الحجز...")
            try:
                start_booking_button = page.get_by_role("button", name="Start New Booking", timeout=5000)
                if start_booking_button.is_visible():
                    start_booking_button.click(timeout=10000)
                    page.wait_for_timeout(2000)
                    logging.info("✅ تم الانتقال إلى صفحة المواعيد بنجاح عبر زر 'Start New Booking'")
                else:
                    logging.warning("⚠️ زر 'Start New Booking' غير مرئي - المتابعة على الصفحة الحالية")
            except Exception:
                logging.warning("⚠️ لم يتم العثور على زر 'Start New Booking' - المتابعة على الصفحة الحالية")
        else:
            logging.info(f"✅ الرابط الحالي صحيح: {current_url}")
            # التأكد من أن الصفحة محملة بشكل صحيح (بدون refresh)
            try:
                page.wait_for_load_state("networkidle", timeout=10000)
            except Exception:
                pass
        
        # التحقق من كل مركز
        for center_index, center_name in enumerate(centers_to_check):
            try:
                # إذا لم يكن هذا أول محاولة، نعود إلى صفحة "Start New Booking"
                if center_index > 0:
                    logging.info(f"التحقق من مركز آخر: {center_name}")
                    # لا نعمل refresh - فقط نحاول الضغط على زر "Start New Booking"
                    # البحث عن زر "Start New Booking"
                    try:
                        start_booking_button = page.get_by_role("button", name="Start New Booking", timeout=5000)
                        if start_booking_button.is_visible():
                            start_booking_button.click(timeout=10000)
                            page.wait_for_timeout(1000)
                            logging.info("✅ تم النقر على 'Start New Booking' للعودة إلى صفحة الحجز")
                        else:
                            logging.debug("⚠️ زر 'Start New Booking' غير مرئي - المتابعة على الصفحة الحالية")
                    except Exception:
                        logging.debug("⚠️ لم يتم العثور على زر 'Start New Booking' - المتابعة على الصفحة الحالية")
                else:
                    # أول محاولة - التحقق من الرابط أولاً
                    logging.info(f"التحقق من مركز: {center_name}")
                    current_url = page.url
                    is_on_correct_page = (
                        "#/appointment-details" in current_url and "dashboard" in current_url
                    ) or "application-detail" in current_url
                    
                    # لا نعمل refresh - فقط نحاول الضغط على زر "Start New Booking" إذا كان موجوداً
                    # محاولة النقر على "Start New Booking"
                    try:
                        start_booking_button = page.get_by_role("button", name="Start New Booking", timeout=5000)
                        if start_booking_button.is_visible():
                            start_booking_button.click(timeout=10000)
                            page.wait_for_timeout(1000)
                            logging.info("✅ تم النقر على 'Start New Booking'")
                        else:
                            logging.debug("⚠️ زر 'Start New Booking' غير مرئي - المتابعة مباشرة")
                    except Exception:
                        # لا مشكلة إذا لم نجد الزر - قد نكون بالفعل على الصفحة الصحيحة
                        logging.debug("الزر 'Start New Booking' غير موجود - المتابعة مباشرة")

                # التحقق من نافذة Cloudflare Captcha والضغط على زر Submit إذا ظهرت
                cloudflare_dialog_found = False
                try:
                    cloudflare_selectors = [
                        'mat-dialog-container:has-text("Verify Captcha")',
                        'app-cloudflare-dialog',
                        'text=Verify Captcha',
                        'mat-dialog-title:has-text("Verify Captcha")',
                        'mat-dialog-container[role="dialog"]'
                    ]
                    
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
                
                # التحقق من ظهور نموذج "Appointment Details" قبل بدء عملية الحجز
                logging.info("🔍 التحقق من ظهور نموذج 'Appointment Details'...")
                appointment_form_found = False
                appointment_form_selectors = [
                    'h1:has-text("Appointment Details")',
                    'mat-card.form-card',
                    'form:has(mat-form-field)',
                    'mat-form-field[formcontrolname="centerCode"]',
                    'mat-select[formcontrolname="centerCode"]',
                    'text=Choose your Application Centre',
                    'text=All fields are mandatory'
                ]
                
                for selector in appointment_form_selectors:
                    try:
                        element = page.locator(selector).first
                        if element.is_visible(timeout=5000):
                            logging.info(f"✅ تم العثور على نموذج 'Appointment Details' (found: {selector})")
                            appointment_form_found = True
                            break
                    except Exception:
                        continue
                
                if not appointment_form_found:
                    logging.warning("⚠️ نموذج 'Appointment Details' غير موجود - محاولة الانتظار...")
                    # انتظار إضافي للتحقق مرة أخرى
                    page.wait_for_timeout(3000)
                    for selector in appointment_form_selectors:
                        try:
                            element = page.locator(selector).first
                            if element.is_visible(timeout=5000):
                                logging.info(f"✅ تم العثور على نموذج 'Appointment Details' بعد الانتظار (found: {selector})")
                                appointment_form_found = True
                                break
                        except Exception:
                            continue
                
                if not appointment_form_found:
                    logging.error("❌ نموذج 'Appointment Details' غير موجود - لا يمكن المتابعة")
                    return None
                
                logging.info("✅ نموذج 'Appointment Details' موجود - بدء إجراءات الحجز...")
                
                # Select Visa Centre (تقليل وقت الانتظار)
                logging.info(f"Selecting visa center: {center_name}...")
                visa_centre_dropdown = page.wait_for_selector("mat-form-field", timeout=15000)
                visa_centre_dropdown.click()
                page.wait_for_timeout(800)  # انتظار فتح القائمة
                
                # إغلاق أي overlay backdrop قد يعترض النقرات
                try:
                    backdrop = page.locator(".cdk-overlay-backdrop")
                    if backdrop.count() > 0:
                        page.evaluate("document.querySelectorAll('.cdk-overlay-backdrop').forEach(el => el.remove())")
                        page.wait_for_timeout(300)
                except Exception:
                    pass
                
                # استخدام اسم المركز الحالي من الحلقة
                center_text = center_name
                
                # البحث عن الخيار الذي يحتوي على النص
                visa_centre_dropdown_option = page.wait_for_selector(
                    f'mat-option:has-text("{center_text}")',
                    timeout=15000
                )
                # استخدام force click لتجاوز أي overlay
                visa_centre_dropdown_option.click(force=True)
                page.wait_for_timeout(1000)  # انتظار إغلاق القائمة

                # Select Visa Category (Long Term Visa)
                logging.info("Selecting visa category...")
                visa_category_dropdown = page.query_selector_all("mat-form-field")[1]
                if visa_category_dropdown:
                    visa_category_dropdown.click()
                    page.wait_for_timeout(800)  # انتظار فتح القائمة
                    
                    # إغلاق أي overlay backdrop قد يعترض النقرات
                    try:
                        backdrop = page.locator(".cdk-overlay-backdrop")
                        if backdrop.count() > 0:
                            page.evaluate("document.querySelectorAll('.cdk-overlay-backdrop').forEach(el => el.remove())")
                            page.wait_for_timeout(300)
                    except Exception:
                        pass
                    
                    # استخدام القيمة الافتراضية الصحيحة للبرتغال
                    visa_category_name = appointment_params.get("visa_category", "Long Term Visa")
                    # إذا كانت القيمة "Tourism"، نستخدم "Long Term Visa" للبرتغال
                    if visa_category_name == "Tourism":
                        visa_category_name = "Long Term Visa"
                        logging.info(f"تحديث فئة التأشيرة من 'Tourism' إلى 'Long Term Visa' للبرتغال")
                    
                    logging.info(f"البحث عن فئة التأشيرة: {visa_category_name}")
                    visa_category_dropdown_option = page.wait_for_selector(
                        f'mat-option:has-text("{visa_category_name}")',
                        timeout=15000
                    )
                    # استخدام force click لتجاوز أي overlay
                    visa_category_dropdown_option.click(force=True)
                    page.wait_for_timeout(1000)  # انتظار إغلاق القائمة

                # Select Subcategory (National Visa (Category D/E) Long Term)
                logging.info("Selecting visa sub-category...")
                visa_subcategory_dropdown = page.query_selector_all("mat-form-field")[2]
                if visa_subcategory_dropdown:
                    visa_subcategory_dropdown.click()
                    page.wait_for_timeout(800)  # انتظار فتح القائمة
                    
                    # إغلاق أي overlay backdrop
                    try:
                        backdrop = page.locator(".cdk-overlay-backdrop")
                        if backdrop.count() > 0:
                            page.evaluate("document.querySelectorAll('.cdk-overlay-backdrop').forEach(el => el.remove())")
                            page.wait_for_timeout(300)
                    except Exception:
                        pass
                    
                    # استخدام القيمة الافتراضية الصحيحة للبرتغال
                    visa_subcategory_name = appointment_params.get("visa_sub_category", "National Visa (Category D/E) Long Term")
                    # إذا كانت القيمة "Short stay"، نستخدم القيمة الصحيحة للبرتغال
                    if visa_subcategory_name == "Short stay":
                        visa_subcategory_name = "National Visa (Category D/E) Long Term"
                        logging.info(f"تحديث فئة التأشيرة الفرعية من 'Short stay' إلى 'National Visa (Category D/E) Long Term' للبرتغال")
                    
                    logging.info(f"البحث عن فئة التأشيرة الفرعية: {visa_subcategory_name}")
                    visa_subcategory_dropdown_option = page.wait_for_selector(
                        f'mat-option:has-text("{visa_subcategory_name}")',
                        timeout=15000
                    )
                    # استخدام force click لتجاوز أي overlay
                    visa_subcategory_dropdown_option.click(force=True)
                    page.wait_for_timeout(1500)  # انتظار تحميل النتائج

                # Check for appointment availability
                # أولاً: التحقق من ظهور نموذج "Your Details" - هذا يعني وجود موعد متاح فعلاً
                try:
                    # استخدام JavaScript للتحقق السريع من وجود نموذج "Your Details"
                    your_details_found = page.evaluate("""
                        (function() {
                            // التحقق من وجود عنوان "Your Details"
                            const h1Elements = document.querySelectorAll('h1');
                            for (const h1 of h1Elements) {
                                if (h1.textContent && h1.textContent.includes('Your Details')) {
                                    const style = window.getComputedStyle(h1);
                                    if (style.display !== 'none' && style.visibility !== 'hidden' && h1.offsetParent !== null) {
                                        return true;
                                    }
                                }
                            }
                            
                            // التحقق من وجود حقول النموذج المميزة
                            const firstNameInput = document.querySelector('input#mat-input-3');
                            const lastNameInput = document.querySelector('input#mat-input-4');
                            const passportInput = document.querySelector('input#mat-input-5');
                            
                            if (firstNameInput || lastNameInput || passportInput) {
                                // التحقق من أن الحقول مرئية
                                const checkVisible = (el) => {
                                    if (!el) return false;
                                    const style = window.getComputedStyle(el);
                                    return style.display !== 'none' && style.visibility !== 'hidden' && el.offsetParent !== null;
                                };
                                
                                if (checkVisible(firstNameInput) || checkVisible(lastNameInput) || checkVisible(passportInput)) {
                                    return true;
                                }
                            }
                            
                            // التحقق من وجود placeholder يحتوي على "first name" أو "last name" أو "passport"
                            const inputs = document.querySelectorAll('input[placeholder]');
                            for (const input of inputs) {
                                const placeholder = (input.getAttribute('placeholder') || '').toLowerCase();
                                if ((placeholder.includes('first name') || 
                                     placeholder.includes('last name') || 
                                     placeholder.includes('passport number')) &&
                                    input.offsetParent !== null) {
                                    return true;
                                }
                            }
                            
                            // التحقق من وجود نص "First Name" أو "Last Name" في الصفحة
                            const bodyText = document.body.textContent || '';
                            if (bodyText.includes('First Name') && bodyText.includes('Last Name') && 
                                bodyText.includes('Passport Number')) {
                                // التحقق من أن النموذج مرئي
                                const form = document.querySelector('form') || document.querySelector('mat-card');
                                if (form) {
                                    const style = window.getComputedStyle(form);
                                    if (style.display !== 'none' && style.visibility !== 'hidden' && form.offsetParent !== null) {
                                        return true;
                                    }
                                }
                            }
                            
                            return false;
                        })();
                    """)
                    
                    if your_details_found:
                        # إذا ظهر نموذج "Your Details"، فهذا يعني وجود موعد متاح
                        # إرجاع قائمة بالمواعيد المتاحة
                        appointment_dates = [f"Center: {center_name}", "APPOINTMENTS_AVAILABLE - Your Details Form Found"]
                        logging.info(f"🎉🎉🎉 تم العثور على نموذج 'Your Details' في {center_name} - موعد متاح فعلاً! 🎉🎉🎉")
                        logging.info(f"✅ Found appointments in {center_name}! (Your Details form is visible)")
                        logging.info(f"📧 سيتم إرسال إشعار بالبريد الإلكتروني الآن...")
                        return appointment_dates
                    else:
                        logging.debug(f"⚠️ لم يتم العثور على نموذج 'Your Details' في {center_name} - المتابعة للتحقق من الرسائل الأخرى")
                except Exception as e:
                    logging.debug(f"Error checking for 'Your Details' form: {e}")
                
                # ثانياً: التحقق من رسالة "no appointment slots are currently available"
                no_slots_message = "We are sorry but no appointment slots are currently available"
                try:
                    # انتظار ظهور رسالة أو تواريخ المواعيد
                    page.wait_for_selector("div.alert, div.Information", timeout=10000)
                    
                    # البحث عن جميع عناصر alert
                    alert_elements = page.query_selector_all("div.alert, div.Information div.alert")
                    
                    # التحقق من وجود رسالة "no appointment slots"
                    has_no_slots_message = False
                    appointment_dates = []
                    
                    for alert_element in alert_elements:
                        alert_text = alert_element.text_content() or ""
                        
                        # إذا كانت الرسالة تحتوي على "no appointment slots are currently available"
                        if no_slots_message.lower() in alert_text.lower():
                            has_no_slots_message = True
                            logging.info(f"❌ No appointment slots available in {center_name} (expected message found)")
                            break
                        else:
                            # إذا تغيرت الرسالة، فهذا يعني أن هناك مواعيد متاحة
                            # محاولة استخراج التواريخ من النص
                            appointment_date = extract_date_from_string(alert_text)
                            if appointment_date is not None and len(appointment_date) > 0:
                                appointment_dates.append(appointment_date)
                            else:
                                # إذا لم نجد تاريخاً لكن الرسالة مختلفة، فهذا يعني مواعيد متاحة
                                if alert_text.strip() and no_slots_message.lower() not in alert_text.lower():
                                    logging.info(f"Found different message in {center_name} (appointments may be available): {alert_text[:100]}")
                                    # إرجاع رسالة خاصة للإشارة إلى وجود مواعيد
                                    appointment_dates.append("APPOINTMENTS_AVAILABLE")
                    
                    # إذا لم نجد رسالة "no slots" وكانت هناك تواريخ أو رسالة مختلفة، فهناك مواعيد
                    if not has_no_slots_message:
                        if appointment_dates:
                            logging.info(f"✅ Found appointments in {center_name}! Dates: {appointment_dates}")
                            # إضافة اسم المركز للنتيجة
                            if "APPOINTMENTS_AVAILABLE" not in appointment_dates:
                                appointment_dates.insert(0, f"Center: {center_name}")
                            return appointment_dates
                        else:
                            # رسالة مختلفة تعني مواعيد متاحة
                            logging.info(f"✅ Appointments available in {center_name} (message changed from 'no slots available')")
                            return [f"Center: {center_name}", "APPOINTMENTS_AVAILABLE"]
                    else:
                        # وجدنا رسالة "no slots" - لا توجد مواعيد في هذا المركز
                        # نتابع للتحقق من المركز التالي
                        logging.info(f"No appointments in {center_name}, checking next center...")
                        continue  # الانتقال للمركز التالي
                        
                except Exception as e:
                    logging.debug(f"Error checking appointments in {center_name}: {e}")
                    # في حالة الخطأ، نتحقق من وجود نموذج "Your Details" أولاً
                    try:
                        # استخدام نفس التحقق المحسّن
                        your_details_check = page.evaluate("""
                            (function() {
                                // التحقق من وجود عنوان "Your Details"
                                const h1Elements = document.querySelectorAll('h1');
                                for (const h1 of h1Elements) {
                                    if (h1.textContent && h1.textContent.includes('Your Details')) {
                                        const style = window.getComputedStyle(h1);
                                        if (style.display !== 'none' && style.visibility !== 'hidden' && h1.offsetParent !== null) {
                                            return true;
                                        }
                                    }
                                }
                                
                                // التحقق من وجود حقول النموذج المميزة
                                const firstNameInput = document.querySelector('input#mat-input-3');
                                const lastNameInput = document.querySelector('input#mat-input-4');
                                const passportInput = document.querySelector('input#mat-input-5');
                                
                                if (firstNameInput || lastNameInput || passportInput) {
                                    const checkVisible = (el) => {
                                        if (!el) return false;
                                        const style = window.getComputedStyle(el);
                                        return style.display !== 'none' && style.visibility !== 'hidden' && el.offsetParent !== null;
                                    };
                                    
                                    if (checkVisible(firstNameInput) || checkVisible(lastNameInput) || checkVisible(passportInput)) {
                                        return true;
                                    }
                                }
                                
                                return false;
                            })();
                        """)
                        
                        if your_details_check:
                            logging.info(f"🎉 تم العثور على نموذج 'Your Details' في {center_name} (error case) - موعد متاح فعلاً!")
                            return [f"Center: {center_name}", "APPOINTMENTS_AVAILABLE - Your Details Form Found"]
                    except:
                        pass
                    
                    # في حالة الخطأ، نتحقق مرة أخرى من وجود رسالة "no slots"
                    try:
                        page_text = page.inner_text("body")
                        if no_slots_message.lower() in page_text.lower():
                            logging.info(f"No appointments in {center_name} (error case), checking next center...")
                            continue  # الانتقال للمركز التالي
                        else:
                            # إذا لم نجد الرسالة، قد تكون هناك مواعيد
                            logging.info(f"Could not find 'no slots' message in {center_name} - appointments may be available")
                            return [f"Center: {center_name}", "APPOINTMENTS_AVAILABLE"]
                    except:
                        logging.info(f"Error in {center_name}, checking next center...")
                        continue  # الانتقال للمركز التالي
                        
            except Exception as e:
                logging.error(f"Error during appointment check in {center_name}: {e}")
                # في حالة خطأ في اختيار المركز، نتابع للمركز التالي
                continue
        
        # إذا وصلنا هنا، لم نجد مواعيد في أي مركز
        logging.info("❌ No appointments found in any center (Dubai and Abu Dhabi)")
        return None

