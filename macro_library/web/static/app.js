/**
 * Simple, human-friendly frontend for Macro Library.
 * - Browse/filter all 124 series by text search, domain, or category
 * - Select up to 3 temporal series
 * - Choose date range & rolling window
 * - Plot selected series, 2 series juxtaposed, and their difference (A - B)
 */

const COLORS = ["#1d4ed8", "#d97706", "#059669"];
const DIFF_COLOR = "#7c3aed";

let catalog = [];
let selectedIds = ["SELIC_OVER", "CDI", "USD_BRL"];
let latestPayload = null;

const searchInput = document.getElementById("search-input");
const domainSelect = document.getElementById("domain-select");
const categorySelect = document.getElementById("category-select");
const seriesListEl = document.getElementById("series-list");
const selectedTagsEl = document.getElementById("selected-tags");
const selectedCounterEl = document.getElementById("selected-counter");
const limitMsgEl = document.getElementById("limit-msg");
const clearBtn = document.getElementById("clear-btn");

const startDateInput = document.getElementById("start-date");
const endDateInput = document.getElementById("end-date");
const rollingWindowSelect = document.getElementById("rolling-window");
const pairASelect = document.getElementById("pair-a");
const pairBSelect = document.getElementById("pair-b");
const updateBtn = document.getElementById("update-btn");
const statusMsgEl = document.getElementById("status-msg");
const showRollingToggle = document.getElementById("show-rolling-toggle");

async function init() {
  try {
    statusMsgEl.textContent = "Loading indicator catalog...";
    const res = await fetch("/api/catalog");
    const data = await res.json();
    catalog = data.indicators || [];
    document.getElementById("catalog-count").textContent = `${catalog.length} series available`;

    // Populate category dropdown
    if (data.categories) {
      data.categories.forEach((cat) => {
        const opt = document.createElement("option");
        opt.value = cat;
        opt.textContent = cat;
        categorySelect.appendChild(opt);
      });
    }

    renderSelectionUI();
    renderCatalogList();
    await fetchAndPlot();
  } catch (err) {
    statusMsgEl.textContent = "Error loading catalog: " + err.message;
  }
}

function getFilteredCatalog() {
  const q = (searchInput.value || "").trim().toLowerCase();
  const dom = domainSelect.value;
  const cat = categorySelect.value;

  return catalog.filter((item) => {
    if (dom !== "all" && item.domain !== dom) return false;
    if (cat !== "all" && item.category !== cat) return false;
    if (q) {
      const hay = `${item.id} ${item.name} ${item.code} ${item.category} ${item.source_entity}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

function renderCatalogList() {
  const items = getFilteredCatalog();
  seriesListEl.innerHTML = "";

  if (items.length === 0) {
    seriesListEl.innerHTML = `<div style="padding:12px;color:#64748b;font-size:12px;">No matching series found.</div>`;
    return;
  }

  items.forEach((item) => {
    const isChecked = selectedIds.includes(item.id);
    const row = document.createElement("label");
    row.className = "series-item";

    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = isChecked;
    cb.disabled = !isChecked && selectedIds.length >= 3;

    cb.addEventListener("change", () => {
      toggleSeries(item.id);
    });

    const info = document.createElement("div");
    info.className = "series-item-info";
    info.innerHTML = `
      <div class="series-item-title">${item.name} <span style="color:#64748b;font-weight:400;">(${item.id})</span></div>
      <div class="series-item-sub">${item.category} &bull; ${item.source_entity} [${item.code}] &bull; ${item.primary_metric}</div>
    `;

    row.appendChild(cb);
    row.appendChild(info);
    seriesListEl.appendChild(row);
  });
}

function toggleSeries(id) {
  const idx = selectedIds.indexOf(id);
  if (idx >= 0) {
    selectedIds.splice(idx, 1);
  } else {
    if (selectedIds.length >= 3) {
      limitMsgEl.hidden = false;
      return;
    }
    selectedIds.push(id);
  }
  limitMsgEl.hidden = selectedIds.length < 3;
  renderSelectionUI();
  renderCatalogList();
}

function renderSelectionUI() {
  selectedCounterEl.textContent = selectedIds.length;
  selectedTagsEl.innerHTML = "";

  selectedIds.forEach((id, i) => {
    const tag = document.createElement("span");
    tag.className = "tag";
    tag.style.borderLeft = `4px solid ${COLORS[i % COLORS.length]}`;
    tag.innerHTML = `<span>${id}</span>`;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = "×";
    btn.title = "Remove " + id;
    btn.addEventListener("click", () => toggleSeries(id));
    tag.appendChild(btn);
    selectedTagsEl.appendChild(tag);
  });

  // Update Pair A and Pair B selectors
  const prevA = pairASelect.value;
  const prevB = pairBSelect.value;
  pairASelect.innerHTML = "";
  pairBSelect.innerHTML = "";

  selectedIds.forEach((id) => {
    const meta = catalog.find((c) => c.id === id);
    const label = meta ? `${id} — ${meta.name}` : id;

    const optA = document.createElement("option");
    optA.value = id;
    optA.textContent = label;
    pairASelect.appendChild(optA);

    const optB = document.createElement("option");
    optB.value = id;
    optB.textContent = label;
    pairBSelect.appendChild(optB);
  });

  if (selectedIds.includes(prevA)) {
    pairASelect.value = prevA;
  } else if (selectedIds.length > 0) {
    pairASelect.value = selectedIds[0];
  }

  if (selectedIds.includes(prevB) && prevB !== pairASelect.value) {
    pairBSelect.value = prevB;
  } else if (selectedIds.length > 1) {
    pairBSelect.value = selectedIds.find((x) => x !== pairASelect.value) || selectedIds[0];
  }
}

async function fetchAndPlot() {
  if (selectedIds.length === 0) {
    statusMsgEl.textContent = "Select at least 1 series to plot.";
    return;
  }

  const params = new URLSearchParams({
    indicators: selectedIds.join(","),
    start: startDateInput.value,
    end: endDateInput.value,
    window: rollingWindowSelect.value,
    diff_a: pairASelect.value || "",
    diff_b: pairBSelect.value || "",
  });

  statusMsgEl.textContent = "Fetching series and computing rolling indicators...";
  updateBtn.disabled = true;

  try {
    const res = await fetch(`/api/series?${params.toString()}`);
    const data = await res.json();
    if (!res.ok) {
      statusMsgEl.textContent = data.error || "Request failed";
      updateBtn.disabled = false;
      return;
    }
    latestPayload = data;
    renderStatsTable(data);
    renderAllCharts(data);
    statusMsgEl.textContent = `Loaded ${data.dates.length} daily observations.`;
  } catch (err) {
    statusMsgEl.textContent = "Error: " + err.message;
  } finally {
    updateBtn.disabled = false;
  }
}

function renderStatsTable(data) {
  const tbody = document.getElementById("stats-tbody");
  tbody.innerHTML = "";
  const stats = data.stats || {};
  const keys = Object.keys(stats);

  if (keys.length === 0) {
    tbody.innerHTML = `<tr><td colspan="9" class="empty-cell">No observations found for the selected date range.</td></tr>`;
    return;
  }

  keys.forEach((k, idx) => {
    const st = stats[k];
    const tr = document.createElement("tr");
    const sign = st.change > 0 ? "+" : "";
    tr.innerHTML = `
      <td><span style="display:inline-block;width:10px;height:10px;background:${COLORS[idx % COLORS.length]};margin-right:6px;border-radius:2px;"></span><strong>${st.id}</strong> — ${st.name}</td>
      <td>${st.category}</td>
      <td>${st.unit}</td>
      <td>${st.first}</td>
      <td><strong>${st.latest}</strong></td>
      <td style="color:${st.change >= 0 ? '#15803d' : '#b91c1c'};">${sign}${st.change}</td>
      <td>${st.min}</td>
      <td>${st.max}</td>
      <td>${st.mean}</td>
    `;
    tbody.appendChild(tr);
  });

  if (data.comparison && data.comparison.stats && data.comparison.stats.latest !== null) {
    const cst = data.comparison.stats;
    const tr = document.createElement("tr");
    tr.style.background = "#faf5ff";
    tr.innerHTML = `
      <td><span style="display:inline-block;width:10px;height:10px;background:${DIFF_COLOR};margin-right:6px;border-radius:2px;"></span><strong>Difference (${data.comparison.series_a} &minus; ${data.comparison.series_b})</strong></td>
      <td>Spread (A &minus; B)</td>
      <td>Diff</td>
      <td>—</td>
      <td><strong>${cst.latest}</strong></td>
      <td>—</td>
      <td>${cst.min}</td>
      <td>${cst.max}</td>
      <td>${cst.mean}</td>
    `;
    tbody.appendChild(tr);
  }
}

function renderAllCharts(data) {
  const dates = data.dates || [];
  const showRolling = showRollingToggle.checked;
  const win = data.rolling_window || 21;

  // 1. Selected Series Chart (up to 3)
  const linesSelected = [];
  selectedIds.forEach((id, i) => {
    if (data.series && data.series[id]) {
      const color = COLORS[i % COLORS.length];
      linesSelected.push({
        label: `${id} (Raw)`,
        values: data.series[id],
        color: color,
        dashed: false,
        lineWidth: 2,
      });
      if (showRolling && data.rolling_mean && data.rolling_mean[id]) {
        linesSelected.push({
          label: `${id} (${win}d Rolling Avg)`,
          values: data.rolling_mean[id],
          color: color,
          dashed: true,
          lineWidth: 1.5,
        });
      }
    }
  });

  drawLineChart("chart-selected", "legend-selected", dates, linesSelected);

  // 2. Juxtaposed Chart (Series A & Series B)
  const comp = data.comparison;
  if (comp && data.series[comp.series_a] && data.series[comp.series_b]) {
    document.getElementById("juxtaposed-subtitle").textContent =
      `${comp.name_a} (${comp.series_a}) juxtaposed with ${comp.name_b} (${comp.series_b})`;

    const idxA = Math.max(0, selectedIds.indexOf(comp.series_a));
    const idxB = Math.max(1, selectedIds.indexOf(comp.series_b));

    const linesJux = [
      {
        label: `Series A: ${comp.series_a}`,
        values: data.series[comp.series_a],
        color: COLORS[idxA % COLORS.length],
        dashed: false,
        lineWidth: 2.2,
      },
      {
        label: `Series B: ${comp.series_b}`,
        values: data.series[comp.series_b],
        color: COLORS[idxB % COLORS.length],
        dashed: false,
        lineWidth: 2.2,
      },
    ];
    drawLineChart("chart-juxtaposed", "legend-juxtaposed", dates, linesJux);

    // 3. Difference Chart (Series A minus Series B)
    document.getElementById("diff-subtitle").textContent =
      `${comp.series_a} minus ${comp.series_b} (Latest spread: ${comp.stats.latest})`;

    const linesDiff = [
      {
        label: `Difference (${comp.series_a} − ${comp.series_b})`,
        values: comp.difference,
        color: DIFF_COLOR,
        dashed: false,
        lineWidth: 2,
      },
    ];
    if (showRolling && comp.difference_rolling) {
      linesDiff.push({
        label: `Difference ${win}d Rolling Avg`,
        values: comp.difference_rolling,
        color: "#1e293b",
        dashed: true,
        lineWidth: 1.5,
      });
    }
    drawLineChart("chart-difference", "legend-difference", dates, linesDiff, true);
  } else {
    document.getElementById("juxtaposed-subtitle").textContent = "Select at least 2 series to juxtapose";
    document.getElementById("diff-subtitle").textContent = "Select at least 2 series to compute difference";
    drawLineChart("chart-juxtaposed", "legend-juxtaposed", [], []);
    drawLineChart("chart-difference", "legend-difference", [], []);
  }
}

/**
 * Lightweight HTML5 Canvas multi-line chart renderer (zero external JS dependencies).
 */
function drawLineChart(canvasId, legendId, dates, seriesList, drawZeroLine = false) {
  const canvas = document.getElementById(canvasId);
  const legendEl = document.getElementById(legendId);
  const ctx = canvas.getContext("2d");

  const W = canvas.width;
  const H = canvas.height;
  ctx.clearRect(0, 0, W, H);
  legendEl.innerHTML = "";

  if (!dates || dates.length === 0 || !seriesList || seriesList.length === 0) {
    ctx.fillStyle = "#94a3b8";
    ctx.font = "13px sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("No series data to display.", W / 2, H / 2);
    return;
  }

  // Gather global min and max across all lines
  let minVal = Infinity;
  let maxVal = -Infinity;
  seriesList.forEach((s) => {
    (s.values || []).forEach((v) => {
      if (v !== null && v !== undefined && !Number.isNaN(v)) {
        if (v < minVal) minVal = v;
        if (v > maxVal) maxVal = v;
      }
    });
  });

  if (!Number.isFinite(minVal) || !Number.isFinite(maxVal)) {
    ctx.fillStyle = "#94a3b8";
    ctx.font = "13px sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("No valid numeric observations in range.", W / 2, H / 2);
    return;
  }

  if (drawZeroLine) {
    minVal = Math.min(minVal, 0);
    maxVal = Math.max(maxVal, 0);
  }

  if (Math.abs(maxVal - minVal) < 1e-9) {
    minVal -= 1;
    maxVal += 1;
  } else {
    const pad = (maxVal - minVal) * 0.08;
    minVal -= pad;
    maxVal += pad;
  }

  const padL = 62;
  const padR = 20;
  const padT = 18;
  const padB = 30;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;

  const xForIdx = (i) => padL + (dates.length <= 1 ? plotW / 2 : (i / (dates.length - 1)) * plotW);
  const yForVal = (v) => padT + plotH - ((v - minVal) / (maxVal - minVal)) * plotH;

  // Horizontal grid lines & Y labels
  ctx.strokeStyle = "#e2e8f0";
  ctx.fillStyle = "#64748b";
  ctx.font = "11px sans-serif";
  ctx.textAlign = "right";
  ctx.lineWidth = 1;

  const yTicks = 5;
  for (let t = 0; t <= yTicks; t++) {
    const val = minVal + (t / yTicks) * (maxVal - minVal);
    const y = yForVal(val);
    ctx.beginPath();
    ctx.moveTo(padL, y);
    ctx.lineTo(W - padR, y);
    ctx.stroke();
    ctx.fillText(val.toFixed(2), padL - 6, y + 4);
  }

  // Optional zero reference line
  if (drawZeroLine && minVal <= 0 && maxVal >= 0) {
    const y0 = yForVal(0);
    ctx.save();
    ctx.strokeStyle = "#94a3b8";
    ctx.lineWidth = 1.2;
    ctx.setLineDash([4, 4]);
    ctx.beginPath();
    ctx.moveTo(padL, y0);
    ctx.lineTo(W - padR, y0);
    ctx.stroke();
    ctx.restore();
  }

  // X-axis date labels
  ctx.textAlign = "center";
  const xTicks = Math.min(6, dates.length);
  for (let t = 0; t < xTicks; t++) {
    const idx = xTicks === 1 ? 0 : Math.round((t / (xTicks - 1)) * (dates.length - 1));
    const x = xForIdx(idx);
    ctx.fillText(dates[idx], x, H - 8);
  }

  // Plot each series
  seriesList.forEach((s) => {
    ctx.save();
    ctx.strokeStyle = s.color;
    ctx.lineWidth = s.lineWidth || 2;
    if (s.dashed) {
      ctx.setLineDash([5, 4]);
    }
    ctx.beginPath();
    let started = false;
    (s.values || []).forEach((v, idx) => {
      if (v === null || v === undefined || Number.isNaN(v)) {
        started = false;
        return;
      }
      const x = xForIdx(idx);
      const y = yForVal(v);
      if (!started) {
        ctx.moveTo(x, y);
        started = true;
      } else {
        ctx.lineTo(x, y);
      }
    });
    ctx.stroke();
    ctx.restore();

    // Add legend item
    const item = document.createElement("div");
    item.className = "legend-item";
    item.innerHTML = `<span class="legend-swatch" style="background:${s.color};${s.dashed ? 'opacity:0.65;' : ''}"></span><span>${s.label}</span>`;
    legendEl.appendChild(item);
  });
}

// Event Listeners
searchInput.addEventListener("input", renderCatalogList);
domainSelect.addEventListener("change", renderCatalogList);
categorySelect.addEventListener("change", renderCatalogList);
clearBtn.addEventListener("click", () => {
  selectedIds = [];
  renderSelectionUI();
  renderCatalogList();
});

pairASelect.addEventListener("change", fetchAndPlot);
pairBSelect.addEventListener("change", fetchAndPlot);
updateBtn.addEventListener("click", fetchAndPlot);
showRollingToggle.addEventListener("change", () => {
  if (latestPayload) renderAllCharts(latestPayload);
});

window.addEventListener("DOMContentLoaded", init);
