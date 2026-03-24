"""
أداة كتابة الإعدادات في ملفات config
"""
import os
from configparser import ConfigParser


def save_config_value(config_file: str, section: str, key: str, value: str) -> bool:
    """
    حفظ قيمة في ملف الإعدادات
    
    Args:
        config_file: مسار ملف الإعدادات (مثل "config/gpm.ini")
        section: اسم القسم
        key: اسم المفتاح
        value: القيمة المراد حفظها
        
    Returns:
        True إذا تم الحفظ بنجاح، False otherwise
    """
    try:
        config = ConfigParser()
        
        # قراءة الملف الحالي إذا كان موجوداً
        if os.path.exists(config_file):
            with open(config_file, 'r', encoding='utf-8') as f:
                config.read_file(f)
        
        # إضافة القسم إذا لم يكن موجوداً
        if not config.has_section(section):
            config.add_section(section)
        
        # حفظ القيمة
        config.set(section, key, value)
        
        # كتابة الملف
        with open(config_file, 'w', encoding='utf-8') as f:
            config.write(f)
        
        return True
    except Exception as e:
        import logging
        logging.error(f"فشل حفظ الإعدادات في {config_file}: {e}")
        return False




















