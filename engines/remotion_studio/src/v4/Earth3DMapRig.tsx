import React, { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import {
  AbsoluteFill,
  continueRender,
  delayRender,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { StyleDNA } from "./styles";
import { INDIA_OFFICIAL_GEO } from "./indiaOfficial";

const FONT_HEAD = "'Arial Black', 'Impact', 'Segoe UI', sans-serif";
const FONT_MONO = "'Consolas', 'Courier New', monospace";

export interface Earth3DMapData {
  region_title: string;
  target_label: string;
  target_coords: [number, number];
  origin_label?: string;
  origin_coords?: [number, number];
  telemetry_metric?: string;
  satellite_texture: string;
  height_texture: string;
  tile_zoom: number;
  x_min: number;
  x_max: number;
  y_min: number;
  y_max: number;
  show_india_border?: boolean;
  show_loc_reference?: boolean;
  target_3d_kind?: "mine_rig" | "tower" | "beacon";
}

const MAP_W = 12.0;
const MAP_H = 12.0;

function lonLatToWorld(
  lon: number,
  lat: number,
  zoom: number,
  xMin: number,
  xMax: number,
  yMin: number,
  yMax: number
): [number, number] {
  const n = Math.pow(2, zoom);
  const tx = ((lon + 180) / 360) * n;
  const latRad = (Math.max(-85, Math.min(85, lat)) * Math.PI) / 180;
  const ty = ((1 - Math.log(Math.tan(latRad) + 1 / Math.cos(latRad)) / Math.PI) / 2) * n;
  const cols = xMax - xMin + 1;
  const rows = yMax - yMin + 1;
  const u = (tx - xMin) / cols;
  const v = (ty - yMin) / rows;
  return [(u - 0.5) * MAP_W, (v - 0.5) * MAP_H];
}

const Earth3DMapInner: React.FC<{
  data: Earth3DMapData;
  dna: StyleDNA;
  frame: number;
  durationFrames: number;
}> = ({ data, dna, frame, durationFrames }) => {
  const { gl, scene, camera } = useThree();
  const [renderHandle] = useState(() => delayRender(`V52-Earth3D:${data.satellite_texture}`));
  const [ready, setReady] = useState(false);

  const refs = useRef<{
    targetPos: THREE.Vector3;
    indiaCenter: THREE.Vector3;
    pulseRing1: THREE.Mesh | null;
    pulseRing2: THREE.Mesh | null;
    arcGeom: THREE.TubeGeometry | null;
    arcDrawMax: number;
  }>({
    targetPos: new THREE.Vector3(0, 0, 0),
    indiaCenter: new THREE.Vector3(0, 0, 0),
    pulseRing1: null,
    pulseRing2: null,
    arcGeom: null,
    arcDrawMax: 0,
  });

  useEffect(() => {
    let cancelled = false;
    scene.background = new THREE.Color("#05070C");
    scene.fog = new THREE.FogExp2("#05070C", 0.032);

    gl.toneMapping = THREE.ACESFilmicToneMapping;
    gl.toneMappingExposure = 1.20;

    const pmrem = new THREE.PMREMGenerator(gl);
    const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environment = envTex;

    const stage = new THREE.Group();
    scene.add(stage);

    const hemi = new THREE.HemisphereLight("#e0f2fe", "#0c0a09", 0.78);
    const sun = new THREE.DirectionalLight("#fff7e6", 2.9);
    sun.position.set(7.5, 9.5, 4.5);
    const rim = new THREE.DirectionalLight(dna.accent, 1.3);
    rim.position.set(-6.0, 5.0, -6.0);
    stage.add(hemi, sun, rim);

    const [tx, tz] = lonLatToWorld(
      data.target_coords[0],
      data.target_coords[1],
      data.tile_zoom,
      data.x_min,
      data.x_max,
      data.y_min,
      data.y_max
    );
    const [ix, iz] = lonLatToWorld(
      80.5,
      23.2,
      data.tile_zoom,
      data.x_min,
      data.x_max,
      data.y_min,
      data.y_max
    );
    refs.current.targetPos = new THREE.Vector3(tx, 0.14, tz);
    refs.current.indiaCenter = new THREE.Vector3(ix, 0.14, iz);

    // 1. Official Survey of India Glowing Border (PoK + Aksai Chin + Arunachal INCLUDED!)
    if (data.show_india_border !== false) {
      const borderMat = new THREE.LineBasicMaterial({
        color: new THREE.Color(dna.accent),
        transparent: true,
        opacity: 0.96,
      });
      for (const ring of INDIA_OFFICIAL_GEO.outer_rings) {
        const pts: THREE.Vector3[] = [];
        for (const p of ring) {
          const [wx, wz] = lonLatToWorld(p[0], p[1], data.tile_zoom, data.x_min, data.x_max, data.y_min, data.y_max);
          pts.push(new THREE.Vector3(wx, 0.24, wz));
        }
        if (pts.length >= 3) {
          stage.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), borderMat));
          const ptsHi = pts.map((v) => new THREE.Vector3(v.x, v.y + 0.022, v.z));
          stage.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(ptsHi), borderMat));
        }
      }

      if (data.show_loc_reference) {
        const locPts = INDIA_OFFICIAL_GEO.loc_line.map((p) => {
          const [wx, wz] = lonLatToWorld(p[0], p[1], data.tile_zoom, data.x_min, data.x_max, data.y_min, data.y_max);
          return new THREE.Vector3(wx, 0.27, wz);
        });
        const locGeo = new THREE.BufferGeometry().setFromPoints(locPts);
        const locMat = new THREE.LineDashedMaterial({
          color: "#f8fafc",
          dashSize: 0.06,
          gapSize: 0.045,
          transparent: true,
          opacity: 0.52,
        });
        const locLine = new THREE.Line(locGeo, locMat);
        locLine.computeLineDistances();
        stage.add(locLine);
      }
    }

    // 2. Sleek Thin Route Arc (Origin -> Target)
    if (data.origin_coords) {
      const [ox, oz] = lonLatToWorld(
        data.origin_coords[0],
        data.origin_coords[1],
        data.tile_zoom,
        data.x_min,
        data.x_max,
        data.y_min,
        data.y_max
      );
      const p0 = new THREE.Vector3(ox, 0.16, oz);
      const p2 = new THREE.Vector3(tx, 0.18, tz);
      const dist = p0.distanceTo(p2);
      const p1 = new THREE.Vector3((ox + tx) * 0.5, 0.20 + Math.min(0.85, dist * 0.42 + 0.18), (oz + tz) * 0.5);
      const curve = new THREE.QuadraticBezierCurve3(p0, p1, p2);
      const tubeGeo = new THREE.TubeGeometry(curve, 56, 0.011, 8, false);
      const tubeMesh = new THREE.Mesh(
        tubeGeo,
        new THREE.MeshStandardMaterial({
          color: new THREE.Color(dna.secondary),
          emissive: new THREE.Color(dna.secondary),
          emissiveIntensity: 2.0,
          roughness: 0.2,
        })
      );
      stage.add(tubeMesh);
      refs.current.arcGeom = tubeGeo;
      refs.current.arcDrawMax = tubeGeo.index ? tubeGeo.index.count : 0;

      const oPin = new THREE.Mesh(
        new THREE.SphereGeometry(0.032, 16, 12),
        new THREE.MeshStandardMaterial({ color: dna.secondary, emissive: dna.secondary, emissiveIntensity: 2.2 })
      );
      oPin.position.copy(p0);
      stage.add(oPin);
    }

    // 3. Clean Target Pin + Double Pulsing Satellite Radar Rings (NO bulky toy props on map!)
    const pinCore = new THREE.Mesh(
      new THREE.CylinderGeometry(0.008, 0.008, 0.42, 12),
      new THREE.MeshStandardMaterial({ color: "#ffffff", emissive: dna.accent, emissiveIntensity: 3.0 })
    );
    pinCore.position.set(tx, 0.34, tz);
    stage.add(pinCore);

    const pinOrb = new THREE.Mesh(
      new THREE.SphereGeometry(0.038, 20, 16),
      new THREE.MeshStandardMaterial({ color: dna.accent, emissive: dna.accent, emissiveIntensity: 2.8 })
    );
    pinOrb.position.set(tx, 0.56, tz);
    stage.add(pinOrb);

    const mkRing = () => {
      const m = new THREE.Mesh(
        new THREE.TorusGeometry(0.14, 0.009, 10, 48),
        new THREE.MeshStandardMaterial({ color: dna.accent, emissive: dna.accent, emissiveIntensity: 2.6, transparent: true, opacity: 0.9 })
      );
      m.rotation.x = Math.PI / 2;
      m.position.set(tx, 0.18, tz);
      stage.add(m);
      return m;
    };
    refs.current.pulseRing1 = mkRing();
    refs.current.pulseRing2 = mkRing();

    // 4. Real Satellite Texture + Real 3D Elevation Heightmap
    const loader = new THREE.TextureLoader();
    let satDone = false;
    let demDone = false;
    let satTex: THREE.Texture | null = null;
    let demTex: THREE.Texture | null = null;

    const finalizeTerrain = () => {
      if (cancelled || !satDone || !demDone) return;
      if (satTex) {
        satTex.colorSpace = THREE.SRGBColorSpace;
        satTex.anisotropy = 8;
      }
      const terrainGeo = new THREE.PlaneGeometry(MAP_W, MAP_H, 160, 160);
      const terrainMat = new THREE.MeshStandardMaterial({
        map: satTex || undefined,
        color: satTex ? "#dce4f0" : "#162033",
        displacementMap: demTex || undefined,
        displacementScale: demTex ? 0.56 : 0.0,
        roughness: 0.76,
        metalness: 0.08,
      });
      const terrain = new THREE.Mesh(terrainGeo, terrainMat);
      terrain.rotation.x = -Math.PI / 2;
      stage.add(terrain);

      setReady(true);
      continueRender(renderHandle);
    };

    loader.load(staticFile(data.satellite_texture), (t) => { satTex = t; satDone = true; finalizeTerrain(); }, undefined, () => { satDone = true; finalizeTerrain(); });
    loader.load(staticFile(data.height_texture), (t) => { demTex = t; demDone = true; finalizeTerrain(); }, undefined, () => { demDone = true; finalizeTerrain(); });

    return () => {
      cancelled = true;
      scene.remove(stage);
      if (satTex) satTex.dispose();
      if (demTex) demTex.dispose();
      envTex.dispose();
      pmrem.dispose();
    };
  }, [gl, scene, data, dna.accent, dna.secondary, renderHandle]);

  useEffect(() => {
    if (!ready) return;
    const p = interpolate(frame, [0, durationFrames], [0, 1], { extrapolateRight: "clamp" });
    // Deep Google-Earth-style dive: starts at full Official India view -> dives super close to target zone!
    const eased = 1 - Math.pow(1 - p, 2.7);

    const ic = refs.current.indiaCenter;
    const tp = refs.current.targetPos;

    const lookX = ic.x + (tp.x - ic.x) * eased;
    const lookZ = ic.z + (tp.z - ic.z) * eased;
    const lookY = interpolate(eased, [0, 1], [0.15, 0.22]);

    const camY = interpolate(eased, [0, 0.75, 1], [9.4, 2.45, 2.05]);
    const camZOff = interpolate(eased, [0, 0.75, 1], [4.1, 2.35, 2.10]);
    const camXOff = interpolate(p, [0, 0.7, 1], [-0.4, 0.18, 0.42]);

    camera.position.set(lookX + camXOff, camY, lookZ + camZOff);
    camera.lookAt(lookX, lookY, lookZ);
    camera.updateMatrixWorld();

    if (refs.current.arcGeom && refs.current.arcDrawMax > 0) {
      const arcP = interpolate(p, [0.10, 0.56], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
      refs.current.arcGeom.setDrawRange(0, Math.floor(refs.current.arcDrawMax * arcP));
    }

    const animRing = (m: THREE.Mesh | null, offset: number) => {
      if (!m) return;
      const cyc = ((frame + offset) % 36) / 36;
      const sc = 0.45 + cyc * 2.2;
      m.scale.set(sc, sc, 1);
      (m.material as THREE.MeshStandardMaterial).opacity = (1 - cyc) * 0.92;
    };
    animRing(refs.current.pulseRing1, 0);
    animRing(refs.current.pulseRing2, 18);

    gl.render(scene, camera);
  }, [ready, frame, durationFrames, camera, gl, scene]);

  return null;
};

export const Earth3DMapRig: React.FC<{
  data: Earth3DMapData;
  dna: StyleDNA;
  durationFrames: number;
}> = ({ data, dna, durationFrames }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();

  return (
    <AbsoluteFill style={{ backgroundColor: "#05070C", overflow: "hidden" }}>
      <ThreeCanvas
        width={width}
        height={height}
        camera={{ fov: 40, near: 0.08, far: 120, position: [0, 9.4, 4.1] }}
        style={{ position: "absolute", inset: 0 }}
      >
        <Earth3DMapInner data={data} dna={dna} frame={frame} durationFrames={durationFrames} />
      </ThreeCanvas>

      <div style={{ position: "absolute", top: 168, left: 52, right: 52, pointerEvents: "none" }}>
        <div style={{ display: "inline-block", padding: "6px 14px", borderRadius: 8, background: "rgba(6, 9, 15, 0.86)", border: `1.5px solid ${dna.accent}`, fontFamily: FONT_MONO, fontSize: 17, fontWeight: 700, color: dna.accent, letterSpacing: 2, marginBottom: 8 }}>
          3D SATELLITE DIVE • {data.target_coords[1].toFixed(2)}°N, {data.target_coords[0].toFixed(2)}°E
        </div>
        <div style={{ fontFamily: FONT_HEAD, fontSize: 44, color: dna.text, lineHeight: 1.06, textShadow: "0 8px 28px rgba(0,0,0,0.92)" }}>
          {data.region_title}
        </div>
      </div>

      <div style={{ position: "absolute", left: 52, right: 52, bottom: 320, display: "flex", justifyContent: "space-between", alignItems: "center", background: "rgba(6, 9, 15, 0.90)", border: `2px solid ${dna.accent}77`, borderLeft: `8px solid ${dna.accent}`, borderRadius: 16, padding: "18px 24px", opacity: interpolate(frame, [10, 22], [0, 1], { extrapolateRight: "clamp" }), boxShadow: "0 20px 50px rgba(0,0,0,0.82)", pointerEvents: "none" }}>
        <div>
          <div style={{ fontFamily: FONT_MONO, fontSize: 16, color: dna.muted, letterSpacing: 1.6 }}>TARGET ZONE</div>
          <div style={{ fontFamily: FONT_HEAD, fontSize: 30, color: dna.text, marginTop: 4 }}>{data.target_label}</div>
          {data.origin_label ? <div style={{ fontFamily: FONT_MONO, fontSize: 16, color: dna.secondary, marginTop: 4 }}>ROUTE FROM: {data.origin_label}</div> : null}
        </div>
        {data.telemetry_metric ? (
          <div style={{ background: dna.accentSoft, border: `1.5px solid ${dna.accent}`, borderRadius: 12, padding: "10px 16px", fontFamily: FONT_HEAD, fontSize: 26, color: dna.accent }}>
            {data.telemetry_metric}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};