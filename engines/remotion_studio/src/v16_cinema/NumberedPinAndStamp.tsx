import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import type { V16CalloutPin } from "./schema";

const CLAMP = {
  extrapolateLeft: "clamp" as const,
  extrapolateRight: "clamp" as const,
};

export interface ImpactStampProps {
  text: string;
  tone?: "red" | "white" | "yellow";
  top?: number;
  right?: number;
  rotateDeg?: number;
  delayFrames?: number;
}

export const ImpactStamp: React.FC<ImpactStampProps> = ({
  text,
  tone = "red",
  top = 248,
  right = 64,
  rotateDeg = -7,
  delayFrames = 8,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({
    frame: Math.max(0, frame - delayFrames),
    fps,
    config: { damping: 12, stiffness: 220, mass: 0.7 },
  });
  if (frame < delayFrames) return null;

  const palette =
    tone === "white"
      ? { border: "#F5F1E8", bg: "rgba(20,21,24,0.88)", color: "#F5F1E8" }
      : tone === "yellow"
        ? { border: "#F5B82E", bg: "rgba(20,21,24,0.92)", color: "#F5B82E" }
        : { border: "#EF4444", bg: "rgba(185,28,28,0.92)", color: "#FFFDF7" };

  const scale = interpolate(s, [0, 1], [1.6, 1], CLAMP);
  const alpha = interpolate(s, [0, 0.4, 1], [0, 1, 1], CLAMP);

  return (
    <div
      style={{
        position: "absolute",
        top,
        right,
        transform: `rotate(${rotateDeg}deg) scale(${scale})`,
        opacity: alpha,
        padding: "10px 26px",
        borderRadius: 6,
        border: `4px solid ${palette.border}`,
        backgroundColor: palette.bg,
        color: palette.color,
        fontFamily: "'Anton', Impact, 'Nirmala UI', sans-serif",
        fontSize: 32,
        letterSpacing: 3,
        textTransform: "uppercase",
        boxShadow: "0 12px 28px rgba(0,0,0,0.45)",
        pointerEvents: "none",
        zIndex: 40,
      }}
    >
      {text}
    </div>
  );
};

export interface NumberedPinAndStampProps {
  eyebrow?: string;
  headline: string;
  subline?: string;
  stampText?: string;
  stampTone?: "red" | "white" | "yellow";
  pins?: V16CalloutPin[];
}

export const NumberedPinAndStamp: React.FC<NumberedPinAndStampProps> = ({
  eyebrow = "KEY EVIDENCE",
  headline,
  subline,
  stampText,
  stampTone = "red",
  pins = [],
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const headerSpring = spring({
    frame,
    fps,
    config: { damping: 16, stiffness: 160, mass: 0.8 },
  });
  const headerY = interpolate(headerSpring, [0, 1], [28, 0], CLAMP);

  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        background:
          "radial-gradient(circle at 50% 35%, #23252C 0%, #141518 65%, #0C0D10 100%)",
        padding: "210px 64px 360px",
        display: "flex",
        flexDirection: "column",
        justifyContent: "flex-start",
      }}
    >
      {stampText && <ImpactStamp text={stampText} tone={stampTone} top={215} right={60} />}
      <div
        style={{
          transform: `translateY(${headerY}px)`,
          opacity: interpolate(headerSpring, [0, 1], [0, 1], CLAMP),
          maxWidth: 780,
        }}
      >
        <div
          style={{
            display: "inline-block",
            padding: "6px 16px",
            backgroundColor: "#F5B82E",
            color: "#141518",
            fontFamily: "'Consolas', monospace",
            fontSize: 22,
            fontWeight: 800,
            letterSpacing: 2,
            marginBottom: 18,
          }}
        >
          {eyebrow}
        </div>
        <div
          style={{
            fontFamily: "'Anton', 'Nirmala UI', Impact, sans-serif",
            fontSize: 72,
            lineHeight: 1.04,
            color: "#F5F1E8",
            textShadow: "0 8px 24px rgba(0,0,0,0.45)",
          }}
        >
          {headline}
        </div>
        {subline && (
          <div
            style={{
              marginTop: 18,
              fontFamily: "'Nirmala UI', 'Poppins', sans-serif",
              fontSize: 32,
              lineHeight: 1.32,
              color: "#D4CFC4",
              fontWeight: 500,
            }}
          >
            {subline}
          </div>
        )}
      </div>

      {/* Numbered floating callout pills */}
      <div style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
        {pins.map((pin, idx) => {
          const ps = spring({
            frame: Math.max(0, frame - 8 - idx * 7),
            fps,
            config: { damping: 14, stiffness: 190, mass: 0.75 },
          });
          const tone = pin.tone || "red";
          const bg =
            tone === "yellow"
              ? "#F5B82E"
              : tone === "white"
                ? "#F5F1E8"
                : "#DC2626";
          const fg = tone === "red" ? "#FFFDF7" : "#141518";
          const bob = Math.sin(frame * 0.1 + idx * 1.7) * 5;
          return (
            <div
              key={`${pin.number}-${idx}`}
              style={{
                position: "absolute",
                left: `${Math.max(8, Math.min(72, pin.x_pct))}%`,
                top: `${Math.max(30, Math.min(76, pin.y_pct))}%`,
                transform: `translateY(${bob}px) scale(${interpolate(ps, [0, 1], [0.4, 1], CLAMP)})`,
                opacity: interpolate(ps, [0, 0.5, 1], [0, 1, 1], CLAMP),
                display: "flex",
                alignItems: "center",
                gap: 14,
                padding: "12px 24px 12px 12px",
                borderRadius: 999,
                backgroundColor: bg,
                color: fg,
                border: "3px solid rgba(255,255,255,0.28)",
                boxShadow: "0 14px 32px rgba(0,0,0,0.45)",
              }}
            >
              <span
                style={{
                  width: 48,
                  height: 48,
                  borderRadius: "50%",
                  backgroundColor: tone === "red" ? "#FFFDF7" : "#141518",
                  color: tone === "red" ? "#DC2626" : "#F5B82E",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontFamily: "'Anton', Impact, sans-serif",
                  fontSize: 28,
                  fontWeight: 900,
                }}
              >
                {pin.number}
              </span>
              <span
                style={{
                  fontFamily: "'Nirmala UI', 'Poppins', sans-serif",
                  fontSize: 28,
                  fontWeight: 800,
                  letterSpacing: 0.4,
                  whiteSpace: "nowrap",
                }}
              >
                {pin.label}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default NumberedPinAndStamp;
