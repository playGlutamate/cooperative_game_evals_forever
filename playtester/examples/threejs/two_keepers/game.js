import * as THREE from "three";

const renderer = new THREE.WebGLRenderer({ antialias: true });
document.body.prepend(renderer.domElement);
const scene = new THREE.Scene();
scene.background = new THREE.Color("#10131f");
const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 100);
camera.position.set(5, 11, 11);
camera.lookAt(5, 0, 3.2);
scene.add(new THREE.HemisphereLight("#dfe8ff", "#30283c", 2));
const lamplight = new THREE.PointLight("#ffd27a", 0, 30);
scene.add(lamplight);
const resize = () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
};
addEventListener("resize", resize);
resize();

const box = (color, [x, y], size, height) => {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(size, height, size), new THREE.MeshStandardMaterial({ color }));
  mesh.position.set(x, height / 2, y);
  scene.add(mesh);
  return mesh;
};
const COLORS = { red: "#ff6058", blue: "#58a0ff" };
const gates = {}, bodies = {};
let world = null;

function build({ map, keepers }) {
  map.forEach((row, y) => [...row].forEach((sign, x) => {
    if (sign !== "#") box("#2f3850", [x, y], 0.96, 0.1);
    if (sign === "#") box("#6d7590", [x, y], 1, 0.8);
    if (sign === "a" || sign === "b") box("#e8c25a", [x, y], 0.8, 0.16);
    if (sign === "A" || sign === "B") gates[sign] = box("#9a6b3f", [x, y], 0.9, 1.1);
    if (sign === "*") lamplight.position.copy(box("#fff0b8", [x, y], 0.4, 1).position).setY(2);
  }));
  for (const { name } of keepers) {
    bodies[name] = new THREE.Mesh(new THREE.ConeGeometry(0.35, 1, 24), new THREE.MeshStandardMaterial({ color: COLORS[name] }));
    bodies[name].name = name;
    scene.add(bodies[name]);
  }
}

const socket = new WebSocket(`ws://${location.host}`);
socket.onmessage = ({ data }) => {
  const first = !world;
  world = JSON.parse(data);
  if (first) build(world);
  for (const { name, at } of world.keepers) bodies[name].position.set(at[0], 0.6, at[1]);
  for (const [sign, isOpen] of Object.entries(world.open)) gates[sign].visible = !isOpen;
  document.getElementById("who").textContent = `You are ${world.keepers[world.you].name}. Arrow keys move you.`;
  document.getElementById("word").textContent = world.lit
    ? "The lamp is lit. You did it together."
    : "Reach the white lamp. A yellow plate holds a brown gate open while somebody stands on it.";
  lamplight.intensity = world.lit ? 60 : 0;
  if (world.lit) window.playtester?.won("The lamp is lit. You did it together.");
};
addEventListener("keydown", (event) => {
  const way = { ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right" }[event.key];
  if (way) socket.send(way);
});
renderer.setAnimationLoop(() => renderer.render(scene, camera));

window.playtester?.connect({
  about: "Two keepers must light the lamp together. A yellow plate holds a brown gate open while somebody stands on it.",
});
