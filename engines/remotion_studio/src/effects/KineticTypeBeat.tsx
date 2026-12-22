import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { evolvePath } from "@remotion/paths";
import {
  CLAMP,
  FONT_DEVANAGARI_SANS,
  FONT_DISPLAY,
  FONT_MONO,
  type EffectStageProps,
  getMasterPalette,
  getMasterStyle,
  headlineFontSize,
  isDevanagariText,
} from "./types";

export const KineticTypeBeat: React.FC<EffectStageProps> = ({
  headline,
  eyebrow = "KEY POINT",
  subline = "",
  statValue = "",
  statLabel = "",
  theme,
  durationFrames = 96,
  beatIdx = 0,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(30, Number(durationFrames) || 96);
  const style = getMasterStyle(theme);
  const p = getMasterPalette(style, theme);

  const words = String(headline || "").trim().split(/\s+/).filter(Boolean);
  const devHead = isDevanagariText(headline);
  const ringProg = interpolate(frame, [2, Math.min(34, dur * 0.55)], [0, 1], CLAMP);
  const waveProg = interpolate(frame, [6, Math.min(44, dur * 0.72)], [0, 1], CLAMP);
  const ringD = "M 540 160 A 380 380 0 1 1 539.9 160 Z";
  const curveD = "M 90 1320 Q 320 1120 540 1240 T 990 1140";
  const evRing = evolvePath(Math.max(0.005, ringProg), ringD);
  const evCurve = evolvePath(Math.max(0.005, waveProg), curveD);
  const numPop = spring({ frame: Math.max(0, frame - 4), fps, config: { damping: 12, stiffness: 200 } });

  return (
    <AbsoluteFill style={{ backgroundColor: p.bg, overflow: "hidden" }}>
      {/* Oversized geometric background watermark + animated evolvePath diagram */}
      <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
        <circle cx={540} cy={760} r={430} fill={p.accent} fillOpacity={p.isLight ? 0.06 : 0.09} />
        <path
          d={ringD}
          fill="none"
          stroke={p.accent}
          strokeWidth={4}
          strokeDasharray={evRing.strokeDasharray}
          strokeDashoffset={evRing.strokeDashoffset}
          opacity={0.42}
          transform="translate(0 220)"
        />
        <path
          d={curveD}
          fill="none"
          stroke={p.secondary}
          strokeWidth={6}
          strokeLinecap="round"
          strokeDasharray={evCurve.strokeDasharray}
          strokeDashoffset={evCurve.strokeDashoffset}
          opacity={0.65}
        />
        {/* Clean editorial horizontal rules */}
        <line x1={68} y1={270} x2={1012} y2={270} stroke={p.ink} strokeOpacity={0.18} strokeWidth={2} />
        <line x1={68} y1={1460} x2={1012} y2={1460} stroke={p.ink} strokeOpacity={0.18} strokeWidth={2} />
      </svg>

      {/* Top Eyebrow */}
      <div style={{ position: "absolute", top: 206, left: 68, right: 68, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span style={{ fontFamily: FONT_MONO, fontSize: 18, fontWeight: 900, letterSpacing: "0.18em", color: p.accent, textTransform: "uppercase" }}>
          // {eyebrow}
        </span>
        <span style={{ fontFamily: FONT_MONO, fontSize: 16, fontWeight: 800, color: p.muted }}>
          {String(beatIdx + 1).padStart(2, "0")}
        </span>
      </div>

      {/* Center Kinetic Word-by-Word Stack + Optional Hero Stat */}
      <div
        style={{
          position: "absolute",
          top: 310,
          bottom: 430,
          left: 68,
          right: 68,
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          gap: 28,
        }}
      >
        {statValue && (
          <div style={{ transform: `scale(${0.86 + numPop * 0.14})`, opacity: Math.min(1, numPop * 1.5), transformOrigin: "left center" }}>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: statValue.length > 8 ? 112 : 162, lineHeight: 0.92, color: p.accent }}>
              {statValue}
            </div>
            {statLabel && (
              <div style={{ fontFamily: FONT_MONO, fontSize: 20, fontWeight: 900, color: p.muted, letterSpacing: "0.14em", marginTop: 10, textTransform: "uppercase" }}>
                {statLabel}
              </div>
            )}
          </div>
        )}

        <div style={{ display: "flex", flexWrap: "wrap", gap: "10px 18px", alignItems: "baseline" }}>
          {words.slice(0, 10).map((w, i) => {
            const wp = spring({
              frame: Math.max(0, frame - (i * 3 + 2)),
              fps,
              config: { damping: 14, stiffness: 220 },
            });
            const isHi = i === words.length - 1 || i === Math.floor(words.length / 2);
            return (
              <span
                key={i}
                style={{
                  fontFamily: devHead ? FONT_DEVANAGARI_SANS : FONT_DISPLAY,
                  fontSize: headlineFontSize(headline, statValue ? 64 : 88),
                  fontWeight: 900,
                  lineHeight: devHead ? 1.18 : 0.98,
                  color: isHi && !statValue ? p.accent : p.ink,
                  display: "inline-block",
                  opacity: Math.min(1, wp * 1.6),
                  transform: `translateY(${(1 - wp) * 38}px)`,
                }}
              >
                {w}
              </span>
            );
          })}
        </div>

        {subline && subline.trim().toLowerCase() !== headline.trim().toLowerCase() && (
          <div style={{ fontFamily: FONT_DEVANAGARI_SANS, fontSize: 28, fontWeight: 600, lineHeight: 1.38, color: p.muted, maxWidth: "92%", borderLeft: `6px solid ${p.accent}`, paddingLeft: 20 }}>
            {subline.slice(0, 108)}
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
