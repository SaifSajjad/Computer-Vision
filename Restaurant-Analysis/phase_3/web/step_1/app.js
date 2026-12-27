const stream = document.getElementById("stream");

// ---------- Live / offline badge ----------

function setLive(isLive, text) {
  document.getElementById("live-pill").className = "live-pill" + (isLive ? "" : " offline");
  document.getElementById("live-text").textContent = text;
}

// Once a second: if the image has a size, at least one frame has arrived from the server.
setInterval(() => {
  if (stream.naturalWidth > 0) setLive(true, "Live");
}, 1000);

// If the server stops, the picture fails. Say so, then keep trying to reconnect.
stream.addEventListener("error", () => {
  setLive(false, "Offline");
  setTimeout(() => { stream.src = "/video?retry=" + Date.now(); }, 2000);
});

// ---------- Clock in the corner of the camera card ----------

setInterval(() => {
  document.getElementById("clock").textContent = new Date().toLocaleTimeString([], { hour12: false });
}, 1000);

// ---------- Fullscreen button ----------

document.getElementById("fullscreen").addEventListener("click", () => {
  if (document.fullscreenElement) document.exitFullscreen();
  else document.getElementById("viewport").requestFullscreen();
});
