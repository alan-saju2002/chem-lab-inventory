(() => {
  const state = {
    chemicals: [],
    stockMode: "restock",
    activeStockChem: null,
    activeReport: null,
    reportFilter: "taken",
    debounceTimer: null,
    toastTimer: null,
  };

  const els = {
    filterName: document.getElementById("filterName"),
    filterMinQty: document.getElementById("filterMinQty"),
    filterMaxQty: document.getElementById("filterMaxQty"),
    filterDemand: document.getElementById("filterDemand"),
    filterStatus: document.getElementById("filterStatus"),
    filterSort: document.getElementById("filterSort"),
    resetFiltersBtn: document.getElementById("resetFiltersBtn"),
    toggleFiltersBtn: document.getElementById("toggleFiltersBtn"),
    advancedFilters: document.getElementById("advancedFilters"),
    activeFilterCount: document.getElementById("activeFilterCount"),
    filterError: document.getElementById("filterError"),

    metricTotal: document.getElementById("metricTotal"),
    metricAvailable: document.getElementById("metricAvailable"),
    metricLowStock: document.getElementById("metricLowStock"),
    metricHighDemand: document.getElementById("metricHighDemand"),
    metricCards: document.querySelectorAll(".metric-card"),

    resultCount: document.getElementById("resultCount"),
    chemicalsBody: document.getElementById("chemicalsBody"),

    addChemicalBtn: document.getElementById("addChemicalBtn"),
    downloadPdfBtn: document.getElementById("downloadPdfBtn"),
    pdfScopeSelect: document.getElementById("pdfScopeSelect"),
    openHistoryBtn: document.getElementById("openHistoryBtn"),
    downloadApkBtn: document.getElementById("downloadApkBtn"),

    chemicalModal: document.getElementById("chemicalModal"),
    chemicalModalTitle: document.getElementById("chemicalModalTitle"),
    chemicalForm: document.getElementById("chemicalForm"),
    chemId: document.getElementById("chemId"),
    chemName: document.getElementById("chemName"),
    chemQuantity: document.getElementById("chemQuantity"),
    chemUnit: document.getElementById("chemUnit"),
    chemFormula: document.getElementById("chemFormula"),
    chemCas: document.getElementById("chemCas"),
    chemCategory: document.getElementById("chemCategory"),
    chemMinQty: document.getElementById("chemMinQty"),
    chemLocation: document.getElementById("chemLocation"),
    chemNotes: document.getElementById("chemNotes"),
    chemicalFormError: document.getElementById("chemicalFormError"),

    stockModal: document.getElementById("stockModal"),
    stockForm: document.getElementById("stockForm"),
    stockChemId: document.getElementById("stockChemId"),
    stockChemName: document.getElementById("stockChemName"),
    stockCurrentDisplay: document.getElementById("stockCurrentDisplay"),
    stockDemandBadge: document.getElementById("stockDemandBadge"),
    stockAmountLabel: document.getElementById("stockAmountLabel"),
    stockAmount: document.getElementById("stockAmount"),
    stockUnitTag: document.getElementById("stockUnitTag"),
    stockPreview: document.getElementById("stockPreview"),
    consumeFields: document.getElementById("consumeFields"),
    stockTakenBy: document.getElementById("stockTakenBy"),
    stockPurpose: document.getElementById("stockPurpose"),
    stockNoteGroup: document.getElementById("stockNoteGroup"),
    stockNote: document.getElementById("stockNote"),
    stockFormError: document.getElementById("stockFormError"),
    modeTabs: document.querySelectorAll("[data-stock-mode]"),

    chemReportModal: document.getElementById("chemReportModal"),
    chemReportTitle: document.getElementById("chemReportTitle"),
    chemReportSubtitle: document.getElementById("chemReportSubtitle"),
    reportStatAvail: document.getElementById("reportStatAvail"),
    reportStatTimes: document.getElementById("reportStatTimes"),
    reportStatTaken: document.getElementById("reportStatTaken"),
    reportStatRestocked: document.getElementById("reportStatRestocked"),
    chemReportBody: document.getElementById("chemReportBody"),
    downloadChemPdfBtn: document.getElementById("downloadChemPdfBtn"),
    reportFilterTabs: document.querySelectorAll("[data-report-filter]"),

    historyDrawer: document.getElementById("historyDrawer"),
    historyList: document.getElementById("historyList"),
    toast: document.getElementById("toast"),
  };

  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text == null ? "" : String(text);
    return div.innerHTML;
  }

  function formatNumber(num) {
    const parsed = Number(num);
    if (!Number.isFinite(parsed)) return "0";
    return parsed.toLocaleString(undefined, { maximumFractionDigits: 4 });
  }

  function showToast(message) {
    els.toast.textContent = message;
    els.toast.hidden = false;
    clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(() => {
      els.toast.hidden = true;
    }, 3200);
  }

  function getFilterParams() {
    const params = new URLSearchParams();
    const name = els.filterName.value.trim();
    const minQty = els.filterMinQty.value.trim();
    const maxQty = els.filterMaxQty.value.trim();
    const demand = els.filterDemand.value;
    const status = els.filterStatus.value;
    const sort = els.filterSort.value;

    if (name) params.set("name", name);
    if (minQty !== "") params.set("min_qty", minQty);
    if (maxQty !== "") params.set("max_qty", maxQty);
    if (demand) params.set("demand", demand);
    if (status) params.set("status", status);
    if (sort) params.set("sort", sort);
    return params;
  }

  function syncMetricCardHighlight() {
    const curStatus = els.filterStatus.value;
    const curDemand = els.filterDemand.value;
    els.metricCards.forEach((card) => {
      const match =
        card.dataset.quickStatus === curStatus &&
        card.dataset.quickDemand === curDemand;
      card.classList.toggle("active", match);
    });
  }

  function demandBadgeClass(demand) {
    if (demand === "High") return "badge badge-demand-high";
    if (demand === "Low") return "badge badge-demand-low";
    return "badge badge-demand-medium";
  }

  function statusBadgeClass(status) {
    if (status === "Out of Stock") return "badge badge-status-out";
    if (status === "Low Stock") return "badge badge-status-low";
    return "badge badge-status-in";
  }

  async function apiFetch(url, options = {}) {
    if (window.AndroidLab) {
      const method = (options.method || "GET").toUpperCase();
      const body = options.body || "";
      const raw = window.AndroidLab.request(method, url, body);
      const parsed = JSON.parse(raw || "{}");
      if ((parsed.status || 500) >= 400) {
        throw new Error(parsed.error || `Request failed (${parsed.status})`);
      }
      return parsed.data || {};
    }

    const resp = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(data.error || `Request failed (${resp.status})`);
    }
    return data;
  }

  function updateActiveFilterBadge() {
    let count = 0;
    if (els.filterMinQty.value.trim() !== "") count += 1;
    if (els.filterMaxQty.value.trim() !== "") count += 1;
    if (els.filterDemand.value) count += 1;
    if (els.filterStatus.value) count += 1;
    if (els.filterSort.value && els.filterSort.value !== "name_asc") count += 1;
    if (els.activeFilterCount) {
      els.activeFilterCount.textContent = count;
      els.activeFilterCount.hidden = count === 0;
    }
  }

  async function loadChemicals() {
    els.filterError.hidden = true;
    syncMetricCardHighlight();
    updateActiveFilterBadge();

    const params = getFilterParams();
    try {
      const data = await apiFetch(`/api/chemicals?${params.toString()}`);
      state.chemicals = data.chemicals || [];
      renderSummary(data.summary || {});
      renderTable(state.chemicals);
    } catch (err) {
      els.filterError.textContent = err.message;
      els.filterError.hidden = false;
    }
  }

  function renderSummary(summary) {
    els.metricTotal.textContent = summary.total ?? 0;
    els.metricAvailable.textContent = summary.available ?? 0;
    els.metricLowStock.textContent = summary.low_stock ?? 0;
    els.metricHighDemand.textContent = summary.high_demand ?? 0;
  }

  function renderTable(chemicals) {
    els.resultCount.textContent = chemicals.length;
    if (!chemicals.length) {
      els.chemicalsBody.innerHTML = `
        <tr>
          <td colspan="6" class="empty-cell">
            No chemicals match the current filters. Try clearing filters or adding a new chemical.
          </td>
        </tr>`;
      return;
    }

    els.chemicalsBody.innerHTML = chemicals
      .map((chem) => {
        const metaParts = [];
        if (chem.formula) {
          metaParts.push(`<span class="formula-tag">${escapeHtml(chem.formula)}</span>`);
        }
        if (chem.cas_number) {
          metaParts.push(`<span>CAS ${escapeHtml(chem.cas_number)}</span>`);
        }
        if (chem.notes) {
          metaParts.push(`<span title="${escapeHtml(chem.notes)}">${escapeHtml(chem.notes.slice(0, 48))}${chem.notes.length > 48 ? "…" : ""}</span>`);
        }

        const minSub =
          Number(chem.min_quantity) > 0
            ? `<div class="qty-sub">Min alert: ${formatNumber(chem.min_quantity)} ${escapeHtml(chem.unit)}</div>`
            : "";

        return `
          <tr data-id="${chem.id}">
            <td class="cell-chem">
              <div class="chem-name">${escapeHtml(chem.name)}</div>
              ${metaParts.length ? `<div class="chem-meta">${metaParts.join("")}</div>` : ""}
            </td>
            <td class="cell-loc" data-label="Category & Location">
              <div>${escapeHtml(chem.category || "General")}</div>
              <div class="qty-sub">${escapeHtml(chem.location || "No location set")}</div>
            </td>
            <td class="cell-demand" data-label="Demand">
              <span class="${demandBadgeClass(chem.demand)}">${escapeHtml(chem.demand)}</span>
            </td>
            <td class="qty-cell cell-qty" data-label="Available Qty">
              <div class="qty-main">${formatNumber(chem.quantity)} ${escapeHtml(chem.unit)}</div>
              ${minSub}
            </td>
            <td class="cell-status" data-label="Status">
              <span class="${statusBadgeClass(chem.stock_status)}">${escapeHtml(chem.stock_status)}</span>
            </td>
            <td class="col-actions">
              <div class="row-actions">
                <button class="btn btn-xs btn-restock" type="button" data-action="restock" data-id="${chem.id}">+ Stock</button>
                <button class="btn btn-xs btn-consume" type="button" data-action="consume" data-id="${chem.id}">− Take</button>
                <button class="btn btn-xs btn-report" type="button" data-action="report" data-id="${chem.id}">Report</button>
                <button class="btn btn-xs btn-ghost" type="button" data-action="edit" data-id="${chem.id}">Edit</button>
                <button class="btn btn-xs btn-danger-ghost" type="button" data-action="delete" data-id="${chem.id}">Delete</button>
              </div>
            </td>
          </tr>`;
      })
      .join("");
  }

  function scheduleLoad() {
    clearTimeout(state.debounceTimer);
    state.debounceTimer = setTimeout(loadChemicals, 180);
  }

  function openModal(modalEl) {
    modalEl.hidden = false;
  }

  function closeModal(modalEl) {
    modalEl.hidden = true;
  }

  function openAddModal() {
    els.chemicalModalTitle.textContent = "Add New Chemical";
    els.chemicalForm.reset();
    els.chemId.value = "";
    els.chemUnit.value = "g";
    els.chemCategory.value = "General";
    const mediumRadio = els.chemicalForm.querySelector('input[name="chemDemand"][value="Medium"]');
    if (mediumRadio) mediumRadio.checked = true;
    els.chemicalFormError.hidden = true;
    openModal(els.chemicalModal);
    els.chemName.focus();
  }

  function openEditModal(chem) {
    els.chemicalModalTitle.textContent = "Edit Chemical";
    els.chemId.value = chem.id;
    els.chemName.value = chem.name || "";
    els.chemQuantity.value = chem.quantity;
    els.chemUnit.value = chem.unit || "g";
    els.chemFormula.value = chem.formula || "";
    els.chemCas.value = chem.cas_number || "";
    els.chemCategory.value = chem.category || "General";
    els.chemMinQty.value = chem.min_quantity > 0 ? chem.min_quantity : "";
    els.chemLocation.value = chem.location || "";
    els.chemNotes.value = chem.notes || "";

    const targetRadio = els.chemicalForm.querySelector(`input[name="chemDemand"][value="${chem.demand}"]`);
    if (targetRadio) targetRadio.checked = true;

    els.chemicalFormError.hidden = true;
    openModal(els.chemicalModal);
    els.chemName.focus();
  }

  async function handleSaveChemical(event) {
    event.preventDefault();
    els.chemicalFormError.hidden = true;

    const id = els.chemId.value.trim();
    const selectedDemand = els.chemicalForm.querySelector('input[name="chemDemand"]:checked');
    const payload = {
      name: els.chemName.value.trim(),
      quantity: els.chemQuantity.value,
      unit: els.chemUnit.value,
      demand: selectedDemand ? selectedDemand.value : "Medium",
      formula: els.chemFormula.value.trim(),
      cas_number: els.chemCas.value.trim(),
      category: els.chemCategory.value,
      min_quantity: els.chemMinQty.value === "" ? 0 : els.chemMinQty.value,
      location: els.chemLocation.value.trim(),
      notes: els.chemNotes.value.trim(),
    };

    try {
      if (id) {
        await apiFetch(`/api/chemicals/${id}`, {
          method: "PUT",
          body: JSON.stringify(payload),
        });
        showToast(`Updated "${payload.name}"`);
      } else {
        await apiFetch("/api/chemicals", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        showToast(`Added "${payload.name}" (${payload.demand} demand)`);
      }
      closeModal(els.chemicalModal);
      await loadChemicals();
    } catch (err) {
      els.chemicalFormError.textContent = err.message;
      els.chemicalFormError.hidden = false;
    }
  }

  function setStockMode(mode) {
    state.stockMode = mode;
    els.modeTabs.forEach((tab) => {
      tab.classList.toggle("active", tab.dataset.stockMode === mode);
    });

    const isConsume = mode === "consume";
    els.consumeFields.hidden = !isConsume;
    els.stockTakenBy.required = isConsume;
    els.stockPurpose.required = isConsume;
    els.stockNoteGroup.hidden = isConsume;

    if (mode === "restock") {
      els.stockAmountLabel.textContent = "Arrived Quantity to Add";
      els.stockNote.placeholder = "e.g. New shipment Batch #204";
    } else if (isConsume) {
      els.stockAmountLabel.textContent = "Quantity Taken";
    } else {
      els.stockAmountLabel.textContent = "New Exact Quantity";
      els.stockNote.placeholder = "e.g. Physical lab count verification";
    }
    updateStockPreview();
  }

  function updateStockPreview() {
    const chem = state.activeStockChem;
    if (!chem) return;
    const current = Number(chem.quantity);
    const val = Number(els.stockAmount.value);

    if (els.stockAmount.value === "" || !Number.isFinite(val) || val < 0) {
      els.stockPreview.textContent = `Current: ${formatNumber(current)} ${chem.unit} → New Balance: —`;
      return;
    }

    let nextQty = current;
    if (state.stockMode === "restock") nextQty = current + val;
    else if (state.stockMode === "consume") nextQty = current - val;
    else nextQty = val;

    if (nextQty < 0) {
      els.stockPreview.textContent = `Insufficient stock (Current: ${formatNumber(current)} ${chem.unit})`;
    } else {
      els.stockPreview.textContent = `Current: ${formatNumber(current)} ${chem.unit} → New Balance: ${formatNumber(nextQty)} ${chem.unit}`;
    }
  }

  function openStockModal(chem, mode = "restock") {
    state.activeStockChem = chem;
    els.stockChemId.value = chem.id;
    els.stockChemName.textContent = chem.name;
    els.stockCurrentDisplay.textContent = `Available: ${formatNumber(chem.quantity)} ${chem.unit}`;
    els.stockDemandBadge.className = demandBadgeClass(chem.demand);
    els.stockDemandBadge.textContent = chem.demand;
    els.stockUnitTag.textContent = chem.unit;
    els.stockAmount.value = "";
    els.stockTakenBy.value = "";
    els.stockPurpose.value = "";
    els.stockNote.value = "";
    els.stockFormError.hidden = true;
    setStockMode(mode);
    openModal(els.stockModal);
    els.stockAmount.focus();
  }

  async function handleSaveStock(event) {
    event.preventDefault();
    els.stockFormError.hidden = true;
    const chem = state.activeStockChem;
    if (!chem) return;

    try {
      const payload = {
        action: state.stockMode,
        amount: els.stockAmount.value,
      };
      if (state.stockMode === "consume") {
        payload.taken_by = els.stockTakenBy.value.trim();
        payload.purpose = els.stockPurpose.value.trim();
      } else {
        payload.note = els.stockNote.value.trim();
      }

      const data = await apiFetch(`/api/chemicals/${chem.id}/stock`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      const updated = data.chemical;
      closeModal(els.stockModal);
      showToast(`${updated.name}: now ${formatNumber(updated.quantity)} ${updated.unit}`);
      await loadChemicals();
    } catch (err) {
      els.stockFormError.textContent = err.message;
      els.stockFormError.hidden = false;
    }
  }

  async function handleDeleteChemical(chem) {
    if (!window.confirm(`Delete "${chem.name}" from the lab inventory?`)) {
      return;
    }
    try {
      await apiFetch(`/api/chemicals/${chem.id}`, { method: "DELETE" });
      showToast(`Deleted "${chem.name}"`);
      await loadChemicals();
    } catch (err) {
      showToast(err.message);
    }
  }

  async function openHistoryDrawer() {
    openModal(els.historyDrawer);
    els.historyList.innerHTML = `<p class="empty-cell">Loading stock history...</p>`;
    try {
      const data = await apiFetch("/api/history");
      const items = data.history || [];
      if (!items.length) {
        els.historyList.innerHTML = `<p class="empty-cell">No stock movements recorded yet.</p>`;
        return;
      }
      els.historyList.innerHTML = items
        .map((entry) => {
          const deltaNum = Number(entry.delta);
          const sign = deltaNum > 0 ? "+" : "";
          const cls = deltaNum >= 0 ? "delta-pos" : "delta-neg";
          const when = entry.created_at ? entry.created_at.replace("T", " ").replace("Z", " UTC") : "";
          const takenInfo =
            entry.taken_by || entry.purpose
              ? `<div class="history-sub"><strong>Taken by:</strong> ${escapeHtml(entry.taken_by || "—")} • <strong>Purpose:</strong> ${escapeHtml(entry.purpose || "—")}</div>`
              : "";
          const noteLine =
            entry.taken_by || entry.purpose
              ? `<div class="history-sub">${escapeHtml(when)}</div>`
              : `<div class="history-sub">${escapeHtml(entry.note || "")} • ${escapeHtml(when)}</div>`;
          return `
            <div class="history-item">
              <div class="history-top">
                <strong>${escapeHtml(entry.chemical_name)}</strong>
                <span class="history-delta ${cls}">${sign}${formatNumber(deltaNum)} ${escapeHtml(entry.unit)}</span>
              </div>
              <div class="history-sub">
                ${escapeHtml(entry.action.toUpperCase())} • Balance: ${formatNumber(entry.quantity_after)} ${escapeHtml(entry.unit)}
              </div>
              ${takenInfo}
              ${noteLine}
            </div>`;
        })
        .join("");
    } catch (err) {
      els.historyList.innerHTML = `<p class="inline-error">${escapeHtml(err.message)}</p>`;
    }
  }

  function renderChemReportTable() {
    const report = state.activeReport;
    if (!report) return;
    const allItems = report.history || [];
    const rows =
      state.reportFilter === "taken"
        ? allItems.filter((item) => item.action === "consume")
        : allItems;

    if (!rows.length) {
      const msg =
        state.reportFilter === "taken"
          ? "Nobody has taken this chemical yet."
          : "No stock movements recorded for this chemical.";
      els.chemReportBody.innerHTML = `<tr><td colspan="5" class="empty-cell">${msg}</td></tr>`;
      return;
    }

    els.chemReportBody.innerHTML = rows
      .map((entry) => {
        const deltaNum = Number(entry.delta);
        const sign = deltaNum > 0 ? "+" : "";
        const cls = deltaNum >= 0 ? "delta-pos" : "delta-neg";
        const when = entry.created_at ? entry.created_at.replace("T", " ").replace("Z", " UTC") : "—";
        const whoOrAction =
          entry.action === "consume"
            ? `<strong>${escapeHtml(entry.taken_by || "Unknown")}</strong>`
            : `<span class="badge badge-status-in">${escapeHtml(entry.action.toUpperCase())}</span>`;
        const details =
          entry.action === "consume"
            ? escapeHtml(entry.purpose || entry.note || "—")
            : escapeHtml(entry.note || "—");

        return `
          <tr>
            <td class="qty-sub" data-label="Date">${escapeHtml(when)}</td>
            <td data-label="${entry.action === "consume" ? "Taken By" : "Action"}">${whoOrAction}</td>
            <td class="qty-cell" data-label="Quantity"><span class="history-delta ${cls}">${sign}${formatNumber(deltaNum)} ${escapeHtml(entry.unit)}</span></td>
            <td data-label="Purpose">${details}</td>
            <td class="qty-cell" data-label="Balance">${formatNumber(entry.quantity_after)} ${escapeHtml(entry.unit)}</td>
          </tr>`;
      })
      .join("");
  }

  function setReportFilter(filter) {
    state.reportFilter = filter;
    els.reportFilterTabs.forEach((tab) => {
      tab.classList.toggle("active", tab.dataset.reportFilter === filter);
    });
    renderChemReportTable();
  }

  async function openChemReportModal(chem) {
    state.activeReport = null;
    els.chemReportTitle.textContent = `${chem.name} — Usage Report`;
    els.chemReportSubtitle.textContent = [
      chem.formula ? `Formula: ${chem.formula}` : "",
      chem.location ? `Location: ${chem.location}` : "",
      `Demand: ${chem.demand}`,
    ]
      .filter(Boolean)
      .join(" • ");
    els.reportStatAvail.textContent = `${formatNumber(chem.quantity)} ${chem.unit}`;
    els.reportStatTimes.textContent = "—";
    els.reportStatTaken.textContent = "—";
    els.reportStatRestocked.textContent = "—";
    els.chemReportBody.innerHTML = `<tr><td colspan="5" class="empty-cell">Loading usage details...</td></tr>`;
    setReportFilter("taken");
    openModal(els.chemReportModal);

    try {
      const data = await apiFetch(`/api/chemicals/${chem.id}/report`);
      state.activeReport = data;
      const summary = data.usage_summary || {};
      const c = data.chemical || chem;
      els.reportStatAvail.textContent = `${formatNumber(c.quantity)} ${c.unit}`;
      els.reportStatTimes.textContent = summary.times_taken ?? 0;
      els.reportStatTaken.textContent = `${formatNumber(summary.total_taken ?? 0)} ${c.unit}`;
      els.reportStatRestocked.textContent = `${formatNumber(summary.total_restocked ?? 0)} ${c.unit}`;
      renderChemReportTable();
    } catch (err) {
      els.chemReportBody.innerHTML = `<tr><td colspan="5" class="inline-error">${escapeHtml(err.message)}</td></tr>`;
    }
  }

  function handleDownloadChemPdf() {
    const report = state.activeReport;
    if (!report || !report.chemical) return;
    if (window.AndroidLab) {
      window.AndroidLab.exportChemicalPdf(
        Number(report.chemical.id),
        state.reportFilter === "taken"
      );
      return;
    }
    const onlyTaken = state.reportFilter === "taken" ? "1" : "0";
    window.location.href = `/api/chemicals/${report.chemical.id}/report/pdf?only_taken=${onlyTaken}`;
  }

  function handleDownloadPdf() {
    const scope = els.pdfScopeSelect.value;
    if (window.AndroidLab) {
      const qs = scope === "filtered" ? getFilterParams().toString() : "";
      window.AndroidLab.exportInventoryPdf(scope, qs);
      return;
    }
    const params = scope === "filtered" ? getFilterParams() : new URLSearchParams();
    params.set("scope", scope);
    window.location.href = `/api/report/pdf?${params.toString()}`;
  }

  // Event wiring
  els.filterName.addEventListener("input", scheduleLoad);
  els.filterMinQty.addEventListener("input", scheduleLoad);
  els.filterMaxQty.addEventListener("input", scheduleLoad);
  els.filterDemand.addEventListener("change", loadChemicals);
  els.filterStatus.addEventListener("change", loadChemicals);
  els.filterSort.addEventListener("change", loadChemicals);

  els.resetFiltersBtn.addEventListener("click", () => {
    els.filterName.value = "";
    els.filterMinQty.value = "";
    els.filterMaxQty.value = "";
    els.filterDemand.value = "";
    els.filterStatus.value = "";
    els.filterSort.value = "name_asc";
    window.__closeTopOverlay = () => {
    const overlays = [els.chemReportModal, els.stockModal, els.chemicalModal, els.historyDrawer];
    for (const overlay of overlays) {
      if (overlay && !overlay.hidden) {
        closeModal(overlay);
        return true;
      }
    }
    return false;
  };

  if (window.AndroidLab && els.downloadApkBtn) {
    els.downloadApkBtn.hidden = true;
  }

  loadChemicals();
  });

  if (els.toggleFiltersBtn && els.advancedFilters) {
    els.toggleFiltersBtn.addEventListener("click", () => {
      const open = els.advancedFilters.classList.toggle("is-open");
      els.toggleFiltersBtn.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  els.metricCards.forEach((card) => {
    card.addEventListener("click", () => {
      els.filterStatus.value = card.dataset.quickStatus || "";
      els.filterDemand.value = card.dataset.quickDemand || "";
      window.__closeTopOverlay = () => {
    const overlays = [els.chemReportModal, els.stockModal, els.chemicalModal, els.historyDrawer];
    for (const overlay of overlays) {
      if (overlay && !overlay.hidden) {
        closeModal(overlay);
        return true;
      }
    }
    return false;
  };

  if (window.AndroidLab && els.downloadApkBtn) {
    els.downloadApkBtn.hidden = true;
  }

  loadChemicals();
    });
  });

  els.addChemicalBtn.addEventListener("click", openAddModal);
  els.downloadPdfBtn.addEventListener("click", handleDownloadPdf);
  els.downloadChemPdfBtn.addEventListener("click", handleDownloadChemPdf);
  els.openHistoryBtn.addEventListener("click", openHistoryDrawer);

  els.reportFilterTabs.forEach((tab) => {
    tab.addEventListener("click", () => setReportFilter(tab.dataset.reportFilter));
  });

  els.chemicalForm.addEventListener("submit", handleSaveChemical);
  els.stockForm.addEventListener("submit", handleSaveStock);
  els.stockAmount.addEventListener("input", updateStockPreview);

  els.modeTabs.forEach((tab) => {
    tab.addEventListener("click", () => setStockMode(tab.dataset.stockMode));
  });

  els.chemicalsBody.addEventListener("click", (event) => {
    const btn = event.target.closest("button[data-action]");
    if (!btn) return;
    const id = Number(btn.dataset.id);
    const chem = state.chemicals.find((c) => c.id === id);
    if (!chem) return;

    const action = btn.dataset.action;
    if (action === "restock") openStockModal(chem, "restock");
    else if (action === "consume") openStockModal(chem, "consume");
    else if (action === "report") openChemReportModal(chem);
    else if (action === "edit") openEditModal(chem);
    else if (action === "delete") handleDeleteChemical(chem);
  });

  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = document.getElementById(btn.dataset.closeModal);
      if (target) closeModal(target);
    });
  });

  [els.chemicalModal, els.stockModal, els.chemReportModal, els.historyDrawer].forEach((backdrop) => {
    backdrop.addEventListener("click", (event) => {
      if (event.target === backdrop) closeModal(backdrop);
    });
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeModal(els.chemicalModal);
      closeModal(els.stockModal);
      closeModal(els.chemReportModal);
      closeModal(els.historyDrawer);
    }
  });

  window.__closeTopOverlay = () => {
    const overlays = [els.chemReportModal, els.stockModal, els.chemicalModal, els.historyDrawer];
    for (const overlay of overlays) {
      if (overlay && !overlay.hidden) {
        closeModal(overlay);
        return true;
      }
    }
    return false;
  };

  if (window.AndroidLab && els.downloadApkBtn) {
    els.downloadApkBtn.hidden = true;
  }

  loadChemicals();
})();
