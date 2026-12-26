# Konkur Advisor — Plan 2: لایه‌ی داده و اعتبارسنجی (SQLite + CSV) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal (دو هدف هم‌وزن):**
1. **لایه‌ی داده:** از دو فایل CSV (رشته‌ها و معیارها) یک دیتابیس SQLite بساز و آن را به اشیاء `Major` هسته‌ی امتیازدهی (پلن ۱) تبدیل کن.
2. **اعتبارسنجی داده (هدف رسمی پروژه):** هیچ عددی، هیچ کد هالندی و هیچ رتبه‌ی قبولی‌ای به سایت نرسد مگر اینکه (الف) منبع و تاریخ مشخص داشته باشد، (ب) از چک‌های خودکار قالب و منطق بگذرد، (پ) یک آدم واقعاً منبعش را باز کرده و تأییدش کرده باشد. داده‌ی تأییدنشده یا قدیمی هیچ‌وقت «به‌عنوان حقیقت» نمایش داده نمی‌شود.

**Architecture:** پکیج `konkur/data/` با ماژول‌های کوچک: `schema.py` (جدول‌ها)، `csv_import.py` (خواندن CSV و اعتبارسنجی **قالب**)، `validation.py` (اعتبارسنجی **منطق و سازگاری**)، `holland.py` (استخراج کد هالند از شغل‌ها)، `importer.py` (ریختن در دیتابیس)، `staleness.py` (کهنگی)، `repository.py` (ساختن `Major`)، `report.py` (گزارش پوشش تأیید) و `__main__.py` (خط فرمان). هسته‌ی امتیازدهی هیچ وابستگی‌ای به دیتابیس ندارد؛ فقط `repository.py` به آن وصل می‌شود.

**Tech Stack:** Python 3.11+ و فقط کتابخانه‌ی استاندارد (`sqlite3`, `csv`, `argparse`, `pathlib`, `datetime`, `statistics`)، pytest.

**Spec:** `docs/superpowers/specs/2026-10-11-konkur-advisor-design.md`
**Depends on:** Plan 1 (`konkur/models.py`: `Major`, `Metric`, `Market`, `Confidence`).

## اعتبارسنجی داده: دقیقاً چه می‌کنیم

یک صادقانه‌ی مهم: هیچ برنامه‌ای نمی‌تواند **ثابت** کند یک عدد درست است. آنچه می‌توانیم تضمین کنیم این‌هاست: هر عدد قابل ردیابی تا منبعش است؛ عددهای غیرمنطقی و ناسازگار گیر می‌افتند؛ و چیزی که هیچ انسانی تأیید نکرده، به سایت نمی‌رسد. سه لایه داریم:

**لایه‌ی A — قالب (خودکار، Task 2).** ستون‌ها، نوع‌ها، تاریخ واقعی، مقدارهای مجاز، یکتا بودن ردیف‌ها. همه‌ی خطاها با شماره‌ی سطر.

**لایه‌ی B — منطق و سازگاری (خودکار، Task 3).** قاعده‌های زیر؛ **خطا** ایمپورت را متوقف می‌کند و **هشدار** فقط گزارش می‌شود:

| قاعده | نوع |
|---|---|
| `source_type` یکی از `official` (سازمان رسمی/آمار دولتی)، `report` (گزارش یا مقاله‌ی معتبر منتشرشده)، `estimate` (تخمین خودمان یا فرد خبره) است. | خطا |
| برای `official` و `report` پر بودن `source_url` الزامی است. | خطا |
| سطح اطمینان مجاز: `estimate` فقط `low`؛ `report` حداکثر `medium`؛ `official` هر سطحی. | خطا |
| اطمینان `high` فقط با `official` **و** `status=verified`. | خطا |
| `status=verified` یعنی `verified_by` و `verified_date` پر است (و برای رشته‌ها `holland_source` هم پر است). | خطا |
| بازه‌ی منطقی: `unemployment, demand, job_security, difficulty, migration` بین ۰ تا ۱۰۰؛ `duration` (سال) بین ۲ تا ۱۰؛ `income` بزرگ‌تر از صفر. | خطا |
| `date` یا `verified_date` در آینده نباشد. | خطا |
| پرت‌بودن: برای هر (بازار، معیار) با حداقل ۸ مقدار، اگر مقداری بیش از ۴ برابر MAD از میانه فاصله داشته باشد (فقط وقتی MAD > 0). معمولاً یعنی غلط تایپی یا واحد اشتباه. | هشدار |

**لایه‌ی C — تأیید انسانی (روال کار، Task 7).** هر ردیف با `status=draft` شروع می‌شود و فقط با چک‌لیست زیر `verified` می‌شود؛ ردیف `draft` پیش‌فرض وارد دیتابیس سایت **نمی‌شود** (در نتیجه هسته‌ی امتیازدهی آن را «داده‌ی ناموجود با اطمینان کم» می‌بیند، نه عدد معتبر):

1. **منبع را پیدا کن** و `source_type` را تعیین کن. `source_url` را دقیقاً به همان صفحه یا جدول بگذار، و `source` را یک عنوان کوتاه بنویس.
2. **تاریخ داده** (`date`) تاریخ مرجع خودِ داده است، نه روزی که نگاهش کردی.
3. **دوباره منبع را باز کن** و بعد از واردکردن عدد چهار چیز را مقابل صفحه چک کن: خود عدد، واحد، سال، و اینکه مربوط به **همان بازار** (ایران یا خارج) است.
4. **واحد باید بین همه‌ی رشته‌ها یکی باشد** (در `data/README.md` واحد هر معیار نوشته می‌شود).
5. **منبع دوم** برای معیارهایی که احتمالاً وزن بالا می‌گیرند (درآمد و نرخ بیکاری) جستجو کن. اگر دو منبع بیش از ۲۵٪ اختلاف داشتند، سطح اطمینان را یک پله پایین بیاور و در `source` توضیح بده.
6. **سطح اطمینان** را طبق جدول لایه‌ی B بگذار.
7. فقط بعد از اینها `status=verified` و `verified_by` و `verified_date` را پر کن.
8. **بازبینی نمونه‌ای:** از ردیف‌های `verified` حداقل ۱۰٪ (و نه کمتر از ۵ ردیف) را یک نفر دیگر (دوست، معلم) مستقل از روی منبع چک کند. اگر در نمونه غلطی پیدا شد، همه‌ی ردیف‌های همان معیار دوباره چک می‌شوند.

**کد هالند هر رشته** با روال قطعی‌ای که در Task 4 تست می‌شود به دست می‌آید: ۳ تا ۵ شغل مرتبط با رشته را انتخاب کن، کد هالند هر شغل را از O*NET (بخش Interests) بردار، و تابع `derive_holland_code` آن‌ها را ترکیب می‌کند. شغل‌ها و منبع در ستون `holland_source` ثبت می‌شوند. (باید بررسی شود O*NET هنوز در دسترس است و شرایط استفاده‌اش اجازه می‌دهد.)

**رتبه‌ی قبولی** از آمار و نتایج رسمی سازمان سنجش (آخرین سال موجود) گرفته می‌شود و `source_type=official` می‌گیرد؛ اگر پیدا نشد، تخمین است (`estimate`، اطمینان `low`). (باید بررسی شود منبع در دسترس باشد.)

## Global Constraints

- دیتابیس SQLite است. «نسخه‌ی ۱: جدول دستی و ساخت‌یافته (CSV) برای ۱۵ تا ۲۰ رشته، با ستون‌های مقدار، منبع، تاریخ، سطح اطمینان.»
- ضدهدف پروژه: «نمایش عدد کهنه یا بی‌منبع به‌عنوان حقیقت.»
- «داده‌ی قدیمی یا ضعیف با برچسب «اطمینان کم» نشان داده می‌شود و در امتیاز وزن کمتری می‌گیرد.»
- «سایت فقط از دیتابیس می‌خواند»؛ هسته‌ی امتیازدهی بدون وابستگی به وب و دیتابیس می‌ماند.
- «هر منبع پشت یک رابط یکسان»: ورودی این لایه فقط CSV با ستون‌های ثابت است؛ جمع‌کننده‌های بعدی هم باید همین CSV را بسازند.
- ویندوز: مسیرها با `pathlib`؛ CSV را با `encoding="utf-8-sig"` بخوان (اکسل فارسی با BOM ذخیره می‌کند).
- کلیدها و شناسه‌ها انگلیسی‌اند، نام رشته‌ها (`name_fa`) فارسی.

## فرمت CSV (قرارداد این لایه)

`data/majors.csv` — ستون‌ها:
`id,name_fa,holland_code,holland_source,cutoff_rank,cutoff_source,cutoff_date,status,verified_by,verified_date`
- `cutoff_rank` عدد صحیح مثبت یا خالی (اگر پر است، `cutoff_source` و `cutoff_date` هم پر باشند). `status` یکی از `draft | verified` و برای **کل ردیف رشته** (کد هالند و رتبه‌ی قبولی) است.

`data/metrics.csv` — ستون‌ها:
`major_id,market,metric,value,source_type,source,source_url,date,confidence,status,verified_by,verified_date`
- `market`: `iran | abroad`؛ `metric`: یکی از `income, unemployment, demand, job_security, difficulty, duration, migration`؛ `confidence`: `high | medium | low`؛ تاریخ‌ها `YYYY-MM-DD`.

## Review Focus

1. فایل CSV ذخیره‌شده با اکسل (BOM و متن فارسی) بدون خطا خوانده می‌شود؛ نام ستون اول نباید `\ufeffid` شود. (Task 2)
2. چند خطا در یک فایل **با هم** و با شماره‌ی سطر گزارش می‌شوند، و ایمپورتِ ناموفق دیتای قبلی دیتابیس را دست‌نخورده می‌گذارد. (Task 2 و Task 5)
3. اطمینان `high` نمی‌تواند از در پشتی وارد شود: با `report`/`estimate` یا با `draft` هم در `validation.py` خطاست و هم دیتابیس خودش رد می‌کند. (Task 1 و Task 3)
4. ردیف `draft` (رشته یا معیار) به‌طور پیش‌فرض وارد دیتابیس نمی‌شود؛ رشته‌ی `draft` که وارد نشود، اصلاً به سایت نمی‌رسد. (Task 5)
5. مرز کهنگی دقیقاً ۷۳۰ روز کهنه نیست و ۷۳۱ روز کهنه است؛ و رشته‌ی بدون رتبه‌ی قبولی بی‌صدا «دست‌یافتنی» حساب نمی‌شود (`load_majors` با اسم رشته خطا می‌دهد). (Task 6)

---

### Task 1: طرح دیتابیس (schema)

**Files:**
- Create: `konkur/data/__init__.py`, `konkur/data/schema.py`; Test: `tests/data/test_schema.py` (و `tests/data/__init__.py` خالی)

**Interfaces:**
- Produces:
  - `connect(path: str | Path) -> sqlite3.Connection` — `row_factory = sqlite3.Row` و `PRAGMA foreign_keys = ON`؛ `":memory:"` هم کار می‌کند.
  - `init_db(conn) -> None` — جدول‌ها را می‌سازد اگر نبودند (چندبار صدا زدن بی‌خطر است).
  - جدول `majors(id TEXT PRIMARY KEY, name_fa TEXT NOT NULL, holland_code TEXT NOT NULL, holland_source TEXT, cutoff_rank INTEGER, cutoff_source TEXT, cutoff_date TEXT, status TEXT NOT NULL CHECK(status IN ('draft','verified')), verified_by TEXT, verified_date TEXT)` به‌علاوه‌ی `CHECK(status='draft' OR (length(verified_by) > 0 AND verified_date IS NOT NULL))`.
  - جدول `metrics(major_id TEXT NOT NULL REFERENCES majors(id) ON DELETE CASCADE, market TEXT NOT NULL CHECK(market IN ('iran','abroad')), metric TEXT NOT NULL, value REAL NOT NULL, source_type TEXT NOT NULL CHECK(source_type IN ('official','report','estimate')), source TEXT NOT NULL CHECK(length(source) > 0), source_url TEXT, date TEXT NOT NULL, confidence TEXT NOT NULL CHECK(confidence IN ('high','medium','low')), status TEXT NOT NULL CHECK(status IN ('draft','verified')), verified_by TEXT, verified_date TEXT, PRIMARY KEY (major_id, market, metric))` با این CHECKهای اضافه: `source_type='estimate' OR length(source_url) > 0`؛ `status='draft' OR (length(verified_by) > 0 AND verified_date IS NOT NULL)`؛ `confidence <> 'high' OR (source_type='official' AND status='verified')`.

- [ ] **Step 1: تست‌های شکست‌خورده** (`tests/data/test_schema.py`) با fixture ‏`conn` (دیتابیس درون‌حافظه + `init_db`) و helper ‏`add_major(c, major_id="ce")`:
  - `test_init_db_is_idempotent`: دوبار `init_db` بدون خطا؛ جدول‌های `majors` و `metrics` هستند.
  - `test_metric_requires_existing_major`: درج بدون رشته → `sqlite3.IntegrityError`.
  - `test_metric_rejects_empty_source`.
  - `test_metric_rejects_bad_confidence` (مثلاً `"great"`).
  - `test_official_or_report_requires_url`: `source_type='official'` با `source_url` خالی → خطا؛ `estimate` بدون URL مجاز است.
  - `test_high_confidence_requires_official_and_verified` (Review Focus 3): `high` با `report`، با `estimate` و با `draft` هر کدام `IntegrityError`؛ `high` + `official` + `verified` (با `verified_by` و `verified_date`) مجاز است.
  - `test_verified_requires_verifier`: `status='verified'` بدون `verified_by` → خطا.
- [ ] **Step 2:** `python -m pytest tests/data/test_schema.py -v` → انتظار: FAIL (`ModuleNotFoundError: konkur.data`).
- [ ] **Step 3:** پیاده‌سازی `schema.py` (متغیر `SCHEMA_SQL` و دو تابع).
- [ ] **Step 4:** `python -m pytest -v` (کل پروژه) → همه PASS.
- [ ] **Step 5:** `git commit -m "feat: sqlite schema with verification and confidence constraints"`

### Task 2: خواندن CSV و اعتبارسنجی قالب (لایه‌ی A)

**Files:**
- Create: `konkur/data/csv_import.py`; Test: `tests/data/test_csv_import.py`

**Interfaces:**
- Produces:
  - `class DataValidationError(Exception)` با `errors: list[str]`؛ هر خطا با `row N:` شروع می‌شود (سطر ۱ = سرستون).
  - `@dataclass(frozen=True) MajorRow(id, name_fa, holland_code, holland_source, cutoff_rank: int | None, cutoff_source, cutoff_date, status, verified_by, verified_date)`
  - `@dataclass(frozen=True) MetricRow(major_id, market, metric, value: float, source_type, source, source_url, date, confidence, status, verified_by, verified_date)`
  - `KNOWN_METRICS: frozenset[str]` = `{income, unemployment, demand, job_security, difficulty, duration, migration}`
  - `parse_majors_csv(path: Path) -> list[MajorRow]` و `parse_metrics_csv(path: Path, known_major_ids: set[str]) -> list[MetricRow]`

قواعد (همه‌ی خطاها جمع می‌شوند و در پایان یک‌جا بالا می‌آیند):
- رشته‌ها: `id` غیرخالی و یکتا؛ `name_fa` غیرخالی؛ `holland_code` دقیقاً ۳ حرف **متفاوت** از `RIASEC`؛ `cutoff_rank` خالی یا عدد صحیح مثبت (و اگر پر است، `cutoff_source` و `cutoff_date` پر و معتبر)؛ `status` در `draft|verified`؛ تاریخ‌ها (اگر پر باشند) واقعی با قالب `YYYY-MM-DD`.
- معیارها: `major_id` در `known_major_ids`؛ `market`، `metric`، `source_type`، `confidence`، `status` در مجموعه‌ی مجاز؛ `value` عدد؛ `source` غیرخالی؛ `date` تاریخ واقعی؛ ترکیب `(major_id, market, metric)` تکراری نباشد.

- [ ] **Step 1: تست‌های شکست‌خورده** (با `tmp_path` و helper ‏`write_csv(path, text)` که با `utf-8-sig` می‌نویسد):
  - `test_parse_valid_majors_and_metrics`: اشیاء درست با نوع‌های درست.
  - `test_bom_and_persian_text_are_read` (Review Focus 1): فایل با BOM و `name_fa="مهندسی کامپیوتر"` → `rows[0].id == "ce"` و نام دست‌نخورده.
  - `test_blank_cutoff_is_allowed`: `cutoff_rank` خالی → `None`.
  - `test_bad_holland_code_rejected`: `"XYZ"`، `"IR"` و `"IIR"` هر سه خطا.
  - `test_duplicate_major_id_rejected`.
  - `test_cutoff_without_source_rejected`.
  - `test_metric_without_source_rejected` (ضدهدف «عدد بی‌منبع»).
  - `test_invalid_date_rejected`: `2026-13-40` و `26/1/1`.
  - `test_unknown_enum_values_rejected`: `market`، `metric`، `source_type`، `confidence`، `status` ناشناخته.
  - `test_metric_for_unknown_major_rejected` و `test_duplicate_metric_row_rejected`.
  - `test_all_errors_reported_together_with_row_numbers` (Review Focus 2): دو سطر بد → `len(err.errors) == 2` و شماره‌ی سطرهای درست در متن‌ها.
- [ ] **Step 2:** FAIL. **Step 3:** پیاده‌سازی. **Step 4:** `python -m pytest -v` → همه PASS. **Step 5:** `git commit -m "feat: CSV parsing with format validation"`

### Task 3: اعتبارسنجی منطق و سازگاری (لایه‌ی B)

**Files:**
- Create: `konkur/data/validation.py`; Test: `tests/data/test_validation.py`

**Interfaces:**
- Consumes: `MajorRow`, `MetricRow`, `DataValidationError`، `KNOWN_METRICS`.
- Produces:
  - `@dataclass(frozen=True) ValidationReport(errors: list[str], warnings: list[str])`
  - `check_rows(majors: list[MajorRow], metrics: list[MetricRow], today: date) -> ValidationReport` — همه‌ی قاعده‌های جدول لایه‌ی B؛ هیچ استثنایی پرتاب نمی‌کند، فقط گزارش می‌دهد.
  - ثابت‌ها: `VALUE_RANGES: dict[str, tuple[float, float]]` (`income` بازه ندارد جز > ۰)، `OUTLIER_MAD_FACTOR = 4`، `OUTLIER_MIN_VALUES = 8`.

- [ ] **Step 1: تست‌ها** (با helperهای ساخت `MajorRow` و `MetricRow` پیش‌فرض معتبر، و `today=date(2026,10,18)`):
  - `test_valid_rows_have_no_errors`
  - `test_url_required_for_official_and_report`؛ و `estimate` بدون URL مجاز است.
  - `test_confidence_ceiling_by_source_type`: `estimate`+`medium` خطا؛ `report`+`high` خطا؛ `report`+`medium` مجاز.
  - `test_high_requires_official_and_verified` (Review Focus 3): `official`+`high`+`draft` خطا.
  - `test_verified_requires_verifier`: برای معیار و برای رشته؛ برای رشته‌ی `verified` خالی بودن `holland_source` هم خطا.
  - `test_value_ranges`: `unemployment=120` خطا، `duration=1` خطا، `income=0` خطا، `income=5` مجاز.
  - `test_future_dates_rejected`: `date` و `verified_date` در آینده.
  - `test_outlier_is_warning_not_error`: ۱۰ مقدار نزدیک به هم و یکی ۱۰ برابر بزرگ‌تر → یک هشدار و صفر خطا.
  - `test_no_outlier_check_with_few_values_or_zero_mad`: کمتر از ۸ مقدار، یا همه‌ی مقدارها برابر → هشدار نمی‌دهد.
- [ ] **Step 2:** FAIL. **Step 3:** پیاده‌سازی. **Step 4:** PASS کل suite. **Step 5:** `git commit -m "feat: semantic validation of data (confidence rules, ranges, outliers)"`

### Task 4: استخراج کد هالند از شغل‌ها

**Files:**
- Create: `konkur/data/holland.py`; Test: `tests/data/test_holland.py`

**Interfaces:**
- Produces: `derive_holland_code(occupation_codes: list[str]) -> str` — هر شغل یک کد ۳حرفی هالند دارد. حرف‌های هر کد وزن ۳، ۲، ۱ می‌گیرند و برای هر حرف جمع می‌شوند؛ سه حرف با بیشترین جمع، به ترتیب نزولی، کد رشته است. تساوی بر اساس ترتیب `"RIASEC"` شکسته می‌شود (حرفی که زودتر در این رشته می‌آید برنده است). لیست خالی، کد با طول غیر ۳، حرف ناشناخته یا حرف تکراری داخل یک کد → `ValueError`.

- [ ] **Step 1: تست‌ها:**
  - `test_single_occupation_returns_its_code`: `["IRC"] → "IRC"`.
  - `test_identical_occupations_return_same_code`: `["IRC", "IRC"] → "IRC"`.
  - `test_weighted_combination`: `["IRC", "RIE"] → "RIE"` (R و I هر دو ۵، با شکستن تساوی R اول؛ E و C هر دو ۱ و E زودتر می‌آید).
  - `test_majority_wins`: `["IRC", "IRC", "ASE"]` با مقدار قابل محاسبه‌ی دستی که کد حاصل را قطعی می‌کند (در تست محاسبه‌ی دستی را در کامنت بنویس).
  - `test_invalid_inputs_raise`: لیست خالی، `"IR"`, `"XYZ"`, `"IIR"`.
- [ ] **Step 2:** FAIL. **Step 3:** پیاده‌سازی. **Step 4:** PASS. **Step 5:** `git commit -m "feat: derive Holland code from related occupations"`

### Task 5: ایمپورت به دیتابیس و خط فرمان

**Files:**
- Create: `konkur/data/importer.py`, `konkur/data/__main__.py`; Test: `tests/data/test_importer.py`

**Interfaces:**
- Consumes: `connect`, `init_db`, `parse_majors_csv`, `parse_metrics_csv`, `check_rows`, `DataValidationError`.
- Produces:
  - `@dataclass(frozen=True) ImportSummary(majors: int, metrics: int, skipped_draft_majors: int, skipped_draft_metrics: int, warnings: list[str])`
  - `import_data(conn, majors_path: Path, metrics_path: Path, today: date, include_draft: bool = False) -> ImportSummary` — اول هر دو فایل را می‌خواند و `check_rows` را اجرا می‌کند؛ اگر هر خطایی بود `DataValidationError` با **همه‌ی خطاها** و دیتابیس دست‌نخورده. در غیر این صورت، در **یک تراکنش** داده‌ی قبلی را پاک می‌کند و فقط ردیف‌های `verified` را درج می‌کند (اگر `include_draft=True` همه‌ی ردیف‌ها)؛ معیارهای رشته‌ی `draft` که وارد نشده هم وارد نمی‌شوند.
  - خط فرمان: `python -m konkur.data import --majors data/majors.csv --metrics data/metrics.csv --db data/konkur.db [--include-draft]`؛ خلاصه و هشدارها را چاپ می‌کند و در صورت خطا همه‌ی خطاها را چاپ و با کد خروج ۱ تمام می‌شود. (`--include-draft` فقط برای توسعه است و در خروجی صریحاً هشدار می‌دهد.)

- [ ] **Step 1: تست‌ها:**
  - `test_import_inserts_verified_rows_only` (Review Focus 4): ترکیبی از ردیف‌های `verified` و `draft` → فقط `verified`ها در دیتابیس، و شمارنده‌های `skipped_*` درست.
  - `test_draft_major_excludes_its_metrics`: رشته‌ی `draft` و معیارهایش وارد نمی‌شود.
  - `test_include_draft_flag_imports_everything`.
  - `test_import_twice_does_not_duplicate`.
  - `test_failed_import_keeps_previous_data` (Review Focus 2): ایمپورت معتبر، بعد فایل خراب (خطای قالب یا منطق) → `DataValidationError` و دیتای اول سر جایش.
  - `test_semantic_error_blocks_import`: ردیف `high` + `estimate` → ایمپورت متوقف.
  - `test_warnings_are_returned_not_raised`: پرت‌بودن در `summary.warnings` می‌آید.
- [ ] **Step 2:** FAIL. **Step 3:** پیاده‌سازی. **Step 4:** PASS کل suite. **Step 5:** `git commit -m "feat: transactional import that never admits unverified data"`

### Task 6: کهنگی داده و ساختن `Major` از دیتابیس

**Files:**
- Create: `konkur/data/staleness.py`, `konkur/data/repository.py`; Test: `tests/data/test_staleness.py`, `tests/data/test_repository.py`

**Interfaces:**
- Consumes: `Major`, `Metric`, `Confidence` از `konkur/models.py`.
- Produces:
  - `STALE_AFTER_DAYS = 730`
  - `effective_confidence(confidence: Confidence, date_iso: str, today: date) -> Confidence` — اگر عمر داده **بیشتر از** `STALE_AFTER_DAYS` باشد یک سطح پایین می‌آید (`high→medium`، `medium→low`، `low` ثابت)؛ اگر بیشتر از `2 × STALE_AFTER_DAYS` باشد همیشه `low`.
  - `load_majors(conn, today: date) -> list[Major]` — به ترتیب `id`؛ `metrics` هر رشته شامل هر دو کلید `"iran"` و `"abroad"` (خالی اگر داده نیست)؛ اطمینان هر معیار با `effective_confidence`. اگر رشته‌ای `cutoff_rank` ندارد، `ValueError` با فهرست اسم آن رشته‌ها.

- [ ] **Step 1: تست‌ها:**
  - `test_fresh_data_keeps_confidence`
  - `test_stale_boundary` (Review Focus 5): با `today=date(2026,10,18)`: ۷۳۰ روز پیش با `high` → `high`؛ ۷۳۱ روز پیش → `medium`.
  - `test_stale_drops_one_level_and_low_stays_low` و `test_very_old_data_is_low` (بیش از ۱۴۶۰ روز → `low`).
  - `test_load_majors_roundtrip`: `metrics["iran"]["income"].value`, `.source`, `.date` درست.
  - `test_load_majors_applies_staleness`
  - `test_load_majors_includes_both_markets_even_if_empty`
  - `test_load_majors_fails_loudly_without_cutoff`: `pytest.raises(ValueError, match="ce")`.
  - `test_load_majors_sorted_by_id`
  - تست یکپارچگی: خروجی `load_majors` مستقیم به `score_majors` (پلن ۱) داده شود و نتیجه‌ی معتبر بدهد.
- [ ] **Step 2:** FAIL. **Step 3:** پیاده‌سازی. **Step 4:** PASS. **Step 5:** `git commit -m "feat: staleness-aware repository that builds Major objects"`

### Task 7: گزارش پوشش تأیید، فایل‌های اولیه و چک‌لیست

**Files:**
- Create: `konkur/data/report.py`; Test: `tests/data/test_report.py`
- Create: `data/majors.csv`, `data/metrics.csv` (فقط سرستون)، `data/README.md`
- Modify: `konkur/data/__main__.py` (زیرفرمان `report`)

**Interfaces:**
- Consumes: `MajorRow`, `MetricRow`.
- Produces:
  - `@dataclass(frozen=True) Coverage(total_cells: int, verified_cells: int, draft_cells: int, missing: list[str], stale: list[str], low_confidence: list[str])`
  - `build_report(majors: list[MajorRow], metrics: list[MetricRow], required_metrics: list[str], today: date, markets: tuple[str, ...] = ("iran", "abroad")) -> Coverage` — هر «سلول» یک ترکیب (رشته، بازار، معیار) است. `missing`: سلول‌های بدون ردیف (مثل `"ce / iran / income"`) به‌علاوه‌ی `"ce / cutoff_rank"` و `"ce / holland (draft)"` برای رشته‌ی تأییدنشده؛ `stale`: ردیف‌های `verified` که عمرشان بیشتر از `STALE_AFTER_DAYS` است؛ `low_confidence`: ردیف‌هایی با اطمینان مؤثر `low`. همه‌ی فهرست‌ها مرتب.
  - خط فرمان: `python -m konkur.data report --majors data/majors.csv --metrics data/metrics.csv` که خلاصه‌ی درصد پوشش تأییدشده و سه فهرست را چاپ می‌کند.

- [ ] **Step 1: تست‌ها:** یک رشته با یک معیار `verified` → `missing` دقیقاً بقیه‌ی ترکیب‌ها؛ داده‌ی کاملاً تأییدشده → `missing` خالی و `verified_cells == total_cells`؛ ردیف `draft` در `draft_cells` شمرده می‌شود و در `verified_cells` نه؛ ردیف ۷۳۱ روزه در `stale`؛ رشته‌ی بدون `cutoff_rank` خط `cutoff_rank` در `missing` می‌دهد.
- [ ] **Step 2–4:** FAIL، پیاده‌سازی، PASS کل suite.
- [ ] **Step 5:** ساخت `data/majors.csv` با همین ۲۰ رشته (همه `status=draft`، رتبه‌ی قبولی خالی)، `data/metrics.csv` فقط با سرستون، و `data/README.md` که این‌ها را می‌نویسد: قرارداد CSV، واحد هر معیار، جدول اطمینان، و **چک‌لیست ۸ مرحله‌ی لایه‌ی C همین‌طور که در این پلن آمده**. بعد `python -m konkur.data import ...` و `python -m konkur.data report ...` را اجرا کن؛ گزارش باید نشان بدهد که همه‌چیز هنوز تأییدنشده است (این درست است).
- [ ] **Step 6:** `git commit -m "feat: verification coverage report and seed major list"`

**فهرست اولیه‌ی ۲۰ رشته** (همه `draft`؛ کدهای هالند حدس اولیه‌ی من‌اند و باید طبق Task 4 از روی شغل‌ها دوباره به دست بیایند و تأیید شوند):

| id | رشته | کد | id | رشته | کد |
|---|---|---|---|---|---|
| ce | مهندسی کامپیوتر | IRC | mining | مهندسی معدن | RIE |
| cs | علوم کامپیوتر | IRC | ae | مهندسی هوافضا | IRC |
| ee | مهندسی برق | IRC | bme | مهندسی پزشکی (بیوالکتریک) | IRS |
| me | مهندسی مکانیک | RIC | polymer | مهندسی پلیمر | IRC |
| civil | مهندسی عمران | RIE | nuclear | مهندسی هسته‌ای | IRC |
| ie | مهندسی صنایع | ECI | geomatics | مهندسی نقشه‌برداری | RIC |
| chem | مهندسی شیمی | IRC | arch | معماری | AIR |
| mat | مهندسی مواد و متالورژی | IRC | urban | شهرسازی | AES |
| petro | مهندسی نفت | RIE | math | ریاضیات و کاربردها | IAC |
| stats | آمار | ICR | phys | فیزیک | IRA |

## یادداشت‌ها (برای پلن‌های بعد؛ در این پلن کاری با آن‌ها نداریم)

- **سایت:** باید برای هر عدد منبع، تاریخ و اطمینان را نشان بدهد و برای داده‌ی ناموجود صادقانه بگوید «داده‌ی تأییدشده نداریم».
- **فرانت‌اند `رهیاب.html`:** ۶ ویژگی خودش (ریاضی، سخت‌افزار، هوش مصنوعی، ساخت، علم پایه، سیستم) را دارد، نه RIASEC؛ ورودی «سهمیه» دارد؛ برچسب‌های مطمئن/هدف/رویایی دارد؛ و رتبه‌ی قبولی چند دانشگاه را نشان می‌دهد. در پلن سایت تصمیم می‌گیریم هر کدام چطور به هسته‌ی ما وصل شود.
- **برق:** فرانت آن را به «الکترونیک» و «کنترل» تقسیم کرده؛ فهرست ما یک «برق» دارد.
- **جمع‌کننده‌ها** (جابویژن و منابع دیگر) فقط باید CSV با همین قرارداد بسازند، و خروجی‌شان هم `draft` است تا آدم تأییدش کند.
- **نگاشت رشته به شغل:** سخت‌ترین بخش داده است (در طرح اصلی). Task 4 فقط کد هالند را از شغل‌ها می‌گیرد؛ جدول کامل نگاشت پلن جدا می‌خواهد.
