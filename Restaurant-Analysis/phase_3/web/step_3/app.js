// ============================================================
// Small helpers
// ============================================================

const $ = id => document.getElementById(id);

// Text that came from a file (like a table name) is made safe before it goes into the page.
function safe(text) {
  return String(text).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// 42 -> "42s", 312 -> "5m 12s", 4320 -> "1h 12m"
function duration(seconds) {
  seconds = Math.floor(seconds);
  if (seconds < 60) return seconds + "s";
  if (seconds < 3600) return Math.floor(seconds / 60) + "m " + (seconds % 60) + "s";
  return Math.floor(seconds / 3600) + "h " + Math.floor((seconds % 3600) / 60) + "m";
}

// "Table 3" -> "03"
function tableNumber(name) {
  const digits = name.replace(/\D/g, "");
  return digits ? digits.padStart(2, "0") : name.slice(0, 2).toUpperCase();
}


// ============================================================
// 1. The camera card (the same as steps 1 and 2)
// ============================================================

function setLive(isLive, text) {
  $("live-pill").className = "live-pill" + (isLive ? "" : " offline");
  $("live-text").textContent = text;
}

// If the server stops, the picture fails. Keep trying to reconnect.
$("stream").addEventListener("error", () => {
  setTimeout(() => { $("stream").src = "/video?retry=" + Date.now(); }, 2000);
});

setInterval(() => { $("clock").textContent = new Date().toLocaleTimeString([], { hour12: false }); }, 1000);

$("fullscreen").addEventListener("click", () => {
  if (document.fullscreenElement) document.exitFullscreen();
  else $("viewport").requestFullscreen();
});


// ============================================================
// 2. ask the server for the numbers once a second
// ============================================================

let stats = null;  // the newest answer from the server

async function refresh() {
  try {
    stats = await (await fetch("/stats")).json();
  } catch {
    setLive(false, "Offline");  // the server did not answer
    return;
  }
  if (!stats.ready) { setLive(true, "Starting"); return; }

  setLive(true, "Live " + stats.processing_fps + "fps");
  $("uptime").textContent = "Running: " + duration(stats.uptime);
  $("camera-source").textContent = "• " + stats.video;
  $("footer-left").textContent = "TablePulse Live Floor • " + stats.video;
  $("address").textContent = stats.address;

  drawSummary();
  drawFloorPlan();
}


// ============================================================
// 3. the four summary cards
// ============================================================

function drawSummary() {
  const seated = Object.entries(stats.tables).filter(([, table]) => table.occupied);
  const free = stats.total_tables - stats.occupied_tables;
  const usage = stats.seats ? 100 * stats.guests / stats.seats : 0;

  $("kpi-occupied").textContent = stats.occupied_tables;
  $("kpi-occupied-unit").textContent = "of " + stats.total_tables + " tables";
  $("kpi-occupied-sub").textContent = free + " available for walk-ins";

  $("kpi-guests").textContent = stats.guests;
  $("kpi-guests-unit").textContent = "/ " + stats.seats + " covers";
  $("kpi-guests-sub").textContent = (Math.round(usage * 10) / 10) + "% dining capacity";

  $("kpi-usage").textContent = Math.round(usage) + "%";
  $("kpi-usage-sub").textContent = (stats.seats - stats.guests) + " seats free";

  // Average time the current guests have been seated, and which table has been there longest.
  if (seated.length) {
    const average = seated.reduce((sum, [, table]) => sum + table.seconds, 0) / seated.length;
    const [longestName, longest] = seated.reduce((a, b) => (b[1].seconds > a[1].seconds ? b : a));
    const inMinutes = average >= 60;
    $("kpi-time").textContent = inMinutes ? Math.floor(average / 60) + ":" + String(Math.floor(average % 60)).padStart(2, "0") : Math.floor(average);
    $("kpi-time-unit").textContent = inMinutes ? "min" : "sec";
    $("kpi-time-sub").textContent = "Longest: " + longestName + " • " + duration(longest.seconds);
  } else {
    $("kpi-time").textContent = "–";
    $("kpi-time-unit").textContent = "";
    $("kpi-time-sub").textContent = "No guests seated";
  }
}


// ============================================================
// 4. the floor plan, our own top view of the tables
// ============================================================
// Each table is a plain HTML box (round or square) with its seats around it.
// The tables are laid out in an even grid, in table order, not where they stand in the room.

function drawFloorPlan() {
  const tables = Object.entries(stats.tables);
  $("tables-total").textContent = "(" + stats.total_tables + " tables)";

  // How many tables per row? Try every possibility and keep the one that gives the biggest cells.
  // A wide plan ends up with more tables per row, a tall narrow plan with fewer.
  const width = $("plan").clientWidth - 24, height = $("plan").clientHeight - 24;  // minus the padding
  let columns = 1, cell = 0;
  for (let perRow = 1; perRow <= tables.length; perRow++) {
    const rows = Math.ceil(tables.length / perRow);
    const size = Math.min(width / perRow, height / rows);
    if (size > cell) { columns = perRow; cell = size; }
  }
  $("plan").style.setProperty("--columns", columns);
  $("plan").style.setProperty("--cell", cell + "px");  // style.css sizes the tables from this

  $("plan").innerHTML = tables.map(([name, table]) => {
    // The seats sit in a ring around the table: seat 0 at the top, the rest clockwise.
    // Python works out which seats the guests are really on (utils/seats.py) and sends their numbers.
    let seats = "";
    for (let i = 0; i < stats.seats_per_table; i++) {
      const angle = 360 * i / stats.seats_per_table - 90;
      seats += `<i class="seat ${table.seats_taken.includes(i) ? "taken" : ""}" style="transform: rotate(${angle}deg) translateX(var(--ring)) rotate(90deg)"></i>`;
    }

    const state = table.occupied ? "occupied" : "free";
    const summary = table.occupied
      ? `occupied, ${table.guests} of ${stats.seats_per_table} seats, seated ${duration(table.seconds)}`
      : `free for ${duration(table.seconds)}`;

    return `
      <div class="plan-table ${state} ${table.shape}"
           role="img" aria-label="Table ${safe(tableNumber(name))}, ${summary}">
        ${seats}
        <div class="top">
          <b>${safe(tableNumber(name))}</b>
          ${table.occupied
            ? `<span>${table.guests}/${stats.seats_per_table}</span><span class="time">${duration(table.seconds)}</span>`
            : `<span>Free</span>`}
        </div>
      </div>`;
  }).join("");
}

// The plan's shape changes with the window, so work out the grid again when the window is resized.
window.addEventListener("resize", () => {
  if (stats && stats.ready) drawFloorPlan();
});


// ============================================================
// Start everything
// ============================================================

refresh();
setInterval(refresh, 1000);


// ============================================================
// 5. NEW in step 3: switching between Live Floor and History
// ============================================================
// Both pages are in index.html. The part of the address after # says which one to show.

function showView() {
  const name = location.hash === "#history" ? "history" : "floor";
  $("view-floor").hidden = name !== "floor";
  $("view-history").hidden = name !== "history";
  for (const link of document.querySelectorAll(".nav a")) {
    if (link.dataset.view === name) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  window.scrollTo(0, 0);
  if (name === "history") refreshHistory();
  if (name === "floor" && stats && stats.ready) drawFloorPlan();
}
window.addEventListener("hashchange", showView);


// ============================================================
// 6. NEW in step 3: the History page, read from the database
// ============================================================

let historyMinutes = 5;  // how far back the graphs look. 0 means everything that was saved
let snapshots = [];      // the newest answer from /history

// "2026-10-11 14:03:22" (how the database stores time) -> seconds, which are easy to do maths with
function toSeconds(text) {
  return new Date(text.replace(" ", "T")).getTime() / 1000;
}

function clockTime(seconds) {
  return new Date(seconds * 1000).toLocaleTimeString([], { hour12: false });
}

async function refreshHistory() {
  if ($("view-history").hidden) return;  // nobody is looking at it

  let visits, history;
  try {
    visits = await (await fetch("/visits")).json();
    history = await (await fetch("/history?minutes=" + historyMinutes)).json();
  } catch {
    return;  // the server did not answer; the badge in the top bar already says Offline
  }

  $("saved-count").textContent =
    `Saved in the database: ${visits.saved.visits} visits and ${visits.saved.snapshots} snapshots`;

  // One row per table: the database has already counted and averaged its visits.
  $("summary-body").innerHTML = visits.summary.map(row => `
    <tr>
      <td>Table ${safe(tableNumber(row.table_name))}</td>
      <td class="num">${row.visits}</td>
      <td class="num">${duration(row.average_seconds)}</td>
      <td class="num">${duration(row.longest_seconds)}</td>
      <td class="num">${row.average_guests}</td>
    </tr>`).join("") || `<tr><td colspan="5" class="empty-note">No visits saved yet. A visit is saved when the guests leave the table.</td></tr>`;

  $("visits-body").innerHTML = visits.visits.map(visit => `
    <tr>
      <td class="when">${safe(visit.ended)}</td>
      <td>Table ${safe(tableNumber(visit.table_name))}</td>
      <td class="num">${visit.guests}</td>
      <td class="num">${duration(visit.seconds)}</td>
    </tr>`).join("") || `<tr><td colspan="4" class="empty-note">No visits saved yet.</td></tr>`;

  snapshots = history.snapshots.map(row => ({ time: toSeconds(row.time), guests: row.guests, occupied: row.occupied_tables }));
  redrawCharts();
}

$("ranges").addEventListener("click", event => {
  const button = event.target.closest("button");
  if (!button) return;
  historyMinutes = Number(button.dataset.minutes);
  for (const other of $("ranges").children) other.classList.toggle("active", other === button);
  $("range-label").textContent = historyMinutes ? "Last " + button.textContent : "Everything saved";
  refreshHistory();
});


// ---------- the two graphs, drawn by hand as SVG (no library needed) ----------

const charts = [
  { element: $("chart-guests"), key: "guests", unit: "guests", hoverX: null },
  { element: $("chart-occupied"), key: "occupied", unit: "tables", hoverX: null },
];

function redrawCharts() {
  for (const chart of charts) drawChart(chart);
}

function drawChart(chart) {
  const padding = 16;                                      // the side padding of .chart
  const width = chart.element.clientWidth - padding * 2;
  if (width <= 0) return;                                  // the History page is hidden
  const height = 160;                                      // keep the same as .chart svg in style.css
  const left = 26, right = 34, top = 10, bottom = 22;
  const plotWidth = width - left - right, plotHeight = height - top - bottom;

  // The period on the bottom axis: the chosen number of minutes up to now,
  // or from the first saved snapshot up to now when "All" is chosen.
  const end = Date.now() / 1000;
  const start = historyMinutes ? end - historyMinutes * 60 : (snapshots.length ? snapshots[0].time : end - 300);
  const points = snapshots.filter(point => point.time >= start);

  // The top of the scale: a round number at or above the biggest value.
  const biggest = Math.max(0, ...points.map(point => point[chart.key]));
  const tablesTotal = stats && stats.ready ? stats.total_tables : 0;
  const yMax = chart.key === "occupied" ? Math.max(2, tablesTotal, biggest) : Math.max(4, Math.ceil(biggest / 4) * 4);

  const x = time => left + plotWidth * (time - start) / Math.max(1, end - start);
  const y = value => top + plotHeight * (1 - value / yMax);

  let svg = `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${chart.unit} over time">`;

  // Three quiet horizontal lines with their values: 0, the middle and the top.
  for (const value of [0, yMax / 2, yMax]) {
    svg += `<line class="${value === 0 ? "baseline" : "gridline"}" x1="${left}" x2="${left + plotWidth}" y1="${y(value)}" y2="${y(value)}"/>`;
    svg += `<text class="tick" x="${left - 8}" y="${y(value) + 3}" text-anchor="end">${value}</text>`;
  }
  svg += `<text class="tick" x="${left}" y="${height - 4}">${duration(end - start)} ago</text>`;
  svg += `<text class="tick" x="${left + plotWidth}" y="${height - 4}" text-anchor="end">now</text>`;

  if (points.length < 2) {
    svg += `<text class="empty" x="${left + plotWidth / 2}" y="${top + plotHeight / 2}" text-anchor="middle">Not enough saved yet for this period</text></svg>`;
    chart.element.innerHTML = svg;
    return;
  }

  // A count jumps from one whole number to the next, so the line is drawn as steps:
  // go sideways to the next moment, then up or down to its value.
  let path = `M${x(points[0].time)},${y(points[0][chart.key])}`;
  for (const point of points.slice(1)) path += ` H${x(point.time)} V${y(point[chart.key])}`;
  const last = points[points.length - 1];

  svg += `<path class="area" d="${path} V${y(0)} H${x(points[0].time)} Z"/>`;
  svg += `<path class="line" d="${path}"/>`;
  svg += `<circle class="end-dot" cx="${x(last.time)}" cy="${y(last[chart.key])}" r="4"/>`;
  svg += `<text class="end-label" x="${x(last.time) + 9}" y="${y(last[chart.key]) + 4}">${last[chart.key]}</text>`;

  // Hover: a vertical line, a dot and a small label for the moment under the mouse.
  let tooltip = "";
  if (chart.hoverX !== null) {
    const time = start + (end - start) * (chart.hoverX - left) / plotWidth;
    const nearest = points.reduce((best, point) => Math.abs(point.time - time) < Math.abs(best.time - time) ? point : best);
    svg += `<line class="crosshair" x1="${x(nearest.time)}" x2="${x(nearest.time)}" y1="${top}" y2="${y(0)}"/>`;
    svg += `<circle class="hover-dot" cx="${x(nearest.time)}" cy="${y(nearest[chart.key])}" r="4"/>`;
    const onRight = x(nearest.time) > width / 2;
    const offset = (onRight ? width - x(nearest.time) : x(nearest.time)) + padding + 10;
    tooltip = `<div class="tooltip" style="${onRight ? "right" : "left"}:${offset}px">
      <b>${nearest[chart.key]}</b> ${chart.unit} • ${clockTime(nearest.time)}</div>`;
  }

  chart.element.innerHTML = svg + "</svg>" + tooltip;
}

for (const chart of charts) {
  chart.element.addEventListener("mousemove", event => {
    chart.hoverX = event.clientX - chart.element.getBoundingClientRect().left - 16;
    drawChart(chart);
  });
  chart.element.addEventListener("mouseleave", () => {
    chart.hoverX = null;
    drawChart(chart);
  });
}
window.addEventListener("resize", redrawCharts);


// ============================================================
// Start the step 3 parts
// ============================================================

showView();
setInterval(refreshHistory, 5000);  // the database only gets a new snapshot every few seconds
