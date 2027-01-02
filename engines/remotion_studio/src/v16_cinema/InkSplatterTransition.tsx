import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";

const CLAMP = {
  extrapolateLeft: "clamp" as const,
  extrapolateRight: "clamp" as const,
};

export interface InkSplatterTransitionProps {
  /** Total frames at start of beat over which the ink wipe completes */
  durationFrames?: number;
  inkColor?: string;
  accentColor?: string;
  children: React.ReactNode;
}

export const InkSplatterTransition: React.FC<InkSplatterTransitionProps> = ({
  durationFrames = 14,
  inkColor = "#141518",
  accentColor = "#F5B82E",
  children,
}) => {
  const frame = useCurrentFrame();
  const progress = interpolate(frame, [0, durationFrames], [0, 1], CLAMP);

  if (progress >= 1) {
    return <AbsoluteFill>{children}</AbsoluteFill>;
  }

  // Organic stepped polygon clip sweep left -> right with subtle splatter edge
  const lead = interpolate(progress, [0, 1], [-18, 128], CLAMP);
  const edgeOffset = Math.sin(progress * Math.PI) * 9;
  const clipPoly = `polygon(0% 0%, ${lead + edgeOffset}% 0%, ${lead - 5}% 18%, ${lead + 9}% 36%, ${lead - 4}% 55%, ${lead + 8}% 74%, ${lead - 6}% 90%, ${lead + edgeOffset}% 100%, 0% 100%)`;
  const sweepOpacity = interpolate(progress, [0, 0.25, 0.85, 1], [0.92, 0.85, 0.45, 0], CLAMP);

  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ clipPath: clipPoly }}>{children}</AbsoluteFill>
      {sweepOpacity > 0.02 && (
        <svg
          viewBox="0 0 1080 1920"
          style={{
            position: "absolute",
            inset: 0,
            width: "100%",
            height: "100%",
            pointerEvents: "none",
            opacity: sweepOpacity,
          }}
        >
          <path
            d={`M ${(lead / 100) * 1080 - 22} 0
                L ${(lead / 100) * 1080 + 38} 0
                L ${(lead / 100) * 1080 + 6} 440
                L ${(lead / 100) * 1080 + 46} 920
                L ${(lead / 100) * 1080 - 8} 1420
                L ${(lead / 100) * 1080 + 32} 1920
                L ${(lead / 100) * 1080 - 34} 1920 Z`}
            fill={inkColor}
          />
          <line
            x1={(lead / 100) * 1080 + 34}
            y1={0}
            x2={(lead / 100) * 1080 + 28}
            y2={1920}
            stroke={accentColor}
            strokeWidth={6}
            strokeDasharray="48 24 18 24"
          />
          {[280, 680, 1140, 1580].map((cy, idx) => (
            <circle
              key={idx}
              cx={(lead / 100) * 1080 + (idx % 2 === 0 ? 58 : -44)}
              cy={cy}
              r={10 + (idx % 3) * 7}
              fill={idx % 2 === 0 ? accentColor : inkColor}
            />
          ))}
        </svg>
      )}
    </AbsoluteFill>
  );
};

export default InkSplatterTransition;
