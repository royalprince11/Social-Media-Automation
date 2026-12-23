import React, { useEffect, useMemo } from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";

/* ============================================================================
 * ThreeEditorialScenes.tsx
 * Real Three.js + @remotion/three broadcast-grade 3D objects & data scenes
 * (proven rock-solid & fast under Remotion headless Chrome `angle` renderer):
 *   1. ThreePaymentCard3D  — extruded matte-emerald UPI card with metallic chip
 *   2. ThreeExtrudedBars3D — rising 3D lit architectural bar pillars + camera orbit
 *   3. ThreeBullionStack3D — 10x10 physical 3D emerald bullion stack ($138B)
 * ============================================================================ */

function buildPaymentCardTexture(): THREE.CanvasTexture | null {
  if (typeof document === "undefined") return null;
  const W = 1024;
  const H = 640;
  const c = document.createElement("canvas");
  c.width = W;
  c.height = H;
  const ctx = c.getContext("2d");
  if (!ctx) return null;

  // Deep emerald brushed metallic gradient
  const grad = ctx.createLinearGradient(0, 0, W, H);
  grad.addColorStop(0, "#064E3B");
  grad.addColorStop(0.45, "#047857");
  grad.addColorStop(1, "#022C22");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, H);

  // Subtle concentric payment wave arcs
  ctx.strokeStyle = "rgba(167,243,208,0.16)";
  ctx.lineWidth = 4;
  for (let r = 140; r <= 620; r += 68) {
    ctx.beginPath();
    ctx.arc(880, 140, r, 0, Math.PI * 2);
    ctx.stroke();
  }

  // Brushed EMV gold chip
  const cg = ctx.createLinearGradient(96, 200, 224, 300);
  cg.addColorStop(0, "#FDE68A");
  cg.addColorStop(0.5, "#D97706");
  cg.addColorStop(1, "#FEF3C7");
  ctx.fillStyle = cg;
  ctx.beginPath();
  ctx.roundRect(96, 212, 134, 98, 16);
  ctx.fill();
  ctx.strokeStyle = "rgba(120,53,15,0.45)";
  ctx.lineWidth = 4;
  ctx.strokeRect(128, 212, 70, 98);
  ctx.beginPath();
  ctx.moveTo(96, 261);
  ctx.lineTo(230, 261);
  ctx.stroke();

  // Crisp editorial typography
  ctx.fillStyle = "#A7F3D0";
  ctx.font = "900 30px Consolas, monospace";
  ctx.fillText("CROSS-BORDER CONCEPT", 96, 112);

  ctx.fillStyle = "#FFFFFF";
  ctx.font = "900 84px Impact, 'Arial Narrow', sans-serif";
  ctx.fillText("UPI GLOBAL", 96, 428);

  ctx.fillStyle = "#FCD34D";
  ctx.font = "800 36px Consolas, monospace";
  ctx.fillText("INR  ₹  ↔  C$  CAD", 96, 496);

  ctx.fillStyle = "rgba(255,255,255,0.72)";
  ctx.font = "700 24px Consolas, monospace";
  ctx.fillText("PROPOSED CEPA LINK · 2026", 96, 560);

  // Subtle gold hairline border
  ctx.strokeStyle = "rgba(253,230,138,0.52)";
  ctx.lineWidth = 8;
  ctx.strokeRect(18, 18, W - 36, H - 36);

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  tex.needsUpdate = true;
  return tex;
}

const CardSceneInner: React.FC<{ frame: number; dur: number }> = ({ frame, dur }) => {
  const { camera, gl, scene } = useThree();
  const faceTex = useMemo(() => buildPaymentCardTexture(), []);

  const cardGeo = useMemo(() => {
    const shape = new THREE.Shape();
    const w = 3.2;
    const h = 2.0;
    const r = 0.18;
    shape.moveTo(-w / 2 + r, -h / 2);
    shape.lineTo(w / 2 - r, -h / 2);
    shape.quadraticCurveTo(w / 2, -h / 2, w / 2, -h / 2 + r);
    shape.lineTo(w / 2, h / 2 - r);
    shape.quadraticCurveTo(w / 2, h / 2, w / 2 - r, h / 2);
    shape.lineTo(-w / 2 + r, h / 2);
    shape.quadraticCurveTo(-w / 2, h / 2, -w / 2, h / 2 - r);
    shape.lineTo(-w / 2, -h / 2 + r);
    shape.quadraticCurveTo(-w / 2, -h / 2, -w / 2 + r, -h / 2);
    return new THREE.ExtrudeGeometry(shape, {
      depth: 0.08,
      bevelEnabled: true,
      bevelThickness: 0.03,
      bevelSize: 0.03,
      bevelSegments: 4,
    });
  }, []);

  useEffect(() => {
    return () => {
      faceTex?.dispose();
      cardGeo.dispose();
    };
  }, [faceTex, cardGeo]);

  // Smooth lively orbital angle already angled at frame 0 (never flat/dead!)
  const rotY = interpolate(frame, [0, dur], [-0.42, 0.34], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const rotX = -0.18 + Math.sin(frame * 0.05) * 0.07;
  const rotZ = -0.12 + Math.cos(frame * 0.04) * 0.04;
  const bobY = Math.sin(frame * 0.07) * 0.10;
  const glintX = interpolate(frame % 75, [0, 75], [-5.5, 5.5]);

  useEffect(() => {
    camera.position.set(0, 0.25, 5.2);
    camera.lookAt(0, 0, 0);
    gl.render(scene, camera);
  }, [camera, gl, scene, frame, faceTex]);

  return (
    <>
      <ambientLight intensity={0.95} />
      <directionalLight position={[glintX, 3.2, 4.5]} intensity={2.4} color="#FFFBEB" />
      <directionalLight position={[-3.5, -2.0, 2.5]} intensity={0.85} color="#6EE7B7" />

      <group position={[0, bobY, 0]} rotation={[rotX, rotY, rotZ]}>
        {/* Extruded metallic dark-emerald card slab */}
        <mesh geometry={cardGeo} position={[0, 0, -0.04]}>
          <meshStandardMaterial color="#022C22" metalness={0.72} roughness={0.28} />
        </mesh>
        {/* Front printed card artwork plane */}
        <mesh position={[0, 0, 0.074]}>
          <planeGeometry args={[3.14, 1.94]} />
          <meshStandardMaterial
            key={faceTex ? "card-tex" : "card-fb"}
            map={faceTex || undefined}
            color={faceTex ? "#FFFFFF" : "#047857"}
            metalness={0.32}
            roughness={0.26}
          />
        </mesh>
        {/* Glowing gold orbital ring encircling the payment card */}
        <mesh rotation={[1.25, 0.35, frame * 0.025]}>
          <torusGeometry args={[2.18, 0.022, 16, 96]} />
          <meshBasicMaterial color="#FCD34D" transparent opacity={0.72} />
        </mesh>
      </group>
    </>
  );
};

/** Transparent-background floating 3D metallic payment card. */
export const ThreePaymentCard3D: React.FC<{
  width?: number;
  height?: number;
  durationFrames?: number;
}> = ({ width = 760, height = 520, durationFrames = 120 }) => {
  const frame = useCurrentFrame();
  return (
    <ThreeCanvas
      width={width}
      height={height}
      camera={{ fov: 36, near: 0.1, far: 50 }}
      style={{ backgroundColor: "transparent" }}
      gl={{ alpha: true, antialias: true }}
    >
      <CardSceneInner frame={frame} dur={Math.max(30, durationFrames)} />
    </ThreeCanvas>
  );
};

/* -------------------------------------------------------------------------- */
/* 2. ThreeExtrudedBars3D — True 3D Lit Rising Pillars with Projected Labels  */
/* -------------------------------------------------------------------------- */
export interface Bar3DDatum {
  label: string;
  valueLabel: string;
  value: number;
  isPeak?: boolean;
}

function getBarsCamera(frame: number, dur: number, count: number): { pos: THREE.Vector3; target: THREE.Vector3; spacing: number } {
  const t = Math.min(1, Math.max(0, frame / Math.max(1, dur)));
  const e = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
  const az = interpolate(e, [0, 1], [-0.28, 0.16]);
  const spacing = count >= 5 ? 1.32 : count >= 4 ? 1.52 : 1.72;
  const baseDist = count >= 5 ? 12.2 : count >= 4 ? 11.2 : 10.2;
  const dist = interpolate(e, [0, 1], [baseDist, baseDist - 0.55]);
  const pos = new THREE.Vector3(Math.sin(az) * dist, 3.6 + (1 - e) * 0.45, Math.cos(az) * dist);
  return { pos, target: new THREE.Vector3(0, 1.55, 0), spacing };
}

const BarsSceneInner: React.FC<{
  items: Bar3DDatum[];
  frame: number;
  dur: number;
  lo: number;
  hi: number;
}> = ({ items, frame, dur, lo, hi }) => {
  const { camera, gl, scene } = useThree();
  const { pos, target, spacing } = getBarsCamera(frame, dur, items.length);

  useEffect(() => {
    camera.position.copy(pos);
    camera.lookAt(target);
    camera.updateProjectionMatrix();
    gl.render(scene, camera);
  }, [camera, gl, scene, frame, pos.x, pos.y, pos.z]);

  const x0 = -((items.length - 1) * spacing) / 2;
  const rise = interpolate(frame, [0, Math.min(40, dur * 0.42)], [0.42, 1.0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const easedRise = 1 - Math.pow(1 - rise, 3);

  return (
    <>
      <ambientLight intensity={0.85} />
      <directionalLight position={[4.5, 8.5, 5.0]} intensity={2.2} color="#FFFBEB" />
      <directionalLight position={[-5.0, 3.0, -3.5]} intensity={0.85} color="#6EE7B7" />

      {/* Ground architectural desk grid */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]}>
        <planeGeometry args={[14, 9]} />
        <meshStandardMaterial color="#181614" roughness={0.88} metalness={0.08} transparent opacity={0.92} />
      </mesh>
      <gridHelper args={[14, 14, "#10B981", "#33302B"]} position={[0, 0.0, 0]} />

      {/* 3D Extruded Pillars */}
      {items.map((it, i) => {
        const normH = Math.max(0.18, (it.value - lo) / Math.max(0.01, hi - lo));
        const h = (0.75 + normH * 2.45) * easedRise;
        const x = x0 + i * spacing;
        const baseCol = it.isPeak ? "#D97706" : "#047857";
        const topCol = it.isPeak ? "#FDE68A" : "#6EE7B7";
        return (
          <group key={it.label} position={[x, 0, 0]}>
            <mesh position={[0, h / 2, 0]}>
              <boxGeometry args={[0.96, h, 0.96]} />
              <meshStandardMaterial color={baseCol} metalness={0.38} roughness={0.28} />
            </mesh>
            {/* Glowing crown cap */}
            <mesh position={[0, h + 0.055, 0]}>
              <boxGeometry args={[1.02, 0.11, 1.02]} />
              <meshStandardMaterial color={topCol} emissive={it.isPeak ? "#F59E0B" : "#10B981"} emissiveIntensity={0.65} metalness={0.4} roughness={0.2} />
            </mesh>
            {/* Contact shadow pad */}
            <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.01, 0]}>
              <planeGeometry args={[1.28, 1.28]} />
              <meshBasicMaterial color={it.isPeak ? "#F59E0B" : "#10B981"} transparent opacity={0.22} />
            </mesh>
          </group>
        );
      })}
    </>
  );
};

export const ThreeExtrudedBars3D: React.FC<{
  items: Bar3DDatum[];
  lo: number;
  hi: number;
  width?: number;
  height?: number;
  durationFrames?: number;
}> = ({ items, lo, hi, width = 992, height = 740, durationFrames = 130 }) => {
  const frame = useCurrentFrame();
  const dur = Math.max(30, durationFrames);
  const { pos, target, spacing } = getBarsCamera(frame, dur, items.length);

  const x0 = -((items.length - 1) * spacing) / 2;
  const rise = interpolate(frame, [0, Math.min(40, dur * 0.42)], [0.42, 1.0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const easedRise = 1 - Math.pow(1 - rise, 3);

  const labels = useMemo(() => {
    const cam = new THREE.PerspectiveCamera(34, width / height, 0.1, 100);
    cam.position.copy(pos);
    cam.lookAt(target);
    cam.updateMatrixWorld();
    cam.updateProjectionMatrix();

    return items.map((it, i) => {
      const normH = Math.max(0.18, (it.value - lo) / Math.max(0.01, hi - lo));
      const h = (0.75 + normH * 2.45) * easedRise;
      const x = x0 + i * spacing;
      const topPt = new THREE.Vector3(x, h + 0.42, 0).project(cam);
      const botPt = new THREE.Vector3(x, -0.35, 0.65).project(cam);
      return {
        ...it,
        tx: (topPt.x * 0.5 + 0.5) * width,
        ty: (-topPt.y * 0.5 + 0.5) * height,
        bx: (botPt.x * 0.5 + 0.5) * width,
        by: (-botPt.y * 0.5 + 0.5) * height,
      };
    });
  }, [items, lo, hi, width, height, pos.x, pos.y, pos.z, easedRise]);

  return (
    <div style={{ position: "relative", width, height, overflow: "hidden" }}>
      <ThreeCanvas
        width={width}
        height={height}
        camera={{ fov: 34, near: 0.1, far: 100 }}
        style={{ backgroundColor: "transparent" }}
        gl={{ alpha: true, antialias: true }}
      >
        <BarsSceneInner items={items} frame={frame} dur={dur} lo={lo} hi={hi} />
      </ThreeCanvas>

      {/* Projected crisp editorial floating labels */}
      {labels.map((lb) => (
        <React.Fragment key={lb.label}>
          <div
            style={{
              position: "absolute",
              left: Math.max(8, Math.min(width - 144, lb.tx - 68)),
              top: Math.max(12, Math.min(height - 90, lb.ty - 32)),
              width: 136,
              textAlign: "center",
              backgroundColor: lb.isPeak ? "#F59E0B" : "rgba(18,16,14,0.92)",
              color: lb.isPeak ? "#111111" : "#FFFFFF",
              border: lb.isPeak ? "2px solid #FEF3C7" : "1.5px solid #34D399",
              borderRadius: 6,
              padding: "5px 8px",
              fontFamily: "'Consolas', monospace",
              fontSize: 21,
              fontWeight: 900,
              boxShadow: "0 8px 20px rgba(0,0,0,0.45)",
              pointerEvents: "none",
            }}
          >
            {lb.valueLabel}
          </div>
          <div
            style={{
              position: "absolute",
              left: Math.max(8, Math.min(width - 136, lb.bx - 64)),
              top: lb.by - 8,
              width: 128,
              textAlign: "center",
              fontFamily: "'Consolas', monospace",
              fontSize: 17,
              fontWeight: 900,
              color: lb.isPeak ? "#FCD34D" : "#D6D3D1",
              textShadow: "0 2px 8px rgba(0,0,0,0.85)",
              pointerEvents: "none",
            }}
          >
            {lb.label}
          </div>
        </React.Fragment>
      ))}
    </div>
  );
};

/* -------------------------------------------------------------------------- */
/* 3. ThreeBullionStack3D — Real 3D 10x10 Emerald Bullion Blocks ($138B)      */
/* -------------------------------------------------------------------------- */
const BullionSceneInner: React.FC<{ frame: number; dur: number }> = ({ frame, dur }) => {
  const { camera, gl, scene } = useThree();
  const az = interpolate(frame, [0, dur], [0.58, 0.96], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const r = 10.6;

  useEffect(() => {
    camera.position.set(Math.sin(az) * r, 7.6, Math.cos(az) * r);
    camera.lookAt(0, 0.85, 0);
    camera.updateProjectionMatrix();
    gl.render(scene, camera);
  }, [camera, gl, scene, frame, az]);

  // Pre-build 10x10 blocks using InstancedMesh? Pure 100 meshes is tiny & ultra-safe in Three.js
  const wave = interpolate(frame, [0, Math.min(36, dur * 0.4)], [0.35, 1.0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const blocks = useMemo(() => {
    const arr: Array<{ x: number; z: number; idx: number; even: boolean }> = [];
    for (let row = 0; row < 10; row++) {
      for (let col = 0; col < 10; col++) {
        arr.push({
          x: (col - 4.5) * 0.62,
          z: (row - 4.5) * 0.62,
          idx: row + col,
          even: (row + col) % 2 === 0,
        });
      }
    }
    return arr;
  }, []);

  return (
    <>
      <ambientLight intensity={0.9} />
      <directionalLight position={[6, 12, 5]} intensity={2.2} color="#FFFBEB" />
      <directionalLight position={[-6, 4, -5]} intensity={0.75} color="#6EE7B7" />

      {/* Walnut pedestal plate */}
      <mesh position={[0, -0.18, 0]}>
        <boxGeometry args={[6.9, 0.34, 6.9]} />
        <meshStandardMaterial color="#241E18" roughness={0.78} metalness={0.12} />
      </mesh>
      <mesh position={[0, -0.01, 0]}>
        <boxGeometry args={[6.96, 0.04, 6.96]} />
        <meshStandardMaterial color="#D97706" roughness={0.35} metalness={0.72} />
      </mesh>

      {/* 100 UNIFORM factual emerald blocks (1 block = $1.38B, NO arbitrary subset color!) */}
      {blocks.map((b) => {
        const localT = Math.min(1, Math.max(0.28, wave * 1.45 - b.idx * 0.032));
        const h = 1.65 * localT;
        return (
          <mesh key={`${b.x}_${b.z}`} position={[b.x, h / 2, b.z]}>
            <boxGeometry args={[0.51, h, 0.51]} />
            <meshStandardMaterial
              color={b.even ? "#059669" : "#047857"}
              metalness={0.46}
              roughness={0.22}
            />
          </mesh>
        );
      })}
    </>
  );
};

export const ThreeBullionStack3D: React.FC<{
  width?: number;
  height?: number;
  durationFrames?: number;
}> = ({ width = 992, height = 560, durationFrames = 130 }) => {
  const frame = useCurrentFrame();
  return (
    <ThreeCanvas
      width={width}
      height={height}
      camera={{ fov: 32, near: 0.1, far: 100 }}
      style={{ backgroundColor: "transparent" }}
      gl={{ alpha: true, antialias: true }}
    >
      <BullionSceneInner frame={frame} dur={Math.max(30, durationFrames)} />
    </ThreeCanvas>
  );
};
