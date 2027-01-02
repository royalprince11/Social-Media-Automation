import React from "react";
import { interpolate, useCurrentFrame } from "remotion";

const CLAMP = {
  extrapolateLeft: "clamp" as const,
  extrapolateRight: "clamp" as const,
};

export interface HandDrawnCircleProps {
  /** Percentage coordinates (0-100) relative to parent container */
  xPct: number;
  yPct: number;
  rx?: number;
  ry?: number;
  delayFrames?: number;
  drawFrames?: number;
  color?: string;
  strokeWidth?: number;
  /** Optional arrow origin in % coordinates */
  arrowFrom?: [number, number];
}

export const HandDrawnCircle: React.FC<HandDrawnCircleProps> = ({
  xPct,
  yPct,
  rx = 110,
  ry = 68,
  delayFrames = 10,
  drawFrames = 18,
  color = "#EF4444",
  strokeWidth = 7,
  arrowFrom,
}) => {
  const frame = useCurrentFrame();
  const t = interpolate(frame, [delayFrames, delayFrames + drawFrames], [0, 1], CLAMP);
  const arrowT = interpolate(
    frame,
    [delayFrames + Math.floor(drawFrames * 0.4), delayFrames + drawFrames + 10],
    [0, 1],
    CLAMP,
  );
  const pulse = 1 + 0.025 * Math.sin(frame * 0.22);

  if (t <= 0.01) return null;

  const cx = (xPct / 100) * 1080;
  const cy = (yPct / 100) * 1920;

  // Hand-drawn uneven double-loop ellipse path
  const d = [
    `M ${cx - rx * 0.96} ${cy + ry * 0.12}`,
    `C ${cx - rx * 1.04} ${cy - ry * 0.88}, ${cx + rx * 0.42} ${cy - ry * 1.08}, ${cx + rx * 0.98} ${cy - ry * 0.16}`,
    `C ${cx + rx * 1.06} ${cy + ry * 0.78}, ${cx - rx * 0.25} ${cy + ry * 1.08}, ${cx - rx * 0.92} ${cy + ry * 0.24}`,
    `C ${cx - rx * 1.02} ${cy - ry * 0.35}, ${cx - rx * 0.45} ${cy - ry * 0.95}, ${cx + rx * 0.28} ${cy - ry * 0.86}`,
  ].join(" ");
  const perimeter = 980;

  let arrowPath = "";
  let headPoints = "";
  if (arrowFrom) {
    const ax = (arrowFrom[0] / 100) * 1080;
    const ay = (arrowFrom[1] / 100) * 1920;
    const tx = cx + (ax < cx ? -rx * 0.82 : rx * 0.82);
    const ty = cy + (ay < cy ? -ry * 0.65 : ry * 0.65);
    const mx = (ax + tx) / 2 + (ay < ty ? -35 : 35);
    const my = (ay + ty) / 2 - 42;
    arrowPath = `M ${ax} ${ay} Q ${mx} ${my} ${tx} ${ty}`;
    const ang = Math.atan2(ty - my, tx - mx);
    const hl = 24;
    const p1x = tx - hl * Math.cos(ang - 0.55);
    const p1y = ty - hl * Math.sin(ang - 0.55);
    const p2x = tx - hl * Math.cos(ang + 0.55);
    const p2y = ty - hl * Math.sin(ang + 0.55);
    headPoints = `${p1x},${p1y} ${tx},${ty} ${p2x},${p2y}`;
  }

  return (
    <svg
      viewBox="0 0 1080 1920"
      style={{
        position: "absolute",
        inset: 0,
        width: "100%",
        height: "100%",
        pointerEvents: "none",
        transform: `scale(${pulse})`,
        transformOrigin: `${cx}px ${cy}px`,
        filter: `drop-shadow(0 0 12px ${color}88)`,
      }}
    >
      <path
        d={d}
        fill="none"
        stroke={color}
        strokeWidth={strokeWidth}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeDasharray={perimeter}
        strokeDashoffset={perimeter * (1 - t)}
      />
      {arrowPath && arrowT > 0.02 && (
        <>
          <path
            d={arrowPath}
            fill="none"
            stroke={color}
            strokeWidth={Math.max(5, strokeWidth - 1)}
            strokeLinecap="round"
            strokeDasharray={500}
            strokeDashoffset={500 * (1 - arrowT)}
          />
          {arrowT > 0.85 && (
            <polyline
              points={headPoints}
              fill="none"
              stroke={color}
              strokeWidth={Math.max(5, strokeWidth - 1)}
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}
        </>
      )}
    </svg>
  );
};

export default HandDrawnCircle;
