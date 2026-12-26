"""User-facing texts (Persian) shared by the API routes."""
from __future__ import annotations

NO_DATA_MESSAGE = "هنوز داده‌ی تأییدشده‌ای نداریم."
HAS_DATA_MESSAGE = "داده‌ی تأییدشده موجود است."
DISCLAIMER = "این ابزار کمک‌تصمیم‌گیر است، نه تصمیم‌گیرنده."
CLOSE_CALL_NOTE = "نتیجه نزدیک است: دو رشته‌ی اول تقریباً هم‌امتیازند."
FRAGILE_NOTE = "نتیجه شکننده است: با تغییر کوچک وزن‌ها رشته‌ی اول عوض می‌شود."
NO_RIASEC_NOTE = "چون تست رغبت را انجام نداده‌ای، وزن رغبت صفر در نظر گرفته شد."

METRIC_LABELS = {
    "interest": "رغبت",
    "subject": "هم‌خوانی درسی",
    "income": "درآمد",
    "unemployment": "نرخ بیکاری",
    "demand": "تقاضای بازار",
    "job_security": "امنیت شغلی",
    "difficulty": "سختی تحصیل",
    "duration": "مدت تحصیل",
    "migration": "پتانسیل مهاجرت",
}


def missing_metric_note(major_name: str, metric: str) -> str:
    label = METRIC_LABELS.get(metric, metric)
    return f"برای «{major_name}» داده‌ی تأییدشده‌ی «{label}» نداریم."

DEMO_MESSAGE = "این داده‌ی آزمایشی و ساختگی است، نه واقعی؛ برای تصمیم‌گیری از آن استفاده نکن."

NONE_REACHABLE_NOTE = "با رتبه‌ای که وارد کردی، هیچ‌کدام از این رشته‌ها دست‌یافتنی نیست؛ فهرست فقط برای دیدن نزدیک‌ترین‌هاست."

POOR_FIT_NOTE = "علایق تو با هیچ‌کدام از رشته‌های این گروه هم‌خوانی بالایی ندارد؛ این ابزار فقط رشته‌های گروه ریاضی و فنی را بررسی می‌کند."

NO_SUBJECTS_NOTE = "چون بخش «درس‌ها» را پر نکردی، وزن هم‌خوانی درسی صفر در نظر گرفته شد."
