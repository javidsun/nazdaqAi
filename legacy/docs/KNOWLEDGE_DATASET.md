# NASDAQ AI — Dataset دانش، سؤال‌ها، اشتباهات و تصمیم‌ها

**نسخه:** 1.0.0 | **آخرین بازبینی:** 2026-10-17 | **وضعیت:** Implemented (metadata dataset); financial inference is NOT implemented.

## هدف

برای اینکه یک AI Agent در جلسات بعدی ادعاهای نادرست، سؤال‌های بی‌پاسخ یا تصمیم‌های لغوشده را دوباره به‌عنوان واقعیت تکرار نکند، مستندات انسانی (`.md`) و داده ماشین‌خوان (`.yml`) کنار هم نگهداری می‌شوند. این dataset **داده آموزشی قیمت سهام نیست**؛ حافظه قابل‌ممیزی پروژه، provenance تصمیم‌ها و فهرست «چه چیزی هنوز نمی‌دانیم» است.

## فایل‌های موجود

- `knowledge/knowledge.yml`: رکوردهای موضوعی سؤال‌ها، نگرانی‌ها، تصمیم‌های دامنه، خطاهای احتمالی، اصلاحات، آزمون‌های واقعی و مبنای دانش Agent؛ هر رکورد دارای ID، `evidence_status`، منبع و اقدام بعدی است.
- `knowledge/event_log.yml`: خلاصه رویدادهای قبلی بازسازی‌شده از SRT، با پیوند به شناسه رکوردها؛ مبنای ثبت افزایشی رویدادهای بعدی.
- `knowledge/doc_mirror.yml`: **تمام متن** چهار سند Markdown پروژه در قالب بخش‌های YAML، با ترتیب قطعی و SHA256. این فایل خودکار تولید می‌شود و نباید دستی ویرایش شود.
- `knowledge/schema/knowledge.schema.json`: JSON Schema Draft 2020-12 برای اعتبارسنجی ساختاری YAML پارس‌شده.
- `knowledge/standards.yml`: استانداردهای مورد استفاده و منابع الهام؛ به‌صراحت مواردی که در آینده قابل اضافه‌شدن‌اند.
- `scripts/knowledge_cli.py`: دستورهای Sync، Validate، Search و Append.

## دستورات

از ریشه همین مخزن:

```bash
python -m pip install 'PyYAML>=6,<7' 'jsonschema>=4,<5'
python scripts/knowledge_cli.py sync-docs
python scripts/knowledge_cli.py validate
python scripts/knowledge_cli.py search --kind question --status OPEN
```

برای اضافه‌کردن سؤال یا اصلاح جدید، یک فایل JSON مطابق schema با همه فیلدها به‌جز `id` بسازید:

```bash
python scripts/knowledge_cli.py append-record --json new-record.json
# و اگر تصمیم/ادعای مستنداتی هم تغییر کرده:
# docs/ADR_REGISTER.md و docs/MASTER_HANDOFF.md را متناسب اصلاح کنید
python scripts/knowledge_cli.py sync-docs
python scripts/knowledge_cli.py validate
```

برای ثبت اصلاح، **رکورد پیشین را حذف نکنید**؛ یک رکورد جدید با `supersedes: [NK-xxxx]` اضافه و دلیل اصلاح را شرح دهید. فایل‌ها باید همراه هم در Git commit شوند. «append-only» یک **سیاست حاکمیتی** است؛ خود YAML روی فایل‌سیستم Git immutable نیست و تاریخچه واقعی نیازمند کنترل نسخه است.

## وضعیت‌های حقیقت و شواهد

- `CONFIRMED_BY_USER`: نیاز یا ترجیحی که کاربر گفته؛ **تأیید صحت ادعای بیرونی نیست**.
- `USER_REPORTED`: گزارش مستقیم کاربر، بدون تأیید مستقل.
- `DIRECTLY_TESTED`: رفتار مشخصی که در محیط اجرا آزمایش شده، با دامنه آزمون روشن.
- `OBSERVED_IN_FILES`: با مشاهده فایل‌های فعلی تأیید شده؛ مربوط به واقعیت بازار نیست.
- `NOT_VERIFIED` / `NEEDS_RECHECK` / `OPEN`: نباید به‌عنوان Fact مصرف شوند.
- `SUPERSEDED`: تصمیم تاریخی که با تصمیم جدید جایگزین شده است.
- `ILLUSTRATIVE`: عدد/قیمت مثال آموزشی؛ استفاده در آموزش مدل مالی ممنوع.
- `REJECTED`: ادعای نادرست یا تفسیر فاقد اعتبار که نباید مبنای تصمیم قرار گیرد.

## ضدخطا: نمونه حیاتی

**ادعای پیشین:** «پنج تست موفق شده». فایل ZIP پروژه اولیه بعداً در دسترس نبود؛ پس این ادعا را نمی‌توان مستقلاً بازتولید کرد.

**مشاهده اکنون:** مخزن بازسازی‌شده F0 با داده **کاملاً مصنوعی** ۱۸ تست آفلاین را گذرانده است. این **نه تأیید دانلود واقعی QQQ است، نه اثبات سودآوری، نه موفقیت Feature Engineering**.

دیگر مثال‌ها: حدس درباره مدل محرمانه یک معامله‌گر، ۸۰٪ احتمال سود، بهبود تضمینی روزانه مدل و پیش‌بینی قطعی سقوط، **شواهد تأییدشده ندارند**.

## سیاست‌های Agent مصرف‌کننده

1. ابتدا `knowledge.yml`، سپس بخش‌های مرتبط `doc_mirror.yml` را بخواند؛ روی ادعاهای تاریخی/ردشده مدل نسازد.
2. در تضاد دامنه، اصلاح صریح متأخر کاربر معتبر است: **فقط ۱/۳/۵ جلسه معاملاتی**.
3. هر عدد باید از حیث واحد، افق زمانی، منبع، و واقعی/آزمایشی/مثال‌بودن برچسب داشته باشد.
4. داده قیمت، برچسب مالی یا سیگنال ورود معامله باید از Data Foundation با provenance جداگانه حاصل شود؛ رکوردهای این dataset برای آموزش پیش‌بینی قیمت نیستند.
5. در انتهای هر مرحله پس از گفت‌وگو: سؤال‌ها/اشتباهات/نااطمینانی‌ها را اضافه، تغییرات مرتبط را به MD منعکس، Mirror را همگام و Validation را اجرا کند.
6. هیچ اتصال خودکار این گفت‌وگو به فایل‌ها در آینده تضمین‌شده نیست؛ برای تداوم، نسخه به‌روز فایل‌ها باید در اختیار اجرای بعدی قرار بگیرد.

## محدودیت پوشش

این نسخه از **پیام‌های SRT قابل مشاهده در این گفت‌وگو** و اسناد واقعی مخزن استخراج شده؛ فایل خام کامل صوت/رونوشت همه‌ی جملات در اختیار نبود. بنابراین رکوردها **خلاصه دقیق موضوعی‌اند، نه نقل‌قول لفظ‌به‌لفظ همه جمله‌ها**. تمام Markdownهای فهرست‌شده با محتوای کامل mirror شده‌اند.

## استاندارد و قابلیت پیگیری

YAML برای حمل داده به کار رفته و JSON Schema 2020-12 برای سنجش ساختارِ داده پارس‌شده است. مفهوم provenance از W3C PROV الهام گرفته ولی فایل ما ادعای انطباق کامل با W3C PROV را ندارد. OpenLineage و DVC **صرفاً گزینه‌های آتی** برای ردیابی pipeline واقعی هستند، نه اجزای نصب‌شده امروز.

مراجع: [JSON Schema](https://json-schema.org/specification) · [W3C PROV](https://www.w3.org/TR/prov-o/) · [OpenLineage](https://openlineage.io/docs/spec/facets/) · [DVC](https://doc.dvc.org/user-guide/pipelines/defining-pipelines)


## F2 machine evidence registry (2026-10-17)

- `configs/feature_catalog.yml`: 7 versioned numerical feature definitions with explicit operation, parameters, formula and temporal offsets; SHA-256 `31494ffd165deb742a30f9117b1856b47c7c32c0283838ba8c7dd5c7f1da49e7`.
- `reports/f2_validation.yml`: immutable-run-style machine report with feature-catalog digest, fixture digest, per-horizon row counts, test totals, JUnit XML digest, and gaps.
- Offline run: 45/45 tests passed; 82 synthetic rows; 76/74/72 rows mature for horizons 1/3/5. This is not evidence of trading profitability or real-provider data.
- Append tested findings to `knowledge/knowledge.yml` and `knowledge/event_log.yml` with observed origin and explicit `DIRECTLY_TESTED`, while keeping user instructions as `CONFIRMED_BY_USER`.
- After MD changes, rerun `python scripts/knowledge_cli.py sync-docs && python scripts/knowledge_cli.py validate`.


### F6-F7 dual-source price correction addendum — 2026-10-17

See `docs/ISSUE_CLOSURE_2026-10-17.md` and `src/nasdaq_ai/dual_source_backtest.py` for immutable source links, approved research-only trade accounting, exact numerical results and all remaining gates. New entry point: `bash scripts/run_dual_source.sh` on an HTTPS-enabled Python runtime. **Do not infer executed live trades, full Python real-source validation or any proven AI edge from tests.** This addendum supersedes earlier adjusted-price P&L interpretations.
