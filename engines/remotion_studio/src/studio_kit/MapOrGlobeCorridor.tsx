import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { RealGlobeArc } from "../components/RealGlobeArc";
import { TapeStripLabel } from "../components/EditorialDeskKit";
import { useOrganicDrift } from "../components/EditorialTextures";
import indiaOutlineJson from "../data/india_official_outline.json";
import { HeroPoster } from "./HeroPoster";
import { CLAMP, FONT_DISPLAY, FONT_MONO, STAGE_BOX } from "./tokens";
import { cleanUniqueChips, type StudioBeatSpec, type StudioPalette, type StudioRenderMode } from "./types";

const INDIA_RINGS: number[][][] = ((indiaOutlineJson as any)?.rings || []);
function project2D(lon: number, lat: number, w = 986, h = 974): [number, number] {
  const x = ((lon + 180) / 360) * w;
  const y = ((90 - Math.max(-60, Math.min(82, lat))) / 150) * h;
  return [x, y];
}

const CorridorMap2D: React.FC<{
  fromCoords: [number, number];
  toCoords: [number, number];
  fromLabel: string;
  toLabel: string;
  distanceLabel?: string;
  palette: StudioPalette;
  dur: number;
  width: number;
  height: number;
}> = ({ fromCoords, toCoords, fromLabel, toLabel, distanceLabel, palette, dur, width, height }) => {
  const frame = useCurrentFrame();
  const [x1, y1] = project2D(fromCoords[0], fromCoords[1], width, height);
  const [x2, y2] = project2D(toCoords[0], toCoords[1], width, height);
  const midX = (x1 + x2) / 2;
  const midY = Math.min(y1, y2) - Math.max(70, Math.abs(x2 - x1) * 0.25);
  const p = interpolate(frame, [0, Math.min(dur * 0.7, 72)], [0, 1], CLAMP);
  const pulse = ((frame * 2.5) % 50) / 50;
  const indiaPath = INDIA_RINGS.filter((r) => Array.isArray(r) && r.length >= 3)
    .map((r) => {
      const pts = r.map((pt) => project2D(Number(pt[0]), Number(pt[1]), width, height));
      return `M ${pts[0][0].toFixed(1)} ${pts[0][1].toFixed(1)} ` + pts.slice(1).map((q) => `L ${q[0].toFixed(1)} ${q[1].toFixed(1)}`).join(" ") + " Z";
    })
    .join(" ");
  const minX = Math.min(x1, x2);
  const maxX = Math.max(x1, x2);
  const minY = Math.min(y1, y2, midY);
  const maxY = Math.max(y1, y2);
  const span = Math.max(240, maxX - minX + 260, maxY - minY + 260);
  const cx = (minX + maxX) / 2;
  const cy = (minY + maxY) / 2;
  const vbW = interpolate(p, [0, 1], [width, Math.min(width, span * 1.15)]);
  const vbH = (vbW / width) * height;
  const vbX = Math.max(0, Math.min(width - vbW, cx - vbW / 2));
  const vbY = Math.max(0, Math.min(height - vbH, cy - vbH / 2));

  return (
    <svg viewBox={`${vbX.toFixed(1)} ${vbY.toFixed(1)} ${vbW.toFixed(1)} ${vbH.toFixed(1)}`} width={width} height={height} style={{ display: "block", width: "100%", height: "100%" }}>
      <defs>
        <pattern id="skGrid2d" width="48" height="48" patternUnits="userSpaceOnUse">
          <path d="M 48 0 L 0 0 0 48" fill="none" stroke="rgba(148,163,184,0.12)" strokeWidth="1" />
        </pattern>
      </defs>
      <rect width={width} height={height} fill="url(#skGrid2d)" />
      {indiaPath && <path d={indiaPath} fill={`${palette.primary}55`} stroke={palette.primaryBright} strokeWidth={1.6} opacity={0.9} />}
      <path d={`M ${x1} ${y1} Q ${midX} ${midY} ${x2} ${y2}`} fill="none" stroke={palette.accentBright} strokeWidth={4} strokeDasharray="10 8" pathLength={1} strokeDashoffset={1 - p} />
      <circle cx={x1} cy={y1} r={8 + pulse * 18} fill="none" stroke={palette.primaryBright} strokeWidth={2.5} opacity={1 - pulse} />
      <circle cx={x1} cy={y1} r={7} fill={palette.primaryBright} stroke="#FFFFFF" strokeWidth={2} />
      <circle cx={x2} cy={y2} r={8 + pulse * 18} fill="none" stroke={palette.accentBright} strokeWidth={2.5} opacity={1 - pulse} />
      <circle cx={x2} cy={y2} r={7} fill={palette.accentBright} stroke="#FFFFFF" strokeWidth={2} />
      <text x={x1} y={y1 - 14} textAnchor="middle" fill="#FFFFFF" fontFamily={FONT_MONO} fontSize={14} fontWeight={900}>{fromLabel.toUpperCase()}</text>
      <text x={x2} y={y2 - 14} textAnchor="middle" fill={palette.accentBright} fontFamily={FONT_MONO} fontSize={14} fontWeight={900}>{toLabel.toUpperCase()}</text>
      {distanceLabel && <text x={midX} y={midY + 20} textAnchor="middle" fill="#E2E8F0" fontFamily={FONT_MONO} fontSize={13} fontWeight={900}>{distanceLabel.toUpperCase()}</text>}
    </svg>
  );
};

const StageBox: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div
    style={{
      position: "absolute",
      top: STAGE_BOX.top,
      bottom: STAGE_BOX.bottom,
      left: STAGE_BOX.left,
      right: STAGE_BOX.right,
      overflow: "hidden",
    }}
  >
    {children}
  </div>
);

/**
 * Template 2: Animated 3D globe corridor.
 * STRICT NO-HARDCODED-DEFAULTS RULE: If valid from_coords, to_coords, from_label,
 * and to_label are NOT explicitly provided, cleanly fall back to HeroPoster.
 */
export const MapOrGlobeCorridor: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
  renderMode?: StudioRenderMode;
}> = ({ beat, palette, renderMode = "local_3d" }) => {
  const dur = Math.max(30, beat.duration_frames || 120);
  const drift = useOrganicDrift(`sk-map-${beat.id}`, 2, 2, 0);

  const fromLabel = String(beat.from_label || "").trim();
  const toLabel = String(beat.to_label || "").trim();
  const hasCoords =
    Boolean(fromLabel && toLabel) &&
    Array.isArray(beat.from_coords) &&
    beat.from_coords.length === 2 &&
    Array.isArray(beat.to_coords) &&
    beat.to_coords.length === 2 &&
    beat.from_coords.every((n) => Number.isFinite(Number(n))) &&
    beat.to_coords.every((n) => Number.isFinite(Number(n)));

  if (!hasCoords) {
    return <HeroPoster beat={beat} palette={palette} />;
  }

  const chips = cleanUniqueChips(beat.chips, 3);

  return (
    <StageBox>
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          height: "100%",
          justifyContent: "space-between",
          gap: 16,
        }}
      >
        <div style={{ transform: `translate3d(${drift.x * 0.4}px, 0, 0)` }}>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            {beat.eyebrow ? (
              <TapeStripLabel
                text={beat.eyebrow.slice(0, 26)}
                bg={palette.primary}
                color="#FFFFFF"
                accent={palette.accentBright}
                rotate={-1.2}
              />
            ) : (
              <span />
            )}
            <span
              style={{
                fontFamily: FONT_MONO,
                fontSize: 15,
                fontWeight: 900,
                color: palette.primaryBright,
                letterSpacing: "0.1em",
              }}
            >
              {`${fromLabel.toUpperCase()} ↔ ${toLabel.toUpperCase()}`.slice(0, 28)}
            </span>
          </div>
          <div
            style={{
              marginTop: 12,
              fontFamily: FONT_DISPLAY,
              fontSize: 78,
              lineHeight: 0.94,
              color: palette.inkDark,
              textShadow: "0 8px 20px rgba(0,0,0,0.45)",
              textTransform: "uppercase",
            }}
          >
            <span style={{ color: palette.primaryBright }}>{fromLabel}</span> →{" "}
            <span style={{ color: palette.accentBright }}>{toLabel}</span>
          </div>
        </div>

        <div
          style={{
            width: 992,
            height: chips.length > 0 ? 980 : 1070,
            borderRadius: 24,
            border: "3px solid rgba(250,245,232,0.28)",
            boxShadow: "0 26px 58px rgba(0,0,0,0.58)",
            overflow: "hidden",
            display: "flex",
            position: "relative",
            background: "radial-gradient(circle at 50% 45%, #0D233A 0%, #050C17 72%)",
          }}
        >
          {renderMode === "cloud_2d" ? (
            <CorridorMap2D
              fromCoords={[Number(beat.from_coords![0]), Number(beat.from_coords![1])]}
              toCoords={[Number(beat.to_coords![0]), Number(beat.to_coords![1])]}
              fromLabel={fromLabel}
              toLabel={toLabel}
              distanceLabel={beat.distance_label || ""}
              palette={palette}
              dur={dur}
              width={986}
              height={chips.length > 0 ? 974 : 1064}
            />
          ) : (
            <RealGlobeArc
              fromCoords={[Number(beat.from_coords![0]), Number(beat.from_coords![1])]}
              toCoords={[Number(beat.to_coords![0]), Number(beat.to_coords![1])]}
              fromLabel={fromLabel}
              fromSub={beat.from_sub || ""}
              toLabel={toLabel}
              toSub={beat.to_sub || ""}
              fromColor={palette.primaryBright}
              toColor={palette.accentBright}
              arcColor={palette.primaryBright}
              distanceLabel={beat.distance_label || ""}
              highlightIndia={Boolean(beat.highlight_india)}
              width={986}
              height={chips.length > 0 ? 974 : 1064}
              durationFrames={dur}
              fov={34}
              borderRadius={0}
            />
          )}
        </div>

        {chips.length > 0 && (
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 14 }}>
            {chips.map((c, idx) => (
              <TapeStripLabel
                key={idx}
                text={c.label.slice(0, 18)}
                sub={c.sub ? c.sub.slice(0, 22) : undefined}
                bg={idx === 0 ? "#FAF2DC" : idx === 1 ? palette.accentSoft : palette.primarySoft}
                color="#141210"
                accent={idx === 1 ? palette.accent : palette.primary}
                rotate={idx === 1 ? 1.4 : idx === 0 ? -1.5 : -1}
              />
            ))}
          </div>
        )}
      </div>
    </StageBox>
  );
};
