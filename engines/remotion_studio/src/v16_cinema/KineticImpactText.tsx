import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import type { V16ImpactWord } from "./schema";

const CLAMP = {
  extrapolateLeft: "clamp" as const,
  extrapolateRight: "clamp" as const,
};

export interface KineticImpactTextProps {
  words?: V16ImpactWord[];
  /** Constant small bottom subtitles MUST remain false by default in v16 */
  showConstantSubtitles?: boolean;
  subtitleText?: string;
}

export const KineticImpactText: React.FC<KineticImpactTextProps> = ({
  words = [],
  showConstantSubtitles = false,
  subtitleText = "",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const activeWord = words.find((w) => frame >= w.start_frame && frame <= w.end_frame);

  return (
    <>
      {activeWord && (() => {
        const localF = Math.max(0, frame - activeWord.start_frame);
        const s = spring({
          frame: localF,
          fps,
          config: { damping: 13, stiffness: 260, mass: 0.6 },
        });
        const scale = interpolate(s, [0, 1], [1.34, 1], CLAMP);
        const fadeOut = interpolate(
          frame,
          [activeWord.end_frame - 6, activeWord.end_frame],
          [1, 0],
          CLAMP,
        );
        const accent = activeWord.accent || "white";
        const color =
          accent === "red"
            ? "#FF4D4D"
            : accent === "yellow"
              ? "#F5B82E"
              : "#FFFFFF";
        const glow =
          accent === "red"
            ? "0 0 36px rgba(239, 68, 68, 0.85), 0 8px 26px rgba(0,0,0,0.8)"
            : accent === "yellow"
              ? "0 0 28px rgba(245, 184, 46, 0.65), 0 8px 26px rgba(0,0,0,0.8)"
              : "0 0 24px rgba(239, 68, 68, 0.45), 0 8px 28px rgba(0,0,0,0.85)";

        return (
          <div
            style={{
              position: "absolute",
              left: 52,
              right: 52,
              bottom: 290,
              display: "flex",
              justifyContent: "center",
              pointerEvents: "none",
              zIndex: 55,
              opacity: fadeOut,
            }}
          >
            <div
              style={{
                transform: `scale(${scale})`,
                fontFamily: "'Anton', 'Nirmala UI', Impact, sans-serif",
                fontSize: 92,
                fontWeight: 900,
                lineHeight: 1.0,
                letterSpacing: 2,
                textAlign: "center",
                textTransform: "uppercase",
                color,
                textShadow: glow,
                WebkitTextStroke: "2px rgba(10,10,12,0.55)",
              }}
            >
              {activeWord.text}
            </div>
          </div>
        );
      })()}

      {showConstantSubtitles && subtitleText && (
        <div
          style={{
            position: "absolute",
            left: 64,
            right: 64,
            bottom: 180,
            textAlign: "center",
            pointerEvents: "none",
            zIndex: 50,
          }}
        >
          <span
            style={{
              display: "inline-block",
              padding: "8px 18px",
              borderRadius: 8,
              backgroundColor: "rgba(15, 16, 20, 0.84)",
              color: "#F5F1E8",
              fontFamily: "'Nirmala UI', 'Poppins', sans-serif",
              fontSize: 30,
              fontWeight: 700,
            }}
          >
            {subtitleText}
          </span>
        </div>
      )}
    </>
  );
};

export default KineticImpactText;
