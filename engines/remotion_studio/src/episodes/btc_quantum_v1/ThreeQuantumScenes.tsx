import React, { useEffect, useMemo } from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import { CLAMP, FONT_DISPLAY, FONT_MONO } from "./theme";

/* ============================================================================
 * ThreeQuantumScenes.tsx
 * Three bespoke, zero-cost procedural Three.js / React Three Fiber 3D explainers:
 *   1. ThreeBitcoinQuantumShield3D — Metallic 3D Bitcoin coin orbited by glowing
 *      quantum Bloch-sphere qubit rings & warning pulse particles.
 *   2. ThreePriceCrashCanyon3D — Extruded 3D Bitcoin price-crash timeline columns
 *      ($126K Oct 2025 ATH -> $87.6K Jan -> $59.5K Dec 2 -> $49.2K Dec 4 -> ~$44K)
 *      with glowing crimson trend ribbon & deterministic projected HTML labels.
 *   3. ThreeQuantumCryostat3D — Multi-tier gold dilution-refrigerator quantum
 *      processor chandelier surrounded by an emerald post-quantum defense shield.
 * ============================================================================ */

function buildBitcoinFaceTexture(): THREE.CanvasTexture | null {
  try {
    const S = 512;
    const canvas = document.createElement("canvas");
    canvas.width = S;
    canvas.height = S;
    const ctx = canvas.getContext("2d");
    if (!ctx) return null;

    // Rich brushed gold-amber radial gradient
    const grad = ctx.createRadialGradient(S * 0.36, S * 0.32, S * 0.05, S * 0.5, S * 0.5, S * 0.52);
    grad.addColorStop(0, "#FFE08A");
    grad.addColorStop(0.45, "#F7931A");
    grad.addColorStop(0.84, "#B45309");
    grad.addColorStop(1, "#78350F");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, S, S);

    // Concentric circuit rings
    ctx.strokeStyle = "rgba(255, 240, 195, 0.38)";
    ctx.lineWidth = 6;
    ctx.beginPath();
    ctx.arc(S / 2, S / 2, S * 0.44, 0, Math.PI * 2);
    ctx.stroke();

    ctx.strokeStyle = "rgba(80, 34, 4, 0.42)";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(S / 2, S / 2, S * 0.38, 0, Math.PI * 2);
    ctx.stroke();

    // Circuit radial ticks
    for (let i = 0; i < 36; i++) {
      const a = (i / 36) * Math.PI * 2;
      ctx.strokeStyle = i % 3 === 0 ? "rgba(255,245,210,0.46)" : "rgba(92,40,6,0.34)";
      ctx.lineWidth = i % 3 === 0 ? 4 : 2;
      ctx.beginPath();
      ctx.moveTo(S / 2 + Math.cos(a) * S * 0.39, S / 2 + Math.sin(a) * S * 0.39);
      ctx.lineTo(S / 2 + Math.cos(a) * S * 0.43, S / 2 + Math.sin(a) * S * 0.43);
      ctx.stroke();
    }

    // Crisp embossed Bitcoin "₿" symbol
    ctx.save();
    ctx.translate(S / 2, S / 2 + 12);
    ctx.rotate(-0.18);
    ctx.font = "900 280px Impact, Arial Black, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillStyle = "rgba(70, 28, 2, 0.55)";
    ctx.fillText("₿", 8, 10);
    ctx.fillStyle = "#FFF7DC";
    ctx.fillText("₿", 0, 0);
    ctx.restore();

    const tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.needsUpdate = true;
    return tex;
  } catch {
    return null;
  }
}

const CoinQuantumScene: React.FC<{ frame: number; dur: number }> = ({ frame, dur }) => {
  const { camera, gl, scene } = useThree();
  const faceTex = useMemo(() => buildBitcoinFaceTexture(), []);

  useEffect(() => {
    return () => {
      faceTex?.dispose();
    };
  }, [faceTex]);

  const nodes = useMemo(() => {
    const arr: Array<{ angle: number; radius: number; yOff: number; speed: number; color: string }> = [];
    for (let i = 0; i < 18; i++) {
      arr.push({
        angle: (i / 18) * Math.PI * 2,
        radius: 1.55 + (i % 3) * 0.28,
        yOff: ((i % 5) - 2) * 0.26,
        speed: 0.03 + (i % 4) * 0.012,
        color: i % 3 === 0 ? "#EF4444" : "#22D3EE",
      });
    }
    return arr;
  }, []);

  const progress = Math.min(1, frame / Math.max(1, dur));
  const spinY = 0.45 + frame * 0.042;
  const tiltX = 0.22 + Math.sin(frame * 0.06) * 0.14;
  const camZ = interpolate(progress, [0, 1], [5.1, 4.45], CLAMP);

  useEffect(() => {
    camera.position.set(Math.sin(frame * 0.025) * 0.35, 0.25 + Math.cos(frame * 0.03) * 0.15, camZ);
    camera.lookAt(0, 0, 0);
    camera.updateProjectionMatrix();
    gl.render(scene, camera);
  }, [camera, gl, scene, frame, camZ]);

  const pulse = 1 + Math.sin(frame * 0.22) * 0.07;

  return (
    <>
      <ambientLight intensity={0.9} />
      <directionalLight position={[4.5, 5.5, 5]} intensity={2.6} color="#FFF3D6" />
      <directionalLight position={[-4.5, -2.5, 3]} intensity={1.4} color="#22D3EE" />
      <pointLight position={[0, 0, 3.2]} intensity={1.2} color="#F7931A" distance={9} />

      {/* Central Metallic 3D Bitcoin Coin */}
      <group rotation={[tiltX, spinY, -0.08]}>
        <mesh rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[1.18, 1.18, 0.22, 64]} />
          <meshStandardMaterial color="#D97706" metalness={0.86} roughness={0.22} />
        </mesh>
        {/* Front & back embossed faces */}
        <mesh position={[0, 0, 0.114]}>
          <circleGeometry args={[1.15, 64]} />
          <meshStandardMaterial
            map={faceTex || undefined}
            color={faceTex ? "#FFFFFF" : "#F7931A"}
            metalness={0.74}
            roughness={0.26}
          />
        </mesh>
        <mesh position={[0, 0, -0.114]} rotation={[0, Math.PI, 0]}>
          <circleGeometry args={[1.15, 64]} />
          <meshStandardMaterial
            map={faceTex || undefined}
            color={faceTex ? "#FFFFFF" : "#F7931A"}
            metalness={0.74}
            roughness={0.26}
          />
        </mesh>
      </group>

      {/* Intersecting Quantum Bloch-Sphere Qubit Rings */}
      <mesh rotation={[Math.PI / 3 + frame * 0.025, frame * 0.032, 0.2]} scale={[pulse, pulse, pulse]}>
        <torusGeometry args={[1.66, 0.026, 16, 96]} />
        <meshBasicMaterial color="#22D3EE" transparent opacity={0.92} />
      </mesh>
      <mesh rotation={[-Math.PI / 4 + frame * 0.018, -frame * 0.028, Math.PI / 5]}>
        <torusGeometry args={[1.92, 0.022, 16, 96]} />
        <meshBasicMaterial color="#EF4444" transparent opacity={0.82} />
      </mesh>
      <mesh rotation={[Math.PI / 2.2, frame * 0.04, -frame * 0.02]}>
        <torusGeometry args={[2.16, 0.014, 12, 96]} />
        <meshBasicMaterial color="#A78BFA" transparent opacity={0.58} />
      </mesh>

      {/* Orbiting Qubit Data Nodes */}
      {nodes.map((n, i) => {
        const a = n.angle + frame * n.speed;
        const x = Math.cos(a) * n.radius;
        const z = Math.sin(a) * n.radius;
        const y = n.yOff + Math.sin(frame * 0.08 + i) * 0.14;
        return (
          <mesh key={i} position={[x, y, z]}>
            <octahedronGeometry args={[0.068, 0]} />
            <meshBasicMaterial color={n.color} />
          </mesh>
        );
      })}
    </>
  );
};

export const ThreeBitcoinQuantumShield3D: React.FC<{
  width?: number;
  height?: number;
  dur?: number;
}> = ({ width = 992, height = 650, dur = 135 }) => {
  const frame = useCurrentFrame();
  return (
    <div style={{ position: "relative", width, height, pointerEvents: "none" }}>
      <ThreeCanvas width={width} height={height} camera={{ fov: 36, near: 0.1, far: 50 }}>
        <CoinQuantumScene frame={frame} dur={dur} />
      </ThreeCanvas>
    </div>
  );
};

/* ============================================================================
 * 3D Scene #2 — ThreePriceCrashCanyon3D
 * Real reported 2025-2026 BTC price milestones extruded as glowing 3D bars
 * with a sweeping crimson ribbon & deterministic projected HTML badges.
 * ============================================================================ */

const PRICE_STEPS = [
  { label: "OCT '25 ATH", price: "$126K", val: 126.08, color: "#10B981" },
  { label: "JAN '26", price: "$87.6K", val: 87.65, color: "#22D3EE" },
  { label: "NOV '26", price: "$72K", val: 72.0, color: "#FBBF24" },
  { label: "DEC 2", price: "$59.5K", val: 59.5, color: "#F7931A" },
  { label: "DEC 4", price: "$49.2K", val: 49.17, color: "#EF4444" },
  { label: "MID-DEC", price: "$43.9K", val: 43.9, color: "#DC2626" },
];

const CrashCanyonScene: React.FC<{ frame: number; dur: number; camPos: THREE.Vector3 }> = ({ frame, dur, camPos }) => {
  const { camera, gl, scene } = useThree();
  const growProg = interpolate(frame, [0, Math.min(48, dur * 0.42)], [0.35, 1.0], CLAMP);

  const ribbonGeo = useMemo(() => {
    const pts = PRICE_STEPS.map((st, idx) => {
      const x = (idx - 2.5) * 1.05;
      const h = (st.val / 126.08) * 3.15;
      return new THREE.Vector3(x, h + 0.14, 0.25);
    });
    const curve = new THREE.CatmullRomCurve3(pts);
    return new THREE.TubeGeometry(curve, 64, 0.055, 10, false);
  }, []);

  useEffect(() => {
    return () => {
      ribbonGeo.dispose();
    };
  }, [ribbonGeo]);

  useEffect(() => {
    camera.position.copy(camPos);
    camera.lookAt(0, 1.25, 0);
    camera.updateProjectionMatrix();
    gl.render(scene, camera);
  }, [camera, gl, scene, camPos, growProg]);

  return (
    <>
      <color attach="background" args={["#070D19"]} />
      <ambientLight intensity={0.95} />
      <directionalLight position={[5, 8, 6]} intensity={2.1} color="#F8FAFC" />
      <directionalLight position={[-6, 3, 2]} intensity={1.1} color="#22D3EE" />
      <pointLight position={[2.5, 1.2, 2.5]} intensity={1.5} color="#EF4444" distance={10} />

      {/* Floor grid plane */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]}>
        <planeGeometry args={[10, 6]} />
        <meshStandardMaterial color="#0D1729" roughness={0.85} metalness={0.18} />
      </mesh>
      <gridHelper args={[10, 20, "#22D3EE", "#1E3A5F"]} position={[0, 0, 0]} />

      {/* $50K Psychological Support Threshold Laser */}
      <mesh position={[0, (50 / 126.08) * 3.15, 0.42]}>
        <boxGeometry args={[6.8, 0.032, 0.032]} />
        <meshBasicMaterial color="#F87171" transparent opacity={0.9} />
      </mesh>

      {/* Extruded 3D Price Columns */}
      {PRICE_STEPS.map((st, idx) => {
        const stagger = interpolate(frame, [idx * 2, idx * 2 + 16], [0.88, 1], CLAMP);
        const h = Math.max(0.2, (st.val / 126.08) * 3.15 * stagger);
        const x = (idx - 2.5) * 1.05;
        return (
          <group key={st.label} position={[x, 0, 0]}>
            <mesh position={[0, h / 2, 0]}>
              <boxGeometry args={[0.68, h, 0.68]} />
              <meshStandardMaterial color={st.color} metalness={0.42} roughness={0.28} emissive={st.color} emissiveIntensity={0.24} />
            </mesh>
            {/* Glowing top cap */}
            <mesh position={[0, h + 0.025, 0]}>
              <boxGeometry args={[0.72, 0.05, 0.72]} />
              <meshBasicMaterial color="#FFFFFF" transparent opacity={0.88} />
            </mesh>
          </group>
        );
      })}

      {/* Sweeping Crimson Crash Trend Ribbon */}
      <mesh geometry={ribbonGeo}>
        <meshBasicMaterial color="#FB7185" />
      </mesh>
    </>
  );
};

function projectBarTop(worldPt: THREE.Vector3, camPos: THREE.Vector3, width: number, height: number, fov: number) {
  const cam = new THREE.PerspectiveCamera(fov, width / height, 0.1, 50);
  cam.position.copy(camPos);
  cam.lookAt(0, 1.25, 0);
  cam.updateMatrixWorld();
  cam.updateProjectionMatrix();
  const p = worldPt.clone().project(cam);
  return {
    x: (p.x * 0.5 + 0.5) * width,
    y: (-p.y * 0.5 + 0.5) * height,
  };
}

export const ThreePriceCrashCanyon3D: React.FC<{
  width?: number;
  height?: number;
  dur?: number;
}> = ({ width = 992, height = 740, dur = 140 }) => {
  const frame = useCurrentFrame();
  const fov = 34;
  const pan = interpolate(frame, [0, dur], [-0.55, 0.65], CLAMP);
  const camPos = useMemo(() => new THREE.Vector3(pan * 1.15, 2.95, 8.95), [pan]);

  return (
    <div style={{ position: "relative", width, height, borderRadius: 24, overflow: "hidden", border: "2.5px solid #22D3EE55", backgroundColor: "#070D19" }}>
      <ThreeCanvas width={width} height={height} camera={{ fov, near: 0.1, far: 50 }}>
        <CrashCanyonScene frame={frame} dur={dur} camPos={camPos} />
      </ThreeCanvas>

      {/* Projected milestone labels */}
      {PRICE_STEPS.map((st, idx) => {
        const stagger = interpolate(frame, [idx * 2, idx * 2 + 16], [0.88, 1], CLAMP);
        const h = Math.max(0.2, (st.val / 126.08) * 3.15 * stagger);
        const x = (idx - 2.5) * 1.05;
        const scr = projectBarTop(new THREE.Vector3(x, h + 0.25, 0), camPos, width, height, fov);
        return (
          <div
            key={st.label}
            style={{
              position: "absolute",
              left: Math.max(12, Math.min(width - 134, scr.x - 58)),
              top: Math.max(18, Math.min(height - 92, scr.y - 68)),
              width: 116,
              textAlign: "center",
              pointerEvents: "none",
            }}
          >
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 30, color: "#FFFFFF", textShadow: "0 4px 12px rgba(0,0,0,0.92)", lineHeight: 1 }}>
              {st.price}
            </div>
            <div
              style={{
                display: "inline-block",
                marginTop: 4,
                padding: "2px 8px",
                borderRadius: 6,
                backgroundColor: "rgba(7,13,25,0.88)",
                border: `1.5px solid ${st.color}`,
                fontFamily: FONT_MONO,
                fontSize: 12,
                fontWeight: 900,
                color: st.color,
              }}
            >
              {st.label}
            </div>
          </div>
        );
      })}

      {/* $50K floor callout tag */}
      <div
        style={{
          position: "absolute",
          left: 22,
          bottom: 18,
          backgroundColor: "rgba(153, 27, 27, 0.9)",
          border: "2px solid #F87171",
          borderRadius: 999,
          padding: "7px 18px",
          fontFamily: FONT_MONO,
          fontSize: 15,
          fontWeight: 900,
          color: "#FFFFFF",
          letterSpacing: "0.08em",
        }}
      >
        ── $50,000 PSYCHOLOGICAL FLOOR BROKEN
      </div>
    </div>
  );
};

/* ============================================================================
 * 3D Scene #3 — ThreeQuantumCryostat3D
 * Multi-stage golden dilution-refrigerator quantum chandelier protected inside
 * an emerald wireframe post-quantum defense shell (BIP-360 / Waystone).
 * ============================================================================ */

const CryostatScene: React.FC<{ frame: number }> = ({ frame }) => {
  const { camera, gl, scene } = useThree();
  const rotY = frame * 0.03;

  useEffect(() => {
    camera.position.set(Math.sin(frame * 0.02) * 0.4, 0.45, 5.2);
    camera.lookAt(0, -0.08, 0);
    camera.updateProjectionMatrix();
    gl.render(scene, camera);
  }, [camera, gl, scene, frame]);

  const stages = [
    { y: 1.05, r: 0.95, h: 0.07 },
    { y: 0.56, r: 0.82, h: 0.065 },
    { y: 0.05, r: 0.68, h: 0.06 },
    { y: -0.45, r: 0.54, h: 0.055 },
    { y: -0.92, r: 0.36, h: 0.08 },
  ];

  const shieldPulse = 1 + Math.sin(frame * 0.14) * 0.04;

  return (
    <>
      <ambientLight intensity={0.9} />
      <directionalLight position={[4, 6, 5]} intensity={2.5} color="#FEF3C7" />
      <directionalLight position={[-4, -2, 3]} intensity={1.3} color="#34D399" />
      <pointLight position={[0, -0.9, 1.2]} intensity={1.4} color="#22D3EE" distance={6} />

      <group rotation={[0.14, rotY, 0]}>
        {/* Vertical Support Coax Rods */}
        {[0, 1, 2, 3, 4, 5].map((i) => {
          const a = (i / 6) * Math.PI * 2;
          return (
            <mesh key={i} position={[Math.cos(a) * 0.44, 0.12, Math.sin(a) * 0.44]}>
              <cylinderGeometry args={[0.024, 0.024, 2.02, 12]} />
              <meshStandardMaterial color="#D97706" metalness={0.9} roughness={0.22} />
            </mesh>
          );
        })}

        {/* Gold Cooling Flanges */}
        {stages.map((st, idx) => (
          <mesh key={idx} position={[0, st.y, 0]}>
            <cylinderGeometry args={[st.r, st.r, st.h, 48]} />
            <meshStandardMaterial color="#F59E0B" metalness={0.88} roughness={0.2} />
          </mesh>
        ))}

        {/* Bottom Glowing Qubit Core */}
        <mesh position={[0, -1.08, 0]}>
          <octahedronGeometry args={[0.24, 1]} />
          <meshBasicMaterial color="#22D3EE" />
        </mesh>

        {/* Emerald Post-Quantum Wireframe Shield (BIP-360 / Waystone) */}
        <mesh scale={[shieldPulse, shieldPulse, shieldPulse]} rotation={[-frame * 0.01, -frame * 0.022, 0]}>
          <icosahedronGeometry args={[1.62, 1]} />
          <meshBasicMaterial color="#10B981" wireframe transparent opacity={0.55} />
        </mesh>
      </group>
    </>
  );
};

export const ThreeQuantumCryostat3D: React.FC<{ width?: number; height?: number }> = ({
  width = 560,
  height = 680,
}) => {
  const frame = useCurrentFrame();
  return (
    <div style={{ width, height, pointerEvents: "none" }}>
      <ThreeCanvas width={width} height={height} camera={{ fov: 36, near: 0.1, far: 50 }}>
        <CryostatScene frame={frame} />
      </ThreeCanvas>
    </div>
  );
};
