# Rahyab (رهیاب): a Konkur major advisor

**English** · [فارسی](README.fa.md)

Rahyab helps Iranian students in the **mathematics and engineering track** compare university majors. The student takes a short interest test, rates the school subjects they like, sets how much each factor matters to them (income, job market, difficulty, study length, migration…) and enters their Konkur rank. The site then ranks the majors, explains **why** each one ranks where it does, shows related jobs, the universities the student's rank can reach, and the **source, date and confidence of every number**.

> **Status: a working prototype.** The scoring engine, API and interface are complete and tested (500+ automated tests). The **data is not finished**: some of it is real and sourced (O\*NET profiles, Jobvision salaries, a few BLS values), part of it is still demo data that the site labels as such, and only rows that a person has checked against their source are marked `verified`. The two tests (interests, subjects) are experimental and not scientifically validated. See [Limitations](#limitations-and-roadmap).

It is a **decision aid, not a decision maker**.

## Contents
[What it does](#what-it-does) · [How the scoring works](#how-the-scoring-works) · [Data and verification](#data-and-verification) · [Quick start](#quick-start) · [Optional video step](#optional-video-step) · [Data tools](#data-tools) · [Project structure](#project-structure) · [Principles](#principles) · [Limitations and roadmap](#limitations-and-roadmap) · [Built with](#built-with) · [Credits and license](#credits-and-license)

## What it does

The student goes through these steps (all in Persian, right-to-left):

1. **Interest test (Holland / RIASEC).** Twelve groups of six statements, one per Holland type; the student picks the one that fits best. Because a choice is forced, "agree with everything" is impossible. The result is drawn as a six-axis radar chart.
2. **Subjects.** The student rates 12 subject areas (mathematics, physics, chemistry, computers and electronics, mechanics…). Interests tell you the *family* of majors; subjects separate close majors such as computer, electrical and chemical engineering.
3. **Priorities.** Live sliders for interest, subject fit, income, unemployment, demand, job security, difficulty, study length and migration potential. The weights always total 100%.
4. **Rank.** Majors the rank cannot reach are labelled, not hidden.
5. **Video (optional, for fun).** Persian speech-to-text and a playful face comparison. It has **no effect** on recommendations.
6. **Results.** A ranked list with reasons, an honest verdict, fit labels, related jobs, reachable universities, and sources.

**The verdict is deliberately honest.** It says one of:
- **clear**: one major is clearly first;
- **close**: two or three majors are almost tied;
- **fragile**: the top choice changes after a small change of weights;
- **poor fit**: the student has clear interests but even the best reachable major fits badly. The tool covers only this track and says so instead of guessing;
- **none**: nothing is reachable with the given rank.

Iran and abroad markets are scored separately. There are no accounts and nothing a student enters is stored.

## How the scoring works

For each major: `score = Σ weight × confidence factor × normalized value`.

- **Normalization.** Every metric is rescaled to 0–1 across the candidate majors, so different units can be added.
- **Weights.** Chosen by the student and renormalized to sum to 1. Correlated metrics (unemployment, demand, job security) are damped by `1/√k` so one idea is not counted three times. Whether *difficulty* is good or bad comes from the student's own answer ("do you want a challenging major?").
- **Confidence.** High / medium / low data counts for 1.0 / 0.8 / 0.5. Data older than two years drops one level; older than four years becomes low.
- **Interest and subject fit.** The *shape* of the student's profile is compared with each major's profile (a correlation over the six Holland scores, or the twelve subject areas). A flat profile (no preference, or "yes" to everything) gives exactly 0.5 for every major, so it changes no ranking. Weak preferences are pulled toward 0.5.
- **Rank.** Reachable majors come first; ties are broken by id; a gap below 0.03 between the top majors is reported as a close call.
- **Stability.** Every weight is nudged ±20% and the ranking is recomputed; if the top major changes, the result is flagged as fragile.

## Data and verification

**Sources**

| Data | Source | Terms |
|---|---|---|
| Interest and knowledge profiles of majors | O\*NET 31.0 database (U.S. Dept. of Labor), averaged over occupations mapped to each major | CC BY 4.0 |
| Iran income | Jobvision "Salary and Wages Report 1405" (a survey of 100,000+ participants, self-reported) | cited with page numbers; the report itself is not redistributed |
| Abroad income and demand | BLS Occupational Outlook Handbook (pilot rows) | U.S. government data |
| Universities, cutoff ranks, unemployment and others | **no verified source yet** (demo data in `--demo` mode) | n/a |

**Rules that protect the user**

- Every number has a **source, a date and a confidence level**, shown on the site.
- Data enters as `draft` and becomes `verified` only after a person re-checks the source (8-step checklist in [`data/README.md`](data/README.md); guide in [`docs/verifying-data.md`](docs/verifying-data.md)). Only verified rows reach the site unless you explicitly ask for drafts.
- Three validation layers: **format** (CSV structure), **semantic** (source types, confidence ceilings, ranges, future dates, outliers) and **human** (the verification step). The same rules are enforced again by the database (`CHECK` constraints), and the site opens the database read-only.
- The Jobvision numbers are a survey of job-site users, not a random sample, in nominal 1404 toman; majors that rely on the software "Junior" ladder get **low confidence** because that ladder is not comparable with the others. Details in [`docs/data-sources.md`](docs/data-sources.md).

## Quick start

Requires Python 3.11+. On Windows PowerShell:

```
python -m pip install -r requirements.txt
python -m pytest -q
python -m konkur.web --demo
```

Open `http://127.0.0.1:8000`. `--demo` loads clearly labelled **synthetic** data so you can try the whole interface (the site refuses to start in demo mode on a real database, and the other way round).

**Real-data mode** (it stays empty until rows are verified):

```
python -m konkur.data import --majors data/majors.csv --metrics data/metrics.csv --db data/konkur.db
python -m konkur.data report --majors data/majors.csv --metrics data/metrics.csv
python -m konkur.web --db data/konkur.db
```

## Optional video step

Everything else works without it. It needs `ffmpeg` and a few extra libraries (numpy, OpenCV, either Vosk or faster-whisper, and a face-comparison library). If they are missing, the page shows a "not ready" notice and the rest of the flow is unaffected.

Settings are environment variables. In PowerShell:

```
$env:KONKUR_STT = "vosk"
$env:KONKUR_VOSK_MODEL = "C:\models\vosk-model-small-fa-0.42"
python -m konkur.web --demo
```

| Variable | Meaning | Default |
|---|---|---|
| `KONKUR_STT` | `vosk` or `whisper` | `vosk` if a Vosk model is set, else `whisper` |
| `KONKUR_VOSK_MODEL` | folder of an unzipped Persian Vosk model | none |
| `KONKUR_WHISPER_MODEL` | faster-whisper model (`small`/`medium` on weak PCs) | `large-v3-turbo` |
| `KONKUR_WHISPER_DEVICE` | `cpu` / `cuda` / `auto` | `auto` |
| `KONKUR_WHISPER_COMPUTE` | `int8` / `float16` / `auto` | `auto` |
| `KONKUR_MAX_VIDEO_SECONDS` | maximum video length | 90 |

**Privacy.** The video is processed in a temporary folder that is deleted when the request ends; the video, audio, frames, face vectors and transcript are never saved or logged. Maximum upload 40 MB. The student must give explicit consent before recording. Processing happens on the computer that runs the server, so **do not enable this on a public server** without a proper consent and privacy policy. A reference face database, if you build one, must never be published and must contain only people who agreed.

## Data tools

| Task | Command |
|---|---|
| Interest profiles of majors from O\*NET | `python -m konkur.data.onet --interests <15_career_interest_types.sql> --mapping data/major_occupations.csv --out data/major_profiles.csv --onet-version 31.0` |
| Knowledge profiles from O\*NET | `python -m konkur.data.onet_knowledge --knowledge <22_knowledge.sql> --reference <01_content_model_reference.sql> --mapping data/major_occupations.csv --out data/major_knowledge.csv --onet-version 31.0` |
| Store the profiles (after the main import) | `python -m konkur.data.profiles_import` and `python -m konkur.data.knowledge_import` |
| Extract Jobvision salary slides from the PDF | `python -m konkur.data.jobvision_pdf --pdf <report.pdf> --out data/jobvision_salaries.csv` |
| Build the Iran income rows | `python -m konkur.data.jobvision --salaries … --mapping data/major_jobvision.csv --metrics data/metrics.csv` |
| Verification sheet for one major | `python -m konkur.data.jobvision --salaries … --mapping … --explain ee` |

The O\*NET database and the Jobvision PDF are not part of this repository; download them from their publishers into `data/raw/`.

## Project structure

| Path | Contents |
|---|---|
| `konkur/` | The scoring core as pure functions: models, normalization, interest and subject matching, reachability, weights, scoring, stability |
| `konkur/data/` | SQLite schema, CSV import and validation, staleness, repository, O\*NET and Jobvision importers, report |
| `konkur/web/` | FastAPI site, JSON API, optional video route, demo data, and the front end in `static/` (self-hosted fonts, no external requests) |
| `data/` | Majors, metrics and mapping CSVs, and the verification checklist |
| `docs/` | Data sources, verification guide, manual QA checklist, design plans (`docs/superpowers/plans/`) |
| `tests/` | 500+ automated tests |

## Principles

- **Never recommend wrongly with confidence.** If the evidence is weak, say so.
- **No unsourced numbers.** Every value is traceable; the site shows where it came from.
- **No user data.** No accounts, no storage of answers, no external servers, no tracking.
- **Test first.** Each piece was written test-first, and browser journeys were simulated end to end.
- **Be honest about what is demo.** Demo data is marked in the data itself and on every page.

## Limitations and roadmap

- Part of the data is still demo; most real rows are `draft` until verified. Cutoff ranks and per-university admissions have no verified source yet.
- Unemployment, demand, job security, difficulty and migration still need sources (BLS tables for abroad; for Iran, official statistics are only published for broad fields of study, so Iran values will be approximate group-level figures).
- The interest and subject tests are experimental and should be replaced by validated instruments (for example the O\*NET Interest Profiler, subject to its terms and a proper Persian translation).
- The major → occupation mapping is a documented human judgement and needs expert review.
- Only 20 majors of the mathematics and engineering track are modelled, and the demo shows 10.
- The Jobvision figures come from a job site's users, in nominal 1404 toman, and are only meaningful for comparing majors with each other.

Next steps: finish verification, import BLS and Sanjesh data, add the remaining majors, validate the tests, and test with real students.

## Built with

Python 3.11, FastAPI, SQLite, pytest, and plain HTML/CSS/JavaScript.  The design decisions, execution, review and data verification are the author's.

## Credits and license

- This product includes information from the **O\*NET Database** by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), used under CC BY 4.0. O\*NET® is a trademark of USDOL/ETA; the data was modified, and USDOL/ETA has not approved these modifications. Full notices, including Jobvision, BLS and the fonts (Vazirmatn, Lalezar, SIL OFL 1.1), are in [`NOTICE.md`](NOTICE.md).
- The structure of the forced-choice interest test was inspired by a test shared by the author; all Persian statements were written for this project.

**License: GNU Affero General Public License v3.0 (AGPL-3.0).** Copyright (C) 2026 AradRj99. You may use, study, modify and redistribute this code under the terms of the AGPL (see [`LICENSE`](LICENSE)). In particular, if you run a modified version of it as a network service (a website), you must offer the complete source code of your version to its users under the same license. Third-party data, fonts and the Jobvision report keep their own terms (see [`NOTICE.md`](NOTICE.md)); the AGPL applies to the code and the original content of this project, not to those.

--------------------------------------------------------------------------
# رهیاب: مشاور انتخاب رشته‌ی کنکور

[English](README.md) · **فارسی**

«رهیاب» به دانش‌آموزان **گروه ریاضی و فنی** کمک می‌کند رشته‌های دانشگاهی را با هم مقایسه کنند. دانش‌آموز یک تست رغبت کوتاه می‌دهد، می‌گوید کدام درس‌ها را بیشتر دوست دارد، با اسلایدر مشخص می‌کند هر عامل (درآمد، بازار کار، سختی، مدت تحصیل، مهاجرت و …) برایش چقدر مهم است و رتبه‌ی کنکورش را وارد می‌کند. سایت رشته‌ها را رتبه‌بندی می‌کند، **دلیل** هر جایگاه را می‌گوید، شغل‌های مرتبط و دانشگاه‌هایی که رتبه‌اش می‌رسد را نشان می‌دهد و برای **هر عدد منبع، تاریخ و سطح اطمینان** می‌آورد.

> **وضعیت: نمونه‌ی اولیه‌ی کارا.** هسته‌ی امتیازدهی، API و رابط کاربری کامل و تست‌شده‌اند (بیش از ۵۰۰ تست خودکار). **داده هنوز تمام نشده است:** بخشی واقعی و دارای منبع است (پروفایل‌های O\*NET، حقوق جاب‌ویژن، چند عدد BLS)، بخشی هنوز داده‌ی نمایشی است که سایت آن را صریحاً علامت می‌زند، و فقط ردیف‌هایی که یک نفر با منبعشان تطبیق داده `verified` شده‌اند. دو تست رغبت و درس‌ها آزمایشی‌اند و اعتبار علمی ندارند. بخش [محدودیت‌ها](#محدودیتها-و-برنامه) را ببین.

این ابزار **کمک‌تصمیم‌گیر است، نه تصمیم‌گیرنده**.

## فهرست
[چه کار می‌کند](#چه-کار-میکند) · [امتیازدهی چطور کار می‌کند](#امتیازدهی-چطور-کار-میکند) · [داده و تأیید](#داده-و-تأیید) · [شروع سریع](#شروع-سریع) · [مرحله‌ی ویدیو](#مرحلهی-ویدیو-اختیاری) · [ابزارهای داده](#ابزارهای-داده) · [ساختار پروژه](#ساختار-پروژه) · [اصول](#اصول-پروژه) · [محدودیت‌ها](#محدودیتها-و-برنامه) · [ساخته‌شده با](#ساختهشده-با) · [منابع و مجوز](#منابع-و-مجوز)

## چه کار می‌کند

دانش‌آموز این مراحل را می‌رود (همه به فارسی و راست‌به‌چپ):

۱. **تست رغبت (هالند / RIASEC).** دوازده بخش که در هر کدام شش جمله هست (یکی برای هر نوع هالند) و دانش‌آموز فقط یکی را انتخاب می‌کند. چون انتخاب اجباری است، «به همه‌چیز موافقم» ممکن نیست. نتیجه روی نمودار رادار شش‌ضلعی نشان داده می‌شود.
۲. **درس‌ها.** میزان علاقه به ۱۲ حوزه‌ی درسی (ریاضی، فیزیک، شیمی، رایانه و الکترونیک، مکانیک …). رغبت‌ها «خانواده‌ی رشته» را مشخص می‌کنند؛ درس‌ها بین رشته‌های نزدیک مثل مهندسی کامپیوتر، برق و شیمی فرق می‌گذارند.
۳. **اولویت‌ها.** اسلایدر زنده برای رغبت، هم‌خوانی درسی، درآمد، بیکاری، تقاضا، امنیت شغلی، سختی، مدت تحصیل و مهاجرت؛ جمع وزن‌ها همیشه ۱۰۰٪ می‌ماند.
۴. **رتبه.** رشته‌هایی که رتبه به آن‌ها نمی‌رسد حذف نمی‌شوند، برچسب می‌خورند.
۵. **ویدیو (اختیاری و سرگرمی).** تبدیل گفتار فارسی به متن و یک مقایسه‌ی سرگرم‌کننده‌ی چهره. **هیچ اثری** روی پیشنهادها ندارد.
۶. **نتیجه.** فهرست رتبه‌بندی‌شده با دلیل، یک «حکم» صادقانه، برچسب هم‌خوانی، شغل‌های مرتبط، دانشگاه‌های قابل‌دسترس و منبع هر عدد.

**حکم سایت عمداً صادقانه است.** یکی از این‌هاست:
- **واضح:** یک رشته به‌وضوح اول است؛
- **نزدیک:** دو یا سه رشته تقریباً برابرند؛
- **شکننده:** با تغییر کوچک وزن‌ها رشته‌ی اول عوض می‌شود؛
- **هم‌خوانی ضعیف:** علایق دانش‌آموز مشخص است ولی بهترین رشته‌ی قابل‌دسترس هم نمی‌خواند؛ ابزار فقط همین گروه را پوشش می‌دهد و به‌جای حدس‌زدن همین را می‌گوید؛
- **هیچ‌کدام:** با این رتبه هیچ رشته‌ای قابل‌دسترس نیست.

بازار ایران و خارج جدا حساب می‌شوند. حساب کاربری وجود ندارد و چیزی از پاسخ‌های کاربر ذخیره نمی‌شود.

## امتیازدهی چطور کار می‌کند

امتیاز هر رشته: `Σ وزن × ضریب اطمینان × مقدار نرمال‌شده`.

- **نرمال‌سازی.** هر معیار بین رشته‌ها به بازه‌ی ۰ تا ۱ می‌رود تا واحدهای مختلف قابل جمع شوند.
- **وزن‌ها.** دانش‌آموز می‌دهد و جمعشان یک می‌شود. معیارهای همبسته (بیکاری، تقاضا، امنیت شغلی) با `۱/√k` کاهش می‌یابند تا یک چیز سه بار شمرده نشود. اینکه «سختی» خوب است یا بد از پاسخ خود دانش‌آموز می‌آید («رشته‌ی چالشی می‌خواهی؟»).
- **اطمینان.** داده‌ی با اطمینان بالا، متوسط و کم به‌ترتیب ضریب ۱٫۰، ۰٫۸ و ۰٫۵ می‌گیرد. داده‌ی قدیمی‌تر از دو سال یک سطح پایین می‌آید و قدیمی‌تر از چهار سال «کم» می‌شود.
- **هم‌خوانی رغبت و درس.** «شکل» پروفایل دانش‌آموز با پروفایل هر رشته مقایسه می‌شود (همبستگی شش نمره‌ی هالند یا دوازده حوزه‌ی درسی). پروفایل مسطح (بدون ترجیح، یا «بله» به همه‌چیز) برای همه‌ی رشته‌ها دقیقاً ۰٫۵ می‌دهد و هیچ رتبه‌بندی را عوض نمی‌کند. ترجیح ضعیف به سمت ۰٫۵ کشیده می‌شود.
- **رتبه.** رشته‌های دست‌یافتنی اول می‌آیند؛ تساوی با شناسه شکسته می‌شود؛ اختلاف کمتر از ۰٫۰۳ بین رشته‌های اول «نتیجه‌ی نزدیک» گزارش می‌شود.
- **پایداری.** هر وزن ±۲۰٪ تکان داده می‌شود و رتبه‌بندی دوباره حساب می‌شود؛ اگر رشته‌ی اول عوض شود نتیجه «شکننده» علامت می‌خورد.

## داده و تأیید

**منابع**

| داده | منبع | شرایط |
|---|---|---|
| پروفایل رغبت و دانش رشته‌ها | پایگاه داده‌ی O\*NET نسخه‌ی ۳۱٫۰ (وزارت کار آمریکا)، میانگین شغل‌های نگاشت‌شده به هر رشته | CC BY 4.0 |
| درآمد ایران | «گزارش حقوق و دستمزد جاب‌ویژن ۱۴۰۵» (نظرسنجی بیش از ۱۰۰٬۰۰۰ نفر، خوداظهاری) | با ذکر شماره‌ی صفحه؛ خود گزارش بازتوزیع نمی‌شود |
| درآمد و تقاضای خارج | راهنمای مشاغل BLS (ردیف‌های آزمایشی) | داده‌ی دولت آمریکا |
| دانشگاه‌ها، رتبه‌ی قبولی، بیکاری و بقیه | **هنوز منبع تأییدشده ندارد** (در حالت `--demo` داده‌ی نمایشی است) | – |

**قاعده‌هایی که از کاربر محافظت می‌کنند**

- هر عدد **منبع، تاریخ و سطح اطمینان** دارد و در سایت نشان داده می‌شود.
- داده به‌صورت `draft` وارد می‌شود و فقط وقتی یک نفر منبع را دوباره بررسی کند `verified` می‌شود (چک‌لیست هشت‌مرحله‌ای در [`data/README.md`](data/README.md)؛ راهنما در [`docs/verifying-data.md`](docs/verifying-data.md)). فقط ردیف‌های تأییدشده به سایت می‌رسند، مگر اینکه صریحاً پیش‌نویس‌ها را بخواهی.
- سه لایه اعتبارسنجی: **قالب** (ساختار CSV)، **معنا** (نوع منبع، سقف اطمینان، بازه‌ها، تاریخ آینده، داده‌ی پرت) و **انسانی** (مرحله‌ی تأیید). همین قاعده‌ها دوباره در خود پایگاه داده (`CHECK`) اجرا می‌شوند و سایت دیتابیس را فقط‌خواندنی باز می‌کند.
- اعداد جاب‌ویژن نظرسنجی کاربران یک سایت کاریابی است (نه نمونه‌ی تصادفی) و به تومان اسمی ۱۴۰۴؛ رشته‌هایی که به نردبان «Junior» نرم‌افزاری تکیه دارند **اطمینان کم** می‌گیرند چون این نردبان با بقیه قابل‌مقایسه نیست. جزئیات در [`docs/data-sources.md`](docs/data-sources.md).

## شروع سریع

نیازمند پایتون ۳٫۱۱ یا بالاتر. در PowerShell ویندوز:

```
python -m pip install -r requirements.txt
python -m pytest -q
python -m konkur.web --demo
```

بعد `http://127.0.0.1:8000` را باز کن. حالت `--demo` داده‌ی **ساختگی** و علامت‌دار بارگذاری می‌کند تا کل رابط را امتحان کنی (سایت اجازه نمی‌دهد حالت نمایشی روی دیتابیس واقعی اجرا شود، و برعکس).

**حالت داده‌ی واقعی** (تا وقتی ردیف تأییدشده نباشد خالی می‌ماند):

```
python -m konkur.data import --majors data/majors.csv --metrics data/metrics.csv --db data/konkur.db
python -m konkur.data report --majors data/majors.csv --metrics data/metrics.csv
python -m konkur.web --db data/konkur.db
```

## مرحله‌ی ویدیو (اختیاری)

بقیه‌ی سایت بدون آن کار می‌کند. به `ffmpeg` و چند کتابخانه‌ی اضافه نیاز دارد (numpy، OpenCV، یکی از Vosk یا faster-whisper، و یک کتابخانه‌ی مقایسه‌ی چهره). اگر نصب نباشند، صفحه پیام «آماده نیست» نشان می‌دهد و بقیه‌ی مراحل عادی ادامه می‌یابد.

تنظیمات با متغیر محیطی است. در PowerShell (نه با `set`):

```
$env:KONKUR_STT = "vosk"
$env:KONKUR_VOSK_MODEL = "C:\models\vosk-model-small-fa-0.42"
python -m konkur.web --demo
```

| متغیر | معنی | پیش‌فرض |
|---|---|---|
| `KONKUR_STT` | `vosk` یا `whisper` | `vosk` اگر مدل Vosk تنظیم شده، وگرنه `whisper` |
| `KONKUR_VOSK_MODEL` | پوشه‌ی مدل فارسی Vosk | ندارد |
| `KONKUR_WHISPER_MODEL` | مدل faster-whisper (روی کامپیوتر ضعیف `small` یا `medium`) | `large-v3-turbo` |
| `KONKUR_WHISPER_DEVICE` | `cpu` / `cuda` / `auto` | `auto` |
| `KONKUR_WHISPER_COMPUTE` | `int8` / `float16` / `auto` | `auto` |
| `KONKUR_MAX_VIDEO_SECONDS` | حداکثر طول ویدیو | ۹۰ |

**حریم خصوصی.** ویدیو در یک پوشه‌ی موقت پردازش و با پایان درخواست پاک می‌شود؛ ویدیو، صدا، فریم‌ها، بردار چهره و متن هرگز ذخیره یا ثبت (log) نمی‌شوند. حداکثر حجم ۴۰ مگابایت. پیش از ضبط، کاربر باید صریحاً موافقت کند. پردازش روی همان کامپیوتری انجام می‌شود که سرور را اجرا می‌کند، پس **این مرحله را روی سرور عمومی فعال نکن** مگر با رضایت‌نامه و سیاست حریم خصوصی مناسب. پایگاه چهره‌های مرجع، اگر ساخته شود، هرگز نباید منتشر شود و فقط باید شامل افراد موافق باشد.

## ابزارهای داده

| کار | دستور |
|---|---|
| پروفایل رغبت رشته‌ها از O\*NET | `python -m konkur.data.onet --interests <15_career_interest_types.sql> --mapping data/major_occupations.csv --out data/major_profiles.csv --onet-version 31.0` |
| پروفایل دانش از O\*NET | `python -m konkur.data.onet_knowledge --knowledge <22_knowledge.sql> --reference <01_content_model_reference.sql> --mapping data/major_occupations.csv --out data/major_knowledge.csv --onet-version 31.0` |
| ثبت پروفایل‌ها (بعد از ایمپورت اصلی) | `python -m konkur.data.profiles_import` و `python -m konkur.data.knowledge_import` |
| استخراج اسلایدهای حقوق از PDF جاب‌ویژن | `python -m konkur.data.jobvision_pdf --pdf <report.pdf> --out data/jobvision_salaries.csv` |
| ساخت ردیف‌های درآمد ایران | `python -m konkur.data.jobvision --salaries … --mapping data/major_jobvision.csv --metrics data/metrics.csv` |
| برگه‌ی بررسی برای یک رشته | `python -m konkur.data.jobvision --salaries … --mapping … --explain ee` |

پایگاه داده‌ی O\*NET و PDF جاب‌ویژن بخشی از این مخزن نیستند؛ آن‌ها را از ناشرشان در `data/raw/` دانلود کن.

## ساختار پروژه

| مسیر | محتوا |
|---|---|
| `konkur/` | هسته‌ی امتیازدهی به‌صورت توابع خالص: مدل‌ها، نرمال‌سازی، هم‌خوانی رغبت و درس، دست‌یافتنی بودن، وزن‌ها، امتیازدهی، پایداری |
| `konkur/data/` | شمای SQLite، واردکردن و اعتبارسنجی CSV، کهنگی، مخزن داده، واردکننده‌های O\*NET و جاب‌ویژن، گزارش |
| `konkur/web/` | سایت FastAPI، API، مسیر اختیاری ویدیو، داده‌ی نمایشی و فرانت‌اند در `static/` (فونت‌های داخلی، بدون درخواست بیرونی) |
| `data/` | CSVهای رشته‌ها، معیارها و نگاشت‌ها و چک‌لیست تأیید |
| `docs/` | منابع داده، راهنمای تأیید، چک‌لیست آزمایش دستی، پلن‌های طراحی (`docs/superpowers/plans/`) |
| `tests/` | بیش از ۵۰۰ تست خودکار |

## اصول پروژه

- **هرگز با اطمینان اشتباه پیشنهاد نده.** اگر شواهد ضعیف است، بگو.
- **عدد بی‌منبع نداریم.** هر مقدار قابل ردیابی است و سایت منبعش را نشان می‌دهد.
- **داده‌ی کاربر نداریم.** بدون حساب، بدون ذخیره‌ی پاسخ‌ها، بدون سرور بیرونی، بدون ردیابی.
- **اول تست.** هر بخش با روش «اول تست» نوشته شده و مسیر کاربر در مرورگر به‌صورت شبیه‌سازی‌شده از ابتدا تا انتها آزموده شده است.
- **صادق باش درباره‌ی آنچه نمایشی است.** داده‌ی نمایشی در خود داده و روی هر صفحه علامت دارد.

## محدودیت‌ها و برنامه

- بخشی از داده هنوز نمایشی است و بیشتر ردیف‌های واقعی تا تأیید `draft`اند. رتبه‌ی قبولی و پذیرش دانشگاه‌ها هنوز منبع تأییدشده ندارند.
- بیکاری، تقاضا، امنیت شغلی، سختی و مهاجرت هنوز منبع می‌خواهند (جدول‌های BLS برای خارج؛ برای ایران آمار رسمی فقط برای گروه‌های کلی رشته‌ی تحصیلی منتشر می‌شود، پس مقادیر ایران تقریبی و گروهی خواهند بود).
- تست‌های رغبت و درس آزمایشی‌اند و باید با ابزار معتبر جایگزین شوند (مثلاً O\*NET Interest Profiler، با رعایت شرایط استفاده و ترجمه‌ی فارسی درست).
- نگاشت «رشته به شغل» یک قضاوت مستند انسانی است و به بازبینی کارشناس نیاز دارد.
- فقط ۲۰ رشته‌ی گروه ریاضی و فنی مدل شده‌اند و نسخه‌ی نمایشی ۱۰ رشته را نشان می‌دهد.
- اعداد جاب‌ویژن از کاربران یک سایت کاریابی و به تومان اسمی ۱۴۰۴ است و فقط برای مقایسه‌ی رشته‌ها با هم معنادار است.

قدم‌های بعد: تکمیل تأیید داده‌ها، واردکردن داده‌ی BLS و سازمان سنجش، افزودن رشته‌های بیشتر، اعتبارسنجی تست‌ها و آزمایش با دانش‌آموزان واقعی.

## ساخته‌شده با

Python 3.11، FastAPI، SQLite، pytest و HTML/CSS/JavaScript .  تصمیم‌های طراحی، اجرا، بازبینی و تأیید داده با سازنده است.

## منابع و مجوز

- این محصول شامل اطلاعاتی از **پایگاه داده‌ی O\*NET** (وزارت کار آمریکا، USDOL/ETA) با مجوز CC BY 4.0 است. O\*NET® علامت تجاری USDOL/ETA است؛ داده تغییر داده شده و USDOL/ETA این تغییرات را تأیید نکرده است. متن کامل اطلاعیه‌ها، از جمله جاب‌ویژن، BLS و فونت‌ها (Vazirmatn و Lalezar با مجوز SIL OFL 1.1)، در [`NOTICE.md`](NOTICE.md) است.
- ساختار تست رغبت انتخاب اجباری از تستی الهام گرفته که سازنده در اختیار داشت؛ همه‌ی جمله‌های فارسی برای این پروژه نوشته شده‌اند.

**مجوز: GNU Affero General Public License نسخه‌ی ۳ (AGPL-3.0).** حق نشر (C) ۲۰۲۶ آراد. می‌توانی این کد را طبق شرایط AGPL استفاده کنی، بخوانی، تغییر بدهی و بازتوزیع کنی (متن کامل در [`LICENSE`](LICENSE)). به‌طور خاص، اگر نسخه‌ی تغییرداده‌شده‌ی آن را به‌صورت یک سرویس شبکه‌ای (وب‌سایت) اجرا کنی، باید کد کامل نسخه‌ات را با همین مجوز در اختیار کاربرانش بگذاری. داده‌ها، فونت‌ها و گزارش جاب‌ویژن شرایط خودشان را دارند (`NOTICE.md` را ببین)؛ AGPL فقط برای کد و محتوای اصلی این پروژه است، نه آن‌ها.
