import React from "react";
import { AbsoluteFill, Img, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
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
  resolveStageMedia,
} from "./types";

export const DiagonalSplitStage: React.FC<EffectStageProps> = ({
  headline,
  eyebrow = "KEY CONTRAST",
  leftTitle = "BEFORE",
  leftVal = "",
  rightTitle = "NOW",
  rightVal = "",
  statValue = "",
  imageUrl = "",
  theme,
  durationFrames = 110,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(30, Number(durationFrames) || 110);
  const style = getMasterStyle(theme);
  const p = getMasterPalette(style, theme);
  const src = resolveStageMedia(imageUrl);

  const slideTop = spring({ frame, fps, config: { damping: 14, stiffness: 170 } });
  const slideBot = spring({ frame: Math.max(0, frame - 6), fps, config: { damping: 14, stiffness: 170 } });
  const badgePop = spring({ frame: Math.max(0, frame - 14), fps, config: { damping: 10, stiffness: 260 } });
  const zoom = interpolate(frame, [0, dur], [1.05, 1.15], CLAMP);
  const devHead = isDevanagariText(headline);
  const hasVs = Boolean(leftVal || rightVal);

  return (
    <AbsoluteFill style={{ backgroundColor: p.bg, overflow: "hidden" }}>
      {/* Top Diagonal Panel: High-Contrast Photo */}
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: 0,
          height: 980,
          clipPath: "polygon(0 0, 100% 0, 100% 80%, 0 98%)",
          overflow: "hidden",
          transform: `translateY(${(1 - slideTop) * -90}px)`,
          backgroundColor: "#09090B",
        }}
      >
        {src ? (
          <Img
            src={src}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              objectPosition: "50% 24%",
              transform: `scale(${zoom})`,
              filter: p.isNoir ? "grayscale(95%) contrast(1.26)" : "contrast(1.1) saturate(1.14)",
            }}
          />
        ) : (
          <AbsoluteFill style={{ background: `linear-gradient(135deg, ${p.bg} 0%, ${p.accent}33 100%)` }} />
        )}
        <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(0,0,0,0.58) 0%, rgba(0,0,0,0.12) 48%, rgba(0,0,0,0.68) 100%)" }} />
        <div style={{ position: "absolute", top: 196, left: 48, right: 48 }}>
          <span style={{ display: "inline-block", backgroundColor: p.accent, color: p.isLight ? "#FFFFFF" : "#09090B", fontFamily: FONT_MONO, fontSize: 15, fontWeight: 900, letterSpacing: "0.14em", padding: "6px 14px", borderRadius: 4 }}>
            {eyebrow}
          </span>
        </div>
      </div>

      {/* Slanted Accent Divider Line */}
      <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 4 }}>
        <line x1={-10} y1={962} x2={1090} y2={784} stroke={p.accent} strokeWidth={12} />
      </svg>

      {/* Bottom Diagonal Panel: Editorial Contrast / Metric Stage */}
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: 782,
          bottom: 0,
          backgroundColor: p.surface,
          clipPath: "polygon(0 180px, 100% 0px, 100% 100%, 0 100%)",
          padding: "212px 48px 390px 48px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "flex-start",
          gap: 24,
          transform: `translateY(${(1 - slideBot) * 90}px)`,
        }}
      >
        <div style={{ fontFamily: FONT_DEVANAGARI_SANS, fontSize: headlineFontSize(headline, 52), fontWeight: 900, lineHeight: devHead ? 1.18 : 1.06, color: p.ink }}>
          {headline}
        </div>

        {hasVs ? (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>
            <div style={{ borderTop: `6px solid ${p.accent}`, paddingTop: 14 }}>
              <div style={{ fontFamily: FONT_MONO, fontSize: 16, fontWeight: 900, color: p.accent, letterSpacing: "0.08em" }}>
                {leftTitle.toUpperCase()}
              </div>
              <div style={{ fontFamily: FONT_DEVANAGARI_SANS, fontSize: 42, fontWeight: 900, color: p.ink, marginTop: 6, lineHeight: 1.06 }}>
                {leftVal || "—"}
              </div>
            </div>
            <div style={{ borderTop: `6px solid ${p.secondary}`, paddingTop: 14 }}>
              <div style={{ fontFamily: FONT_MONO, fontSize: 16, fontWeight: 900, color: p.secondary, letterSpacing: "0.08em" }}>
                {rightTitle.toUpperCase()}
              </div>
              <div style={{ fontFamily: FONT_DEVANAGARI_SANS, fontSize: 42, fontWeight: 900, color: p.ink, marginTop: 6, lineHeight: 1.06 }}>
                {rightVal || "—"}
              </div>
            </div>
          </div>
        ) : statValue ? (
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: 108, lineHeight: 0.96, color: p.accent, letterSpacing: "-0.01em" }}>
            {statValue}
          </div>
        ) : null}
      </div>

      {/* Center Slamming Badge on the diagonal line */}
      {hasVs && (
        <div
          style={{
            position: "absolute",
            left: 540 - 44,
            top: 874 - 44,
            width: 88,
            height: 88,
            borderRadius: 999,
            backgroundColor: p.ink,
            color: p.surface,
            border: `5px solid ${p.accent}`,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            fontFamily: FONT_DISPLAY,
            fontSize: 34,
            transform: `scale(${badgePop}) rotate(${(1 - badgePop) * -35}deg)`,
            zIndex: 8,
            boxShadow: "0 14px 32px rgba(0,0,0,0.45)",
          }}
        >
          VS
        </div>
      )}
    </AbsoluteFill>
  );
};
