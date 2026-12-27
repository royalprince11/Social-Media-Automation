import React, { Suspense, useMemo } from "react";
import { ContactShadows, Environment, Lightformer, useGLTF } from "@react-three/drei";
import { Bloom, EffectComposer } from "@react-three/postprocessing";
import { ThreeCanvas } from "@remotion/three";
import { staticFile } from "remotion";
import * as THREE from "three";

export type StudioMood =
  | "editorial_dark"
  | "studio_warm"
  | "vault_gold"
  | "clean_cyclorama";

interface MoodConfig {
  bg: string;
  fogNear: number;
  fogFar: number;
  keyColor: string;
  keyIntensity: number;
  fillColor: string;
  fillIntensity: number;
  rimColor: string;
  rimIntensity: number;
  hemiSky: string;
  hemiGround: string;
  hemiIntensity: number;
  shadowColor: string;
  shadowOpacity: number;
  floorColor: string;
  topFormer: string;
  leftFormer: string;
  rightFormer: string;
}

export const STUDIO_MOODS: Record<StudioMood, MoodConfig> = {
  editorial_dark: {
    bg: "#0B0D12",
    fogNear: 12,
    fogFar: 34,
    keyColor: "#E8F0FF",
    keyIntensity: 2.35,
    fillColor: "#8FA8D6",
    fillIntensity: 0.72,
    rimColor: "#F5B82E",
    rimIntensity: 1.55,
    hemiSky: "#D6E4FF",
    hemiGround: "#151820",
    hemiIntensity: 0.55,
    shadowColor: "#000000",
    shadowOpacity: 0.62,
    floorColor: "#11141B",
    topFormer: "#F4F7FF",
    leftFormer: "#8AB4F8",
    rightFormer: "#F5B82E",
  },
  studio_warm: {
    bg: "#151110",
    fogNear: 12,
    fogFar: 32,
    keyColor: "#FFF0DC",
    keyIntensity: 2.4,
    fillColor: "#C8A98A",
    fillIntensity: 0.78,
    rimColor: "#FF9F43",
    rimIntensity: 1.35,
    hemiSky: "#FFEAD1",
    hemiGround: "#211915",
    hemiIntensity: 0.58,
    shadowColor: "#080504",
    shadowOpacity: 0.58,
    floorColor: "#1C1614",
    topFormer: "#FFF6E9",
    leftFormer: "#FFD5A8",
    rightFormer: "#F59E0B",
  },
  vault_gold: {
    bg: "#09080A",
    fogNear: 11,
    fogFar: 30,
    keyColor: "#FFE8B0",
    keyIntensity: 2.6,
    fillColor: "#7E89A6",
    fillIntensity: 0.55,
    rimColor: "#F5B82E",
    rimIntensity: 1.85,
    hemiSky: "#FFF1C9",
    hemiGround: "#120F0A",
    hemiIntensity: 0.48,
    shadowColor: "#000000",
    shadowOpacity: 0.66,
    floorColor: "#12100E",
    topFormer: "#FFF4D2",
    leftFormer: "#F5B82E",
    rightFormer: "#FFE082",
  },
  clean_cyclorama: {
    bg: "#ECEEF2",
    fogNear: 16,
    fogFar: 42,
    keyColor: "#FFFFFF",
    keyIntensity: 2.15,
    fillColor: "#D8E4F2",
    fillIntensity: 0.95,
    rimColor: "#FFF8EB",
    rimIntensity: 0.95,
    hemiSky: "#FFFFFF",
    hemiGround: "#C5CBD6",
    hemiIntensity: 0.85,
    shadowColor: "#252B36",
    shadowOpacity: 0.42,
    floorColor: "#E2E6EC",
    topFormer: "#FFFFFF",
    leftFormer: "#E3ECFA",
    rightFormer: "#FFF7E6",
  },
};

export interface StudioStageProps {
  mood?: StudioMood;
  /** Optional local `.hdr` path inside `public/`, loaded via Remotion `staticFile()`. */
  hdriStaticPath?: string;
  /** Switch ContactShadows from single baked frame (fast i5) to `Infinity` for moving floor heroes. */
  dynamicShadows?: boolean;
  /** Optional subtle matte studio floor plane receiving shadows. */
  showFloor?: boolean;
  floorY?: number;
  /** Opt-in bloom postprocessing (default FALSE to protect i5 CPU/iGPU render speed). */
  enableBloom?: boolean;
  bloomIntensity?: number;
  bloomThreshold?: number;
  children: React.ReactNode;
}

/**
 * Deterministic 3-point softbox lighting stage with offline HDRI `<Environment>`
 * and grounded `<ContactShadows>` for Local Antigravity 3D episodes.
 */
export const StudioStage: React.FC<StudioStageProps> = ({
  mood = "editorial_dark",
  hdriStaticPath,
  dynamicShadows = false,
  showFloor = false,
  floorY = 0,
  enableBloom = false,
  bloomIntensity = 0.36,
  bloomThreshold = 1.0,
  children,
}) => {
  const cfg = STUDIO_MOODS[mood] ?? STUDIO_MOODS.editorial_dark;
  const hdriUrl = hdriStaticPath ? staticFile(hdriStaticPath.replace(/^\/+/, "")) : undefined;

  return (
    <>
      <color attach="background" args={[cfg.bg]} />
      <fog attach="fog" args={[cfg.bg, cfg.fogNear, cfg.fogFar]} />

      <hemisphereLight args={[cfg.hemiSky, cfg.hemiGround, cfg.hemiIntensity]} />
      <directionalLight
        position={[5.5, 8.5, 6.5]}
        intensity={cfg.keyIntensity}
        color={cfg.keyColor}
        castShadow
        shadow-mapSize-width={1024}
        shadow-mapSize-height={1024}
        shadow-bias={-0.0004}
      />
      <directionalLight position={[-6, 3.5, 3]} intensity={cfg.fillIntensity} color={cfg.fillColor} />
      <directionalLight position={[-3.5, 5.5, -6.5]} intensity={cfg.rimIntensity} color={cfg.rimColor} />

      {hdriUrl ? (
        <Suspense fallback={null}>
          <Environment files={hdriUrl} resolution={256} frames={1} />
        </Suspense>
      ) : (
        <Environment resolution={256} frames={1}>
          {/* 3-point deterministic offline softboxes (zero network fetch during render) */}
          <Lightformer
            form="rect"
            intensity={2.4}
            color={cfg.topFormer}
            position={[0, 7, 1.5]}
            rotation={[Math.PI / 2, 0, 0]}
            scale={[10, 6, 1]}
          />
          <Lightformer
            form="rect"
            intensity={1.7}
            color={cfg.leftFormer}
            position={[-7, 3, 4]}
            rotation={[0, Math.PI / 2.6, 0]}
            scale={[6, 5, 1]}
          />
          <Lightformer
            form="ring"
            intensity={2.2}
            color={cfg.rightFormer}
            position={[6, 4.2, -5]}
            rotation={[0, -Math.PI * 0.72, 0]}
            scale={5}
          />
        </Environment>
      )}

      {showFloor ? (
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, floorY - 0.002, 0]} receiveShadow>
          <planeGeometry args={[48, 48]} />
          <meshStandardMaterial color={cfg.floorColor} roughness={0.86} metalness={0.08} />
        </mesh>
      ) : null}

      <ContactShadows
        position={[0, floorY, 0]}
        opacity={cfg.shadowOpacity}
        scale={12}
        blur={2.2}
        far={8}
        resolution={256}
        frames={dynamicShadows ? Infinity : 1}
        color={cfg.shadowColor}
      />

      {children}

      {enableBloom ? (
        <EffectComposer multisampling={0}>
          <Bloom mipmapBlur luminanceThreshold={bloomThreshold} intensity={bloomIntensity} />
        </EffectComposer>
      ) : null}
    </>
  );
};

export interface StudioCanvasProps extends StudioStageProps {
  width: number;
  height: number;
  cameraPosition?: [number, number, number];
  fov?: number;
  near?: number;
  far?: number;
  style?: React.CSSProperties;
}

/**
 * Convenience wrapper around Remotion's `<ThreeCanvas>` preconfigured for crisp,
 * i5-friendly editorial rendering (`dpr={1}`, `ACESFilmicToneMapping`, `localClippingEnabled`).
 */
export const StudioCanvas: React.FC<StudioCanvasProps> = ({
  width,
  height,
  cameraPosition = [0, 2.2, 6.8],
  fov = 36,
  near = 0.1,
  far = 100,
  style,
  children,
  ...stageProps
}) => {
  return (
    <ThreeCanvas
      width={width}
      height={height}
      shadows
      dpr={1}
      style={style}
      camera={{ position: cameraPosition, fov, near, far }}
      gl={{
        antialias: true,
        toneMapping: THREE.ACESFilmicToneMapping,
        toneMappingExposure: 1.08,
        localClippingEnabled: true,
      }}
    >
      <StudioStage {...stageProps}>{children}</StudioStage>
    </ThreeCanvas>
  );
};

export interface GlbPropProps {
  /** Direct URL or `public/`-relative path resolved via `staticFile()` when `useStaticFile` is true. */
  src: string;
  useStaticFile?: boolean;
  /** Target max bounding-box dimension in world units (default: 2). */
  size?: number;
  position?: [number, number, number];
  rotation?: [number, number, number];
  scale?: number | [number, number, number];
  opacity?: number;
  castShadow?: boolean;
  receiveShadow?: boolean;
}

const GlbPropInner: React.FC<GlbPropProps> = ({
  src,
  useStaticFile = true,
  size = 2,
  position = [0, 0, 0],
  rotation = [0, 0, 0],
  scale = 1,
  opacity = 1,
  castShadow = true,
  receiveShadow = true,
}) => {
  const isAbs = /^(?:https?:|data:|blob:)/i.test(src);
  const resolvedSrc = useStaticFile && !isAbs ? staticFile(src.replace(/^\/+/, "")) : src;
  const gltf = useGLTF(resolvedSrc);

  const { cloned, fitScale, centerOffset } = useMemo(() => {
    const root = gltf.scene.clone(true);
    const box = new THREE.Box3().setFromObject(root);
    const dim = new THREE.Vector3();
    const center = new THREE.Vector3();
    box.getSize(dim);
    box.getCenter(center);

    const maxAxis = Math.max(dim.x, dim.y, dim.z, 0.0001);
    const normScale = size / maxAxis;
    // Align bottom center near local origin so props sit cleanly on pedestals/floors
    const offset: [number, number, number] = [
      -center.x * normScale,
      -box.min.y * normScale,
      -center.z * normScale,
    ];

    root.traverse((obj) => {
      const mesh = obj as THREE.Mesh;
      if (!mesh.isMesh) return;
      mesh.castShadow = castShadow;
      mesh.receiveShadow = receiveShadow;
      if (opacity < 0.999 && mesh.material) {
        const cloneMat = (m: THREE.Material) => {
          const cm = m.clone();
          cm.transparent = true;
          cm.opacity = opacity;
          cm.needsUpdate = true;
          return cm;
        };
        mesh.material = Array.isArray(mesh.material)
          ? mesh.material.map(cloneMat)
          : cloneMat(mesh.material);
      }
    });

    return { cloned: root, fitScale: normScale, centerOffset: offset };
  }, [gltf.scene, size, castShadow, receiveShadow, opacity]);

  const userScale: [number, number, number] = Array.isArray(scale) ? scale : [scale, scale, scale];

  return (
    <group position={position} rotation={rotation} scale={userScale}>
      <group position={centerOffset} scale={[fitScale, fitScale, fitScale]}>
        <primitive object={cloned} />
      </group>
    </group>
  );
};

/**
 * Safe auto-scaled `.glb` loader for Local Antigravity 3D episodes.
 * Deep-clones the loaded scene per instance so multiple props never conflict.
 */
export const GlbProp: React.FC<GlbPropProps> = (props) => (
  <Suspense fallback={null}>
    <GlbPropInner {...props} />
  </Suspense>
);

export default StudioStage;
