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

export const MagnifyingRevealStage: React.FC<EffectStageProps> = ({
  headline,
  eyebrow = "CLOSE-UP",
  subline = "",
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

  const lensR = 195;
  const lensD = lensR * 2;
  const startX = beatIdx % 2 === 0 ? 310 : 770;
  const endX = beatIdx % 2 === 0 ? 740 : 340;
  const lensX = interpolate(frame, [6, dur - 6], [startX, endX], {
    ...CLAMP,
    easing: Easing.bezier(0.32, 0.04, 0.28, 1),
  });
  const lensY = interpolate(frame, [6, dur * 0.5, dur - 6], [700, 610, 760], CLAMP);
  const lensPop = spring({ frame: Math.max(0, frame - 4), fps, config: { damping: 14, stiffness: 185 } });
  const zoom = 1.9;
  const devHead = isDevanagariText(headline);

  return (
    <AbsoluteFill style={{ backgroundColor: p.desk, overflow: "hidden" }}>
      {/* Softened full-frame document / photo background */}
      {src && (
        <Img
          src={src}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            objectPosition: "50% 34%",
            filter: p.isLight
              ? "grayscale(55%) contrast(1.06) brightness(0.92) blur(2.5px)"
              : "grayscale(65%) contrast(1.16) brightness(0.46) blur(2px)",
          }}
        />
      )}

      {/* Subtle framing vignette */}
      <AbsoluteFill
        style={{
          background: p.isLight
            ? "linear-gradient(180deg, rgba(243,237,224,0.72) 0%, rgba(243,237,224,0.12) 28%, rgba(243,237,224,0.22) 60%, rgba(243,237,224,0.94) 84%, rgba(243,237,224,0.98) 100%)"
            : "linear-gradient(180deg, rgba(11,11,13,0.76) 0%, rgba(11,11,13,0.10) 30%, rgba(11,11,13,0.18) 60%, rgba(11,11,13,0.94) 82%, rgba(11,11,13,0.98) 100%)",
          pointerEvents: "none",
        }}
      />

      {/* Circular animated zoom lens showing crisp magnified detail */}
      {src && (
        <div
          style={{
            position: "absolute",
            left: lensX - lensR,
            top: lensY - lensR,
            width: lensD,
            height: lensD,
            borderRadius: 999,
            overflow: "hidden",
            border: `7px solid ${p.accent}`,
            boxShadow: `0 28px 72px rgba(0,0,0,0.62), inset 0 0 0 3px rgba(255,255,255,0.45)`,
            transform: `scale(${0.65 + lensPop * 0.35})`,
            opacity: Math.min(1, lensPop * 1.4),
            backgroundColor: p.bg,
          }}
        >
          <Img
            src={src}
            style={{
              position: "absolute",
              width: 1080 * zoom,
              height: 1920 * zoom,
              maxWidth: "none",
              maxHeight: "none",
              objectFit: "cover",
              objectPosition: "50% 34%",
              left: lensR - lensX * zoom,
              top: lensR - lensY * zoom,
              filter: "contrast(1.14) saturate(1.10)",
            }}
          />
          {/* Specular glass arc + crosshair ticks */}
          <div
            style={{
              position: "absolute",
              inset: 0,
              background: "radial-gradient(circle at 30% 24%, rgba(255,255,255,0.34) 0%, rgba(255,255,255,0.02) 48%, rgba(0,0,0,0.22) 100%)",
              pointerEvents: "none",
            }}
          />
          <div style={{ position: "absolute", left: "50%", top: 14, bottom: 14, width: 1.5, backgroundColor: `${p.accent}66` }} />
          <div style={{ position: "absolute", top: "50%", left: 14, right: 14, height: 1.5, backgroundColor: `${p.accent}66` }} />
        </div>
      )}

      {/* Top tag */}
      <div style={{ position: "absolute", top: 190, left: 44 }}>
        <GlassWidgetOverlay label={eyebrow} accent={p.accent} isLight={p.isLight} compact delayFrames={2} />
      </div>

      {/* Bottom headline band above captions */}
      <div
        style={{
          position: "absolute",
          left: 48,
          right: 64,
          bottom: 416,
        }}
      >
        <div
          style={{
            fontFamily: style === "newspaper_cream" || style === "newspaper_noir" ? FONT_SERIF : FONT_DEVANAGARI_SANS,
            fontSize: headlineFontSize(headline, 54),
            fontWeight: 900,
            lineHeight: devHead ? 1.16 : 1.06,
            color: p.isLight ? "#111827" : "#FFFFFF",
          }}
        >
          {headline}
        </div>
        {subline && subline.trim().toLowerCase() !== headline.trim().toLowerCase() && (
          <div style={{ marginTop: 10, fontFamily: FONT_DEVANAGARI_SANS, fontSize: 22, fontWeight: 600, color: p.muted }}>
            {subline.slice(0, 92)}
          </div>
        )}
        {sourceCredit && (
          <div style={{ marginTop: 10, fontFamily: FONT_MONO, fontSize: 13.5, fontWeight: 800, color: p.accent, letterSpacing: "0.09em", textTransform: "uppercase" }}>
            ZOOM · REF: {sourceCredit.slice(0, 28)}
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
