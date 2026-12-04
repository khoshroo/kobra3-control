"""Every user-visible text of the GUI, in everyday Persian.

Keep all wording here so the language stays consistent. Style guide (see docs/ui-text.md):
plain spoken Persian, short labels, verbs on buttons ("بفرست", "حذف کن" -> we use the noun-form
"ارسال", "حذف" for buttons and full sentences for messages), no word-for-word translation of
English UI jargon. Technical names that people actually say in Persian stay as they are
(ACE Pro, OrcaSlicer, G-code, آی‌پی).
"""

APP_NAME = "کبرا ۳ کوفتی من"

# ---- printer states reported by the firmware -> what a person would say
STATES = {
    "free": "آماده",
    "busy": "مشغول",
    "printing": "در حال چاپ",
    "auto_leveling": "در حال تراز کردن بستر",
    "preheating": "در حال گرم شدن",
    "heating": "در حال گرم شدن",
    "paused": "متوقف شده",
    "pausing": "در حال توقف",
    "resuming": "در حال ادامه",
    "stoping": "در حال لغو",
    "stopping": "در حال لغو",
    "stoped": "لغو شد",
    "stopped": "لغو شد",
    "finished": "چاپ تمام شد",
    "complete": "چاپ تمام شد",
    "downloading": "در حال دریافت فایل",
    "updating": "در حال به‌روزرسانی",
    "busy_feed": "در حال تعویض فیلامنت",
    "offline": "قطع",
}


def state_text(s: str | None) -> str:
    if not s:
        return "نامشخص"
    return STATES.get(s, s)


# ---- header
SEARCHING = "در حال پیدا کردن پرینتر…"
NOT_FOUND = "پرینتر روی شبکه پیدا نشد"
FIND_PRINTER = "پیدا کردن پرینتر"
LIGHT_ON = "روشن کردن چراغ"
LIGHT_OFF = "خاموش کردن چراغ"
CONNECTED_AT = "وصل به {ip}"
RECONNECTING = "ارتباط قطع شد، دوباره امتحان می‌کنم…"

# ---- tabs
TAB_STATUS = "وضعیت"
TAB_ACE = "ACE Pro"
TAB_FILES = "فایل‌ها"
TAB_SEND = "ارسال فایل"
TAB_PROFILES = "پروفایل‌های Orca"
TAB_SETTINGS = "تنظیمات"
TAB_GCODE = "راهنمای G-code"

# ---- G-code guide page (content itself lives in kobra3/gcode_ref.py)
GC_TABLE = "جدول دستورها"
GC_TUTORIAL = "آموزش قدم‌به‌قدم"
GC_SEARCH = "جست‌وجو: اسم دستور یا کارش، مثلاً «فن» یا M106"
GC_ALL_CATS = "همهٔ گروه‌ها"
GC_ALL_LEVELS = "همه"
GC_COLS = ("دستور", "کارش چیست", "گروه", "در فایل")
GC_YES = "اجرا می‌شود"
GC_NO = "رد می‌شود"
GC_SOME = "فقط بعضی"
GC_SOME_IN_FILE = "از این گروه فقط {words} داخل فایل چاپ اجرا می‌شود و بقیه رد می‌شوند."
GC_COUNT = "{n} دستور"
GC_SYNTAX = "شکل نوشتن"
GC_PARAMS = "پارامترها"
GC_EXAMPLE = "مثال"
GC_NOTE = "نکته"
GC_IN_FILE = "داخل فایل چاپ اجرا می‌شود."
GC_NOT_IN_FILE = "داخل فایل چاپ اجرا **نمی‌شود** و پرینتر بی‌صدا ردش می‌کند."
GC_USED = "OrcaSlicer در فایل‌های کبرا ۳ از این دستور استفاده می‌کند."
GC_COPY = "کپی مثال"
GC_COPIED = "مثال کپی شد."
GC_PICK = "یک دستور را از جدول انتخاب کنید تا توضیح کاملش اینجا بیاید."
GC_SOURCE = ("فهرست دستورها از کد منتشرشدهٔ فریمور کبرا ۳ (Anycubic، نسخهٔ {commit}) درآمده است. نسخهٔ روی پرینتر "
             "ممکن است کمی فرق داشته باشد.")

# ---- status page
LIVE_TITLE = "G-code در حال اجرا"
LIVE_POS = "خط {line} از {total} — لایهٔ {layer} از {layers}"
LIVE_ESTIMATE = ("تخمینی: پرینتر شمارهٔ خط را گزارش نمی‌کند. لایه دقیق است و جای داخل لایه از روی زمان "
                 "حساب می‌شود.")
LIVE_PREP = "پرینتر در حال گرم شدن، تراز کردن بستر و تمیز کردن نازل است (خط G9111)."
LIVE_NO_FILE = ("محتوای این فایل روی این کامپیوتر نیست، چون از این برنامه فرستاده نشده. اگر فایلش را دارید، "
                "انتخابش کنید.")
LIVE_LOADING = "در حال خواندن فایل G-code…"
LIVE_PICK = "انتخاب فایل G-code"
LIVE_PICK_TITLE = "فایل G-code همین چاپ"
LIVE_BAD_FILE = "این فایل با چاپ فعلی جور نیست ({layers} لایه دارد، چاپ فعلی {want} لایه)."
LIVE_COLS = ("خط", "G-code", "چه کار می‌کند")
NOZZLE = "نازل"
BED = "بستر"
TEMP_FMT = "{cur}° از {target}°"
TEMP_IDLE_FMT = "{cur}°"
NO_JOB = "الان چیزی چاپ نمی‌شود."
FILE = "فایل"
LAYER_FMT = "لایهٔ {cur} از {total}"
REMAINING_FMT = "{t} مانده"
ELAPSED_FMT = "{t} گذشته"
PAUSE = "توقف موقت"
RESUME = "ادامهٔ چاپ"
CANCEL = "لغو چاپ"
CONFIRM_CANCEL = "چاپ «{name}» لغو شود؟ این کار برگشت ندارد."
FIRMWARE = "نسخهٔ فریمور: {v}"
UNTESTED_HINT = "این دکمه هنوز روی پرینتر شما امتحان نشده است."

# ---- ACE page
SLOT = "اسلات {n}"
SLOT_EMPTY = "خالی"
SLOT_LOADED = "پر"
SLOT_IN_NOZZLE = "داخل نازل"
DRYER_ON = "خشک‌کن روشن است: {temp}° — {left} مانده"
DRYER_OFF = "خشک‌کن خاموش است"
ACE_CLIMATE = "دمای داخل ACE: {temp}°   رطوبت: {hum}٪"
ACE_NOT_FOUND = "ACE Pro پیدا نشد."
ACE_PRESET_TIP = "پروفایل Orca برای این اسلات. وقتی فیلامنت‌ها را به Orca می‌فرستید، همین انتخاب می‌شود."
PA_LABEL = "Pressure advance"
PA_TIP = ("Pressure advance این اسلات. موقع فرستادن فایل، بعد از هر تعویض فیلامنت در G-code نوشته می‌شود. "
          "عدد درست را با تست Pressure advance در Orca پیدا کنید.")
PA_RESET = "پیش‌فرض"
PA_HINT_CAL = "پیش‌فرض: {v}، کالیبره‌شده."
PA_HINT_STOCK = "پیش‌فرض: {v}، عدد خود پرینتر (کالیبره نشده)."
PA_HINT_USER = "عدد خودتان. پیش‌فرض: {v}."
TO_ORCA = "فرستادن فیلامنت‌ها به Orca"
TO_ORCA_HINT = ("فیلامنت‌های پر ACE به همان ترتیب اسلات‌ها، با رنگ و پروفایل انتخاب‌شده، در Orca گذاشته می‌شوند. "
                "این‌طوری هر رنگ موقع چاپ از اسلات خودش برداشته می‌شود. Orca باید بسته باشد.")
TO_ORCA_RUNNING = "اول OrcaSlicer را ببندید، بعد دوباره امتحان کنید. Orca موقع بسته شدن تنظیماتش را دوباره می‌نویسد."
TO_ORCA_NO_PRESET = "برای جنس «{type}» هنوز پروفایلی در برنامه نیست. فعلاً این جنس‌ها پشتیبانی می‌شوند: PLA، PETG و ABS."
TO_ORCA_EMPTY = "هیچ اسلاتی پر نیست."
TO_ORCA_NO_ORCA = "OrcaSlicer روی این کامپیوتر پیدا نشد. یک بار بازش کنید تا پوشهٔ تنظیماتش ساخته شود."
TO_ORCA_MISSING = "این پروفایل‌ها در Orca نصب نیستند: {names}\nاز تب «پروفایل‌های Orca» نصبشان کنید."
TO_ORCA_DONE = ("فیلامنت‌ها در Orca گذاشته شد:\n{lines}\n\nحالا Orca را باز کنید و پروژهٔ تازه بسازید. اگر "
                "یک پروژهٔ ذخیره‌شده (3mf) را باز کنید، فیلامنت‌های خود همان پروژه می‌آید.")
TO_ORCA_LINE = "فیلامنت {n} ← اسلات {slot}: {preset}"
REFRESH = "تازه کردن"

# ---- files page
SOURCE_LOCAL = "حافظهٔ پرینتر"
SOURCE_USB = "فلش"
COL_NAME = "نام فایل"
COL_SIZE = "حجم"
COL_DATE = "تاریخ"
PRINT_THIS = "چاپ این فایل"
DELETE = "حذف"
CONFIRM_DELETE = "فایل «{name}» از روی پرینتر پاک شود؟"
NO_FILES = "فایلی نیست."
SELECT_FILE_FIRST = "اول یک فایل را انتخاب کنید."

# ---- mapping dialog
MAP_TITLE = "کدام رنگ از کدام اسلات؟"
MAP_HINT = "برای هر رنگِ فایل، اسلات ACE را انتخاب کنید."
MAP_COLORS = "تعداد رنگ‌های فایل:"
MAP_ROW = "رنگ {n}"
AUTO_LEVEL = "قبل از چاپ بستر تراز شود"
START_PRINT = "شروع چاپ"
CANCEL_BTN = "انصراف"

# ---- send page
CHOOSE_FILE = "انتخاب فایل…"
NO_FILE_CHOSEN = "هنوز فایلی انتخاب نشده."
FILE_FILTER = "فایل‌های چاپ (*.gcode *.gcode.3mf);;همهٔ فایل‌ها (*)"
FILAMENTS_IN_FILE = "رنگ‌هایی که این فایل استفاده می‌کند:"
SEND_AND_PRINT = "ارسال و شروع چاپ"
SEND_HINT = ("فایل روی پرینتر ریخته می‌شود و چاپ بلافاصله شروع می‌شود. "
             "اسلات‌ها خودکار از روی جنس و رنگ انتخاب شده‌اند؛ اگر لازم است عوضشان کنید.")
SENDING = "در حال ارسال…"
SEND_STEPS = {"checking": "در حال بررسی پرینتر…", "uploading": "در حال فرستادن فایل…",
              "starting": "در حال شروع چاپ…"}
SENT_OK = "چاپ شروع شد."

# ---- profiles page
PROFILES_INTRO = ("پروفایل‌های این برنامه (پرینتر، کیفیت چاپ و فیلامنت‌ها) داخل خود برنامه نگه داشته می‌شوند. "
                  "هر وقت لازم شد، با یک دکمه دوباره در OrcaSlicer نصبشان کنید.")
ORCA_FOUND = "OrcaSlicer پیدا شد ({label})"
ORCA_COUNTS = "پرینتر: {machine}   کیفیت چاپ: {process}   فیلامنت: {filament}"
ORCA_CURRENT = ("✓ همهٔ پروفایل‌های برنامه با آخرین نسخه در Orca هستند. تعدادشان عوض نمی‌شود؛ "
                "به‌روزرسانی تنظیمات داخل همان پروفایل‌هاست. اگر Orca باز بود، یک بار ببندید و بازش کنید.")
ORCA_STALE = "{n} پروفایل در Orca قدیمی است یا نصب نشده. دکمهٔ «نصب پروفایل‌ها» را بزنید."
ORCA_NONE = "OrcaSlicer پیدا نشد. یک بار بازش کنید تا پوشهٔ تنظیماتش ساخته شود."
PROJECT_COUNTS = "پروفایل‌های برنامه — پرینتر: {machine}   کیفیت چاپ: {process}   فیلامنت: {filament}"
INSTALL_PROFILES = "نصب پروفایل‌ها در Orca"
EXPORT_PROFILES = "برداشتن تغییرات از Orca"
EXPORT_HINT = "اگر داخل Orca پروفایلی را عوض کردید، این دکمه تغییرات را در برنامه هم ذخیره می‌کند."
OPEN_PROFILES = "باز کردن پوشهٔ پروفایل‌ها"
OPEN_BACKUPS = "باز کردن پوشهٔ پشتیبان‌ها"
ORCA_RUNNING = "OrcaSlicer باز است. بعد از این کار یک بار ببندید و دوباره بازش کنید."
INSTALLED_OK = "{n} پروفایل نصب شد. نسخهٔ پشتیبان قبلی: {bk}"
EXPORTED_OK = "{n} پروفایل از Orca برداشته شد."

# ---- settings page
PRINTER_IP = "آی‌پی پرینتر:"
IP_HINT = "معمولاً لازم نیست؛ برنامه خودش پرینتر را پیدا می‌کند."
SAVE = "ذخیره"
BRIDGE = "پل ارتباطی OrcaSlicer"
BRIDGE_ON = "روشن است (پورت {port})"
BRIDGE_OFF = "خاموش است"
BRIDGE_RESTART = "راه‌اندازی دوباره"
BRIDGE_HINT = ("OrcaSlicer فایل‌ها را از این راه به پرینتر می‌فرستد. "
               "در Orca همیشه «Upload and Print» را بزنید، نه «Upload» تنها.")
RECENT_JOBS = "ارسال‌های اخیر از OrcaSlicer:"
NO_RECENT = "هنوز چیزی از Orca ارسال نشده."
SAVED = "ذخیره شد."

# ---- generic
ERROR = "خطا"
DONE = "انجام شد"
YES = "بله"
NO = "نه"
MINUTES_FMT = "{m} دقیقه"
HOURS_FMT = "{h} ساعت و {m} دقیقه"
CHOOSE_PRINTER = "چند پرینتر پیدا شد. کدام؟"

ERRORS = {
    "printer not found on the network": "پرینتر روی شبکه پیدا نشد. روشن است و به همین وای‌فای وصل است؟",
    "printer is busy": "پرینتر مشغول است. صبر کنید کار فعلی تمام شود.",
    "not in LAN mode": "پرینتر روی حالت LAN نیست. از منوی تنظیمات شبکهٔ پرینتر، LAN Mode را روشن کنید.",
    "timed out": "پرینتر جواب نداد. شاید وای‌فای ضعیف است؛ دوباره امتحان کنید.",
    "11401": "دوربین به پرینتر وصل نیست.",
}


def error_text(msg: str) -> str:
    for key, fa in ERRORS.items():
        if key in msg:
            return fa
    return f"مشکلی پیش آمد: {msg}"


def duration(minutes: int | float | None) -> str:
    if minutes is None:
        return "—"
    m = int(minutes)
    if m < 60:
        return MINUTES_FMT.format(m=m)
    return HOURS_FMT.format(h=m // 60, m=m % 60)


def jalali(y: int, m: int, d: int) -> tuple[int, int, int]:
    """Gregorian -> solar hijri (Persian calendar) date."""
    g_days = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = y + 1 if m > 2 else y
    days = 355666 + 365 * y + (gy2 + 3) // 4 - (gy2 + 99) // 100 + (gy2 + 399) // 400 + d + g_days[m - 1]
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    jm = 1 + days // 31 if days < 186 else 7 + (days - 186) // 30
    jd = 1 + (days % 31 if days < 186 else (days - 186) % 30)
    return jy, jm, jd


def date_time(ts: float) -> str:
    import time as _t
    t = _t.localtime(ts)
    y, m, d = jalali(t.tm_year, t.tm_mon, t.tm_mday)
    return f"{y}/{m:02d}/{d:02d}  {t.tm_hour:02d}:{t.tm_min:02d}"


def size(nbytes: int) -> str:
    if nbytes < 1024:
        return f"{nbytes} بایت"
    if nbytes < 1024 * 1024:
        return f"{nbytes / 1024:.0f} کیلوبایت"
    return f"{nbytes / 1024 / 1024:.1f} مگابایت"
