"""G-code reference for the Kobra 3 stock firmware, in everyday Persian.

Single source of truth for the GUI tab «راهنمای G-code» and for docs/gcode.md
(regenerate with `python3 tools/gen_gcode_doc.py`; a test fails if the doc is stale).

Where this comes from (see docs/gcode.md, "منبع"):
- The command list is what Anycubic's published Kobra 3 host firmware registers
  (github.com/ANYCUBIC-3D/Kobra3, folder klipper-go, commit 91d9771, Oct 2024). FIRMWARE_COMMANDS
  below is that list; tests check every entry against it.
- "used" marks commands that OrcaSlicer / Anycubic Slicer actually put in Kobra 3 files.
- Printing from a file, the firmware only runs lines starting with M, G or T, plus FILE_WHITELIST
  (extras_virtual_sdcard.go); every other line in a print file is silently skipped.
- Tool changes (T0, T1, ...) and the ACE Pro are handled by Anycubic's closed part of the firmware.

Text style: docs/ui-text.md. Inline `code` and **bold** are allowed in desc/note/params/tutorial;
render with to_html() / leave as-is for Markdown. Write numbers with Latin digits (the UI font shows
them as Persian digits in prose; code is shown in a Latin font).
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

SOURCE_URL = "https://github.com/ANYCUBIC-3D/Kobra3/tree/main/klipper-go"
SOURCE_COMMIT = "91d9771"

# extras_virtual_sdcard.go register_whitelist(): matched with "starts with"
FILE_WHITELIST = (
    "SNAPSHOT", "SET_VELOCITY_LIMIT", "SET_PRESSURE_ADVANCE", "SAVE_GCODE_STATE", "RESTORE_GCODE_STATE",
    "TUNING_TOWER", "SHAPER_CALIBRATE", "EXCLUDE_OBJECT_DEFINE", "EXCLUDE_OBJECT_START",
    "EXCLUDE_OBJECT_END", "EXCLUDE_OBJECT",
)

# Every command the published host firmware registers (Register_command / Register_mux_command).
FIRMWARE_COMMANDS = frozenset("""
G0 G1 G2 G3 G4 G10 G11 G17 G18 G19 G20 G21 G28 G60 G61 G90 G91 G92 G9111 G9112 G9121 G9122 G9123
M18 M82 M83 M84 M104 M105 M106 M107 M109 M110 M114 M115 M117 M119 M140 M190 M204 M220 M221 M400
M600 M900 M1011 T0
ABORT ACCEPT ACCELEROMETER_DEBUG_READ ACCELEROMETER_DEBUG_WRITE ACCELEROMETER_QUERY ACTIVATE_EXTRUDER
AXIS_TWIST_COMPENSATION_CALIBRATE BED_MESH_CALIBRATE BED_MESH_CLEAR BED_MESH_MAP BED_MESH_OFFSET
BED_MESH_OUTPUT BED_MESH_PROFILE CANCEL_PRINT CLEAR_PAUSE CLOSE_STEALTHCHOP CS1237_DUMP DUMP_TMC ECHO
EXCLUDE_OBJECT EXCLUDE_OBJECT_DEFINE EXCLUDE_OBJECT_END EXCLUDE_OBJECT_END_NO_OBJ EXCLUDE_OBJECT_SET_OBJ
EXCLUDE_OBJECT_START EXTRUDER_FILAMENT_START EXTRUDER_FILAMENT_STOP FIRMWARE_RESTART FORCE_MOVE
GET_POSITION GET_RETRACTION HELP HOME_XY HOME_Y INIT_TMC LEVIQ2_PROBE LEVIQ3 LEVIQ3_PREHEATING
LEVIQ3_WIPING LEVIQ_SET_ZERO MANUAL_PROBE MEASURE_AXES_NOISE NEXT OPEN_STEALTHCHOP PAUSE PID_CALIBRATE
PROBE PROBE_ACCURACY PROBE_CALIBRATE QUERY_ADC QUERY_ENDSTOPS QUERY_PROBE RESTART RESTORE_GCODE_STATE
RESUME SAVE_CONFIG SAVE_GCODE_STATE SAVE_VELOCITY SDCARD_PRINT_FILE SDCARD_RESET_FILE SDCARD_RESUME_PRINT
SET_DUAL_CARRIAGE SET_EXTRUDER_ROTATION_DISTANCE SET_EXTRUDER_STEP_DISTANCE SET_FAN_SPEED
SET_GCODE_OFFSET SET_GCODE_VARIABLE SET_HEATER_TEMPERATURE SET_IDLE_TIMEOUT SET_INPUT_SHAPER
SET_KINEMATIC_POSITION SET_PIN SET_PRESSURE_ADVANCE SET_PRINT_STATS_INFO SET_RESTORE_POWER_OFF
SET_RETRACTION SET_TMC_CURRENT SET_TMC_FIELD SET_VELOCITY_LIMIT SHAPER_CALIBRATE SNAPSHOT
SPECIALIZED_TEST_RESONANCES STATUS STEPPER_BUZZ SYNC_EXTRUDER_MOTION SYNC_STEPPER_TO_EXTRUDER
TEMPERATURE_WAIT TESTZ TEST_RESONANCES TIMELAPSE TUNING_TOWER TURN_OFF_HEATERS Z_ENDSTOP_CALIBRATE
Z_OFFSET_APPLY_ENDSTOP Z_OFFSET_APPLY_PROBE
""".split())

CATEGORIES = {
    "move": "حرکت و مختصات",
    "temp": "دما",
    "fan": "فن",
    "extrude": "اکسترودر و فیلامنت",
    "color": "چندرنگ و تعویض فیلامنت",
    "speed": "سرعت و شتاب",
    "print": "کنترل چاپ",
    "level": "تراز بستر و کالیبراسیون",
    "info": "گزارش و اطلاعات",
    "system": "چراغ، دوربین و سیستم",
}

LEVELS = {
    "basic": "پرکاربرد",
    "advanced": "پیشرفته",
    "internal": "داخلی Anycubic",
    "unsupported": "پشتیبانی نمی‌شود",
}


@dataclass(frozen=True)
class GCode:
    code: str            # command word as typed; "T<n>" style placeholders allowed
    cat: str             # key of CATEGORIES
    title: str           # what it does, a few words
    syntax: str          # how it's written; [] = optional
    desc: str            # plain explanation
    params: tuple = ()   # ((name, explanation), ...)
    example: str = ""    # G-code lines (may include ; comments)
    note: str = ""       # caution / Kobra 3 specific remark
    level: str = "basic"
    used: bool = False   # OrcaSlicer / Anycubic Slicer put it in Kobra 3 files

    @property
    def words(self) -> list[str]:
        """Command words this entry stands for ("G0 / G1" -> ["G0", "G1"])."""
        return [w for w in re.split(r"[ /،,]+", self.code) if w]

    @property
    def in_file(self) -> bool | None:
        """Does the firmware run it from a print file? None = only some of the grouped commands do."""
        runs = {runs_from_file(w) for w in self.words}
        return runs.pop() if len(runs) == 1 else None

    @property
    def file_words(self) -> list[str]:
        """The grouped commands that do run from a print file."""
        return [w for w in self.words if runs_from_file(w)]


def runs_from_file(word: str) -> bool:
    """The firmware's own test: first letter M/G/T (so TURN_OFF_HEATERS passes too) or a whitelisted prefix."""
    w = word.upper()
    return w[:1] in ("M", "G", "T") or any(w.startswith(x) for x in FILE_WHITELIST)


def _p(*pairs):
    return tuple(pairs)


GCODES: list[GCode] = [
    # ------------------------------------------------------------------ move
    GCode("G0 / G1", "move", "حرکت (و اکستروژن)", "G1 [X<mm>] [Y<mm>] [Z<mm>] [E<mm>] [F<mm/min>]",
          "سر پرینتر را به نقطهٔ داده‌شده می‌برد. اگر E هم داشته باشد، همزمان فیلامنت بیرون می‌دهد. تقریباً همهٔ "
          "خط‌های یک فایل چاپ همین دستور است. در این فریمور G0 و G1 دقیقاً یک کار می‌کنند.",
          _p(("X Y Z", "مقصد، به میلی‌متر. هر محوری که ننویسید سر جایش می‌ماند."),
             ("E", "مقدار فیلامنتی که در همین حرکت بیرون داده شود (عدد منفی یعنی عقب کشیدن)."),
             ("F", "سرعت، به **میلی‌متر بر دقیقه**. برای تبدیل از میلی‌متر بر ثانیه، عدد را ضرب در 60 کنید: سرعت 100 میلی‌متر بر ثانیه می‌شود `F6000`.")),
          "G1 X125 Y125 F12000   ; برو وسط بستر با سرعت 200mm/s\nG1 X150 E1.2 F3000   ; 25mm جلو برو و 1.2mm فیلامنت بده",
          "F تا دستور بعدی که F دارد باقی می‌ماند؛ لازم نیست در هر خط تکرارش کنید.", used=True),
    GCode("G2 / G3", "move", "حرکت کمانی", "G2|G3 [X] [Y] [Z] [E] [F] I<mm> J<mm>",
          "حرکت روی کمان دایره: G2 در جهت عقربه‌های ساعت و G3 خلاف آن. OrcaSlicer وقتی «Arc fitting» روشن باشد، "
          "به‌جای چند G1 کوتاه یک کمان می‌نویسد و فایل کوچک‌تر می‌شود.",
          _p(("X Y", "نقطهٔ پایان کمان."), ("I J", "فاصلهٔ مرکز دایره از نقطهٔ شروع، در X و Y."),
             ("E F", "مثل G1.")),
          "G2 X20 Y10 I5 J0 E0.6", used=True),
    GCode("G17 / G18 / G19", "move", "انتخاب صفحهٔ کمان", "G17 | G18 | G19",
          "مشخص می‌کند G2 و G3 در کدام صفحه کار کنند: G17 صفحهٔ XY (حالت عادی)، G18 صفحهٔ XZ و G19 صفحهٔ YZ. "
          "Orca قبل از کمان‌ها G17 می‌گذارد.", example="G17", used=True),
    GCode("G4", "move", "صبر کردن", "G4 P<ms>",
          "چاپ را به اندازهٔ زمان داده‌شده نگه می‌دارد. قبلش همهٔ حرکت‌های در صف تمام می‌شوند.",
          _p(("P", "مدت صبر به میلی‌ثانیه (1000 یعنی 1 ثانیه).")), "G4 P2000   ; دو ثانیه صبر کن"),
    GCode("G28", "move", "خانه کردن محورها", "G28 [X] [Y] [Z]",
          "محورها را به نقطهٔ صفر می‌برد تا پرینتر بداند کجاست. بدون پارامتر همهٔ محورها خانه می‌شوند.",
          _p(("X Y Z", "فقط همین محورها خانه شوند.")), "G28 X Y   ; فقط X و Y",
          "در کبرا ۳ ارتفاع Z با خود نازل (سنسور فشار) سنجیده می‌شود، پس نوک نازل باید تمیز باشد. در Start G-code لازم "
          "نیست بنویسیدش؛ `G9111` خودش خانه می‌کند."),
    GCode("G90", "move", "مختصات مطلق", "G90",
          "از اینجا به بعد عددهای X و Y و Z یعنی «برو به این نقطه» (حالت عادی چاپ).", example="G90", used=True),
    GCode("G91", "move", "مختصات نسبی", "G91",
          "از اینجا به بعد عددها یعنی «این‌قدر از جای فعلی جابه‌جا شو». بعد از کارتان حتماً با `G90` برگردید.",
          example="G91\nG1 Z5 F600   ; 5mm بالا برو\nG90"),
    GCode("G92", "move", "تعریف دوبارهٔ موقعیت", "G92 [X] [Y] [Z] [E]",
          "حرکتی انجام نمی‌دهد؛ فقط به پرینتر می‌گوید «جای فعلی را این عدد حساب کن». بیشترین کاربردش صفر کردن "
          "شمارندهٔ فیلامنت است: `G92 E0`.",
          _p(("X Y Z E", "عدد جدید برای موقعیت فعلی همان محور.")), "G92 E0", used=True),
    GCode("G21", "move", "واحد میلی‌متر", "G21",
          "می‌گوید عددها به میلی‌متر هستند. این فریمور همیشه میلی‌متری کار می‌کند و Orca برای اطمینان اول فایل "
          "می‌نویسدش.", example="G21", used=True),
    GCode("G20", "move", "واحد اینچ", "G20",
          "اینچی کار کردن. این فریمور پشتیبانی نمی‌کند و با خطای «Machine does not support G20» جواب می‌دهد.",
          note="هیچ‌وقت در فایل نگذارید.", level="unsupported"),
    GCode("G60 / G61", "move", "ذخیره و برگرداندن موقعیت", "G60 [NAME=<اسم>] / G61 [NAME=<اسم>]",
          "G60 موقعیت و حالت مختصات فعلی را با یک اسم ذخیره می‌کند و G61 همان را برمی‌گرداند (بدون حرکت؛ فقط "
          "مختصات را برمی‌گرداند).", _p(("NAME", "اسم دلخواه؛ اگر ننویسید default است.")),
          "G60\n; ...\nG61", level="advanced"),
    GCode("SAVE_GCODE_STATE / RESTORE_GCODE_STATE", "move", "ذخیره و برگرداندن حالت",
          "SAVE_GCODE_STATE NAME=<اسم> / RESTORE_GCODE_STATE NAME=<اسم> [MOVE=1 [MOVE_SPEED=<mm/s>]]",
          "حالت فعلی (مطلق یا نسبی بودن، سرعت، ضریب جریان، موقعیت) را ذخیره می‌کند تا بعد از یک کار موقت برگردد. "
          "با `MOVE=1` سر پرینتر هم به جای ذخیره‌شده برمی‌گردد.",
          _p(("NAME", "اسم ذخیره."), ("MOVE", "1 یعنی به موقعیت ذخیره‌شده برگرد."),
             ("MOVE_SPEED", "سرعت برگشت.")),
          "SAVE_GCODE_STATE NAME=park\nG91\nG1 Z10\nRESTORE_GCODE_STATE NAME=park MOVE=1", level="advanced"),
    GCode("SET_GCODE_OFFSET", "move", "جابه‌جایی مختصات", "SET_GCODE_OFFSET [Z=<mm>|Z_ADJUST=<mm>] [X=..] [Y=..] [MOVE=1]",
          "به همهٔ حرکت‌های بعدی مقدار ثابتی اضافه می‌کند؛ معمولاً برای Z (مثل «Z offset» در صفحهٔ پرینتر).",
          _p(("Z", "مقدار جابه‌جایی."), ("Z_ADJUST", "اضافه به مقدار قبلی."), ("MOVE", "1 یعنی همین حالا اعمال شود.")),
          "SET_GCODE_OFFSET Z_ADJUST=-0.02",
          "Z offset را از صفحهٔ خود پرینتر تنظیم کنید.", level="advanced"),
    GCode("SET_KINEMATIC_POSITION", "move", "قبولاندن موقعیت بدون خانه کردن", "SET_KINEMATIC_POSITION [X] [Y] [Z]",
          "به پرینتر می‌گوید «فرض کن محورها خانه شده‌اند و اینجا هستی». فقط برای تعمیر و عیب‌یابی است.",
          note="اشتباه استفاده کنید ممکن است نازل به بستر بخورد.", level="advanced"),
    GCode("FORCE_MOVE", "move", "حرکت مستقیم یک موتور", "FORCE_MOVE STEPPER=<موتور> DISTANCE=<mm> VELOCITY=<mm/s> [ACCEL=..]",
          "یک موتور را بدون توجه به محدوده‌ها می‌چرخاند. فقط برای تعمیر.",
          note="محدودهٔ حرکت چک نمی‌شود.", level="advanced"),
    GCode("STEPPER_BUZZ", "move", "تست موتور", "STEPPER_BUZZ STEPPER=<موتور>",
          "موتور را ده بار کمی جلو و عقب می‌برد تا معلوم شود کدام موتور است و درست وصل است.", level="advanced"),
    GCode("HOME_XY / HOME_Y", "move", "خانه کردن X و Y", "HOME_XY | HOME_Y",
          "دستور خود Anycubic: X و Y (یا فقط Y) را خانه می‌کند و بعد 15 میلی‌متر در Y جلو می‌آید. G9111 از آن استفاده می‌کند.",
          level="internal"),
    GCode("M18 / M84", "move", "آزاد کردن موتورها", "M84",
          "برق موتورها را قطع می‌کند تا محورها با دست حرکت کنند. آخر هر چاپ می‌آید.", example="M84", used=True),
    # ------------------------------------------------------------------ temperature
    GCode("M104", "temp", "دمای نازل (بدون صبر)", "M104 S<°C>",
          "دمای هدف نازل را تنظیم می‌کند و بلافاصله سراغ خط بعد می‌رود. `S0` یعنی خاموش.",
          _p(("S", "دمای هدف به درجهٔ سانتی‌گراد."), ("I", "پارامتر داخلی Anycubic؛ لازم نیست بنویسید.")),
          "M104 S0   ; گرم‌کن نازل خاموش", used=True),
    GCode("M109", "temp", "دمای نازل و صبر تا رسیدن", "M109 S<°C>",
          "مثل M104، ولی چاپ صبر می‌کند تا نازل به آن دما برسد.",
          _p(("S", "دمای هدف."), ("T", "شمارهٔ اکسترودر؛ کبرا ۳ یکی دارد، ننویسید.")), "M109 S220"),
    GCode("M140", "temp", "دمای بستر (بدون صبر)", "M140 S<°C>",
          "دمای هدف بستر را تنظیم می‌کند و منتظر نمی‌ماند. `S0` یعنی خاموش.", _p(("S", "دمای هدف.")),
          "M140 S0   ; بستر خاموش", used=True),
    GCode("M190", "temp", "دمای بستر و صبر تا رسیدن", "M190 S<°C>",
          "مثل M140، ولی صبر می‌کند تا بستر به دما برسد. اگر بستر داغ‌تر باشد، تا خنک شدنش هم صبر می‌کند.", _p(("S", "دمای هدف.")), "M190 S60"),
    GCode("M105", "temp", "گزارش دما", "M105", "دمای فعلی نازل و بستر را گزارش می‌کند.", level="advanced"),
    GCode("TEMPERATURE_WAIT", "temp", "صبر تا یک دمای مشخص",
          "TEMPERATURE_WAIT SENSOR=<سنسور> [MINIMUM=<°C>] [MAXIMUM=<°C>]",
          "صبر می‌کند تا دمای یک سنسور بین دو عدد بیاید؛ مثلاً تا بستر کمی خنک شود.",
          _p(("SENSOR", "اسم سنسور، مثلاً extruder یا heater_bed."), ("MINIMUM MAXIMUM", "محدودهٔ قابل قبول.")),
          "TEMPERATURE_WAIT SENSOR=heater_bed MAXIMUM=40",
          "چون با T شروع می‌شود، از داخل فایل هم اجرا می‌شود؛ ولی برای Start/End G-code همان `M190` و `M109` ساده‌ترند.", level="advanced"),
    GCode("SET_HEATER_TEMPERATURE", "temp", "دمای یک گرم‌کن با اسم", "SET_HEATER_TEMPERATURE HEATER=<اسم> TARGET=<°C>",
          "نسخهٔ Klipper دستور M104/M140؛ گرم‌کن را با اسمش انتخاب می‌کند.",
          _p(("HEATER", "extruder یا heater_bed."), ("TARGET", "دمای هدف.")),
          "SET_HEATER_TEMPERATURE HEATER=heater_bed TARGET=60",
          "در فایل از `M104` و `M140` استفاده کنید.", level="advanced"),
    GCode("TURN_OFF_HEATERS", "temp", "خاموش کردن همهٔ گرم‌کن‌ها", "TURN_OFF_HEATERS",
          "نازل و بستر را با هم خاموش می‌کند. فریمور بعد از لغو یا پایان چاپ خودش اجرایش می‌کند.",
          note="چون با T شروع می‌شود، از داخل فایل هم اجرا می‌شود. End G-code پروفایل از `M104 S0` و `M140 S0` استفاده "
               "می‌کند که در هر فریموری کار می‌کند.", level="advanced"),
    GCode("PID_CALIBRATE", "temp", "تنظیم PID گرم‌کن", "PID_CALIBRATE HEATER=<اسم> TARGET=<°C>",
          "گرم‌کن را چند بار گرم و سرد می‌کند تا ضریب‌های کنترل دما را پیدا کند. نتیجه با SAVE_CONFIG ذخیره می‌شود.",
          note="روی فریمور اصلی راهی برای فرستادنش نیست و لازم هم نیست؛ تنظیم کارخانه کافی است.", level="advanced"),
    # ------------------------------------------------------------------ fan
    GCode("M106", "fan", "فن خنک‌کنندهٔ قطعه", "M106 S<0-255>",
          "سرعت فن خنک‌کنندهٔ قطعه را تنظیم می‌کند: 0 خاموش، 255 حداکثر (128 حدود نصف).",
          _p(("S", "سرعت، از 0 تا 255.")), "M106 S255   ; فن با تمام سرعت", used=True),
    GCode("M107", "fan", "خاموش کردن فن قطعه", "M107", "همان `M106 S0`.", example="M107", used=True),
    GCode("SET_FAN_SPEED", "fan", "سرعت یک فن با اسم", "SET_FAN_SPEED FAN=<اسم> SPEED=<0-1>",
          "سرعت فن‌های جانبی را تنظیم می‌کند. اسم فن‌ها در فایل تنظیمات داخل پرینتر است.",
          _p(("FAN", "اسم فن."), ("SPEED", "از 0 تا 1 (0.5 یعنی نصف).")),
          level="advanced"),
    # ------------------------------------------------------------------ extruder
    GCode("M82", "extrude", "E مطلق", "M82",
          "از اینجا به بعد E یعنی «کل فیلامنتی که تا این لحظه باید مصرف شده باشد».", example="M82"),
    GCode("M83", "extrude", "E نسبی", "M83",
          "از اینجا به بعد E یعنی «در همین حرکت این‌قدر فیلامنت بده». پروفایل‌های Orca برای کبرا ۳ با همین حالت کار "
          "می‌کنند.", example="M83", used=True),
    GCode("M221", "extrude", "ضریب جریان فیلامنت", "M221 S<درصد>",
          "مقدار فیلامنت همهٔ حرکت‌ها را با این درصد ضرب می‌کند. 100 یعنی عادی.",
          _p(("S", "درصد؛ مثلاً 95 یعنی 5 درصد کمتر.")), "M221 S95",
          "برای تنظیم دائمی، Flow ratio را در پروفایل فیلامنت عوض کنید."),
    GCode("M900", "extrude", "Pressure Advance", "M900 K<0-0.2> [S<ثانیه>]",
          "فشار داخل نازل را در شتاب‌گیری و ترمز جبران می‌کند تا گوشه‌ها برآمده نشوند و شروع خط‌ها کم‌پشت نشود. "
          "Start G-code کبرا ۳ آن را روی 0.051 می‌گذارد.",
          _p(("K", "مقدار Pressure Advance، بین 0 و 0.2."), ("S", "زمان نرم‌کردن، بین 0 و 0.2 ثانیه (معمولاً ننویسید).")),
          "M900 K0.04",
          "عدد درست را با «Calibration ← Pressure advance» در Orca پیدا کنید و در پروفایل فیلامنت بگذارید.", used=True),
    GCode("SET_PRESSURE_ADVANCE", "extrude", "Pressure Advance (نسخهٔ Klipper)",
          "SET_PRESSURE_ADVANCE ADVANCE=<عدد> [SMOOTH_TIME=<ثانیه>]",
          "همان M900 با اسم Klipper. Orca اگر «Enable pressure advance» در پروفایل فیلامنت روشن باشد، همین را می‌نویسد.",
          _p(("ADVANCE", "مقدار Pressure Advance."), ("SMOOTH_TIME", "زمان نرم‌کردن.")),
          "SET_PRESSURE_ADVANCE ADVANCE=0.035"),
    GCode("G10 / G11", "extrude", "عقب‌کشی فریمور", "G10 | G11",
          "G10 فیلامنت را با تنظیمات خود فریمور عقب می‌کشد و G11 برمی‌گرداند. Orca معمولاً خودش عقب‌کشی را با G1 "
          "می‌نویسد، مگر «Use firmware retraction» روشن باشد.", level="advanced"),
    GCode("SET_RETRACTION / GET_RETRACTION", "extrude", "تنظیم عقب‌کشی فریمور",
          "SET_RETRACTION [RETRACT_LENGTH=<mm>] [RETRACT_SPEED=<mm/s>] [UNRETRACT_EXTRA_LENGTH=<mm>] [UNRETRACT_SPEED=<mm/s>]",
          "مقدارهایی را که G10/G11 استفاده می‌کنند تنظیم یا گزارش می‌کند.",
          level="advanced"),
    GCode("ACTIVATE_EXTRUDER", "extrude", "انتخاب اکسترودر", "ACTIVATE_EXTRUDER EXTRUDER=<اسم>",
          "برای پرینترهای چند اکسترودری است. کبرا ۳ یک اکسترودر دارد و چندرنگی‌اش با ACE است.", level="advanced"),
    GCode("SET_EXTRUDER_ROTATION_DISTANCE", "extrude", "کالیبراسیون گام اکسترودر",
          "SET_EXTRUDER_ROTATION_DISTANCE EXTRUDER=extruder DISTANCE=<mm>",
          "مشخص می‌کند هر دور موتور اکسترودر چند میلی‌متر فیلامنت جلو ببرد. تا بعد از روشن و خاموش شدن می‌ماند و بعد "
          "به مقدار کارخانه برمی‌گردد.", level="advanced"),
    GCode("SYNC_EXTRUDER_MOTION / SET_EXTRUDER_STEP_DISTANCE / SYNC_STEPPER_TO_EXTRUDER", "extrude",
          "دستورهای چند موتوری اکسترودر", "SYNC_EXTRUDER_MOTION EXTRUDER=<اسم> MOTION_QUEUE=<اسم>",
          "برای پرینترهایی که چند موتور اکسترودر دارند. روی کبرا ۳ به کار نمی‌آید.", level="advanced"),
    GCode("EXTRUDER_FILAMENT_START / EXTRUDER_FILAMENT_STOP", "extrude", "بیرون دادن پیوسته فیلامنت",
          "EXTRUDER_FILAMENT_START [S<°C>] [E<mm>] [J<mm>]",
          "دستور خود Anycubic برای بارگذاری فیلامنت از صفحهٔ پرینتر: نازل را گرم می‌کند و پشت‌سرهم فیلامنت می‌دهد تا "
          "STOP بیاید.", level="internal"),
    # ------------------------------------------------------------------ multicolor
    GCode("T<n>", "color", "تعویض فیلامنت (ACE Pro)", "T0 | T1 | T2 | T3 ...",
          "به پرینتر می‌گوید از اینجا با فیلامنت شمارهٔ n فایل چاپ کن. برش، بیرون کشیدن فیلامنت قبلی، آوردن فیلامنت "
          "جدید از ACE و تخلیهٔ رنگ قبلی را خود فریمور انجام می‌دهد. اینکه T0 از کدام اسلات ACE بیاید، موقع شروع چاپ "
          "تعیین می‌شود (همان «نگاشت اسلات‌ها» در این برنامه).",
          _p(("n", "شمارهٔ فیلامنت در Orca، از 0 (فیلامنت اول Orca می‌شود T0).")),
          "T1   ; از اینجا با فیلامنت دوم",
          "در پروفایل پرینتر، Change filament G-code فقط `T[next_extruder]` دارد. خط‌هایی که با `;;;` شروع می‌شوند "
          "یادداشت‌اند و اجرا نمی‌شوند؛ Orca از آن‌ها فقط برای تخمین زمان تعویض استفاده می‌کند.", used=True),
    GCode("M600", "color", "توقف برای تعویض دستی فیلامنت", "M600 [X<mm>] [Y<mm>] [Z<mm>] [E<mm>] [U<mm>] [L<mm>] [B<تعداد>]",
          "چاپ را نگه می‌دارد، فیلامنت را کمی عقب می‌کشد، نازل را بالا می‌برد، به گوشه‌ای می‌برد و بوق می‌زند. بعد از "
          "«ادامه» در صفحهٔ پرینتر، فیلامنت را دوباره جلو می‌دهد و چاپ ادامه پیدا می‌کند. در Orca، «Add pause» روی یک "
          "لایه همین دستور را می‌گذارد.",
          _p(("X Y", "جایی که نازل منتظر بماند (پیش‌فرض از تنظیمات پرینتر)."),
             ("Z", "چقدر بالا برود (پیش‌فرض 10 میلی‌متر)."), ("E", "عقب‌کشی قبل از بالا رفتن (پیش‌فرض 2 میلی‌متر)."),
             ("U", "عقب‌کشی بعد از رسیدن به محل توقف."), ("L", "مقدار فیلامنتی که بعد از ادامه جلو داده می‌شود (پیش‌فرض 50 میلی‌متر)."),
             ("B", "تعداد بوق (پیش‌فرض 1).")),
          "M600   ; اینجا صبر کن تا فیلامنت را عوض کنم",
          "در کد منتشرشدهٔ فریمور، M600های داخل فایل یکی‌درمیان اجرا می‌شوند (اولی اجرا، دومی رد، سومی اجرا…). اگر "
          "چند توقف گذاشته‌اید، اول با یک چاپ کوچک امتحان کنید.", used=True),
    GCode("M601", "color", "توقف (Marlin)", "M601",
          "در Marlin یعنی «چاپ را نگه دار». در کد منتشرشدهٔ فریمور کبرا ۳ تعریف نشده؛ پروفایل این برنامه برای توقف از "
          "`M600` استفاده می‌کند.", level="unsupported"),
    # ------------------------------------------------------------------ speed
    GCode("SET_VELOCITY_LIMIT", "speed", "سقف سرعت و شتاب",
          "SET_VELOCITY_LIMIT [VELOCITY=<mm/s>] [ACCEL=<mm/s²>] [ACCEL_TO_DECEL=..] [SQUARE_CORNER_VELOCITY=<mm/s>]",
          "سقف سرعت و شتاب را عوض می‌کند. Orca قبل از هر نوع خط (دیوارهٔ بیرونی، پرکننده و غیره) این دستور را می‌نویسد تا "
          "شتاب همان بخش اعمال شود. برای همین در فایل هزاران بار تکرار می‌شود.",
          _p(("VELOCITY", "حداکثر سرعت."), ("ACCEL", "حداکثر شتاب."),
             ("SQUARE_CORNER_VELOCITY", "سرعت مجاز در گوشهٔ 90 درجه؛ بیشتر یعنی چاپ سریع‌تر ولی گوشه‌های کمتر تیز.")),
          "SET_VELOCITY_LIMIT ACCEL=5000", used=True),
    GCode("M204", "speed", "شتاب (نسخهٔ Marlin)", "M204 S<mm/s²> | M204 P<..> T<..>",
          "شتاب حرکت‌ها را تنظیم می‌کند. اگر P و T هر دو باشند، کوچک‌ترشان استفاده می‌شود. عدد بالاتر از سقف پرینتر به "
          "همان سقف محدود می‌شود.", _p(("S", "شتاب."), ("P T", "شتاب چاپ و جابه‌جایی.")), "M204 S8000"),
    GCode("M220", "speed", "درصد سرعت", "M220 S<درصد>",
          "سرعت همهٔ حرکت‌ها را با این درصد ضرب می‌کند؛ مثل دکمهٔ سرعت در صفحهٔ پرینتر.",
          _p(("S", "درصد؛ 100 عادی، 50 نصف.")), "M220 S80"),
    GCode("SAVE_VELOCITY", "speed", "ذخیرهٔ تنظیمات سرعت", "SAVE_VELOCITY [NAME=..]",
          "دستور خود Anycubic برای ذخیرهٔ تنظیمات سرعت در فایل تنظیمات پرینتر.", level="internal"),
    # ------------------------------------------------------------------ print control
    GCode("M117", "print", "پیام روی صفحه / شروع چاپ", "M117 [متن]",
          "در Klipper پیامی روی صفحه نشان می‌دهد. در کبرا ۳ معنای مهم‌تری هم دارد: فریمور با رسیدن به اولین M117 در "
          "فایل، وضعیت را «در حال چاپ» می‌کند و اطلاعات «ادامه بعد از قطع برق» چاپ قبلی را پاک می‌کند.",
          example="M117",
          note="در Start G-code بعد از `G9111` آمده. **پاکش نکنید**؛ بدون آن وضعیت چاپ درست نشان داده نمی‌شود.",
          used=True),
    GCode("M400", "print", "صبر تا تمام شدن حرکت‌ها", "M400",
          "صبر می‌کند تا همهٔ حرکت‌های در صف واقعاً انجام شوند، بعد سراغ خط بعد می‌رود. قبل از کارهایی مثل پارک کردن یا "
          "خاموش کردن مفید است.", example="M400", used=True),
    GCode("PAUSE / RESUME", "print", "توقف موقت و ادامه", "PAUSE | RESUME [VELOCITY=<mm/s>]",
          "چاپ را نگه می‌دارد یا ادامه می‌دهد. دکمه‌های «توقف موقت» و «ادامهٔ چاپ» همین برنامه و صفحهٔ پرینتر همین کار را "
          "می‌کنند.", note="برای توقف در یک لایه از `M600` استفاده کنید."),
    GCode("CANCEL_PRINT / CLEAR_PAUSE", "print", "لغو چاپ", "CANCEL_PRINT | CLEAR_PAUSE",
          "CANCEL_PRINT چاپ را لغو می‌کند؛ CLEAR_PAUSE حالت توقف را بدون ادامه پاک می‌کند.",
          note="از دکمهٔ «لغو چاپ» در برنامه یا صفحهٔ پرینتر استفاده کنید."),
    GCode("EXCLUDE_OBJECT_DEFINE / EXCLUDE_OBJECT_START / EXCLUDE_OBJECT_END", "print", "علامت‌گذاری قطعه‌ها",
          "EXCLUDE_OBJECT_DEFINE NAME=<اسم> ... / EXCLUDE_OBJECT_START NAME=<اسم> / EXCLUDE_OBJECT_END NAME=<اسم>",
          "مشخص می‌کند هر بخش فایل مال کدام قطعه است تا بشود وسط چاپ یک قطعهٔ خراب را حذف کرد و بقیه را ادامه داد. Orca "
          "اگر «Exclude objects» (در Process ← Others) روشن باشد، این‌ها را می‌نویسد.",
          example="EXCLUDE_OBJECT_START NAME=cube_id_0_copy_0\n; ...\nEXCLUDE_OBJECT_END NAME=cube_id_0_copy_0",
          level="advanced"),
    GCode("EXCLUDE_OBJECT", "print", "حذف یک قطعه وسط چاپ", "EXCLUDE_OBJECT NAME=<اسم> | CURRENT=1 | RESET=1",
          "از اینجا به بعد خط‌های آن قطعه را چاپ نمی‌کند.", level="advanced"),
    GCode("EXCLUDE_OBJECT_SET_OBJ / EXCLUDE_OBJECT_END_NO_OBJ", "print", "حذف قطعه (داخلی)", "",
          "دستورهای داخلی Anycubic برای قابلیت «رد کردن قطعه» در صفحهٔ پرینتر.", level="internal"),
    GCode("SET_PRINT_STATS_INFO", "print", "تعداد لایه‌ها", "SET_PRINT_STATS_INFO [TOTAL_LAYER=<n>] [CURRENT_LAYER=<n>]",
          "تعداد کل لایه‌ها و لایهٔ فعلی را برای نمایش اعلام می‌کند.",
          note="کبرا ۳ لایه‌ها را خودش از یادداشت‌های فایل می‌شمارد.", level="advanced"),
    GCode("SDCARD_PRINT_FILE / SDCARD_RESET_FILE", "print", "چاپ یک فایل ذخیره‌شده", "SDCARD_PRINT_FILE FILENAME=<اسم>",
          "یک فایل ذخیره‌شده روی پرینتر را چاپ می‌کند یا فایل باز را می‌بندد. این برنامه برای این کار از دستور شبکه‌ای "
          "شروع چاپ استفاده می‌کند.", level="internal"),
    GCode("SDCARD_RESUME_PRINT / SET_RESTORE_POWER_OFF", "print", "ادامه بعد از قطع برق", "",
          "دستورهای داخلی Anycubic برای ادامهٔ چاپ بعد از قطع برق و روشن یا خاموش کردن این قابلیت.", level="internal"),
    GCode("M73", "print", "درصد پیشرفت (Marlin)", "M73 P<درصد>",
          "در Marlin درصد پیشرفت را روی صفحه می‌گذارد. در کد منتشرشدهٔ کبرا ۳ تعریف نشده و نادیده گرفته می‌شود.",
          level="unsupported"),
    # ------------------------------------------------------------------ leveling / calibration
    GCode("G9111", "level", "آماده‌سازی شروع چاپ (Anycubic)", "G9111 bedTemp=<°C> extruderTemp=<°C> [wipeTemp=<°C>]",
          "مهم‌ترین خط Start G-code کبرا ۳. به ترتیب: نازل را تا دمای تمیزکاری و بستر را تا دمای چاپ گرم می‌کند، X و Y "
          "را خانه می‌کند، `G9112` را اجرا می‌کند (خانه کردن کامل و تمیز کردن نازل)، نازل را به محل گرم شدن می‌برد، تا "
          "دمای چاپ گرم می‌کند و خط تمیزکاری (purge line) را جلوی بستر می‌کشد.",
          _p(("bedTemp", "دمای بستر (پیش‌فرض 60)."), ("extruderTemp", "دمای چاپ نازل (پیش‌فرض 220)."),
             ("wipeTemp", "دمای تمیز کردن نازل (پیش‌فرض از تنظیمات پرینتر). معمولاً ننویسید.")),
          "G9111 bedTemp=[first_layer_bed_temperature] extruderTemp=[first_layer_temperature[initial_tool]]",
          "اسم پارامترها حساس به حروف بزرگ و کوچک نیست، ولی **بین = و عدد فاصله نگذارید**. تراز خودکار بستر "
          "(LeviQ) جدا از این خط و موقع شروع چاپ انجام می‌شود، اگر گزینه‌اش روشن باشد.", used=True),
    GCode("G9112", "level", "خانه کردن و تمیز کردن نازل", "G9112",
          "دستور Anycubic: مختصات را مطلق می‌کند، همهٔ محورها را خانه می‌کند، فن را روشن می‌کند و نازل را روی تیغهٔ "
          "پشت بستر تمیز می‌کند.", note="نازل باید از قبل گرم باشد؛ G9111 این را رعایت می‌کند.", level="internal"),
    GCode("LEVIQ3", "level", "تراز خودکار بستر (LeviQ 3.0)", "LEVIQ3",
          "تراز خودکار کبرا ۳ را اجرا می‌کند و Z offset را خودکار حساب می‌کند. همان «تراز خودکار» صفحهٔ پرینتر و تیک "
          "«تراز کردن بستر قبل از چاپ» در این برنامه است.",
          level="internal"),
    GCode("LEVIQ3_PREHEATING / LEVIQ3_WIPING / LEVIQ2_PROBE / LEVIQ_SET_ZERO", "level", "مرحله‌های تراز خودکار", "",
          "مرحله‌های جداگانهٔ LeviQ: گرم کردن، تمیز کردن نازل، اندازه‌گیری نقطه‌ها و صفر کردن Z.", level="internal"),
    GCode("BED_MESH_CALIBRATE", "level", "اندازه‌گیری ناهمواری بستر", "BED_MESH_CALIBRATE",
          "نقطه‌های بستر را اندازه می‌گیرد و نقشهٔ ناهمواری می‌سازد تا Z در چاپ جبران شود. در کبرا ۳ معمولاً LEVIQ3 "
          "این کار را می‌کند.", level="advanced"),
    GCode("BED_MESH_PROFILE / BED_MESH_CLEAR / BED_MESH_OFFSET / BED_MESH_OUTPUT / BED_MESH_MAP", "level",
          "مدیریت نقشهٔ بستر", "BED_MESH_PROFILE LOAD=<اسم> | SAVE=<اسم> | REMOVE=<اسم>",
          "نقشهٔ بستر را بار، ذخیره، حذف یا گزارش می‌کند یا آن را جابه‌جا می‌کند.",
          level="advanced"),
    GCode("PROBE / QUERY_PROBE / PROBE_ACCURACY / PROBE_CALIBRATE / Z_OFFSET_APPLY_PROBE", "level", "سنسور Z",
          "PROBE_ACCURACY [SAMPLES=<n>]",
          "با سنسور، ارتفاع یک نقطه را اندازه می‌گیرد، وضعیت سنسور را گزارش می‌کند، دقتش را می‌سنجد یا Z offset را "
          "تنظیم می‌کند.", level="advanced"),
    GCode("MANUAL_PROBE / TESTZ / ACCEPT / NEXT / ABORT", "level", "اندازه‌گیری دستی Z", "TESTZ Z=<mm>",
          "تنظیم دستی ارتفاع با کاغذ: TESTZ نازل را کمی بالا و پایین می‌برد، ACCEPT (یا NEXT) مقدار را قبول می‌کند و "
          "ABORT لغو می‌کند.", level="advanced"),
    GCode("Z_ENDSTOP_CALIBRATE / Z_OFFSET_APPLY_ENDSTOP", "level", "کالیبراسیون Z با سوییچ", "",
          "برای پرینترهایی که سوییچ Z دارند. در کبرا ۳ Z با نازل اندازه گرفته می‌شود.", level="advanced"),
    GCode("AXIS_TWIST_COMPENSATION_CALIBRATE", "level", "جبران پیچش محور X", "AXIS_TWIST_COMPENSATION_CALIBRATE",
          "خطای ارتفاعی را که از پیچ‌خوردگی ریل X می‌آید اندازه می‌گیرد.", level="advanced"),
    GCode("SET_INPUT_SHAPER", "level", "Input Shaper", "SET_INPUT_SHAPER [SHAPER_FREQ_X=<Hz>] [SHAPER_FREQ_Y=<Hz>] [SHAPER_TYPE=<نوع>]",
          "لرزش‌گیر حرکت را تنظیم می‌کند تا در سرعت بالا موج (ghosting) روی دیواره نیفتد. کبرا ۳ تنظیم کارخانه دارد.",
          level="advanced"),
    GCode("SHAPER_CALIBRATE", "level", "اندازه‌گیری لرزش", "SHAPER_CALIBRATE [AXIS=X|Y]",
          "با شتاب‌سنج، لرزش محورها را اندازه می‌گیرد و بهترین Input Shaper را پیشنهاد می‌دهد. صفحهٔ پرینتر هم گزینهٔ "
          "«تست لرزش» دارد.", note="سر پرینتر شدید می‌لرزد؛ فقط وقتی کنار دستگاه هستید.", level="advanced"),
    GCode("TEST_RESONANCES / SPECIALIZED_TEST_RESONANCES / MEASURE_AXES_NOISE", "level", "تست لرزش", "",
          "تست‌های جزئی‌تر لرزش و نویز شتاب‌سنج، برای عیب‌یابی.", level="advanced"),
    GCode("ACCELEROMETER_QUERY / ACCELEROMETER_DEBUG_READ / ACCELEROMETER_DEBUG_WRITE", "level", "شتاب‌سنج", "",
          "مقدار شتاب‌سنج را می‌خواند یا رجیسترهایش را مستقیم می‌خواند و می‌نویسد. فقط عیب‌یابی.", level="advanced"),
    GCode("TUNING_TOWER", "level", "برج تست", "TUNING_TOWER COMMAND=<دستور> PARAMETER=<پارامتر> START=<عدد> FACTOR=<عدد>",
          "با بالا رفتن چاپ، یک پارامتر را مرتب عوض می‌کند تا روی یک برج تست بهترین مقدار را پیدا کنید (مقدار = START + "
          "FACTOR × ارتفاع). از معدود دستورهای Klipper است که از داخل فایل هم اجرا می‌شود.",
          _p(("COMMAND", "دستوری که عوض می‌شود."), ("PARAMETER", "پارامتری از آن دستور."),
             ("START FACTOR", "مقدار اول و افزایش به‌ازای هر میلی‌متر.")),
          "TUNING_TOWER COMMAND=SET_PRESSURE_ADVANCE PARAMETER=ADVANCE START=0 FACTOR=.005",
          "منوی Calibration در Orca همین تست‌ها را راحت‌تر می‌سازد.", level="advanced"),
    GCode("G9121 / G9122 / G9123 / CS1237_DUMP", "level", "سنسور فشار نازل", "",
          "دستورهای داخلی Anycubic برای سنسور فشار سر پرینتر (CS1237): تشخیص خراشیدن بستر، خودآزمایی و خواندن "
          "وضعیت سنسور.", note="در فایل‌هایتان استفاده نکنید.", level="internal"),
    GCode("G29", "level", "تراز بستر (Marlin)", "G29",
          "در Marlin تراز خودکار است. در کبرا ۳ تعریف نشده؛ به‌جایش `G9111` (و گزینهٔ تراز خودکار موقع شروع) کار می‌کند.",
          level="unsupported"),
    # ------------------------------------------------------------------ info
    GCode("M114 / GET_POSITION", "info", "گزارش موقعیت", "M114 | GET_POSITION",
          "موقعیت فعلی سر پرینتر را گزارش می‌کند (GET_POSITION با جزئیات بیشتر).", level="advanced"),
    GCode("M115", "info", "نسخهٔ فریمور", "M115", "نسخهٔ فریمور را گزارش می‌کند.", level="advanced"),
    GCode("M119 / QUERY_ENDSTOPS", "info", "وضعیت سوییچ‌های انتهایی", "M119 | QUERY_ENDSTOPS",
          "می‌گوید سوییچ‌های انتهای محورها فشرده‌اند یا نه.", level="advanced"),
    GCode("QUERY_ADC", "info", "خواندن ورودی آنالوگ", "QUERY_ADC [NAME=<اسم>]",
          "مقدار خام یک ورودی آنالوگ (مثلاً سنسور دما) را گزارش می‌کند. فقط عیب‌یابی.", level="advanced"),
    GCode("M110", "info", "شماره‌گذاری خط", "M110 N<n>",
          "برای ارتباط سریال است و در کبرا ۳ کاری انجام نمی‌دهد.", level="advanced"),
    GCode("STATUS / HELP / ECHO", "info", "وضعیت، راهنما و پژواک", "STATUS | HELP | ECHO",
          "STATUS وضعیت فریمور را می‌گوید، HELP فهرست دستورها را نشان می‌دهد و ECHO متنی را برمی‌گرداند.",
          level="advanced"),
    # ------------------------------------------------------------------ system
    GCode("M1011", "system", "چراغ پرینتر", "M1011 S<0|1>",
          "دستور خود Anycubic: چراغ داخل پرینتر را روشن (`S1`) یا خاموش (`S0`) می‌کند. چون با M شروع می‌شود، از داخل "
          "فایل چاپ هم اجرا می‌شود.", _p(("S", "1 روشن، 0 خاموش.")),
          "M1011 S1   ; چراغ روشن\nM1011 S0   ; چراغ خاموش",
          "از کد منتشرشدهٔ فریمور است و هنوز روی این پرینتر امتحان نشده."),
    GCode("SNAPSHOT / TIMELAPSE", "system", "عکس و تایم‌لپس", "SNAPSHOT V=<0|1|2>",
          "دوربین Anycubic را برای تایم‌لپس روشن می‌کند (V=0)، عکس می‌گیرد (V=1) یا خاموش می‌کند (V=2).",
          note="این پرینتر دوربین ندارد.", level="internal"),
    GCode("SET_IDLE_TIMEOUT", "system", "زمان خاموشی خودکار", "SET_IDLE_TIMEOUT TIMEOUT=<ثانیه>",
          "مشخص می‌کند پرینتر بعد از چند ثانیه بیکاری، موتورها و گرم‌کن‌ها را خاموش کند.",
          level="advanced"),
    GCode("OPEN_STEALTHCHOP / CLOSE_STEALTHCHOP", "system", "حالت بی‌صدای موتورها", "",
          "حالت کم‌صدای درایور موتورها (StealthChop) را روشن یا خاموش می‌کند. صفحهٔ پرینتر گزینهٔ «حالت بی‌صدا» دارد.",
          level="internal"),
    GCode("DUMP_TMC / INIT_TMC / SET_TMC_CURRENT / SET_TMC_FIELD", "system", "درایور موتورها",
          "SET_TMC_CURRENT STEPPER=<موتور> CURRENT=<آمپر>",
          "تنظیمات درایورهای موتور را می‌خواند یا عوض می‌کند (مثلاً جریان موتور).",
          note="جریان اشتباه موتور را داغ می‌کند.", level="advanced"),
    GCode("SET_PIN", "system", "یک خروجی", "SET_PIN PIN=<اسم> VALUE=<عدد>",
          "یک خروجی تعریف‌شده در تنظیمات پرینتر را روشن یا خاموش می‌کند.", level="advanced"),
    GCode("SET_GCODE_VARIABLE", "system", "متغیر ماکرو", "SET_GCODE_VARIABLE MACRO=<ماکرو> VARIABLE=<اسم> VALUE=<مقدار>",
          "مقدار یک متغیر از ماکروهای داخل پرینتر را عوض می‌کند.", level="advanced"),
    GCode("SAVE_CONFIG", "system", "ذخیرهٔ تنظیمات", "SAVE_CONFIG",
          "نتیجهٔ کالیبراسیون‌ها را در فایل تنظیمات پرینتر ذخیره می‌کند و فریمور را دوباره راه می‌اندازد.",
          level="advanced"),
    GCode("RESTART / FIRMWARE_RESTART", "system", "راه‌اندازی دوبارهٔ فریمور", "RESTART | FIRMWARE_RESTART",
          "نرم‌افزار پرینتر را دوباره راه می‌اندازد (FIRMWARE_RESTART بردهای کنترل را هم ریست می‌کند).",
          note="چاپ در حال انجام قطع می‌شود.", level="advanced"),
    GCode("SET_DUAL_CARRIAGE", "system", "دو کالسکه", "SET_DUAL_CARRIAGE CARRIAGE=<0|1>",
          "برای پرینترهای دو سر مستقل است. در فریمور هست ولی کبرا ۳ چنین سختی‌افزاری ندارد.", level="advanced"),
    GCode("M112", "system", "توقف اضطراری (Marlin)", "M112",
          "در Marlin و Klipper همه چیز را فوراً متوقف می‌کند. در کد منتشرشدهٔ کبرا ۳ تعریف نشده؛ در اضطرار کلید برق "
          "پرینتر را خاموش کنید.", level="unsupported"),
    GCode("M201 / M203 / M205 / M500", "system", "تنظیمات حرکتی Marlin", "",
          "در Marlin برای حداکثر شتاب، حداکثر سرعت، jerk و ذخیره در حافظه‌اند. در کبرا ۳ تعریف نشده‌اند و نادیده گرفته "
          "می‌شوند؛ معادلشان `SET_VELOCITY_LIMIT` است.", level="unsupported"),
]


# ---------------------------------------------------------------------------- tutorial
# Blocks: ("p", text) paragraph, ("code", text) G-code, ("list", [items]), ("tip", text) highlighted note.
TUTORIAL: list[tuple[str, list[tuple]]] = [
    ("G-code چیست؟", [
        ("p", "G-code زبان دستورهای پرینتر است. OrcaSlicer مدل سه‌بعدی را لایه‌لایه می‌کند و برای هر لایه، هزاران دستور "
              "ساده می‌نویسد: «برو اینجا»، «این‌قدر فیلامنت بده»، «نازل را تا فلان دما گرم کن». پرینتر این خط‌ها را "
              "یکی‌یکی و به ترتیب اجرا می‌کند."),
        ("p", "بیشتر وقت‌ها لازم نیست G-code بنویسید؛ Orca همه را می‌سازد. جایی که به کارتان می‌آید: تغییر "
              "**Start G-code** و **End G-code** پروفایل پرینتر، گذاشتن یک دستور در لایهٔ مشخص، یا فهمیدن اینکه داخل "
              "یک فایل چه خبر است."),
    ]),
    ("ساختار یک خط", [
        ("p", "هر خط یک دستور است: اول اسم دستور، بعد پارامترها با فاصله، و هر چیزی بعد از `;` یادداشت است و اجرا "
              "نمی‌شود."),
        ("code", "G1 X100 Y50 E2.5 F3000 ; یادداشت"),
        ("list", ["`G1` اسم دستور است: «حرکت کن».",
                  "`X100 Y50` یعنی برو به نقطهٔ 100 و 50 میلی‌متری.",
                  "`E2.5` یعنی در این مسیر 2.5 میلی‌متر فیلامنت بده.",
                  "`F3000` سرعت است، به میلی‌متر بر **دقیقه**؛ یعنی 3000 میلی‌متر در دقیقه یا 50 میلی‌متر بر ثانیه.",
                  "در دستورهای Klipper (مثل `SET_VELOCITY_LIMIT ACCEL=5000`) پارامترها به شکل `NAME=VALUE` (اسم=مقدار) نوشته می‌شوند."]),
        ("p", "دستورهای G بیشتر حرکت‌اند، دستورهای M کارهای جانبی‌اند (دما، فن، موتورها) و T تعویض فیلامنت است."),
    ]),
    ("مختصات کبرا ۳", [
        ("list", ["نقطهٔ صفر، گوشهٔ جلو و چپ بستر است. X به راست، Y به عقب و Z به بالا زیاد می‌شود.",
                  "فضای چاپ 250 × 250 میلی‌متر و ارتفاع 260 میلی‌متر است.",
                  "همهٔ عددها میلی‌متری‌اند (`G21`). دستور اینچی `G20` در این فریمور خطا می‌دهد.",
                  "`G90` یعنی عددها نقطهٔ مقصدند (حالت عادی). `G91` یعنی عددها مقدار جابه‌جایی‌اند. بعد از `G91` "
                  "همیشه `G90` بگذارید.",
                  "برای فیلامنت هم جدا حالت داریم: پروفایل‌های Orca با `M83` کار می‌کنند، یعنی E هر خط مقدار همان حرکت "
                  "است."]),
        ("code", "G91          ; حالت نسبی\nG1 Z10 F600  ; 10mm بالا برو\nG90          ; برگرد به حالت عادی"),
    ]),
    ("گرم کردن: صبر بکند یا نکند؟", [
        ("p", "هر گرم‌کن دو دستور دارد: یکی دما را تنظیم می‌کند و می‌رود سراغ خط بعد، یکی صبر می‌کند تا دما برسد."),
        ("list", ["نازل: `M104` (بدون صبر) و `M109` (با صبر).",
                  "بستر: `M140` (بدون صبر) و `M190` (با صبر).",
                  "`S0` یعنی خاموش."]),
        ("tip", "ترفند رایج: اول `M140` بستر و `M104` نازل را با هم شروع کنید، بعد `M190` و `M109` بگذارید. این‌طوری هر "
                "دو همزمان گرم می‌شوند و وقت تلف نمی‌شود."),
    ]),
    ("کبرا ۳ چه خط‌هایی را از فایل اجرا می‌کند؟", [
        ("p", "این مهم‌ترین نکتهٔ این راهنماست. وقتی پرینتر یک فایل را چاپ می‌کند، فقط این خط‌ها را اجرا می‌کند:"),
        ("list", ["خط‌هایی که با حرف **G**، **M** یا **T** شروع می‌شوند. فریمور فقط حرف اول را نگاه می‌کند، پس "
                  "دستورهایی مثل `TURN_OFF_HEATERS` و `MANUAL_PROBE` هم اجرا می‌شوند.",
                  "این چند دستور Klipper: `SET_VELOCITY_LIMIT`، `SET_PRESSURE_ADVANCE`، `SAVE_GCODE_STATE`، "
                  "`RESTORE_GCODE_STATE`، `TUNING_TOWER`، `SHAPER_CALIBRATE`، `SNAPSHOT` و دستورهای `EXCLUDE_OBJECT`."]),
        ("p", "هر خط دیگری، مثلاً `BED_MESH_CALIBRATE`، `SET_FAN_SPEED` یا `PAUSE`، **بدون هیچ پیامی** رد می‌شود. ستون «در "
              "فایل» در جدول دستورها همین را نشان می‌دهد."),
        ("tip", "روی فریمور اصلی راهی برای فرستادن یک دستور تکی از شبکه وجود ندارد. نه این برنامه و نه Orca نمی‌توانند "
                "مثل یک کنسول دستور بفرستند. G-code فقط داخل فایل چاپ به پرینتر می‌رسد."),
    ]),
    ("Start G-code پروفایل ما، خط‌به‌خط", [
        ("p", "در Orca: پروفایل پرینتر ← تب **Machine G-code** ← بخش **Machine start G-code**."),
        ("code", "G9111 bedTemp=[first_layer_bed_temperature] extruderTemp=[first_layer_temperature[initial_tool]]\n"
                 "M117\nM900 K0.051"),
        ("list", ["`G9111`: دستور اختصاصی Anycubic. بستر و نازل را گرم می‌کند، خانه می‌کند، نازل را تمیز می‌کند و خط "
                  "تمیزکاری می‌کشد. عبارت‌های داخل کروشه را Orca موقع اسلایس با دمای فیلامنت شما پر می‌کند.",
                  "`M117`: در کبرا ۳ به پرینتر می‌گوید «چاپ واقعی شروع شد». پاکش نکنید.",
                  "`M900 K0.051`: مقدار پیش‌فرض Pressure Advance. اگر برای فیلامنتی کالیبره کرده‌اید، در پروفایل فیلامنت "
                  "«Enable pressure advance» را روشن کنید تا مقدار خودش جایگزین شود."]),
        ("p", "بقیهٔ خط‌ها که با `;` شروع می‌شوند فقط اطلاعات‌اند و اجرا نمی‌شوند."),
    ]),
    ("End G-code، خط‌به‌خط", [
        ("code", "M400                    ; صبر کن تا حرکت‌ها تمام شود\n"
                 "G92 E0                  ; شمارندهٔ فیلامنت صفر\n"
                 "G1 E-2 F3600            ; 2mm عقب‌کشی تا نازل چکه نکند\n"
                 "G1 Z{max_layer_z+2} F900 ; نازل 2mm بالاتر از قطعه\n"
                 "G1 X250 Y220 F12000     ; نازل برود کنار و قطعه جلو بیاید\n"
                 "M140 S0                 ; بستر خاموش\n"
                 "M104 S0                 ; نازل خاموش\n"
                 "M107                    ; فن خاموش\n"
                 "M84                     ; موتورها آزاد"),
        ("p", "عبارت داخل `{ }` را Orca حساب می‌کند. `max_layer_z` یعنی ارتفاع بالاترین لایه."),
    ]),
    ("چندرنگ و ACE Pro", [
        ("p", "در فایل چندرنگ، هر جا رنگ عوض می‌شود Orca یک `T` می‌نویسد: `T0` فیلامنت اول، `T1` فیلامنت دوم و همین‌طور تا "
              "آخر. برش فیلامنت، برگرداندنش به ACE، آوردن فیلامنت بعدی و تخلیهٔ رنگ قبلی را خود پرینتر انجام می‌دهد."),
        ("p", "اینکه `T0` از کدام اسلات ACE بیاید، داخل فایل نیست؛ موقع شروع چاپ به پرینتر گفته می‌شود. این برنامه و پل "
              "ارتباطی Orca این نگاشت را خودکار از روی جنس و رنگ انجام می‌دهند، یا در صفحهٔ «فایل‌ها» دستی انتخابش "
              "می‌کنید."),
        ("tip", "مقدار تخلیه (Flush volume) را در Orca از دکمهٔ Flushing volumes کنار فیلامنت‌ها تنظیم کنید؛ برای "
                "رنگ روشن بعد از رنگ تیره عدد بزرگ‌تری لازم است."),
    ]),
    ("مثال‌های کاربردی", [
        ("p", "**توقف در یک لایه برای عوض کردن رنگ یا گذاشتن مهره:** در Orca روی لایهٔ مورد نظر در نوار لایه‌ها راست‌کلیک "
              "کنید و «Add pause» را بزنید. Orca آنجا `M600` می‌گذارد. پرینتر می‌ایستد و بعد از «ادامه» در صفحهٔ پرینتر "
              "چاپ ادامه پیدا می‌کند."),
        ("p", "**روشن شدن چراغ در شروع و خاموش شدنش در پایان:** خط اول را آخر Start G-code و خط دوم را آخر End G-code "
              "بگذارید (این دستور هنوز روی این پرینتر امتحان نشده):"),
        ("code", "M1011 S1   ; آخر Start G-code\nM1011 S0   ; آخر End G-code"),
        ("p", "**صبر برای خنک شدن بستر قبل از برداشتن قطعه** (برای PLA روی صفحهٔ PEI):"),
        ("code", "M190 S35   ; صبر کن تا بستر تا حدود 35 درجه خنک شود\nM140 S0    ; بعد بستر را کامل خاموش کن"),
        ("p", "در این فریمور `M190` و `M109` در هر دو جهت صبر می‌کنند: اگر دما بالاتر باشد، تا خنک شدن هم منتظر "
              "می‌مانند. خط دوم لازم است، وگرنه بستر روی 35 درجه روشن می‌ماند."),
        ("p", "**تغییر دما از یک ارتفاع به بعد:** در Orca روی لایه راست‌کلیک ← «Add custom G-code» و بنویسید:"),
        ("code", "M104 S215"),
        ("p", "**بالاتر بردن نازل در پایان برای قطعه‌های بلند:** در End G-code عدد `+2` را بیشتر کنید، ولی از ارتفاع 260 "
              "بالاتر نرود."),
    ]),
    ("نکته‌های ایمنی", [
        ("list", ["دمای نازل کبرا ۳ حداکثر 300 و دمای بستر حداکثر 120 درجه است.",
                  "قبل از حرکت با `G91`، مطمئن شوید محور جا دارد؛ مخصوصاً Z در انتهای قطعه‌های بلند.",
                  "دستورهای «داخلی Anycubic» را در فایل‌هایتان نگذارید. بعضی‌شان کالیبراسیون کارخانه را عوض می‌کنند.",
                  "هر تغییری در Start یا End G-code دادید، اول با یک مکعب کوچک امتحان کنید و کنار پرینتر بمانید.",
                  "اگر G-code از اینترنت کپی می‌کنید، دستورهای Marlin مثل `G29`، `M601` و `M73` در این پرینتر کار "
                  "نمی‌کنند."]),
    ]),
]


# ---------------------------------------------------------------------------- formatting helpers
_INLINE = re.compile(r"`([^`]+)`|\*\*([^*]+)\*\*")
# Latin words that contain a digit (G0, M600, 100mm/s, F6000) keep Latin digits in prose
_LATIN_NUM = re.compile(r"(?<![A-Za-z0-9_.])(?=[A-Za-z0-9_.]*[A-Za-z])(?=[A-Za-z0-9_.]*[0-9])[A-Za-z0-9_.]+(?:/[A-Za-z]+)?")
LATIN_FONT = "Vazirmatn"


def _plain(text: str) -> str:
    return _LATIN_NUM.sub(lambda m: f'<span style="font-family:{LATIN_FONT}">{m.group(0)}</span>', html.escape(text))


def to_html(text: str) -> str:
    """Escape and turn `code` / **bold** into HTML. Code is wrapped LTR so it isn't reordered in Persian text."""
    out, pos = [], 0
    for m in _INLINE.finditer(text):
        out.append(_plain(text[pos:m.start()]))
        if m.group(1) is not None:
            out.append(f'<code>⁦{html.escape(m.group(1))}⁩</code>')
        else:
            out.append(f"<b>{_plain(m.group(2))}</b>")
        pos = m.end()
    out.append(_plain(text[pos:]))
    return "".join(out)


def search(query: str = "", cat: str | None = None, level: str | None = None) -> list[GCode]:
    q = query.strip().lower()
    res = []
    for g in GCODES:
        if cat and g.cat != cat:
            continue
        if level and g.level != level:
            continue
        if q and not any(q in s.lower() for s in (g.code, g.title, g.desc, g.syntax, g.note)):
            continue
        res.append(g)
    return res
