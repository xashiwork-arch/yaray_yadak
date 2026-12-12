"""Database schema and data access helpers for Yara Yadak."""

from __future__ import annotations

import os
import re
import sqlite3
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "yara_yadak.db"


def get_data_dir() -> Path:
    """Return persistent data directory (supports YARA_DATA_DIR for PaaS disks)."""
    env_dir = os.environ.get("YARA_DATA_DIR")
    target = Path(env_dir) if env_dir else BASE_DIR
    target.mkdir(parents=True, exist_ok=True)
    return target


def get_db_path() -> Path:
    """Return configured SQLite database path."""
    env_path = os.environ.get("YARA_DB_PATH")
    if env_path:
        path = Path(env_path)
    else:
        path = get_data_dir() / "yara_yadak.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with row factory and foreign keys enabled."""
    target = db_path or get_db_path()
    conn = sqlite3.connect(target, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def normalize_code(value: str | None) -> str:
    """Normalize OEM, SKU, and warehouse codes for format-independent search."""
    if not value:
        return ""
    persian_digits = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
    cleaned = value.translate(persian_digits).upper()
    return re.sub(r"[^A-Z0-9]", "", cleaned)


def normalize_persian_text(value: str | None) -> str:
    """Normalize Arabic/Persian characters and whitespace for reliable matching."""
    if not value:
        return ""
    trans = str.maketrans("يكى۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "یکی01234567890123456789")
    cleaned = value.translate(trans).lower().strip()
    return re.sub(r"\s+", " ", cleaned)


def init_db(db_path: Path | None = None) -> None:
    """Create tables and performance indexes for 3,000+ auto parts."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS vehicles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                brand TEXT NOT NULL,
                model TEXT NOT NULL,
                year_from INTEGER NOT NULL,
                year_to INTEGER NOT NULL,
                slug TEXT NOT NULL UNIQUE
            );

            CREATE TABLE IF NOT EXISTS systems (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT NOT NULL UNIQUE,
                name_fa TEXT NOT NULL,
                name_en TEXT NOT NULL,
                sample_parts TEXT NOT NULL,
                icon TEXT NOT NULL DEFAULT 'cog'
            );

            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku TEXT NOT NULL UNIQUE,
                name_fa TEXT NOT NULL,
                name_en TEXT NOT NULL,
                oem_code TEXT NOT NULL UNIQUE,
                oem_normalized TEXT NOT NULL,
                alt_codes TEXT NOT NULL DEFAULT '',
                alt_codes_normalized TEXT NOT NULL DEFAULT '',
                warehouse_code TEXT NOT NULL UNIQUE,
                system_id INTEGER NOT NULL REFERENCES systems(id),
                manufacturer TEXT NOT NULL,
                authenticity TEXT NOT NULL,
                authenticity_note TEXT NOT NULL DEFAULT '',
                warranty_terms TEXT NOT NULL DEFAULT '',
                image_url TEXT NOT NULL DEFAULT '/static/img/part-default.svg',
                stock_qty INTEGER NOT NULL DEFAULT 0,
                warehouse_location TEXT NOT NULL DEFAULT '',
                retail_price INTEGER NOT NULL DEFAULT 0,
                wholesale_price INTEGER NOT NULL DEFAULT 0,
                wholesale_tier2_price INTEGER NOT NULL DEFAULT 0,
                specs_json TEXT NOT NULL DEFAULT '{}',
                description_fa TEXT NOT NULL DEFAULT '',
                search_blob TEXT NOT NULL DEFAULT '',
                is_featured INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS product_vehicles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
                vehicle_id INTEGER NOT NULL REFERENCES vehicles(id) ON DELETE CASCADE,
                year_from INTEGER,
                year_to INTEGER,
                compatibility_note TEXT NOT NULL DEFAULT '',
                UNIQUE(product_id, vehicle_id)
            );

            CREATE TABLE IF NOT EXISTS product_alternatives (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
                alt_product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
                relation_type TEXT NOT NULL DEFAULT 'جایگزین تأییدشده',
                UNIQUE(product_id, alt_product_id)
            );

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                phone TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL DEFAULT '',
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'customer',
                partner_status TEXT NOT NULL DEFAULT 'none',
                partner_tier TEXT NOT NULL DEFAULT 'پایه',
                shop_name TEXT NOT NULL DEFAULT '',
                city TEXT NOT NULL DEFAULT '',
                activity_field TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_code TEXT NOT NULL UNIQUE,
                user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                customer_name TEXT NOT NULL,
                customer_phone TEXT NOT NULL,
                city TEXT NOT NULL,
                address TEXT NOT NULL,
                pricing_mode TEXT NOT NULL DEFAULT 'retail',
                total_amount INTEGER NOT NULL DEFAULT 0,
                shipping_method TEXT NOT NULL DEFAULT 'پست پیشتاز / باربری',
                payment_status TEXT NOT NULL DEFAULT 'پرداخت‌شده (درگاه آزمایشی)',
                order_status TEXT NOT NULL DEFAULT 'ثبت‌شده',
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
                product_id INTEGER NOT NULL REFERENCES products(id),
                sku TEXT NOT NULL,
                product_name TEXT NOT NULL,
                oem_code TEXT NOT NULL,
                qty INTEGER NOT NULL,
                unit_price INTEGER NOT NULL,
                line_total INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS return_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
                user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                request_type TEXT NOT NULL,
                reason TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'در حال بررسی',
                admin_note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS inquiries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                inquiry_code TEXT NOT NULL UNIQUE,
                user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                requester_name TEXT NOT NULL,
                requester_phone TEXT NOT NULL,
                requester_type TEXT NOT NULL DEFAULT 'عادی',
                vehicle_info TEXT NOT NULL DEFAULT '',
                inquiry_mode TEXT NOT NULL DEFAULT 'تکی',
                part_query TEXT NOT NULL DEFAULT '',
                items_json TEXT NOT NULL DEFAULT '[]',
                attachment_path TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'در انتظار بررسی',
                admin_reply TEXT NOT NULL DEFAULT '',
                quoted_total INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                summary TEXT NOT NULL,
                content TEXT NOT NULL,
                read_time TEXT NOT NULL DEFAULT '۴ دقیقه',
                published_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE INDEX IF NOT EXISTS idx_products_oem_norm ON products(oem_normalized);
            CREATE INDEX IF NOT EXISTS idx_products_sku ON products(sku);
            CREATE INDEX IF NOT EXISTS idx_products_system ON products(system_id);
            CREATE INDEX IF NOT EXISTS idx_pv_vehicle ON product_vehicles(vehicle_id);
            CREATE INDEX IF NOT EXISTS idx_pv_product ON product_vehicles(product_id);
            CREATE INDEX IF NOT EXISTS idx_orders_code ON orders(order_code);
            CREATE INDEX IF NOT EXISTS idx_inquiries_code ON inquiries(inquiry_code);
            """
        )


def build_search_blob(
    sku: str,
    name_fa: str,
    name_en: str,
    oem_code: str,
    alt_codes: str,
    warehouse_code: str,
    manufacturer: str,
    description_fa: str,
) -> str:
    """Create a normalized search string for fast indexed filtering."""
    parts = [
        normalize_code(sku),
        normalize_code(oem_code),
        normalize_code(warehouse_code),
        " ".join(normalize_code(c) for c in re.split(r"[,،;|\s]+", alt_codes) if c),
        normalize_persian_text(name_fa),
        normalize_persian_text(name_en),
        normalize_persian_text(manufacturer),
        normalize_persian_text(description_fa),
    ]
    return " | ".join(p for p in parts if p)


def fetch_product_compatibility(conn: sqlite3.Connection, product_id: int) -> list[dict[str, Any]]:
    """Return all compatible vehicle records for a product."""
    rows = conn.execute(
        """
        SELECT v.id, v.brand, v.model, v.slug,
               COALESCE(pv.year_from, v.year_from) AS year_from,
               COALESCE(pv.year_to, v.year_to) AS year_to,
               pv.compatibility_note
        FROM product_vehicles pv
        JOIN vehicles v ON v.id = pv.vehicle_id
        WHERE pv.product_id = ?
        ORDER BY v.brand, v.model
        """,
        (product_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def fetch_product_alternatives(conn: sqlite3.Connection, product_id: int) -> list[dict[str, Any]]:
    """Return verified alternative/cross-referenced parts for a product."""
    rows = conn.execute(
        """
        SELECT p.id, p.sku, p.name_fa, p.name_en, p.oem_code, p.manufacturer,
               p.authenticity, p.stock_qty, p.retail_price, p.wholesale_price,
               p.image_url, pa.relation_type
        FROM product_alternatives pa
        JOIN products p ON p.id = pa.alt_product_id
        WHERE pa.product_id = ?
        ORDER BY p.stock_qty DESC, p.retail_price ASC
        """,
        (product_id,),
    ).fetchall()
    return [dict(r) for r in rows]
