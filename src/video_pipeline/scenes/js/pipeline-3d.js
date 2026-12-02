/**
 * Runtime ESM determinista de Three.js para composiciones Full-Bleed en HyperFrames.
 *
 * Encapsula renderer (`preserveDrawingBuffer: true`), iluminacion 3-puntos por tema,
 * niebla, particulas con PRNG determinista, carga de modelos `.glb` y enlace directo
 * a `window.__timelines["main"]` (render 100% conducido por GSAP).
 */

import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

export const THEME_PRESETS = {
  dark_violet: {
    fogColor: 0x090b12,
    fogDensity: 0.045,
    ambientColor: 0x9fa8da,
    ambientIntensity: 0.7,
    keyColor: 0xa78bfa,
    keyIntensity: 2.2,
    rimColor: 0x34d399,
    rimIntensity: 1.4,
    particleColor: 0xa78bfa,
  },
  paper_warm: {
    fogColor: 0xf5f1ea,
    fogDensity: 0.032,
    ambientColor: 0xfff8ee,
    ambientIntensity: 1.05,
    keyColor: 0xd6a65b,
    keyIntensity: 1.9,
    rimColor: 0x8c2d19,
    rimIntensity: 1.1,
    particleColor: 0x875c22,
  },
  clean_light: {
    fogColor: 0xf8fafc,
    fogDensity: 0.028,
    ambientColor: 0xffffff,
    ambientIntensity: 1.1,
    keyColor: 0x0369a1,
    keyIntensity: 1.7,
    rimColor: 0x38bdf8,
    rimIntensity: 1.0,
    particleColor: 0x0369a1,
  },
};

export function createSeededRng(seed = 1337) {
  let a = seed >>> 0;
  return function next() {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function createDeterministicStage({
  canvas,
  width = 1920,
  height = 1080,
  theme = "dark_violet",
  fov = 40,
  cameraPosition = [0, 0.8, 7.5],
  particles = 140,
  seed = 2026,
} = {}) {
  const palette = THEME_PRESETS[theme] || THEME_PRESETS.dark_violet;
  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: true,
    preserveDrawingBuffer: true,
  });
  renderer.setPixelRatio(1);
  renderer.setSize(width, height, false);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.08;

  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(palette.fogColor, palette.fogDensity);

  const camera = new THREE.PerspectiveCamera(fov, width / height, 0.1, 100);
  camera.position.set(cameraPosition[0], cameraPosition[1], cameraPosition[2]);

  const ambient = new THREE.AmbientLight(palette.ambientColor, palette.ambientIntensity);
  const keyLight = new THREE.DirectionalLight(palette.keyColor, palette.keyIntensity);
  keyLight.position.set(4, 6, 5);
  const rimLight = new THREE.DirectionalLight(palette.rimColor, palette.rimIntensity);
  rimLight.position.set(-5, 3, -4);
  const fillLight = new THREE.PointLight(0xffffff, 0.55, 25);
  fillLight.position.set(0, -2.5, 4);
  scene.add(ambient, keyLight, rimLight, fillLight);

  let particlePoints = null;
  if (particles > 0) {
    const rng = createSeededRng(seed);
    const positions = new Float32Array(particles * 3);
    for (let i = 0; i < particles; i++) {
      positions[i * 3] = (rng() - 0.5) * 16;
      positions[i * 3 + 1] = (rng() - 0.5) * 10;
      positions[i * 3 + 2] = (rng() - 0.5) * 14;
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    const mat = new THREE.PointsMaterial({
      color: palette.particleColor,
      size: 0.055,
      transparent: true,
      opacity: 0.55,
    });
    particlePoints = new THREE.Points(geo, mat);
    scene.add(particlePoints);
  }

  return {
    THREE,
    renderer,
    scene,
    camera,
    particles: particlePoints,
    render() {
      renderer.render(scene, camera);
    },
  };
}

export async function loadGlbModel(url, { scale = 1, position = [0, 0, 0] } = {}) {
  const loader = new GLTFLoader();
  const gltf = await loader.loadAsync(url);
  const root = gltf.scene;
  root.scale.setScalar(scale);
  root.position.set(position[0], position[1], position[2]);
  return root;
}

export function bindToGsapTimeline(tl, stage, duration, onFrame) {
  const proxy = { t: 0 };
  tl.to(
    proxy,
    {
      t: duration,
      duration,
      ease: "none",
      onUpdate: () => {
        if (typeof onFrame === "function") {
          onFrame(proxy.t, duration > 0 ? proxy.t / duration : 0, stage);
        }
        stage.render();
      },
    },
    0,
  );
  if (typeof onFrame === "function") {
    onFrame(0, 0, stage);
  }
  stage.render();
  return proxy;
}
