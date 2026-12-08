import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";

const EYE = 1.72;
const CELL = 10;
const BODY = 0.38;
const places = {
  aerial: [[325, 1130, 493], [621, 665, 0]],
  gate: [[419, 882, 2.4], [453, 853, 5.25]],
  academic: [[638, 563, 4.1], [670, 482, 7]],
  hall: [[748, 540, 3.3], [765, 475, 7.8]],
};
const point = ([u, v, height]) => new THREE.Vector3((u - 599) * .9894, height, (v - 395) * .9894);
const movement = {
  KeyW: [0, 1], ArrowUp: [0, 1], KeyS: [0, -1], ArrowDown: [0, -1],
  KeyA: [-1, 0], ArrowLeft: [-1, 0], KeyD: [1, 0], ArrowRight: [1, 0],
};

function collisionGrid(segments) {
  const grid = new Map();
  const keyAt = (x, z) => `${x},${z}`;
  for (const segment of segments) {
    const [ax, az, bx, bz] = segment;
    for (let x = Math.floor((Math.min(ax, bx) - BODY) / CELL); x <= Math.floor((Math.max(ax, bx) + BODY) / CELL); x++) {
      for (let z = Math.floor((Math.min(az, bz) - BODY) / CELL); z <= Math.floor((Math.max(az, bz) + BODY) / CELL); z++) {
        const key = keyAt(x, z);
        if (!grid.has(key)) grid.set(key, []);
        grid.get(key).push(segment);
      }
    }
  }
  function distance(x, z, [ax, az, bx, bz]) {
    const dx = bx - ax, dz = bz - az;
    const t = THREE.MathUtils.clamp(((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz), 0, 1);
    return (x - ax - t * dx) ** 2 + (z - az - t * dz) ** 2;
  }
  return (x, z, from) => {
    if (x < -450 || x > 650 || z < -350 || z > 685) return false;
    const nearby = grid.get(keyAt(Math.floor(x / CELL), Math.floor(z / CELL)));
    return !nearby?.some((wall) => {
      const next = distance(x, z, wall);
      return next < BODY ** 2 && next <= distance(from.x, from.z, wall);
    });
  };
}

function brickTexture(renderer) {
  const tile = document.createElement("canvas");
  tile.width = tile.height = 256;
  const ctx = tile.getContext("2d");
  let seed = 203;
  const random = () => ((seed = (Math.imul(1664525, seed) + 1013904223) >>> 0) / 4294967296);
  ctx.fillStyle = "#9c745e";
  ctx.fillRect(0, 0, 256, 256);
  for (let row = 0; row < 12; row++) {
    const offset = row % 2 ? 32 : 0;
    for (let brick = 0; brick < 4; brick++) {
      const hue = random();
      ctx.fillStyle = `hsl(${12 + 6 * hue} 46% ${40 + 8 * random()}%)`;
      const x = brick * 64 + offset + 1;
      const top = row * 256 / 12 + 1;
      ctx.fillRect(x, top, 62, 256 / 12 - 2);
      if (x + 62 > 256) ctx.fillRect(x - 256, top, 62, 256 / 12 - 2);
    }
  }
  const texture = new THREE.CanvasTexture(tile);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  texture.flipY = false;
  return texture;
}

export async function loadCampus(viewer, reportProgress) {
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, logarithmicDepthBuffer: true, powerPreference: "low-power" });
  } catch {
    throw new Error("WebGL unavailable");
  }
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  let gltf, walls;
  try {
    [gltf, walls] = await Promise.all([
      loader.loadAsync(new URL("./models/campus.glb", import.meta.url).href, (event) => {
        reportProgress(event.lengthComputable ? Math.min(100, Math.round(event.loaded * 100 / event.total)) : null);
      }),
      fetch(new URL("./models/campus-walls.json", import.meta.url)).then((response) => {
        if (!response.ok) throw new Error(`Campus walking map returned ${response.status}`);
        return response.json();
      }),
    ]);
  } catch (error) {
    renderer.dispose();
    throw error;
  }

  const canWalkTo = collisionGrid(walls);
  const surface = viewer.querySelector(".viewer-surface");
  const modes = viewer.querySelector(".viewer-controls");
  const help = viewer.querySelector("#viewer-help");
  const walkButton = viewer.querySelector("#walk-mode");
  const fullButton = viewer.querySelector("#viewer-fullscreen");
  const placesMenu = viewer.querySelector("#campus-place");
  const pad = viewer.querySelector(".viewer-pad");
  const canvas = renderer.domElement;
  canvas.tabIndex = 0;
  canvas.setAttribute("aria-label", "Interactive 3D model of the University of Swabi");
  canvas.setAttribute("aria-describedby", "viewer-help");
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.08;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.needsUpdate = true;
  surface.appendChild(canvas);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color("#b7ccda");
  scene.fog = new THREE.FogExp2("#b7ccda", .00039);
  scene.add(new THREE.HemisphereLight(0xf4f9ff, 0xb8a38a, 1.65));
  const sun = new THREE.DirectionalLight(0xffedd5, 1.85);
  sun.position.set(-330, 420, 460);
  sun.target.position.set(50, 0, 235);
  sun.castShadow = true;
  Object.assign(sun.shadow.camera, { left: -410, right: 410, top: 400, bottom: -400, near: 20, far: 1100 });
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.normalBias = .065;
  sun.shadow.bias = -.00035;
  scene.add(sun, sun.target, gltf.scene);
  const brick = brickTexture(renderer);
  gltf.scene.traverse((object) => {
    if (!object.isMesh) return;
    const material = object.material;
    if (material.name.startsWith("Kiln-fired") && !material.map) {
      const repeat = new THREE.Vector2(1 / (4 * .235), 1 / (12 * .078));
      material.color.set(0xffffff);
      brick.repeat.copy(repeat);
      material.map = brick;
    }
    const groundMaterial = /paving|kerb|grass|foothills/i.test(material.name);
    object.castShadow = !groundMaterial && (!material.map || material.map === brick);
    object.receiveShadow = true;
  });

  const camera = new THREE.PerspectiveCamera(50, 1, .25, 16000);
  camera.rotation.order = "YXZ";
  const orbit = new OrbitControls(camera, canvas);
  orbit.enableDamping = false;
  orbit.maxPolarAngle = Math.PI / 2 - .012;
  orbit.minDistance = 1.1;
  orbit.maxDistance = 2600;
  orbit.listenToKeyEvents(canvas);
  const pressed = new Set();
  const pointers = new Map();
  let walking = false;
  let drag = null;
  let frame = 0;
  let last = 0;
  const forward = new THREE.Vector3();
  const step = new THREE.Vector2();

  function clearMovement() {
    pressed.clear();
    pointers.clear();
    drag = null;
  }

  function schedule() {
    if (!frame) frame = requestAnimationFrame(draw);
  }

  function draw(now) {
    frame = 0;
    const dt = last ? Math.min(.04, (now - last) / 1000) : 0;
    const active = walking && (pressed.size > 0 || pointers.size > 0);
    last = active ? now : 0;
    if (active) {
      let x = 0, z = 0;
      for (const key of new Set([...pressed, ...pointers.values()])) {
        x += movement[key][0];
        z += movement[key][1];
      }
      step.set(x, z).normalize().multiplyScalar(dt * 7.5);
      // Ground-level movement follows yaw, regardless of where the user looks vertically.
      const yaw = camera.rotation.y;
      const dx = step.x * Math.cos(yaw) - step.y * Math.sin(yaw);
      const dz = -step.x * Math.sin(yaw) - step.y * Math.cos(yaw);
      const pos = camera.position;
      if (dx && canWalkTo(pos.x + dx, pos.z, pos)) pos.x += dx;
      if (dz && canWalkTo(pos.x, pos.z + dz, pos)) pos.z += dz;
      schedule();
    }
    renderer.render(scene, camera);
  }

  function showPlace(name) {
    const [eye, look] = places[name];
    camera.position.copy(point(eye));
    orbit.target.copy(point(look));
    if (walking) {
      camera.position.y = EYE;
      orbit.target.y = EYE;
      camera.lookAt(orbit.target);
    } else {
      orbit.update();
    }
    clearMovement();
    schedule();
  }

  function setWalk(enabled) {
    walking = enabled;
    orbit.enabled = !enabled;
    walkButton.setAttribute("aria-pressed", String(enabled));
    walkButton.textContent = enabled ? "Return to orbit" : "Walk";
    pad.hidden = !enabled;
    placesMenu.options[0].disabled = enabled;
    help.textContent = enabled
      ? "Hold W A S D or the arrow keys to walk. Drag to look. On touchscreens, use the on-screen arrows."
      : "Drag to orbit, scroll or pinch to zoom, and right-drag or use two fingers to pan. Choose Walk for ground level.";
    clearMovement();
    if (enabled) {
      // Use a known starting point, even if the orbit camera was over a roof.
      if (placesMenu.value === "aerial") placesMenu.value = "gate";
      showPlace(placesMenu.value);
    } else {
      // Keep the visitor's location when leaving Walk mode.
      camera.getWorldDirection(forward);
      orbit.target.copy(camera.position).addScaledVector(forward, 10);
      orbit.update();
    }
    canvas.focus({ preventScroll: true });
    schedule();
  }

  orbit.addEventListener("change", schedule);
  placesMenu.addEventListener("change", () => {
    showPlace(placesMenu.value);
    canvas.focus({ preventScroll: true });
  });
  walkButton.addEventListener("click", () => setWalk(!walking));
  canvas.addEventListener("pointerdown", (event) => {
    canvas.focus({ preventScroll: true });
    if (!walking || drag || event.button !== 0) return;
    drag = { id: event.pointerId, x: event.clientX, y: event.clientY };
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener("pointermove", (event) => {
    if (drag?.id !== event.pointerId) return;
    camera.rotation.y -= (event.clientX - drag.x) * .004;
    camera.rotation.x = THREE.MathUtils.clamp(camera.rotation.x - (event.clientY - drag.y) * .004, -1.48, 1.48);
    drag.x = event.clientX;
    drag.y = event.clientY;
    schedule();
  });
  canvas.addEventListener("lostpointercapture", () => { drag = null; });
  canvas.addEventListener("keydown", (event) => {
    if (!walking || !movement[event.code] || event.ctrlKey || event.metaKey || event.altKey) return;
    event.preventDefault();
    pressed.add(event.code);
    schedule();
  });
  canvas.addEventListener("keyup", (event) => { pressed.delete(event.code); });
  canvas.addEventListener("blur", clearMovement);
  window.addEventListener("blur", clearMovement);
  for (const button of pad.querySelectorAll("button")) {
    button.addEventListener("pointerdown", (event) => {
      event.preventDefault();
      button.setPointerCapture(event.pointerId);
      pointers.set(event.pointerId, button.dataset.move);
      schedule();
    });
    button.addEventListener("lostpointercapture", (event) => { pointers.delete(event.pointerId); });
  }

  if (viewer.requestFullscreen) {
    fullButton.hidden = false;
    fullButton.addEventListener("click", async () => {
      try {
        if (document.fullscreenElement === viewer) await document.exitFullscreen();
        else await viewer.requestFullscreen();
        canvas.focus({ preventScroll: true });
      } catch {
        help.textContent = "Full screen is unavailable. You can keep exploring here.";
      }
    });
    document.addEventListener("fullscreenchange", () => {
      const full = document.fullscreenElement === viewer;
      fullButton.setAttribute("aria-pressed", String(full));
      fullButton.textContent = full ? "Exit full screen" : "Full screen";
    });
  }

  new ResizeObserver(([{ contentRect: { width, height } }]) => {
    if (!width || !height) return;
    camera.aspect = width / height;
    // Keep the same horizontal field of view on narrow screens so the campus stays in frame.
    camera.fov = Math.min(83, Math.max(48, THREE.MathUtils.radToDeg(2 * Math.atan(.66 / camera.aspect))));
    camera.updateProjectionMatrix();
    renderer.setSize(width, height, false);
    schedule();
  }).observe(surface);
  modes.hidden = false;
  setWalk(false);
  showPlace("aerial");
  return () => canvas.focus({ preventScroll: true });
}
