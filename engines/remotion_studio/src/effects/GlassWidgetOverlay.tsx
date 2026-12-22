import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { CLAMP, FONT_DEVANAGARI_SANS, FONT_MONO, isDevanagariText } from "./types";

export interface GlassWidgetOverlayProps {
  label?: string;
  value?: string;
  subtext?: string;
  accent?: string;
  isLight?: boolean;
  delayFrames?: number;
  align?: "left" | "right" | "center";
  compact?: boolean;
  style?: React.CSSProperties;
}

export const GlassWidgetOverlay: React.FC<GlassWidgetOverlayProps> = ({
  label = "",
  value = "",
  subtext = "",
  accent = "#38BDF8",
  isLight = false,
  delayFrames = 8,
  align = "left",
  compact = false,
  style,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({
    frame: Math.max(0, frame - delayFrames),
    fps,
    config: { damping: 14, stiffness: 210, mass: 0.7 },
  });
  const shimmerX = interpolate(frame, [delayFrames, delayFrames + 48], [-120, 220], CLAMP);

  if (!label && !value && !subtext) return null;
  const textAlign = align === "right" ? "right" : align === "center" ? "center" : "left";
  const hasDev = isDevanagariText(`${label} ${value} ${subtext}`);

  return (
    <div
      style={{
        position: "relative",
        display: "inline-flex",
        flexDirection: "column",
        alignItems: align === "right" ? "flex-end" : align === "center" ? "center" : "flex-start",
        textAlign,
        gap: compact ? 3 : 6,
        padding: compact ? "10px 18px" : "16px 24px",
        borderRadius: compact ? 999 : 22,
        backgroundColor: isLight ? "rgba(255, 255, 255, 0.78)" : "rgba(12, 13, 18, 0.64)",
        backdropFilter: "blur(18px) saturate(150%)",
        WebkitBackdropFilter: "blur(18px) saturate(150%)",
        border: isLight ? "1.5px solid rgba(15, 23, 42, 0.14)" : "1.5px solid rgba(255, 255, 255, 0.22)",
        boxShadow: isLight
          ? "0 16px 40px rgba(15, 23, 42, 0.14), inset 0 1px 0 rgba(255,255,255,0.85)"
          : "0 20px 52px rgba(0, 0, 0, 0.52), inset 0 1px 0 rgba(255,255,255,0.28)",
        overflow: "hidden",
        opacity: Math.min(1, pop * 1.5),
        transform: `translateY(${(1 - pop) * 20}px) scale(${0.92 + pop * 0.08})`,
        maxWidth: "90%",
        ...style,
      }}
    >
      {/* Specular top glint */}
      <div
        style={{
          position: "absolute",
          top: 0,
          bottom: 0,
          left: `${shimmerX}%`,
          width: "34%",
          background: "linear-gradient(105deg, transparent, rgba(255,255,255,0.22), transparent)",
          pointerEvents: "none",
        }}
      />
      {label && (
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 8,
            fontFamily: hasDev ? FONT_DEVANAGARI_SANS : FONT_MONO,
            fontSize: compact ? 15 : 14,
            fontWeight: 800,
            letterSpacing: isDevanagariText(label) ? "0em" : "0.14em",
            textTransform: isDevanagariText(label) ? "none" : "uppercase",
            color: accent,
          }}
        >
          <span
            style={{
              width: 8,
              height: 8,
              borderRadius: 999,
              backgroundColor: accent,
              boxShadow: `0 0 10px ${accent}`,
            }}
          />
          {label}
        </div>
      )}
      {value && (
        <div
          style={{
            fontFamily: FONT_DEVANAGARI_SANS,
            fontSize: compact ? 24 : value.length > 12 ? 32 : 44,
            fontWeight: 900,
            lineHeight: 1.06,
            color: isLight ? "#0F172A" : "#FFFFFF",
            letterSpacing: isDevanagariText(value) ? "0em" : "-0.02em",
          }}
        >
          {value}
        </div>
      )}
      {subtext && (
        <div
          style={{
            fontFamily: FONT_DEVANAGARI_SANS,
            fontSize: compact ? 15 : 18,
            fontWeight: 600,
            lineHeight: 1.28,
            color: isLight ? "#334155" : "rgba(241, 245, 249, 0.85)",
          }}
        >
          {subtext}
        </div>
      )}
    </div>
  );
};
