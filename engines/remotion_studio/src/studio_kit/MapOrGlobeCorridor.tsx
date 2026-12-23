import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { RealGlobeArc } from "../components/RealGlobeArc";
import { TapeStripLabel } from "../components/EditorialDeskKit";
import { useOrganicDrift } from "../components/EditorialTextures";
import { CLAMP, FONT_DISPLAY, FONT_MONO, FONT_SANS, STAGE_BOX } from "./tokens";
import type { StudioBeatSpec, StudioPalette } from "./types";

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

/** Template 2: Animated 3D globe (RealGlobeArc) OR 2D corridor arc fallback with metric chips. */
export const MapOrGlobeCorridor: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const dur = Math.max(30, beat.duration_frames || 120);
  const drift = useOrganicDrift(`sk-map-${beat.id}`, 2, 2, 0);

  const hasCoords =
    Array.isArray(beat.from_coords) &&
    beat.from_coords.length === 2 &&
    Array.isArray(beat.to_coords) &&
    beat.to_coords.length === 2 &&
    beat.from_coords.every((n) => Number.isFinite(Number(n))) &&
    beat.to_coords.every((n) => Number.isFinite(Number(n)));

  const fromLabel = beat.from_label || "India";
  const toLabel = beat.to_label || "Global Hub";
  const chips = (beat.chips && beat.chips.length > 0
    ? beat.chips
    : [
        { label: beat.distance_label || "CORRIDOR", sub: "ACTIVE ROUTE" },
        { label: beat.stat_value || "KEY LINK", sub: beat.stat_label || "VERIFIED FOCUS" },
        { label: beat.badge || "2026", sub: beat.source_credit || "SOURCE BRIEF" },
      ]
  ).slice(0, 3);

  const arcPct = interpolate(frame, [4, Math.min(48, dur * 0.65)], [0.06, 1], CLAMP);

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
            <TapeStripLabel
              text={(beat.eyebrow || "CORRIDOR · ORBIT VIEW").slice(0, 26)}
              bg={palette.primary}
              color="#FFFFFF"
              accent={palette.accentBright}
              rotate={-1.2}
            />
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
            height: 980,
            borderRadius: 24,
            border: "3px solid rgba(250,245,232,0.28)",
            boxShadow: "0 26px 58px rgba(0,0,0,0.58)",
            overflow: "hidden",
            display: "flex",
            position: "relative",
            background: "radial-gradient(circle at 50% 45%, #0D233A 0%, #050C17 72%)",
          }}
        >
          {hasCoords ? (
            <RealGlobeArc
              fromCoords={[Number(beat.from_coords![0]), Number(beat.from_coords![1])]}
              toCoords={[Number(beat.to_coords![0]), Number(beat.to_coords![1])]}
              fromLabel={fromLabel}
              fromSub={beat.from_sub || "ORIGIN"}
              toLabel={toLabel}
              toSub={beat.to_sub || "DESTINATION"}
              fromColor={palette.primaryBright}
              toColor={palette.accentBright}
              arcColor={palette.primaryBright}
              distanceLabel={beat.distance_label || ""}
              highlightIndia={beat.highlight_india ?? true}
              width={986}
              height={974}
              durationFrames={dur}
              fov={34}
              borderRadius={0}
            />
          ) : (
            <div style={{ width: "100%", height: "100%", position: "relative" }}>
              {/* Stylized orbital grid 2D corridor fallback when coords aren't provided */}
              <svg width="992" height="980" viewBox="0 0 992 980">
                <defs>
                  <radialGradient id={`mg-${beat.id}`} cx="50%" cy="46%" r="52%">
                    <stop offset="0%" stopColor={palette.primary} stopOpacity="0.45" />
                    <stop offset="100%" stopColor="#050C17" stopOpacity="0" />
                  </radialGradient>
                </defs>
                <rect width="992" height="980" fill={`url(#mg-${beat.id})`} />
                {Array.from({ length: 12 }).map((_, i) => (
                  <line key={`h${i}`} x1={0} y1={i * 88} x2={992} y2={i * 88} stroke="rgba(255,255,255,0.06)" strokeWidth={1.5} />
                ))}
                {Array.from({ length: 12 }).map((_, i) => (
                  <line key={`v${i}`} x1={i * 90} y1={0} x2={i * 90} y2={980} stroke="rgba(255,255,255,0.06)" strokeWidth={1.5} />
                ))}
                <circle cx={496} cy={490} r={340} fill="none" stroke="rgba(255,255,255,0.12)" strokeWidth={2} strokeDasharray="10 10" />
                <circle cx={496} cy={490} r={220} fill="none" stroke="rgba(255,255,255,0.10)" strokeWidth={1.5} />
                {/* Guide arc */}
                <path
                  d="M 190 610 Q 496 200 802 410"
                  fill="none"
                  stroke="rgba(255,255,255,0.22)"
                  strokeWidth={5}
                  strokeDasharray="10 12"
                />
                {/* Animated active arc */}
                <path
                  d="M 190 610 Q 496 200 802 410"
                  fill="none"
                  stroke={palette.primaryBright}
                  strokeWidth={9}
                  strokeLinecap="round"
                  pathLength={100}
                  strokeDasharray={`${Math.max(4, arcPct * 100)} 120`}
                />
                <circle cx={190} cy={610} r={22} fill={palette.primaryBright} stroke="#FFFFFF" strokeWidth={5} />
                <circle cx={802} cy={410} r={22} fill={palette.accentBright} stroke="#FFFFFF" strokeWidth={5} />
              </svg>
              <div style={{ position: "absolute", left: 74, top: 648, fontFamily: FONT_DISPLAY, fontSize: 44, color: "#FFFFFF" }}>
                {fromLabel.toUpperCase()}
              </div>
              <div style={{ position: "absolute", right: 74, top: 448, fontFamily: FONT_DISPLAY, fontSize: 44, color: palette.accentBright, textAlign: "right" }}>
                {toLabel.toUpperCase()}
              </div>
              {beat.subline && (
                <div style={{ position: "absolute", left: 72, right: 72, bottom: 72, fontFamily: FONT_SANS, fontSize: 30, fontWeight: 700, color: "#E2E8F0", textAlign: "center" }}>
                  {beat.subline}
                </div>
              )}
            </div>
          )}
        </div>

        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 14 }}>
          {chips.map((c, idx) => (
            <TapeStripLabel
              key={idx}
              text={String(c.label || "").slice(0, 18)}
              sub={c.sub ? String(c.sub).slice(0, 22) : undefined}
              bg={idx === 0 ? "#FAF2DC" : idx === 1 ? palette.accentSoft : palette.primarySoft}
              color="#141210"
              accent={idx === 1 ? palette.accent : palette.primary}
              rotate={idx === 1 ? 1.4 : idx === 0 ? -1.5 : -1}
            />
          ))}
        </div>
      </div>
    </StageBox>
  );
};
