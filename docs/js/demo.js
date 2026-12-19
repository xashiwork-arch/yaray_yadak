(() => {
  let catalog = { vehicles: [], systems: [], products: [], alternatives: {}, articles: [] };
  let currentRole = "customer"; // customer | partner | pending
  let cart = [];

  const faDigits = (v) => String(v ?? "").replace(/\d/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[d]);
  const faPrice = (n) => faDigits(Number(n || 0).toLocaleString("en-US"));
  const normCode = (s) =>
    String(s || "")
      .replace(/[۰-۹]/g, (d) => String("۰۱۲۳۴۵۶۷۸۹".indexOf(d)))
      .toUpperCase()
      .replace(/[^A-Z0-9]/g, "");

  const normText = (s) => {
    let t = String(s || "")
      .replace(/ي/g, "ی")
      .replace(/ك/g, "ک")
      .replace(/[۰-۹]/g, (d) => String("۰۱۲۳۴۵۶۷۸۹".indexOf(d)))
      .toLowerCase()
      .trim();
    const typos = {
      "واتر پمپ": "واترپمپ",
      "تسمه تايم": "تسمه تایم",
      "کمک فنر": "کمک‌فنر",
      "پمپ بنزين": "پمپ بنزین",
      "سر سيلندر": "سرسیلندر",
    };
    Object.entries(typos).forEach(([k, v]) => {
      t = t.replaceAll(k, v);
    });
    return t;
  };

  const canSeeWholesale = () => currentRole === "partner";
  const unitPrice = (p) => (canSeeWholesale() ? p.wholesale_price : p.retail_price);

  function openModal(id) {
    document.getElementById(id)?.classList.add("open");
  }
  function closeModal(id) {
    document.getElementById(id)?.classList.remove("open");
  }

  document.querySelectorAll("[data-close]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.dataset.close));
  });
  document.querySelectorAll(".modal-backdrop").forEach((bg) => {
    bg.addEventListener("click", (e) => {
      if (e.target === bg) bg.classList.remove("open");
    });
  });

  function updateRoleUI() {
    document.querySelectorAll(".demo-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.role === currentRole);
    });
    const labels = {
      customer: "مشتری عادی (قیمت خرده‌فروشی)",
      partner: "همکار تأییدشده (قیمت عمده فعال)",
      pending: "همکار در انتظار تأیید مدیر (نرخ همکار مخفی)",
    };
    document.getElementById("roleStatusText").innerHTML =
      `<strong>پیش‌نمایش آنلاین (GitHub Pages):</strong> حالت فعال: <strong>${labels[currentRole]}</strong>`;
    renderProducts();
    updateCartBadge();
  }

  document.querySelectorAll(".demo-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentRole = btn.dataset.role;
      updateRoleUI();
    });
  });

  function populateFilters() {
    const brandSel = document.getElementById("filterBrand");
    const modelSel = document.getElementById("filterModel");
    const sysSel = document.getElementById("filterSystem");

    const brands = [...new Set(catalog.vehicles.map((v) => v.brand))];
    brands.forEach((b) => {
      const opt = document.createElement("option");
      opt.value = b;
      opt.textContent = b;
      brandSel.appendChild(opt);
    });

    const syncModels = () => {
      const chosen = brandSel.value;
      modelSel.innerHTML = '<option value="">همه مدل‌ها</option>';
      catalog.vehicles
        .filter((v) => !chosen || v.brand === chosen)
        .forEach((v) => {
          const opt = document.createElement("option");
          opt.value = v.model;
          opt.textContent = `${v.model} (${faDigits(v.year_from)}-${faDigits(v.year_to)})`;
          modelSel.appendChild(opt);
        });
    };
    brandSel.addEventListener("change", () => {
      syncModels();
      renderProducts();
    });
    modelSel.addEventListener("change", renderProducts);
    syncModels();

    catalog.systems.forEach((s) => {
      const opt = document.createElement("option");
      opt.value = s.slug;
      opt.textContent = `${s.name_fa} (${s.name_en})`;
      sysSel.appendChild(opt);
    });
    sysSel.addEventListener("change", renderProducts);

    document.getElementById("systemsGrid").innerHTML = catalog.systems
      .map(
        (s) => `
      <a href="#catalog" class="system-card system-pick" data-sys="${s.slug}">
        <strong>${s.name_fa}</strong>
        <span>${s.sample_parts}</span>
      </a>`
      )
      .join("");

    document.querySelectorAll(".system-pick").forEach((el) => {
      el.addEventListener("click", () => {
        sysSel.value = el.dataset.sys;
        renderProducts();
      });
    });
  }

  function getFilteredProducts() {
    const qRaw = document.getElementById("searchInput").value.trim();
    const qNorm = normText(qRaw);
    const qCode = normCode(qRaw);
    const brand = document.getElementById("filterBrand").value;
    const model = document.getElementById("filterModel").value;
    const sys = document.getElementById("filterSystem").value;
    const inStock = document.getElementById("inStockOnly").checked;

    return catalog.products.filter((p) => {
      if (inStock && p.stock_qty <= 0) return false;
      if (sys && p.system_slug !== sys) return false;
      if (brand && !p.vehicles.some((v) => v.brand === brand)) return false;
      if (model && !p.vehicles.some((v) => v.model === model)) return false;

      if (qNorm || qCode) {
        const codes = [normCode(p.sku), normCode(p.oem_code), normCode(p.warehouse_code), normCode(p.alt_codes)].join(" ");
        const textBlob = normText(`${p.name_fa} ${p.name_en} ${p.manufacturer} ${p.description_fa}`);
        const codeMatch = qCode.length >= 2 && codes.includes(qCode);
        const tokens = qNorm.split(/\s+/).filter(Boolean);
        const textMatch = tokens.length > 0 && tokens.every((t) => textBlob.includes(t) || codes.includes(normCode(t)));
        return codeMatch || textMatch;
      }
      return true;
    });
  }

  function renderProducts() {
    const items = getFilteredProducts();
    document.getElementById("resultsCount").textContent = faDigits(items.length);
    const grid = document.getElementById("productsGrid");

    if (!items.length) {
      grid.innerHTML = `
        <div class="card" style="grid-column:1 / -1;text-align:center;">
          <h3>قطعه‌ای با این فیلتر یافت نشد</h3>
          <button type="button" class="btn btn-accent" id="emptyInqBtn">ثبت درخواست استعلام</button>
        </div>`;
      document.getElementById("emptyInqBtn")?.addEventListener("click", () => {
        document.getElementById("inqPart").value = document.getElementById("searchInput").value;
        openModal("inquiryModal");
      });
      return;
    }

    grid.innerHTML = items
      .map(
        (p) => `
      <article class="product-card">
        <div>
          <div class="product-thumb" style="cursor:pointer;" data-detail="${p.sku}">
            <img src="${p.image_url}" alt="${p.name_fa}" />
          </div>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;">
            <span class="code-badge">${p.oem_code}</span>
            ${
              p.stock_qty > 0
                ? `<span class="badge badge-success">موجود (${faDigits(p.stock_qty)})</span>`
                : '<span class="badge badge-danger">ناموجود (استعلام)</span>'
            }
          </div>
          <h3 class="product-title" style="cursor:pointer;" data-detail="${p.sku}">${p.name_fa}</h3>
          <div class="product-en">${p.name_en}</div>
          <div style="font-size:0.78rem;color:#475569;margin-bottom:8px;"><strong>${p.manufacturer}</strong> | ${p.authenticity}</div>
          <div class="compat-chips">
            ${p.vehicles.map((v) => `<span class="compat-chip">${v.brand} ${v.model}</span>`).join("")}
          </div>
        </div>
        <div class="price-box">
          <div class="price-retail">${faPrice(p.retail_price)} <span style="font-size:0.75rem;font-weight:500;">تومان (خرده)</span></div>
          ${
            canSeeWholesale()
              ? `<div class="price-wholesale">نرخ همکار: ${faPrice(p.wholesale_price)} تومان</div>`
              : '<div class="price-locked">نرخ همکاری پس از تأیید حساب همکار</div>'
          }
          <div class="product-actions">
            ${
              p.stock_qty > 0
                ? `<button type="button" class="btn btn-primary btn-sm btn-block" data-add="${p.sku}">افزودن به سبد</button>`
                : `<button type="button" class="btn btn-accent btn-sm btn-block" data-inq="${p.name_fa} (${p.oem_code})">درخواست استعلام</button>`
            }
            <button type="button" class="btn btn-outline btn-sm" data-detail="${p.sku}">جزئیات</button>
          </div>
        </div>
      </article>`
      )
      .join("");

    grid.querySelectorAll("[data-detail]").forEach((el) => {
      el.addEventListener("click", () => showProductDetail(el.dataset.detail));
    });
    grid.querySelectorAll("[data-add]").forEach((el) => {
      el.addEventListener("click", () => addToCart(el.dataset.add));
    });
    grid.querySelectorAll("[data-inq]").forEach((el) => {
      el.addEventListener("click", () => {
        document.getElementById("inqPart").value = el.dataset.inq;
        openModal("inquiryModal");
      });
    });
  }

  function showProductDetail(sku) {
    const p = catalog.products.find((x) => x.sku === sku);
    if (!p) return;
    const alts = (catalog.alternatives[p.sku] || [])
      .map((a) => {
        const target = catalog.products.find((x) => x.sku === a.sku);
        return target ? `<li><strong>${target.name_fa}</strong> (کد: <code>${target.oem_code}</code>) — ${a.relation}</li>` : "";
      })
      .join("");

    document.getElementById("productModalBody").innerHTML = `
      <h2 style="margin-top:0;color:var(--navy-900);">${p.name_fa}</h2>
      <p style="color:var(--text-muted);font-size:0.88rem;">${p.name_en} | سازنده: <strong>${p.manufacturer}</strong> | ${p.authenticity}</p>
      <p>${p.description_fa}</p>
      <div class="alert alert-info">
        <strong>کد OEM:</strong> <code>${p.oem_code}</code> | <strong>کد جایگزین:</strong> <code>${p.alt_codes || "—"}</code> | <strong>محل انبار:</strong> ${p.warehouse_location}
      </div>
      <div style="background:#F8FAFC;padding:12px;border-radius:10px;border:1px solid var(--border);margin-bottom:12px;">
        <div>قیمت خرده: <strong>${faPrice(p.retail_price)} تومان</strong></div>
        ${
          canSeeWholesale()
            ? `<div style="color:var(--success);font-weight:700;">نرخ همکار: ${faPrice(p.wholesale_price)} تومان</div>`
            : '<div style="color:var(--warn);font-size:0.84rem;">نرخ همکاری پس از تأیید حساب همکار نمایش داده می‌شود.</div>'
        }
      </div>
      <h4>خودروهای سازگار (رکورد یکتا بدون تکرار):</h4>
      <table class="data-table" style="margin-bottom:12px;">
        <thead><tr><th>برند</th><th>مدل</th><th>سال ساخت</th><th>نکات</th></tr></thead>
        <tbody>
          ${p.vehicles
            .map(
              (v) => `<tr><td>${v.brand}</td><td>${v.model}</td><td>${faDigits(v.year_from)} تا ${faDigits(v.year_to)}</td><td>${v.note || "تطبیق فابریک"}</td></tr>`
            )
            .join("")}
        </tbody>
      </table>
      ${alts ? `<h4>جایگزین‌های تأییدشده:</h4><ul>${alts}</ul>` : ""}
      <div class="alert alert-success" style="margin-top:10px;"><strong>ضمانت و اصالت:</strong> ${p.authenticity_note} — ${p.warranty_terms}</div>
    `;
    openModal("productModal");
  }

  function addToCart(sku) {
    const prod = catalog.products.find((x) => x.sku === sku);
    if (!prod) return;
    const existing = cart.find((c) => c.sku === sku);
    if (existing) existing.qty = Math.min(prod.stock_qty, existing.qty + 1);
    else cart.push({ sku, qty: 1 });
    updateCartBadge();
    renderCart();
    openModal("cartModal");
  }

  function updateCartBadge() {
    const totalQty = cart.reduce((acc, c) => acc + c.qty, 0);
    document.getElementById("cartCount").textContent = faDigits(totalQty);
  }

  function renderCart() {
    const body = document.getElementById("cartModalBody");
    if (!cart.length) {
      body.innerHTML = "<p>سبد خرید خالی است.</p>";
      return;
    }
    let total = 0;
    const rows = cart
      .map((c) => {
        const p = catalog.products.find((x) => x.sku === c.sku);
        const u = unitPrice(p);
        const line = u * c.qty;
        total += line;
        return `<tr><td>${p.name_fa}</td><td>${faDigits(c.qty)}</td><td>${faPrice(u)} ت</td><td><strong>${faPrice(line)} ت</strong></td></tr>`;
      })
      .join("");
    body.innerHTML = `
      <p style="font-size:0.85rem;color:var(--text-muted);">نرخ محاسبه‌شده: <strong>${canSeeWholesale() ? "نرخ همکاری تأییدشده" : "نرخ خرده‌فروشی"}</strong></p>
      <table class="data-table"><thead><tr><th>قطعه</th><th>تعداد</th><th>واحد</th><th>جمع</th></tr></thead><tbody>${rows}</tbody></table>
      <div style="margin-top:14px;font-weight:900;font-size:1.1rem;">مبلغ کل: ${faPrice(total)} تومان</div>
      <div style="margin-top:12px;display:flex;gap:8px;">
        <button type="button" id="demoCheckoutBtn" class="btn btn-accent">ثبت سفارش آزمایشی</button>
        <button type="button" id="clearCartBtn" class="btn btn-outline">خالی‌کردن سبد</button>
      </div>
      <div id="checkoutMsg" style="margin-top:10px;"></div>
    `;
    document.getElementById("clearCartBtn")?.addEventListener("click", () => {
      cart = [];
      updateCartBadge();
      renderCart();
    });
    document.getElementById("demoCheckoutBtn")?.addEventListener("click", () => {
      const code = `YY-ORD-${Math.floor(1000 + Math.random() * 9000)}`;
      document.getElementById("checkoutMsg").innerHTML = `<div class="alert alert-success">سفارش آزمایشی با کد پیگیری <strong>${code}</strong> ثبت شد!</div>`;
    });
  }

  document.getElementById("openCartBtn").addEventListener("click", () => {
    renderCart();
    openModal("cartModal");
  });
  document.getElementById("openInquiryBtn").addEventListener("click", () => openModal("inquiryModal"));

  document.getElementById("inquiryForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const code = `YY-INQ-${Math.floor(1000 + Math.random() * 9000)}`;
    document.getElementById("inquiryResult").innerHTML = `<div class="alert alert-success">استعلام آزمایشی با کد پیگیری <strong>${code}</strong> ثبت شد.</div>`;
  });

  document.getElementById("topSearchForm").addEventListener("submit", (e) => {
    e.preventDefault();
    renderProducts();
    document.getElementById("catalog").scrollIntoView({ behavior: "smooth" });
  });
  document.getElementById("searchInput").addEventListener("input", renderProducts);
  document.getElementById("inStockOnly").addEventListener("change", renderProducts);
  document.getElementById("applyFinderBtn").addEventListener("click", () => {
    renderProducts();
    document.getElementById("catalog").scrollIntoView({ behavior: "smooth" });
  });
  document.getElementById("resetFiltersBtn").addEventListener("click", () => {
    document.getElementById("searchInput").value = "";
    document.getElementById("filterBrand").value = "";
    document.getElementById("filterModel").value = "";
    document.getElementById("filterSystem").value = "";
    document.getElementById("inStockOnly").checked = false;
    renderProducts();
  });

  document.querySelectorAll(".oem-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.getElementById("searchInput").value = chip.dataset.q;
      renderProducts();
      document.getElementById("catalog").scrollIntoView({ behavior: "smooth" });
    });
  });

  function renderArticles() {
    document.getElementById("articlesGrid").innerHTML = catalog.articles
      .map(
        (a) => `
      <article class="card" style="margin:0;">
        <span class="badge badge-navy">${a.category}</span>
        <h3 style="font-size:1rem;margin:10px 0 8px;">${a.title}</h3>
        <p style="font-size:0.86rem;color:var(--text-muted);">${a.summary}</p>
      </article>`
      )
      .join("");
  }

  fetch("data/catalog.json")
    .then((r) => r.json())
    .then((data) => {
      catalog = data;
      populateFilters();
      renderProducts();
      renderArticles();
      updateRoleUI();
    });
})();
