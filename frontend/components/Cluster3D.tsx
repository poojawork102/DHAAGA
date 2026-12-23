"use client";
/*
 * Cluster3D — the Bhiwandi cluster as a 3D map. One block per unit:
 * height = number of looms, colour = the model's track (green friction, saffron review, red fraud review).
 * Drag to turn, pinch or scroll to zoom, tap a block to select it.
 */
import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import type { Unit } from "@/lib/types";

const TRACK_COLOR: Record<Unit["track"], number> = { friction: 0x2e9e5b, review: 0xf26a1b, fraud_review: 0xb3261e };

export default function Cluster3D({ units, selected, onSelect, className = "" }:
  { units: Unit[]; selected: string | null; onSelect: (id: string) => void; className?: string }) {
  const host = useRef<HTMLDivElement>(null);
  const api = useRef<{ select: (id: string | null) => void } | null>(null);
  const onSelectRef = useRef(onSelect);
  onSelectRef.current = onSelect;

  useEffect(() => {
    const el = host.current;
    if (!el || !units.length) return;
    let renderer: THREE.WebGLRenderer;
    try { renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true }); }
    catch { el.textContent = "3D view needs WebGL. Use the list below."; return; }
    const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    el.appendChild(renderer.domElement);
    renderer.domElement.style.touchAction = "none";

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 200);
    camera.position.set(9, 10, 13);
    scene.add(new THREE.HemisphereLight(0xffffff, 0xf7cdb4, 1.4));
    const sun = new THREE.DirectionalLight(0xffffff, 1.3); sun.position.set(6, 12, 8); scene.add(sun);

    const cols = 11, gap = 1.25;
    const rows = Math.ceil(units.length / cols);
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(cols * gap + 2, rows * gap + 2),
      new THREE.MeshLambertMaterial({ color: 0xfbeee5 }));
    ground.rotation.x = -Math.PI / 2; scene.add(ground);
    const grid = new THREE.GridHelper(Math.max(cols, rows) * gap + 2, Math.max(cols, rows) + 2, 0xe5e2ee, 0xe5e2ee);
    grid.position.y = 0.002; scene.add(grid);

    const meshes: THREE.Mesh[] = [];
    const edgeMat = new THREE.LineBasicMaterial({ color: 0x231c55 });
    let outline: THREE.LineSegments | null = null;
    units.forEach((u, i) => {
      const h = 0.25 + (u.looms / 40) * 2.2;
      const geo = new THREE.BoxGeometry(0.8, h, 0.8);
      const mat = new THREE.MeshLambertMaterial({ color: TRACK_COLOR[u.track] });
      const m = new THREE.Mesh(geo, mat);
      const c = i % cols, r = Math.floor(i / cols);
      m.position.set((c - (cols - 1) / 2) * gap, h / 2, (r - (rows - 1) / 2) * gap);
      m.userData = { id: u.unit_id, h };
      scene.add(m); meshes.push(m);
    });

    function select(id: string | null) {
      if (outline) { scene.remove(outline); outline.geometry.dispose(); outline = null; }
      meshes.forEach(m => { (m.material as THREE.MeshLambertMaterial).emissive.setHex(0x000000); });
      const m = meshes.find(x => x.userData.id === id);
      if (!m) return;
      (m.material as THREE.MeshLambertMaterial).emissive.setHex(0x221100);
      outline = new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry), edgeMat);
      outline.position.copy(m.position); outline.scale.setScalar(1.06);
      scene.add(outline);
    }
    api.current = { select };

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true; controls.dampingFactor = 0.08;
    controls.minDistance = 7; controls.maxDistance = 30; controls.maxPolarAngle = Math.PI * 0.45;
    controls.enablePan = false;
    controls.autoRotate = !reduce; controls.autoRotateSpeed = 0.5;
    controls.addEventListener("start", () => { controls.autoRotate = false; });

    const ray = new THREE.Raycaster(), p = new THREE.Vector2();
    let down: { x: number; y: number } | null = null;
    const onDown = (e: PointerEvent) => { down = { x: e.clientX, y: e.clientY }; };
    const onUp = (e: PointerEvent) => {
      if (!down || Math.hypot(e.clientX - down.x, e.clientY - down.y) > 6) { down = null; return; }
      down = null;
      const r = renderer.domElement.getBoundingClientRect();
      p.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
      ray.setFromCamera(p, camera);
      const hit = ray.intersectObjects(meshes)[0];
      if (hit) onSelectRef.current(hit.object.userData.id);
    };
    renderer.domElement.addEventListener("pointerdown", onDown);
    renderer.domElement.addEventListener("pointerup", onUp);

    const size = () => {
      const w = el.clientWidth, h = el.clientHeight || 1;
      renderer.setSize(w, h, false);
      renderer.domElement.style.width = "100%"; renderer.domElement.style.height = "100%";
      camera.aspect = w / h; camera.updateProjectionMatrix();
    };
    size();
    const ro = new ResizeObserver(size); ro.observe(el);

    let raf = 0;
    const tick = () => { controls.update(); renderer.render(scene, camera); raf = requestAnimationFrame(tick); };
    tick();

    return () => {
      cancelAnimationFrame(raf); ro.disconnect(); controls.dispose();
      meshes.forEach(m => { m.geometry.dispose(); (m.material as THREE.Material).dispose(); });
      outline?.geometry.dispose(); edgeMat.dispose();
      renderer.dispose(); renderer.domElement.remove(); api.current = null;
    };
  }, [units]);

  useEffect(() => { api.current?.select(selected); }, [selected, units]);

  return <div ref={host} className={className}
    role="img" aria-label={`3D map of ${units.length} units. Height shows looms, colour shows the risk track.`} />;
}
