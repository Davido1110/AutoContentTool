// Cảnh 3D. Mọi thứ trên màn hình là hàm thuần của thời gian t (giây):
// HyperFrames tua từng khung, có thể không theo thứ tự, nên không dùng rAF, đồng hồ hay Math.random.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const W = 1080;
const H = 1920;

// --- keyframe ---------------------------------------------------------------
const ease = {
  linear: (x) => x,
  inOut: (x) => (x < 0.5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2),
  out: (x) => 1 - (1 - x) ** 4,
  in: (x) => x ** 3,
};
/** keys: [[t, giá trị, ease để đi TỚI giá trị này], ...] */
const track = (keys) => (t) => {
  if (t <= keys[0][0]) return keys[0][1];
  for (let i = 1; i < keys.length; i++) {
    const [t1, v1, e = "inOut"] = keys[i];
    if (t < t1) {
      const [t0, v0] = keys[i - 1];
      return v0 + (v1 - v0) * ease[e]((t - t0) / (t1 - t0));
    }
  }
  return keys.at(-1)[1];
};

// --- kịch bản ---------------------------------------------------------------
// Các mốc này khớp với data-start của chữ trong index.html.
const OPEN = 1.9; //   túi ngả xuống và bung lớp
const A = 4.3; //      nắp + khoá
const B = 6.6; //      ngăn trước
const C = 8.9; //      lót trong
const CLOSE = 11.2; //  ráp lại
const STAND = 12; // đứng yên

// Độ cao mỗi lớp khi bung (theo trục trước-sau của túi), và lúc nó bay khỏi khung để lộ lớp dưới.
const LAYERS = {
  back: { gap: 0 },
  gusset: { gap: 0.85 },
  lining: { gap: 1.85 },
  front: { gap: 2.7, leave: C },
  pocket: { gap: 3.4, leave: C },
  flap: { gap: 4.8, leave: B },
  handle: { gap: 5.35, leave: B },
};
Object.values(LAYERS).forEach((l, i) => {
  const d = i * 0.045;
  l.z = track([
    [OPEN + 0.25 + d, 0],
    [OPEN + 1.15 + d, l.gap, "out"],
    [CLOSE + d * 0.6, l.gap],
    [CLOSE + 0.5 + d * 0.6, 0],
  ]);
  l.away = l.leave
    ? track([[l.leave - 0.15 + d * 0.3, 0], [l.leave + 0.4 + d * 0.3, 1, "in"], [CLOSE - 0.1, 1], [CLOSE + 0.35, 0, "out"]])
    : () => 0;
});

const lay = track([[OPEN, 0], [OPEN + 0.75, 1], [CLOSE + 0.25, 1], [STAND, 0]]);
const cam = {
  y: track([[0, 1.2], [OPEN, 1.3], [OPEN + 1.2, 2.8], [A - 0.3, 2.8], [A + 0.35, 5.4], [B - 0.2, 5.4], [B + 0.45, 3.9], [C - 0.2, 3.9], [C + 0.45, 2.2], [CLOSE, 2.2], [STAND, 1.5]]),
  z: track([[0, 0.55], [OPEN, 0.2], [OPEN + 1.2, -1.2], [CLOSE, -1.2], [STAND, 0]]),
  yaw: track([[0, 26], [OPEN, 15, "linear"], [OPEN + 1.2, 32], [A - 0.3, 36, "linear"], [A + 0.35, 20], [B - 0.2, 17, "linear"], [B + 0.45, -16], [C - 0.2, -19, "linear"], [C + 0.45, 22], [CLOSE, 26, "linear"], [STAND, -27], [14.8, -23, "linear"]]),
  pitch: track([[0, 7], [OPEN, 9], [OPEN + 1.2, 24], [A - 0.3, 24], [A + 0.35, 47], [CLOSE, 47], [STAND, 9]]),
  dist: track([[0, 10.5], [OPEN, 14.5], [OPEN + 1.2, 31], [A - 0.3, 31], [A + 0.35, 17.5], [B - 0.2, 17.5], [B + 0.45, 15.5], [C - 0.2, 15.5], [C + 0.45, 17], [CLOSE, 17], [STAND, 22]]),
  drop: track([[0, -630], [OPEN, -540], [OPEN + 1.2, 170], [A - 0.3, 170], [A + 0.35, 130], [B - 0.2, 130], [B + 0.45, 60], [CLOSE, 60], [STAND, 110]]),
};

// --- dựng cảnh ---------------------------------------------------------------
const canvas = document.getElementById("stage");
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1);
renderer.setSize(W, H, false);
renderer.setClearColor(0x000000, 0); // màu nền là #ground trong index.html
renderer.toneMapping = THREE.NeutralToneMapping;
renderer.toneMappingExposure = 0.92;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(24, W / H, 1, 90);

// studio: hộp tối với ba dải đèn mềm, chỉ để tạo phản chiếu trên đồng và da
{
  const room = new THREE.Scene();
  room.background = new THREE.Color(0x4d483f);
  const strip = (color, power, w, h, x, y, z) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(power), side: THREE.DoubleSide }));
    m.position.set(x, y, z);
    m.lookAt(0, 0, 0);
    room.add(m);
  };
  strip(0xfff0d8, 9, 5, 9, -8, 5, 5);
  strip(0xdfeaff, 5, 2.5, 10, 9, 3, -3);
  strip(0xffffff, 5, 10, 4, 0, 10, 0);
  scene.environment = new THREE.PMREMGenerator(renderer).fromScene(room, 0.03).texture;
  scene.environmentIntensity = 0.55;
}

const key = new THREE.DirectionalLight(0xffeed6, 3.4);
key.castShadow = true;
key.shadow.mapSize.set(2048, 2048);
key.shadow.radius = 5;
key.shadow.bias = -0.0004;
key.shadow.normalBias = 0.025;
Object.assign(key.shadow.camera, { left: -6, right: 6, top: 6, bottom: -6, near: 1, far: 40 });
const rim = new THREE.DirectionalLight(0xcfe3ff, 1.3);
rim.position.set(6, 5, -7);
scene.add(key, key.target, rim);

const floor = new THREE.Mesh(new THREE.PlaneGeometry(80, 80), new THREE.ShadowMaterial({ color: 0x0d1f17, opacity: 0.5 }));
floor.rotation.x = -Math.PI / 2;
floor.receiveShadow = true;
scene.add(floor);

const bag = new THREE.Group();
scene.add(bag);
const parts = {};

async function load() {
  const [gltf, grain] = await Promise.all([
    new GLTFLoader().loadAsync("assets/bag.glb"),
    new THREE.TextureLoader().loadAsync("assets/grain-normal.png"),
  ]);
  grain.wrapS = grain.wrapT = THREE.RepeatWrapping;
  grain.repeat.set(0.9, 0.9);
  grain.anisotropy = 8;

  const color = window.__hyperframes?.getVariables?.().leather;
  const materials = {
    leather: new THREE.MeshPhysicalMaterial({ color: color || "#8c5433", roughness: 0.52, normalMap: grain, normalScale: new THREE.Vector2(0.55, 0.55), clearcoat: 0.18, clearcoatRoughness: 0.45 }),
    edge: new THREE.MeshStandardMaterial({ color: "#4a2413", roughness: 0.42 }),
    thread: new THREE.MeshStandardMaterial({ color: "#e9cf9c", roughness: 0.8 }),
    brass: new THREE.MeshStandardMaterial({ color: "#e6bd74", roughness: 0.3, metalness: 1 }),
    lining: new THREE.MeshStandardMaterial({ color: "#d8c48c", roughness: 0.92, side: THREE.DoubleSide }),
  };
  gltf.scene.traverse((o) => {
    if (!o.isMesh) return;
    o.material = materials[o.material.name] ?? o.material;
    o.castShadow = o.receiveShadow = true;
    o.frustumCulled = false;
  });
  for (const name of Object.keys(LAYERS)) {
    parts[name] = gltf.scene.getObjectByName(name);
    if (!parts[name]) throw new Error(`bag.glb thiếu lớp "${name}"`);
    bag.add(parts[name]);
  }
  await renderer.compileAsync(scene, camera);
}

const rad = THREE.MathUtils.degToRad;
function draw(t) {
  if (!parts.flap) return;
  const k = lay(t);
  bag.rotation.x = (-Math.PI / 2) * k;
  bag.position.y = 0.53 * k; // nằm trên lưng túi
  for (const [name, l] of Object.entries(LAYERS)) {
    const away = l.away(t);
    parts[name].position.set(0, 6.5 * away, l.z(t) + 5 * away);
  }

  const [y, z, yaw, pitch, d] = [cam.y(t), cam.z(t), rad(cam.yaw(t)), rad(cam.pitch(t)), cam.dist(t)];
  camera.position.set(Math.sin(yaw) * Math.cos(pitch) * d, y + Math.sin(pitch) * d, z + Math.cos(yaw) * Math.cos(pitch) * d);
  camera.lookAt(0, y, z);
  camera.setViewOffset(W, H, 0, -cam.drop(t), W, H);

  // đèn chính đi theo chủ thể để bóng luôn nét
  key.target.position.set(0, y * 0.8, z);
  key.position.set(-6, y * 0.8 + 13, z + 7.5);
  renderer.render(scene, camera);
}

let now = 0;
window.__hf = window.__hf || {};
window.__hf.buildReady = window.__hf.buildReady || {};
window.__hf.buildReady.bag = load().then(() => draw(now));
window.addEventListener("hf-seek", (e) => draw((now = e.detail.time)));
