import React, { useMemo } from "react";
import { AbsoluteFill, Img, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { noise2D } from "@remotion/noise";

/* ============================================================================
 * EditorialTextures.tsx
 * Reusable, zero-asset tactile print/film/editorial primitives for Remotion.
 * Works across cream/finance, vintage newsprint, noir, docu, and sports themes.
 * ============================================================================ */

/** Subtle animated film/newsprint grain overlay (cached offscreen canvas tile, 2-frame boil — zero SVG CPU bottleneck). */
let _cachedGrainDataUrl: string | null = null;
function getGrainTileUrl(): string {
  if (_cachedGrainDataUrl) return _cachedGrainDataUrl;
  if (typeof document === "undefined") return "";
  try {
    const size = 180;
    const c = document.createElement("canvas");
    c.width = size;
    c.height = size;
    const ctx = c.getContext("2d");
    if (!ctx) return "";
    const img = ctx.createImageData(size, size);
    let s = 133791;
    for (let i = 0; i < img.data.length; i += 4) {
      s = (s * 1664525 + 1013904223) >>> 0;
      // Narrow-band organic paper grain (192..255) preserves H.264 compression efficiency
      const v = 192 + ((s >>> 24) & 0x3f);
      img.data[i] = v;
      img.data[i + 1] = v;
      img.data[i + 2] = v;
      img.data[i + 3] = 255;
    }
    ctx.putImageData(img, 0, 0);
    _cachedGrainDataUrl = c.toDataURL("image/png");
    return _cachedGrainDataUrl;
  } catch {
    return "";
  }
}

export const AnimatedFilmGrain: React.FC<{
  opacity?: number;
  isDark?: boolean;
  seed?: number;
}> = ({ opacity = 0.085, isDark = false, seed = 1 }) => {
  const frame = useCurrentFrame();
  const tileUrl = useMemo(() => getGrainTileUrl(), []);
  // Gentle 6-frame boil keeps subtle print motion without inflating H.264 bitrate
  const step = Math.floor(frame / 6);
  const ox = (step * 43 + seed * 17) % 180;
  const oy = (step * 71 + seed * 31) % 180;

  if (!tileUrl) return null;

  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        opacity,
        pointerEvents: "none",
        mixBlendMode: isDark ? "screen" : "multiply",
        backgroundImage: `url(${tileUrl})`,
        backgroundRepeat: "repeat",
        backgroundSize: "180px 180px",
        backgroundPosition: `${ox}px ${oy}px`,
      }}
    />
  );
};

/** Subtle warm paper or dark cinema radial vignette. */
export const EditorialVignette: React.FC<{
  strength?: number;
  color?: string;
}> = ({ strength = 0.24, color = "rgba(38, 28, 16, 1)" }) => (
  <AbsoluteFill
    style={{
      pointerEvents: "none",
      background: `radial-gradient(ellipse at 50% 44%, transparent 52%, ${color} 150%)`,
      opacity: strength,
    }}
  />
);

/** Deterministic organic camera drift (subtle handheld/cinema float). */
export function useOrganicDrift(seed = "stage", ampX = 5, ampY = 4, ampRot = 0.35) {
  const frame = useCurrentFrame();
  const t = frame * 0.018;
  return {
    x: noise2D(`${seed}-x`, t, 0) * ampX,
    y: noise2D(`${seed}-y`, 0, t) * ampY,
    rot: noise2D(`${seed}-r`, t, t * 0.7) * ampRot,
  };
}

/** Realistic frosted masking / scotch tape strip with jagged ends & crinkle line. */
export const TranslucentTape: React.FC<{
  width?: number;
  height?: number;
  rotate?: number;
  tint?: string;
  style?: React.CSSProperties;
}> = ({
  width = 152,
  height = 36,
  rotate = -4,
  tint = "rgba(244, 224, 152, 0.72)",
  style,
}) => (
  <div
    style={{
      position: "absolute",
      width,
      height,
      transform: `rotate(${rotate}deg)`,
      background: `linear-gradient(102deg, rgba(255,255,255,0.22) 0%, ${tint} 28%, rgba(235,210,130,0.68) 54%, rgba(255,255,255,0.28) 76%, ${tint} 100%)`,
      borderTop: "1px solid rgba(255,255,255,0.45)",
      borderBottom: "1px solid rgba(120,96,48,0.22)",
      boxShadow: "0 4px 10px rgba(16,24,32,0.18), inset 0 0 8px rgba(255,255,255,0.25)",
      clipPath:
        "polygon(2% 0%, 98% 2%, 100% 24%, 97% 50%, 100% 78%, 97% 100%, 3% 98%, 0% 74%, 3% 48%, 0% 22%)",
      pointerEvents: "none",
      zIndex: 12,
      ...style,
    }}
  />
);

/** Build jagged/deckle torn paper SVG polygon path for any size. */
export function buildDecklePolygon(
  w: number,
  h: number,
  seed = 7,
  jag = 6.5,
  step = 34
): string {
  const pts: string[] = [];
  const j = (k: number, m: number) =>
    (Math.sin(seed * 17.31 + k * 6.97) * 0.65 +
      Math.cos(seed * 5.13 + k * 14.3) * 0.35) *
    m;
  for (let x = 0; x <= w; x += step) {
    pts.push(`${x.toFixed(1)},${Math.max(0, jag + j(x * 0.13, jag)).toFixed(1)}`);
  }
  for (let y = step; y <= h; y += step) {
    pts.push(
      `${(w - Math.max(0, jag + j(y * 0.17 + 71, jag))).toFixed(1)},${y.toFixed(1)}`
    );
  }
  for (let x = w - step; x >= 0; x -= step) {
    pts.push(
      `${x.toFixed(1)},${(h - Math.max(0, jag + j(x * 0.19 + 193, jag))).toFixed(1)}`
    );
  }
  for (let y = h - step; y >= step; y -= step) {
    pts.push(
      `${Math.max(0, jag + j(y * 0.23 + 317, jag)).toFixed(1)},${y.toFixed(1)}`
    );
  }
  return pts.join(" ");
}

/** Tactile torn/deckle-edge paper clipping container with layered paper shadow. */
export const TornPaperEdgeFrame: React.FC<{
  width: number;
  height: number;
  seed?: number;
  paperColor?: string;
  rimColor?: string;
  children: React.ReactNode;
  style?: React.CSSProperties;
}> = ({
  width,
  height,
  seed = 11,
  paperColor = "#FAF4E4",
  rimColor = "rgba(128, 102, 62, 0.24)",
  children,
  style,
}) => {
  const poly = useMemo(() => buildDecklePolygon(width, height, seed, 6.5, 34), [width, height, seed]);
  const clipId = `torn-clip-${seed}-${Math.round(width)}x${Math.round(height)}`;

  return (
    <div
      style={{
        position: "relative",
        width,
        height,
        filter: "drop-shadow(0 24px 36px rgba(24, 18, 10, 0.26)) drop-shadow(0 6px 10px rgba(24, 18, 10, 0.14))",
        ...style,
      }}
    >
      <svg
        width={width}
        height={height}
        viewBox={`0 0 ${width} ${height}`}
        style={{ position: "absolute", inset: 0, pointerEvents: "none" }}
      >
        <defs>
          <clipPath id={clipId}>
            <polygon points={poly} />
          </clipPath>
        </defs>
        {/* Slight paper backing layer gives crisp torn fiber rim */}
        <polygon points={poly} fill={paperColor} stroke={rimColor} strokeWidth={2.2} />
      </svg>

      {/* Clipped tactile interior */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          clipPath: `url(#${clipId})`,
          backgroundColor: paperColor,
          backgroundImage:
            "radial-gradient(circle at 22% 18%, rgba(255,255,255,0.58) 0%, transparent 55%), radial-gradient(circle at 80% 82%, rgba(168,142,96,0.16) 0%, transparent 60%), linear-gradient(135deg, rgba(255,252,244,0.4) 0%, rgba(224,209,178,0.22) 100%)",
          overflow: "hidden",
        }}
      >
        {/* Subtle newsprint fiber dots */}
        <div
          style={{
            position: "absolute",
            inset: 0,
            opacity: 0.24,
            pointerEvents: "none",
            backgroundImage:
              "radial-gradient(rgba(52,42,28,0.34) 0.8px, transparent 0.9px), radial-gradient(rgba(120,98,64,0.22) 0.7px, transparent 0.8px)",
            backgroundSize: "13px 13px, 21px 21px",
            backgroundPosition: "0 0, 6px 8px",
          }}
        />
        {children}
      </div>
    </div>
  );
};

export type PhotoGrade = "color_warm" | "newsprint_bw" | "emerald_duo" | "cinema_rich";

/** Editorial photo wrapper with Ken Burns drift, optional halftone/duotone, and subtle frame marks. */
export const EditorialPhotoFrame: React.FC<{
  src: string;
  height?: number | string;
  width?: number | string;
  objectPosition?: string;
  /** Optional natural width/height ratio; >2.0x mismatch vs containerAspect triggers blurred contain backdrop. */
  photoAspect?: number;
  containerAspect?: number;
  grade?: PhotoGrade;
  halftoneOpacity?: number;
  durationFrames: number;
  zoomFrom?: number;
  zoomTo?: number;
  panXFrom?: number;
  panXTo?: number;
  borderRadius?: number;
  cropMarks?: boolean;
  children?: React.ReactNode;
  style?: React.CSSProperties;
}> = ({
  src,
  height = "100%",
  width = "100%",
  objectPosition = "50% 45%",
  photoAspect,
  containerAspect = 992 / 1320,
  grade = "color_warm",
  halftoneOpacity = 0.14,
  durationFrames,
  zoomFrom = 1.03,
  zoomTo = 1.12,
  panXFrom = -8,
  panXTo = 8,
  borderRadius = 24,
  cropMarks = false,
  children,
  style,
}) => {
  const frame = useCurrentFrame();
  const dur = Math.max(24, durationFrames);
  const scale = interpolate(frame, [0, dur], [zoomFrom, zoomTo], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const panX = interpolate(frame, [0, dur], [panXFrom, panXTo], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const filter =
    grade === "newsprint_bw"
      ? "grayscale(92%) sepia(14%) contrast(1.18) brightness(0.96)"
      : grade === "emerald_duo"
      ? "saturate(0.88) contrast(1.08) brightness(0.92)"
      : grade === "cinema_rich"
      ? "contrast(1.10) saturate(1.16) brightness(0.94)"
      : "contrast(1.06) saturate(1.08) sepia(6%)";

  const ratioMismatch =
    photoAspect && photoAspect > 0 && containerAspect && containerAspect > 0
      ? Math.max(photoAspect / containerAspect, containerAspect / photoAspect)
      : 1;
  const useContainBlur = ratioMismatch > 2.0;

  return (
    <div
      style={{
        position: "relative",
        width,
        height,
        borderRadius,
        overflow: "hidden",
        backgroundColor: "#101820",
        ...style,
      }}
    >
      {useContainBlur ? (
        <>
          <Img
            src={src}
            style={{
              position: "absolute",
              inset: -24,
              width: "calc(100% + 48px)",
              height: "calc(100% + 48px)",
              objectFit: "cover",
              objectPosition: "50% 50%",
              filter: "blur(24px) brightness(0.45) saturate(1.15)",
              transform: `scale(${scale * 1.06})`,
            }}
          />
          <Img
            src={src}
            style={{
              position: "relative",
              width: "100%",
              height: "100%",
              objectFit: "contain",
              objectPosition: "50% 50%",
              transform: `scale(${Math.min(1.06, scale)})`,
              filter,
            }}
          />
        </>
      ) : (
        <Img
          src={src}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            objectPosition,
            transform: `scale(${scale}) translate3d(${panX}px, 0, 0)`,
            filter,
          }}
        />
      )}

      {grade === "emerald_duo" && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            background: "linear-gradient(155deg, rgba(6,95,70,0.42) 0%, rgba(16,24,32,0.58) 100%)",
            mixBlendMode: "multiply",
            pointerEvents: "none",
          }}
        />
      )}

      {halftoneOpacity > 0 && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            opacity: halftoneOpacity,
            pointerEvents: "none",
            backgroundImage: "radial-gradient(circle, rgba(16,24,32,0.72) 0.9px, transparent 1.1px)",
            backgroundSize: "7px 7px",
          }}
        />
      )}

      {cropMarks && (
        <>
          {[
            { top: 14, left: 14, borderTop: "2.5px solid rgba(255,255,255,0.72)", borderLeft: "2.5px solid rgba(255,255,255,0.72)" },
            { top: 14, right: 14, borderTop: "2.5px solid rgba(255,255,255,0.72)", borderRight: "2.5px solid rgba(255,255,255,0.72)" },
            { bottom: 14, left: 14, borderBottom: "2.5px solid rgba(255,255,255,0.72)", borderLeft: "2.5px solid rgba(255,255,255,0.72)" },
            { bottom: 14, right: 14, borderBottom: "2.5px solid rgba(255,255,255,0.72)", borderRight: "2.5px solid rgba(255,255,255,0.72)" },
          ].map((pos, i) => (
            <div key={i} style={{ position: "absolute", width: 22, height: 22, pointerEvents: "none", ...pos }} />
          ))}
        </>
      )}

      {children}
    </div>
  );
};

/** Editorial rubber ink stamp with spring slam (never use for fake VERIFIED claims). */
export const PressRubberStamp: React.FC<{
  label: string;
  color?: string;
  bg?: string;
  delayFrames?: number;
  rotate?: number;
  style?: React.CSSProperties;
}> = ({
  label,
  color = "#B45309",
  bg = "rgba(255, 251, 235, 0.88)",
  delayFrames = 14,
  rotate = -7,
  style,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = spring({
    frame: Math.max(0, frame - delayFrames),
    fps,
    config: { damping: 10, stiffness: 260, mass: 0.7 },
  });
  if (frame < delayFrames) return null;
  const sc = interpolate(p, [0, 1], [1.85, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <div
      style={{
        display: "inline-flex",
        alignItems: "center",
        padding: "7px 16px",
        border: `3.5px solid ${color}`,
        outline: `1.5px solid ${color}`,
        outlineOffset: 3,
        borderRadius: 6,
        backgroundColor: bg,
        color,
        fontFamily: "'Consolas', 'Courier New', monospace",
        fontSize: 16,
        fontWeight: 900,
        letterSpacing: "0.14em",
        textTransform: "uppercase",
        transform: `rotate(${rotate}deg) scale(${sc})`,
        opacity: Math.min(0.94, p * 1.4),
        boxShadow: "0 4px 12px rgba(16,24,32,0.16)",
        pointerEvents: "none",
        ...style,
      }}
    >
      {label}
    </div>
  );
};
