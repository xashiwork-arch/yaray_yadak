document.addEventListener("DOMContentLoaded", () => {
  // Mobile nav toggle
  const navToggle = document.getElementById("navToggle");
  const mainNav = document.getElementById("mainNav");
  if (navToggle && mainNav) {
    navToggle.addEventListener("click", () => mainNav.classList.toggle("open"));
  }

  // Live Header Search
  const searchInput = document.getElementById("headerSearchInput");
  const searchDrop = document.getElementById("headerSearchDropdown");
  let debounceTimer = null;

  if (searchInput && searchDrop) {
    searchInput.addEventListener("input", () => {
      clearTimeout(debounceTimer);
      const q = searchInput.value.trim();
      if (q.length < 2) {
        searchDrop.classList.remove("open");
        searchDrop.innerHTML = "";
        return;
      }
      debounceTimer = setTimeout(async () => {
        try {
          const res = await fetch(`/api/search?q=${encodeURIComponent(q)}`);
          const data = await res.json();
          if (!data.items || data.items.length === 0) {
            searchDrop.innerHTML = `<div class="search-drop-item"><span>قطعه‌ای یافت نشد. <a href="/inquiry?part=${encodeURIComponent(q)}" style="color:#D97706;font-weight:700;">ثبت استعلام فوری</a></span></div>`;
          } else {
            searchDrop.innerHTML = data.items
              .map(
                (item) => `
              <a class="search-drop-item" href="${item.url}">
                <div>
                  <div style="font-weight:700;color:#0F2942;">${item.name_fa}</div>
                  <div style="font-size:0.78rem;color:#64748B;">کد OEM: <strong>${item.oem_code}</strong> | ${item.manufacturer}</div>
                </div>
                <span class="badge ${item.stock_qty > 0 ? "badge-success" : "badge-danger"}">
                  ${item.stock_qty > 0 ? "موجود" : "استعلام"}
                </span>
              </a>`
              )
              .join("");
          }
          searchDrop.classList.add("open");
        } catch {
          searchDrop.classList.remove("open");
        }
      }, 220);
    });

    document.addEventListener("click", (e) => {
      if (!searchInput.contains(e.target) && !searchDrop.contains(e.target)) {
        searchDrop.classList.remove("open");
      }
    });
  }

  // Cascading Brand -> Model selector
  document.querySelectorAll("[data-brand-select]").forEach((brandSel) => {
    const form = brandSel.closest("form");
    const modelSel = form ? form.querySelector("[data-model-select]") : null;
    if (!modelSel) return;

    const allOptions = Array.from(modelSel.querySelectorAll("option[data-brand]"));
    const syncModels = () => {
      const selectedBrand = brandSel.value;
      const currentModel = modelSel.value;
      let stillValid = false;
      allOptions.forEach((opt) => {
        const show = !selectedBrand || opt.dataset.brand === selectedBrand;
        opt.hidden = !show;
        opt.disabled = !show;
        if (show && opt.value === currentModel) stillValid = true;
      });
      if (!stillValid) modelSel.value = "";
    };
    brandSel.addEventListener("change", syncModels);
    syncModels();
  });
});
