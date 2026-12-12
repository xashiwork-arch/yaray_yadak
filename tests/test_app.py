"""Automated verification tests for Yara Yadak."""

from __future__ import annotations

import io
from pathlib import Path

import pytest

from app import create_app
from db import get_connection
from importer import generate_template_csv, generate_template_xlsx, import_products_file
from search_engine import search_products


@pytest.fixture()
def client(tmp_path: Path):
    db_file = tmp_path / "test_yara.db"
    app = create_app(db_path=db_file)
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client, db_file


def test_public_and_operational_pages_load(client):
    test_client, _ = client
    routes = [
        "/",
        "/shop",
        "/vehicle-selector",
        "/oem-search",
        "/oem-search?q=1004010GG010",
        "/product/YY-1001",
        "/inquiry",
        "/partner",
        "/articles",
        "/articles/jac-s5-timing-belt-guide",
        "/about",
        "/contact",
        "/faq",
        "/terms",
        "/shipping-returns",
        "/warranty",
        "/intro",
        "/healthz",
        "/login",
        "/register",
        "/cart",
    ]
    for route in routes:
        res = test_client.get(route)
        assert res.status_code == 200, f"Route {route} failed with {res.status_code}"


def test_oem_search_format_and_typo_tolerance(client):
    _, db_file = client
    with get_connection(db_file) as conn:
        # Format-tolerant OEM search (spaces, lowercase, hyphens)
        res = search_products(conn, query="1004-010 gg010")
        skus = [item["sku"] for item in res["items"]]
        assert "YY-2001" in skus

        # Verify single record linked to multiple cars (S5 & J5)
        timing_kit = next(item for item in res["items"] if item["sku"] == "YY-2001")
        models = {v["model"] for v in timing_kit["vehicles"]}
        assert {"S5", "J5"}.issubset(models)
        assert len(timing_kit["alternatives"]) >= 1

        # Persian typo tolerance ("واتر پمپ" -> "واترپمپ")
        res_wp = search_products(conn, query="واتر پمپ")
        assert any(item["sku"] == "YY-7001" for item in res_wp["items"])


def test_wholesale_price_hidden_until_partner_approved(client):
    test_client, _ = client

    # Anonymous user should not see wholesale numeric value (1,520,000 in Persian digits)
    res_anon = test_client.get("/product/YY-1001")
    html_anon = res_anon.data.decode("utf-8")
    assert "۱,۸۵۰,۰۰۰" in html_anon
    assert "۱,۵۲۰,۰۰۰" not in html_anon

    # Pending partner also cannot see wholesale price
    test_client.post("/demo-login/pending", follow_redirects=True)
    res_pending = test_client.get("/product/YY-1001")
    assert "۱,۵۲۰,۰۰۰" not in res_pending.data.decode("utf-8")

    # Approved partner sees wholesale price
    test_client.post("/demo-login/partner", follow_redirects=True)
    res_partner = test_client.get("/product/YY-1001")
    assert "۱,۵۲۰,۰۰۰" in res_partner.data.decode("utf-8")


def test_cart_and_checkout_flow(client):
    test_client, _ = client
    test_client.post("/demo-login/customer", follow_redirects=True)

    res_add = test_client.post("/cart/add", data={"sku": "YY-1001", "qty": "2"}, follow_redirects=True)
    assert res_add.status_code == 200

    res_checkout = test_client.post(
        "/checkout",
        data={
            "customer_name": "رضا کریمی",
            "customer_phone": "09121112233",
            "city": "تهران",
            "address": "خیابان ولیعصر پلاک ۱۰",
            "shipping_method": "پیک سریع تهران (همان‌روز)",
        },
        follow_redirects=True,
    )
    html = res_checkout.data.decode("utf-8")
    assert res_checkout.status_code == 200
    assert "YY-ORD-" in html


def test_excel_and_csv_bulk_import_and_duplicate_control(client):
    test_client, db_file = client
    test_client.post("/demo-login/admin", follow_redirects=True)

    # Test Excel import via importer function
    xlsx_bytes = generate_template_xlsx()
    with get_connection(db_file) as conn:
        report1 = import_products_file(conn, "sample.xlsx", xlsx_bytes, update_existing=True)
        assert report1["inserted"] == 1

        # Re-importing same file with update_existing=False must skip duplicate OEM/SKU
        report2 = import_products_file(conn, "sample.xlsx", xlsx_bytes, update_existing=False)
        assert report2["inserted"] == 0
        assert report2["skipped"] == 1

    # Test CSV upload via admin route
    csv_bytes = generate_template_csv()
    res = test_client.post(
        "/admin/import",
        data={
            "update_existing": "1",
            "data_file": (io.BytesIO(csv_bytes), "parts.csv"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert "به‌روزرسانی" in res.data.decode("utf-8")


def test_admin_pages_and_inquiry_flow(client):
    test_client, _ = client

    # Submit an inquiry
    res_inq = test_client.post(
        "/inquiry",
        data={
            "requester_name": "تعمیرگاه آزمایشی",
            "requester_phone": "09129998877",
            "vehicle_info": "JAC S5 1399",
            "inquiry_mode": "تکی",
            "part_query": "ساعت گیربکس 1700010U8520",
        },
        follow_redirects=True,
    )
    assert res_inq.status_code == 200
    assert "YY-INQ-" in res_inq.data.decode("utf-8")

    # Admin pages
    test_client.post("/demo-login/admin", follow_redirects=True)
    for route in ["/admin", "/admin/products", "/admin/import", "/admin/vehicles", "/admin/orders", "/admin/inquiries", "/admin/users"]:
        r = test_client.get(route)
        assert r.status_code == 200, f"Admin route {route} failed"
