import React, { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { StyleDNA } from "./styles";

const FONT_HEAD = "'Arial Black', 'Impact', 'Segoe UI', sans-serif";
const FONT_MONO = "'Consolas', 'Courier New', monospace";

export interface SiteWaypoint {
  label: string;
  pos: [number, number, number];
  kind?: "start" | "stop" | "park" | "incident";
}

export interface AreaReconstructionData {
  zone_title: string;
  subtitle?: string;
  waypoints: SiteWaypoint[];
  route_points: Array<[number, number, number]>;
  park_point?: [number, number, number];
}

const AreaScene: React.FC<{
  data: AreaReconstructionData;
  dna: StyleDNA;
  frame: number;
  durationFrames: number;
  onProjected: (pts: Array<{ x: number; y: number; label: string; kind: string }>) => void;
}> = ({ data, dna, frame, durationFrames, onProjected }) => {
  const { gl, scene, camera } = useThree();
  const refs = useRef<{
    car: THREE.Group | null;
    trail: THREE.TubeGeometry | null;
    trailMax: number;
    pins: Array<{ mesh: THREE.Object3D; label: string; kind: string }>;
  }>({ car: null, trail: null, trailMax: 0, pins: [] });

  useEffect(() => {
    scene.background = new THREE.Color("#070b12");
    scene.fog = new THREE.FogExp2("#070b12", 0.040);
    gl.toneMapping = THREE.ACESFilmicToneMapping;
    gl.toneMappingExposure = 1.24;
    gl.shadowMap.enabled = true;
    gl.shadowMap.type = THREE.PCFSoftShadowMap;

    const pmrem = new THREE.PMREMGenerator(gl);
    const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environment = envTex;

    const grp = new THREE.Group();
    scene.add(grp);

    // Site base slab + subtle tactical grid
    const ground = new THREE.Mesh(
      new THREE.BoxGeometry(20, 0.3, 20),
      new THREE.MeshStandardMaterial({ color: "#121923", roughness: 0.88, metalness: 0.08 })
    );
    ground.position.y = -0.15;
    ground.receiveShadow = true;
    grp.add(ground);

    const grid = new THREE.GridHelper(20, 24, new THREE.Color(dna.accent), new THREE.Color("#1f2937"));
    grid.position.y = 0.01;
    (grid.material as THREE.Material).transparent = true;
    (grid.material as THREE.Material).opacity = 0.25;
    grp.add(grid);

    // Intersecting Roads + Lane Markings
    const roadMat = new THREE.MeshStandardMaterial({ color: "#242c38", roughness: 0.78, metalness: 0.14 });
    const mainRoad = new THREE.Mesh(new THREE.BoxGeometry(20, 0.04, 2.3), roadMat);
    mainRoad.position.set(0, 0.02, 1.2);
    mainRoad.receiveShadow = true;
    const crossRoad = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.04, 20), roadMat);
    crossRoad.position.set(-1.6, 0.02, 0);
    crossRoad.receiveShadow = true;
    grp.add(mainRoad, crossRoad);

    const dashMat = new THREE.MeshBasicMaterial({ color: "#e2e8f0" });
    for (let x = -8.0; x <= 8.0; x += 1.45) {
      const d = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.05, 0.09), dashMat);
      d.position.set(x, 0.03, 1.2);
      grp.add(d);
    }

    // Extruded Site Structures with illuminated roof perimeters
    const bSpecs: Array<[number, number, number, number, number, string]> = [
      [-5.2, 1.3, -3.2, 2.8, 2.4, "#1e293b"],
      [-1.4, 2.1, -3.7, 3.3, 3.1, "#273549"],
      [3.5, 1.5, -3.0, 3.4, 2.5, "#1f2937"],
      [5.2, 1.1, 4.3, 2.8, 2.0, "#243042"],
      [-5.3, 1.2, 4.5, 3.0, 2.1, "#1e293b"],
    ];
    bSpecs.forEach(([x, h, z, w, d, col]) => {
      const b = new THREE.Mesh(
        new THREE.BoxGeometry(w, h, d),
        new THREE.MeshStandardMaterial({ color: col, roughness: 0.62, metalness: 0.28 })
      );
      b.position.set(x, h * 0.5, z);
      b.castShadow = true;
      b.receiveShadow = true;
      grp.add(b);
      const trim = new THREE.Mesh(
        new THREE.BoxGeometry(w + 0.05, 0.07, d + 0.05),
        new THREE.MeshStandardMaterial({ color: dna.accent, emissive: dna.accent, emissiveIntensity: 0.5 })
      );
      trim.position.set(x, h + 0.02, z);
      grp.add(trim);
    });

    // Glowing 3D Movement Route Trail
    const rawRoute = (data.route_points && data.route_points.length >= 2)
      ? data.route_points
      : [[-6.5, 0.14, 1.2], [-1.6, 0.14, 1.2], [-1.6, 0.14, -1.2], [1.4, 0.14, -1.2]];
    const curve = new THREE.CatmullRomCurve3(rawRoute.map((p) => new THREE.Vector3(p[0], 0.14, p[2])));
    const tubeGeo = new THREE.TubeGeometry(curve, 72, 0.08, 10, false);
    const tubeMesh = new THREE.Mesh(
      tubeGeo,
      new THREE.MeshStandardMaterial({ color: dna.secondary, emissive: dna.secondary, emissiveIntensity: 2.0, roughness: 0.2 })
    );
    grp.add(tubeMesh);
    refs.current.trail = tubeGeo;
    refs.current.trailMax = tubeGeo.index ? tubeGeo.index.count : 0;

    // Stylized 3D Vehicle Unit (chassis + cabin + headlights + wheels)
    const car = new THREE.Group();
    const chassis = new THREE.Mesh(
      new THREE.BoxGeometry(1.05, 0.34, 0.56),
      new THREE.MeshStandardMaterial({ color: dna.accent, metalness: 0.65, roughness: 0.24 })
    );
    chassis.position.y = 0.25;
    chassis.castShadow = true;
    const cabin = new THREE.Mesh(
      new THREE.BoxGeometry(0.56, 0.24, 0.48),
      new THREE.MeshStandardMaterial({ color: "#e2e8f0", metalness: 0.4, roughness: 0.2 })
    );
    cabin.position.set(-0.08, 0.50, 0);
    const headL = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.10, 0.14), new THREE.MeshBasicMaterial({ color: "#fef08a" }));
    headL.position.set(0.53, 0.26, 0.16);
    const headR = headL.clone();
    headR.position.z = -0.16;
    car.add(chassis, cabin, headL, headR);
    grp.add(car);
    refs.current.car = car;

    // 3D Waypoint Beacons + Ground Halo Rings
    const pins: Array<{ mesh: THREE.Object3D; label: string; kind: string }> = [];
    (data.waypoints || []).slice(0, 3).forEach((wp) => {
      const kind = wp.kind || "stop";
      const col = kind === "incident" ? "#ef4444" : kind === "park" ? "#22c55e" : dna.secondary;
      const gPin = new THREE.Group();
      gPin.position.set(wp.pos[0], 0.04, wp.pos[2]);

      const pole = new THREE.Mesh(
        new THREE.CylinderGeometry(0.04, 0.04, 1.15, 14),
        new THREE.MeshStandardMaterial({ color: col, emissive: col, emissiveIntensity: 1.8 })
      );
      pole.position.y = 0.58;
      const head = new THREE.Mesh(
        new THREE.SphereGeometry(0.14, 20, 16),
        new THREE.MeshStandardMaterial({ color: "#ffffff", emissive: col, emissiveIntensity: 2.6 })
      );
      head.position.y = 1.18;
      const ring = new THREE.Mesh(
        new THREE.TorusGeometry(0.45, 0.03, 12, 36),
        new THREE.MeshStandardMaterial({ color: col, emissive: col, emissiveIntensity: 2.0 })
      );
      ring.rotation.x = Math.PI / 2;
      ring.position.y = 0.05;
      gPin.add(pole, head, ring);
      grp.add(gPin);
      pins.push({ mesh: head, label: wp.label, kind });
    });
    refs.current.pins = pins;

    // Cinema Lighting
    scene.add(new THREE.HemisphereLight("#e2e8f0", "#0f172a", 0.78));
    const dir = new THREE.DirectionalLight("#fff7ed", 2.8);
    dir.position.set(7, 11, 7);
    dir.castShadow = true;
    scene.add(dir);

    return () => {
      scene.remove(grp);
      envTex.dispose();
      pmrem.dispose();
    };
  }, [gl, scene, data, dna.accent, dna.secondary]);

  useEffect(() => {
    const p = interpolate(frame, [0, durationFrames], [0, 1], { extrapolateRight: "clamp" });
    const eased = 1 - Math.pow(1 - p, 2.2);

    // Dynamic orbital dive into the 3D street reconstruction
    const camY = interpolate(eased, [0, 1], [10.8, 4.6]);
    const camZ = interpolate(eased, [0, 1], [10.5, 6.4]);
    const camX = interpolate(eased, [0, 1], [-3.8, 2.2]);
    camera.position.set(camX, camY, camZ);
    camera.lookAt(0, 0.6, -0.2);
    camera.updateMatrixWorld();

    if (refs.current.trail && refs.current.trailMax > 0) {
      const drawP = interpolate(p, [0.08, 0.80], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
      refs.current.trail.setDrawRange(0, Math.floor(refs.current.trailMax * drawP));
    }

    if (refs.current.car) {
      const pts = (data.route_points && data.route_points.length >= 2)
        ? data.route_points
        : [[-6.5, 0.14, 1.2], [-1.6, 0.14, 1.2], [-1.6, 0.14, -1.2], [1.4, 0.14, -1.2]];
      const moveP = interpolate(p, [0.10, 0.78], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
      const segF = moveP * (pts.length - 1);
      const idx = Math.min(pts.length - 2, Math.floor(segF));
      const t = segF - idx;
      const a = pts[idx];
      const b = pts[idx + 1];
      refs.current.car.position.set(a[0] + (b[0] - a[0]) * t, 0.04, a[2] + (b[2] - a[2]) * t);
      refs.current.car.rotation.y = Math.atan2(-(b[2] - a[2]), b[0] - a[0]);
    }

    gl.render(scene, camera);

    const proj = refs.current.pins.map((item) => {
      const wp = new THREE.Vector3();
      item.mesh.getWorldPosition(wp);
      wp.project(camera);
      return {
        x: Math.round(((wp.x + 1) * 0.5) * 1080),
        y: Math.round(((1 - wp.y) * 0.5) * 1920),
        label: item.label,
        kind: item.kind,
      };
    });
    onProjected(proj);
  }, [frame, durationFrames, camera, gl, scene, data.route_points, onProjected]);

  return null;
};

export const AreaReconstructionRig: React.FC<{
  data: AreaReconstructionData;
  dna: StyleDNA;
  durationFrames: number;
}> = ({ data, dna, durationFrames }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const [pins, setPins] = useState<Array<{ x: number; y: number; label: string; kind: string }>>([]);

  return (
    <AbsoluteFill style={{ backgroundColor: "#070b12", overflow: "hidden" }}>
      <ThreeCanvas width={width} height={height} camera={{ fov: 42, near: 0.1, far: 120, position: [-3.8, 10.8, 10.5] }}>
        <AreaScene data={data} dna={dna} frame={frame} durationFrames={durationFrames} onProjected={setPins} />
      </ThreeCanvas>

      {/* Top Safe Reconstruction Header */}
      <div style={{ position: "absolute", top: 168, left: 52, right: 52, pointerEvents: "none" }}>
        <div style={{ display: "inline-block", padding: "6px 14px", borderRadius: 8, background: "rgba(7,11,18,0.88)", border: `1.5px solid ${dna.accent}`, fontFamily: FONT_MONO, fontSize: 17, fontWeight: 700, color: dna.accent, letterSpacing: 2, marginBottom: 8 }}>
          3D SITE RECONSTRUCTION
        </div>
        <div style={{ fontFamily: FONT_HEAD, fontSize: 42, color: dna.text, lineHeight: 1.08, textShadow: "0 8px 26px rgba(0,0,0,0.9)" }}>
          {data.zone_title}
        </div>
        {data.subtitle ? <div style={{ fontFamily: FONT_MONO, fontSize: 18, color: dna.muted, marginTop: 6 }}>{data.subtitle}</div> : null}
      </div>

      {/* 3D-Projected Floating Waypoint Labels */}
      {pins.map((pt, i) => {
        const op = interpolate(frame, [14 + i * 12, 26 + i * 12], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        if (op <= 0.02) return null;
        const col = pt.kind === "incident" ? "#ef4444" : pt.kind === "park" ? "#22c55e" : dna.secondary;
        const lx = Math.max(150, Math.min(930, pt.x));
        const ly = Math.max(410, Math.min(1380, pt.y - 44));
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: lx,
              top: ly,
              transform: "translate(-50%, -100%)",
              opacity: op,
              background: "rgba(6, 9, 15, 0.90)",
              border: `2px solid ${col}`,
              borderRadius: 10,
              padding: "8px 14px",
              fontFamily: FONT_MONO,
              fontSize: 18,
              fontWeight: 800,
              color: "#F8FAFC",
              whiteSpace: "nowrap",
              boxShadow: "0 12px 32px rgba(0,0,0,0.8)",
              pointerEvents: "none",
            }}
          >
            <span style={{ color: col, marginRight: 8 }}>●</span>
            {pt.label}
          </div>
        );
      })}
    </AbsoluteFill>
  );
};