import React, { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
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

const FONT_HEAD = "'Arial Black', 'Impact', 'Segoe UI', sans-serif";
const FONT_MONO = "'Consolas', 'Courier New', monospace";

interface GlbStudioData {
  glb_url: string;
  eyebrow?: string;
  title: string;
  callouts: string[];
  explode?: boolean;
  is_human?: boolean;
  animation_name?: string;
  rotate_y_offset?: number;
}

function createSoftParticleTexture(): THREE.CanvasTexture {
  const cv = document.createElement("canvas");
  cv.width = 64;
  cv.height = 64;
  const ctx = cv.getContext("2d")!;
  const grad = ctx.createRadialGradient(32, 32, 2, 32, 32, 30);
  grad.addColorStop(0, "rgba(255,255,255,1)");
  grad.addColorStop(0.4, "rgba(255,255,255,0.5)");
  grad.addColorStop(1, "rgba(255,255,255,0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(cv);
}

// =========================================================================
// REAL 3D RIG A: ANIMATED 3D HUMAN / PBR HARDWARE STUDIO (Shadows + Particles + Cyclorama!)
// =========================================================================
const GlbStudioInner: React.FC<{
  data: GlbStudioData;
  dna: StyleDNA;
  frame: number;
  fps: number;
  durationFrames: number;
  onProjectedAnchors: (pts: Array<{ x: number; y: number }>) => void;
}> = ({ data, dna, frame, fps, durationFrames, onProjectedAnchors }) => {
  const { gl, scene, camera } = useThree();
  const [renderHandle] = useState(() => delayRender(`V5-3D:${data.glb_url}`));
  const [loaded, setLoaded] = useState(false);

  const stateRef = useRef<{
    root: THREE.Group | null;
    mixer: THREE.AnimationMixer | null;
    parts: Array<{ mesh: THREE.Object3D; basePos: THREE.Vector3; explodeVec: THREE.Vector3 }>;
    anchors: THREE.Object3D[];
    particles: THREE.Points | null;
    ring: THREE.Mesh | null;
    centerY: number;
    ready: boolean;
  }>({ root: null, mixer: null, parts: [], anchors: [], particles: null, ring: null, centerY: 1.35, ready: false });

  useEffect(() => {
    let cancelled = false;
    scene.background = new THREE.Color(dna.bg);
    scene.fog = new THREE.FogExp2(dna.bg, 0.048);

    gl.toneMapping = THREE.ACESFilmicToneMapping;
    gl.toneMappingExposure = 1.28;
    gl.shadowMap.enabled = true;
    gl.shadowMap.type = THREE.PCFSoftShadowMap;

    const pmrem = new THREE.PMREMGenerator(gl);
    const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environment = envTex;

    const stage = new THREE.Group();
    scene.add(stage);

    // 1. Curved Architectural Studio Dome Backdrop (Kills empty black void!)
    const domeGeo = new THREE.CylinderGeometry(9.5, 9.5, 14, 48, 1, true);
    const domeMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color(dna.bgAlt),
      roughness: 0.85,
      metalness: 0.08,
      side: THREE.BackSide,
    });
    const dome = new THREE.Mesh(domeGeo, domeMat);
    dome.position.y = 6.5;
    stage.add(dome);

    // 2. Reflective Shadow-Catching Studio Floor + Elevated Pedestal Ring
    const floor = new THREE.Mesh(
      new THREE.CircleGeometry(12, 64),
      new THREE.MeshStandardMaterial({ color: "#121621", metalness: 0.55, roughness: 0.30 })
    );
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    stage.add(floor);

    const plinth = new THREE.Mesh(
      new THREE.CylinderGeometry(1.55, 1.72, 0.14, 64),
      new THREE.MeshStandardMaterial({ color: "#1a2030", metalness: 0.72, roughness: 0.24 })
    );
    plinth.position.y = 0.07;
    plinth.receiveShadow = true;
    plinth.castShadow = true;
    stage.add(plinth);

    const ring = new THREE.Mesh(
      new THREE.TorusGeometry(1.62, 0.022, 16, 96),
      new THREE.MeshStandardMaterial({
        color: new THREE.Color(dna.accent),
        emissive: new THREE.Color(dna.accent),
        emissiveIntensity: 2.6,
        roughness: 0.18,
      })
    );
    ring.rotation.x = Math.PI / 2;
    ring.position.y = 0.14;
    stage.add(ring);
    stateRef.current.ring = ring;

    // 3. Atmospheric 3D Floating Dust / Ember Particles (Instant cinematic depth!)
    const pCount = 110;
    const pPos = new Float32Array(pCount * 3);
    for (let i = 0; i < pCount; i++) {
      const ang = (i * 2.39996) % (Math.PI * 2);
      const rad = 1.4 + ((i * 37) % 100) * 0.038;
      pPos[i * 3] = Math.cos(ang) * rad;
      pPos[i * 3 + 1] = 0.25 + ((i * 53) % 100) * 0.042;
      pPos[i * 3 + 2] = Math.sin(ang) * rad;
    }
    const pGeo = new THREE.BufferGeometry();
    pGeo.setAttribute("position", new THREE.BufferAttribute(pPos, 3));
    const pTex = createSoftParticleTexture();
    const pMat = new THREE.PointsMaterial({
      color: new THREE.Color(dna.accent),
      size: 0.11,
      map: pTex,
      transparent: true,
      opacity: 0.72,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });
    const particles = new THREE.Points(pGeo, pMat);
    stage.add(particles);
    stateRef.current.particles = particles;

    // 4. Cinema 4-Point Lighting + Real Shadow Casting Key Light
    const amb = new THREE.HemisphereLight("#dbeafe", "#1e1b18", 0.65);
    const key = new THREE.DirectionalLight("#fff6e8", 3.0);
    key.position.set(4.0, 7.2, 5.2);
    key.castShadow = true;
    key.shadow.mapSize.set(1024, 1024);
    key.shadow.camera.near = 1;
    key.shadow.camera.far = 20;
    key.shadow.camera.left = -4;
    key.shadow.camera.right = 4;
    key.shadow.camera.top = 5;
    key.shadow.camera.bottom = -2;
    key.shadow.bias = -0.0005;

    const rim = new THREE.SpotLight(dna.accent, 34, 18, Math.PI / 3.2, 0.65);
    rim.position.set(-3.6, 5.0, -4.4);
    const fill = new THREE.DirectionalLight(dna.secondary, 1.4);
    fill.position.set(-4.5, 2.8, 3.6);
    const backHalo = new THREE.PointLight(dna.accent, 18, 12);
    backHalo.position.set(0, 2.2, -3.5);
    stage.add(amb, key, rim, fill, backHalo);

    const modelRoot = new THREE.Group();
    stage.add(modelRoot);
    stateRef.current.root = modelRoot;

    const loader = new GLTFLoader();
    loader.load(
      staticFile(data.glb_url),
      (gltf) => {
        if (cancelled) return;
        const obj = gltf.scene;
        obj.traverse((child) => {
          const m = child as THREE.Mesh;
          if (m.isMesh) {
            m.castShadow = true;
            m.receiveShadow = true;
          }
        });

        modelRoot.add(obj);
        if (data.rotate_y_offset) {
          obj.rotation.y = data.rotate_y_offset;
        }
        modelRoot.updateMatrixWorld(true);

        // Bind real skeletal AnimationMixer if GLB has animations (Soldier / CesiumMan!)
        if (gltf.animations && gltf.animations.length > 0) {
          const mixer = new THREE.AnimationMixer(obj);
          const prefName = (data.animation_name || "").toLowerCase();
          const clip =
            (prefName && gltf.animations.find((a) => a.name.toLowerCase().includes(prefName))) ||
            gltf.animations.find((a) => /walk|run/i.test(a.name)) ||
            gltf.animations[0];
          const act = mixer.clipAction(clip);
          act.play();
          mixer.setTime(0.05);
          stateRef.current.mixer = mixer;
        }

        // Normalize & stand cleanly on top of the circular pedestal (y = 0.14)
        modelRoot.updateMatrixWorld(true);
        const box = new THREE.Box3().setFromObject(obj);
        const sz = new THREE.Vector3();
        box.getSize(sz);
        const maxDim = Math.max(sz.x, sz.y, sz.z, 0.001);
        const targetH = data.is_human ? 2.60 : 2.02;
        const sc = targetH / maxDim;
        obj.scale.setScalar(sc);

        modelRoot.updateMatrixWorld(true);
        const box2 = new THREE.Box3().setFromObject(obj);
        const c2 = new THREE.Vector3();
        box2.getCenter(c2);
        obj.position.set(-c2.x, -box2.min.y + 0.145, -c2.z);
        modelRoot.updateMatrixWorld(true);

        const fb = new THREE.Box3().setFromObject(obj);
        const fc = new THREE.Vector3();
        fb.getCenter(fc);
        stateRef.current.centerY = fc.y;

        // Multi-part mechanical explode ONLY for non-skinned hardware models
        const meshes: THREE.Mesh[] = [];
        obj.traverse((ch) => {
          const m = ch as THREE.Mesh;
          if (m.isMesh && !(m as THREE.SkinnedMesh).isSkinnedMesh) {
            meshes.push(m);
          }
        });
        stateRef.current.parts = meshes.map((m, idx) => {
          const mb = new THREE.Box3().setFromObject(m);
          const mc = new THREE.Vector3();
          mb.getCenter(mc);
          const dir = mc.clone().sub(fc);
          if (dir.length() < 0.04) dir.set(Math.cos(idx * 2.1) * 0.3, 0.3, Math.sin(idx * 2.1) * 0.3);
          dir.normalize().multiplyScalar(0.14 / sc);
          return { mesh: m, basePos: m.position.clone(), explodeVec: dir };
        });

        // Surface-locked 3D anchors right on the actual normalized model silhouette!
        const hSpan = Math.max(0.4, fb.max.y - fb.min.y);
        const wSpan = Math.max(0.25, fb.max.x - fb.min.x);
        const zFront = Math.max(0.12, (fb.max.z - fb.min.z) * 0.35);
        const anchorLocalPts = [
          new THREE.Vector3(-wSpan * 0.18, fb.min.y + hSpan * 0.82, zFront),
          new THREE.Vector3(wSpan * 0.22, fb.min.y + hSpan * 0.54, zFront),
          new THREE.Vector3(-wSpan * 0.14, fb.min.y + hSpan * (data.is_human ? 0.10 : 0.24), zFront),
        ];
        stateRef.current.anchors = anchorLocalPts.map((pt) => {
          const a = new THREE.Object3D();
          a.position.copy(pt);
          modelRoot.add(a);
          return a;
        });

        stateRef.current.ready = true;
        setLoaded(true);
        continueRender(renderHandle);
      },
      undefined,
      () => {
        if (!cancelled) {
          stateRef.current.ready = true;
          setLoaded(true);
          continueRender(renderHandle);
        }
      }
    );

    return () => {
      cancelled = true;
      scene.remove(stage);
      pTex.dispose();
      envTex.dispose();
      pmrem.dispose();
    };
  }, [gl, scene, data.glb_url, data.is_human, data.animation_name, data.rotate_y_offset, dna.bg, dna.bgAlt, dna.accent, dna.secondary, renderHandle]);

  useEffect(() => {
    const st = stateRef.current;
    if (!st.ready || !st.root) return;

    // Advance skeletal animation deterministically!
    if (st.mixer) {
      st.mixer.setTime((frame / Math.max(1, fps)) * 1.15);
    }

    const p = interpolate(frame, [0, durationFrames], [0, 1], { extrapolateRight: "clamp" });
    const camAngle = interpolate(p, [0, 0.5, 1], [-0.46, 0.10, 0.52]);
    const camDist = interpolate(p, [0, 0.45, 0.85, 1], [6.4, 5.15, 5.35, 6.0]);
    const camY = interpolate(p, [0, 0.5, 1], [st.centerY + 0.45, st.centerY + 0.12, st.centerY + 0.55]);

    camera.position.set(Math.sin(camAngle) * camDist, camY, Math.cos(camAngle) * camDist);
    camera.lookAt(0, st.centerY + 0.10, 0);
    camera.updateMatrixWorld();

    st.root.rotation.y = data.is_human ? interpolate(p, [0, 1], [-0.12, 0.18]) : interpolate(p, [0, 1], [-0.28, 0.48]);

    if (data.explode && !data.is_human && st.parts.length >= 2) {
      const expMult = interpolate(p, [0, 0.25, 0.48, 0.74, 0.92, 1], [0, 0, 1, 1, 0, 0]);
      for (const pt of st.parts) {
        pt.mesh.position.copy(pt.basePos).addScaledVector(pt.explodeVec, expMult);
      }
    }

    if (st.particles) {
      st.particles.rotation.y = p * 0.55;
      st.particles.position.y = Math.sin(p * Math.PI * 2) * 0.14;
    }
    if (st.ring) {
      const s = 1 + Math.sin(p * Math.PI * 4) * 0.025;
      st.ring.scale.set(s, s, 1);
    }

    st.root.updateMatrixWorld(true);
    gl.render(scene, camera);

    const projected = st.anchors.map((a) => {
      const wp = new THREE.Vector3();
      a.getWorldPosition(wp);
      wp.project(camera);
      return {
        x: Math.round(((wp.x + 1) * 0.5) * 1080),
        y: Math.round(((1 - wp.y) * 0.5) * 1920),
      };
    });
    onProjectedAnchors(projected);
  }, [loaded, frame, fps, durationFrames, data.explode, data.is_human, camera, gl, scene, onProjectedAnchors]);

  return null;
};

export const GlbStudio3DRig: React.FC<{
  data: GlbStudioData;
  dna: StyleDNA;
  durationFrames: number;
}> = ({ data, dna, durationFrames }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const [pts, setPts] = useState<Array<{ x: number; y: number }>>([
    { x: 510, y: 660 },
    { x: 560, y: 920 },
    { x: 510, y: 1180 },
  ]);

  const calloutY = [550, 880, 1210];
  const calloutSide: Array<"left" | "right"> = ["left", "right", "left"];

  return (
    <AbsoluteFill style={{ backgroundColor: dna.bg, overflow: "hidden" }}>
      <ThreeCanvas
        width={width}
        height={height}
        camera={{ fov: 36, near: 0.1, far: 100, position: [0, 1.8, 6.2] }}
        style={{ position: "absolute", inset: 0 }}
      >
        <GlbStudioInner
          data={data}
          dna={dna}
          frame={frame}
          fps={fps}
          durationFrames={durationFrames}
          onProjectedAnchors={setPts}
        />
      </ThreeCanvas>

      {/* Top Safe Header Band (Strictly y=168..310 — NEVER touches 3D hero!) */}
      <div style={{ position: "absolute", top: 168, left: 52, right: 52, opacity: interpolate(frame, [0, 10], [0, 1], { extrapolateRight: "clamp" }), pointerEvents: "none" }}>
        <div style={{ display: "inline-block", padding: "6px 14px", borderRadius: 8, background: dna.accentSoft, border: `1.5px solid ${dna.accent}`, fontFamily: FONT_MONO, fontSize: 18, fontWeight: 700, color: dna.accent, letterSpacing: 2, marginBottom: 8 }}>
          {data.eyebrow || "REAL 3D STAGE"}
        </div>
        <div style={{ fontFamily: FONT_HEAD, fontSize: 44, color: dna.text, lineHeight: 1.06, textShadow: "0 8px 28px rgba(0,0,0,0.9)" }}>
          {data.title}
        </div>
      </div>

      {/* Surface-Locked 3D Callout Pointers */}
      <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
        {(data.callouts || []).slice(0, 3).map((label, idx) => {
          const p = interpolate(frame, [14 + idx * 9, 28 + idx * 9], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
          if (p <= 0.02) return null;
          const pt = pts[idx] || { x: 540, y: calloutY[idx] };
          const ax = Math.max(300, Math.min(780, pt.x));
          const ay = Math.max(460, Math.min(1320, pt.y));
          const side = calloutSide[idx];
          const boxW = 330;
          const bx = side === "left" ? 38 : 1080 - 38 - boxW;
          const by = calloutY[idx];
          const attachX = side === "left" ? bx + boxW : bx;
          const attachY = by + 29;
          const col = idx === 1 ? dna.secondary : dna.accent;
          const lx = ax + (attachX - ax) * p;
          const ly = ay + (attachY - ay) * p;

          return (
            <g key={idx} opacity={p}>
              <circle cx={ax} cy={ay} r={12} fill="none" stroke={col} strokeWidth={2.5} opacity={0.9} />
              <circle cx={ax} cy={ay} r={5} fill="#FFFFFF" />
              <line x1={ax} y1={ay} x2={lx} y2={ly} stroke={col} strokeWidth={3} />
              <rect x={bx} y={by} width={boxW} height={58} rx={12} fill="rgba(8,11,18,0.88)" stroke={col} strokeWidth={2} />
              <rect x={side === "left" ? bx : bx + boxW - 7} y={by + 4} width={7} height={50} rx={3} fill={col} />
              <text x={bx + 18} y={by + 37} fill="#F8FAFC" fontFamily={FONT_MONO} fontSize={20} fontWeight="bold">
                {label}
              </text>
            </g>
          );
        })}
      </svg>
    </AbsoluteFill>
  );
};

// =========================================================================
// REAL 3D RIG B: NON-BOXY BEVELED 3D CYLINDRICAL PILLARS + ZERO-OVERLAP EVIDENCE SLAB
// =========================================================================
interface Data3DStageData {
  eyebrow?: string;
  hero_number: number;
  hero_suffix?: string;
  hero_label: string;
  bars: Array<{ label: string; value_text: string; height_pct: number; is_hero?: boolean }>;
  card_source?: string;
  card_headline: string;
}

function createEvidenceCardTexture(source: string, headline: string, accentHex: string): THREE.CanvasTexture {
  const cv = document.createElement("canvas");
  cv.width = 1024;
  cv.height = 480;
  const ctx = cv.getContext("2d")!;

  const grad = ctx.createLinearGradient(0, 0, 1024, 480);
  grad.addColorStop(0, "#1a2233");
  grad.addColorStop(1, "#090d16");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 1024, 480);

  ctx.strokeStyle = accentHex;
  ctx.lineWidth = 10;
  ctx.strokeRect(14, 14, 996, 452);

  ctx.fillStyle = accentHex;
  ctx.fillRect(54, 52, 16, 40);
  ctx.font = "bold 32px Consolas, monospace";
  ctx.fillText(source.toUpperCase(), 88, 84);

  ctx.fillStyle = "#F8FAFC";
  ctx.font = "bold 44px 'Segoe UI', Arial, sans-serif";
  const words = headline.split(" ");
  let line = "";
  let y = 178;
  for (const w of words) {
    const test = line ? `${line} ${w}` : w;
    if (ctx.measureText(test).width > 900 && line) {
      ctx.fillText(line, 56, y);
      line = w;
      y += 60;
    } else {
      line = test;
    }
  }
  if (line) ctx.fillText(line, 56, y);

  ctx.fillStyle = accentHex;
  ctx.fillRect(56, 396, 260, 10);

  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

const Data3DStageInner: React.FC<{
  data: Data3DStageData;
  dna: StyleDNA;
  frame: number;
  durationFrames: number;
}> = ({ data, dna, frame, durationFrames }) => {
  const { gl, scene, camera } = useThree();
  const refs = useRef<{
    bars: Array<{ mesh: THREE.Mesh; ring: THREE.Mesh; targetH: number }>;
    card: THREE.Mesh | null;
  }>({ bars: [], card: null });

  useEffect(() => {
    scene.background = new THREE.Color(dna.bg);
    scene.fog = new THREE.FogExp2(dna.bg, 0.048);
    gl.toneMapping = THREE.ACESFilmicToneMapping;
    gl.toneMappingExposure = 1.24;
    gl.shadowMap.enabled = true;
    gl.shadowMap.type = THREE.PCFSoftShadowMap;

    const pmrem = new THREE.PMREMGenerator(gl);
    const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environment = envTex;

    const grp = new THREE.Group();
    scene.add(grp);

    const floor = new THREE.Mesh(
      new THREE.CircleGeometry(14, 64),
      new THREE.MeshStandardMaterial({ color: "#101420", metalness: 0.62, roughness: 0.25 })
    );
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    grp.add(floor);

    const grid = new THREE.PolarGridHelper(6.5, 16, 6, 64, new THREE.Color(dna.accent), new THREE.Color("#252d3d"));
    grid.position.y = 0.008;
    (grid.material as THREE.Material).transparent = true;
    (grid.material as THREE.Material).opacity = 0.30;
    grp.add(grid);

    const key = new THREE.DirectionalLight("#fff6e8", 2.8);
    key.position.set(4.5, 8.0, 6.0);
    key.castShadow = true;
    const rim = new THREE.DirectionalLight(dna.accent, 3.0);
    rim.position.set(-5, 5, -5);
    const fill = new THREE.PointLight(dna.secondary, 10, 16);
    fill.position.set(0, 3.2, 4.5);
    grp.add(new THREE.HemisphereLight("#dbeafe", "#141210", 0.55), key, rim, fill);

    // Smooth Metallic Cylindrical Pedestal Pillars (Zero boxy Lego look!)
    const barEntries: Array<{ mesh: THREE.Mesh; ring: THREE.Mesh; targetH: number }> = [];
    const n = data.bars.length;
    const spacing = 1.65;
    data.bars.forEach((b, idx) => {
      const x = (idx - (n - 1) / 2) * spacing;
      const targetH = 0.45 + (b.height_pct / 100) * 1.45;
      const col = b.is_hero ? dna.accent : dna.secondary;

      // Base circular pedestal pad
      const pad = new THREE.Mesh(
        new THREE.CylinderGeometry(0.56, 0.64, 0.12, 40),
        new THREE.MeshStandardMaterial({ color: "#1e2436", metalness: 0.8, roughness: 0.25 })
      );
      pad.position.set(x, 0.06, 0.8);
      pad.receiveShadow = true;
      grp.add(pad);

      const mesh = new THREE.Mesh(
        new THREE.CylinderGeometry(0.40, 0.45, 1.0, 40),
        new THREE.MeshStandardMaterial({
          color: new THREE.Color(col),
          metalness: 0.78,
          roughness: 0.18,
          emissive: new THREE.Color(col),
          emissiveIntensity: b.is_hero ? 0.38 : 0.16,
        })
      );
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      mesh.position.set(x, 0.12, 0.8);
      grp.add(mesh);

      const ring = new THREE.Mesh(
        new THREE.TorusGeometry(0.45, 0.032, 16, 48),
        new THREE.MeshStandardMaterial({
          color: "#ffffff",
          emissive: new THREE.Color(col),
          emissiveIntensity: 2.6,
          roughness: 0.12,
        })
      );
      ring.rotation.x = Math.PI / 2;
      ring.position.set(x, 0.16, 0.8);
      grp.add(ring);
      barEntries.push({ mesh, ring, targetH });
    });
    refs.current.bars = barEntries;

    // Floating 3D Evidence Slab positioned cleanly in mid-stage (y=2.35, z=-1.1 — ZERO collision with top stat!)
    const cardTex = createEvidenceCardTexture(data.card_source || "VERIFIED RECORD", data.card_headline, dna.accent);
    const cardMat = new THREE.MeshStandardMaterial({
      map: cardTex,
      roughness: 0.26,
      metalness: 0.15,
      emissive: new THREE.Color("#ffffff"),
      emissiveMap: cardTex,
      emissiveIntensity: 0.58,
    });
    const sideMat = new THREE.MeshStandardMaterial({ color: dna.accent, metalness: 0.85, roughness: 0.22 });
    const cardMesh = new THREE.Mesh(
      new THREE.BoxGeometry(2.92, 1.42, 0.09),
      [sideMat, sideMat, sideMat, sideMat, cardMat, sideMat]
    );
    cardMesh.position.set(0, 2.38, -1.15);
    cardMesh.castShadow = true;
    grp.add(cardMesh);
    refs.current.card = cardMesh;

    return () => {
      scene.remove(grp);
      cardTex.dispose();
      envTex.dispose();
      pmrem.dispose();
    };
  }, [gl, scene, data, dna.bg, dna.accent, dna.secondary]);

  useEffect(() => {
    const p = interpolate(frame, [0, durationFrames], [0, 1], { extrapolateRight: "clamp" });
    const ang = interpolate(p, [0, 0.5, 1], [-0.30, 0.04, 0.28]);
    const dist = interpolate(p, [0, 0.5, 1], [9.1, 8.5, 8.8]);
    const camY = interpolate(p, [0, 1], [2.55, 2.95]);

    camera.position.set(Math.sin(ang) * dist, camY, Math.cos(ang) * dist);
    camera.lookAt(0, 1.55, 0);
    camera.updateMatrixWorld();

    refs.current.bars.forEach((b, idx) => {
      const grow = interpolate(frame, [6 + idx * 7, 34 + idx * 7], [0.05, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
      const eased = 1 - Math.pow(1 - grow, 3);
      const curH = b.targetH * eased;
      b.mesh.scale.y = Math.max(0.05, curH);
      b.mesh.position.y = 0.12 + curH * 0.5;
      b.ring.position.y = 0.12 + curH + 0.02;
    });

    if (refs.current.card) {
      refs.current.card.position.y = 2.38 + Math.sin(p * Math.PI * 2) * 0.06;
      refs.current.card.rotation.y = interpolate(p, [0, 1], [0.14, -0.12]);
    }

    gl.render(scene, camera);
  }, [frame, durationFrames, camera, gl, scene]);

  return null;
};

export const Data3DStageRig: React.FC<{
  data: Data3DStageData;
  dna: StyleDNA;
  durationFrames: number;
}> = ({ data, dna, durationFrames }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const countProg = interpolate(frame, [4, 34], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const curNum = Math.round(data.hero_number * (1 - Math.pow(1 - countProg, 3)));

  return (
    <AbsoluteFill style={{ backgroundColor: dna.bg, overflow: "hidden" }}>
      <ThreeCanvas
        width={width}
        height={height}
        camera={{ fov: 38, near: 0.1, far: 100, position: [0, 2.6, 8.4] }}
        style={{ position: "absolute", inset: 0 }}
      >
        <Data3DStageInner data={data} dna={dna} frame={frame} durationFrames={durationFrames} />
      </ThreeCanvas>

      {/* Top Safe Stat Band (Strictly y=160..395 — 100% clear above the 3D Evidence Slab!) */}
      <div style={{ position: "absolute", top: 162, left: 52, right: 52, textAlign: "center", pointerEvents: "none" }}>
        <div style={{ display: "inline-block", padding: "6px 16px", borderRadius: 999, background: dna.accentSoft, border: `1.5px solid ${dna.accent}`, fontFamily: FONT_MONO, fontSize: 17, fontWeight: 700, color: dna.accent, letterSpacing: 2 }}>
          {data.eyebrow || "3D DATA BREAKDOWN"}
        </div>
        <div style={{ fontFamily: FONT_HEAD, fontSize: 104, lineHeight: 1.0, color: dna.accent, marginTop: 8, textShadow: `0 12px 44px ${dna.accent}55` }}>
          {curNum}
          {data.hero_suffix || ""}
        </div>
        <div style={{ fontFamily: FONT_HEAD, fontSize: 28, color: dna.text, letterSpacing: 1.2, textShadow: "0 6px 20px rgba(0,0,0,0.9)" }}>
          {data.hero_label}
        </div>
      </div>

      {/* Crisp Bar Legend Dock Above Captions */}
      <div style={{ position: "absolute", left: 52, right: 52, bottom: 324, display: "flex", justifyContent: "center", gap: 18, pointerEvents: "none" }}>
        {data.bars.map((b, idx) => {
          const col = b.is_hero ? dna.accent : dna.secondary;
          return (
            <div key={idx} style={{ flex: 1, background: "rgba(8, 11, 18, 0.90)", border: `2px solid ${col}88`, borderTop: `6px solid ${col}`, borderRadius: 14, padding: "14px 16px", textAlign: "center" }}>
              <div style={{ fontFamily: FONT_MONO, fontSize: 16, color: dna.muted }}>{b.label}</div>
              <div style={{ fontFamily: FONT_HEAD, fontSize: 28, color: col, marginTop: 4 }}>{b.value_text}</div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};