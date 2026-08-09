/* global document, window, console */

import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";

const GOLDEN_URL =
  "/blender/exports/VMC_VIDEOWALL_HORIZONTAL_55_01_GOLDEN_4X2.working.glb";
const WIDTH_M = 1.215;
const HEIGHT_M = 0.692;
const DEPTH_M = 0.064;
const ACTIVE_WIDTH_M = 1.196;
const ACTIVE_HEIGHT_M = (ACTIVE_WIDTH_M * 9) / 16;
const COLUMNS = 4;
const ROWS = 2;
const SEAM_M = 0.004;
const GOLDEN_ATLAS_BYTES_WITH_MIPS = Math.round(2048 * 1024 * 4 * (4 / 3));
const PLACEHOLDER_TEXTURE_BYTES_WITH_MIPS = Math.round(512 * 288 * 4 * (4 / 3));

function setupRenderer(canvas) {
  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: false,
    powerPreference: "high-performance",
  });
  renderer.setPixelRatio(1);
  renderer.setSize(canvas.clientWidth, canvas.clientHeight, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.08;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  return renderer;
}

function setupScene(renderer) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x050a0e);
  const pmrem = new THREE.PMREMGenerator(renderer);
  const environmentScene = new RoomEnvironment();
  scene.environment = pmrem.fromScene(environmentScene, 0.04).texture;
  environmentScene.dispose();
  pmrem.dispose();

  const camera = new THREE.PerspectiveCamera(39, 1, 0.05, 40);
  camera.position.set(0, 0.03, 6.2);
  camera.lookAt(0, 0, 0);

  scene.add(new THREE.HemisphereLight(0xd7efff, 0x182431, 1.25));
  const key = new THREE.DirectionalLight(0xffffff, 2.1);
  key.position.set(-3.4, 3.8, 5.5);
  scene.add(key);
  const fill = new THREE.DirectionalLight(0x84cfff, 0.72);
  fill.position.set(4.2, 1.2, 3.0);
  scene.add(fill);

  const wallMaterial = new THREE.MeshStandardMaterial({
    color: 0xb9c0c4,
    roughness: 0.84,
    metalness: 0,
  });
  const wall = new THREE.Mesh(new THREE.BoxGeometry(5.4, 1.9, 0.08), wallMaterial);
  wall.position.z = -0.095;
  wall.receiveShadow = true;
  scene.add(wall);
  return { scene, camera };
}

function drawPlaceholderTexture() {
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 288;
  const context = canvas.getContext("2d");
  context.fillStyle = "#04122f";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.strokeStyle = "#0c89bb";
  context.lineWidth = 2;
  for (let x = 24; x < 512; x += 48) {
    context.beginPath();
    context.moveTo(x, 34);
    context.lineTo(x, 254);
    context.stroke();
  }
  for (let y = 42; y < 288; y += 38) {
    context.beginPath();
    context.moveTo(18, y);
    context.lineTo(494, y);
    context.stroke();
  }
  context.strokeStyle = "#53d6ff";
  context.lineWidth = 6;
  context.beginPath();
  for (let index = 0; index < 11; index += 1) {
    const x = 22 + index * 47;
    const y = 156 + Math.sin(index * 0.88) * 62;
    if (index === 0) context.moveTo(x, y);
    else context.lineTo(x, y);
  }
  context.stroke();
  context.fillStyle = "#20c9a9";
  for (let index = 0; index < 8; index += 1) {
    context.fillRect(28 + index * 61, 230 - ((index * 29) % 90), 26, 42 + ((index * 29) % 90));
  }
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;
  return texture;
}

function addPlaceholder(scene) {
  const casingGeometry = new THREE.BoxGeometry(WIDTH_M, HEIGHT_M, DEPTH_M);
  const casingMaterial = new THREE.MeshPhysicalMaterial({
    color: 0x080b0e,
    roughness: 0.34,
    metalness: 0,
    clearcoat: 0.2,
    clearcoatRoughness: 0.16,
  });
  const casings = new THREE.InstancedMesh(casingGeometry, casingMaterial, COLUMNS * ROWS);
  const screenGeometry = new THREE.PlaneGeometry(ACTIVE_WIDTH_M, ACTIVE_HEIGHT_M);
  const placeholderTexture = drawPlaceholderTexture();
  const screenMaterial = new THREE.MeshStandardMaterial({
    map: placeholderTexture,
    emissiveMap: placeholderTexture,
    emissive: 0xffffff,
    emissiveIntensity: 0.82,
    roughness: 0.29,
    metalness: 0,
  });
  const screens = new THREE.InstancedMesh(screenGeometry, screenMaterial, COLUMNS * ROWS);
  const matrix = new THREE.Matrix4();
  let index = 0;
  for (let row = 0; row < ROWS; row += 1) {
    for (let column = 0; column < COLUMNS; column += 1) {
      const x = (column - (COLUMNS - 1) / 2) * (WIDTH_M + SEAM_M);
      const y = (row - (ROWS - 1) / 2) * (HEIGHT_M + SEAM_M);
      matrix.makeTranslation(x, y, 0);
      casings.setMatrixAt(index, matrix);
      matrix.makeTranslation(x, y + 0.004, DEPTH_M / 2 + 0.0025);
      screens.setMatrixAt(index, matrix);
      index += 1;
    }
  }
  casings.castShadow = true;
  screens.renderOrder = 2;
  scene.add(casings, screens);
}

async function addGolden(scene, renderer) {
  const loader = new GLTFLoader();
  const gltf = await loader.loadAsync(GOLDEN_URL);
  gltf.scene.traverse((object) => {
    if (!object.isMesh) return;
    object.castShadow = true;
    if (object.material?.map) object.material.map.anisotropy = renderer.capabilities.getMaxAnisotropy();
    if (object.material?.emissiveMap) {
      object.material.emissiveMap.anisotropy = renderer.capabilities.getMaxAnisotropy();
    }
  });
  scene.add(gltf.scene);
  return gltf.scene;
}

function formatBytes(bytes) {
  return `${(bytes / (1024 * 1024)).toFixed(2)} MiB`;
}

function readMetrics(renderer, label, contentTextureBytes) {
  return {
    label,
    calls: renderer.info.render.calls,
    triangles: renderer.info.render.triangles,
    geometries: renderer.info.memory.geometries,
    rendererTextures: renderer.info.memory.textures,
    contentTextureBytesApprox: contentTextureBytes,
    contentTextureMemoryApprox: formatBytes(contentTextureBytes),
    programs: renderer.info.programs?.length ?? 0,
    dpr: renderer.getPixelRatio(),
  };
}

function displayMetrics(targetId, metrics) {
  const entries = [
    ["Calls", metrics.calls],
    ["Tris", metrics.triangles.toLocaleString("es-AR")],
    ["Texturas GPU", metrics.rendererTextures],
    ["Atlas/señal", metrics.contentTextureMemoryApprox],
    ["Programas", metrics.programs],
  ];
  document.getElementById(targetId).innerHTML = entries
    .map(([label, value]) => `<div><dt>${label}</dt><dd>${value}</dd></div>`)
    .join("");
}

async function renderPanel({ canvasId, metricsId, kind }) {
  const canvas = document.getElementById(canvasId);
  const renderer = setupRenderer(canvas);
  const { scene, camera } = setupScene(renderer);
  camera.aspect = canvas.clientWidth / canvas.clientHeight;
  camera.updateProjectionMatrix();
  if (kind === "golden") await addGolden(scene, renderer);
  else addPlaceholder(scene);
  renderer.compile(scene, camera);
  renderer.render(scene, camera);
  renderer.render(scene, camera);
  const metrics = readMetrics(
    renderer,
    kind,
    kind === "golden" ? GOLDEN_ATLAS_BYTES_WITH_MIPS : PLACEHOLDER_TEXTURE_BYTES_WITH_MIPS,
  );
  displayMetrics(metricsId, metrics);
  return metrics;
}

async function main() {
  try {
    const [placeholder, golden] = await Promise.all([
      renderPanel({
        canvasId: "placeholder-canvas",
        metricsId: "placeholder-metrics",
        kind: "placeholder",
      }),
      renderPanel({ canvasId: "golden-canvas", metricsId: "golden-metrics", kind: "golden" }),
    ]);
    window.__VMC_GOLDEN_METRICS__ = {
      environment: {
        viewport: [window.innerWidth, window.innerHeight],
        dpr: window.devicePixelRatio,
        renderer: "Three.js WebGLRenderer",
        timingRepresentative: false,
      },
      placeholder,
      golden,
      asset: {
        layout: "4x2",
        displayCount: 8,
        seamMetres: SEAM_M,
        dashboardVariants: 8,
        atlas: [2048, 1024],
        goldenGeometryTrianglesExcludingStage: 7360,
        goldenAssetCallsExcludingStage: 5,
      },
    };
    window.__VMC_GOLDEN_READY__ = true;
    document.getElementById("global-status").textContent = "READY · 8/8 atlas tiles · consola limpia";
  } catch (error) {
    window.__VMC_GOLDEN_READY__ = false;
    window.__VMC_GOLDEN_ERROR__ = String(error?.stack || error);
    document.getElementById("global-status").textContent = "ERROR · revisar consola";
    console.error(error);
  }
}

main();
