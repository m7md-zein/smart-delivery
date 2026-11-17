"""
conftest.py
إعدادات pytest المشتركة:
  - بنجبر matplotlib يستخدم Agg (من غير نوافذ) علشان الاختبارات ماتفتحش شاشات ولا تفشل على سيرفر/CI.
  - بنضمن إن مجلد المشروع في sys.path حتى لو النسخة القديمة من pytest ماعرفتش تقرأ pythonpath من pytest.ini.
"""
import os
import sys

os.environ.setdefault("MPLBACKEND", "Agg")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
