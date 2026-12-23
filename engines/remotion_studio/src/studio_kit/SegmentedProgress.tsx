import React from "react";
import { useCurrentFrame } from "remotion";
import { FONT_MONO } from "./tokens";
import type { StudioPalette } from "./types";

/** Band 1 (y: 0..160px): Editorial press chrome with top multi-segment beat progress bar. */
export const SegmentedProgress: React.FC<{
  totalFrames: number;
  activeIdx: number;
  totalBeats: number;
  kicker?: string;
  isLight: boolean;
  palette?: Pick<StudioPalette, "primary" | "primaryBright" | "accentBright">;
}> = ({
  totalFrames,
  activeIdx,
  totalBeats,
  kicker = "INDIA BRIEFING · 2026",
  isLight,
  palette,
}) => {
  const frame = useCurrentFrame();
  const pct = Math.min(100, Math.max(0, (frame / Math.max(1, totalFrames)) * 100));
  const ink = isLight ? "#1A1714" : "#FAF5E8";
  const line = isLight ? "#1A1714" : "rgba(250,245,232,0.34)";
  const dotOff = isLight ? "rgba(26,23,20,0.22)" : "rgba(250,245,232,0.24)";
  const primary = palette?.primary || "#065F46";
  const bright = palette?.primaryBright || "#10B981";
  const accent = palette?.accentBright || "#FCD34D";

  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        right: 0,
        height: 160,
        padding: "0 44px",
        display: "flex",
        flexDirection: "column",
        justifyContent: "flex-end",
        paddingBottom: 18,
        zIndex: 50,
        pointerEvents: "none",
      }}
    >
      {/* Continuous top ribbon */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 9,
          backgroundColor: isLight ? "rgba(26,23,20,0.12)" : "rgba(255,255,255,0.12)",
        }}
      >
        <div
          style={{
            height: "100%",
            width: `${pct}%`,
            background: `linear-gradient(90deg, ${bright}, ${accent})`,
          }}
        />
      </div>

      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          borderBottom: `2px solid ${line}`,
          paddingBottom: 12,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 12, minWidth: 0 }}>
          <span
            style={{
              width: 12,
              height: 12,
              borderRadius: 99,
              flexShrink: 0,
              backgroundColor: isLight ? primary : bright,
            }}
          />
          <span
            style={{
              fontFamily: FONT_MONO,
              fontSize: 18,
              fontWeight: 900,
              letterSpacing: "0.14em",
              color: ink,
              whiteSpace: "nowrap",
              overflow: "hidden",
              textOverflow: "ellipsis",
            }}
          >
            {kicker.toUpperCase()}
          </span>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 8, flexShrink: 0 }}>
          {Array.from({ length: Math.max(1, totalBeats) }).map((_, i) => (
            <span
              key={i}
              style={{
                width: i === activeIdx ? 28 : 9,
                height: 9,
                borderRadius: 99,
                backgroundColor:
                  i === activeIdx ? (isLight ? primary : accent) : i < activeIdx ? bright : dotOff,
              }}
            />
          ))}
        </div>
      </div>
    </div>
  );
};
