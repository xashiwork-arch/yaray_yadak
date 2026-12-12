"""Excel (.xlsx) and CSV bulk import/export utilities with duplicate code control."""

from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
from typing import Any

from openpyxl import Workbook, load_workbook

from db import build_search_blob, normalize_code

TEMPLATE_COLUMNS = [
    "sku",
    "name_fa",
    "name_en",
    "oem_code",
    "alt_codes",
    "warehouse_code",
    "system_slug",
    "vehicle_models",
    "manufacturer",
    "authenticity",
    "authenticity_note",
    "warranty_terms",
    "stock_qty",
    "warehouse_location",
    "retail_price",
    "wholesale_price",
    "wholesale_tier2_price",
    "description_fa",
]

TEMPLATE_HEADERS_FA = {
    "sku": "شناسه محصول (SKU)",
    "name_fa": "نام فارسی قطعه",
    "name_en": "نام انگلیسی قطعه",
    "oem_code": "کد فنی OEM",
    "alt_codes": "کدهای جایگزین (با ویرگول جدا شود)",
    "warehouse_code": "کد داخلی انبار",
    "system_slug": "اسلاگ سیستم (engine/brakes/...)",
    "vehicle_models": "مدل خودروهای سازگار (مثلا JAC:S5, JAC:S3)",
    "manufacturer": "برند سازنده قطعه",
    "authenticity": "نوع و اصالت (اصلی (Genuine) / OEM / افترمارکت درجه یک)",
    "authenticity_note": "توضیح اصالت",
    "warranty_terms": "شرایط ضمانت و مرجوعی",
    "stock_qty": "تعداد موجودی",
    "warehouse_location": "محل نگهداری در انبار",
    "retail_price": "قیمت خرده (تومان)",
    "wholesale_price": "قیمت همکار سطح ۱ (تومان)",
    "wholesale_tier2_price": "قیمت همکار سطح ۲ (تومان)",
    "description_fa": "توضیحات فنی و کاربرد",
}


def generate_template_xlsx() -> bytes:
    """Create a downloadable standard Excel template with sample rows."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Products"
    ws.sheet_view.rightToLeft = True
    ws.append(TEMPLATE_COLUMNS)
    ws.append(
        [
            "YY-9901",
            "فیلتر هوای موتور جک S5 توربو",
            "Engine Air Filter JAC S5",
            "1109130U8050",
            "1109130-U8050, AF-JACS5",
            "WH-C-9901",
            "engine",
            "JAC:S5:1394-1402",
            "JAC Genuine",
            "اصلی (Genuine)",
            "تضمین اصالت وارداتی با هولوگرام یارا یدک",
            "ضمانت سلامت فیزیکی و ۷ روز مهلت مرجوعی",
            "35",
            "انبار مرکزی - قفسه C4",
            "480000",
            "395000",
            "375000",
            "فیلتر هوای سلولزی دولایه مخصوص موتور ۲۰۰۰ توربو",
        ]
    )
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def generate_template_csv() -> bytes:
    """Create a downloadable UTF-8 BOM CSV template."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(TEMPLATE_COLUMNS)
    writer.writerow(
        [
            "YY-9901",
            "فیلتر هوای موتور جک S5 توربو",
            "Engine Air Filter JAC S5",
            "1109130U8050",
            "1109130-U8050, AF-JACS5",
            "WH-C-9901",
            "engine",
            "JAC:S5:1394-1402",
            "JAC Genuine",
            "اصلی (Genuine)",
            "تضمین اصالت وارداتی با هولوگرام یارا یدک",
            "ضمانت سلامت فیزیکی و ۷ روز مهلت مرجوعی",
            "35",
            "انبار مرکزی - قفسه C4",
            "480000",
            "395000",
            "375000",
            "فیلتر هوای سلولزی دولایه مخصوص موتور ۲۰۰۰ توربو",
        ]
    )
    return buf.getvalue().encode("utf-8-sig")


def _parse_rows_from_file(filename: str, raw_bytes: bytes) -> list[dict[str, str]]:
    """Parse .xlsx or .csv into normalized dictionary rows."""
    lower = filename.lower()
    rows: list[dict[str, str]] = []

    if lower.endswith(".xlsx"):
        wb = load_workbook(io.BytesIO(raw_bytes), data_only=True)
        ws = wb.active
        all_rows = list(ws.iter_rows(values_only=True))
        if not all_rows:
            return []
        headers = [str(h or "").strip() for h in all_rows[0]]
        for row_vals in all_rows[1:]:
            if not any(row_vals):
                continue
            item = {
                headers[idx]: ("" if idx >= len(row_vals) or row_vals[idx] is None else str(row_vals[idx]).strip())
                for idx in range(len(headers))
                if headers[idx]
            }
            rows.append(item)
    elif lower.endswith(".csv"):
        text = raw_bytes.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        for row in reader:
            cleaned = {(k or "").strip(): (v or "").strip() for k, v in row.items() if k}
            if any(cleaned.values()):
                rows.append(cleaned)
    else:
        raise ValueError("فرمت فایل باید Excel (.xlsx) یا CSV (.csv) باشد.")

    return rows


def _to_int(val: Any, default: int = 0) -> int:
    if val is None or val == "":
        return default
    cleaned = re.sub(r"[^\d]", "", str(val))
    return int(cleaned) if cleaned else default


def import_products_file(
    conn: sqlite3.Connection,
    filename: str,
    raw_bytes: bytes,
    update_existing: bool = True,
) -> dict[str, Any]:
    """Import or update products from XLSX/CSV while preventing duplicate OEM/SKU/warehouse codes."""
    rows = _parse_rows_from_file(filename, raw_bytes)
    systems = {
        row["slug"]: row["id"]
        for row in conn.execute("SELECT id, slug FROM systems").fetchall()
    }
    vehicles = conn.execute("SELECT id, brand, model, year_from, year_to FROM vehicles").fetchall()
    vehicle_lookup = {(v["brand"].lower(), v["model"].lower()): dict(v) for v in vehicles}
    model_only_lookup = {v["model"].lower(): dict(v) for v in vehicles}

    inserted = 0
    updated = 0
    skipped = 0
    errors: list[str] = []
    seen_oems_in_file: set[str] = set()
    seen_skus_in_file: set[str] = set()

    for idx, row in enumerate(rows, start=2):
        sku = row.get("sku", "").strip()
        oem_code = row.get("oem_code", "").strip()
        name_fa = row.get("name_fa", "").strip()
        if not sku or not oem_code or not name_fa:
            errors.append(f"ردیف {idx}: فیلدهای sku، oem_code و name_fa الزامی هستند.")
            skipped += 1
            continue

        oem_norm = normalize_code(oem_code)
        sku_norm = normalize_code(sku)
        if oem_norm in seen_oems_in_file or sku_norm in seen_skus_in_file:
            errors.append(f"ردیف {idx}: کد تکراری داخل فایل ({sku} / {oem_code}) نادیده گرفته شد.")
            skipped += 1
            continue
        seen_oems_in_file.add(oem_norm)
        seen_skus_in_file.add(sku_norm)

        system_slug = row.get("system_slug", "engine").strip() or "engine"
        system_id = systems.get(system_slug)
        if not system_id:
            errors.append(f"ردیف {idx}: اسلاگ سیستم '{system_slug}' معتبر نیست.")
            skipped += 1
            continue

        name_en = row.get("name_en", "").strip() or sku
        alt_codes = row.get("alt_codes", "").strip()
        alt_norms = " ".join(normalize_code(c) for c in re.split(r"[,،;|\s]+", alt_codes) if c)
        warehouse_code = row.get("warehouse_code", "").strip() or f"WH-{sku_norm}"
        manufacturer = row.get("manufacturer", "").strip() or "OEM"
        authenticity = row.get("authenticity", "").strip() or "OEM"
        authenticity_note = row.get("authenticity_note", "").strip() or "بررسی‌شده توسط واحد کنترل کیفیت یارا یدک"
        warranty_terms = row.get("warranty_terms", "").strip() or "ضمانت اصالت و ۷ روز مهلت مرجوعی"
        stock_qty = _to_int(row.get("stock_qty"), 0)
        warehouse_location = row.get("warehouse_location", "").strip() or "انبار مرکزی تهران"
        retail_price = _to_int(row.get("retail_price"), 0)
        wholesale_price = _to_int(row.get("wholesale_price"), int(retail_price * 0.84))
        wholesale_tier2_price = _to_int(row.get("wholesale_tier2_price"), int(retail_price * 0.80))
        description_fa = row.get("description_fa", "").strip()
        search_blob = build_search_blob(
            sku, name_fa, name_en, oem_code, alt_codes, warehouse_code, manufacturer, description_fa
        )

        existing = conn.execute(
            "SELECT id, sku, oem_code FROM products WHERE oem_normalized = ? OR sku = ?",
            (oem_norm, sku),
        ).fetchone()

        if existing:
            if not update_existing:
                errors.append(f"ردیف {idx}: قطعه با کد تکراری ({oem_code}) رد شد.")
                skipped += 1
                continue
            product_id = existing["id"]
            conn.execute(
                """
                UPDATE products SET
                    name_fa = ?, name_en = ?, alt_codes = ?, alt_codes_normalized = ?,
                    warehouse_code = ?, system_id = ?, manufacturer = ?, authenticity = ?,
                    authenticity_note = ?, warranty_terms = ?, stock_qty = ?,
                    warehouse_location = ?, retail_price = ?, wholesale_price = ?,
                    wholesale_tier2_price = ?, description_fa = ?, search_blob = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    name_fa, name_en, alt_codes, alt_norms, warehouse_code, system_id,
                    manufacturer, authenticity, authenticity_note, warranty_terms,
                    stock_qty, warehouse_location, retail_price, wholesale_price,
                    wholesale_tier2_price, description_fa, search_blob, product_id,
                ),
            )
            updated += 1
        else:
            # Guard against duplicate warehouse_code
            dup_wh = conn.execute(
                "SELECT id FROM products WHERE warehouse_code = ?", (warehouse_code,)
            ).fetchone()
            if dup_wh:
                warehouse_code = f"{warehouse_code}-{sku_norm}"

            cur = conn.execute(
                """
                INSERT INTO products (
                    sku, name_fa, name_en, oem_code, oem_normalized, alt_codes, alt_codes_normalized,
                    warehouse_code, system_id, manufacturer, authenticity, authenticity_note,
                    warranty_terms, image_url, stock_qty, warehouse_location, retail_price,
                    wholesale_price, wholesale_tier2_price, specs_json, description_fa, search_blob
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sku, name_fa, name_en, oem_code, oem_norm, alt_codes, alt_norms,
                    warehouse_code, system_id, manufacturer, authenticity, authenticity_note,
                    warranty_terms, "/static/img/part-default.svg", stock_qty, warehouse_location,
                    retail_price, wholesale_price, wholesale_tier2_price, json.dumps({}, ensure_ascii=False),
                    description_fa, search_blob,
                ),
            )
            product_id = cur.lastrowid
            inserted += 1

        # Link compatible vehicles (format: "JAC:S5:1394-1402, JAC:S3" or "S5, X33")
        vm_raw = row.get("vehicle_models", "").strip()
        if vm_raw:
            for token in re.split(r"[,،;]+", vm_raw):
                token = token.strip()
                if not token:
                    continue
                parts = [p.strip() for p in token.split(":")]
                v_match = None
                y_from = None
                y_to = None
                if len(parts) >= 2:
                    v_match = vehicle_lookup.get((parts[0].lower(), parts[1].lower()))
                    if len(parts) >= 3 and "-" in parts[2]:
                        ys = parts[2].split("-")
                        y_from = _to_int(ys[0], 0) or None
                        y_to = _to_int(ys[1], 0) or None
                else:
                    v_match = model_only_lookup.get(parts[0].lower())
                if v_match:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO product_vehicles (product_id, vehicle_id, year_from, year_to)
                        VALUES (?, ?, ?, ?)
                        """,
                        (product_id, v_match["id"], y_from or v_match["year_from"], y_to or v_match["year_to"]),
                    )

    conn.commit()
    return {
        "total_rows": len(rows),
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
        "errors": errors,
    }
