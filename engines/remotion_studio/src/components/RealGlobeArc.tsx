import React, { useEffect, useMemo, useState } from "react";
import { continueRender, delayRender, interpolate, staticFile, useCurrentFrame } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import indiaOutlineJson from "../data/india_official_outline.json";

/* ============================================================================
 * RealGlobeArc.tsx
 * Reusable 3D WebGL physical Earth globe route component using:
 *   - Real 4K physical NASA/Blue Marble Earth texture + bump relief (NO wrong borders)
 *   - Verified DataMeet/Survey-of-India composite outline (`india_official_outline.json`)
 *     with full Jammu & Kashmir, Ladakh, Aksai Chin & Arunachal Pradesh intact
 *   - Smooth great-circle orbital flight camera from origin -> destination
 *   - Elevated glowing 3D TubeGeometry great-circle arc + traveling comet orb
 *   - Deterministic projected HTML pin callouts (zero WebGL font issues / 0 lag)
 * ============================================================================ */

export interface RealGlobeArcProps {
  /** [longitude, latitude] of origin */
  fromCoords: [number, number];
  /** [longitude, latitude] of destination */
  toCoords: [number, number];
  fromLabel: string;
  toLabel: string;
  fromSub?: string;
  toSub?: string;
  fromColor?: string;
  toColor?: string;
  arcColor?: string;
  distanceLabel?: string;
  highlightIndia?: boolean;
  width?: number;
  height?: number;
  durationFrames?: number;
  fov?: number;
  backgroundColor?: string;
  borderRadius?: number;
}

const GLOBE_R = 1.0;

/** Matches Three.js SphereGeometry equirectangular UV mapping exactly. */
export function latLonToVec3(lonDeg: number, latDeg: number, radius = GLOBE_R): THREE.Vector3 {
  const clampedLat = Math.max(-85, Math.min(85, latDeg));
  const phi = ((90 - clampedLat) * Math.PI) / 180;
  const theta = ((lonDeg + 180) * Math.PI) / 180;
  return new THREE.Vector3(
    -radius * Math.sin(phi) * Math.cos(theta),
    radius * Math.cos(phi),
    radius * Math.sin(phi) * Math.sin(theta)
  );
}

/** Build elevated great-circle curve points between two [lon, lat] coords. */
function buildGreatCirclePoints(
  from: [number, number],
  to: [number, number],
  segments = 96,
  peakLift = 0.34
): THREE.Vector3[] {
  const a = latLonToVec3(from[0], from[1], 1).normalize();
  const b = latLonToVec3(to[0], to[1], 1).normalize();
  const qA = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), a);
  const qB = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), b);
  const pts: THREE.Vector3[] = [];
  for (let i = 0; i <= segments; i++) {
    const t = i / segments;
    const q = qA.clone().slerp(qB, t);
    const dir = new THREE.Vector3(0, 0, 1).applyQuaternion(q).normalize();
    const lift = Math.sin(t * Math.PI) * peakLift;
    pts.push(dir.multiplyScalar(GLOBE_R + 0.008 + lift));
  }
  return pts;
}

function easeInOutCubic(t: number): number {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

/** Deterministic camera path shared between R3F scene and screen-space label projection. */
function computeCameraState(
  from: [number, number],
  to: [number, number],
  frame: number,
  dur: number
): { camPos: THREE.Vector3; arcProgress: number; camBlend: number } {
  const startDir = latLonToVec3(from[0] - 2, from[1] + 5, 1).normalize();
  const midDir = latLonToVec3(from[0], from[1], 1)
    .normalize()
    .add(latLonToVec3(to[0], to[1], 1).normalize())
    .add(new THREE.Vector3(0, 0.9, 0))
    .normalize();
  const endDir = latLonToVec3(to[0] + 6, to[1] + 4, 1).normalize();

  // Frame 0..22%: establish India close-up (intact J&K + Ladakh clearly readable!)
  // Frame 22..82%: sweep smoothly over Arctic/Europe/Atlantic following the glowing 3D arc
  // Frame 82..100%: pull slightly out so both corridor arc & destination glow cleanly
  const rawCam = interpolate(frame, [dur * 0.14, dur * 0.84], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const camBlend = easeInOutCubic(rawCam);

  // Quadratic spherical Bezier interpolation along the globe normal
  const p0 = startDir.clone().multiplyScalar(1 - camBlend).add(midDir.clone().multiplyScalar(camBlend));
  const p1 = midDir.clone().multiplyScalar(1 - camBlend).add(endDir.clone().multiplyScalar(camBlend));
  const dir = p0.multiplyScalar(1 - camBlend).add(p1.multiplyScalar(camBlend)).normalize();

  // Dramatic orbital pullback mid-flight, tighter reveal over India at start & Toronto near end
  const dist = interpolate(
    camBlend,
    [0, 0.45, 0.82, 1],
    [2.68, 3.28, 2.92, 3.04],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  const rawArc = interpolate(frame, [dur * 0.10, dur * 0.78], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const arcProgress = Math.max(0.02, easeInOutCubic(rawArc));

  return {
    camPos: dir.multiplyScalar(dist),
    arcProgress,
    camBlend,
  };
}

/** Paint verified Survey of India composite outline fill onto a 2048x1024 equirectangular CanvasTexture. */
function buildIndiaOverlayTexture(): THREE.CanvasTexture | null {
  try {
    const W = 2048;
    const H = 1024;
    const canvas = document.createElement("canvas");
    canvas.width = W;
    canvas.height = H;
    const ctx = canvas.getContext("2d");
    if (!ctx) return null;
    ctx.clearRect(0, 0, W, H);

    const rings: number[][][] = (indiaOutlineJson as { rings: number[][][] }).rings || [];
    const toXY = (lon: number, lat: number): [number, number] => [
      ((lon + 180) / 360) * W,
      ((90 - lat) / 180) * H,
    ];

    // Luminous emerald interior wash + crisp soft glow border
    ctx.fillStyle = "rgba(16, 185, 129, 0.34)";
    ctx.strokeStyle = "#6EE7B7";
    ctx.lineWidth = 2.6;
    ctx.lineJoin = "round";
    ctx.beginPath();
    for (const ring of rings) {
      if (ring.length < 3) continue;
      const [sx, sy] = toXY(ring[0][0], ring[0][1]);
      ctx.moveTo(sx, sy);
      for (let i = 1; i < ring.length; i++) {
        const [px, py] = toXY(ring[i][0], ring[i][1]);
        ctx.lineTo(px, py);
      }
      ctx.closePath();
    }
    ctx.fill("evenodd");
    ctx.stroke();

    const tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 4;
    tex.needsUpdate = true;
    return tex;
  } catch {
    return null;
  }
}

/** Build single-draw-call Three.js BufferGeometry of official India border rings on the 3D sphere. */
function buildIndiaBorderSegments(radius = GLOBE_R + 0.0045): THREE.BufferGeometry {
  const rings: number[][][] = (indiaOutlineJson as { rings: number[][][] }).rings || [];
  const positions: number[] = [];
  for (const ring of rings) {
    for (let i = 0; i < ring.length - 1; i++) {
      const a = latLonToVec3(ring[i][0], ring[i][1], radius);
      const b = latLonToVec3(ring[i + 1][0], ring[i + 1][1], radius);
      positions.push(a.x, a.y, a.z, b.x, b.y, b.z);
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  return geo;
}

function loadDecodedTexture(url: string, isColor: boolean): Promise<THREE.Texture | null> {
  return new Promise((resolve) => {
    const img = new window.Image();
    img.crossOrigin = "anonymous";
    img.onload = async () => {
      try {
        if (typeof img.decode === "function") await img.decode();
      } catch {
        // decode optional
      }
      const tex = new THREE.Texture(img);
      tex.colorSpace = isColor ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      tex.anisotropy = 4;
      tex.needsUpdate = true;
      resolve(tex);
    };
    img.onerror = () => resolve(null);
    img.src = url;
  });
}

const GlobeRouteScene: React.FC<{
  dayTex: THREE.Texture | null;
  bumpTex: THREE.Texture | null;
  indiaTex: THREE.Texture | null;
  fromCoords: [number, number];
  toCoords: [number, number];
  fromColor: string;
  toColor: string;
  arcColor: string;
  highlightIndia: boolean;
  camPos: THREE.Vector3;
  arcProgress: number;
  frame: number;
}> = ({
  dayTex,
  bumpTex,
  indiaTex,
  fromCoords,
  toCoords,
  fromColor,
  toColor,
  arcColor,
  highlightIndia,
  camPos,
  arcProgress,
  frame,
}) => {
  const { camera, gl, scene } = useThree();

  const arcPts = useMemo(() => buildGreatCirclePoints(fromCoords, toCoords, 96, 0.36), [fromCoords, toCoords]);
  const indiaLinesGeo = useMemo(() => buildIndiaBorderSegments(GLOBE_R + 0.0045), []);
  const starsGeo = useMemo(() => {
    const arr: number[] = [];
    for (let i = 0; i < 620; i++) {
      const a = ((i * 73.137) % 360) * (Math.PI / 180);
      const b = (((i * 29.713) % 166) - 83) * (Math.PI / 180);
      const r = 14 + (i % 13) * 1.4;
      arr.push(r * Math.cos(b) * Math.cos(a), r * Math.sin(b), r * Math.cos(b) * Math.sin(a));
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(arr, 3));
    return geo;
  }, []);

  // Build animated partial arc tube & comet head position
  const visibleArcGeo = useMemo(() => {
    const count = Math.max(2, Math.floor(arcProgress * (arcPts.length - 1)) + 1);
    const subPts = arcPts.slice(0, count);
    const curve = new THREE.CatmullRomCurve3(subPts);
    return new THREE.TubeGeometry(curve, Math.max(8, count * 2), 0.0115, 8, false);
  }, [arcPts, arcProgress]);

  const faintFullArcGeo = useMemo(() => {
    const curve = new THREE.CatmullRomCurve3(arcPts);
    return new THREE.TubeGeometry(curve, 64, 0.0042, 6, false);
  }, [arcPts]);

  // Dispose temporary tube geometries cleanly
  useEffect(() => {
    return () => {
      visibleArcGeo.dispose();
    };
  }, [visibleArcGeo]);
  useEffect(() => {
    return () => {
      faintFullArcGeo.dispose();
      indiaLinesGeo.dispose();
      starsGeo.dispose();
    };
  }, [faintFullArcGeo, indiaLinesGeo, starsGeo]);

  const cometPos = arcPts[Math.min(arcPts.length - 1, Math.floor(arcProgress * (arcPts.length - 1)))];

  // Aim main sunlight softly from above-front-left of the current camera so continents pop with depth
  const sunPos = useMemo<[number, number, number]>(() => {
    const fromDir = latLonToVec3(fromCoords[0], fromCoords[1], 1).normalize();
    const toDir = latLonToVec3(toCoords[0], toCoords[1], 1).normalize();
    const avg = fromDir.add(toDir).normalize().multiplyScalar(7).add(new THREE.Vector3(2.2, 4.2, 2.0));
    return [avg.x, avg.y, avg.z];
  }, [fromCoords, toCoords]);

  useEffect(() => {
    camera.position.copy(camPos);
    camera.up.set(0, 1, 0);
    camera.lookAt(0, 0, 0);
    camera.updateProjectionMatrix();
    gl.render(scene, camera);
  }, [camera, gl, scene, camPos, dayTex, bumpTex, indiaTex, arcProgress]);

  const fromPin = useMemo(() => latLonToVec3(fromCoords[0], fromCoords[1], GLOBE_R + 0.005), [fromCoords]);
  const toPin = useMemo(() => latLonToVec3(toCoords[0], toCoords[1], GLOBE_R + 0.005), [toCoords]);
  const fromQuat = useMemo(() => new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), fromPin.clone().normalize()), [fromPin]);
  const toQuat = useMemo(() => new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), toPin.clone().normalize()), [toPin]);

  const pulse = 1 + Math.sin(frame * 0.22) * 0.28;
  const ringExpand = 1 + ((frame % 36) / 36) * 1.45;
  const ringFade = 1 - (frame % 36) / 36;

  return (
    <>
      <color attach="background" args={["#050C17"]} />
      <ambientLight intensity={1.08} />
      <directionalLight position={sunPos} intensity={2.25} color="#FFF8EB" />
      <directionalLight position={[-sunPos[0], 1.5, -sunPos[2]]} intensity={0.72} color="#7DD3FC" />

      {/* Subtle twinkling starfield */}
      <points geometry={starsGeo}>
        <pointsMaterial color="#E2E8F0" size={0.06} transparent opacity={0.62} sizeAttenuation />
      </points>

      {/* Main 4K Real Physical Earth Sphere */}
      <mesh>
        <sphereGeometry args={[GLOBE_R, 96, 96]} />
        <meshStandardMaterial
          key={dayTex ? "earth-4k" : "earth-fb"}
          map={dayTex || undefined}
          bumpMap={bumpTex || undefined}
          bumpScale={0.026}
          color={dayTex ? "#FFFFFF" : "#0B2A4A"}
          roughness={0.74}
          metalness={0.12}
        />
      </mesh>

      {/* Verified Survey of India composite fill wash (full J&K + Ladakh) */}
      {highlightIndia && indiaTex && (
        <mesh scale={[1.0022, 1.0022, 1.0022]}>
          <sphereGeometry args={[GLOBE_R, 96, 96]} />
          <meshBasicMaterial map={indiaTex} transparent opacity={0.96} depthWrite={false} />
        </mesh>
      )}

      {/* Razor-sharp single-draw-call 3D India outline segments */}
      {highlightIndia && (
        <lineSegments geometry={indiaLinesGeo}>
          <lineBasicMaterial color="#A7F3D0" transparent opacity={0.96} />
        </lineSegments>
      )}

      {/* Dual atmospheric Fresnel halo spheres */}
      <mesh scale={[1.032, 1.032, 1.032]}>
        <sphereGeometry args={[GLOBE_R, 64, 64]} />
        <meshBasicMaterial color="#38BDF8" transparent opacity={0.18} side={THREE.BackSide} />
      </mesh>
      <mesh scale={[1.068, 1.068, 1.068]}>
        <sphereGeometry args={[GLOBE_R, 48, 48]} />
        <meshBasicMaterial color="#10B981" transparent opacity={0.09} side={THREE.BackSide} />
      </mesh>

      {/* Faint preview corridor guide */}
      <mesh geometry={faintFullArcGeo}>
        <meshBasicMaterial color="#FFFFFF" transparent opacity={0.22} />
      </mesh>

      {/* Main animated elevated glowing great-circle corridor */}
      <mesh geometry={visibleArcGeo}>
        <meshBasicMaterial color={arcColor} transparent opacity={0.98} />
      </mesh>

      {/* Glowing traveling comet head */}
      <group position={cometPos}>
        <mesh>
          <sphereGeometry args={[0.024, 16, 16]} />
          <meshBasicMaterial color="#FEF3C7" />
        </mesh>
        <mesh scale={[1.9 + Math.sin(frame * 0.35) * 0.3, 1.9 + Math.sin(frame * 0.35) * 0.3, 1.9 + Math.sin(frame * 0.35) * 0.3]}>
          <sphereGeometry args={[0.022, 14, 14]} />
          <meshBasicMaterial color={arcColor} transparent opacity={0.34} />
        </mesh>
      </group>

      {/* Origin pin (New Delhi / India) */}
      <group position={fromPin} quaternion={fromQuat}>
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.004, 0]} scale={[ringExpand, ringExpand, 1]}>
          <ringGeometry args={[0.016, 0.025, 40]} />
          <meshBasicMaterial color={fromColor} transparent opacity={0.78 * ringFade} side={THREE.DoubleSide} />
        </mesh>
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.005, 0]} scale={[pulse, pulse, 1]}>
          <ringGeometry args={[0.012, 0.018, 32]} />
          <meshBasicMaterial color="#FFFFFF" transparent opacity={0.94} side={THREE.DoubleSide} />
        </mesh>
        <mesh position={[0, 0.032, 0]}>
          <cylinderGeometry args={[0.0042, 0.0022, 0.064, 12]} />
          <meshBasicMaterial color="#FFFFFF" />
        </mesh>
        <mesh position={[0, 0.068, 0]}>
          <sphereGeometry args={[0.016, 18, 18]} />
          <meshBasicMaterial color={fromColor} />
        </mesh>
      </group>

      {/* Destination pin (Toronto / Canada) */}
      <group position={toPin} quaternion={toQuat}>
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.004, 0]} scale={[ringExpand, ringExpand, 1]}>
          <ringGeometry args={[0.016, 0.025, 40]} />
          <meshBasicMaterial color={toColor} transparent opacity={0.78 * ringFade} side={THREE.DoubleSide} />
        </mesh>
        <mesh position={[0, 0.032, 0]}>
          <cylinderGeometry args={[0.0042, 0.0022, 0.064, 12]} />
          <meshBasicMaterial color="#FFFFFF" />
        </mesh>
        <mesh position={[0, 0.068, 0]}>
          <sphereGeometry args={[0.018, 18, 18]} />
          <meshBasicMaterial color={toColor} />
        </mesh>
      </group>
    </>
  );
};

/** Project 3D world point onto 2D viewport coords using identical camera math (0-frame lag). */
function projectToScreen(
  worldPt: THREE.Vector3,
  camPos: THREE.Vector3,
  width: number,
  height: number,
  fov: number
): { x: number; y: number; visible: boolean } {
  const cam = new THREE.PerspectiveCamera(fov, width / height, 0.05, 100);
  cam.position.copy(camPos);
  cam.up.set(0, 1, 0);
  cam.lookAt(0, 0, 0);
  cam.updateMatrixWorld();
  cam.updateProjectionMatrix();

  // Back-hemisphere visibility check (dot product between point normal and camera direction)
  const facing = worldPt.clone().normalize().dot(camPos.clone().normalize());
  const p = worldPt.clone().project(cam);
  const x = (p.x * 0.5 + 0.5) * width;
  const y = (-p.y * 0.5 + 0.5) * height;
  const inside = x > 36 && x < width - 36 && y > 36 && y < height - 36;
  return { x, y, visible: facing > 0.14 && p.z < 1 && inside };
}

export const RealGlobeArc: React.FC<RealGlobeArcProps> = ({
  fromCoords,
  toCoords,
  fromLabel,
  toLabel,
  fromSub = "ORIGIN",
  toSub = "DESTINATION",
  fromColor = "#10B981",
  toColor = "#F59E0B",
  arcColor = "#34D399",
  distanceLabel = "",
  highlightIndia = true,
  width = 992,
  height = 800,
  durationFrames = 113,
  fov = 34,
  backgroundColor = "#050C17",
  borderRadius = 28,
}) => {
  const frame = useCurrentFrame();
  const dur = Math.max(30, durationFrames);

  const [textures, setTextures] = useState<{
    day: THREE.Texture | null;
    bump: THREE.Texture | null;
  }>({ day: null, bump: null });

  const indiaTex = useMemo(() => (highlightIndia ? buildIndiaOverlayTexture() : null), [highlightIndia]);

  useEffect(() => {
    let alive = true;
    const handle = delayRender("RealGlobeArc: decoding 4K Earth textures");
    const timer = setTimeout(() => {
      if (alive) continueRender(handle);
    }, 15000);

    Promise.all([
      loadDecodedTexture(staticFile("shared_textures/earth_day_4k.jpg"), true),
      loadDecodedTexture(staticFile("shared_textures/earth_bump_4k.jpg"), false),
    ]).then(([day, bump]) => {
      clearTimeout(timer);
      if (!alive) return;
      setTextures({ day, bump });
      requestAnimationFrame(() => continueRender(handle));
    });

    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, []);

  useEffect(() => {
    return () => {
      indiaTex?.dispose();
    };
  }, [indiaTex]);

  const { camPos, arcProgress } = computeCameraState(fromCoords, toCoords, frame, dur);

  const fromPinWorld = useMemo(() => latLonToVec3(fromCoords[0], fromCoords[1], GLOBE_R + 0.08), [fromCoords]);
  const toPinWorld = useMemo(() => latLonToVec3(toCoords[0], toCoords[1], GLOBE_R + 0.08), [toCoords]);

  const fromScreen = projectToScreen(fromPinWorld, camPos, width, height, fov);
  const toScreen = projectToScreen(toPinWorld, camPos, width, height, fov);

  return (
    <div
      style={{
        position: "relative",
        width,
        height,
        borderRadius,
        overflow: "hidden",
        backgroundColor,
      }}
    >
      <ThreeCanvas width={width} height={height} camera={{ fov, near: 0.05, far: 100 }}>
        <GlobeRouteScene
          dayTex={textures.day}
          bumpTex={textures.bump}
          indiaTex={indiaTex}
          fromCoords={fromCoords}
          toCoords={toCoords}
          fromColor={fromColor}
          toColor={toColor}
          arcColor={arcColor}
          highlightIndia={highlightIndia}
          camPos={camPos}
          arcProgress={arcProgress}
          frame={frame}
        />
      </ThreeCanvas>

      {/* Subtle lens vignette */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: "radial-gradient(circle at 50% 50%, transparent 56%, rgba(3,8,18,0.52) 100%)",
          pointerEvents: "none",
        }}
      />

      {/* Crisp screen-space pin callouts tracking exact 3D pins */}
      {fromScreen.visible && (
        <div
          style={{
            position: "absolute",
            left: Math.min(width - 210, Math.max(16, fromScreen.x + 28)),
            top: Math.min(height - 96, Math.max(18, fromScreen.y - 46)),
            backgroundColor: "rgba(5, 12, 23, 0.88)",
            border: `2.5px solid ${fromColor}`,
            borderRadius: 12,
            padding: "8px 14px",
            boxShadow: `0 8px 24px rgba(0,0,0,0.45)`,
            pointerEvents: "none",
          }}
        >
          <div style={{ fontFamily: "'Consolas', monospace", fontSize: 12, fontWeight: 900, color: fromColor, letterSpacing: "0.1em" }}>
            {fromSub}
          </div>
          <div style={{ fontFamily: "'Poppins', 'Nirmala UI', sans-serif", fontSize: 22, fontWeight: 800, color: "#FFFFFF", lineHeight: 1.1 }}>
            {fromLabel}
          </div>
        </div>
      )}

      {toScreen.visible && (
        <div
          style={{
            position: "absolute",
            left: Math.min(width - 210, Math.max(16, toScreen.x - 165)),
            top: Math.min(height - 96, Math.max(18, toScreen.y - 78)),
            backgroundColor: "rgba(5, 12, 23, 0.88)",
            border: `2.5px solid ${toColor}`,
            borderRadius: 12,
            padding: "8px 14px",
            boxShadow: `0 8px 24px rgba(0,0,0,0.45)`,
            pointerEvents: "none",
          }}
        >
          <div style={{ fontFamily: "'Consolas', monospace", fontSize: 12, fontWeight: 900, color: toColor, letterSpacing: "0.1em" }}>
            {toSub}
          </div>
          <div style={{ fontFamily: "'Poppins', 'Nirmala UI', sans-serif", fontSize: 22, fontWeight: 800, color: "#FFFFFF", lineHeight: 1.1 }}>
            {toLabel}
          </div>
        </div>
      )}

      {/* Corner Telemetry Pill */}
      <div
        style={{
          position: "absolute",
          left: 22,
          right: 22,
          bottom: 18,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          pointerEvents: "none",
        }}
      >
        <div
          style={{
            backgroundColor: "rgba(5, 12, 23, 0.82)",
            border: "1px solid rgba(255,255,255,0.20)",
            borderRadius: 999,
            padding: "7px 16px",
            fontFamily: "'Consolas', monospace",
            fontSize: 14,
            fontWeight: 800,
            color: "#A7F3D0",
            letterSpacing: "0.08em",
          }}
        >
          {highlightIndia ? "3D EARTH · SURVEY OF INDIA OUTLINE" : "3D EARTH · PHYSICAL IMAGERY"}
        </div>
        {distanceLabel && (
          <div
            style={{
              backgroundColor: "rgba(5, 12, 23, 0.86)",
              border: `2px solid ${arcColor}`,
              borderRadius: 999,
              padding: "7px 16px",
              fontFamily: "'Consolas', monospace",
              fontSize: 15,
              fontWeight: 900,
              color: "#FFFFFF",
              letterSpacing: "0.06em",
            }}
          >
            {distanceLabel}
          </div>
        )}
      </div>
    </div>
  );
};
