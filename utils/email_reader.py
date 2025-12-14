"""قراءة الإيميلات من IMAP"""
import imaplib
import email
import re
import logging
from typing import Optional
from pathlib import Path
import os


def load_email_config() -> dict:
    """قراءة إعدادات الإيميل من ملف .env أو المتغيرات البيئية"""
    config = {}
    
    # محاولة قراءة من ملف .env
    env_file = Path(".env")
    if env_file.exists():
        try:
            with open(env_file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key, value = line.split('=', 1)
                        key = key.strip()
                        value = value.strip().strip('"').strip("'")
                        config[key] = value
        except Exception as e:
            logging.warning(f"Failed to read .env file: {e}")
    
    # قراءة من المتغيرات البيئية (الأولوية)
    config['IMAP_HOST'] = os.getenv('IMAP_HOST', config.get('IMAP_HOST', 'imap.hostinger.com'))
    config['IMAP_PORT'] = int(os.getenv('IMAP_PORT', config.get('IMAP_PORT', '993')))
    config['IMAP_USER'] = os.getenv('IMAP_USER', config.get('IMAP_USER', ''))
    config['IMAP_PASSWORD'] = os.getenv('IMAP_PASSWORD', config.get('IMAP_PASSWORD', ''))
    
    return config


def get_activation_link_from_email(
    imap_host: Optional[str] = None,
    imap_port: Optional[int] = None,
    imap_user: Optional[str] = None,
    imap_password: Optional[str] = None,
    sender: str = "donotreply@vfsglobal.com",
    subject_keyword: str = "Welcome",
    timeout: int = 300,
    email_to: Optional[str] = None
) -> Optional[str]:
    """
    قراءة الإيميل من IMAP واستخراج رابط التفعيل
    
    Args:
        imap_host: عنوان IMAP
        imap_port: منفذ IMAP
        imap_user: اسم المستخدم
        imap_password: كلمة المرور
        sender: عنوان المرسل المطلوب
        subject_keyword: كلمة مفتاحية في العنوان
        timeout: وقت الانتظار بالثواني
    
    Returns:
        رابط التفعيل أو None
    """
    import time
    
    config = load_email_config()
    
    imap_host = imap_host or config.get('IMAP_HOST')
    imap_port = imap_port or config.get('IMAP_PORT', 993)
    imap_user = imap_user or config.get('IMAP_USER')
    imap_password = imap_password or config.get('IMAP_PASSWORD')
    
    if not all([imap_host, imap_user, imap_password]):
        logging.error("IMAP configuration is incomplete")
        return None
    
    start_time = time.time()
    max_wait_time = timeout
    
    logging.info(f"Connecting to IMAP server {imap_host}:{imap_port}...")
    
    while time.time() - start_time < max_wait_time:
        try:
            # الاتصال بـ IMAP
            if imap_port == 993:
                mail = imaplib.IMAP4_SSL(imap_host, imap_port)
            else:
                mail = imaplib.IMAP4(imap_host, imap_port)
            
            mail.login(imap_user, imap_password)
            mail.select('INBOX')
            
            # البحث عن الإيميلات من المرسل المطلوب
            search_criteria = f'(FROM "{sender}")'
            if subject_keyword:
                search_criteria = f'(FROM "{sender}" SUBJECT "{subject_keyword}")'
            
            status, messages = mail.search(None, search_criteria)
            
            if status != 'OK':
                logging.warning("Failed to search emails")
                mail.close()
                mail.logout()
                time.sleep(10)
                continue
            
            email_ids = messages[0].split()
            
            if not email_ids:
                logging.info(f"No emails found from {sender}. Waiting...")
                mail.close()
                mail.logout()
                time.sleep(10)
                continue
            
            # قراءة الإيميلات من الأحدث إلى الأقدم للبحث عن الإيميل المطلوب
            activation_link = None
            for email_id in reversed(email_ids):
                status, msg_data = mail.fetch(email_id, '(RFC822)')
                
                if status != 'OK':
                    continue
                
                email_body = msg_data[0][1]
                email_message = email.message_from_bytes(email_body)
                
                # إذا كان email_to محدداً، التحقق من أن الإيميل موجه لهذا العنوان
                if email_to:
                    to_addresses = email_message.get_all('To', [])
                    if not any(email_to.lower() in str(addr).lower() for addr in to_addresses):
                        # التحقق أيضاً في محتوى الإيميل (قد يكون في نص الرسالة)
                        continue
                
                # استخراج رابط التفعيل من محتوى الإيميل
                # البحث في النص العادي
                if email_message.is_multipart():
                    for part in email_message.walk():
                        content_type = part.get_content_type()
                        if content_type == "text/html":
                            body = part.get_payload(decode=True).decode('utf-8', errors='ignore')
                            # البحث عن رابط التفعيل
                            link_pattern = r'https://visa\.vfsglobal\.com/[^"\s]+activateemail[^"\s]+'
                            matches = re.findall(link_pattern, body)
                            if matches:
                                activation_link = matches[0]
                                break
                        elif content_type == "text/plain":
                            body = part.get_payload(decode=True).decode('utf-8', errors='ignore')
                            link_pattern = r'https://visa\.vfsglobal\.com/[^"\s]+activateemail[^"\s]+'
                            matches = re.findall(link_pattern, body)
                            if matches:
                                activation_link = matches[0]
                                break
                else:
                    body = email_message.get_payload(decode=True).decode('utf-8', errors='ignore')
                    link_pattern = r'https://visa\.vfsglobal\.com/[^"\s]+activateemail[^"\s]+'
                    matches = re.findall(link_pattern, body)
                    if matches:
                        activation_link = matches[0]
                
                # إذا وجدنا رابط التفعيل، نخرج من الحلقة
                if activation_link:
                    break
            
            mail.close()
            mail.logout()
            
            if activation_link:
                logging.info(f"Found activation link: {activation_link[:100]}...")
                return activation_link
            else:
                logging.warning("Activation link not found in emails")
                time.sleep(10)
                continue
                
        except Exception as e:
            logging.error(f"Error reading email: {e}")
            try:
                mail.close()
                mail.logout()
            except:
                pass
            time.sleep(10)
            continue
    
    logging.error(f"Timeout: No activation email found after {timeout} seconds")
    return None








