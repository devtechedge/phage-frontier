import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";

const canvas = document.getElementById("c");
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setSize(900, 720, false);
renderer.setClearColor(0x070d0f, 1);
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(24.19, 900 / 720, 0.1, 10000);
camera.position.set(-60, 24, 32);
camera.lookAt(-70, 5, 5);
scene.add(new THREE.HemisphereLight(0xffffff, 0x333333, 2.0));
const key = new THREE.DirectionalLight(0xffffff, 3.0);
key.position.set(-50, 80, 80);
scene.add(key);

const mode = new URLSearchParams(location.search).get("mode") || "normal";
const limit = Number(new URLSearchParams(location.search).get("count") || "9999");
const loader = new GLTFLoader();
loader.load("/assets/molecular.glb", (gltf) => {
  const all = [];
  gltf.scene.updateMatrixWorld(true);
  gltf.scene.traverse((obj) => {
    if (obj.isMesh) all.push(obj);
  });
  let capsid = 0;
  for (const m of all) {
    const mat = Array.isArray(m.material) ? m.material[0] : m.material;
    const isCapsid = mat && /Capsid_gp32/.test(mat.name || "");
    m.visible = isCapsid && capsid < limit;
    if (isCapsid) {
      capsid++;
      if (m.visible) {
        if (mode === "normal") m.material = new THREE.MeshNormalMaterial({ side: THREE.DoubleSide });
        if (mode === "basic") m.material = new THREE.MeshBasicMaterial({ color: 0x88cccc, side: THREE.DoubleSide });
      }
    }
  }
  const firstCapsid = all.find((m) => m.visible);
  const geo = firstCapsid?.geometry;
  gltf.scene.updateMatrixWorld(true);
  const box = new THREE.Box3();
  for (const m of all) if (m.visible) box.expandByObject(m);
  const world = new THREE.Vector3();
  firstCapsid?.getWorldPosition(world);
  window.__PROBE__ = {
    meshes: all.length,
    capsid,
    firstMesh: firstCapsid?.name,
    firstWorld: world.toArray(),
    boxMin: box.min.toArray(),
    boxMax: box.max.toArray(),
    positionCount: geo?.attributes.position?.count,
    indexCount: geo?.index?.count,
    boundingBox: geo ? (geo.computeBoundingBox(), geo.boundingBox) : null,
  };
  scene.add(gltf.scene);
  const size = box.getSize(new THREE.Vector3());
  const radius = Math.max(size.x, size.y, size.z);
  const center = box.getCenter(new THREE.Vector3());
  camera.position.set(center.x - radius * 0.9, center.y + radius * 1.0, center.z + radius * 2.1);
  camera.lookAt(box.getCenter(new THREE.Vector3()));
  renderer.render(scene, camera);
  window.__PROBE_READY__ = true;
});
