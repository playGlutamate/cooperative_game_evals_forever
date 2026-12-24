import * as THREE from "three";

const NEEDED = 6, SECONDS = 45, ISLAND = 9;
const get = (id) => document.getElementById(id);

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setSize(innerWidth, innerHeight);
document.body.prepend(renderer.domElement);
const scene = new THREE.Scene();
scene.background = new THREE.Color("#0c1026");
const camera = new THREE.PerspectiveCamera(50, innerWidth / innerHeight, 0.1, 100);
scene.add(new THREE.HemisphereLight("#cfe0ff", "#332244", 1.6));
const sun = new THREE.DirectionalLight("#ffe2b0", 2.2);
sun.position.set(6, 12, 4);
scene.add(sun);

const island = new THREE.Mesh(new THREE.CylinderGeometry(ISLAND, ISLAND - 2, 1.5, 48), new THREE.MeshStandardMaterial({ color: "#4d8b57" }));
island.position.y = -0.75;
scene.add(island);
const ball = new THREE.Mesh(new THREE.IcosahedronGeometry(0.6, 2), new THREE.MeshStandardMaterial({ color: "#ff7a59", flatShading: true }));
ball.name = "ball";
scene.add(ball);
const comet = new THREE.Mesh(new THREE.OctahedronGeometry(0.5), new THREE.MeshStandardMaterial({ color: "#ffe680", emissive: "#ffb300" }));
comet.name = "comet";
scene.add(comet);

const keys = new Set();
addEventListener("keydown", (event) => keys.add(event.code));
addEventListener("keyup", (event) => keys.delete(event.code));
addEventListener("resize", () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});

const speed = new THREE.Vector3();
let playing = false, gathered = 0, left = SECONDS;

function placeComet() {
  const angle = Math.random() * Math.PI * 2, far = 2 + Math.random() * (ISLAND - 3.5);
  comet.position.set(Math.cos(angle) * far, 0.7, Math.sin(angle) * far);
}
function begin() {
  ball.position.set(0, 0.6, 0);
  speed.set(0, 0, 0);
  [playing, gathered, left] = [true, 0, SECONDS];
  placeComet();
  get("menu").hidden = true;
  window.playtester?.playing();
}
function end(text, won) {
  playing = false;
  get("title").textContent = won ? "You won" : "It is over";
  get("hint").textContent = text;
  get("start").textContent = "Again";
  get("menu").hidden = false;
  if (won) window.playtester?.won(text);
  else window.playtester?.lost(text);
}
get("start").addEventListener("click", begin);

const clock = new THREE.Clock();
renderer.setAnimationLoop(() => {
  const step = Math.min(clock.getDelta(), 0.05);
  comet.rotation.y += step * 3;
  if (playing) {
    const push = 14 * step;
    if (keys.has("ArrowLeft")) speed.x -= push;
    if (keys.has("ArrowRight")) speed.x += push;
    if (keys.has("ArrowUp")) speed.z -= push;
    if (keys.has("ArrowDown")) speed.z += push;
    speed.multiplyScalar(Math.exp(-1.2 * step));
    ball.position.addScaledVector(speed, step);
    ball.rotation.z -= speed.x * step;
    ball.rotation.x += speed.z * step;
    left -= step;
    if (ball.position.distanceTo(comet.position) < 1.1) {
      gathered++;
      window.playtester?.event("You gathered a comet.");
      placeComet();
    }
    if (gathered >= NEEDED) end("The garden glows. You gathered every comet.", true);
    else if (Math.hypot(ball.position.x, ball.position.z) > ISLAND) end("You rolled off the island.", false);
    else if (left <= 0) end("The comets have burnt out.", false);
  }
  camera.position.set(ball.position.x * 0.5, 11, ball.position.z * 0.5 + 12);
  camera.lookAt(ball.position.x * 0.5, 0, ball.position.z * 0.5);
  get("score").textContent = `Comets: ${gathered} of ${NEEDED}`;
  get("time").textContent = `${Math.ceil(left)} s`;
  renderer.render(scene, camera);
});

// All that an agent needs to know beside the picture. For your players, `window.playtester` does not exist.
window.playtester?.connect({
  about: `Roll the ball with the arrow keys. Gather ${NEEDED} comets in ${SECONDS} seconds, and do not fall off the island.`,
  state: () => ({ gathered, left, speed: speed.length() }),
});
