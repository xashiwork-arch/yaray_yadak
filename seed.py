"""Seed initial realistic data for Yara Yadak specialized auto parts store."""

from __future__ import annotations

import json
import re
from pathlib import Path

from werkzeug.security import generate_password_hash

from db import build_search_blob, get_connection, init_db, normalize_code

VEHICLES = [
    # JAC
    ("JAC", "S5", 1394, 1403, "jac-s5"),
    ("JAC", "S3", 1396, 1403, "jac-s3"),
    ("JAC", "J5", 1392, 1398, "jac-j5"),
    ("JAC", "J4", 1397, 1403, "jac-j4"),
    ("JAC", "T8", 1399, 1403, "jac-t8"),
    ("JAC", "T9", 1402, 1404, "jac-t9"),
    # Lifan
    ("Lifan", "X60", 1391, 1398, "lifan-x60"),
    ("Lifan", "X50", 1394, 1397, "lifan-x50"),
    ("Lifan", "620", 1390, 1396, "lifan-620"),
    ("Lifan", "520", 1388, 1393, "lifan-520"),
    ("Lifan", "820", 1395, 1398, "lifan-820"),
    # MVM / Chery
    ("MVM / Chery", "X33", 1390, 1402, "mvm-x33"),
    ("MVM / Chery", "X22", 1396, 1403, "mvm-x22"),
    ("MVM / Chery", "315", 1391, 1400, "mvm-315"),
    ("MVM / Chery", "Tiggo 5", 1394, 1402, "chery-tiggo-5"),
    ("MVM / Chery", "Tiggo 7", 1396, 1403, "chery-tiggo-7"),
    # Other brands
    ("Geely", "Emgrand 7", 1392, 1396, "geely-emgrand-7"),
    ("Great Wall", "Wingle 5", 1392, 1398, "greatwall-wingle-5"),
    ("Brilliance", "H330", 1394, 1400, "brilliance-h330"),
]

SYSTEMS = [
    ("engine", "موتور", "Engine", "پیستون، رینگ، میل‌لنگ، سرسیلندر، سوپاپ، واشر", "engine"),
    ("gearbox", "گیربکس", "Transmission & Gearbox", "قطعات داخلی، پمپ روغن، شیر برقی، فیلتر گیربکس", "gearbox"),
    ("front-suspension", "جلوبندی", "Front Suspension", "طبق، سیبک، کمک‌فنر، بوش، میل موجگیر", "suspension"),
    ("rear-suspension", "عقب‌بندی", "Rear Suspension", "اکسل، فنر، کمک‌فنر، اتصالات و بوش اکسل", "rear"),
    ("brakes", "ترمز", "Braking System", "دیسک ترمز، لنت، کالیپر، بوستر، پمپ ترمز", "brake"),
    ("electrical", "برق و الکترونیک", "Electrical & ECU", "سنسور، ECU، سیم‌کشی، کوئل، شمع و وایر", "electric"),
    ("body", "بدنه", "Body & Exterior", "چراغ، سپر، آینه، قفل، دستگیره، جلوپنجره", "body"),
    ("cooling", "خنک‌کننده", "Cooling System", "رادیاتور، واترپمپ، ترموستات، فن و شلنگ‌ها", "cooling"),
    ("fuel", "سوخت‌رسانی", "Fuel System", "پمپ بنزین، انژکتور، ریل سوخت، فیلتر بنزین", "fuel"),
    ("drivetrain", "انتقال نیرو", "Drivetrain", "پلوس، مشعلی، گاردان، دیفرانسیل، کیت کلاچ", "drivetrain"),
]

PRODUCTS_SEED = [
    # Brakes
    {
        "sku": "YY-1001",
        "name_fa": "لنت ترمز جلو سرامیکی جک S5 (توربو و دنده‌ای)",
        "name_en": "Front Brake Pad Set JAC S5",
        "oem_code": "3501130U1510",
        "alt_codes": "3501130-U1510, MDB3280, SP1405",
        "warehouse_code": "WH-A-101",
        "system_slug": "brakes",
        "manufacturer": "JAC Genuine",
        "authenticity": "اصلی (Genuine)",
        "authenticity_note": "بسته‌بندی اصلی کارخانه JAC با هولوگرام استعلام اصالت",
        "warranty_terms": "ضمانت اصالت و سلامت فیزیکی؛ ۷ روز مهلت مرجوعی در صورت عدم نصب",
        "image_url": "/static/img/part-brake.svg",
        "stock_qty": 48,
        "warehouse_location": "انبار مرکزی تهران - راهرو A، قفسه ۱۲",
        "retail_price": 1850000,
        "wholesale_price": 1520000,
        "wholesale_tier2_price": 1440000,
        "specs": {"جنس اصطکاکی": "سرامیکی کم‌صدا", "محور": "جلو", "سنسور سایش": "دارد", "کشور سازنده": "چین (OEM)"},
        "description_fa": "لنت ترمز جلو اصلی جک S5 با فرمولاسیون سرامیکی بدون ایجاد سوت و گرده سیاه روی رینگ. مناسب برای نسخه اتوماتیک توربو و دنده‌ای.",
        "vehicles": [("jac-s5", 1394, 1403, "مناسب موتور ۲۰۰۰ توربو و ۱۵۰۰ GDI")],
        "featured": 1,
    },
    {
        "sku": "YY-1002",
        "name_fa": "لنت ترمز جلو ماندو کره مناسب جک S5",
        "name_en": "Mando Front Brake Pad JAC S5",
        "oem_code": "MPH-S5-3501",
        "alt_codes": "3501130U1510-ALT, MANDO-S5",
        "warehouse_code": "WH-A-102",
        "system_slug": "brakes",
        "manufacturer": "Mando (کره جنوبی)",
        "authenticity": "افترمارکت درجه یک",
        "authenticity_note": "تولید شرکت ماندو کره جنوبی، جایگزین تأییدشده فنی برای کد 3501130U1510",
        "warranty_terms": "ضمانت ۶ ماهه در برابر صدای غیرعادی و شیشه‌ای شدن",
        "image_url": "/static/img/part-brake.svg",
        "stock_qty": 32,
        "warehouse_location": "انبار مرکزی تهران - راهرو A، قفسه ۱۳",
        "retail_price": 1490000,
        "wholesale_price": 1240000,
        "wholesale_tier2_price": 1180000,
        "specs": {"جنس اصطکاکی": "نیمه‌سرامیک", "محور": "جلو", "تولیدکننده": "Mando Korea"},
        "description_fa": "جایگزین اقتصادی و باکیفیت کره‌ای برای جک S5 با قدرت ترمزگیری بالا در دمای کاری سنگین.",
        "vehicles": [("jac-s5", 1394, 1403, "تطبیق کامل با کالیپر فابریک")],
        "featured": 0,
    },
    {
        "sku": "YY-1003",
        "name_fa": "دیسک ترمز جلو خنک‌شونده ام‌وی‌ام X33 و تیگو ۵",
        "name_en": "Front Ventilated Brake Disc MVM X33 / Tiggo 5",
        "oem_code": "T11-3501075",
        "alt_codes": "T113501075, T21-3501075",
        "warehouse_code": "WH-A-108",
        "system_slug": "brakes",
        "manufacturer": "Chery OEM",
        "authenticity": "OEM",
        "authenticity_note": "چدن آلیاژی بالانس‌شده طبق استاندارد خطوط مونتاژ چری",
        "warranty_terms": "ضمانت اصالت و تاب‌نداشتن در زمان تحویل",
        "image_url": "/static/img/part-disc.svg",
        "stock_qty": 22,
        "warehouse_location": "انبار سنگین - پالت B4",
        "retail_price": 2650000,
        "wholesale_price": 2240000,
        "wholesale_tier2_price": 2120000,
        "specs": {"قطر": "۲۹۵ میلی‌متر", "نوع": "خنک‌شونده (Ventilated)", "تعداد پیچ": "۵ پیچ"},
        "description_fa": "یک رکورد یکتا سازگار با مدل‌های MVM X33 S، X33 نیو و چری تیگو ۵. مقاومت حرارتی بالا برای جلوگیری از تاب برداشتن.",
        "vehicles": [
            ("mvm-x33", 1393, 1402, "نسخه X33 S و X33 AT"),
            ("chery-tiggo-5", 1394, 1402, "تیپ لاکچری و اکسلنت"),
        ],
        "featured": 1,
    },
    {
        "sku": "YY-1004",
        "name_fa": "لنت ترمز عقب مشترک لیفان X60 و ام‌وی‌ام X33",
        "name_en": "Rear Brake Pad Set Lifan X60 / MVM X33",
        "oem_code": "S3502140",
        "alt_codes": "T11-3502090, LF-X60-RP",
        "warehouse_code": "WH-A-112",
        "system_slug": "brakes",
        "manufacturer": "PHG Genuine",
        "authenticity": "OEM",
        "authenticity_note": "بسته‌بندی تجاری مورد تأیید تعمیرگاه‌های تخصصی",
        "warranty_terms": "۷ روز ضمانت بازگشت در صورت مغایرت فنی",
        "image_url": "/static/img/part-brake.svg",
        "stock_qty": 60,
        "warehouse_location": "انبار مرکزی تهران - راهرو A، قفسه ۱۸",
        "retail_price": 890000,
        "wholesale_price": 710000,
        "wholesale_tier2_price": 670000,
        "specs": {"محور": "عقب", "جنس": "بدون آزبست"},
        "description_fa": "قطعه مشترک بین لیفان X60 و MVM X33 قدیم و نیو با عمر طولانی و بدون صدا.",
        "vehicles": [
            ("lifan-x60", 1391, 1398, "دنده‌ای و اتوماتیک"),
            ("mvm-x33", 1390, 1400, "تطبیق با کالیپر عقب فابریک"),
        ],
        "featured": 0,
    },
    # Engine
    {
        "sku": "YY-2001",
        "name_fa": "کیت کامل تسمه تایم و بلبرینگ‌های جک S5 و جک J5",
        "name_en": "Timing Belt Kit JAC S5 / J5",
        "oem_code": "1004010GG010",
        "alt_codes": "1004010-GG010, TBK-JACS5, 1021010GG010",
        "warehouse_code": "WH-B-201",
        "system_slug": "engine",
        "manufacturer": "JAC Genuine",
        "authenticity": "اصلی (Genuine)",
        "authenticity_note": "شامل تسمه اصلی تقویت‌شده + بلبرینگ تایم هرزگرد و سفت‌کن اورجینال",
        "warranty_terms": "ضمانت اصالت قطعه و گارانتی ۶۰ هزار کیلومتر در صورت نصب توسط تعمیرکار مجاز",
        "image_url": "/static/img/part-engine.svg",
        "stock_qty": 29,
        "warehouse_location": "انبار مرکزی تهران - راهرو B، قفسه ۴",
        "retail_price": 4650000,
        "wholesale_price": 3980000,
        "wholesale_tier2_price": 3790000,
        "specs": {"موتور سازگار": "۲۰۰۰ سی‌سی توربو / ۱۸۰۰", "اجزا": "تسمه + سفت‌کن + هرزگرد", "کیلومتر تعویض": "۶۰,۰۰۰ کیلومتر"},
        "description_fa": "کیت کامل تایمینگ موتور برای جک S5 (۲۰۰۰ توربو) و جک J5 اتوماتیک. از خرید تسمه‌های متفرقه برای جلوگیری از آسیب به سوپاپ‌ها پرهیز کنید.",
        "vehicles": [
            ("jac-s5", 1394, 1401, "فقط موتور ۲۰۰۰ توربو (۱.۵ GDI زنجیری است)"),
            ("jac-j5", 1392, 1398, "موتور ۱۸۰۰ اتوماتیک"),
        ],
        "featured": 1,
    },
    {
        "sku": "YY-2002",
        "name_fa": "کیت تسمه تایم INA آلمان مناسب جک S5 توربو",
        "name_en": "INA Timing Belt Kit for JAC S5",
        "oem_code": "INA-530064210",
        "alt_codes": "1004010GG010-INA, 530064210",
        "warehouse_code": "WH-B-202",
        "system_slug": "engine",
        "manufacturer": "INA Schaeffler (آلمان)",
        "authenticity": "افترمارکت درجه یک",
        "authenticity_note": "بلبرینگ‌های آلمانی INA با تسمه تقویتی EPDM؛ جایگزین رده‌بالای کد 1004010GG010",
        "warranty_terms": "ضمانت اصالت وارداتی و ۷۰ هزار کیلومتر کارکرد",
        "image_url": "/static/img/part-engine.svg",
        "stock_qty": 14,
        "warehouse_location": "انبار مرکزی تهران - راهرو B، قفسه ۵",
        "retail_price": 5400000,
        "wholesale_price": 4680000,
        "wholesale_tier2_price": 4490000,
        "specs": {"برند": "INA Germany", "تکنولوژی تسمه": "الیاف آرامید مقاوم در حرارت بالا"},
        "description_fa": "بهترین جایگزین اروپایی کیت تایم جک S5 برای شرایط رانندگی پرفشار و دمای بالای توربوشارژ.",
        "vehicles": [("jac-s5", 1394, 1401, "موتور ۲۰۰۰ توربو")],
        "featured": 0,
    },
    {
        "sku": "YY-2003",
        "name_fa": "فیلتر روغن اصلی موتور مشترک جک S3، S5 و J4",
        "name_en": "Genuine Oil Filter JAC S3 / S5 / J4",
        "oem_code": "1017100GG010",
        "alt_codes": "1017100-GG010, OF-JAC-01",
        "warehouse_code": "WH-B-210",
        "system_slug": "engine",
        "manufacturer": "JAC Genuine",
        "authenticity": "اصلی (Genuine)",
        "authenticity_note": "دارای سوپاپ یک‌طرفه ضد برگشت روغن اصلی",
        "warranty_terms": "ضمانت اصالت و پلمپ کارخانه",
        "image_url": "/static/img/part-filter.svg",
        "stock_qty": 180,
        "warehouse_location": "انبار مرکزی تهران - راهرو B، قفسه ۲",
        "retail_price": 245000,
        "wholesale_price": 185000,
        "wholesale_tier2_price": 170000,
        "specs": {"نوع رزوه": "M20x1.5", "سوپاپ بای‌پس": "دارد"},
        "description_fa": "فیلتر روغن پرمصرف اصلی مناسب طیف گسترده‌ای از محصولات جک و لیفان (یک رکورد برای همه مدل‌های سازگار).",
        "vehicles": [
            ("jac-s5", 1394, 1403, ""),
            ("jac-s3", 1396, 1403, ""),
            ("jac-j4", 1397, 1403, ""),
            ("jac-j5", 1392, 1398, ""),
        ],
        "featured": 1,
    },
    {
        "sku": "YY-2004",
        "name_fa": "واشر سرسیلندر چندلایه فلزی تیگو ۷ و آریزو ۶",
        "name_en": "MLS Cylinder Head Gasket Tiggo 7",
        "oem_code": "E4T15-1003080",
        "alt_codes": "E4T151003080, CH-HG-T7",
        "warehouse_code": "WH-B-219",
        "system_slug": "engine",
        "manufacturer": "Chery Genuine",
        "authenticity": "اصلی (Genuine)",
        "authenticity_note": "واشر استیل چندلایه (MLS) مخصوص موتور ۱.۵ توربو چری",
        "warranty_terms": "ضمانت اصالت؛ غیرقابل مرجوعی پس از باز شدن وکیوم",
        "image_url": "/static/img/part-engine.svg",
        "stock_qty": 11,
        "warehouse_location": "انبار مرکزی تهران - راهرو B، قفسه ۲۱",
        "retail_price": 1950000,
        "wholesale_price": 1680000,
        "wholesale_tier2_price": 1590000,
        "specs": {"جنس": "استیل ۳ لایه MLS", "کد موتور": "SQRE4T15B"},
        "description_fa": "واشر سرسیلندر اورجینال موتور توربو E4T15 چری تیگو ۷ با آب‌بندی کامل کمپرس.",
        "vehicles": [("chery-tiggo-7", 1396, 1403, "موتور ۱.۵ لیتر توربو")],
        "featured": 0,
    },
    # Gearbox
    {
        "sku": "YY-3001",
        "name_fa": "فیلتر گیربکس اتوماتیک CVT لیفان X60 و جک S3",
        "name_en": "CVT Transmission Filter Lifan X60 / JAC S3",
        "oem_code": "CVT-VT2-1701",
        "alt_codes": "VT2-FLT-01, 1701300U8510",
        "warehouse_code": "WH-C-301",
        "system_slug": "gearbox",
        "manufacturer": "Punch Powertrain OEM",
        "authenticity": "OEM",
        "authenticity_note": "تولیدکننده اصلی گیربکس CVT پانچ بلژیک",
        "warranty_terms": "ضمانت اصالت و همراه با اورینگ آب‌بندی",
        "image_url": "/static/img/part-gearbox.svg",
        "stock_qty": 26,
        "warehouse_location": "انبار مرکزی تهران - راهرو C، قفسه ۶",
        "retail_price": 1180000,
        "wholesale_price": 960000,
        "wholesale_tier2_price": 910000,
        "specs": {"مدل گیربکس": "Punch VT2 / VT3", "اقلام همراه": "واشر کارتل + اورینگ"},
        "description_fa": "فیلتر داخلی گیربکس CVT مناسب خودروهای مجهز به گیربکس پانچ شامل جک S3، لیفان X60 اتومات و لیفان X50.",
        "vehicles": [
            ("jac-s3", 1396, 1403, "گیربکس CVT"),
            ("lifan-x60", 1394, 1398, "نسخه اتوماتیک"),
            ("lifan-x50", 1394, 1397, "نسخه اتوماتیک"),
        ],
        "featured": 1,
    },
    {
        "sku": "YY-3002",
        "name_fa": "ساعت (بلوک هیدرولیک) گیربکس دوکلاچه DCT جک S5",
        "name_en": "DCT Mechatronic Valve Body JAC S5",
        "oem_code": "1700010U8520",
        "alt_codes": "1700010-U8520, DCT6-VB-S5",
        "warehouse_code": "WH-C-309",
        "system_slug": "gearbox",
        "manufacturer": "JAC Genuine",
        "authenticity": "اصلی (Genuine)",
        "authenticity_note": "کالای فنی تخصصی با سریال کارخانه و تست بنچ",
        "warranty_terms": "ضمانت سلامت اولیه و تطبیق پارت‌نامبر (نیازمند استعلام موجودی روز)",
        "image_url": "/static/img/part-gearbox.svg",
        "stock_qty": 0,
        "warehouse_location": "سفارش ویژه / تأمین از انبار واردات",
        "retail_price": 38500000,
        "wholesale_price": 34900000,
        "wholesale_tier2_price": 33500000,
        "specs": {"نوع گیربکس": "6DCT دوکلاچه تر", "تعداد شیر برقی": "۶ عدد"},
        "description_fa": "بلوک هیدرولیک و شیرهای برقی گیربکس ۶ سرعته دوکلاچه جک S5. در صورت ناموجود بودن امکان ثبت استعلام تأمین فوری وجود دارد.",
        "vehicles": [("jac-s5", 1395, 1403, "نسخه اتوماتیک دوکلاچه")],
        "featured": 0,
    },
    # Front suspension
    {
        "sku": "YY-4001",
        "name_fa": "طبق کامل جلو راست (با بوش و سیبک) ام‌وی‌ام X33",
        "name_en": "Front Right Lower Control Arm MVM X33",
        "oem_code": "T11-2909020",
        "alt_codes": "T112909020, CA-X33-RH",
        "warehouse_code": "WH-D-401",
        "system_slug": "front-suspension",
        "manufacturer": "Chery Genuine",
        "authenticity": "اصلی (Genuine)",
        "authenticity_note": "فولاد فورج با بوش‌های لاستیکی مقاوم در برابر پارگی",
        "warranty_terms": "ضمانت ۶ ماهه بوش و سیبک",
        "image_url": "/static/img/part-suspension.svg",
        "stock_qty": 19,
        "warehouse_location": "انبار سنگین - قفسه D3",
        "retail_price": 2380000,
        "wholesale_price": 1990000,
        "wholesale_tier2_price": 1890000,
        "specs": {"سمت": "جلو راست (شاگرد)", "اجزا": "طبق + سیبک + دو عدد بوش"},
        "description_fa": "طبق کامل جلو سمت راست مناسب تمامی تیپ‌های MVM X33 و چری تیگو ۵ (طراحی تقویت‌شده).",
        "vehicles": [
            ("mvm-x33", 1390, 1402, "تمامی مدل‌ها"),
            ("chery-tiggo-5", 1394, 1402, "نسل اول و فیس‌لیفت"),
        ],
        "featured": 1,
    },
    {
        "sku": "YY-4002",
        "name_fa": "کمک‌فنر جلو گازی-روغنی جک S5 (چپ و راست)",
        "name_en": "Front Shock Absorber JAC S5",
        "oem_code": "2905100U1510",
        "alt_codes": "2905200U1510, SA-JACS5-F",
        "warehouse_code": "WH-D-408",
        "system_slug": "front-suspension",
        "manufacturer": "JAC Genuine",
        "authenticity": "اصلی (Genuine)",
        "authenticity_note": "گازی-روغنی دو لوله با کورس استاندارد شاسی‌بلند",
        "warranty_terms": "ضمانت ۶ ماهه در برابر روغن‌زدگی",
        "image_url": "/static/img/part-suspension.svg",
        "stock_qty": 16,
        "warehouse_location": "انبار سنگین - قفسه D9",
        "retail_price": 3250000,
        "wholesale_price": 2780000,
        "wholesale_tier2_price": 2650000,
        "specs": {"نوع": "گازی-روغنی", "محور": "جلو"},
        "description_fa": "کمک‌فنر جلو اصلی جک S5 با جذب ضربه نرم و پایداری در پیچ‌ها.",
        "vehicles": [("jac-s5", 1394, 1403, "")],
        "featured": 0,
    },
    {
        "sku": "YY-4003",
        "name_fa": "سیبک زیر طبق لیفان X60 و لیفان 620",
        "name_en": "Lower Ball Joint Lifan X60 / 620",
        "oem_code": "S2904110",
        "alt_codes": "L2904110, BJ-LF-X60",
        "warehouse_code": "WH-D-415",
        "system_slug": "front-suspension",
        "manufacturer": "CTR (کره)",
        "authenticity": "افترمارکت درجه یک",
        "authenticity_note": "تولید CTR کره با گردگیر مقاوم و گریس‌خور استاندارد",
        "warranty_terms": "ضمانت اصالت و سلامت گردگیر",
        "image_url": "/static/img/part-suspension.svg",
        "stock_qty": 44,
        "warehouse_location": "انبار مرکزی تهران - راهرو D، قفسه ۲",
        "retail_price": 620000,
        "wholesale_price": 510000,
        "wholesale_tier2_price": 480000,
        "specs": {"برند": "CTR Korea", "تعداد پیچ": "۳ پیچ"},
        "description_fa": "سیبک زیر طبق با دوام بالا، مشترک بین لیفان X60 و لیفان 620 (۱۶۰۰ و ۱۸۰۰).",
        "vehicles": [
            ("lifan-x60", 1391, 1398, ""),
            ("lifan-620", 1390, 1396, "۱۶۰۰ و ۱۸۰۰ تلنت"),
        ],
        "featured": 0,
    },
    # Rear suspension
    {
        "sku": "YY-5001",
        "name_fa": "بوش اکسل عقب ام‌وی‌ام X22 و ۳۱۵ (مجموعه ۲ عددی)",
        "name_en": "Rear Axle Bushings MVM X22 / 315",
        "oem_code": "A13-3301030",
        "alt_codes": "A133301030, RB-X22-315",
        "warehouse_code": "WH-E-501",
        "system_slug": "rear-suspension",
        "manufacturer": "Chery Genuine",
        "authenticity": "اصلی (Genuine)",
        "authenticity_note": "لاستیک ولکانیزه‌شده با هسته فلزی سنگین",
        "warranty_terms": "ضمانت اصالت و ۷ روز مهلت مرجوعی",
        "image_url": "/static/img/part-suspension.svg",
        "stock_qty": 52,
        "warehouse_location": "انبار مرکزی تهران - راهرو E، قفسه ۱",
        "retail_price": 780000,
        "wholesale_price": 630000,
        "wholesale_tier2_price": 595000,
        "specs": {"تعداد در بسته": "۲ عدد (چپ و راست)", "جنس": "لاستیک طبیعی NR + فولاد"},
        "description_fa": "بوش اکسل عقب اصلی برای رفع کوبش و صدای تق‌تق عقب خودرو در مدل‌های MVM 315 و X22.",
        "vehicles": [
            ("mvm-x22", 1396, 1403, ""),
            ("mvm-315", 1391, 1400, "هاچ‌بک و سدان"),
        ],
        "featured": 0,
    },
    # Electrical
    {
        "sku": "YY-6001",
        "name_fa": "کوئل دوبل جک S5 و جک J5 (۴ پین)",
        "name_en": "Ignition Coil JAC S5 / J5",
        "oem_code": "3705100GG010",
        "alt_codes": "3705100-GG010, IC-JACS5",
        "warehouse_code": "WH-F-601",
        "system_slug": "electrical",
        "manufacturer": "Delphi OEM",
        "authenticity": "OEM",
        "authenticity_note": "تولید تحت لیسانس دلفای با مقاومت سیم‌پیچ استاندارد",
        "warranty_terms": "ضمانت تست سلامت برق (قبل از نصب بررسی شود)",
        "image_url": "/static/img/part-electric.svg",
        "stock_qty": 24,
        "warehouse_location": "انبار قطعات برقی - قفسه F1",
        "retail_price": 1720000,
        "wholesale_price": 1450000,
        "wholesale_tier2_price": 1380000,
        "specs": {"ولتاژ": "۱۲ ولت", "تعداد پین": "۴ پین"},
        "description_fa": "کوئل جرقه‌زنی اصلی برای رفع ریپ زدن و خطای Misfire موتورهای جک S5 توربو و جک J5.",
        "vehicles": [
            ("jac-s5", 1394, 1401, "موتور ۲۰۰۰ توربو"),
            ("jac-j5", 1392, 1398, "موتور ۱۸۰۰"),
        ],
        "featured": 1,
    },
    {
        "sku": "YY-6002",
        "name_fa": "سنسور اکسیژن بالا (۴ سیم) چری تیگو ۵، تیگو ۷ و X33",
        "name_en": "Upstream Oxygen Sensor Chery Tiggo 5 / 7 / X33",
        "oem_code": "F01R00C077",
        "alt_codes": "0258010077, J69-1205110, OS-BOSCH-077",
        "warehouse_code": "WH-F-608",
        "system_slug": "electrical",
        "manufacturer": "Bosch (بوش)",
        "authenticity": "اصلی (Genuine)",
        "authenticity_note": "سنسور بوش اورجینال با سوکت فابریک بدون نیاز به سیم‌چینی",
        "warranty_terms": "ضمانت اصالت بارکد بوش",
        "image_url": "/static/img/part-electric.svg",
        "stock_qty": 17,
        "warehouse_location": "انبار قطعات برقی - قفسه F4",
        "retail_price": 2450000,
        "wholesale_price": 2120000,
        "wholesale_tier2_price": 1990000,
        "specs": {"نوع": "۴ سیم گرمکن‌دار", "طول سیم": "۴۵ سانتی‌متر"},
        "description_fa": "سنسور اکسیژن بالادست منیفولد دود؛ کاهش مصرف سوخت و رفع خطای چک موتور.",
        "vehicles": [
            ("chery-tiggo-5", 1394, 1402, ""),
            ("chery-tiggo-7", 1396, 1403, ""),
            ("mvm-x33", 1395, 1402, "نسخه S و New"),
        ],
        "featured": 1,
    },
    {
        "sku": "YY-6003",
        "name_fa": "شمع موتور ایریدیوم سوزنی دنسو (ست ۴ عددی) خودروهای توربو",
        "name_en": "Denso Iridium Spark Plugs (Set of 4)",
        "oem_code": "IK20TT-4P",
        "alt_codes": "IK20TT, 3707100E4T15, SP-TURBO-4",
        "warehouse_code": "WH-F-615",
        "system_slug": "electrical",
        "manufacturer": "Denso (ژاپن)",
        "authenticity": "اصلی (Genuine)",
        "authenticity_note": "الکترود مرکزی ۰.۴ میلی‌متری ایریدیوم + پلاتینیوم",
        "warranty_terms": "ضمانت اصالت لیزری دنسو ژاپن",
        "image_url": "/static/img/part-electric.svg",
        "stock_qty": 38,
        "warehouse_location": "انبار قطعات برقی - قفسه F6",
        "retail_price": 2150000,
        "wholesale_price": 1820000,
        "wholesale_tier2_price": 1740000,
        "specs": {"آچار": "۱۶ میلی‌متر", "عمر مفید": "۸۰,۰۰۰ کیلومتر", "تعداد": "۴ عدد"},
        "description_fa": "ست ۴ عددی شمع ایریدیوم اصلی مناسب موتورهای تنفس طبیعی و توربوشارژ جک S5، تیگو ۷ و لیفان 820.",
        "vehicles": [
            ("jac-s5", 1394, 1403, ""),
            ("chery-tiggo-7", 1396, 1403, ""),
            ("lifan-820", 1395, 1398, ""),
            ("geely-emgrand-7", 1392, 1396, ""),
        ],
        "featured": 0,
    },
    # Cooling
    {
        "sku": "YY-7001",
        "name_fa": "واترپمپ اصلی جک S5، S3 و لیفان X60",
        "name_en": "Water Pump Assembly JAC S5 / Lifan X60",
        "oem_code": "1307010GG010",
        "alt_codes": "1307010-GG010, WP-S5-01",
        "warehouse_code": "WH-G-701",
        "system_slug": "cooling",
        "manufacturer": "JAC Genuine",
        "authenticity": "اصلی (Genuine)",
        "authenticity_note": "پروانه فلزی و فیبر و فنر سرامیکی مقاوم در دمای بالا",
        "warranty_terms": "ضمانت ۶ ماهه نشتی کاسه‌نمد",
        "image_url": "/static/img/part-cooling.svg",
        "stock_qty": 21,
        "warehouse_location": "انبار مرکزی تهران - راهرو G، قفسه ۲",
        "retail_price": 1640000,
        "wholesale_price": 1360000,
        "wholesale_tier2_price": 1290000,
        "specs": {"جنس پروانه": "فلزی", "اقلام همراه": "واشر آب‌بندی اصلی"},
        "description_fa": "واترپمپ با گردش آب بهینه و جلوگیری از جوش آوردن موتور در ترافیک تابستانی.",
        "vehicles": [
            ("jac-s5", 1394, 1401, "موتور ۲۰۰۰ توربو"),
            ("jac-j5", 1392, 1398, "موتور ۱۸۰۰"),
        ],
        "featured": 0,
    },
    {
        "sku": "YY-7002",
        "name_fa": "رادیاتور آب آلومینیومی جک T8 و T9",
        "name_en": "Aluminum Water Radiator JAC T8 / T9",
        "oem_code": "1301100P3010",
        "alt_codes": "1301100-P3010, RAD-T8",
        "warehouse_code": "WH-G-710",
        "system_slug": "cooling",
        "manufacturer": "JAC Genuine",
        "authenticity": "اصلی (Genuine)",
        "authenticity_note": "هسته آلومینیومی ۲۶ میلی‌متری دو لول با مخزن تقویت‌شده",
        "warranty_terms": "ضمانت تست فشار کارخانه",
        "image_url": "/static/img/part-cooling.svg",
        "stock_qty": 7,
        "warehouse_location": "انبار بدنه و رادیاتور - قفسه R4",
        "retail_price": 7800000,
        "wholesale_price": 6850000,
        "wholesale_tier2_price": 6550000,
        "specs": {"ضخامت شبکه": "۲۶ میلی‌متر", "جنس": "آلومینیوم کوره ای"},
        "description_fa": "رادیاتور اصلی پیکاپ جک T8 و T9 مناسب شرایط آفرود و حمل بار سنگین.",
        "vehicles": [
            ("jac-t8", 1399, 1403, ""),
            ("jac-t9", 1402, 1404, ""),
        ],
        "featured": 0,
    },
    # Fuel
    {
        "sku": "YY-8001",
        "name_fa": "مجموعه کامل پمپ بنزین داخل باک ام‌وی‌ام X22 و ۳۱۵ نیو",
        "name_en": "Fuel Pump Module Assembly MVM X22 / 315",
        "oem_code": "J42-1106610",
        "alt_codes": "J421106610, FP-X22-OEM",
        "warehouse_code": "WH-H-801",
        "system_slug": "fuel",
        "manufacturer": "Chery Genuine",
        "authenticity": "اصلی (Genuine)",
        "authenticity_note": "شامل مغزی پمپ، شناور درجه بنزین، صافی و رگولاتور فشار",
        "warranty_terms": "ضمانت اصالت و تست فشار ۳.۸ بار",
        "image_url": "/static/img/part-fuel.svg",
        "stock_qty": 15,
        "warehouse_location": "انبار مرکزی تهران - راهرو H، قفسه ۵",
        "retail_price": 3450000,
        "wholesale_price": 2950000,
        "wholesale_tier2_price": 2800000,
        "specs": {"فشار کاری": "۳.۸ بار", "شامل شناور": "بله"},
        "description_fa": "مجموعه کامل پمپ بنزین و گیج باک با موتور پرقدرت و کم‌صدا.",
        "vehicles": [
            ("mvm-x22", 1396, 1403, ""),
            ("mvm-315", 1394, 1400, "نیو فیس"),
        ],
        "featured": 0,
    },
    # Body
    {
        "sku": "YY-9001",
        "name_fa": "چراغ جلو سمت راست (دی‌لایت‌دار) جک S5 نیوفیس",
        "name_en": "Right Headlight Assembly JAC S5",
        "oem_code": "4121200U1510",
        "alt_codes": "4121200-U1510, HL-S5-RH",
        "warehouse_code": "WH-J-901",
        "system_slug": "body",
        "manufacturer": "JAC Genuine",
        "authenticity": "اصلی (Genuine)",
        "authenticity_note": "دارای لنز شفاف پلی‌کربنات ضد زردشدگی و موتور تنظیم ارتفاع",
        "warranty_terms": "ضمانت سلامت شکستگی در ارسال با بسته‌بندی حبابی ایمن",
        "image_url": "/static/img/part-body.svg",
        "stock_qty": 6,
        "warehouse_location": "انبار بدنه - طبقه ۲، قفسه L3",
        "retail_price": 9400000,
        "wholesale_price": 8250000,
        "wholesale_tier2_price": 7900000,
        "specs": {"سمت": "راست (شاگرد)", "تنظیم ارتفاع برقی": "دارد", "دی‌لایت LED": "دارد"},
        "description_fa": "چراغ جلو کامل اصلی جک S5 با پرتاب نور استاندارد کارخانه و نوار دی‌لایت یکدست.",
        "vehicles": [("jac-s5", 1394, 1403, "")],
        "featured": 1,
    },
    {
        "sku": "YY-9002",
        "name_fa": "آینه بغل تاشو برقی گرمکن‌دار چپ لیفان X60",
        "name_en": "Left Side Wing Mirror Lifan X60",
        "oem_code": "S8202100B1",
        "alt_codes": "S8202100-B1, WM-X60-LH",
        "warehouse_code": "WH-J-908",
        "system_slug": "body",
        "manufacturer": "Lifan OEM",
        "authenticity": "OEM",
        "authenticity_note": "۷ سیم با راهنما LED و موتور تاشو برقی",
        "warranty_terms": "ضمانت سلامت موتور و راهنما در تحویل",
        "image_url": "/static/img/part-body.svg",
        "stock_qty": 0,
        "warehouse_location": "ناموجود موقت - قابل استعلام فوری",
        "retail_price": 3600000,
        "wholesale_price": 3100000,
        "wholesale_tier2_price": 2950000,
        "specs": {"سمت": "چپ (راننده)", "رنگ قاب": "خام آماده رنگ"},
        "description_fa": "آینه بغل کامل لیفان X60. در حال حاضر موجودی این کد صفر است؛ برای استعلام قیمت و زمان تحویل ثبت درخواست کنید.",
        "vehicles": [("lifan-x60", 1391, 1398, "")],
        "featured": 0,
    },
    # Drivetrain
    {
        "sku": "YY-9501",
        "name_fa": "کیت کامل کلاچ (دیسک، صفحه و بلبرینگ) والئو مناسب جک J4 و لیفان 620",
        "name_en": "Valeo Clutch Kit JAC J4 / Lifan 620",
        "oem_code": "1601100U8010",
        "alt_codes": "VALEO-828410, CK-J4-LF620",
        "warehouse_code": "WH-K-951",
        "system_slug": "drivetrain",
        "manufacturer": "Valeo (والئو)",
        "authenticity": "افترمارکت درجه یک",
        "authenticity_note": "صفحه کلاچ نرم با فنرهای دوبل ضد لرزش",
        "warranty_terms": "ضمانت اصالت حک لیزری والئو",
        "image_url": "/static/img/part-drivetrain.svg",
        "stock_qty": 18,
        "warehouse_location": "انبار سنگین - قفسه K2",
        "retail_price": 4950000,
        "wholesale_price": 4250000,
        "wholesale_tier2_price": 4050000,
        "specs": {"قطر صفحه": "۲۱۵ میلی‌متر", "تعداد خار": "۲۰ خار", "اقلام": "دیسک + صفحه + بلبرینگ"},
        "description_fa": "کیت کلاچ نرم و بادوام مناسب خودروهای دنده‌ای جک J4 و لیفان 620 / 520 و برلیانس H330.",
        "vehicles": [
            ("jac-j4", 1397, 1403, "نسخه دنده‌ای"),
            ("lifan-620", 1390, 1396, "موتور ۱۶۰۰ و ۱۸۰۰"),
            ("brilliance-h330", 1394, 1400, "موتور ۱۵۰۰ و ۱۶۵۰ دنده‌ای"),
        ],
        "featured": 1,
    },
    {
        "sku": "YY-9502",
        "name_fa": "پلوس کامل جلو راست گریت‌وال وینگل ۵ و جک T8",
        "name_en": "Front Right CV Axle Shaft Wingle 5 / JAC T8",
        "oem_code": "2303200P3010",
        "alt_codes": "2303200-K00, AXLE-T8-RH",
        "warehouse_code": "WH-K-958",
        "system_slug": "drivetrain",
        "manufacturer": "JAC Genuine",
        "authenticity": "اصلی (Genuine)",
        "authenticity_note": "شامل سرپلوس، مشعلی، گردگیر و گریس مولیبدن",
        "warranty_terms": "ضمانت اصالت و ۳ ماه ضمانت لرزش",
        "image_url": "/static/img/part-drivetrain.svg",
        "stock_qty": 9,
        "warehouse_location": "انبار سنگین - پالت K7",
        "retail_price": 6900000,
        "wholesale_price": 5950000,
        "wholesale_tier2_price": 5700000,
        "specs": {"سمت": "جلو راست", "مناسب خودرو": "دو دیفرانسیل 4WD"},
        "description_fa": "پلوس کامل یکپارچه آماده نصب برای سیستم انتقال نیروی دو دیفرانسیل جک T8 و وینگل ۵.",
        "vehicles": [
            ("jac-t8", 1399, 1403, "دو دیفرانسیل"),
            ("greatwall-wingle-5", 1392, 1398, "دو دیفرانسیل"),
        ],
        "featured": 0,
    },
    {
        "sku": "YY-9503",
        "name_fa": "صافی بنزین فلزی جیلی امگرند ۷ و برلیانس H330",
        "name_en": "Metal Fuel Filter Geely Emgrand 7 / Brilliance H330",
        "oem_code": "1016002452",
        "alt_codes": "FF-GEELY-E7, 1117010-H330",
        "warehouse_code": "WH-H-808",
        "system_slug": "fuel",
        "manufacturer": "Geely OEM",
        "authenticity": "OEM",
        "authenticity_note": "فیلتر فلزی با سوکت فابریک خط سوخت",
        "warranty_terms": "ضمانت اصالت و آب‌بندی",
        "image_url": "/static/img/part-filter.svg",
        "stock_qty": 75,
        "warehouse_location": "انبار مرکزی تهران - راهرو H، قفسه ۱",
        "retail_price": 320000,
        "wholesale_price": 245000,
        "wholesale_tier2_price": 225000,
        "specs": {"دوره تعویض": "۲۰,۰۰۰ کیلومتر", "جنس پوسته": "آلومینیوم"},
        "description_fa": "فیلتر بنزین خط سوخت مناسب جیلی امگرند ۷ و برلیانس سری H300.",
        "vehicles": [
            ("geely-emgrand-7", 1392, 1396, ""),
            ("brilliance-h330", 1394, 1400, ""),
        ],
        "featured": 0,
    },
]

ALTERNATIVES_SEED = [
    ("YY-1001", "YY-1002", "جایگزین تأییدشده کره‌ای"),
    ("YY-1002", "YY-1001", "قطعه اصلی کارخانه"),
    ("YY-2001", "YY-2002", "جایگزین اروپایی ارتقایافته"),
    ("YY-2002", "YY-2001", "کیت اصلی کارخانه"),
]

ARTICLES_SEED = [
    {
        "slug": "jac-s5-timing-belt-guide",
        "title": "زمان تعویض کیت تسمه تایم جک S5 و علائم تسمه تقلبی",
        "category": "آموزش فنی موتور",
        "summary": "چگونه کیت تایم اصلی 1004010GG010 را تشخیص دهیم و چرا تعویض هم‌زمان بلبرینگ‌ها حیاتی است.",
        "content": "در موتور ۲۰۰۰ توربوشارژ جک S5، تسمه تایم تحت تنش و دمای بالاتری نسبت به موتورهای تنفس طبیعی کار می‌کند. حداکثر کارکرد مطمئن ۶۰٬۰۰۰ کیلومتر یا ۳ سال است. هنگام تعویض حتماً کد فنی OEM روی لیبل را بررسی کنید و بلبرینگ سفت‌کن و هرزگرد را هم‌زمان تعویض نمایید تا از کج شدن سوپاپ‌ها جلوگیری شود.",
        "read_time": "۵ دقیقه",
    },
    {
        "slug": "oem-vs-genuine-parts",
        "title": "تفاوت قطعه اصلی (Genuine)، OEM و افترمارکت چیست؟",
        "category": "راهنمای خرید",
        "summary": "درک شفاف تفاوت بسته‌بندی کارخانه خودرو، قطعه‌ساز اصلی خط تولید و برندهای جایگزین معتبر.",
        "content": "قطعه Genuine دقیقاً با بسته‌بندی و هولوگرام برند خودروساز (مثل JAC یا Chery) عرضه می‌شود. قطعه OEM توسط همان کارخانه‌ای ساخته شده که برای خط تولید قطعه می‌زند (مانند Bosch، Valeo یا Punch) اما با برند خود قطعه‌ساز به بازار می‌آید. در یارا یدک اصالت هر کالا به صورت شفاف روی صفحه محصول درج شده است.",
        "read_time": "۴ دقیقه",
    },
    {
        "slug": "cvt-oil-and-filter-service",
        "title": "سرویس دوره‌ای گیربکس CVT در جک S3، لیفان X60 و ام‌وی‌ام X22",
        "category": "نگهداری گیربکس",
        "summary": "اهمیت تعویض فیلتر کارتل گیربکس CVT و روغن استاندارد در هر ۴۰ هزار کیلومتر.",
        "content": "گیربکس‌های CVT پانچ بسیار به کیفیت روغن و تمیزی فیلتر حساس هستند. گرفتگی فیلتر CVT باعث افت فشار هیدرولیک، تقه هنگام دنده عقب و داغ شدن روغن می‌شود. توصیه می‌کنیم در هر بار تعویض کامل روغن، فیلتر داخلی و واشر کارتل نیز تعویض گردند.",
        "read_time": "۶ دقیقه",
    },
]


def seed_database(db_path: Path | None = None, reset: bool = False) -> None:
    """Populate initial vehicles, systems, products, users, orders, inquiries, and articles."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE;")
        if not reset:
            existing_count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
            if existing_count > 0:
                conn.rollback()
                return

        # Clear tables if reset=True
        if reset:
            for tbl in [
                "return_requests",
                "order_items",
                "orders",
                "inquiries",
                "product_alternatives",
                "product_vehicles",
                "products",
                "vehicles",
                "systems",
                "users",
                "articles",
            ]:
                conn.execute(f"DELETE FROM {tbl}")

        # Vehicles
        vehicle_ids: dict[str, int] = {}
        for brand, model, yf, yt, slug in VEHICLES:
            cur = conn.execute(
                "INSERT INTO vehicles (brand, model, year_from, year_to, slug) VALUES (?, ?, ?, ?, ?)",
                (brand, model, yf, yt, slug),
            )
            vehicle_ids[slug] = cur.lastrowid

        # Systems
        system_ids: dict[str, int] = {}
        for slug, name_fa, name_en, samples, icon in SYSTEMS:
            cur = conn.execute(
                "INSERT INTO systems (slug, name_fa, name_en, sample_parts, icon) VALUES (?, ?, ?, ?, ?)",
                (slug, name_fa, name_en, samples, icon),
            )
            system_ids[slug] = cur.lastrowid

        # Products (single master record per part!)
        product_ids_by_sku: dict[str, int] = {}
        for p in PRODUCTS_SEED:
            alt_norms = " ".join(
                normalize_code(c) for c in re.split(r"[,،;|\s]+", p["alt_codes"]) if c
            )
            blob = build_search_blob(
                p["sku"],
                p["name_fa"],
                p["name_en"],
                p["oem_code"],
                p["alt_codes"],
                p["warehouse_code"],
                p["manufacturer"],
                p["description_fa"],
            )
            cur = conn.execute(
                """
                INSERT INTO products (
                    sku, name_fa, name_en, oem_code, oem_normalized, alt_codes, alt_codes_normalized,
                    warehouse_code, system_id, manufacturer, authenticity, authenticity_note,
                    warranty_terms, image_url, stock_qty, warehouse_location, retail_price,
                    wholesale_price, wholesale_tier2_price, specs_json, description_fa, search_blob, is_featured
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    p["sku"],
                    p["name_fa"],
                    p["name_en"],
                    p["oem_code"],
                    normalize_code(p["oem_code"]),
                    p["alt_codes"],
                    alt_norms,
                    p["warehouse_code"],
                    system_ids[p["system_slug"]],
                    p["manufacturer"],
                    p["authenticity"],
                    p["authenticity_note"],
                    p["warranty_terms"],
                    p["image_url"],
                    p["stock_qty"],
                    p["warehouse_location"],
                    p["retail_price"],
                    p["wholesale_price"],
                    p["wholesale_tier2_price"],
                    json.dumps(p["specs"], ensure_ascii=False),
                    p["description_fa"],
                    blob,
                    p.get("featured", 0),
                ),
            )
            pid = cur.lastrowid
            product_ids_by_sku[p["sku"]] = pid

            for v_slug, yf, yt, note in p["vehicles"]:
                vid = vehicle_ids.get(v_slug)
                if vid:
                    conn.execute(
                        """
                        INSERT INTO product_vehicles (product_id, vehicle_id, year_from, year_to, compatibility_note)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (pid, vid, yf, yt, note),
                    )

        # Cross-referenced alternatives
        for src_sku, dst_sku, rel in ALTERNATIVES_SEED:
            if src_sku in product_ids_by_sku and dst_sku in product_ids_by_sku:
                conn.execute(
                    "INSERT OR IGNORE INTO product_alternatives (product_id, alt_product_id, relation_type) VALUES (?, ?, ?)",
                    (product_ids_by_sku[src_sku], product_ids_by_sku[dst_sku], rel),
                )

        # Users (demo accounts for Customer, Approved Partner, Pending Partner, Admin)
        users_seed = [
            (
                "رضا کریمی (مشتری عادی)",
                "09121112233",
                "customer@yarayadak.ir",
                generate_password_hash("demo123"),
                "customer",
                "none",
                "عادی",
                "",
                "تهران",
                "مصرف‌کننده نهایی (مالک جک S5)",
            ),
            (
                "تعمیرگاه تخصصی مدرن موتور (همکار تأییدشده)",
                "09123334455",
                "partner@yarayadak.ir",
                generate_password_hash("demo123"),
                "partner",
                "approved",
                "سطح ۱ (تعمیرگاه)",
                "تعمیرگاه تخصصی مدرن موتور",
                "تهران - ستارخان",
                "تعمیرگاه تخصصی خودروهای چینی",
            ),
            (
                "فروشگاه یدکی پارس خودرو (در انتظار تأیید)",
                "09125556677",
                "pending@yarayadak.ir",
                generate_password_hash("demo123"),
                "partner",
                "pending",
                "پایه",
                "فروشگاه یدکی پارس",
                "اصفهان",
                "فروشگاه لوازم یدکی خرده و عمده",
            ),
            (
                "مدیر سیستم یارا یدک",
                "09120000001",
                "admin@yarayadak.ir",
                generate_password_hash("admin123"),
                "admin",
                "approved",
                "مدیر",
                "دفتر مرکزی یارا یدک",
                "تهران",
                "مدیریت سامانه",
            ),
        ]
        for u in users_seed:
            conn.execute(
                """
                INSERT INTO users (name, phone, email, password_hash, role, partner_status, partner_tier, shop_name, city, activity_field)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                u,
            )

        customer_id = conn.execute("SELECT id FROM users WHERE phone = '09121112233'").fetchone()["id"]
        partner_id = conn.execute("SELECT id FROM users WHERE phone = '09123334455'").fetchone()["id"]

        # Sample Orders
        cur = conn.execute(
            """
            INSERT INTO orders (order_code, user_id, customer_name, customer_phone, city, address, pricing_mode, total_amount, shipping_method, payment_status, order_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "YY-ORD-1041",
                customer_id,
                "رضا کریمی",
                "09121112233",
                "تهران",
                "تهران، سعادت‌آباد، بلوار دریا، پلاک ۱۸",
                "retail",
                2095000,
                "پیک سریع تهران (همان‌روز)",
                "پرداخت‌شده (درگاه آزمایشی)",
                "ارسال شده",
            ),
        )
        ord1 = cur.lastrowid
        conn.execute(
            "INSERT INTO order_items (order_id, product_id, sku, product_name, oem_code, qty, unit_price, line_total) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (ord1, product_ids_by_sku["YY-1001"], "YY-1001", "لنت ترمز جلو سرامیکی جک S5", "3501130U1510", 1, 1850000, 1850000),
        )
        conn.execute(
            "INSERT INTO order_items (order_id, product_id, sku, product_name, oem_code, qty, unit_price, line_total) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (ord1, product_ids_by_sku["YY-2003"], "YY-2003", "فیلتر روغن اصلی موتور مشترک جک S3، S5 و J4", "1017100GG010", 1, 245000, 245000),
        )

        cur2 = conn.execute(
            """
            INSERT INTO orders (order_code, user_id, customer_name, customer_phone, city, address, pricing_mode, total_amount, shipping_method, payment_status, order_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "YY-ORD-1042",
                partner_id,
                "تعمیرگاه تخصصی مدرن موتور",
                "09123334455",
                "تهران",
                "تهران، ستارخان، خیابان نیایش، پلاک ۴۲",
                "wholesale",
                11400000,
                "تحویل عمده ناوگان یارا یدک",
                "پرداخت اعتباری همکار",
                "در حال آماده‌سازی",
            ),
        )
        ord2 = cur2.lastrowid
        conn.execute(
            "INSERT INTO order_items (order_id, product_id, sku, product_name, oem_code, qty, unit_price, line_total) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (ord2, product_ids_by_sku["YY-2001"], "YY-2001", "کیت کامل تسمه تایم و بلبرینگ‌های جک S5 و جک J5", "1004010GG010", 2, 3980000, 7960000),
        )
        conn.execute(
            "INSERT INTO order_items (order_id, product_id, sku, product_name, oem_code, qty, unit_price, line_total) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (ord2, product_ids_by_sku["YY-6001"], "YY-6001", "کوئل دوبل جک S5 و جک J5 (۴ پین)", "3705100GG010", 2, 1450000, 2900000),
        )

        # Sample Inquiries
        conn.execute(
            """
            INSERT INTO inquiries (inquiry_code, user_id, requester_name, requester_phone, requester_type, vehicle_info, inquiry_mode, part_query, items_json, notes, status, admin_reply, quoted_total)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "YY-INQ-501",
                partner_id,
                "تعمیرگاه تخصصی مدرن موتور",
                "09123334455",
                "همکار",
                "JAC S5 اتوماتیک ۱۳۹۸",
                "لیست چند قطعه (همکار)",
                "فهرست تعمیراتی موتور و گیربکس S5",
                json.dumps(
                    [
                        {"name": "ساعت گیربکس دوکلاچه جک S5", "oem": "1700010U8520", "qty": 1},
                        {"name": "کیت تسمه تایم اصلی جک S5", "oem": "1004010GG010", "qty": 3},
                    ],
                    ensure_ascii=False,
                ),
                "نیازمند پیش‌فاکتور رسمی و زمان تحویل ساعت گیربکس",
                "پیش‌فاکتور صادر شده",
                "ساعت گیربکس اصلی با زمان تحویل ۴۸ ساعته قابل تأمین است. پیش‌فاکتور ۳ عدد کیت تایم با نرخ همکاری محاسبه شد.",
                46840000,
            ),
        )
        conn.execute(
            """
            INSERT INTO inquiries (inquiry_code, user_id, requester_name, requester_phone, requester_type, vehicle_info, inquiry_mode, part_query, items_json, notes, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "YY-INQ-502",
                customer_id,
                "رضا کریمی",
                "09121112233",
                "عادی",
                "Lifan X60 مدل ۱۳۹۵",
                "استعلام کالای ناموجود",
                "آینه بغل تاشو برقی چپ لیفان X60 (S8202100B1)",
                json.dumps([{"name": "آینه بغل چپ لیفان X60", "oem": "S8202100B1", "qty": 1}], ensure_ascii=False),
                "رنگ سفید هم موجود دارید؟",
                "در انتظار بررسی",
            ),
        )

        # Articles
        for art in ARTICLES_SEED:
            conn.execute(
                "INSERT INTO articles (slug, title, category, summary, content, read_time) VALUES (?, ?, ?, ?, ?, ?)",
                (art["slug"], art["title"], art["category"], art["summary"], art["content"], art["read_time"]),
            )

        conn.commit()


if __name__ == "__main__":
    seed_database()
    print("Yara Yadak database seeded successfully.")
