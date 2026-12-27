// Shared by every page of the guide: the side menu, the picture pop-up, and the graph in the court view check step.

// ============================================================
// 1. The course, written down once
// ============================================================
// Every page builds its side menu from this list. A step without a page is planned, not built yet.

const COURSE = [
  { title: "Phase 1 · Basics", page: "phase-1.html", steps: [
    { title: "People detection", page: "p1-1-people-detection.html" },
    { title: "Court points", page: "p1-2-court-points.html" },
    { title: "Players only", page: "p1-3-players-only.html" },
    { title: "Remove duplicates", page: "p1-4-remove-duplicates.html" },
    { title: "Court view check", page: "p1-5-court-view-check.html" },
    { title: "Top-down court", page: "p1-6-top-down-court.html" },
  ]},
  { title: "Phase 2 · Who is who", page: "phase-2.html", steps: [
    { title: "Player tracking", page: "p2-1-player-tracking.html" },
    { title: "Four players", page: "p2-2-four-players.html" },
    { title: "Team split", page: "p2-3-team-split.html" },
    { title: "Change of ends", page: "p2-4-change-of-ends.html" },
    { title: "Appearance fingerprint", page: "p2-5-appearance-fingerprint.html" },
  ]},
  { title: "Phase 3 · Player stats", page: "phase-3.html", steps: [
    { title: "Distance covered", page: "p3-1-distance-covered.html" },
    { title: "Speed", page: "p3-2-speed.html" },
    { title: "Heatmaps", page: "p3-3-heatmaps.html" },
    { title: "Net or back court", page: "p3-4-net-or-back.html" },
    { title: "Court regions", page: "p3-5-court-regions.html" },
    { title: "The rope", page: "p3-6-rope.html" },
    { title: "Stats dashboard", page: "p3-7-stats-dashboard.html" },
  ]},
  { title: "Phase 4 · Advanced stats", page: "phase-4.html", steps: [
    { title: "Train a ball model", page: "p4-1-train-ball-model.html" },
    { title: "Our ball model", page: "p4-2-ball-yolo.html" },
    { title: "Ball path", page: "p4-3-ball-path.html" },
    { title: "Hit detection", page: "p4-4-hit-detection.html" },
    { title: "Rally start and end", page: "p4-5-rally-start-end.html" },
    { title: "Full dashboard", page: "p4-6-full-dashboard.html" },
    { title: "Broadcast view", page: "p4-7-broadcast-view.html" },
  ]},
];


// ============================================================
// 2. The side menu
// ============================================================

const thisPage = document.body.dataset.page;  // each page says which file it is, in its <body> tag
const menu = document.getElementById("contents");

function menuLink(title, page, className) {
  if (!page) return `<span class="${className}">${title}</span>`;
  const current = page === thisPage ? ' aria-current="page"' : "";
  return `<a class="${className}" href="${page}"${current}>${title}</a>`;
}

menu.innerHTML = `
  <button type="button" class="menu-button" id="hide-menu">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 6l-6 6 6 6"/></svg>
    Hide menu
  </button>
  <p class="course-name">Padel Analysis with YOLO</p>
  <p class="course-sub">Course guide</p>
  ${menuLink("Course map", "index.html", "map-link")}
  ${menuLink("At a glance", "overview.html", "map-link")}
  ${COURSE.map(phase => `
    <h2>${menuLink(phase.title, phase.page, "phase-link")}</h2>
    <ol>${phase.steps.map(step => `<li>${menuLink(step.title, step.page, step.page ? "" : "planned")}</li>`).join("")}</ol>
  `).join("")}`;

// Hide or show the side menu, and remember the choice for next time.
const layout = document.querySelector(".layout");

function setMenuHidden(hidden) {
  layout.classList.toggle("menu-hidden", hidden);
  try { localStorage.setItem("guide-menu-hidden", hidden ? "1" : "0"); } catch {}
}

document.getElementById("hide-menu").addEventListener("click", () => {
  setMenuHidden(true);
  document.getElementById("show-menu").focus();
});
document.getElementById("show-menu").addEventListener("click", () => {
  setMenuHidden(false);
  document.getElementById("hide-menu").focus();
});

try {
  if (localStorage.getItem("guide-menu-hidden") === "1") layout.classList.add("menu-hidden");
} catch {}


// ============================================================
// 3. Click any picture to see it big
// ============================================================
// Click again, press Esc or use the × to close.

const zoom = document.getElementById("zoom");

function openZoom(image) {
  document.getElementById("zoom-image").src = image.src;
  document.getElementById("zoom-image").alt = image.alt;
  document.getElementById("zoom-caption").textContent = image.alt;
  zoom.showModal();
}

// Pictures that are links to another page (the step cards) are left out.
for (const image of document.querySelectorAll(".guide img:not(.step-card img)")) {
  image.classList.add("zoomable");
  image.tabIndex = 0;
  image.setAttribute("role", "button");
  image.setAttribute("aria-label", "Enlarge picture: " + image.alt);
  image.addEventListener("click", event => {
    event.preventDefault();  // some pictures are also links to the image file
    openZoom(image);
  });
  image.addEventListener("keydown", event => {
    if (event.key === "Enter" || event.key === " ") { event.preventDefault(); openZoom(image); }
  });
}

// Clicking anywhere in the pop-up closes it, including the dark area around the picture.
zoom.addEventListener("click", () => zoom.close());


// ============================================================
// 4. The graph in "Court view check" (only that page has a place for it)
// ============================================================

const chart = document.getElementById("score-chart");

if (chart) {
  // The court view score of one frame per second, through the whole 15 minute video, straight from the script.
  const scores = [0.0,0.13,0.29,-0.08,0.21,0.21,0.01,0.03,0.03,-0.16,0.09,0.1,0.05,-0.07,-0.01,-0.02,0.79,0.83,0.82,0.79,0.81,0.81,0.84,0.82,0.8,0.83,0.78,0.78,0.83,0.82,0.81,0.78,0.83,0.84,0.05,-0.1,0.81,0.8,0.84,0.85,0.83,0.83,0.78,0.82,0.8,0.81,0.8,0.81,0.85,0.85,0.83,0.82,0.82,0.82,0.81,0.85,0.83,0.79,0.81,0.77,0.79,0.84,0.79,0.78,0.8,0.82,0.8,0.79,0.8,0.85,0.85,0.82,0.06,0.02,-0.26,-0.12,-0.14,0.85,0.86,0.85,0.84,0.82,0.82,0.82,0.09,0.12,-0.04,-0.15,-0.06,0.15,0.02,0.8,0.82,0.84,0.84,0.81,0.8,0.85,0.82,0.83,0.84,0.82,0.86,0.83,0.85,0.83,-0.08,-0.16,-0.01,-0.01,0.07,0.06,0.84,0.81,0.83,0.82,0.82,0.84,0.84,0.83,0.8,0.87,0.87,0.86,0.83,0.85,0.87,0.83,0.84,0.85,0.84,0.04,-0.07,-0.06,-0.06,-0.06,-0.06,-0.07,0.8,0.85,0.8,0.84,0.8,0.81,0.83,0.84,0.77,0.83,0.81,0.84,0.77,0.82,0.82,0.85,-0.16,-0.05,0.0,0.0,0.01,0.02,0.82,0.81,0.79,0.83,0.82,0.83,0.84,0.83,0.82,0.11,0.1,-0.13,-0.16,-0.16,-0.16,0.0,0.84,0.85,0.82,0.83,0.83,0.83,0.84,0.85,0.84,0.84,0.84,0.88,-0.15,-0.21,-0.1,-0.21,-0.15,-0.14,-0.15,0.83,0.82,0.8,0.81,0.85,0.81,0.84,-0.02,-0.12,-0.13,0.0,-0.14,0.89,0.86,0.86,0.85,0.83,0.82,0.82,-0.04,0.13,-0.11,-0.08,-0.14,-0.13,0.08,0.16,0.25,0.0,-0.05,-0.04,0.06,-0.11,-0.04,0.01,0.04,0.01,-0.12,0.14,-0.1,-0.08,0.19,0.85,0.86,0.86,0.86,0.87,0.86,0.83,0.82,0.84,0.82,0.82,0.82,0.83,0.82,0.84,0.86,0.83,0.84,0.81,0.81,0.8,0.78,0.82,0.86,0.85,0.84,0.87,0.85,0.07,0.01,0.02,0.01,-0.02,0.0,-0.01,0.0,-0.02,0.81,0.82,0.81,0.79,0.81,0.8,0.8,0.81,0.82,0.81,0.82,0.8,0.79,0.82,0.83,0.01,0.81,0.79,0.8,0.8,0.8,0.81,0.79,0.0,-0.03,0.83,0.8,0.83,0.8,0.81,0.83,0.13,0.15,-0.03,0.01,0.05,0.05,0.05,0.81,0.81,0.81,0.8,0.78,0.77,0.8,-0.02,0.0,0.88,0.82,0.87,0.87,0.87,0.88,0.83,0.82,0.8,0.76,-0.21,-0.2,-0.23,-0.12,-0.11,-0.05,0.0,0.84,0.85,0.87,0.88,0.88,0.86,0.83,0.87,0.83,0.83,0.79,0.78,0.83,0.86,-0.06,0.1,-0.21,-0.22,-0.2,-0.2,-0.2,-0.03,-0.01,0.82,0.81,0.81,0.82,0.82,0.83,0.83,0.83,0.81,0.82,0.81,0.82,0.83,0.83,0.82,0.84,0.86,0.18,0.23,-0.05,-0.1,-0.12,-0.14,0.81,0.81,0.81,0.8,0.79,0.81,0.82,0.81,0.8,0.8,0.8,0.85,0.85,0.85,0.83,0.84,0.03,-0.09,-0.16,-0.1,0.07,-0.05,0.84,0.81,0.84,0.81,0.8,0.84,0.82,0.84,0.8,0.84,0.84,0.81,0.82,0.82,0.83,0.82,0.84,0.85,0.08,-0.07,-0.07,-0.07,-0.06,0.85,0.86,0.87,0.86,0.83,0.81,0.8,0.86,0.85,0.81,0.81,0.83,0.86,0.84,0.85,0.85,0.01,0.12,-0.01,-0.05,0.07,-0.12,-0.12,-0.18,-0.08,-0.15,-0.16,0.14,0.3,0.26,-0.04,-0.04,-0.04,0.11,-0.07,0.2,0.05,0.06,0.02,0.02,-0.15,0.81,0.81,0.81,0.79,0.8,0.81,0.82,0.79,0.79,0.8,0.79,0.82,0.8,0.79,0.79,0.8,0.83,0.81,0.85,-0.04,0.13,-0.08,-0.16,-0.08,-0.06,-0.03,0.75,0.85,0.8,0.85,0.79,0.81,0.82,0.85,0.87,-0.06,-0.12,0.79,0.79,0.81,0.85,0.82,0.77,0.81,0.81,0.79,0.79,0.81,0.77,0.81,-0.14,-0.19,-0.03,0.0,-0.1,-0.23,-0.07,-0.07,-0.05,0.16,-0.07,0.81,0.81,0.8,0.82,0.8,0.82,0.78,0.79,0.8,0.81,0.87,-0.16,-0.2,0.04,0.8,0.82,0.78,0.8,0.83,0.81,-0.14,-0.07,-0.13,-0.15,-0.13,-0.11,0.87,0.87,0.86,0.86,0.86,0.87,0.83,0.83,0.8,-0.05,-0.06,-0.15,-0.14,-0.23,-0.25,-0.09,0.2,0.78,0.81,0.81,0.8,0.81,0.82,0.02,-0.02,0.01,-0.11,-0.09,-0.06,0.15,0.88,0.84,0.88,0.86,0.86,0.85,0.83,0.84,0.85,0.84,0.84,0.82,0.85,0.85,0.85,0.83,0.85,0.84,0.81,0.82,0.81,0.87,0.88,0.9,-0.02,-0.06,-0.03,-0.08,-0.07,-0.08,-0.09,-0.08,-0.08,0.88,0.87,0.88,0.87,0.86,0.87,0.88,0.88,0.87,0.84,0.87,0.82,0.85,0.83,0.07,-0.05,-0.06,-0.06,-0.05,-0.08,-0.04,-0.08,0.85,0.8,0.81,0.83,0.82,0.79,0.81,0.8,0.8,0.78,0.78,0.79,0.83,0.82,0.84,0.83,-0.05,0.08,0.26,-0.11,-0.07,-0.17,0.83,0.84,0.84,0.84,0.85,0.85,0.02,0.0,0.01,-0.04,0.03,-0.01,0.0,0.09,0.26,0.04,0.01,0.01,0.05,-0.16,0.11,-0.16,0.11,0.06,-0.04,0.14,-0.02,0.83,0.84,0.82,0.81,0.78,0.81,0.85,0.81,0.81,1.0,0.11,0.07,-0.01,-0.13,-0.24,-0.21,0.04,-0.22,0.83,0.81,0.82,0.82,0.82,0.82,0.81,0.86,0.85,0.86,0.85,0.84,0.85,0.84,0.83,0.84,0.05,0.11,0.06,-0.17,-0.07,0.16,-0.04,-0.05,-0.07,-0.02,-0.08,0.84,0.86,0.85,0.85,0.85,0.84,0.84,0.87,0.02,0.13,-0.08,0.8,0.81,0.8,0.83,0.83,0.83,0.83,0.84,0.84,0.8,0.82,0.83,0.82,0.81,0.83,0.81,0.82,0.8,0.81,0.81,0.83,0.85,0.07,0.12,-0.11,-0.09,-0.1,-0.09,-0.09,0.84,0.83,0.83,0.83,0.82,0.81,0.82,0.83,0.84,0.83,0.83,0.8,0.82,0.85,0.88,0.87,0.86,0.13,0.05,-0.09,-0.11,-0.09,-0.05,-0.1,0.82,0.82,0.82,0.83,0.85,0.88,0.87,0.86,0.82,0.83,0.84,0.85,0.84,0.84,0.83,0.82,0.82,0.84,0.81,0.82,-0.02,-0.03,-0.21,-0.15,-0.02,-0.04,-0.18,0.82,0.83,0.81,0.83,0.81,0.84,0.83,0.82,0.82,0.83,0.84,0.83,0.84,0.84,0.83,0.84,0.83,0.83,0.81,0.81,0.84,0.85,0.84,0.83,0.86,0.87,0.85,0.85,0.09,-0.1,-0.11,-0.04,-0.28,-0.22,-0.12,0.83,0.84,0.82,0.83,0.82,0.81,-0.14,0.09,-0.05,-0.22,-0.13,-0.18,-0.13,-0.08,-0.02,0.0,0.03,0.81,0.82,0.83,0.87,0.86,0.85,0.83,-0.15,-0.01,-0.11,-0.13,-0.1,-0.11,-0.2,-0.14,-0.13,-0.12,-0.13,0.0,0.13,0.29];
  const CUT_OFF = 0.5;
  let hover = null;  // which second the mouse is over

  function drawScoreChart() {
    const W = 860, H = 260, left = 40, right = 16, top = 30, bottom = 30;
    const plotW = W - left - right, plotH = H - top - bottom;
    const yMin = -0.4, yMax = 1;
    const x = i => left + plotW * i / (scores.length - 1);
    const y = v => top + plotH * (yMax - v) / (yMax - yMin);

    let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Court view score for one frame per second through the 15 minute video. Main camera frames sit between 0.75 and 1.0, everything else between minus 0.3 and 0.3. No frame falls between 0.3 and 0.75, and the cut-off is at 0.5.">`;
    for (const v of [0, 0.5, 1]) {
      svg += `<line class="${v ? "grid" : "axis"}" x1="${left}" x2="${W - right}" y1="${y(v)}" y2="${y(v)}"/>`;
      svg += `<text x="${left - 8}" y="${y(v) + 4}" text-anchor="end">${v}</text>`;
    }
    for (let s = 0; s < scores.length; s += 120) svg += `<text x="${x(s)}" y="${H - 8}" text-anchor="middle">${s / 60} min</text>`;

    // The cut-off, and the empty band nobody falls into.
    svg += `<rect class="gap" x="${left}" width="${plotW}" y="${y(0.75)}" height="${y(0.3) - y(0.75)}"/>`;
    svg += `<line class="cut" x1="${left}" x2="${W - right}" y1="${y(CUT_OFF)}" y2="${y(CUT_OFF)}"/>`;
    svg += `<text class="mark" x="${W - right - 4}" y="${y(CUT_OFF) - 6}" text-anchor="end">cut-off 0.5 · no frame between 0.30 and 0.75</text>`;

    for (let i = 0; i < scores.length; i++) {
      svg += `<circle class="${scores[i] >= CUT_OFF ? "kept" : "skipped"}" cx="${x(i)}" cy="${y(scores[i])}" r="2.2"/>`;
    }

    let tip = "";
    if (hover !== null) {
      const v = scores[hover];
      svg += `<line class="hover-line" x1="${x(hover)}" x2="${x(hover)}" y1="${top}" y2="${y(yMin)}"/><circle class="dot" cx="${x(hover)}" cy="${y(v)}" r="5"/>`;
      const percent = 100 * x(hover) / W;
      const time = `${Math.floor(hover / 60)}:${String(hover % 60).padStart(2, "0")}`;
      tip = `<div class="tip" style="${percent > 50 ? `right:${100 - percent + 2}%` : `left:${percent + 2}%`}">${time} · score <b>${v.toFixed(2)}</b> · ${v >= CUT_OFF ? "court view, kept" : "skipped"}</div>`;
    }
    chart.innerHTML = svg + "</svg>" + tip;
  }

  chart.addEventListener("mousemove", event => {
    const box = chart.querySelector("svg").getBoundingClientRect();
    const position = (event.clientX - box.left) / box.width * 860;      // back to the chart's own units
    const index = Math.round((position - 40) / (860 - 40 - 16) * (scores.length - 1));
    hover = Math.max(0, Math.min(scores.length - 1, index));
    drawScoreChart();
  });
  chart.addEventListener("mouseleave", () => { hover = null; drawScoreChart(); });
  drawScoreChart();
}


// ============================================================
// 5. The graph in "Remove duplicates" (only that page has a place for it)
// ============================================================

const rallyChart = document.getElementById("rally-chart");

if (rallyChart) {
  // Players counted in every frame of the rally from 0:37 to 1:11 (25 frames a second), straight from the scripts.
  // One digit per frame.
  const BEFORE = "4454444444444444444444444444444444444444444444444444444444444444444444444444444444444445444454444445444444444444444444444444444444444454444444444444444444544444445444444444444444444444544444444444444444544444445444444444444444444444444444444444444444444444444444444544544444444444444444444444444444444444444444444444444554444444454444444444444444444444444444445445444444444444444444444444454444444444444444454544444444444446645444444434455554444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444455444444444444444444444454444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444";
  const AFTER  = "4454444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444544444444434445444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444444";
  const panels = [
    { name: "Step 3, players only", counts: [...BEFORE].map(Number) },
    { name: "Step 4, duplicates removed", counts: [...AFTER].map(Number) },
  ];
  const START = 37;  // the rally starts 37 seconds into the video
  const FPS = 25;
  let hover = null;  // which frame the mouse is over

  function changes(counts) {
    let n = 0;
    for (let i = 1; i < counts.length; i++) if (counts[i] !== counts[i - 1]) n++;
    return n;
  }

  function drawRallyChart() {
    const W = 860, panelH = 120, left = 40, right = 16, top = 26, gap = 34, bottom = 28;
    const H = top + 2 * panelH + gap + bottom;
    const frames = panels[0].counts.length;
    const plotW = W - left - right;
    const x = i => left + plotW * i / (frames - 1);

    let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Players counted in every frame of one 34 second rally. Step 3 jumps between 4 and 5 or 6 again and again, 50 changes. With duplicates removed the line stays at 4 except for a few frames, 8 changes.">`;
    panels.forEach((panel, p) => {
      const y0 = top + p * (panelH + gap);
      const y = v => y0 + panelH * (1 - (v - 2) / 5);  // counts 2 to 7
      svg += `<text class="mark" x="${left}" y="${y0 - 8}">${panel.name} · ${changes(panel.counts)} changes</text>`;
      for (const v of [2, 4, 6]) {
        svg += `<line class="${v === 4 ? "target" : "grid"}" x1="${left}" x2="${W - right}" y1="${y(v)}" y2="${y(v)}"/>`;
        svg += `<text x="${left - 8}" y="${y(v) + 4}" text-anchor="end">${v}</text>`;
      }
      // Counts are whole numbers, so the line is drawn as steps.
      let path = `M${x(0)},${y(panel.counts[0])}`;
      for (let i = 1; i < frames; i++) path += ` H${x(i)} V${y(panel.counts[i])}`;
      svg += `<path class="${p ? "line" : "line before"}" d="${path}"/>`;
      if (hover !== null) svg += `<circle class="dot" cx="${x(hover)}" cy="${y(panel.counts[hover])}" r="4"/>`;
    });
    for (let s = 0; s <= 34; s += 5) svg += `<text x="${x(s * FPS)}" y="${H - 8}" text-anchor="middle">${Math.floor((START + s) / 60)}:${String((START + s) % 60).padStart(2, "0")}</text>`;

    let tip = "";
    if (hover !== null) {
      svg += `<line class="hover-line" x1="${x(hover)}" x2="${x(hover)}" y1="${top}" y2="${H - bottom}"/>`;
      const percent = 100 * x(hover) / W;
      const t = START + hover / FPS;
      const time = `${Math.floor(t / 60)}:${(t % 60).toFixed(1).padStart(4, "0")}`;
      tip = `<div class="tip" style="${percent > 50 ? `right:${100 - percent + 2}%` : `left:${percent + 2}%`}">${time} · step 3: <b>${panels[0].counts[hover]}</b> · step 4: <b>${panels[1].counts[hover]}</b></div>`;
    }
    rallyChart.innerHTML = svg + "</svg>" + tip;
  }

  rallyChart.addEventListener("mousemove", event => {
    const box = rallyChart.querySelector("svg").getBoundingClientRect();
    const position = (event.clientX - box.left) / box.width * 860;      // back to the chart's own units
    const index = Math.round((position - 40) / (860 - 40 - 16) * (panels[0].counts.length - 1));
    hover = Math.max(0, Math.min(panels[0].counts.length - 1, index));
    drawRallyChart();
  });
  rallyChart.addEventListener("mouseleave", () => { hover = null; drawRallyChart(); });
  drawRallyChart();
}
