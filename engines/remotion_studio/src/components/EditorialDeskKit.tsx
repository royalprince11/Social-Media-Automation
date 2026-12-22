import React, { useMemo } from "react";
import { AbsoluteFill, Img, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { evolvePath } from "@remotion/paths";
import rough from "roughjs";
import { buildDecklePolygon, TranslucentTape } from "./EditorialTextures";

/* ============================================================================
 * EditorialDeskKit.tsx
 * Reusable Vox / Johnny Harris / Fern physical editorial desk & real-image
 * manipulation toolkit. Zero rounded white SaaS cards. Zero HTML box grids.
 * ============================================================================ */

export type DeskMood = "warm_archive" | "dark_mat" | "corkboard";

/** Continuous physical desk backdrop with overhead lamp pool & tactile surface grain. */
export const ArchivalDeskSurface: React.FC<{
  mood?: DeskMood;
  children?: React.ReactNode;
}> = ({ mood = "warm_archive", children }) => {
  const bg =
    mood === "dark_mat"
      ? "radial-gradient(ellipse at 50% 34%, #2B2A26 0%, #171614 68%, #0E0D0C 100%)"
      : mood === "corkboard"
      ? "radial-gradient(ellipse at 50% 32%, #8C6643 0%, #6A492D 64%, #3F2A19 100%)"
      : "radial-gradient(ellipse at 48% 28%, #EFE5CE 0%, #D9C9A8 62%, #B9A37F 100%)";

  const pattern =
    mood === "dark_mat"
      ? "linear-gradient(rgba(255,248,230,0.045) 1px, transparent 1px), linear-gradient(90deg, rgba(255,248,230,0.045) 1px, transparent 1px)"
      : mood === "corkboard"
      ? "radial-gradient(rgba(25,14,6,0.28) 1.4px, transparent 1.6px), radial-gradient(rgba(245,215,175,0.16) 1.2px, transparent 1.5px)"
      : "linear-gradient(rgba(48,36,20,0.055) 1px, transparent 1px), linear-gradient(90deg, rgba(48,36,20,0.055) 1px, transparent 1px)";

  const pSize = mood === "corkboard" ? "13px 13px, 19px 19px" : "60px 60px";

  return (
    <AbsoluteFill style={{ background: bg, overflow: "hidden" }}>
      <AbsoluteFill style={{ backgroundImage: pattern, backgroundSize: pSize, pointerEvents: "none" }} />
      {/* Diagonal window/lamp light streak */}
      <AbsoluteFill
        style={{
          background:
            mood === "dark_mat"
              ? "linear-gradient(125deg, rgba(254,243,199,0.09) 0%, transparent 44%, rgba(0,0,0,0.34) 100%)"
              : "linear-gradient(125deg, rgba(255,252,240,0.26) 0%, transparent 46%, rgba(42,28,14,0.24) 100%)",
          pointerEvents: "none",
        }}
      />
      {children}
    </AbsoluteFill>
  );
};

/** Physical 3D glossy red pushpin casting directional desk shadow. */
export const RedPushpin: React.FC<{
  x: number;
  y: number;
  color?: string;
  size?: number;
}> = ({ x, y, color = "#DC2626", size = 28 }) => (
  <div
    style={{
      position: "absolute",
      left: x - size / 2,
      top: y - size / 2,
      width: size,
      height: size,
      pointerEvents: "none",
      zIndex: 30,
    }}
  >
    {/* Cast pin shadow */}
    <div
      style={{
        position: "absolute",
        left: size * 0.36,
        top: size * 0.44,
        width: size * 0.85,
        height: size * 0.55,
        borderRadius: 99,
        backgroundColor: "rgba(16,10,6,0.42)",
        filter: "blur(3px)",
        transform: "rotate(-18deg)",
      }}
    />
    {/* Glossy plastic pin head */}
    <div
      style={{
        position: "relative",
        width: size,
        height: size,
        borderRadius: 99,
        background: `radial-gradient(circle at 34% 30%, #FCA5A5 0%, ${color} 44%, #7F1D1D 100%)`,
        border: "1.5px solid rgba(255,255,255,0.45)",
        boxShadow: "0 4px 8px rgba(0,0,0,0.38)",
      }}
    />
  </div>
);

/** Animated taut red/gold string connecting two pinned points on a board/desk. */
export const CorkboardString: React.FC<{
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  width?: number;
  height?: number;
  color?: string;
  sag?: number;
  delayFrames?: number;
  drawFrames?: number;
  strokeWidth?: number;
  zIndex?: number;
}> = ({
  x1,
  y1,
  x2,
  y2,
  width = 1080,
  height = 1320,
  color = "#DC2626",
  sag = 28,
  delayFrames = 2,
  drawFrames = 20,
  strokeWidth = 5,
  zIndex = 12,
}) => {
  const frame = useCurrentFrame();
  const mx = (x1 + x2) / 2;
  const my = (y1 + y2) / 2 + sag;
  const d = `M ${x1} ${y1} Q ${mx} ${my} ${x2} ${y2}`;
  const prog = interpolate(frame, [delayFrames, delayFrames + drawFrames], [0.02, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const ev = evolvePath(prog, d);

  return (
    <svg
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex }}
    >
      {/* Subtle drop shadow of taut string */}
      <path
        d={d}
        fill="none"
        stroke="rgba(16,10,6,0.38)"
        strokeWidth={strokeWidth + 2}
        strokeLinecap="round"
        transform="translate(3, 6)"
        strokeDasharray={ev.strokeDasharray}
        strokeDashoffset={ev.strokeDashoffset}
      />
      <path
        d={d}
        fill="none"
        stroke={color}
        strokeWidth={strokeWidth}
        strokeLinecap="round"
        strokeDasharray={ev.strokeDasharray}
        strokeDashoffset={ev.strokeDashoffset}
      />
    </svg>
  );
};

/** Torn-edge photographic press print / polaroid physically taped onto the desk. */
export const TornPhotoPrint: React.FC<{
  src: string;
  width: number;
  height: number;
  caption?: string;
  credit?: string;
  objectPosition?: string;
  rotate?: number;
  seed?: number;
  polaroid?: boolean;
  tape?: boolean;
  pin?: boolean;
  filter?: string;
  style?: React.CSSProperties;
  children?: React.ReactNode;
}> = ({
  src,
  width,
  height,
  caption = "",
  credit = "",
  objectPosition = "50% 24%",
  rotate = -2,
  seed = 7,
  polaroid = false,
  tape = true,
  pin = false,
  filter = "contrast(1.08) saturate(1.06) sepia(6%)",
  style,
  children,
}) => {
  const poly = useMemo(() => buildDecklePolygon(width, height, seed, 5.5, 28), [width, height, seed]);
  const clipId = `photo-deckle-${seed}-${Math.round(width)}x${Math.round(height)}`;
  const pad = polaroid ? 14 : 0;
  const botPad = polaroid ? (caption ? 56 : 36) : 0;

  return (
    <div
      style={{
        position: "relative",
        width,
        height,
        transform: `rotate(${rotate}deg)`,
        filter: "drop-shadow(0 22px 32px rgba(14,10,6,0.44)) drop-shadow(0 6px 10px rgba(14,10,6,0.28))",
        ...style,
      }}
    >
      {tape && (
        <TranslucentTape
          width={Math.min(130, width * 0.44)}
          height={28}
          rotate={rotate < 0 ? 5 : -5}
          style={{ top: -13, left: "50%", marginLeft: -Math.min(130, width * 0.44) / 2 }}
        />
      )}
      {pin && <RedPushpin x={width / 2} y={14} />}

      {polaroid ? (
        <div
          style={{
            width: "100%",
            height: "100%",
            backgroundColor: "#FAF4E6",
            backgroundImage: "linear-gradient(155deg, #FFFDF7 0%, #EFE5CE 100%)",
            padding: `${pad}px ${pad}px ${botPad}px ${pad}px`,
            borderRadius: 4,
            border: "1px solid rgba(72,56,34,0.25)",
            position: "relative",
          }}
        >
          <div style={{ width: "100%", height: "100%", overflow: "hidden", position: "relative", backgroundColor: "#141414" }}>
            <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition, filter }} />
            <div
              style={{
                position: "absolute",
                inset: 0,
                opacity: 0.16,
                backgroundImage: "radial-gradient(circle, rgba(16,24,32,0.75) 0.9px, transparent 1.1px)",
                backgroundSize: "6px 6px",
                pointerEvents: "none",
              }}
            />
            {children}
          </div>
          {(caption || credit) && (
            <div
              style={{
                position: "absolute",
                left: pad + 2,
                right: pad + 2,
                bottom: 10,
                display: "flex",
                justifyContent: "space-between",
                alignItems: "baseline",
              }}
            >
              <span style={{ fontFamily: "'Georgia', serif", fontSize: 19, fontWeight: 900, color: "#1B1815" }}>
                {caption}
              </span>
              <span style={{ fontFamily: "'Consolas', monospace", fontSize: 11, fontWeight: 800, color: "#786248" }}>
                {credit}
              </span>
            </div>
          )}
        </div>
      ) : (
        <div style={{ position: "relative", width: "100%", height: "100%" }}>
          <svg width={width} height={height} style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
            <defs>
              <clipPath id={clipId}>
                <polygon points={poly} />
              </clipPath>
            </defs>
            <polygon points={poly} fill="#FAF4E6" />
          </svg>
          <div style={{ position: "absolute", inset: 0, clipPath: `url(#${clipId})`, overflow: "hidden", backgroundColor: "#141414" }}>
            <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition, filter }} />
            {children}
          </div>
        </div>
      )}
    </div>
  );
};

/** Hand-drawn roughjs ink annotation animated DIRECTLY on top of real photos. */
export const InkAnnotation: React.FC<{
  kind: "circle" | "arrow" | "bracket_left" | "bracket_right" | "underline" | "cross";
  width: number;
  height: number;
  color?: string;
  strokeWidth?: number;
  delayFrames?: number;
  drawFrames?: number;
  seed?: number;
  style?: React.CSSProperties;
}> = ({
  kind,
  width,
  height,
  color = "#EF4444",
  strokeWidth = 6,
  delayFrames = 4,
  drawFrames = 18,
  seed = 19,
  style,
}) => {
  const frame = useCurrentFrame();
  const paths = useMemo(() => {
    const gen = rough.generator();
    const cx = width / 2;
    const cy = height / 2;
    const ops = [];
    if (kind === "circle") {
      ops.push(
        ...gen.toPaths(
          gen.ellipse(cx, cy, width * 0.88, height * 0.86, {
            stroke: color,
            strokeWidth,
            roughness: 1.9,
            seed,
          })
        )
      );
    } else if (kind === "underline") {
      ops.push(
        ...gen.toPaths(
          gen.line(8, cy, width - 8, cy - 3, {
            stroke: color,
            strokeWidth,
            roughness: 1.8,
            seed,
          })
        )
      );
    } else if (kind === "cross") {
      ops.push(
        ...gen.toPaths(gen.line(10, 10, width - 10, height - 10, { stroke: color, strokeWidth, roughness: 1.6, seed })),
        ...gen.toPaths(gen.line(width - 10, 10, 10, height - 10, { stroke: color, strokeWidth, roughness: 1.6, seed: seed + 3 }))
      );
    } else if (kind === "bracket_left") {
      ops.push(
        ...gen.toPaths(
          gen.linearPath(
            [
              [width - 8, 8],
              [10, 8],
              [10, height - 8],
              [width - 8, height - 8],
            ],
            { stroke: color, strokeWidth, roughness: 1.2, seed }
          )
        )
      );
    } else if (kind === "bracket_right") {
      ops.push(
        ...gen.toPaths(
          gen.linearPath(
            [
              [8, 8],
              [width - 10, 8],
              [width - 10, height - 8],
              [8, height - 8],
            ],
            { stroke: color, strokeWidth, roughness: 1.2, seed }
          )
        )
      );
    } else {
      // curved arrow from bottom-left -> top-right
      ops.push(
        ...gen.toPaths(
          gen.curve(
            [
              [10, height - 14],
              [width * 0.42, height * 0.28],
              [width - 14, 18],
            ],
            { stroke: color, strokeWidth, roughness: 1.3, seed }
          )
        ),
        ...gen.toPaths(gen.line(width - 36, 14, width - 12, 18, { stroke: color, strokeWidth, roughness: 1.1, seed: seed + 1 })),
        ...gen.toPaths(gen.line(width - 20, 42, width - 12, 18, { stroke: color, strokeWidth, roughness: 1.1, seed: seed + 2 }))
      );
    }
    return ops;
  }, [kind, width, height, color, strokeWidth, seed]);

  const prog = interpolate(frame, [delayFrames, delayFrames + drawFrames], [0.08, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <svg
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      style={{
        position: "absolute",
        pointerEvents: "none",
        overflow: "visible",
        filter: "drop-shadow(0 4px 10px rgba(0,0,0,0.42))",
        ...style,
      }}
    >
      {paths.map((p, i) => {
        const ev = evolvePath(prog, p.d);
        return (
          <path
            key={i}
            d={p.d}
            stroke={p.stroke}
            strokeWidth={p.strokeWidth}
            strokeLinecap="round"
            fill="none"
            strokeDasharray={ev.strokeDasharray}
            strokeDashoffset={ev.strokeDashoffset}
          />
        );
      })}
    </svg>
  );
};

/** Torn masking-tape strip label (replaces rounded fintech pill/grid boxes!). */
export const TapeStripLabel: React.FC<{
  text: string;
  sub?: string;
  bg?: string;
  color?: string;
  rotate?: number;
  accent?: string;
  style?: React.CSSProperties;
}> = ({
  text,
  sub = "",
  bg = "#FAF2DC",
  color = "#1A1714",
  rotate = -2,
  accent = "#065F46",
  style,
}) => (
  <div
    style={{
      display: "inline-flex",
      flexDirection: "column",
      padding: "10px 20px 10px 18px",
      backgroundColor: bg,
      borderLeft: `6px solid ${accent}`,
      boxShadow: "0 10px 20px rgba(14,10,6,0.34), 0 2px 4px rgba(14,10,6,0.22)",
      transform: `rotate(${rotate}deg)`,
      clipPath: "polygon(1% 4%, 99% 0%, 100% 34%, 98% 68%, 100% 100%, 1% 96%, 0% 62%, 2% 28%)",
      ...style,
    }}
  >
    <span
      style={{
        fontFamily: "'Anton', 'Poppins', 'Nirmala UI', sans-serif",
        fontSize: 30,
        lineHeight: 1.02,
        letterSpacing: "0.02em",
        color,
      }}
    >
      {text}
    </span>
    {sub && (
      <span
        style={{
          fontFamily: "'Consolas', monospace",
          fontSize: 12.5,
          fontWeight: 900,
          color: accent,
          marginTop: 2,
          letterSpacing: "0.06em",
        }}
      >
        {sub}
      </span>
    )}
  </div>
);

/** Textured editorial ink stamp slamming straight onto documents/barriers. */
export const DeskStamp: React.FC<{
  label: string;
  color?: string;
  bg?: string;
  rotate?: number;
  delayFrames?: number;
  fontSize?: number;
  style?: React.CSSProperties;
}> = ({
  label,
  color = "#B91C1C",
  bg = "rgba(255, 248, 240, 0.90)",
  rotate = -9,
  delayFrames = 6,
  fontSize = 22,
  style,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = spring({
    frame: Math.max(0, frame - delayFrames),
    fps,
    config: { damping: 11, stiffness: 250, mass: 0.7 },
  });
  const sc = frame < delayFrames ? 0.001 : interpolate(p, [0, 1], [1.75, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <div
      style={{
        display: "inline-flex",
        alignItems: "center",
        justifyContent: "center",
        padding: "8px 18px",
        border: `4px solid ${color}`,
        outline: `2px solid ${color}`,
        outlineOffset: 3,
        borderRadius: 4,
        backgroundColor: bg,
        color,
        fontFamily: "'Consolas', 'Courier New', monospace",
        fontSize,
        fontWeight: 900,
        letterSpacing: "0.12em",
        textTransform: "uppercase",
        transform: `rotate(${rotate}deg) scale(${sc})`,
        opacity: frame < delayFrames ? 0 : Math.min(0.95, p * 1.4),
        boxShadow: "0 8px 18px rgba(0,0,0,0.28)",
        pointerEvents: "none",
        ...style,
      }}
    >
      {label}
    </div>
  );
};
