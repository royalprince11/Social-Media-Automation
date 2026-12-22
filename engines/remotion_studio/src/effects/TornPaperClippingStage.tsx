import React, { useMemo } from "react";
import { AbsoluteFill, Img, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import rough from "roughjs";
import {
  CLAMP,
  FONT_DEVANAGARI_SANS,
  FONT_MONO,
  FONT_SERIF,
  type EffectStageProps,
  getMasterPalette,
  getMasterStyle,
  headlineFontSize,
  isDevanagariText,
  resolveStageMedia,
} from "./types";

function buildTornPolygonPoints(seed: number, w: number, h: number): string {
  const pts: string[] = [];
  const step = 46;
  const jitter = (idx: number, mult: number) => Math.sin(seed * 17.3 + idx * 9.7) * mult;
  // Top edge
  for (let x = 0; x <= w; x += step) pts.push(`${x},${Math.max(0, 6 + jitter(x, 6))}`);
  // Right edge
  for (let y = step; y <= h; y += step) pts.push(`${w - Math.max(0, 6 + jitter(y + 91, 6))},${y}`);
  // Bottom edge
  for (let x = w - step; x >= 0; x -= step) pts.push(`${x},${h - Math.max(0, 6 + jitter(x + 211, 6))}`);
  // Left edge
  for (let y = h - step; y >= step; y -= step) pts.push(`${Math.max(0, 6 + jitter(y + 317, 6))},${y}`);
  return pts.join(" ");
}

export const TornPaperClippingStage: React.FC<EffectStageProps> = ({
  headline,
  eyebrow = "DISPATCH",
  subline = "",
  imageUrl = "",
  sourceCredit = "",
  isVerified = false,
  theme,
  durationFrames = 110,
  beatIdx = 0,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(30, Number(durationFrames) || 110);
  const style = getMasterStyle(theme);
  const p = getMasterPalette(style, theme);
  const src = resolveStageMedia(imageUrl);

  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 165 } });
  const sweep = interpolate(frame, [10, Math.min(36, dur * 0.45)], [0, 100], CLAMP);
  const tilt = interpolate(frame, [0, dur], [beatIdx % 2 === 0 ? -2.2 : 2.1, beatIdx % 2 === 0 ? -0.6 : 0.7], CLAMP);
  const photoZoom = interpolate(frame, [0, dur], [1.03, 1.12], CLAMP);
  const devHead = isDevanagariText(headline);

  const tornPts = useMemo(() => buildTornPolygonPoints(beatIdx + 3, 920, 1180), [beatIdx]);
  const roughPaths = useMemo(() => {
    const gen = rough.generator();
    const rule = gen.line(42, 0, 820, 0, {
      stroke: p.isNoir ? "#F59E0B" : "#141416",
      strokeWidth: 3,
      roughness: 1.6,
      seed: beatIdx + 11,
    });
    const rect = gen.rectangle(10, 10, 804, 492, {
      stroke: p.isNoir ? "rgba(245,158,11,0.55)" : "#141416",
      strokeWidth: 2.6,
      roughness: 1.4,
      seed: beatIdx + 23,
    });
    const ops = [...gen.toPaths(rule), ...gen.toPaths(rect)];
    return ops;
  }, [p.isNoir, beatIdx]);

  const clipSurface = p.isNoir ? "#1A191C" : "#FCF8EE";
  const deskBg = p.isNoir
    ? "radial-gradient(circle at 50% 35%, #232226 0%, #0D0D0F 100%)"
    : "radial-gradient(circle at 50% 30%, #EFE6D4 0%, #D6C9AE 100%)";

  return (
    <AbsoluteFill
      style={{
        background: deskBg,
        overflow: "hidden",
        alignItems: "center",
        justifyContent: "flex-start",
        paddingTop: 184,
      }}
    >
      {/* Subtle desk newsprint dots */}
      <AbsoluteFill
        style={{
          opacity: p.isNoir ? 0.14 : 0.22,
          backgroundImage: p.isNoir
            ? "radial-gradient(rgba(255,255,255,0.22) 1px, transparent 1px)"
            : "radial-gradient(rgba(20,20,22,0.28) 1px, transparent 1px)",
          backgroundSize: "16px 16px",
          pointerEvents: "none",
        }}
      />

      {/* Torn Paper Clipping Card */}
      <div
        style={{
          position: "relative",
          width: 920,
          height: 1180,
          transform: `translateY(${(1 - enter) * 48}px) rotate(${tilt}deg) scale(${0.93 + enter * 0.07})`,
          opacity: Math.min(1, enter * 1.5),
          filter: "drop-shadow(0 30px 44px rgba(0,0,0,0.34))",
        }}
      >
        {/* Jagged paper SVG backdrop */}
        <svg width={920} height={1180} viewBox="0 0 920 1180" style={{ position: "absolute", inset: 0 }}>
          <polygon points={tornPts} fill={clipSurface} />
        </svg>

        {/* Masking tape strips at top corners */}
        <div style={{ position: "absolute", top: -14, left: 66, width: 138, height: 34, backgroundColor: "rgba(250, 232, 165, 0.72)", transform: "rotate(-6deg)", boxShadow: "0 2px 6px rgba(0,0,0,0.18)" }} />
        <div style={{ position: "absolute", top: -10, right: 72, width: 132, height: 32, backgroundColor: "rgba(250, 232, 165, 0.70)", transform: "rotate(7deg)", boxShadow: "0 2px 6px rgba(0,0,0,0.18)" }} />

        <div style={{ position: "relative", padding: "48px 48px 44px 48px", height: "100%", display: "flex", flexDirection: "column", gap: 22 }}>
          {/* Fictional Newspaper Double-Rule Masthead */}
          <div style={{ borderTop: `4px double ${p.isNoir ? "#F59E0B" : "#141416"}`, borderBottom: `2px solid ${p.isNoir ? "#F59E0B" : "#141416"}`, padding: "10px 0", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <span style={{ fontFamily: FONT_SERIF, fontSize: 24, fontWeight: 900, letterSpacing: "0.08em", color: p.isNoir ? "#F59E0B" : "#141416" }}>
              {p.isNoir ? "MIDNIGHT DISPATCH" : "THE DAILY CHRONICLE"}
            </span>
            <span style={{ fontFamily: FONT_MONO, fontSize: 15, fontWeight: 800, color: p.accent, letterSpacing: "0.1em", textTransform: "uppercase" }}>
              {eyebrow}
            </span>
          </div>

          {/* Photo Framed with RoughJS Hand-Drawn Border */}
          <div style={{ position: "relative", width: 824, height: 512, overflow: "hidden", backgroundColor: "#141416" }}>
            {src && (
              <Img
                src={src}
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "cover",
                  objectPosition: "50% 24%",
                  transform: `scale(${photoZoom})`,
                  filter: p.isNoir
                    ? "grayscale(100%) contrast(1.32) brightness(0.90)"
                    : "grayscale(65%) sepia(14%) contrast(1.12)",
                }}
              />
            )}
            <svg width={824} height={512} viewBox="0 0 824 512" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
              {roughPaths.slice(1).map((rp, i) => (
                <path key={i} d={rp.d} stroke={rp.stroke} strokeWidth={rp.strokeWidth} fill="none" />
              ))}
            </svg>
            {isVerified && (
              <div style={{ position: "absolute", bottom: 18, right: 18, border: `4px solid ${p.accent}`, backgroundColor: p.isNoir ? "rgba(17,17,19,0.88)" : "rgba(252,248,238,0.92)", color: p.accent, fontFamily: FONT_MONO, fontSize: 17, fontWeight: 900, letterSpacing: "0.14em", padding: "5px 14px", transform: "rotate(-6deg)" }}>
                VERIFIED
              </div>
            )}
          </div>

          {/* Highlighter-Swept Editorial Headline */}
          <div style={{ fontFamily: devHead ? FONT_DEVANAGARI_SANS : FONT_SERIF, fontSize: headlineFontSize(headline, 54), fontWeight: 900, lineHeight: devHead ? 1.2 : 1.08, color: p.ink }}>
            <span
              style={{
                backgroundImage: p.isNoir
                  ? `linear-gradient(120deg, rgba(220,38,38,0.62) ${sweep}%, transparent ${sweep}%)`
                  : `linear-gradient(120deg, rgba(253,224,71,0.78) ${sweep}%, transparent ${sweep}%)`,
                padding: "2px 8px",
                boxDecorationBreak: "clone",
                WebkitBoxDecorationBreak: "clone",
              }}
            >
              {headline}
            </span>
          </div>

          {subline && subline.trim().toLowerCase() !== headline.trim().toLowerCase() && (
            <div style={{ fontFamily: FONT_DEVANAGARI_SANS, fontSize: 24, fontWeight: 500, lineHeight: 1.4, color: p.muted }}>
              {subline.slice(0, 118)}
            </div>
          )}

          {/* RoughJS Footer Credit */}
          <div style={{ marginTop: "auto", paddingTop: 14, display: "flex", justifyContent: "space-between", alignItems: "center", position: "relative" }}>
            <svg width={824} height={6} viewBox="0 0 824 6" style={{ position: "absolute", top: 0, left: 0 }}>
              <path d={roughPaths[0]?.d || "M0 2 L824 2"} stroke={roughPaths[0]?.stroke || p.ink} strokeWidth={2.4} fill="none" />
            </svg>
            <span style={{ fontFamily: FONT_MONO, fontSize: 14, fontWeight: 800, color: p.muted }}>
              {p.isNoir ? "ARCHIVAL DOSSIER" : "PRESS CLIPPING"}
            </span>
            <span style={{ fontFamily: FONT_MONO, fontSize: 14, fontWeight: 800, color: p.accent, textTransform: "uppercase" }}>
              REF: {sourceCredit ? sourceCredit.slice(0, 26) : "PUBLIC RECORD"}
            </span>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
