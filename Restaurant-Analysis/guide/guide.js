// Shared by every page of the guide: the side menu, the picture pop-up, and the graph in the counting step.

// ============================================================
// 1. The course, written down once
// ============================================================
// Every page builds its side menu from this list.

const COURSE = [
  { title: "Phase 1 · Python basics", page: "phase-1.html", steps: [
    { title: "YOLO basics", page: "p1-1-yolo-basics.html" },
    { title: "People detection", page: "p1-2-people-detection.html" },
    { title: "People counting", page: "p1-3-people-counting.html" },
    { title: "Capacity readout", page: "p1-4-capacity-readout.html" },
  ]},
  { title: "Phase 2 · Table logic", page: "phase-2.html", steps: [
    { title: "Remove duplicates", page: "p2-1-remove-duplicates.html" },
    { title: "Table occupancy", page: "p2-2-table-occupancy.html" },
    { title: "Occupancy timer", page: "p2-3-occupancy-timer.html" },
    { title: "Standing filter", page: "p2-4-standing-filter.html" },
    { title: "People per table", page: "p2-5-people-per-table.html" },
    { title: "Locked count", page: "p2-6-locked-count.html" },
    { title: "Table timer", page: "p2-7-table-timer.html" },
  ]},
  { title: "Phase 3 · Browser dashboard", page: "phase-3.html", steps: [
    { title: "Video in browser", page: "p3-1-video-in-browser.html" },
    { title: "Live numbers", page: "p3-2-live-numbers.html" },
    { title: "Database", page: "p3-3-database.html" },
    { title: "Full dashboard", page: "p3-4-full-dashboard.html" },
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
  <p class="course-name">Restaurant Analysis with YOLO</p>
  <p class="course-sub">Course guide</p>
  ${menuLink("Course map", "index.html", "map-link")}
  ${menuLink("At a glance", "overview.html", "map-link")}
  ${menuLink("Setup", "setup.html", "map-link")}
  ${COURSE.map(phase => `
    <h2>${menuLink(phase.title, phase.page, "phase-link")}</h2>
    <ol>${phase.steps.map(step => `<li>${menuLink(step.title, step.page, "")}</li>`).join("")}</ol>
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

// The close-up with labels drawn on top is left out: enlarged, it would lose its labels.
// Pictures that are links to another page (the step cards) are left out too.
for (const image of document.querySelectorAll(".guide img:not(.anatomy img):not(.step-card img)")) {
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
// 4. The graph in "People counting" (only that page has a place for it)
// ============================================================

const chart = document.getElementById("count-chart");

if (chart) {
  // The people count through the clip, two readings per second, straight from the script.
  const counts = [2,2,2,2,2,2,2,2,2,2,2,2,2,2,3,3,5,5,5,7,5,6,6,5,5,7,4,4,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,4,5,5,5,3,5,5,5,5,4,5,6,8,8,8,7,7,9,8,8,8,8,8,9,9,7,7,6,7,7,7,7,7,7,7,5,7,8,6,7,7,7];
  let hover = null;  // which reading the mouse is over

  function drawCountChart() {
    const W = 860, H = 250, left = 34, right = 22, top = 34, bottom = 30;
    const plotW = W - left - right, plotH = H - top - bottom;
    const seconds = (counts.length - 1) / 2, yMax = 10;
    const x = i => left + plotW * i / (counts.length - 1);
    const y = v => top + plotH * (1 - v / yMax);

    let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="People counted through the 43 second clip: 2 at the start, about 5 after the couple walks in at 8 seconds, and 7 to 9 after the group of four arrives at 28 seconds.">`;
    for (const v of [0, 5, 10]) {
      svg += `<line class="${v ? "grid" : "axis"}" x1="${left}" x2="${W - right}" y1="${y(v)}" y2="${y(v)}"/>`;
      svg += `<text x="${left - 8}" y="${y(v) + 4}" text-anchor="end">${v}</text>`;
    }
    for (let s = 0; s <= seconds; s += 10) svg += `<text x="${x(s * 2)}" y="${H - 8}" text-anchor="middle">${s} s</text>`;

    // Counts jump between whole numbers, so the line is drawn as steps.
    let path = `M${x(0)},${y(counts[0])}`;
    for (let i = 1; i < counts.length; i++) path += ` H${x(i)} V${y(counts[i])}`;
    svg += `<path class="wash" d="${path} V${y(0)} H${x(0)} Z"/><path class="line" d="${path}"/>`;

    // Two things that happen in the video, marked where the count changes.
    for (const [second, label] of [[8, "Couple walks in"], [28, "Group of four arrives"]]) {
      svg += `<line class="leader" x1="${x(second * 2)}" x2="${x(second * 2)}" y1="${top - 12}" y2="${y(counts[second * 2]) - 6}"/>`;
      svg += `<text class="mark" x="${x(second * 2)}" y="${top - 18}" text-anchor="middle">${label}</text>`;
    }

    const last = counts.length - 1;
    svg += `<circle class="dot" cx="${x(last)}" cy="${y(counts[last])}" r="5"/>`;

    let tip = "";
    if (hover !== null) {
      svg += `<line class="hover-line" x1="${x(hover)}" x2="${x(hover)}" y1="${top}" y2="${y(0)}"/><circle class="dot" cx="${x(hover)}" cy="${y(counts[hover])}" r="5"/>`;
      const percent = 100 * x(hover) / W;
      tip = `<div class="tip" style="${percent > 50 ? `right:${100 - percent + 2}%` : `left:${percent + 2}%`}"><b>${counts[hover]}</b> people at ${hover / 2} s</div>`;
    }
    chart.innerHTML = svg + "</svg>" + tip;
  }

  chart.addEventListener("mousemove", event => {
    const svg = chart.querySelector("svg").getBoundingClientRect();
    const position = (event.clientX - svg.left) / svg.width * 860;      // back to the chart's own units
    const index = Math.round((position - 34) / (860 - 34 - 22) * (counts.length - 1));
    hover = Math.max(0, Math.min(counts.length - 1, index));
    drawCountChart();
  });
  chart.addEventListener("mouseleave", () => { hover = null; drawCountChart(); });
  drawCountChart();
}
