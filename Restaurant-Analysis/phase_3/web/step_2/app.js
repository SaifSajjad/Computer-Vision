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
// 1. The camera card (the same as step 1)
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
// 2. NEW: ask the server for the numbers once a second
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
// 3. NEW: the four summary cards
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
// 4. NEW: the floor plan, our own top view of the tables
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
