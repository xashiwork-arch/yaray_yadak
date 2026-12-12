"""Flask application for Yara Yadak specialized auto parts storefront & B2B portal."""

from __future__ import annotations

import json
import os
import re
import secrets
from pathlib import Path
from typing import Any

from flask import (
    Flask,
    Response,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from db import (
    BASE_DIR,
    build_search_blob,
    fetch_product_alternatives,
    fetch_product_compatibility,
    get_connection,
    get_data_dir,
    normalize_code,
)
from importer import (
    generate_template_csv,
    generate_template_xlsx,
    import_products_file,
)
from search_engine import search_products
from seed import seed_database

ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


def get_upload_dir() -> Path:
    """Return persistent upload directory."""
    env_dir = os.environ.get("YARA_UPLOAD_DIR")
    target = Path(env_dir) if env_dir else (get_data_dir() / "uploads")
    target.mkdir(parents=True, exist_ok=True)
    return target


def create_app(db_path: Path | None = None) -> Flask:
    """Create and configure the Yara Yadak Flask application."""
    app = Flask(__name__)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
    app.secret_key = os.environ.get("YARA_SECRET_KEY", "yara-yadak-demo-secret-key-2026")
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
    app.config["DB_PATH"] = db_path
    app.config["UPLOAD_DIR"] = get_upload_dir()

    seed_database(db_path=db_path)

    @app.before_request
    def _open_db() -> None:
        g.db = get_connection(app.config["DB_PATH"])

    @app.teardown_request
    def _close_db(_exc: BaseException | None) -> None:
        db = g.pop("db", None)
        if db is not None:
            db.close()

    def get_current_user() -> dict[str, Any] | None:
        uid = session.get("user_id")
        if not uid:
            return None
        row = g.db.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        return dict(row) if row else None

    def can_see_wholesale(user: dict[str, Any] | None) -> bool:
        if not user:
            return False
        if user["role"] == "admin":
            return True
        return user["role"] == "partner" and user["partner_status"] == "approved"

    def effective_price(product: dict[str, Any], user: dict[str, Any] | None) -> int:
        if can_see_wholesale(user) and product.get("wholesale_price"):
            if user and "سطح ۲" in (user.get("partner_tier") or "") and product.get("wholesale_tier2_price"):
                return int(product["wholesale_tier2_price"])
            return int(product["wholesale_price"])
        return int(product["retail_price"])

    @app.template_filter("fa_num")
    def fa_num_filter(value: Any) -> str:
        if value is None:
            return "۰"
        text = str(value)
        return text.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))

    @app.template_filter("fa_price")
    def fa_price_filter(value: Any) -> str:
        if value is None:
            return "۰"
        try:
            formatted = f"{int(value):,}"
        except (ValueError, TypeError):
            formatted = str(value)
        return formatted.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))

    @app.context_processor
    def inject_globals() -> dict[str, Any]:
        user = get_current_user()
        cart = session.get("cart", {})
        cart_count = sum(int(q) for q in cart.values()) if isinstance(cart, dict) else 0
        brands = [
            r["brand"]
            for r in g.db.execute("SELECT DISTINCT brand FROM vehicles ORDER BY brand").fetchall()
        ]
        systems = [
            dict(r)
            for r in g.db.execute("SELECT * FROM systems ORDER BY id").fetchall()
        ]
        return {
            "current_user": user,
            "can_see_wholesale": can_see_wholesale(user),
            "cart_count": cart_count,
            "nav_brands": brands,
            "nav_systems": systems,
        }

    # ---------------- Storefront & Search ----------------

    @app.route("/")
    def index():
        featured = search_products(g.db, sort="relevance", limit=8, include_relations=True)["items"]
        articles = [
            dict(r)
            for r in g.db.execute("SELECT * FROM articles ORDER BY id DESC LIMIT 3").fetchall()
        ]
        total_products = g.db.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        total_vehicles = g.db.execute("SELECT COUNT(*) FROM vehicles").fetchone()[0]
        vehicles = [
            dict(r)
            for r in g.db.execute("SELECT * FROM vehicles ORDER BY brand, model").fetchall()
        ]
        return render_template(
            "index.html",
            featured=featured,
            articles=articles,
            total_products=total_products,
            total_vehicles=total_vehicles,
            vehicles=vehicles,
        )

    @app.route("/shop")
    def shop():
        q = request.args.get("q", "").strip()
        brand = request.args.get("brand", "").strip()
        model = request.args.get("model", "").strip()
        year_str = request.args.get("year", "").strip()
        year = int(year_str) if year_str.isdigit() else None
        system_slug = request.args.get("system", "").strip()
        authenticity = request.args.get("authenticity", "").strip()
        in_stock = request.args.get("in_stock") == "1"
        sort = request.args.get("sort", "relevance").strip()

        results = search_products(
            g.db,
            query=q,
            brand=brand,
            model=model,
            year=year,
            system_slug=system_slug,
            authenticity=authenticity,
            in_stock_only=in_stock,
            sort=sort,
            limit=100,
        )
        vehicles = [
            dict(r)
            for r in g.db.execute("SELECT * FROM vehicles ORDER BY brand, model").fetchall()
        ]
        return render_template(
            "shop.html",
            results=results,
            vehicles=vehicles,
            filters={
                "q": q,
                "brand": brand,
                "model": model,
                "year": year_str,
                "system": system_slug,
                "authenticity": authenticity,
                "in_stock": in_stock,
                "sort": sort,
            },
        )

    @app.route("/vehicle-selector")
    def vehicle_selector():
        brand = request.args.get("brand", "").strip()
        model = request.args.get("model", "").strip()
        year_str = request.args.get("year", "").strip()
        year = int(year_str) if year_str.isdigit() else None
        system_slug = request.args.get("system", "").strip()

        vehicles = [
            dict(r)
            for r in g.db.execute("SELECT * FROM vehicles ORDER BY brand, model").fetchall()
        ]
        results = None
        if brand or model or system_slug:
            results = search_products(
                g.db,
                brand=brand,
                model=model,
                year=year,
                system_slug=system_slug,
                limit=60,
            )
        return render_template(
            "vehicle_selector.html",
            vehicles=vehicles,
            results=results,
            selected={"brand": brand, "model": model, "year": year_str, "system": system_slug},
        )

    @app.route("/oem-search")
    def oem_search():
        q = request.args.get("q", "").strip()
        results = None
        if q:
            results = search_products(g.db, query=q, limit=40)
        sample_codes = [
            ("1004010GG010", "کیت تسمه تایم جک S5"),
            ("3501130U1510", "لنت جلو جک S5"),
            ("T11-3501075", "دیسک ترمز X33 / تیگو ۵"),
            ("F01R00C077", "سنسور اکسیژن بوش"),
            ("1700010U8520", "ساعت گیربکس DCT (ناموجود)"),
        ]
        return render_template("oem_search.html", q=q, results=results, sample_codes=sample_codes)

    @app.route("/product/<sku>")
    def product_detail(sku: str):
        row = g.db.execute(
            """
            SELECT p.*, s.name_fa AS system_name_fa, s.name_en AS system_name_en, s.slug AS system_slug
            FROM products p
            JOIN systems s ON s.id = p.system_id
            WHERE p.sku = ? OR p.oem_normalized = ?
            """,
            (sku, normalize_code(sku)),
        ).fetchone()
        if not row:
            abort(404)
        product = dict(row)
        product["vehicles"] = fetch_product_compatibility(g.db, product["id"])
        product["alternatives"] = fetch_product_alternatives(g.db, product["id"])
        try:
            product["specs"] = json.loads(product.get("specs_json") or "{}")
        except json.JSONDecodeError:
            product["specs"] = {}
        related = search_products(
            g.db, system_slug=product["system_slug"], limit=5, include_relations=False
        )["items"]
        related = [r for r in related if r["id"] != product["id"]][:4]
        return render_template("product_detail.html", product=product, related=related)

    # ---------------- Inquiry (Single / Multi-Part / Photo) ----------------

    @app.route("/inquiry", methods=["GET", "POST"])
    def inquiry():
        user = get_current_user()
        prefill_part = request.args.get("part", "").strip()
        prefill_vehicle = request.args.get("vehicle", "").strip()

        if request.method == "POST":
            name = request.form.get("requester_name", "").strip()
            phone = request.form.get("requester_phone", "").strip()
            vehicle_info = request.form.get("vehicle_info", "").strip()
            inquiry_mode = request.form.get("inquiry_mode", "تکی").strip()
            part_query = request.form.get("part_query", "").strip()
            bulk_list = request.form.get("bulk_list", "").strip()
            notes = request.form.get("notes", "").strip()

            if not name or not phone:
                flash("نام و شماره تماس برای ثبت استعلام الزامی است.", "error")
                return redirect(url_for("inquiry"))

            items: list[dict[str, Any]] = []
            if part_query:
                items.append({"name": part_query, "oem": "", "qty": 1})
            if bulk_list:
                for line in bulk_list.splitlines():
                    line = line.strip()
                    if line:
                        items.append({"name": line, "oem": "", "qty": 1})

            attachment_path = ""
            photo = request.files.get("part_photo")
            if photo and photo.filename:
                ext = Path(photo.filename).suffix.lower()
                if ext in ALLOWED_IMAGE_EXTS:
                    safe_name = f"inq_{secrets.token_hex(6)}{ext}"
                    photo.save(app.config["UPLOAD_DIR"] / safe_name)
                    attachment_path = f"/uploads/{safe_name}"
                else:
                    flash("فرمت تصویر آپلودی مجاز نیست (png, jpg, webp).", "error")
                    return redirect(url_for("inquiry"))

            inquiry_code = f"YY-INQ-{secrets.randbelow(9000) + 1000}"
            req_type = "همکار" if (user and user["role"] == "partner") else "عادی"
            g.db.execute(
                """
                INSERT INTO inquiries (
                    inquiry_code, user_id, requester_name, requester_phone, requester_type,
                    vehicle_info, inquiry_mode, part_query, items_json, attachment_path, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    inquiry_code,
                    user["id"] if user else None,
                    name,
                    phone,
                    req_type,
                    vehicle_info,
                    inquiry_mode,
                    part_query or (items[0]["name"] if items else "ارسال تصویر قطعه"),
                    json.dumps(items, ensure_ascii=False),
                    attachment_path,
                    notes,
                ),
            )
            g.db.commit()
            flash(f"درخواست استعلام شما با کد پیگیری {inquiry_code} با موفقیت ثبت شد.", "success")
            if user:
                return redirect(url_for("account"))
            return redirect(url_for("inquiry", code=inquiry_code))

        return render_template(
            "inquiry.html",
            prefill_part=prefill_part,
            prefill_vehicle=prefill_vehicle,
            submitted_code=request.args.get("code", ""),
        )

    @app.route("/uploads/<filename>")
    def serve_upload(filename: str):
        safe = secure_filename(filename)
        file_path = app.config["UPLOAD_DIR"] / safe
        if not file_path.exists():
            abort(404)
        return Response(file_path.read_bytes(), mimetype="application/octet-stream")

    # ---------------- Cart & Checkout ----------------

    @app.route("/cart")
    def cart_view():
        user = get_current_user()
        cart = session.get("cart", {})
        items: list[dict[str, Any]] = []
        total = 0
        for sku, qty_val in cart.items():
            row = g.db.execute("SELECT * FROM products WHERE sku = ?", (sku,)).fetchone()
            if not row:
                continue
            prod = dict(row)
            qty = max(1, int(qty_val))
            unit_price = effective_price(prod, user)
            line_total = unit_price * qty
            total += line_total
            items.append(
                {
                    "product": prod,
                    "qty": qty,
                    "unit_price": unit_price,
                    "line_total": line_total,
                }
            )
        return render_template("cart.html", items=items, total=total)

    @app.route("/cart/add", methods=["POST"])
    def cart_add():
        sku = request.form.get("sku", "").strip()
        qty = max(1, int(request.form.get("qty", "1") or 1))
        prod = g.db.execute("SELECT * FROM products WHERE sku = ?", (sku,)).fetchone()
        if not prod:
            flash("محصول مورد نظر یافت نشد.", "error")
            return redirect(url_for("shop"))
        if prod["stock_qty"] <= 0:
            flash("این قطعه در حال حاضر ناموجود است؛ می‌توانید از طریق فرم استعلام ثبت سفارش کنید.", "error")
            return redirect(url_for("inquiry", part=f"{prod['name_fa']} ({prod['oem_code']})"))

        cart = dict(session.get("cart", {}))
        new_qty = min(int(prod["stock_qty"]), int(cart.get(sku, 0)) + qty)
        cart[sku] = new_qty
        session["cart"] = cart
        flash(f"«{prod['name_fa']}» به سبد خرید اضافه شد.", "success")
        next_url = request.form.get("next") or request.referrer or url_for("cart_view")
        return redirect(next_url)

    @app.route("/cart/update", methods=["POST"])
    def cart_update():
        sku = request.form.get("sku", "").strip()
        qty = int(request.form.get("qty", "1") or 1)
        cart = dict(session.get("cart", {}))
        if qty <= 0:
            cart.pop(sku, None)
        else:
            prod = g.db.execute("SELECT stock_qty FROM products WHERE sku = ?", (sku,)).fetchone()
            max_q = int(prod["stock_qty"]) if prod else qty
            cart[sku] = min(qty, max(1, max_q))
        session["cart"] = cart
        return redirect(url_for("cart_view"))

    @app.route("/cart/remove", methods=["POST"])
    def cart_remove():
        sku = request.form.get("sku", "").strip()
        cart = dict(session.get("cart", {}))
        cart.pop(sku, None)
        session["cart"] = cart
        return redirect(url_for("cart_view"))

    @app.route("/checkout", methods=["GET", "POST"])
    def checkout():
        user = get_current_user()
        cart = session.get("cart", {})
        if not cart:
            flash("سبد خرید شما خالی است.", "error")
            return redirect(url_for("shop"))

        items: list[dict[str, Any]] = []
        total = 0
        for sku, qty_val in cart.items():
            row = g.db.execute("SELECT * FROM products WHERE sku = ?", (sku,)).fetchone()
            if not row:
                continue
            prod = dict(row)
            qty = min(int(qty_val), max(1, int(prod["stock_qty"])))
            unit_price = effective_price(prod, user)
            line_total = unit_price * qty
            total += line_total
            items.append({"product": prod, "qty": qty, "unit_price": unit_price, "line_total": line_total})

        if request.method == "POST":
            name = request.form.get("customer_name", "").strip()
            phone = request.form.get("customer_phone", "").strip()
            city = request.form.get("city", "").strip()
            address = request.form.get("address", "").strip()
            shipping_method = request.form.get("shipping_method", "پست پیشتاز / باربری").strip()
            notes = request.form.get("notes", "").strip()

            if not name or not phone or not city or not address:
                flash("تکمیل نام، تلفن، شهر و نشانی دقیق الزامی است.", "error")
                return redirect(url_for("checkout"))

            order_code = f"YY-ORD-{secrets.randbelow(9000) + 1000}"
            pricing_mode = "wholesale" if can_see_wholesale(user) else "retail"
            cur = g.db.execute(
                """
                INSERT INTO orders (
                    order_code, user_id, customer_name, customer_phone, city, address,
                    pricing_mode, total_amount, shipping_method, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_code,
                    user["id"] if user else None,
                    name,
                    phone,
                    city,
                    address,
                    pricing_mode,
                    total,
                    shipping_method,
                    notes,
                ),
            )
            order_id = cur.lastrowid
            for entry in items:
                p = entry["product"]
                g.db.execute(
                    """
                    INSERT INTO order_items (order_id, product_id, sku, product_name, oem_code, qty, unit_price, line_total)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (order_id, p["id"], p["sku"], p["name_fa"], p["oem_code"], entry["qty"], entry["unit_price"], entry["line_total"]),
                )
                g.db.execute(
                    "UPDATE products SET stock_qty = MAX(0, stock_qty - ?) WHERE id = ?",
                    (entry["qty"], p["id"]),
                )
            g.db.commit()
            session["cart"] = {}
            flash(f"سفارش شما با کد پیگیری {order_code} ثبت و پرداخت آزمایشی تأیید شد.", "success")
            if user:
                return redirect(url_for("account"))
            return redirect(url_for("index"))

        return render_template("checkout.html", items=items, total=total)

    # ---------------- Auth, Partner Onboarding & Account ----------------

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            phone = request.form.get("phone", "").strip()
            password = request.form.get("password", "").strip()
            user = g.db.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()
            if user and check_password_hash(user["password_hash"], password):
                session["user_id"] = user["id"]
                flash(f"خوش آمدید، {user['name']}", "success")
                return redirect(url_for("admin_dashboard") if user["role"] == "admin" else url_for("account"))
            flash("شماره تماس یا رمز عبور نادرست است.", "error")
        return render_template("login.html")

    @app.route("/demo-login/<role>", methods=["POST"])
    def demo_login(role: str):
        phone_map = {
            "customer": "09121112233",
            "partner": "09123334455",
            "pending": "09125556677",
            "admin": "09120000001",
        }
        phone = phone_map.get(role)
        if not phone:
            abort(404)
        user = g.db.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()
        if user:
            session["user_id"] = user["id"]
            flash(f"حساب آزمایشی فعال شد: {user['name']}", "success")
        return redirect(url_for("admin_dashboard") if role == "admin" else url_for("account"))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            phone = request.form.get("phone", "").strip()
            email = request.form.get("email", "").strip()
            password = request.form.get("password", "").strip()
            account_type = request.form.get("account_type", "customer").strip()
            shop_name = request.form.get("shop_name", "").strip()
            city = request.form.get("city", "").strip()
            activity_field = request.form.get("activity_field", "").strip()

            if not name or not phone or not password:
                flash("نام، شماره همراه و رمز عبور الزامی هستند.", "error")
                return redirect(url_for("register"))

            exists = g.db.execute("SELECT id FROM users WHERE phone = ?", (phone,)).fetchone()
            if exists:
                flash("این شماره تماس قبلاً ثبت شده است.", "error")
                return redirect(url_for("register"))

            role = "partner" if account_type == "partner" else "customer"
            partner_status = "pending" if role == "partner" else "none"
            cur = g.db.execute(
                """
                INSERT INTO users (name, phone, email, password_hash, role, partner_status, shop_name, city, activity_field)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    phone,
                    email,
                    generate_password_hash(password),
                    role,
                    partner_status,
                    shop_name,
                    city,
                    activity_field,
                ),
            )
            g.db.commit()
            session["user_id"] = cur.lastrowid
            if role == "partner":
                flash("ثبت‌نام همکار انجام شد. قیمت‌های همکاری پس از تأیید مدیر فعال خواهند شد.", "success")
            else:
                flash("ثبت‌نام شما با موفقیت انجام شد.", "success")
            return redirect(url_for("account"))

        return render_template("register.html")

    @app.route("/logout")
    def logout():
        session.pop("user_id", None)
        flash("از حساب کاربری خارج شدید.", "success")
        return redirect(url_for("index"))

    @app.route("/partner")
    def partner_landing():
        return render_template("partner.html")

    @app.route("/account")
    def account():
        user = get_current_user()
        if not user:
            return redirect(url_for("login"))

        orders = [
            dict(r)
            for r in g.db.execute(
                "SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC", (user["id"],)
            ).fetchall()
        ]
        for o in orders:
            o["items"] = [
                dict(ir)
                for ir in g.db.execute("SELECT * FROM order_items WHERE order_id = ?", (o["id"],)).fetchall()
            ]
        inquiries = [
            dict(r)
            for r in g.db.execute(
                "SELECT * FROM inquiries WHERE user_id = ? OR requester_phone = ? ORDER BY id DESC",
                (user["id"], user["phone"]),
            ).fetchall()
        ]
        returns = [
            dict(r)
            for r in g.db.execute(
                """
                SELECT rr.*, o.order_code
                FROM return_requests rr
                JOIN orders o ON o.id = rr.order_id
                WHERE rr.user_id = ?
                ORDER BY rr.id DESC
                """,
                (user["id"],),
            ).fetchall()
        ]
        return render_template("account.html", orders=orders, inquiries=inquiries, returns=returns)

    @app.route("/account/return", methods=["POST"])
    def account_return_request():
        user = get_current_user()
        if not user:
            return redirect(url_for("login"))
        order_id = int(request.form.get("order_id", "0") or 0)
        request_type = request.form.get("request_type", "مرجوعی").strip()
        reason = request.form.get("reason", "").strip()
        order = g.db.execute(
            "SELECT id FROM orders WHERE id = ? AND user_id = ?", (order_id, user["id"])
        ).fetchone()
        if not order or not reason:
            flash("سفارش معتبر نیست یا دلیل درخواست وارد نشده است.", "error")
            return redirect(url_for("account"))
        g.db.execute(
            "INSERT INTO return_requests (order_id, user_id, request_type, reason) VALUES (?, ?, ?, ?)",
            (order_id, user["id"], request_type, reason),
        )
        g.db.commit()
        flash("درخواست تعویض/مرجوعی ثبت شد و توسط کارشناس بررسی می‌شود.", "success")
        return redirect(url_for("account"))

    # ---------------- Content & Policy Pages ----------------

    @app.route("/articles")
    def articles_list():
        articles = [dict(r) for r in g.db.execute("SELECT * FROM articles ORDER BY id DESC").fetchall()]
        return render_template("articles.html", articles=articles)

    @app.route("/articles/<slug>")
    def article_detail(slug: str):
        row = g.db.execute("SELECT * FROM articles WHERE slug = ?", (slug,)).fetchone()
        if not row:
            abort(404)
        return render_template("article_detail.html", article=dict(row))

    @app.route("/about")
    def about():
        return render_template("info_page.html", page_key="about")

    @app.route("/contact", methods=["GET", "POST"])
    def contact():
        if request.method == "POST":
            flash("پیام شما ثبت شد. کارشناسان یارا یدک در اولین فرصت تماس می‌گیرند.", "success")
            return redirect(url_for("contact"))
        return render_template("info_page.html", page_key="contact")

    @app.route("/faq")
    def faq():
        return render_template("info_page.html", page_key="faq")

    @app.route("/terms")
    def terms():
        return render_template("info_page.html", page_key="terms")

    @app.route("/shipping-returns")
    def shipping_returns():
        return render_template("info_page.html", page_key="shipping")

    @app.route("/warranty")
    def warranty():
        return render_template("info_page.html", page_key="warranty")

    @app.route("/healthz")
    def healthz():
        count = g.db.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        return jsonify({"status": "ok", "service": "yara-yadak", "products": count})

    @app.route("/intro")
    def intro_brochure():
        intro_file = BASE_DIR / "yara_yadak_intro.html"
        if not intro_file.exists():
            abort(404)
        return Response(intro_file.read_text(encoding="utf-8"), mimetype="text/html; charset=utf-8")

    @app.route("/intro.pdf")
    def intro_pdf():
        pdf_file = BASE_DIR / "yara_yadak_intro.pdf"
        if not pdf_file.exists():
            abort(404)
        return Response(
            pdf_file.read_bytes(),
            mimetype="application/pdf",
            headers={"Content-Disposition": "inline; filename=yara_yadak_intro.pdf"},
        )

    # ---------------- JSON APIs ----------------

    @app.route("/api/vehicles")
    def api_vehicles():
        brand = request.args.get("brand", "").strip()
        if brand:
            rows = g.db.execute(
                "SELECT * FROM vehicles WHERE brand = ? ORDER BY model", (brand,)
            ).fetchall()
        else:
            rows = g.db.execute("SELECT * FROM vehicles ORDER BY brand, model").fetchall()
        return jsonify([dict(r) for r in rows])

    @app.route("/api/search")
    def api_search():
        q = request.args.get("q", "").strip()
        user = get_current_user()
        res = search_products(g.db, query=q, limit=12, include_relations=False)
        show_ws = can_see_wholesale(user)
        payload = [
            {
                "sku": p["sku"],
                "name_fa": p["name_fa"],
                "name_en": p["name_en"],
                "oem_code": p["oem_code"],
                "manufacturer": p["manufacturer"],
                "stock_qty": p["stock_qty"],
                "retail_price": p["retail_price"],
                "wholesale_price": p["wholesale_price"] if show_ws else None,
                "url": url_for("product_detail", sku=p["sku"]),
            }
            for p in res["items"]
        ]
        return jsonify({"items": payload, "total": res["total"], "suggestion": res["suggestion"]})

    # ---------------- Admin Panel ----------------

    def require_admin() -> dict[str, Any] | None:
        user = get_current_user()
        if not user or user["role"] != "admin":
            return None
        return user

    @app.route("/admin")
    def admin_dashboard():
        if not require_admin():
            flash("برای ورود به پنل مدیریت ابتدا با حساب مدیر وارد شوید.", "error")
            return redirect(url_for("login"))

        stats = {
            "products_count": g.db.execute("SELECT COUNT(*) FROM products").fetchone()[0],
            "out_of_stock_count": g.db.execute("SELECT COUNT(*) FROM products WHERE stock_qty = 0").fetchone()[0],
            "vehicles_count": g.db.execute("SELECT COUNT(*) FROM vehicles").fetchone()[0],
            "orders_count": g.db.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
            "sales_total": g.db.execute("SELECT COALESCE(SUM(total_amount), 0) FROM orders").fetchone()[0],
            "pending_inquiries": g.db.execute("SELECT COUNT(*) FROM inquiries WHERE status = 'در انتظار بررسی'").fetchone()[0],
            "pending_partners": g.db.execute("SELECT COUNT(*) FROM users WHERE role = 'partner' AND partner_status = 'pending'").fetchone()[0],
        }
        recent_orders = [dict(r) for r in g.db.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 5").fetchall()]
        recent_inquiries = [dict(r) for r in g.db.execute("SELECT * FROM inquiries ORDER BY id DESC LIMIT 5").fetchall()]
        low_stock = [dict(r) for r in g.db.execute("SELECT * FROM products WHERE stock_qty <= 10 ORDER BY stock_qty ASC LIMIT 6").fetchall()]
        return render_template(
            "admin/dashboard.html",
            stats=stats,
            recent_orders=recent_orders,
            recent_inquiries=recent_inquiries,
            low_stock=low_stock,
        )

    @app.route("/admin/products", methods=["GET", "POST"])
    def admin_products():
        if not require_admin():
            return redirect(url_for("login"))

        if request.method == "POST":
            sku = request.form.get("sku", "").strip()
            name_fa = request.form.get("name_fa", "").strip()
            name_en = request.form.get("name_en", "").strip()
            oem_code = request.form.get("oem_code", "").strip()
            alt_codes = request.form.get("alt_codes", "").strip()
            warehouse_code = request.form.get("warehouse_code", "").strip()
            system_id = int(request.form.get("system_id", "1") or 1)
            manufacturer = request.form.get("manufacturer", "").strip()
            authenticity = request.form.get("authenticity", "اصلی (Genuine)").strip()
            authenticity_note = request.form.get("authenticity_note", "").strip()
            warranty_terms = request.form.get("warranty_terms", "").strip()
            stock_qty = int(request.form.get("stock_qty", "0") or 0)
            warehouse_location = request.form.get("warehouse_location", "").strip()
            retail_price = int(request.form.get("retail_price", "0") or 0)
            wholesale_price = int(request.form.get("wholesale_price", "0") or 0)
            description_fa = request.form.get("description_fa", "").strip()
            vehicle_ids = [int(v) for v in request.form.getlist("vehicle_ids") if v.isdigit()]

            if not sku or not name_fa or not oem_code:
                flash("فیلدهای شناسه محصول، نام فارسی و کد OEM الزامی هستند.", "error")
                return redirect(url_for("admin_products"))

            oem_norm = normalize_code(oem_code)
            dup = g.db.execute(
                "SELECT id FROM products WHERE sku = ? OR oem_normalized = ?", (sku, oem_norm)
            ).fetchone()
            if dup:
                flash("محصولی با این SKU یا کد OEM از قبل وجود دارد (جلوگیری از ثبت رکورد تکراری).", "error")
                return redirect(url_for("admin_products"))

            alt_norms = " ".join(normalize_code(c) for c in re.split(r"[,،;|\s]+", alt_codes) if c)
            wh = warehouse_code or f"WH-{normalize_code(sku)}"
            blob = build_search_blob(sku, name_fa, name_en, oem_code, alt_codes, wh, manufacturer, description_fa)
            cur = g.db.execute(
                """
                INSERT INTO products (
                    sku, name_fa, name_en, oem_code, oem_normalized, alt_codes, alt_codes_normalized,
                    warehouse_code, system_id, manufacturer, authenticity, authenticity_note, warranty_terms,
                    image_url, stock_qty, warehouse_location, retail_price, wholesale_price,
                    wholesale_tier2_price, description_fa, search_blob
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sku, name_fa, name_en or sku, oem_code, oem_norm, alt_codes, alt_norms,
                    wh, system_id, manufacturer or "OEM", authenticity, authenticity_note, warranty_terms,
                    "/static/img/part-default.svg", stock_qty, warehouse_location, retail_price,
                    wholesale_price or int(retail_price * 0.85), int((wholesale_price or retail_price) * 0.92),
                    description_fa, blob,
                ),
            )
            pid = cur.lastrowid
            for vid in vehicle_ids:
                g.db.execute("INSERT OR IGNORE INTO product_vehicles (product_id, vehicle_id) VALUES (?, ?)", (pid, vid))
            g.db.commit()
            flash(f"قطعه «{name_fa}» با موفقیت ثبت و به خودروهای انتخابی متصل شد.", "success")
            return redirect(url_for("admin_products"))

        q = request.args.get("q", "").strip()
        products = search_products(g.db, query=q, limit=150)["items"]
        vehicles = [dict(r) for r in g.db.execute("SELECT * FROM vehicles ORDER BY brand, model").fetchall()]
        systems = [dict(r) for r in g.db.execute("SELECT * FROM systems ORDER BY id").fetchall()]
        return render_template("admin/products.html", products=products, vehicles=vehicles, systems=systems, q=q)

    @app.route("/admin/products/<int:product_id>/stock", methods=["POST"])
    def admin_update_product_stock(product_id: int):
        if not require_admin():
            return redirect(url_for("login"))
        stock_qty = max(0, int(request.form.get("stock_qty", "0") or 0))
        retail_price = max(0, int(request.form.get("retail_price", "0") or 0))
        wholesale_price = max(0, int(request.form.get("wholesale_price", "0") or 0))
        g.db.execute(
            "UPDATE products SET stock_qty = ?, retail_price = ?, wholesale_price = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (stock_qty, retail_price, wholesale_price, product_id),
        )
        g.db.commit()
        flash("موجودی و قیمت محصول به‌روزرسانی شد.", "success")
        return redirect(url_for("admin_products"))

    @app.route("/admin/products/<int:product_id>/delete", methods=["POST"])
    def admin_delete_product(product_id: int):
        if not require_admin():
            return redirect(url_for("login"))
        g.db.execute("DELETE FROM products WHERE id = ?", (product_id,))
        g.db.commit()
        flash("محصول حذف شد.", "success")
        return redirect(url_for("admin_products"))

    @app.route("/admin/import", methods=["GET", "POST"])
    def admin_import():
        if not require_admin():
            return redirect(url_for("login"))
        report = None
        if request.method == "POST":
            up = request.files.get("data_file")
            update_existing = request.form.get("update_existing") == "1"
            if not up or not up.filename:
                flash("فایلی انتخاب نشده است.", "error")
            else:
                try:
                    report = import_products_file(g.db, up.filename, up.read(), update_existing=update_existing)
                    flash(
                        f"پردازش فایل انجام شد: {report['inserted']} ثبت جدید، {report['updated']} به‌روزرسانی، {report['skipped']} ردشده.",
                        "success",
                    )
                except ValueError as exc:
                    flash(str(exc), "error")
        return render_template("admin/import.html", report=report)

    @app.route("/admin/import/template.xlsx")
    def admin_template_xlsx():
        if not require_admin():
            return redirect(url_for("login"))
        return Response(
            generate_template_xlsx(),
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=yara_yadak_products_template.xlsx"},
        )

    @app.route("/admin/import/template.csv")
    def admin_template_csv():
        if not require_admin():
            return redirect(url_for("login"))
        return Response(
            generate_template_csv(),
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=yara_yadak_products_template.csv"},
        )

    @app.route("/admin/vehicles", methods=["GET", "POST"])
    def admin_vehicles():
        if not require_admin():
            return redirect(url_for("login"))
        if request.method == "POST":
            brand = request.form.get("brand", "").strip()
            model = request.form.get("model", "").strip()
            year_from = int(request.form.get("year_from", "1390") or 1390)
            year_to = int(request.form.get("year_to", "1403") or 1403)
            if brand and model:
                slug = re.sub(r"[^a-z0-9]+", "-", f"{brand}-{model}".lower()).strip("-")
                g.db.execute(
                    "INSERT OR IGNORE INTO vehicles (brand, model, year_from, year_to, slug) VALUES (?, ?, ?, ?, ?)",
                    (brand, model, year_from, year_to, slug),
                )
                g.db.commit()
                flash("مدل خودرو ثبت شد.", "success")
            return redirect(url_for("admin_vehicles"))
        vehicles = [
            dict(r)
            for r in g.db.execute(
                """
                SELECT v.*, COUNT(pv.id) AS parts_count
                FROM vehicles v
                LEFT JOIN product_vehicles pv ON pv.vehicle_id = v.id
                GROUP BY v.id
                ORDER BY v.brand, v.model
                """
            ).fetchall()
        ]
        return render_template("admin/vehicles.html", vehicles=vehicles)

    @app.route("/admin/orders", methods=["GET", "POST"])
    def admin_orders():
        if not require_admin():
            return redirect(url_for("login"))
        if request.method == "POST":
            order_id = int(request.form.get("order_id", "0") or 0)
            order_status = request.form.get("order_status", "").strip()
            if order_id and order_status:
                g.db.execute("UPDATE orders SET order_status = ? WHERE id = ?", (order_status, order_id))
                g.db.commit()
                flash("وضعیت سفارش به‌روزرسانی شد.", "success")
            return redirect(url_for("admin_orders"))
        orders = [dict(r) for r in g.db.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()]
        for o in orders:
            o["items"] = [
                dict(ir)
                for ir in g.db.execute("SELECT * FROM order_items WHERE order_id = ?", (o["id"],)).fetchall()
            ]
        returns = [
            dict(r)
            for r in g.db.execute(
                "SELECT rr.*, o.order_code FROM return_requests rr JOIN orders o ON o.id = rr.order_id ORDER BY rr.id DESC"
            ).fetchall()
        ]
        return render_template("admin/orders.html", orders=orders, returns=returns)

    @app.route("/admin/inquiries", methods=["GET", "POST"])
    def admin_inquiries():
        if not require_admin():
            return redirect(url_for("login"))
        if request.method == "POST":
            inq_id = int(request.form.get("inquiry_id", "0") or 0)
            status = request.form.get("status", "پاسخ داده شده").strip()
            reply = request.form.get("admin_reply", "").strip()
            quoted_total = int(request.form.get("quoted_total", "0") or 0)
            g.db.execute(
                "UPDATE inquiries SET status = ?, admin_reply = ?, quoted_total = ? WHERE id = ?",
                (status, reply, quoted_total, inq_id),
            )
            g.db.commit()
            flash("پاسخ استعلام ثبت و برای مشتری قابل مشاهده شد.", "success")
            return redirect(url_for("admin_inquiries"))
        inquiries = [dict(r) for r in g.db.execute("SELECT * FROM inquiries ORDER BY id DESC").fetchall()]
        return render_template("admin/inquiries.html", inquiries=inquiries)

    @app.route("/admin/users", methods=["GET", "POST"])
    def admin_users():
        if not require_admin():
            return redirect(url_for("login"))
        if request.method == "POST":
            uid = int(request.form.get("user_id", "0") or 0)
            partner_status = request.form.get("partner_status", "approved").strip()
            partner_tier = request.form.get("partner_tier", "سطح ۱ (تعمیرگاه)").strip()
            g.db.execute(
                "UPDATE users SET partner_status = ?, partner_tier = ? WHERE id = ?",
                (partner_status, partner_tier, uid),
            )
            g.db.commit()
            flash("وضعیت حساب همکار به‌روزرسانی شد.", "success")
            return redirect(url_for("admin_users"))
        users = [dict(r) for r in g.db.execute("SELECT * FROM users ORDER BY id DESC").fetchall()]
        return render_template("admin/users.html", users=users)

    return app


if __name__ == "__main__":
    application = create_app()
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5055"))
    application.run(host=host, port=port, debug=True)
