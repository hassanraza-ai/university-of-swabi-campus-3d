const launch = document.querySelector("#explore");
const viewer = document.querySelector("#campus-viewer");
const status = viewer.querySelector("#viewer-status");
const message = viewer.querySelector(".viewer-message");
const progressBar = message.querySelector("progress");
const retry = viewer.querySelector("#viewer-retry");
let loading = false;
let focusModel;

async function openViewer() {
  viewer.hidden = false;
  launch.setAttribute("aria-expanded", "true");
  viewer.scrollIntoView({ block: "start" });
  if (focusModel) {
    focusModel();
    return;
  }
  if (loading) return;

  loading = true;
  message.hidden = false;
  progressBar.hidden = false;
  progressBar.removeAttribute("value");
  retry.hidden = true;
  viewer.setAttribute("aria-busy", "true");
  status.textContent = "Loading the campus model…";
  try {
    const { loadCampus } = await import("./campus-scene.js");
    focusModel = await loadCampus(viewer, (percent) => {
      if (percent === null) return;
      progressBar.value = percent / 100;
      status.textContent = percent < 100 ? `Loading the campus model… ${percent}%` : "Preparing the 3D view…";
    });
    message.hidden = true;
    focusModel();
  } catch (error) {
    status.textContent = error.message === "WebGL unavailable"
      ? "This browser could not start WebGL. You can still see the gallery below."
      : "The campus model did not load. Try again, or view the gallery below.";
    progressBar.hidden = true;
    retry.hidden = false;
    retry.focus({ preventScroll: true });
    console.error(error);
  } finally {
    loading = false;
    viewer.removeAttribute("aria-busy");
  }
}

launch.addEventListener("click", openViewer);
retry.addEventListener("click", openViewer);
