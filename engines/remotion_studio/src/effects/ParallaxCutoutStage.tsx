import React from "react";
import { AbsoluteFill, Img, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { GlassWidgetOverlay } from "./GlassWidgetOverlay";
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

export const ParallaxCutoutStage: React.FC<EffectStageProps> = ({
  headline,
  eyebrow = "",
  statValue = "",
  statLabel = "",
  imageUrl = "",
  cutoutUrl = "",
  sourceCredit = "",
  theme,
  durationFrames = 110,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(30, Number(durationFrames) || 110);
  const style = getMasterStyle(theme);
  const p = getMasterPalette(style, theme);

  const bgSrc = resolveStageMedia(imageUrl);
  const fgSrc = resolveStageMedia(cutoutUrl);
  const hasRealCutout = Boolean(fgSrc);

  // Parallax velocities: BG drifts slowly, giant typography slides mid, cutout pops forward fastest
  const bgScale = interpolate(frame, [0, dur], [1.14, 1.24], CLAMP);
  const bgX = interpolate(frame, [0, dur], [18, -18], CLAMP);
  const giantTextX = interpolate(frame, [0, dur], [48, -64], CLAMP);
  const fgScale = interpolate(frame, [0, dur], [1.0, 1.11], CLAMP);
  const fgY = interpolate(frame, [0, dur], [26, -12], CLAMP);
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 155 } });
  const giantWord = (eyebrow || headline || "REPORT").split(/\s+/).slice(0, 2).join(" ");
  const devGiant = isDevanagariText(giantWord);
  const devHead = isDevanagariText(headline);

  return (
    <AbsoluteFill style={{ backgroundColor: p.bg, overflow: "hidden" }}>
      {/* Layer 1: Darkened blurred atmosphere */}
      {bgSrc && (
        <Img
          src={bgSrc}
          style={{
            position: "absolute",
            inset: -40,
            width: "calc(100% + 80px)",
            height: "calc(100% + 80px)",
            objectFit: "cover",
            transform: `scale(${bgScale}) translateX(${bgX}px)`,
            filter: p.isLight
              ? "blur(26px) brightness(0.92) saturate(0.75)"
              : "blur(22px) brightness(0.32) saturate(1.15)",
            opacity: 0.92,
          }}
        />
      )}

      {/* Subtle accent radial backlight behind the subject */}
      <div
        style={{
          position: "absolute",
          left: "50%",
          top: "38%",
          width: 780,
          height: 780,
          marginLeft: -390,
          marginTop: -390,
          borderRadius: 999,
          background: `radial-gradient(circle, ${p.accent}44 0%, transparent 66%)`,
          pointerEvents: "none",
        }}
      />

      {/* Layer 2: Giant animated kinetic background typography BEHIND the cutout */}
      <div
        style={{
          position: "absolute",
          top: 230,
          left: -60,
          right: -60,
          textAlign: "center",
          transform: `translateX(${giantTextX}px)`,
          pointerEvents: "none",
          zIndex: 2,
        }}
      >
        <div
          style={{
            fontFamily: devGiant ? FONT_DEVANAGARI_SANS : FONT_DISPLAY,
            fontSize: devGiant ? 156 : 196,
            fontWeight: 900,
            lineHeight: 0.92,
            letterSpacing: devGiant ? "0em" : "0.02em",
            textTransform: devGiant ? "none" : "uppercase",
            color: p.isLight ? "rgba(15,23,42,0.14)" : "rgba(255,255,255,0.16)",
            whiteSpace: "nowrap",
          }}
        >
          {giantWord}
        </div>
        <div
          style={{
            fontFamily: devGiant ? FONT_DEVANAGARI_SANS : FONT_DISPLAY,
            fontSize: devGiant ? 132 : 168,
            fontWeight: 900,
            lineHeight: 0.95,
            color: "transparent",
            WebkitTextStroke: p.isLight ? `2.5px ${p.accent}88` : `2.5px ${p.accent}99`,
            whiteSpace: "nowrap",
            marginTop: 18,
          }}
        >
          {giantWord}
        </div>
      </div>

      {/* Layer 3: Foreground rembg transparent PNG cutout OR masked editorial focal plane */}
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: 210,
          bottom: 390,
          display: "flex",
          alignItems: hasRealCutout ? "flex-end" : "center",
          justifyContent: "center",
          zIndex: 4,
          transform: `scale(${fgScale}) translateY(${fgY}px)`,
          opacity: Math.min(1, enter * 1.5),
          pointerEvents: "none",
        }}
      >
        {hasRealCutout ? (
          <Img
            src={fgSrc}
            style={{
              maxWidth: "92%",
              maxHeight: "96%",
              objectFit: "contain",
              filter: `drop-shadow(0 28px 54px rgba(0,0,0,0.72)) drop-shadow(0 0 2px ${p.accent}AA)`,
            }}
          />
        ) : bgSrc ? (
          <div
            style={{
              width: 780,
              height: 880,
              borderRadius: 42,
              overflow: "hidden",
              border: `2px solid ${p.glassBorder}`,
              boxShadow: "0 38px 86px rgba(0,0,0,0.68)",
              transform: `rotate(${interpolate(frame, [0, dur], [-2.5, 1.5], CLAMP)}deg)`,
            }}
          >
            <Img
              src={bgSrc}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                objectPosition: "50% 20%",
                filter: p.isNoir ? "grayscale(95%) contrast(1.25)" : "contrast(1.08) saturate(1.10)",
              }}
            />
          </div>
        ) : null}
      </div>

      {/* Layer 4: Foreground headline + glass metric widget (sits cleanly above caption bar) */}
      <div
        style={{
          position: "absolute",
          left: 44,
          right: 60,
          bottom: 404,
          zIndex: 6,
          display: "flex",
          flexDirection: "column",
          gap: 14,
          alignItems: "flex-start",
        }}
      >
        {statValue && (
          <GlassWidgetOverlay
            label={statLabel || "HIGHLIGHT"}
            value={statValue}
            accent={p.accent}
            isLight={p.isLight}
            delayFrames={10}
          />
        )}
        <div
          style={{
            display: "inline-block",
            backgroundColor: p.isLight ? "rgba(255,255,255,0.88)" : "rgba(5,6,8,0.80)",
            backdropFilter: "blur(12px)",
            borderLeft: `8px solid ${p.accent}`,
            padding: "16px 24px",
            borderRadius: "4px 16px 16px 4px",
            maxWidth: "96%",
          }}
        >
          <div
            style={{
              fontFamily: FONT_DEVANAGARI_SANS,
              fontSize: headlineFontSize(headline, 50),
              fontWeight: 900,
              lineHeight: devHead ? 1.18 : 1.08,
              color: p.isLight ? "#0F172A" : "#FFFFFF",
            }}
          >
            {headline}
          </div>
          {sourceCredit && (
            <div style={{ marginTop: 6, fontFamily: FONT_MONO, fontSize: 13, fontWeight: 800, color: p.muted, textTransform: "uppercase" }}>
              REF · {sourceCredit.slice(0, 28)}
            </div>
          )}
        </div>
      </div>
    </AbsoluteFill>
  );
};
