import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { MapPin, Plane, Ship, TrainFront, Truck } from "lucide-react";
import type { V16Beat } from "./schema";
import { ImpactStamp } from "./NumberedPinAndStamp";

const CLAMP = {
  extrapolateLeft: "clamp" as const,
  extrapolateRight: "clamp" as const,
};

function renderVehicle(kind: V16Beat["route_icon"]) {
  const props = { size: 40, color: "#141518", strokeWidth: 2.5 };
  switch (kind) {
    case "plane":
      return <Plane {...props} />;
    case "ship":
      return <Ship {...props} />;
    case "truck":
      return <Truck {...props} />;
    case "pin":
      return <MapPin {...props} />;
    case "train":
    default:
      return <TrainFront {...props} />;
  }
}

export interface RouteTrackerProps {
  beat: V16Beat;
}

export const RouteTracker: React.FC<RouteTrackerProps> = ({ beat }) => {
  const frame = useCurrentFrame();
  const dur = Math.max(30, beat.duration_frames || 120);
  const prog = interpolate(frame, [8, dur - 20], [0, 1], CLAMP);

  // Quadratic curve coordinates inside 1080x1920 viewBox
  const sx = 180;
  const sy = 1230;
  const cx = 540;
  const cy = 670;
  const ex = 900;
  const ey = 960;

  // Point along quadratic Bezier at t=prog
  const omt = 1 - prog;
  const px = omt * omt * sx + 2 * omt * prog * cx + prog * prog * ex;
  const py = omt * omt * sy + 2 * omt * prog * cy + prog * prog * ey;
  const routeColor = beat.route_color || "#F5B82E";
  const pathLen = 1040;
  const d = `M ${sx} ${sy} Q ${cx} ${cy} ${ex} ${ey}`;

  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        background:
          "radial-gradient(circle at 50% 48%, #1F2430 0%, #141518 65%, #0B0C0F 100%)",
        overflow: "hidden",
      }}
    >
      {beat.stamp_text && (
        <ImpactStamp text={beat.stamp_text} tone={beat.stamp_tone || "red"} top={220} right={58} />
      )}

      {/* Subtle radar grid */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage:
            "linear-gradient(rgba(255,255,255,0.045) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.045) 1px, transparent 1px)",
          backgroundSize: "72px 72px",
        }}
      />

      {/* Headline header */}
      <div style={{ position: "absolute", top: 215, left: 60, right: 260 }}>
        <div
          style={{
            display: "inline-block",
            backgroundColor: "#DC2626",
            color: "#FFFDF7",
            padding: "6px 14px",
            fontFamily: "'Consolas', monospace",
            fontSize: 22,
            fontWeight: 800,
            letterSpacing: 2,
            marginBottom: 14,
          }}
        >
          {beat.eyebrow || "LIVE ROUTE"}
        </div>
        <div
          style={{
            fontFamily: "'Anton', 'Nirmala UI', Impact, sans-serif",
            fontSize: 64,
            lineHeight: 1.05,
            color: "#F5F1E8",
          }}
        >
          {beat.headline}
        </div>
      </div>

      {/* Glowing SVG route */}
      <svg
        viewBox="0 0 1080 1920"
        style={{ position: "absolute", inset: 0, width: "100%", height: "100%" }}
      >
        <path
          d={d}
          fill="none"
          stroke="rgba(245,241,232,0.18)"
          strokeWidth={10}
          strokeDasharray="18 16"
        />
        <path
          d={d}
          fill="none"
          stroke={routeColor}
          strokeWidth={12}
          strokeLinecap="round"
          strokeDasharray={pathLen}
          strokeDashoffset={pathLen * (1 - prog)}
          style={{ filter: `drop-shadow(0 0 18px ${routeColor})` }}
        />
        <circle cx={sx} cy={sy} r={22} fill="#141518" stroke="#F5F1E8" strokeWidth={7} />
        <circle cx={ex} cy={ey} r={22} fill="#DC2626" stroke="#F5F1E8" strokeWidth={7} />
      </svg>

      {/* Moving vehicle pill */}
      <div
        style={{
          position: "absolute",
          left: px - 38,
          top: py - 38,
          width: 76,
          height: 76,
          borderRadius: "50%",
          backgroundColor: routeColor,
          border: "4px solid #FFFDF7",
          boxShadow: `0 0 32px ${routeColor}CC, 0 10px 24px rgba(0,0,0,0.5)`,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        {renderVehicle(beat.route_icon)}
      </div>

      {/* Origin card */}
      <div
        style={{
          position: "absolute",
          left: sx - 110,
          top: sy + 42,
          backgroundColor: "#F5F1E8",
          color: "#141518",
          padding: "12px 22px",
          borderRadius: 10,
          border: "3px solid #141518",
          boxShadow: "6px 6px 0 #F5B82E",
        }}
      >
        <div style={{ fontFamily: "'Anton', Impact, sans-serif", fontSize: 32, letterSpacing: 1 }}>
          {beat.from_label || "ORIGIN"}
        </div>
        {beat.from_sub && (
          <div style={{ fontFamily: "'Consolas', monospace", fontSize: 22, fontWeight: 700, color: "#4A473F" }}>
            {beat.from_sub}
          </div>
        )}
      </div>

      {/* Destination card */}
      <div
        style={{
          position: "absolute",
          left: ex - 180,
          top: ey + 42,
          backgroundColor: "#DC2626",
          color: "#FFFDF7",
          padding: "12px 22px",
          borderRadius: 10,
          border: "3px solid #FFFDF7",
          boxShadow: "6px 6px 0 #141518",
        }}
      >
        <div style={{ fontFamily: "'Anton', Impact, sans-serif", fontSize: 32, letterSpacing: 1 }}>
          {beat.to_label || "TARGET"}
        </div>
        {beat.to_sub && (
          <div style={{ fontFamily: "'Consolas', monospace", fontSize: 22, fontWeight: 700, color: "#FEE2E2" }}>
            {beat.to_sub}
          </div>
        )}
      </div>

      {/* Distance ticker chip */}
      {beat.distance_label && (
        <div
          style={{
            position: "absolute",
            left: "50%",
            bottom: 350,
            transform: "translateX(-50%)",
            padding: "14px 36px",
            borderRadius: 999,
            backgroundColor: "rgba(20,21,24,0.92)",
            border: `3px solid ${routeColor}`,
            color: routeColor,
            fontFamily: "'Anton', Impact, sans-serif",
            fontSize: 44,
            letterSpacing: 3,
            boxShadow: "0 14px 34px rgba(0,0,0,0.45)",
          }}
        >
          {beat.distance_label}
        </div>
      )}
    </div>
  );
};

export default RouteTracker;
