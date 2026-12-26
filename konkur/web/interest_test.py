"""EXPERIMENTAL forced-choice RIASEC interest test: 12 groups of 6 statements.

Design (borrowed from the structure of a Holland test shared by the project owner): in every
group there is exactly one statement per Holland type, and the student picks the ONE that
fits them best. Because a student must choose, answering "yes" to everything is impossible
and the result shows relative preference by construction.

The Persian statements were written for this project (the shared repository has no licence,
so its French text is not reused). This is NOT a validated psychometric instrument. It must be
replaced by a validated test before real use (e.g. one based on the O*NET Interest Profiler,
after checking its terms of use and getting a proper Persian translation). Every API response
carries `validated: false` for as long as INTEREST_TEST_VALIDATED is False.
"""
from __future__ import annotations

INTEREST_TEST_VALIDATED = False

LETTERS = "RIASEC"
_POSITIONS = "abcdef"

# (prompt, {letter: statement}) for each of the 12 groups
_RAW: list[tuple[str, dict[str, str]]] = [
    ("وقتی وقت آزاد دارم، بیشتر دوست دارم…", {
        "R": "چیزی را با دست بسازم، تعمیر کنم یا با ابزار و دستگاه کار کنم.",
        "I": "درباره‌ی موضوعی که کنجکاوم کرده تحقیق کنم و عمیق شوم.",
        "A": "چیزی خلاقانه بکشم، بنویسم، آهنگ بسازم یا طراحی کنم.",
        "S": "با دوستانم وقت بگذرانم و به کسی در مشکلش کمک کنم.",
        "E": "برای یک ایده یا پروژه‌ی تازه آدم‌ها را جمع کنم و راهش بیندازم.",
        "C": "کارها و وسایلم را مرتب کنم و برنامه‌ریزی کنم.",
    }),
    ("در یک پروژه‌ی گروهی دانشگاهی، دوست دارم نقش من این باشد که…", {
        "R": "بخش عملی، ساخت و آزمایش را انجام بدهم.",
        "I": "مسئله را تحلیل کنم و راه‌حل علمی پیدا کنم.",
        "A": "ایده‌ی خلاقانه و شکل نهایی کار را طراحی کنم.",
        "S": "هماهنگی بین اعضا و حل اختلاف‌ها را به‌عهده بگیرم.",
        "E": "هدف را تعیین کنم، تصمیم بگیرم و گروه را جلو ببرم.",
        "C": "زمان‌بندی، گزارش‌ها و جزئیات را دقیق نگه دارم.",
    }),
    ("از بین این کارها، کدام را بیشتر دوست دارم؟", {
        "R": "کار با ماشین، مدار، سیم‌کشی یا قطعات فیزیکی.",
        "I": "حل مسئله‌های ریاضی و علمی سخت که جواب مشخصی دارند.",
        "A": "ساخت یک اثر هنری، طراحی گرافیکی یا طراحی فضا.",
        "S": "آموزش دادن، مشاوره یا مراقبت از دیگران.",
        "E": "قانع کردن دیگران، مذاکره و ریسک‌کردن برای رشد یک کسب‌وکار.",
        "C": "مدیریت حساب‌ها، اطلاعات و پرونده‌ها به‌صورت منظم.",
    }),
    ("آدم‌هایی که تحسینشان می‌کنم…", {
        "R": "مهندس یا استادکاری که با مهارت دستش چیز می‌سازد.",
        "I": "دانشمند یا پژوهشگری که چیز تازه‌ای کشف می‌کند.",
        "A": "هنرمند، نویسنده یا طراحی که اثری منحصربه‌فرد خلق می‌کند.",
        "S": "پزشک، معلم یا مربی‌ای که زندگی دیگران را بهتر می‌کند.",
        "E": "کارآفرین یا مدیری که یک سازمان را به موفقیت می‌رساند.",
        "C": "کسی که کارش همیشه دقیق، منظم و بی‌نقص است.",
    }),
    ("محیط کاری که دوست دارم…", {
        "R": "کارگاه، آزمایشگاه عملی، کارخانه یا محیط بیرون.",
        "I": "آزمایشگاه یا مرکز تحقیقاتی که وقت کافی برای فکر کردن دارم.",
        "A": "فضای آزاد و خلاق که قوانین سفت‌وسخت ندارد.",
        "S": "جایی که دائم با آدم‌ها در ارتباطم و به آن‌ها کمک می‌کنم.",
        "E": "محیط رقابتی که تصمیم‌های مهم می‌گیرم و رشد می‌کنم.",
        "C": "دفتر منظم با روال و مسئولیت‌های روشن.",
    }),
    ("وقتی با یک مشکل بزرگ روبه‌رو می‌شوم…", {
        "R": "دست‌به‌کار می‌شوم و با آزمون و خطا درستش می‌کنم.",
        "I": "اول دلیلش را پیدا می‌کنم و منطقی تحلیلش می‌کنم.",
        "A": "به یک راه‌حل غیرمعمول و خلاقانه فکر می‌کنم.",
        "S": "با دیگران صحبت می‌کنم تا با هم راهی پیدا کنیم.",
        "E": "تصمیم می‌گیرم و بقیه را برای اجرا بسیج می‌کنم.",
        "C": "طبق روش‌های امتحان‌شده و مرحله‌به‌مرحله پیش می‌روم.",
    }),
    ("درس‌هایی که برایم جذاب‌ترند…", {
        "R": "کارگاه، نقشه‌کشی فنی، مکانیک و الکترونیک عملی.",
        "I": "ریاضی، فیزیک، شیمی و درس‌هایی که استدلال و اثبات دارند.",
        "A": "ادبیات، هنر، طراحی و درس‌های خلاق.",
        "S": "روان‌شناسی، آموزش و درس‌هایی درباره‌ی رفتار آدم‌ها.",
        "E": "اقتصاد، مدیریت و بازاریابی.",
        "C": "حسابداری، آمار و درس‌هایی با قواعد روشن.",
    }),
    ("اگر یک روز کاری کاملاً آزاد داشتم…", {
        "R": "یک وسیله‌ی خراب را باز می‌کردم و درستش می‌کردم.",
        "I": "یک مقاله‌ی علمی می‌خواندم و درباره‌اش فکر می‌کردم.",
        "A": "یک ایده‌ی خلاقانه را روی کاغذ می‌آوردم.",
        "S": "به کسی که کمک لازم داشت وقت می‌دادم.",
        "E": "برای یک هدف بزرگ‌تر برنامه می‌چیدم و با آدم‌ها تماس می‌گرفتم.",
        "C": "کارهای عقب‌افتاده را مرتب می‌کردم و فهرست کارها را خط می‌زدم.",
    }),
    ("چیزی که برای من در یک شغل از همه مهم‌تر است…", {
        "R": "نتیجه‌ی ملموس کارم را ببینم و چیزی بسازم.",
        "I": "هر روز چیز تازه‌ای یاد بگیرم و مسئله‌ی سخت حل کنم.",
        "A": "آزادی بیان و خلاقیت.",
        "S": "احساس کنم به آدم‌ها کمک می‌کنم.",
        "E": "قدرت تصمیم‌گیری و درآمد بالا.",
        "C": "ثبات، امنیت و روال روشن.",
    }),
    ("در درس خواندن و آمادگی برای کنکور…", {
        "R": "بیشتر از تئوری، کار عملی و آزمایشی را دوست دارم.",
        "I": "از فهمیدن «چرا»ی هر مسئله لذت می‌برم.",
        "A": "مفاهیم را به شکل خودم می‌نویسم یا تصویر می‌کنم.",
        "S": "از توضیح دادن مطالب به هم‌کلاسی‌ها لذت می‌برم.",
        "E": "دوست دارم رقابت کنم و در صدر بمانم.",
        "C": "برنامه‌ی مطالعه‌ی دقیق و منظم دارم.",
    }),
    ("کدام جمله بیشتر شبیه من است؟", {
        "R": "ترجیح می‌دهم به‌جای حرف زدن، عمل کنم.",
        "I": "ترجیح می‌دهم قبل از تصمیم، همه‌چیز را بررسی کنم.",
        "A": "ترجیح می‌دهم راه خودم را بروم، نه قاعده‌های دیگران را.",
        "S": "ترجیح می‌دهم قبل از هر چیز حال دیگران را بپرسم.",
        "E": "ترجیح می‌دهم ریسک کنم تا فرصت را از دست ندهم.",
        "C": "ترجیح می‌دهم همه‌چیز از قبل مشخص و برنامه‌ریزی‌شده باشد.",
    }),
    ("ده سال بعد دوست دارم…", {
        "R": "محصول یا سازه‌ای را طراحی و اجرا کرده باشم که کار می‌کند.",
        "I": "در موضوعی به تخصص عمیق رسیده باشم و کشفی کرده باشم.",
        "A": "اثری از من باشد که به یاد بماند.",
        "S": "بر زندگی تعداد زیادی از آدم‌ها اثر مثبت گذاشته باشم.",
        "E": "یک سازمان یا کسب‌وکار را مدیریت کنم.",
        "C": "شغل پایدار و منظمی داشته باشم که از پسش خوب برمی‌آیم.",
    }),
]


def _build_groups() -> list[dict]:
    groups = []
    for number, (prompt, texts) in enumerate(_RAW, start=1):
        shift = (number - 1) % len(LETTERS)  # rotate the letters so a letter is not always in the same position
        order = LETTERS[shift:] + LETTERS[:shift]
        items = [
            {"id": f"g{number}{_POSITIONS[i]}", "letter": letter, "text": texts[letter]}
            for i, letter in enumerate(order)
        ]
        groups.append({"id": f"g{number}", "prompt": prompt, "items": items})
    return groups


INTEREST_GROUPS: list[dict] = _build_groups()
GROUP_COUNT = len(INTEREST_GROUPS)
_ITEM_LETTER = {item["id"]: item["letter"] for group in INTEREST_GROUPS for item in group["items"]}
_GROUP_ITEMS = {group["id"]: {item["id"] for item in group["items"]} for group in INTEREST_GROUPS}


def count_choices(choices: dict[str, str]) -> dict[str, int]:
    """Count how many groups chose a statement of each letter. Partial answers are allowed.

    Raises ValueError for an unknown group or for a statement that is not in that group.
    """
    counts = {letter: 0 for letter in LETTERS}
    for group_id, item_id in choices.items():
        if group_id not in _GROUP_ITEMS:
            raise ValueError(f"unknown group: {group_id!r}")
        if item_id not in _GROUP_ITEMS[group_id]:
            raise ValueError(f"statement {item_id!r} does not belong to group {group_id!r}")
        counts[_ITEM_LETTER[item_id]] += 1
    return counts


def raw_shares(counts: dict[str, int]) -> dict[str, float]:
    """Share of the answered groups that chose each letter (all 0 when nothing is answered)."""
    answered = sum(counts.values())
    return {letter: (counts[letter] / answered if answered else 0.0) for letter in LETTERS}


def relative_profile(counts: dict[str, int]) -> dict[str, float]:
    """A 0..1 profile of relative preference, 0.5 meaning "no particular preference".

    A letter chosen exactly as often as chance would predict (answered / 6 times) gets 0.5; each
    extra pick adds 1.5/12 and each missing pick removes as much. Capped to 0..1.
    So a balanced student gets a flat profile and a focused student a spiky one, and the profile
    grows more pronounced as more groups are answered.
    """
    answered = sum(counts.values())
    expected = answered / len(LETTERS)
    return {
        letter: min(1.0, max(0.0, 0.5 + 1.5 * (counts[letter] - expected) / GROUP_COUNT))
        for letter in LETTERS
    }
