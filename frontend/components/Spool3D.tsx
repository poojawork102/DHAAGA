"use client";
/*
 * Spool3D — the DHAAGA logo as a 3D object: an indigo spool wound with saffron thread,
 * with one loose thread running off it. It turns slowly and leans toward the pointer.
 * Draws one still frame when the person prefers reduced motion.
 */
import { useEffect, useRef } from "react";
import * as THREE from "three";

export default function Spool3D({ className = "" }: { className?: string }) {
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = host.current;
    if (!el) return;
    let renderer: THREE.WebGLRenderer;
    try { renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true }); }
    catch { return; }
    const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    el.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 50);
    camera.position.set(0.6, 0.4, 9.4);
    camera.lookAt(0.6, -0.3, 0);
    scene.add(new THREE.AmbientLight(0xffffff, 1.1));
    const key = new THREE.DirectionalLight(0xffffff, 1.6); key.position.set(3, 4, 5); scene.add(key);
    const rim = new THREE.DirectionalLight(0xf7cdb4, 0.9); rim.position.set(-4, -1, -3); scene.add(rim);

    const indigo = new THREE.MeshStandardMaterial({ color: 0x231c55, roughness: 0.55, metalness: 0.1 });
    const saffron = new THREE.MeshStandardMaterial({ color: 0xf26a1b, roughness: 0.7 });
    const wood = new THREE.MeshStandardMaterial({ color: 0xfbeee5, roughness: 0.9 });

    const spool = new THREE.Group();
    const flange = new THREE.CylinderGeometry(1.3, 1.3, 0.16, 64);
    const top = new THREE.Mesh(flange, indigo); top.position.y = 0.92;
    const bottom = new THREE.Mesh(flange, indigo); bottom.position.y = -0.92;
    const core = new THREE.Mesh(new THREE.CylinderGeometry(0.5, 0.5, 1.7, 48), wood);
    const hole = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.2, 2.0, 32),
      new THREE.MeshStandardMaterial({ color: 0x15113a }));
    spool.add(top, bottom, core, hole);

    // Thread wound in a helix, a few layers deep.
    const layers = [0.62, 0.74, 0.86, 0.96];
    layers.forEach((r, li) => {
      const pts: THREE.Vector3[] = [];
      const turns = 22, n = 900;
      for (let i = 0; i <= n; i++) {
        const t = i / n, a = t * turns * Math.PI * 2;
        const y = (li % 2 ? 1 - t : t) * 1.6 - 0.8;
        pts.push(new THREE.Vector3(Math.cos(a) * r, y, Math.sin(a) * r));
      }
      const tube = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 1400, 0.045, 6, false);
      spool.add(new THREE.Mesh(tube, saffron));
    });

    // The loose thread: leaves the spool and runs off to the side, like the logo.
    const loose = new THREE.CatmullRomCurve3([
      new THREE.Vector3(0.98, 0.1, 0.2), new THREE.Vector3(1.6, -0.3, 0.6), new THREE.Vector3(2.3, -0.9, 0.3),
      new THREE.Vector3(3.2, -1.2, -0.2), new THREE.Vector3(4.6, -1.0, -0.6),
    ]);
    const looseMesh = new THREE.Mesh(new THREE.TubeGeometry(loose, 200, 0.03, 6, false), saffron);

    const rig = new THREE.Group();
    rig.add(spool); rig.add(looseMesh);
    rig.rotation.set(0.32, 0, -0.18);
    scene.add(rig);

    const size = () => {
      const w = el.clientWidth, h = el.clientHeight || 1;
      renderer.setSize(w, h, false);
      renderer.domElement.style.width = "100%"; renderer.domElement.style.height = "100%";
      camera.aspect = w / h; camera.updateProjectionMatrix();
    };
    size();
    const ro = new ResizeObserver(size); ro.observe(el);

    let tx = 0, ty = 0;
    const onMove = (e: PointerEvent) => {
      const r = el.getBoundingClientRect();
      tx = ((e.clientX - r.left) / r.width - 0.5) * 0.5;
      ty = ((e.clientY - r.top) / r.height - 0.5) * 0.3;
    };
    window.addEventListener("pointermove", onMove);

    let raf = 0;
    const tick = () => {
      spool.rotation.y += 0.006;
      rig.rotation.y += (tx - rig.rotation.y) * 0.04;
      rig.rotation.x += (0.32 + ty - rig.rotation.x) * 0.04;
      renderer.render(scene, camera);
      raf = requestAnimationFrame(tick);
    };
    if (reduce) renderer.render(scene, camera); else tick();

    return () => {
      cancelAnimationFrame(raf); ro.disconnect(); window.removeEventListener("pointermove", onMove);
      scene.traverse(o => { const m = o as THREE.Mesh; m.geometry?.dispose?.(); });
      [indigo, saffron, wood].forEach(m => m.dispose());
      renderer.dispose(); renderer.domElement.remove();
    };
  }, []);

  return <div ref={host} className={className} role="img" aria-label="A spool of saffron thread, the DHAAGA logo in 3D" />;
}
