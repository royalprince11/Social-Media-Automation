import React, { useEffect, useMemo, useState } from "react";
import { AbsoluteFill, Img, continueRender, delayRender, interpolate, staticFile, useCurrentFrame } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";

export interface EditorialGlobeZoomProps {
  locationName?: string;
  regionLabel?: string;
  headline?: string;
  eyebrow?: string;
  targetCoords?: [number, number];
  satelliteTileUrl?: string;
  isLight?: boolean;
  accent?: string;
  durationFrames?: number;
}

function resolveMedia(url?: string): string {
  const s = String(url || "").trim();
  if (!s) return "";
  if (s.startsWith("http://") || s.startsWith("https://") || s.startsWith("data:")) return s;
  return staticFile(s.replace(/^\/+/, ""));
}

function latLonToVec3(latDeg: number, lonDeg: number, radius: number): THREE.Vector3 {
  const clampedLat = Math.max(-85, Math.min(85, latDeg));
  const phi = ((90 - clampedLat) * Math.PI) / 180;
  const theta = ((lonDeg + 180) * Math.PI) / 180;
  return new THREE.Vector3(
    -radius * Math.sin(phi) * Math.cos(theta),
    radius * Math.cos(phi),
    radius * Math.sin(phi) * Math.sin(theta)
  );
}

const GlobeScene: React.FC<{
  dayTex: THREE.Texture | null;
  bumpTex: THREE.Texture | null;
  lat: number;
  lon: number;
  ease: number;
  frame: number;
  accent: string;
}> = ({ dayTex, bumpTex, lat, lon, ease, frame, accent }) => {
  const { camera, gl, scene } = useThree();

  const startDir = useMemo(() => latLonToVec3(lat + 14, lon - 46, 1).normalize(), [lat, lon]);
  const endDir = useMemo(() => latLonToVec3(lat, lon, 1).normalize(), [lat, lon]);
  // Aim primary sunlight directly toward the target hemisphere so any city on Earth is brightly lit
  const sunPos = useMemo<[number, number, number]>(() => {
    const v = endDir.clone().multiplyScalar(8).add(new THREE.Vector3(2.5, 3.0, 2.0));
    return [v.x, v.y, v.z];
  }, [endDir]);

  const dist = interpolate(ease, [0, 0.55, 1], [4.45, 2.30, 1.48], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  useEffect(() => {
    const dir = startDir.clone().lerp(endDir, ease).normalize();
    camera.position.copy(dir.multiplyScalar(dist));
    camera.up.set(0, 1, 0);
    camera.lookAt(0, 0, 0);
    camera.updateProjectionMatrix();
    gl.render(scene, camera);
  }, [camera, gl, scene, startDir, endDir, ease, dist, dayTex, bumpTex]);

  const pinPos = useMemo(() => latLonToVec3(lat, lon, 1.004), [lat, lon]);
  const pinQuat = useMemo(() => {
    const q = new THREE.Quaternion();
    q.setFromUnitVectors(new THREE.Vector3(0, 1, 0), pinPos.clone().normalize());
    return q;
  }, [pinPos]);

  const stars = useMemo(() => {
    const arr: number[] = [];
    for (let i = 0; i < 420; i++) {
      const a = ((i * 73.13) % 360) * (Math.PI / 180);
      const b = (((i * 29.71) % 160) - 80) * (Math.PI / 180);
      const r = 16 + (i % 9) * 1.4;
      arr.push(r * Math.cos(b) * Math.cos(a), r * Math.sin(b), r * Math.cos(b) * Math.sin(a));
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(arr, 3));
    return geo;
  }, []);

  const distFactor = Math.max(0.16, Math.min(1.0, (dist - 1.0) / 3.0));
  const pinEnter = interpolate(ease, [0.10, 0.28], [0.001, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const pinOpacity = interpolate(ease, [0.46, 0.66], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const pinScale = pinEnter * distFactor;
  const pulse = 1 + Math.sin(frame / 4.5) * 0.24;

  return (
    <>
      <color attach="background" args={["#040812"]} />
      <ambientLight intensity={0.95} />
      <directionalLight position={sunPos} intensity={2.1} color="#FFF8EB" />
      <directionalLight position={[-sunPos[0], -2, -sunPos[2]]} intensity={0.65} color="#93C5FD" />

      <points geometry={stars}>
        <pointsMaterial color="#E2E8F0" size={0.055} transparent opacity={0.65} sizeAttenuation />
      </points>

      <mesh>
        <sphereGeometry args={[1, 96, 96]} />
        {/* key forces shader recompilation the instant decoded texture arrives */}
        <meshStandardMaterial
          key={dayTex ? "earth-mapped" : "earth-fallback"}
          map={dayTex || undefined}
          bumpMap={bumpTex || undefined}
          bumpScale={0.022}
          color={dayTex ? "#FFFFFF" : "#0B2545"}
          roughness={0.82}
          metalness={0.05}
        />
      </mesh>

      <mesh scale={[1.032, 1.032, 1.032]}>
        <sphereGeometry args={[1, 64, 64]} />
        <meshBasicMaterial color="#38BDF8" transparent opacity={0.16} side={THREE.BackSide} />
      </mesh>

      {pinOpacity > 0.02 && (
        <group position={pinPos} quaternion={pinQuat} scale={[pinScale, pinScale, pinScale]}>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.002, 0]} scale={[pulse, pulse, 1]}>
            <ringGeometry args={[0.024, 0.036, 40]} />
            <meshBasicMaterial color={accent} transparent opacity={0.85 * pinOpacity} side={THREE.DoubleSide} />
          </mesh>
          <mesh position={[0, 0.02, 0]}>
            <cylinderGeometry args={[0.0032, 0.001, 0.04, 12]} />
            <meshBasicMaterial color="#FFFFFF" transparent opacity={pinOpacity} />
          </mesh>
          <mesh position={[0, 0.042, 0]}>
            <sphereGeometry args={[0.012, 18, 18]} />
            <meshBasicMaterial color={accent} transparent opacity={pinOpacity} />
          </mesh>
        </group>
      )}
    </>
  );
};

function loadDecodedTexture(url: string, isColor: boolean): Promise<THREE.Texture | null> {
  return new Promise((resolve) => {
    const img = new window.Image();
    img.crossOrigin = "anonymous";
    img.onload = async () => {
      try {
        if (typeof img.decode === "function") await img.decode();
      } catch {
        // decode optional after onload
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

export const EditorialGlobeZoom: React.FC<EditorialGlobeZoomProps> = ({
  locationName = "Mumbai",
  regionLabel = "Maharashtra, India",
  headline = "",
  eyebrow = "LOCATION",
  targetCoords = [72.8335, 18.9322],
  satelliteTileUrl = "",
  isLight = true,
  accent = "#DC2626",
  durationFrames = 150,
}) => {
  const frame = useCurrentFrame();
  const dur = Math.max(45, Number(durationFrames) || 150);

  const [textures, setTextures] = useState<{ day: THREE.Texture | null; bump: THREE.Texture | null; ready: boolean }>({
    day: null,
    bump: null,
    ready: false,
  });

  useEffect(() => {
    let alive = true;
    const handle = delayRender("Decoding 4K Earth globe textures");
    const safety = setTimeout(() => {
      if (alive) {
        setTextures((prev) => ({ ...prev, ready: true }));
        continueRender(handle);
      }
    }, 15000);

    Promise.all([
      loadDecodedTexture(staticFile("shared_textures/earth_day_4k.jpg"), true),
      loadDecodedTexture(staticFile("shared_textures/earth_bump_4k.jpg"), false),
    ]).then(([day, bump]) => {
      clearTimeout(safety);
      if (!alive) return;
      setTextures({ day, bump, ready: true });
      requestAnimationFrame(() => continueRender(handle));
    });

    return () => {
      alive = false;
      clearTimeout(safety);
    };
  }, []);

  const lon = Array.isArray(targetCoords) && Number.isFinite(Number(targetCoords[0])) ? Number(targetCoords[0]) : 72.8335;
  const lat = Array.isArray(targetCoords) && Number.isFinite(Number(targetCoords[1])) ? Number(targetCoords[1]) : 18.9322;
  const coordText = `${Math.abs(lat).toFixed(4)}° ${lat >= 0 ? "N" : "S"}, ${Math.abs(lon).toFixed(4)}° ${lon >= 0 ? "E" : "W"}`;

  const hasSat = Boolean(satelliteTileUrl && satelliteTileUrl.trim());
  const rawT = interpolate(frame, [0, Math.max(24, dur * (hasSat ? 0.62 : 0.85))], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const ease = rawT < 0.5 ? 4 * rawT * rawT * rawT : 1 - Math.pow(-2 * rawT + 2, 3) / 2;

  const satOpacity = hasSat
    ? interpolate(frame, [dur * 0.44, dur * 0.62], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })
    : 0;
  const satScale = hasSat
    ? interpolate(frame, [dur * 0.42, dur], [1.02, 1.32], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })
    : 1;

  const reticleOp = interpolate(ease, [0.54, 0.78], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const pulse = 1 + Math.sin(frame / 4.5) * 0.2;

  const cardBg = isLight ? "rgba(250, 246, 236, 0.96)" : "rgba(10, 15, 28, 0.92)";
  const cardBorder = isLight ? "#0F172A" : "rgba(255, 255, 255, 0.25)";
  const ink = isLight ? "#0F172A" : "#F8FAFC";
  const pinLabel = String(locationName).toUpperCase().slice(0, 18);

  return (
    <AbsoluteFill style={{ backgroundColor: "#040812", overflow: "hidden" }}>
      {satOpacity < 0.99 && (
        <AbsoluteFill>
          <ThreeCanvas width={1080} height={1920} camera={{ fov: 36, near: 0.05, far: 100 }}>
            <GlobeScene
              dayTex={textures.day}
              bumpTex={textures.bump}
              lat={lat}
              lon={lon}
              ease={ease}
              frame={frame}
              accent={accent}
            />
          </ThreeCanvas>
        </AbsoluteFill>
      )}

      {hasSat && satOpacity > 0.01 && (
        <AbsoluteFill style={{ opacity: satOpacity, overflow: "hidden" }}>
          <Img
            src={resolveMedia(satelliteTileUrl)}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              objectPosition: "50% 50%",
              transform: `scale(${satScale})`,
              filter: "contrast(1.08) saturate(1.12)",
            }}
          />
        </AbsoluteFill>
      )}

      <AbsoluteFill
        style={{
          background: "radial-gradient(circle at 50% 50%, transparent 44%, rgba(5,9,18,0.56) 100%)",
          pointerEvents: "none",
        }}
      />

      <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0, pointerEvents: "none", opacity: reticleOp }}>
        <line x1={430} y1={960} x2={504} y2={960} stroke="#FFFFFF" strokeWidth={2.5} strokeDasharray="8 6" opacity={0.88} />
        <line x1={576} y1={960} x2={650} y2={960} stroke="#FFFFFF" strokeWidth={2.5} strokeDasharray="8 6" opacity={0.88} />
        <line x1={540} y1={850} x2={540} y2={924} stroke="#FFFFFF" strokeWidth={2.5} strokeDasharray="8 6" opacity={0.88} />
        <line x1={540} y1={996} x2={540} y2={1070} stroke="#FFFFFF" strokeWidth={2.5} strokeDasharray="8 6" opacity={0.88} />
        <circle cx={540} cy={960} r={44 * pulse} fill={accent} fillOpacity={0.2} stroke={accent} strokeWidth={3} />
        <circle cx={540} cy={960} r={13} fill={accent} stroke="#FFFFFF" strokeWidth={4} />
        <rect x={576} y={918} width={Math.max(190, pinLabel.length * 16 + 38)} height={52} rx={5} fill="rgba(15,23,42,0.92)" stroke={accent} strokeWidth={2.5} />
        <text x={595} y={952} fill="#FFFFFF" fontSize={22} fontWeight={800} fontFamily="Inter, system-ui, sans-serif" letterSpacing="0.06em">
          {pinLabel}
        </text>
      </svg>

      {isLight && (
        <AbsoluteFill style={{ border: "16px solid #F3EFE6", boxShadow: "inset 0 0 0 4px #0F172A", pointerEvents: "none" }} />
      )}

      <div
        style={{
          position: "absolute",
          left: 52,
          right: 52,
          top: 192,
          backgroundColor: cardBg,
          border: `3px solid ${cardBorder}`,
          borderTop: `8px solid ${accent}`,
          padding: "20px 26px",
          boxShadow: isLight ? "10px 10px 0px rgba(15,23,42,0.32)" : "0 18px 40px rgba(0,0,0,0.55)",
          fontFamily: "'Georgia', 'Times New Roman', serif",
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, marginBottom: 8 }}>
          <span style={{ backgroundColor: accent, color: "#FFFFFF", fontFamily: "Inter, system-ui, sans-serif", fontSize: 17, fontWeight: 800, letterSpacing: "0.1em", padding: "4px 12px", textTransform: "uppercase" }}>
            {eyebrow}
          </span>
          <span style={{ fontFamily: "monospace", fontSize: 19, fontWeight: 700, color: isLight ? "#334155" : "#CBD5E1" }}>
            {coordText}
          </span>
        </div>
        <div style={{ fontSize: 44, fontWeight: 900, color: ink, lineHeight: 1.08 }}>{locationName}</div>
        <div style={{ fontSize: 22, color: isLight ? "#334155" : "#CBD5E1", marginTop: 6, fontFamily: "Inter, system-ui, sans-serif", fontWeight: 600 }}>
          {regionLabel}{headline && !headline.toLowerCase().includes(locationName.toLowerCase()) ? ` · ${headline}` : ""}
        </div>
      </div>

      <div
        style={{
          position: "absolute",
          left: 52,
          right: 52,
          bottom: 452,
          backgroundColor: "rgba(15,23,42,0.92)",
          border: `2px solid ${accent}`,
          padding: "10px 18px",
          display: "flex",
          justifyContent: "space-between",
          fontFamily: "monospace",
          fontSize: 17,
          fontWeight: 700,
          color: "#F8FAFC",
          opacity: reticleOp,
        }}
      >
        <span>{satOpacity > 0.4 ? "SATELLITE LOCK · WORLD IMAGERY" : "ORBITAL VIEW · 3D EARTH"}</span>
        <span>{coordText}</span>
      </div>
    </AbsoluteFill>
  );
};