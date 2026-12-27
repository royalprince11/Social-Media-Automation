import React, { useLayoutEffect, useMemo, useRef } from "react";
import { Html } from "@react-three/drei";
import { Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import * as THREE from "three";

export type Vec3 = [number, number, number];

/* -------------------------------------------------------------------------
 * 1. CutawayReveal3D — Smooth deterministic clipping-plane reveal along x/y/z
 *    Requires `gl={{ localClippingEnabled: true }}` (enabled by StudioCanvas).
 * ------------------------------------------------------------------------- */
export interface CutawayReveal3DProps {
  axis?: "x" | "y" | "z";
  from?: number;
  to?: number;
  startFrame?: number;
  endFrame?: number;
  invert?: boolean;
  children: React.ReactNode;
}

export const CutawayReveal3D: React.FC<CutawayReveal3DProps> = ({
  axis = "y",
  from = -2.5,
  to = 2.5,
  startFrame = 0,
  endFrame = 48,
  invert = false,
  children,
}) => {
  const frame = useCurrentFrame();
  const groupRef = useRef<THREE.Group | null>(null);

  const normal = useMemo(() => {
    const sign = invert ? 1 : -1;
    if (axis === "x") return new THREE.Vector3(sign, 0, 0);
    if (axis === "z") return new THREE.Vector3(0, 0, sign);
    return new THREE.Vector3(0, sign, 0);
  }, [axis, invert]);

  const clipPlane = useMemo(() => new THREE.Plane(normal.clone(), 0), [normal]);

  const constantPos = interpolate(frame, [startFrame, endFrame], [from, to], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });

  useLayoutEffect(() => {
    clipPlane.normal.copy(normal);
    clipPlane.constant = invert ? -constantPos : constantPos;

    const grp = groupRef.current;
    if (!grp) return;

    const touched: Array<{ mat: THREE.Material; prev: THREE.Plane[] | null }> = [];
    grp.traverse((obj) => {
      const mesh = obj as THREE.Mesh;
      if (!mesh.isMesh || !mesh.material) return;
      const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      mats.forEach((m) => {
        if (!m.userData.__neClipCloned) {
          m.clippingPlanes = [clipPlane];
          m.clipShadows = true;
          m.needsUpdate = true;
          touched.push({ mat: m, prev: m.clippingPlanes });
        } else {
          m.clippingPlanes = [clipPlane];
        }
      });
    });

    return () => {
      touched.forEach(({ mat }) => {
        mat.clippingPlanes = null;
        mat.needsUpdate = true;
      });
    };
  }, [clipPlane, normal, constantPos, invert]);

  return <group ref={groupRef}>{children}</group>;
};

/* -------------------------------------------------------------------------
 * 2. ExplodedView3D — Separates parts along offset vectors via spring()
 * ------------------------------------------------------------------------- */
export interface ExplodedPart {
  key: string;
  node: React.ReactNode;
  offset: Vec3;
}

export interface ExplodedView3DProps {
  parts: ExplodedPart[];
  startFrame?: number;
  collapseFrame?: number;
  multiplier?: number;
}

export const ExplodedView3D: React.FC<ExplodedView3DProps> = ({
  parts,
  startFrame = 10,
  collapseFrame,
  multiplier = 1,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const openProgress = spring({
    frame: frame - startFrame,
    fps,
    config: { damping: 16, stiffness: 90, mass: 0.9 },
  });

  const closeProgress =
    collapseFrame !== undefined
      ? spring({
          frame: frame - collapseFrame,
          fps,
          config: { damping: 18, stiffness: 100, mass: 0.9 },
        })
      : 0;

  const amount = Math.max(0, Math.min(1.15, openProgress - closeProgress)) * multiplier;

  return (
    <group>
      {parts.map((part) => (
        <group
          key={part.key}
          position={[
            part.offset[0] * amount,
            part.offset[1] * amount,
            part.offset[2] * amount,
          ]}
        >
          {part.node}
        </group>
      ))}
    </group>
  );
};

/* -------------------------------------------------------------------------
 * 3. ScaleCompare3D — Side-by-side editorial pedestals/bars with value labels
 * ------------------------------------------------------------------------- */
export interface CompareSide {
  label: string;
  valueLabel: string;
  value: number;
  color: string;
  node?: React.ReactNode;
}

export interface ScaleCompare3DProps {
  left: CompareSide;
  right: CompareSide;
  maxHeight?: number;
  spacing?: number;
  startFrame?: number;
}

export const ScaleCompare3D: React.FC<ScaleCompare3DProps> = ({
  left,
  right,
  maxHeight = 3.2,
  spacing = 2.6,
  startFrame = 6,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const maxVal = Math.max(0.001, Math.abs(left.value), Math.abs(right.value));

  const grow = spring({
    frame: frame - startFrame,
    fps,
    config: { damping: 15, stiffness: 80, mass: 1 },
  });

  const sides: Array<{ side: CompareSide; x: number }> = [
    { side: left, x: -spacing / 2 },
    { side: right, x: spacing / 2 },
  ];

  return (
    <group>
      {sides.map(({ side, x }) => {
        const targetH = Math.max(0.28, (Math.abs(side.value) / maxVal) * maxHeight);
        const curH = Math.max(0.04, targetH * grow);
        return (
          <group key={side.label} position={[x, 0, 0]}>
            {/* Pedestal base */}
            <mesh position={[0, -0.08, 0]} receiveShadow castShadow>
              <cylinderGeometry args={[0.92, 0.98, 0.16, 36]} />
              <meshStandardMaterial color="#181C24" metalness={0.35} roughness={0.55} />
            </mesh>
            {/* Animated comparison column */}
            <mesh position={[0, curH / 2, 0]} castShadow receiveShadow>
              <boxGeometry args={[1.15, curH, 1.15]} />
              <meshStandardMaterial color={side.color} metalness={0.28} roughness={0.32} />
            </mesh>
            {/* Optional custom hero prop sitting on top */}
            {side.node ? <group position={[0, curH + 0.04, 0]}>{side.node}</group> : null}
            {/* Editorial readout pill */}
            <Html position={[0, curH + (side.node ? 1.15 : 0.62), 0]} center distanceFactor={9} style={{ pointerEvents: "none" }}>
              <div
                style={{
                  background: "rgba(10, 11, 14, 0.92)",
                  border: `1.5px solid ${side.color}`,
                  borderRadius: 10,
                  padding: "6px 12px",
                  color: "#F8FAFC",
                  fontFamily: "Poppins, system-ui, sans-serif",
                  textAlign: "center",
                  whiteSpace: "nowrap",
                  boxShadow: "0 10px 24px rgba(0,0,0,0.45)",
                }}
              >
                <div style={{ fontSize: 18, fontWeight: 800, lineHeight: 1.15, color: "#FFFFFF" }}>
                  {side.valueLabel}
                </div>
                <div style={{ fontSize: 11, fontWeight: 600, letterSpacing: "0.06em", color: "#CBD5E1", textTransform: "uppercase" }}>
                  {side.label}
                </div>
              </div>
            </Html>
          </group>
        );
      })}
    </group>
  );
};

/* -------------------------------------------------------------------------
 * 4. FlowStream3D — Deterministic glowing particles along a CatmullRomCurve3
 * ------------------------------------------------------------------------- */
export interface FlowStream3DProps {
  points: Vec3[];
  count?: number;
  speed?: number;
  color?: string;
  tubeRadius?: number;
  particleRadius?: number;
  shape?: "sphere" | "bar";
}

export const FlowStream3D: React.FC<FlowStream3DProps> = ({
  points,
  count = 14,
  speed = 0.28,
  color = "#F5B82E",
  tubeRadius = 0.032,
  particleRadius = 0.095,
  shape = "sphere",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const curve = useMemo(() => {
    const safePts = points.length >= 2 ? points : [[-2, 0, 0] as Vec3, [2, 0, 0] as Vec3];
    return new THREE.CatmullRomCurve3(safePts.map((p) => new THREE.Vector3(p[0], p[1], p[2])));
  }, [points]);

  const tubeGeom = useMemo(() => new THREE.TubeGeometry(curve, 64, tubeRadius, 8, false), [curve, tubeRadius]);
  const tBase = (frame / Math.max(1, fps)) * speed;

  const items = useMemo(() => {
    const out: Array<{ pos: THREE.Vector3; quat: THREE.Quaternion; idx: number }> = [];
    const up = new THREE.Vector3(0, 1, 0);
    for (let i = 0; i < Math.max(1, count); i += 1) {
      const u = ((tBase + i / Math.max(1, count)) % 1 + 1) % 1;
      const pos = curve.getPointAt(u);
      const tan = curve.getTangentAt(u).normalize();
      const quat = new THREE.Quaternion().setFromUnitVectors(up, tan);
      out.push({ pos, quat, idx: i });
    }
    return out;
  }, [curve, count, tBase]);

  return (
    <group>
      <mesh geometry={tubeGeom}>
        <meshStandardMaterial color={color} transparent opacity={0.26} roughness={0.4} metalness={0.2} />
      </mesh>
      {items.map((it) => (
        <mesh key={it.idx} position={it.pos} quaternion={it.quat}>
          {shape === "bar" ? (
            <boxGeometry args={[particleRadius * 0.9, particleRadius * 2.8, particleRadius * 0.9]} />
          ) : (
            <sphereGeometry args={[particleRadius, 14, 14]} />
          )}
          <meshStandardMaterial
            color={color}
            emissive={color}
            emissiveIntensity={0.85}
            roughness={0.2}
            metalness={0.15}
          />
        </mesh>
      ))}
    </group>
  );
};

/* -------------------------------------------------------------------------
 * 5. CalloutPin3D — Anchored Newspaper Exclusive callout pill in 3D space
 * ------------------------------------------------------------------------- */
export interface CalloutPin3DProps {
  position: Vec3;
  label: string;
  sublabel?: string;
  startFrame?: number;
  endFrame?: number;
  accentColor?: string;
  stemHeight?: number;
  distanceFactor?: number;
}

export const CalloutPin3D: React.FC<CalloutPin3DProps> = ({
  position,
  label,
  sublabel,
  startFrame = 8,
  endFrame,
  accentColor = "#F5B82E",
  stemHeight = 0.72,
  distanceFactor = 8,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const pop = spring({
    frame: frame - startFrame,
    fps,
    config: { damping: 14, stiffness: 130, mass: 0.7 },
  });

  const fadeOut =
    endFrame !== undefined
      ? interpolate(frame, [endFrame - 10, endFrame], [1, 0], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        })
      : 1;

  const vis = Math.max(0, Math.min(1, pop * fadeOut));
  if (vis <= 0.01) return null;

  return (
    <group position={position}>
      {/* Glowing anchor dot */}
      <mesh>
        <sphereGeometry args={[0.075 * Math.min(1, pop + 0.1), 16, 16]} />
        <meshStandardMaterial color={accentColor} emissive={accentColor} emissiveIntensity={0.95} />
      </mesh>
      {/* Crisp vertical leader line */}
      <mesh position={[0, (stemHeight * Math.min(1, pop)) / 2, 0]}>
        <cylinderGeometry args={[0.014, 0.014, Math.max(0.05, stemHeight * Math.min(1, pop)), 8]} />
        <meshStandardMaterial color={accentColor} emissive={accentColor} emissiveIntensity={0.5} />
      </mesh>
      <Html
        position={[0, stemHeight + 0.16, 0]}
        center
        distanceFactor={distanceFactor}
        style={{ pointerEvents: "none" }}
      >
        <div
          style={{
            opacity: vis,
            transform: `translateY(${(1 - Math.min(1, pop)) * 12}px) scale(${0.86 + Math.min(1, pop) * 0.14})`,
            background: "#0A0B0E",
            border: `1.5px solid ${accentColor}`,
            borderRadius: 10,
            padding: "6px 12px",
            display: "flex",
            alignItems: "center",
            gap: 8,
            whiteSpace: "nowrap",
            boxShadow: "0 12px 28px rgba(0,0,0,0.55)",
            fontFamily: "Poppins, system-ui, sans-serif",
          }}
        >
          <span
            style={{
              width: 8,
              height: 8,
              borderRadius: "50%",
              background: accentColor,
              boxShadow: `0 0 8px ${accentColor}`,
              flexShrink: 0,
            }}
          />
          <div style={{ lineHeight: 1.2 }}>
            <div style={{ fontSize: 13, fontWeight: 700, color: "#F8FAFC" }}>{label}</div>
            {sublabel ? (
              <div style={{ fontSize: 10.5, fontWeight: 500, color: "#CBD5E1" }}>{sublabel}</div>
            ) : null}
          </div>
        </div>
      </Html>
    </group>
  );
};
