"""Specialized auto-parts search engine with OEM normalization and typo correction."""

from __future__ import annotations

import difflib
import sqlite3
from typing import Any

from db import (
    fetch_product_alternatives,
    fetch_product_compatibility,
    normalize_code,
    normalize_persian_text,
)

COMMON_PERSIAN_TYPOS: dict[str, str] = {
    "لنت ترمز": "لنت",
    "ديسك": "دیسک",
    "تسمه تايم": "تسمه تایم",
    "واتر پمپ": "واترپمپ",
    "پمپ بنزين": "پمپ بنزین",
    "سر سيلندر": "سرسیلندر",
    "کمک فنر": "کمک‌فنر",
    "كمك فنر": "کمک‌فنر",
    "میل لنگ": "میل‌لنگ",
    "سنسور اكسيژن": "سنسور اکسیژن",
    "راديياتور": "رادیاتور",
    "رادياتور": "رادیاتور",
    "ترموستات": "ترموستات",
    "تيگو": "تیگو",
    "ليفان": "لیفان",
    "جك": "جک",
    "ام وي ام": "MVM",
    "چري": "Chery",
    "كويل": "کوئل",
    "کويل": "کوئل",
    "كول": "کوئل",
    "اکسل": "اکسل",
    "طبق": "طبق",
    "سيبك": "سیبک",
}


def _rewrite_query_typos(raw_query: str) -> tuple[str, str | None]:
    """Normalize common Persian/Latin auto-part typing variations."""
    norm = normalize_persian_text(raw_query)
    if not norm:
        return "", None
    corrected = norm
    for typo, canonical in COMMON_PERSIAN_TYPOS.items():
        if typo in corrected:
            corrected = corrected.replace(typo, normalize_persian_text(canonical))
    suggestion = corrected if corrected != norm else None
    return corrected, suggestion


def search_products(
    conn: sqlite3.Connection,
    *,
    query: str = "",
    brand: str = "",
    model: str = "",
    year: int | None = None,
    system_slug: str = "",
    authenticity: str = "",
    in_stock_only: bool = False,
    sort: str = "relevance",
    limit: int = 60,
    offset: int = 0,
    include_relations: bool = True,
) -> dict[str, Any]:
    """Search auto parts by OEM/alt/SKU code, Persian/English name, and vehicle filters."""
    corrected_query, typo_suggestion = _rewrite_query_typos(query)
    code_query = normalize_code(query)

    where_clauses: list[str] = ["1=1"]
    params: list[Any] = []

    if brand:
        where_clauses.append(
            "EXISTS (SELECT 1 FROM product_vehicles pv JOIN vehicles v ON v.id = pv.vehicle_id WHERE pv.product_id = p.id AND v.brand = ?)"
        )
        params.append(brand)

    if model:
        where_clauses.append(
            "EXISTS (SELECT 1 FROM product_vehicles pv JOIN vehicles v ON v.id = pv.vehicle_id WHERE pv.product_id = p.id AND v.model = ?)"
        )
        params.append(model)

    if year:
        where_clauses.append(
            "EXISTS (SELECT 1 FROM product_vehicles pv JOIN vehicles v ON v.id = pv.vehicle_id "
            "WHERE pv.product_id = p.id AND COALESCE(pv.year_from, v.year_from) <= ? AND COALESCE(pv.year_to, v.year_to) >= ?)"
        )
        params.extend([year, year])

    if system_slug:
        where_clauses.append("s.slug = ?")
        params.append(system_slug)

    if authenticity:
        where_clauses.append("p.authenticity = ?")
        params.append(authenticity)

    if in_stock_only:
        where_clauses.append("p.stock_qty > 0")

    base_sql = f"""
        SELECT p.*, s.name_fa AS system_name_fa, s.name_en AS system_name_en, s.slug AS system_slug
        FROM products p
        JOIN systems s ON s.id = p.system_id
        WHERE {' AND '.join(where_clauses)}
    """

    candidates = [dict(r) for r in conn.execute(base_sql, params).fetchall()]

    scored: list[tuple[float, dict[str, Any]]] = []
    fuzzy_used = False
    best_fuzzy_hint: str | None = typo_suggestion

    if corrected_query or code_query:
        tokens = [t for t in corrected_query.split(" ") if t]
        for item in candidates:
            score = 0.0
            oem_norm = item["oem_normalized"]
            sku_norm = normalize_code(item["sku"])
            wh_norm = normalize_code(item["warehouse_code"])
            alt_norms = [c for c in item["alt_codes_normalized"].split(" ") if c]
            blob = item["search_blob"]

            if code_query:
                if oem_norm == code_query or sku_norm == code_query or wh_norm == code_query:
                    score += 120.0
                elif code_query in alt_norms:
                    score += 105.0
                elif code_query in oem_norm or code_query in sku_norm or any(code_query in a for a in alt_norms):
                    score += 75.0

            if tokens:
                name_fa_norm = normalize_persian_text(item["name_fa"])
                name_en_norm = normalize_persian_text(item["name_en"])
                if corrected_query == name_fa_norm or corrected_query == name_en_norm:
                    score += 95.0
                matched_tokens = sum(1 for t in tokens if t in blob or normalize_code(t) in blob)
                if matched_tokens == len(tokens):
                    score += 55.0 + matched_tokens * 5.0
                elif matched_tokens > 0:
                    score += matched_tokens * 18.0

            if score > 0:
                if item["stock_qty"] > 0:
                    score += 4.0
                if item["is_featured"]:
                    score += 2.0
                scored.append((score, item))

        # Typo-tolerant fallback if exact/partial match returned nothing
        if not scored and candidates:
            fuzzy_used = True
            for item in candidates:
                best_ratio = 0.0
                if code_query and len(code_query) >= 4:
                    codes_to_check = [item["oem_normalized"], normalize_code(item["sku"])] + [
                        c for c in item["alt_codes_normalized"].split(" ") if c
                    ]
                    for target_code in codes_to_check:
                        if target_code:
                            ratio = difflib.SequenceMatcher(None, code_query, target_code).ratio()
                            best_ratio = max(best_ratio, ratio)
                if corrected_query and len(corrected_query) >= 3:
                    name_ratio = difflib.SequenceMatcher(
                        None, corrected_query, normalize_persian_text(item["name_fa"])
                    ).ratio()
                    en_ratio = difflib.SequenceMatcher(
                        None, corrected_query, normalize_persian_text(item["name_en"])
                    ).ratio()
                    best_ratio = max(best_ratio, name_ratio, en_ratio)
                if best_ratio >= 0.58:
                    scored.append((best_ratio * 50.0, item))
                    if not best_fuzzy_hint:
                        best_fuzzy_hint = item["oem_code"] if code_query and len(code_query) >= 4 else item["name_fa"]
    else:
        for item in candidates:
            score = (10.0 if item["stock_qty"] > 0 else 0.0) + (5.0 if item["is_featured"] else 0.0)
            scored.append((score, item))

    if sort == "price_asc":
        scored.sort(key=lambda x: (x[1]["retail_price"] == 0, x[1]["retail_price"]))
    elif sort == "price_desc":
        scored.sort(key=lambda x: x[1]["retail_price"], reverse=True)
    elif sort == "stock":
        scored.sort(key=lambda x: x[1]["stock_qty"], reverse=True)
    else:
        scored.sort(key=lambda x: (x[0], x[1]["stock_qty"] > 0, -x[1]["id"]), reverse=True)

    total = len(scored)
    sliced = [entry[1] for entry in scored[offset : offset + limit]]

    if include_relations:
        for item in sliced:
            item["vehicles"] = fetch_product_compatibility(conn, item["id"])
            item["alternatives"] = fetch_product_alternatives(conn, item["id"])

    return {
        "items": sliced,
        "total": total,
        "fuzzy_used": fuzzy_used,
        "suggestion": best_fuzzy_hint,
    }
