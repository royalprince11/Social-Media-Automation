import React from "react";
import { AbsoluteFill, Easing, Img, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { GlassWidgetOverlay } from "./GlassWidgetOverlay";
import {
  CLAMP,
  FONT_DEVANAGARI_SANS,
  FONT_MONO,
  type EffectStageProps,
  getMasterPalette,
  getMasterStyle,
  headlineFontSize,
  isDevanagariText,
  resolveStageMedia,
} from "./types";

export const SpotlightFocusStage: React.FC<EffectStageProps> = ({
  headline,
  eyebrow = "SPOTLIGHT",
  statValue = "",
  statLabel = "",
  imageUrl = "",
  sourceCredit = "",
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

  const sweepX = interpolate(frame, [0, dur], beatIdx % 2 === 0 ? [28, 72] : [72, 28], {
    ...CLAMP,
    easing: Easing.bezier(0.37, 0, 0.63, 1),
  });
  const sweepY = interpolate(frame, [0, dur], [36, 48], CLAMP);
  const radius = interpolate(frame, [0, 24, dur], [240, 410, 360], CLAMP);
  const zoom = interpolate(frame, [0, dur], [1.04, 1.19], CLAMP);
  const enter = spring({ frame: Math.max(0, frame - 5), fps, config: { damping: 15, stiffness: 175 } });
  const devHead = isDevanagariText(headline);

  return (
    <AbsoluteFill style={{ backgroundColor: "#050506", overflow: "hidden" }}>
      {/* Full-bleed base subject */}
      {src && (
        <Img
          src={src}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            objectPosition: "50% 28%",
            transform: `scale(${zoom})`,
            filter: p.isNoir ? "grayscale(100%) contrast(1.30)" : "contrast(1.12) saturate(1.14)",
          }}
        />
      )}

      {/* Animated radial spotlight mask dimming everything outside the sweeping beam */}
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle ${radius}px at ${sweepX}% ${sweepY}%, rgba(0,0,0,0.02) 0%, rgba(0,0,0,0.22) 48%, rgba(5,5,7,0.84) 76%, rgba(5,5,7,0.95) 100%)`,
          pointerEvents: "none",
        }}
      />

      {/* Crisp thin reticle ring tracking the spotlight center */}
      <div
        style={{
          position: "absolute",
          left: `${sweepX}%`,
          top: `${sweepY}%`,
          width: 210,
          height: 210,
          marginLeft: -105,
          marginTop: -105,
          borderRadius: 999,
          border: `2px solid ${p.accent}CC`,
          boxShadow: `0 0 36px ${p.accent}55, inset 0 0 24px ${p.accent}22`,
          opacity: interpolate(frame, [6, 18, dur - 8, dur], [0, 0.88, 0.88, 0], CLAMP),
          pointerEvents: "none",
        }}
      />

      {/* Floating glass pill + stat */}
      <div
        style={{
          position: "absolute",
          top: 192,
          left: 44,
          right: 44,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-start",
        }}
      >
        <GlassWidgetOverlay label={eyebrow} accent={p.accent} isLight={false} compact delayFrames={4} />
        {statValue && (
          <GlassWidgetOverlay
            label={statLabel || "FOCUS"}
            value={statValue}
            accent={p.secondary || p.accent}
            isLight={false}
            align="right"
            delayFrames={14}
          />
        )}
      </div>

      {/* Bottom editorial headline above captions */}
      <div
        style={{
          position: "absolute",
          left: 48,
          right: 68,
          bottom: 416,
          opacity: Math.min(1, enter * 1.5),
          transform: `translateY(${(1 - enter) * 28}px)`,
        }}
      >
        <div
          style={{
            fontFamily: FONT_DEVANAGARI_SANS,
            fontSize: headlineFontSize(headline, 58),
            fontWeight: 900,
            lineHeight: devHead ? 1.16 : 1.05,
            color: "#FFFFFF",
            textShadow: "0 8px 30px rgba(0,0,0,0.88)",
          }}
        >
          {headline}
        </div>
        {sourceCredit && (
          <div style={{ marginTop: 10, fontFamily: FONT_MONO, fontSize: 13.5, fontWeight: 800, color: p.accent, letterSpacing: "0.1em", textTransform: "uppercase" }}>
            FOCUS · {sourceCredit.slice(0, 30)}
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
