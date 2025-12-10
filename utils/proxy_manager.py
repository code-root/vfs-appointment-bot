"""إدارة البروكسيات"""
import random
import logging
from typing import Optional, List
from pathlib import Path


def load_proxies(proxies_file: str = "proxies.txt") -> List[str]:
    """قراءة البروكسيات من الملف"""
    proxies = []
    file_path = Path(proxies_file)
    
    if not file_path.exists():
        logging.warning(f"Proxies file {proxies_file} not found. No proxies will be used.")
        return proxies
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                # تجاهل الأسطر الفارغة والتعليقات
                if line and not line.startswith('#'):
                    proxies.append(line)
        
        logging.info(f"Loaded {len(proxies)} proxies from {proxies_file}")
    except Exception as e:
        logging.error(f"Failed to load proxies from {proxies_file}: {e}")
    
    return proxies


def get_random_proxy(proxies_file: str = "proxies.txt") -> Optional[str]:
    """الحصول على بروكسي عشوائي"""
    proxies = load_proxies(proxies_file)
    if proxies:
        return random.choice(proxies)
    return None


def validate_proxy_format(proxy: str) -> bool:
    """
    التحقق من صحة صيغة البروكسي
    
    Args:
        proxy: سلسلة البروكسي للتحقق منها
        
    Returns:
        True إذا كانت الصيغة صحيحة، False otherwise
    """
    if not proxy or not proxy.strip():
        return False
    
    proxy = proxy.strip()
    
    # دعم صيغ GPM المختلفة:
    # 1. HTTP proxy: IP:Port:User:Pass
    # 2. Socks5: socks5://IP:Port:User:Pass
    # 3. TMProxy: tm://API_KEY|True,False
    # 4. TinProxy: tin://API_KEY|True,False
    # 5. TinsoftProxy: tinsoft://API_KEY|True,False
    
    # التحقق من صيغ البروكسي الخاصة (TMProxy, TinProxy, etc.)
    if proxy.startswith(("tm://", "tin://", "tinsoft://")):
        return True
    
    # التحقق من صيغة socks5://
    if proxy.startswith("socks5://"):
        proxy = proxy.replace("socks5://", "")
    
    # التحقق من صيغة http:// أو https://
    if proxy.startswith(("http://", "https://")):
        proxy = proxy.split("://", 1)[1]
    
    # تقسيم البروكسي إلى أجزاء
    parts = proxy.split(":")
    if len(parts) < 2:
        return False
    
    # التحقق من أن الجزء الأول (IP) صحيح
    ip = parts[0]
    if not ip or len(ip) < 7:  # الحد الأدنى لطول IP صحيح
        return False
    
    # التحقق من أن الجزء الثاني (Port) رقم صحيح
    try:
        port = int(parts[1])
        if port < 1 or port > 65535:
            return False
    except (ValueError, IndexError):
        return False
    
    return True


def format_proxy_for_gpm(proxy: str) -> str:
    """
    تحويل البروكسي إلى صيغة GPM
    الصيغ المدعومة:
    - HTTP proxy: IP:Port:User:Pass
    - Socks5: socks5://IP:Port:User:Pass
    - TMProxy: tm://API_KEY|True,False
    - TinProxy: tin://API_KEY|True,False
    - TinsoftProxy: tinsoft://API_KEY|True,False
    """
    if not proxy:
        return ""
    
    proxy = proxy.strip()
    
    # إذا كان البروكسي يحتوي على صيغة خاصة (tm://, tin://, etc.)، اتركه كما هو
    if proxy.startswith(("tm://", "tin://", "tinsoft://", "socks5://")):
        return proxy
    
    # إذا كان البروكسي يحتوي على ://، اتركه كما هو
    if "://" in proxy:
        return proxy
    
    # إذا كان البروكسي يحتوي على 4 أجزاء (IP:Port:User:Pass)، استخدمه مباشرة
    parts = proxy.split(":")
    if len(parts) == 4:
        return proxy
    
    # إذا كان البروكسي يحتوي على جزئين فقط (IP:Port)، أضف socks5://
    if len(parts) == 2:
        return f"socks5://{proxy}"
    
    # إذا كان البروكسي يحتوي على 3 أجزاء (IP:Port:User)، أضف socks5://
    if len(parts) == 3:
        return f"socks5://{proxy}"
    
    return proxy


