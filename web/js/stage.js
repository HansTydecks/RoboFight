import * as T from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { sfx } from "./sound.js";

const pi = Math.PI,
  ink = 0x172842,
  steel = 0x465b78,
  ice = 0xeaffff,
  cyan = 0x36faff,
  gold = 0xffb019,
  red = 0xff4266;
let renderer,
  low = (navigator.deviceMemory || 8) <= 3,
  stop,
  cache = new Map();
function reuse(key, make) {
  if (!cache.has(key)) cache.set(key, make());
  return cache.get(key);
}
function group(parent, x = 0, y = 0, z = 0) {
  const g = new T.Group();
  g.position.set(x, y, z);
  parent.add(g);
  return g;
}
function mesh(g, geo, c, x, y, z, glow = false) {
  let mat =
    typeof c === "object"
      ? c
      : reuse("mat" + c + glow, () =>
          glow
            ? new T.MeshBasicMaterial({ color: c })
            : new T.MeshStandardMaterial({
                color: c,
                roughness: 0.36,
                metalness: 0.14,
              }),
        );
  let m = new T.Mesh(geo, mat);
  m.position.set(x, y, z);
  g.add(m);
  m.castShadow = !glow;
  m.receiveShadow = true;
  return m;
}
function box(g, c, x, y, z, w, h, d, r = 0, glow = false) {
  let m = mesh(
    g,
    reuse("box" + [w, h, d, r, low], () =>
      r
        ? new RoundedBoxGeometry(w, h, d, low ? 1 : 2, r)
        : new T.BoxGeometry(w, h, d),
    ),
    c,
    x,
    y,
    z,
    glow,
  );
  return m;
}
function drum(g, c, x, y, z, r, h, glow = false) {
  return mesh(
    g,
    reuse(
      "d" + [r, h, low],
      () => new T.CylinderGeometry(r, r, h, low ? 12 : 28),
    ),
    c,
    x,
    y,
    z,
    glow,
  );
}
function ball(g, c, x, y, z, r, glow = false) {
  return mesh(
    g,
    reuse(
      "s" + [r, low],
      () => new T.SphereGeometry(r, low ? 10 : 24, low ? 8 : 16),
    ),
    c,
    x,
    y,
    z,
    glow,
  );
}
function ring(g, c, x, y, z, r, t) {
  let m = mesh(
    g,
    reuse("ring" + [r, t], () => new T.TorusGeometry(r, t, 6, 56)),
    c,
    x,
    y,
    z,
    true,
  );
  m.rotation.x = pi / 2;
  return m;
}
function gem(g, c, x, y, z, size) {
  return mesh(
    g,
    reuse("gem" + size, () => new T.OctahedronGeometry(size)),
    c,
    x,
    y,
    z,
  );
}
function glass(c, opacity) {
  return reuse(
    "glass" + [c, opacity],
    () =>
      new T.MeshBasicMaterial({
        color: c,
        transparent: true,
        opacity,
        depthWrite: false,
      }),
  );
}
// Consolidate repeated scenery into one GPU draw per geometry and paint.
function batch(g) {
  g.updateMatrixWorld(true);
  const buckets = {};
  g.traverse((o) => {
    if (o.isMesh) (buckets[o.geometry.id + "." + o.material.id] ??= []).push(o);
  });
  for (const items of Object.values(buckets)) {
    if (items.length < 2) continue;
    const m = new T.InstancedMesh(
      items[0].geometry,
      items[0].material,
      items.length,
    );
    items.forEach((v, i) => {
      m.setMatrixAt(i, v.matrixWorld);
      v.removeFromParent();
    });
    m.castShadow = items[0].castShadow;
    m.receiveShadow = true;
    g.add(m);
  }
}
function robot(parent, d, cat, team) {
  const parts = d.parts || {},
    model = d.model,
    atlas = model === "atlas",
    nova = model === "nova",
    io = model === "io";
  const paint = cat.skins[d.skin]?.[1] || cat.robots[model][1],
    led = parts.eyes ? gold : team ? 0xff6480 : cyan;
  const root = group(parent),
    body = group(root),
    head = group(body, 0, 1.42, 0);
  const arms = [],
    feet = [],
    eyes = [];
  drum(root, glass(0x00102b, 0.38), 0, 0.016, 0, 0.68, 0.012);
  ring(root, team ? red : cyan, 0, 0.04, 0, 0.71, 0.032);
  const shield = ball(root, glass(0x29daff, 0.27), 0, 1, 0, 1.2);
  box(body, ink, 0, 0.8, 0, 0.92, 0.78, 0.72, 0.23);
  box(body, paint, 0, 0.84, 0.05, 1.04, 0.59, 0.77, 0.17);
  box(body, steel, 0, 0.87, -0.4, 0.74, 0.5, 0.29, 0.12);
  box(body, ink, 0, 0.85, 0.44, 0.55, 0.31, 0.095, 0.07);
  for (let i = -1; i <= 1; i++)
    box(
      body,
      led,
      i * 0.12,
      0.85,
      0.498,
      0.065,
      0.16,
      0.03,
      0.01,
      true,
    ).rotation.z = -0.2;
  box(head, paint, 0, 0.06, 0, 1.45, 0.99, 1.11, 0.34);
  box(head, steel, 0, 0.018, 0.294, 1.39, 0.81, 0.68, 0.28);
  box(head, 0x051127, 0, 0.03, 0.34, 1.32, 0.74, 0.67, 0.26);
  box(head, ice, 0, 0.54, 0, 0.19, 0.035, 0.59, 0.016);
  for (let s of [-1, 1]) {
    const eye = box(
      head,
      led,
      s * 0.263,
      0.055,
      0.68,
      io ? 0.19 : 0.137,
      0.284,
      0.064,
      0.061,
      true,
    );
    eyes.push(eye);
    if (atlas) eye.rotation.z = s * 0.32;
    box(head, 0x345570, s * 0.428, -0.119, 0.64, 0.12, 0.038, 0.045, 0.015);
    drum(head, ink, s * 0.697, 0.025, 0, 0.264, 0.17).rotation.z = pi / 2;
    drum(head, paint, s * 0.799, 0.025, 0, 0.194, 0.073).rotation.z = pi / 2;
    drum(head, led, s * 0.839, 0.025, 0, 0.096, 0.018, true).rotation.z =
      pi / 2;
    const arm = group(body, s * 0.62, 1.03, 0);
    arms.push(arm);
    ball(arm, steel, 0, -0.08, 0, 0.19);
    box(
      arm,
      paint,
      s * 0.045,
      -0.06,
      0,
      atlas ? 0.54 : 0.34,
      atlas ? 0.52 : 0.32,
      0.52,
      0.11,
    );
    box(arm, ink, s * 0.061, -0.389, 0.03, 0.35, 0.37, 0.45, 0.12);
    box(arm, paint, s * 0.064, -0.36, 0.06, 0.37, 0.23, 0.47, 0.074);
    drum(arm, steel, s * 0.061, -0.4, 0.27, 0.15, 0.13).rotation.x = pi / 2;
    drum(arm, led, s * 0.061, -0.4, 0.342, 0.085, 0.025, true).rotation.x =
      pi / 2;
    const foot = group(body, s * 0.294, 0.295, 0);
    feet.push(foot);
    if (parts.body === "shell")
      box(arm, steel, 0, 0.12, 0, 0.56, 0.26, 0.66, 0.08);
    if (parts.body === "sport")
      box(body, paint, s * 0.58, 0.92, -0.5, 0.7, 0.1, 0.31, 0.03).rotation.z =
        s * 0.48;
    if (parts.weapon) {
      drum(arm, ink, 0, -0.4, 0.42, 0.22, 0.52).rotation.x = pi / 2;
      drum(arm, 0xff6699, 0, -0.4, 0.69, 0.15, 0.06, true).rotation.x = pi / 2;
    }
    if (parts.battery) drum(body, gold, s * 0.36, 1, -0.65, 0.16, 0.85);
    if (parts.drive === "tracks") {
      box(foot, ink, s * 0.18, -0.045, 0, 0.45, 0.48, 1.28, 0.17);
      for (let j = -1; j < 2; j++)
        drum(foot, paint, s * 0.41, -0.04, j * 0.38, 0.15, 0.06).rotation.z =
          pi / 2;
    } else if (parts.drive === "jet") {
      drum(foot, steel, s * 0.12, 0.02, 0, 0.25, 0.32);
      ring(foot, cyan, s * 0.12, -0.14, 0, 0.21, 0.05);
    } else if (nova || atlas) {
      for (let side of [-1, 1]) {
        drum(foot, ink, s * 0.16, 0.01, side * 0.26, 0.295, 0.36).rotation.z =
          pi / 2;
        drum(
          foot,
          paint,
          s * 0.35,
          0.01,
          side * 0.26,
          0.164,
          0.035,
        ).rotation.z = pi / 2;
      }
    } else if (!io) {
      drum(foot, steel, 0, 0.11, 0, 0.14, 0.32);
      box(foot, ink, 0, -0.087, 0.06, 0.47, 0.33, 0.68, 0.107);
      box(foot, paint, 0, -0.041, 0.095, 0.48, 0.23, 0.64, 0.091);
    } else ring(foot, led, 0, 0.04, 0, 0.174, 0.062);
    if (d.hat === "ears" || nova) {
      const ear = box(
        head,
        paint,
        s * 0.51,
        0.61,
        -0.17,
        0.23,
        0.61,
        0.27,
        0.087,
      );
      ear.rotation.z = -s * 0.32;
      box(
        head,
        ink,
        s * 0.51,
        0.61,
        -0.03,
        0.11,
        0.46,
        0.045,
        0.02,
      ).rotation.z = -s * 0.32;
    }
  }
  if (!d.hat && !nova) {
    drum(head, steel, 0.39, 0.66, -0.155, 0.035, 0.41);
    ball(head, led, 0.39, 0.88, -0.155, 0.103, true);
  }
  if (d.hat === "halo" || io) ring(head, gold, 0, 0.83, 0, 0.48, 0.053);
  if (d.hat === "crown") {
    drum(head, gold, 0, 0.61, 0, 0.44, 0.21);
    for (let i = 0; i < 6; i++)
      gem(
        head,
        gold,
        Math.cos((i * pi) / 3) * 0.365,
        0.738,
        Math.sin((i * pi) / 3) * 0.365,
        0.164,
      );
  }
  if (parts.head) {
    drum(head, ink, 0, 0.77, 0, 0.046, 0.53);
    const dish = group(head, 0, 1.02, 0);
    dish.rotation.x = 0.93;
    drum(dish, steel, 0, 0, 0, 0.35, 0.08);
    drum(dish, led, 0, 0.05, 0, 0.25, 0.045, true);
  }
  let boost = group(body, 0, 0.75, -0.53);
  for (let i of [-1, 1])
    gem(
      boost,
      parts.trail ? 0xc07cff : cyan,
      i * 0.18,
      0,
      -0.21,
      0.17,
    ).scale.z = 3;
  head.scale.setScalar(atlas ? 0.88 : 1);
  return {
    root,
    pose(t, moving, protect, turbo, hit) {
      const wave = Math.sin(t * 13) * (moving ? 1 : 0);
      body.position.y = io
        ? 0.14 + 0.08 * Math.sin(t * 4)
        : 0.035 + 0.03 * Math.sin(t * 3) + 0.052 * Math.abs(wave);
      head.rotation.y = 0.095 * Math.sin(t * 2);
      head.rotation.z = hit ? 0.16 : 0.033 * Math.cos(t * 2);
      eyes.forEach((e) => (e.scale.y = t % 3.8 < 0.12 ? 0.15 : 1));
      arms.forEach(
        (arm, i) =>
          (arm.rotation.x = hit ? -1.35 : -0.21 + wave * (i ? -0.55 : 0.55)),
      );
      if (!nova && !atlas)
        feet.forEach(
          (foot, i) => (foot.position.z = (i ? 1 : -1) * 0.178 * wave),
        );
      shield.visible = !!protect;
      boost.visible = !!turbo || (!!parts.trail && (moving || !team));
    },
  };
}

function platform(g, x, z, palette) {
  box(g, ink, x, -0.32, z, 0.988, 0.55, 0.988, 0.082);
  box(g, palette, x, -0.083, z, 0.973, 0.164, 0.973, 0.052);
  for (let s of [-1, 1])
    box(g, ice, x + s * 0.35, 0.004, z + 0.358, 0.076, 0.01, 0.054);
}
function tower(g, x, y, z, paint) {
  drum(g, ink, x, y - 3, z, 0.72, 5.9);
  drum(g, steel, x, y - 0.62, z, 0.81, 1);
  drum(g, paint, x, y - 0.36, z, 0.83, 0.44);
  drum(g, ink, x, y - 0.02, z, 0.89, 0.24);
  ring(g, cyan, x, y + 0.108, z, 0.72, 0.04);
  drum(g, steel, x, y + 0.072, z, 0.48, 0.18);
  for (let i = 0; i < 6; i++) {
    const a = (i * pi) / 3;
    box(
      g,
      ink,
      x + 0.27 * Math.cos(a),
      y + 0.17,
      z + 0.27 * Math.sin(a),
      0.31,
      0.04,
      0.109,
    ).rotation.y = -a + 0.31;
  }
}
function scenery(g, x, z, paint) {
  for (let i = -5; i < 6; i++) {
    const px = x + i * 2.7;
    for (let side of [-1, 1]) {
      const pz = z + side * (5.2 + Math.cos(i) * 1.5);
      tower(g, px, -1.7 + Math.sin(i * 37), pz, paint);
      box(g, steel, px, -3.6, pz, 2.4, 2.6, 2.46, 0.13);
      if (!low)
        for (let k = 0; k < 4; k++)
          box(
            g,
            cyan,
            px - 0.78 + k * 0.45,
            -2.62,
            pz + 1.24,
            0.21,
            0.17,
            0.025,
            0,
            true,
          );
    }
  }
}

export function closeStage() {
  stop?.();
  stop = null;
}
export function stage(
  host,
  r,
  cat,
  { onFrame = () => {}, done = () => {}, play = false } = {},
) {
  closeStage();
  try {
    renderer ??= new T.WebGLRenderer({
      antialias: !low,
      alpha: false,
      powerPreference: "high-performance",
    });
  } catch {
    host.textContent =
      "Für die 3D-Welt brauchst du WebGL 2. Aktiviere die Grafikbeschleunigung im Browser.";
    return null;
  }
  host.replaceChildren(renderer.domElement);
  const story = r.mode === "story",
    garage = r.mode === "garage",
    scene = new T.Scene(),
    camera = new T.OrthographicCamera(-1, 1, 1, -1, 0.1, 120);
  const decor = group(scene),
    frames = r.frames,
    last = frames.length - 1,
    first = frames[0],
    origin = first.bots[0],
    theme = (r.arena ?? r.stage ?? 0) % 3;
  const paint = [0x159fae, 0x849cff, 0xc357cd][theme];
  const focus = new T.Vector3(),
    sun = new T.DirectionalLight(0xffefd4, 2.48);
  scene.background = new T.Color(
    garage ? 0x162e54 : [0x186587, 0x647cad, 0x473976][theme],
  );
  scene.fog = new T.FogExp2(scene.background, garage ? 0 : 0.009);
  scene.add(new T.HemisphereLight(0xdffaff, 0x9194bf, 1.98), sun, sun.target);
  const rim = new T.DirectionalLight(0x5efaff, 2);
  rim.position.set(1, 3, -4);
  scene.add(rim);
  sun.castShadow = true;
  sun.shadow.mapSize.set(1024, 1024);
  Object.assign(sun.shadow.camera, {
    left: -13,
    right: 13,
    top: 13,
    bottom: -13,
    near: 0.1,
    far: 60,
  });
  sun.shadow.normalBias = 0.027;
  const bots = r.designs.map((d, i) => robot(scene, d, cat, i % 2));
  const bars =
    story || garage
      ? []
      : bots.map((b, i) => {
          const g = group(scene);
          box(g, ink, 0, 0, 0, 1.51, 0.154, 0.059, 0.03);
          const hp = box(
            g,
            i % 2 ? red : cyan,
            0,
            0.005,
            0.046,
            1.38,
            0.086,
            0.055,
            0,
            true,
          );
          return { g, hp };
        });
  const sparks =
    story || garage
      ? []
      : Array.from({ length: low ? 8 : 28 }, (_, i) => ({
          m: box(
            scene,
            i % 2 ? gold : ice,
            0,
            0,
            0,
            0.095,
            0.095,
            0.095,
            0,
            true,
          ),
          life: 0,
        }));
  let sparkIndex = 0;
  let prize,
    gate,
    storm,
    charge,
    zone,
    gems = [],
    lasers = [],
    targets = [],
    danger,
    clock = 0,
    previous = -1;
  let spin = 0;
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  host.onpointermove = null;
  host.onpointerdown = null;
  if (garage) {
    host.onpointerdown = (ev) => host.setPointerCapture(ev.pointerId);
    host.onpointermove = (ev) => {
      if (host.hasPointerCapture(ev.pointerId)) spin += ev.movementX * 0.015;
    };
    for (let s of [-1, 1]) {
      for (let j = 0; j < 12; j++) {
        const x = s * (1.15 + j * 0.62),
          h = 1.6 + Math.sin(j * 4) * 0.64;
        box(decor, 0x102343, x, 0, -3, 0.58, h * 2, 0.68, 0.055);
        box(
          decor,
          j % 3 ? paint : gold,
          x,
          h - 0.14,
          -2.64,
          0.36,
          0.045,
          0.02,
          0,
          true,
        );
        for (let n = 0; n < 3; n++)
          box(
            decor,
            paint,
            x,
            h - 0.4 - n * 0.23,
            -2.64,
            0.07,
            0.07,
            0.03,
            0,
            true,
          );
      }
      box(
        decor,
        paint,
        s * 2.35,
        0.8,
        -1.7,
        0.08,
        4,
        0.08,
        0,
        true,
      ).rotation.z = -s * 0.32;
    }
    drum(decor, ink, 0, -0.34, 0, 1.86, 0.62);
    drum(decor, steel, 0, -0.065, 0, 1.69, 0.105);
    for (let i = 0; i < 3; i++)
      ring(decor, i === 1 ? cyan : ink, 0, 0.003, 0, 1.37 + i * 0.108, 0.028);
    for (let i = 0; i < 18; i++) {
      const a = (i * pi) / 9;
      box(
        decor,
        i % 3 ? steel : cyan,
        Math.cos(a) * 3,
        -0.67,
        Math.sin(a) * 3,
        0.45,
        1.4,
        0.51,
        0.06,
      );
    }
  } else if (story) {
    for (let [x, z] of r.cells) {
      if (
        Math.abs(x - origin[0]) > 12 &&
        !frames.some((f) => Math.abs(f.bots[0][0] - x) < 8)
      )
        continue;
      platform(decor, x, z, (x + z) % 2 ? 0xabc8d5 : 0xc2dce7);
      box(decor, paint, x, -0.22, z, 0.995, 0.093, 0.995);
      if (x % 3 === 0) drum(decor, steel, x, -2, z, 0.305, 3.8);
    }
    scenery(decor, origin[0] + 2, 0, paint);
    if (r.stage === 0) {
      for (let j = 0; j < 14; j++) {
        const x = (j % 7) * 1.12 - 2,
          z = j < 7 ? -1.65 : 2.5;
        const heap = group(decor, x, -0.89 + Math.sin(j) * 0.29, z);
        heap.rotation.y = j * 0.6;
        box(heap, j % 2 ? 0xa64e25 : 0xcc7733, 0, 0, 0, 0.91, 0.85, 0.85, 0.07);
        for (let l of [-1, 1])
          box(heap, ink, l * 0.32, 0, 0, 0.07, 0.87, 0.89, 0.02);
        drum(heap, ink, 0, 0.56, 0, 0.35, 0.27);
        drum(heap, steel, 0, 0.71, 0, 0.17, 0.04);
        if (j % 3 === 0)
          box(heap, gold, 0, 0.16, 0.45, 0.3, 0.07, 0.04, 0, true);
      }
    }
    for (let x = -6; x < 88; x += 3) {
      if (!low || Math.abs(x - origin[0]) < 12) {
        box(decor, 0x3287a3, x, -5.27, 0, 3.01, 0.22, 14);
        box(decor, 0x7ce5ff, x, -5.13, Math.sin(x) * 2, 1.2, 0.03, 0.098);
      }
    }
    gems = (first.chips || []).map(([x, z]) => {
      const coin = group(scene, x, 0.29, z);
      drum(coin, gold, 0, 0, 0, 0.181, 0.088).rotation.x = pi / 2;
      box(coin, ice, 0, 0, 0.049, 0.056, 0.184, 0.014, 0, true);
      return coin;
    });
    const [gx, gz] = r.goal;
    // Place rail lights along the edge where no path continues.
    const path = new Set(r.cells.map((p) => p.join()));
    for (const [x, z] of r.cells) {
      if (Math.abs(x - origin[0]) > 13) continue;
      for (const sign of [-1, 1]) {
        if (path.has([x, z + sign].join())) continue;
        box(decor, ink, x, 0.004, z + sign * 0.435, 0.85, 0.042, 0.084, 0.013);
        box(
          decor,
          cyan,
          x,
          0.027,
          z + sign * 0.435,
          0.55,
          0.013,
          0.041,
          0,
          true,
        );
      }
      if (x % 4 === 0) {
        for (let side of [-1, 1]) {
          drum(decor, paint, x, -1.34, z + side * 0.35, 0.105, 1.69);
          ring(decor, gold, x, -0.945, z + side * 0.35, 0.123, 0.021);
        }
      }
    }
    ring(decor, gold, gx, 0.044, gz, 0.403, 0.043);
    prize = group(scene, gx, 0.66, gz);
    gem(prize, gold, 0, 0, 0, 0.33).scale.y = 1.38;
    ring(prize, ice, 0, 0, 0, 0.421, 0.016);
    drum(decor, glass(0xffe055, 0.18), gx, 1.05, gz, 0.3, 2.07);
  } else {
    box(decor, ink, 9, -0.64, 6, 19.1, 1, 13.07, 0.29);
    for (let x = 0; x < 18; x++)
      for (let z = 0; z < 12; z++) {
        box(
          decor,
          (x + z) % 2
            ? [0x447897, 0x768cc3, 0x685496][theme]
            : [0x4d83a0, 0x8199cc, 0x745da5][theme],
          x + 0.5,
          -0.076,
          z + 0.5,
          0.98,
          0.15,
          0.98,
        );
      }
    for (let s of [-1, 1]) {
      const c = s === 1 ? red : cyan;
      for (let z = 0; z < 12; z++) {
        box(decor, ink, 9 + s * 9.2, 0.165, z + 0.5, 0.44, 0.49, 0.95, 0.08);
        box(
          decor,
          c,
          9 + s * 9.2,
          0.42,
          z + 0.5,
          0.19,
          0.04,
          0.65,
          0.015,
          true,
        );
      }
      for (let x = 0; x < 18; x++) {
        box(
          decor,
          steel,
          x + 0.5,
          0.067,
          6 + s * 6.2,
          0.983,
          0.23,
          0.42,
          0.048,
        );
        box(
          decor,
          x % 3 ? ice : gold,
          x + 0.5,
          0.19,
          6 + s * 6.2,
          0.51,
          0.02,
          0.096,
        );
      }
      if (r.mode === "base") tower(decor, 9 + s * 8, 1, 6, c);
      for (let i of [-1, 1]) tower(decor, 9 + s * 10, 1, 6 + i * 5, paint);
    }
    for (const [x, z] of r.walls) tower(decor, x, 1.03, z, paint);
    gate = group(scene, 9, 0, 2);
    tower(gate, 0, 1.17, 0, gold);
    storm = group(scene);
    ring(storm, red, 0, 0.054, 0, 1.58, 0.054);
    drum(storm, glass(red, 0.3), 0, 0.05, 0, 1.58, 0.074);
    for (let i = 0; i < 5; i++)
      gem(
        storm,
        red,
        Math.sin(i * 1.257) * 1.19,
        0.33,
        Math.cos(i * 1.257) * 1.19,
        0.155,
      );
    charge = group(scene);
    ring(charge, 0x7aff8d, 0, 0.035, 0, 0.87, 0.049);
    for (let a of [0, pi / 2])
      box(
        charge,
        0x7aff8d,
        0,
        0.3,
        0,
        0.784,
        0.11,
        0.246,
        0.035,
        true,
      ).rotation.y = a;
    if (r.mode === "zone") {
      zone = ring(decor, gold, 9, 0.044, 6, 2, 0.076);
      drum(decor, glass(gold, 0.27), 9, 0.022, 6, 2, 0.03);
    }
    if (r.mode === "race")
      targets = r.track.map(([x, z]) =>
        ring(scene, gold, x, 0.051, z, 0.974, 0.074),
      );
    danger = ring(scene, red, 9, 0.08, 6, 1, 0.021);
    gems = first.gems.map(() => gem(scene, 0xff85fb, 0, 0.58, 0, 0.441));
    lasers = bots.map((_, i) =>
      box(scene, i % 2 ? red : cyan, 0, 0.68, 0, 0.092, 0.088, 1, 0, true),
    );
  }
  batch(decor);
  let width,
    height,
    raf,
    then = performance.now(),
    time = 0,
    speed = 1,
    bad = 0,
    running = play,
    finished = false;
  function resize() {
    width = host.clientWidth || 1;
    height = host.clientHeight || 1;
    const aspect = width / height;
    let h = garage
      ? Math.max(3.76, 3.8 / aspect)
      : story
        ? Math.max(5.2, 6.65 / aspect)
        : Math.max(12.58, 20.78 / aspect);
    Object.assign(camera, {
      left: (-h * aspect) / 2,
      right: (h * aspect) / 2,
      bottom: -h / 2,
      top: h / 2,
    });
    camera.updateProjectionMatrix();
    renderer.setPixelRatio(Math.min(devicePixelRatio, low ? 1 : 1.75));
    renderer.setSize(width, height, false);
    renderer.shadowMap.enabled = !low;
    renderer.shadowMap.type = T.PCFShadowMap;
  }
  const observer = new ResizeObserver(resize);
  observer.observe(host);
  resize();
  function frame(now) {
    const delta = Math.max(0, Math.min(0.1, (now - then) / 1000));
    then = now;
    time += delta;
    if (!low && delta > 0.041 && ++bad > 35) {
      low = true;
      resize();
    }
    if (running)
      clock = Math.min(last, clock + (delta * speed) / (story ? 0.32 : 0.125));
    const n = Math.floor(clock),
      f = frames[n],
      next = frames[Math.min(last, n + 1)],
      u = clock - n,
      mix = (a, b) => a + (b - a) * u;
    bots.forEach(({ root, pose }, i) => {
      const [x, z, a, hp, , shield, boost] = f.bots[i],
        b = next.bots[i];
      const diff = b[2] - a,
        angle = a + Math.atan2(Math.sin(diff), Math.cos(diff)) * u;
      root.visible = hp > 0;
      root.position.set(mix(x, b[0]), 0, mix(z, b[1]));
      root.rotation.y = garage
        ? spin - 0.34 + (calm ? 0 : 0.28 * Math.sin(time * 0.8))
        : pi / 2 - angle;
      root.scale.setScalar(
        garage ? 1 : story ? 0.63 : r.mode === "boss" && i === 1 ? 1.12 : 0.84,
      );
      if (
        !calm &&
        r.designs[i].parts?.gesture &&
        (garage || (finished && r.winner === i % 2))
      ) {
        root.position.y += Math.abs(Math.sin(time * 5)) * 0.14;
        root.rotation.z = Math.sin(time * 5) * 0.11;
      }
      if (bars[i]) {
        const { g, hp: meter } = bars[i];
        g.visible = root.visible;
        g.position.copy(root.position);
        g.position.y = 2.28;
        g.rotation.x = -1;
        meter.scale.x = hp / first.bots[i][3];
        meter.position.x = (meter.scale.x - 1) * 0.69;
      }
      pose(
        time,
        x !== b[0] || z !== b[1],
        shield,
        boost,
        f.events.some((e) => e[1] === i),
      );
    });
    if (story) {
      const pos = bots[0].root.position;
      focus.set(
        pos.x + Math.max(-2, Math.min(1.35, (r.goal[0] - pos.x) * 0.46)),
        0.03,
        pos.z * 0.72,
      );
      camera.position.copy(focus).add(new T.Vector3(7, 14, 15));
      gems.forEach((g, i) => {
        const was = g.visible;
        g.rotation.y = 3 * time + i;
        g.visible = f.chips.some(
          ([x, z]) => x === g.position.x && z === g.position.z,
        );
        if (was && !g.visible && running) sfx("coin");
      });
      prize.rotation.y = time * 2;
      prize.position.y = 0.69 + 0.118 * Math.sin(time * 3);
    } else if (garage) {
      focus.set(0, 1.06, 0);
      camera.position.set(0, 4.2, 10);
    } else {
      focus.set(9, 0.3, 6);
      camera.position.set(9, 24, 20);
      gate.position.z = mix(f.gate, next.gate);
      storm.position.set(f.storm[0], 0, f.storm[1]);
      storm.rotation.y = time * 2;
      charge.position.set(f.charge[0], 0, f.charge[1]);
      gems.forEach((g, i) => {
        g.position.set(
          f.gems[i][0],
          0.54 + 0.12 * Math.sin(time * 3 + i),
          f.gems[i][1],
        );
        g.rotation.y = time * 3;
      });
      targets.forEach((m, i) => (m.visible = i === f.score[0]));
      danger.visible = f.radius < 11;
      danger.scale.setScalar(f.radius);
      lasers.forEach((m) => (m.visible = false));
      for (let [, i, x, z] of f.events) {
        const l = lasers[i],
          p = bots[i].root.position;
        l.visible = true;
        l.position.set((x + p.x) / 2, 0.685, (z + p.z) / 2);
        l.scale.z = Math.hypot(x - p.x, z - p.z);
        l.rotation.y = Math.atan2(x - p.x, z - p.z);
        if (n !== previous && running) {
          sfx("laser");
          for (let j = 0; j < 7; j++) {
            let spark = sparks[sparkIndex++ % sparks.length];
            spark.m.position.set(x, 0.85, z);
            spark.v = new T.Vector3(
              2.6 * Math.cos(j * 2.7),
              2 + j * 0.4,
              2.6 * Math.sin(j * 2.7),
            );
            spark.life = 0.36;
          }
        }
      }
      for (const s of sparks) {
        s.m.visible = s.life > 0;
        if (s.m.visible) {
          s.life -= delta;
          s.v.y -= delta * 19;
          s.m.position.addScaledVector(s.v, delta);
          s.m.rotation.x += delta * 8;
          s.m.scale.setScalar(Math.max(0, s.life * 4));
        }
      }
    }
    sun.target.position.copy(focus);
    sun.position.copy(focus).add(new T.Vector3(-7, 15, 7));
    camera.lookAt(focus);
    if (previous !== n) {
      onFrame(f, n);
      previous = n;
    }
    renderer.render(scene, camera);
    raf = requestAnimationFrame(frame);
    if (running && clock === last && !finished) {
      running = false;
      finished = true;
      done();
    }
  }
  raf = requestAnimationFrame(frame);
  stop = () => {
    observer.disconnect();
    cancelAnimationFrame(raf);
    scene.traverse((o) => {
      if (o.isInstancedMesh) o.dispose();
    });
    renderer.domElement.remove();
  };
  return {
    seek(n) {
      clock = Math.max(0, Math.min(last, n));
      running = false;
      finished = false;
    },
    toggle() {
      if (clock >= last) {
        clock = 0;
        finished = false;
      }
      running = !running;
      return running;
    },
    speed(x) {
      speed = x;
    },
  };
}
