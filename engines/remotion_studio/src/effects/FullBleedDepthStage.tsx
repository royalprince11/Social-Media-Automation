import React from "react";
import { AbsoluteFill, Easing, Img, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { GlassWidgetOverlay } from "./GlassWidgetOverlay";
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

export const FullBleedDepthStage: React.FC<EffectStageProps> = ({
  headline,
  eyebrow = "",
  subline = "",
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

  const dir = beatIdx % 2 === 0 ? 1 : -1;
  const camScale = interpolate(frame, [0, dur], [1.06, 1.18], {
    ...CLAMP,
    easing: Easing.bezier(0.25, 0.1, 0.25, 1),
  });
  const rotY = interpolate(frame, [0, dur], [-3.2 * dir, 3.2 * dir], CLAMP);
  const rotX = interpolate(frame, [0, dur], [2.4, -1.6], CLAMP);
  const panX = interpolate(frame, [0, dur], [-22 * dir, 22 * dir], CLAMP);
  const headEnter = spring({ frame: Math.max(0, frame - 4), fps, config: { damping: 16, stiffness: 170 } });
  const barW = interpolate(frame, [4, Math.min(28, dur * 0.4)], [0, 140], CLAMP);
  const devHead = isDevanagariText(headline);

  return (
    <AbsoluteFill style={{ backgroundColor: p.bg, overflow: "hidden" }}>
      {/* Subtle blurred color halo layer */}
      {src && (
        <Img
          src={src}
          style={{
            position: "absolute",
            inset: -40,
            width: "calc(100% + 80px)",
            height: "calc(100% + 80px)",
            objectFit: "cover",
            filter: "blur(38px) saturate(1.25) brightness(0.42)",
            opacity: 0.72,
          }}
        />
      )}

      {/* 3D Perspective Edge-to-Edge Hero Plane */}
      <AbsoluteFill
        style={{
          perspective: 1200,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        <div
          style={{
            width: "100%",
            height: "100%",
            transform: `rotateX(${rotX}deg) rotateY(${rotY}deg) scale(${camScale}) translateX(${panX}px)`,
            transformStyle: "preserve-3d",
            position: "relative",
          }}
        >
          {src && (
            <Img
              src={src}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                objectPosition: "50% 24%",
                filter: p.isNoir
                  ? "grayscale(92%) contrast(1.28) brightness(0.76)"
                  : "contrast(1.08) saturate(1.12) brightness(0.84)",
              }}
            />
          )}
        </div>
      </AbsoluteFill>

      {/* Editorial cinematic scrims preserving top header & bottom caption readability */}
      <AbsoluteFill
        style={{
          background: p.isNoir
            ? "linear-gradient(180deg, rgba(11,11,13,0.72) 0%, rgba(11,11,13,0.08) 28%, rgba(11,11,13,0.22) 52%, rgba(11,11,13,0.94) 80%, rgba(11,11,13,0.98) 100%)"
            : "linear-gradient(180deg, rgba(5,6,8,0.68) 0%, rgba(5,6,8,0.06) 28%, rgba(5,6,8,0.18) 54%, rgba(5,6,8,0.90) 79%, rgba(5,6,8,0.97) 100%)",
          pointerEvents: "none",
        }}
      />

      {/* Top floating glass badge (sits cleanly below header) */}
      {(eyebrow || statValue) && (
        <div
          style={{
            position: "absolute",
            top: 186,
            left: 44,
            right: 44,
            display: "flex",
            justifyContent: "space-between",
            alignItems: "flex-start",
            gap: 16,
          }}
        >
          {eyebrow && (
            <GlassWidgetOverlay
              label={eyebrow}
              accent={p.accent}
              isLight={false}
              compact
              delayFrames={3}
            />
          )}
          {statValue && (
            <GlassWidgetOverlay
              label={statLabel || "KEY FIGURE"}
              value={statValue}
              accent={p.secondary || p.accent}
              isLight={false}
              align="right"
              delayFrames={12}
            />
          )}
        </div>
      )}

      {/* Lower-third editorial headline sitting strictly above caption safe zone */}
      <div
        style={{
          position: "absolute",
          left: 48,
          right: 64,
          bottom: 416,
          opacity: Math.min(1, headEnter * 1.5),
          transform: `translateY(${(1 - headEnter) * 32}px)`,
        }}
      >
        <div
          style={{
            width: barW,
            height: 7,
            backgroundColor: p.accent,
            borderRadius: 4,
            marginBottom: 16,
            boxShadow: `0 0 18px ${p.accent}80`,
          }}
        />
        <div
          style={{
            fontFamily: style === "newspaper_cream" || style === "newspaper_noir" ? FONT_SERIF : FONT_DEVANAGARI_SANS,
            fontSize: headlineFontSize(headline, 62),
            fontWeight: 900,
            lineHeight: devHead ? 1.16 : 1.04,
            letterSpacing: devHead ? "0em" : "-0.025em",
            color: "#FFFFFF",
            textShadow: "0 8px 28px rgba(0,0,0,0.78)",
          }}
        >
          {headline}
        </div>
        {subline && subline.trim().toLowerCase() !== headline.trim().toLowerCase() && (
          <div
            style={{
              marginTop: 12,
              fontFamily: FONT_DEVANAGARI_SANS,
              fontSize: 24,
              fontWeight: 600,
              lineHeight: 1.32,
              color: "rgba(241,245,249,0.88)",
              textShadow: "0 4px 16px rgba(0,0,0,0.8)",
            }}
          >
            {subline.slice(0, 96)}
          </div>
        )}
        {sourceCredit && (
          <div
            style={{
              marginTop: 14,
              fontFamily: FONT_MONO,
              fontSize: 13.5,
              fontWeight: 800,
              letterSpacing: "0.10em",
              color: "rgba(226,232,240,0.72)",
              textTransform: "uppercase",
            }}
          >
            SRC · {sourceCredit.slice(0, 32)}
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
