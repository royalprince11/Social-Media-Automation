import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import {
  AlertTriangle,
  Clock,
  Cpu,
  Database,
  Flame,
  Globe,
  Landmark,
  Lock,
  Radio,
  Rocket,
  ShieldAlert,
  TrendingUp,
  Zap,
} from "lucide-react";
import type { V16Beat } from "./schema";

const CLAMP = {
  extrapolateLeft: "clamp" as const,
  extrapolateRight: "clamp" as const,
};

function renderVectorIcon(name: V16Beat["icon_name"], color: string) {
  const props = { size: 112, strokeWidth: 2.1, color };
  switch (name) {
    case "cpu":
      return <Cpu {...props} />;
    case "globe":
      return <Globe {...props} />;
    case "landmark":
      return <Landmark {...props} />;
    case "shield":
      return <ShieldAlert {...props} />;
    case "flame":
      return <Flame {...props} />;
    case "trend":
      return <TrendingUp {...props} />;
    case "alert":
      return <AlertTriangle {...props} />;
    case "lock":
      return <Lock {...props} />;
    case "rocket":
      return <Rocket {...props} />;
    case "radio":
      return <Radio {...props} />;
    case "database":
      return <Database {...props} />;
    case "clock":
      return <Clock {...props} />;
    case "zap":
    default:
      return <Zap {...props} />;
  }
}

export interface VectorExplainerTileProps {
  beat: V16Beat;
}

export const VectorExplainerTile: React.FC<VectorExplainerTileProps> = ({ beat }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const cardSpring = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 165, mass: 0.78 },
  });
  const iconFloat = Math.sin(frame * 0.14) * 9;
  const barProgress = interpolate(frame, [6, Math.min(48, beat.duration_frames - 8)], [0, 1], CLAMP);
  const points = (beat.tile_points || []).slice(0, 3);

  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        backgroundColor: "#141518",
        backgroundImage:
          "linear-gradient(rgba(245,184,46,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(245,184,46,0.06) 1px, transparent 1px)",
        backgroundSize: "54px 54px",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        padding: "200px 64px 320px",
      }}
    >
      <div
        style={{
          width: "100%",
          maxWidth: 920,
          backgroundColor: "#F5F1E8",
          color: "#141518",
          border: "5px solid #141518",
          borderRadius: 18,
          padding: "56px 48px",
          boxShadow: "16px 16px 0px #F5B82E, 0 28px 60px rgba(0,0,0,0.45)",
          transform: `translateY(${interpolate(cardSpring, [0, 1], [60, 0], CLAMP)}px) scale(${interpolate(cardSpring, [0, 1], [0.92, 1], CLAMP)})`,
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            marginBottom: 34,
          }}
        >
          <span
            style={{
              padding: "8px 18px",
              backgroundColor: "#141518",
              color: "#F5B82E",
              fontFamily: "'Consolas', monospace",
              fontSize: 22,
              fontWeight: 700,
              letterSpacing: 2,
              textTransform: "uppercase",
            }}
          >
            {beat.eyebrow || "EXPLAINER"}
          </span>
          {beat.badge && (
            <span
              style={{
                padding: "6px 14px",
                border: "2.5px solid #DC2626",
                color: "#DC2626",
                fontFamily: "'Consolas', monospace",
                fontSize: 20,
                fontWeight: 800,
                letterSpacing: 1.5,
              }}
            >
              {beat.badge}
            </span>
          )}
        </div>

        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 36,
            marginBottom: 32,
          }}
        >
          <div
            style={{
              width: 190,
              height: 190,
              minWidth: 190,
              borderRadius: 28,
              backgroundColor: "#141518",
              border: "4px solid #F5B82E",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              transform: `translateY(${iconFloat}px)`,
              boxShadow: "0 16px 34px rgba(0,0,0,0.28)",
            }}
          >
            {renderVectorIcon(beat.icon_name, "#F5B82E")}
          </div>
          <div style={{ flex: 1 }}>
            <div
              style={{
                fontFamily: "'Anton', 'Nirmala UI', Impact, sans-serif",
                fontSize: 58,
                lineHeight: 1.06,
                color: "#141518",
              }}
            >
              {beat.headline}
            </div>
            {beat.tile_stat && (
              <div style={{ marginTop: 18, display: "flex", alignItems: "baseline", gap: 16 }}>
                <span
                  style={{
                    fontFamily: "'Anton', Impact, sans-serif",
                    fontSize: 74,
                    color: "#DC2626",
                    lineHeight: 1,
                  }}
                >
                  {beat.tile_stat}
                </span>
                {beat.tile_stat_label && (
                  <span
                    style={{
                      fontFamily: "'Nirmala UI', 'Poppins', sans-serif",
                      fontSize: 26,
                      fontWeight: 700,
                      color: "#3F3D38",
                    }}
                  >
                    {beat.tile_stat_label}
                  </span>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Animated progress rule */}
        <div
          style={{
            width: "100%",
            height: 10,
            backgroundColor: "rgba(20,21,24,0.12)",
            borderRadius: 99,
            overflow: "hidden",
            marginBottom: points.length ? 28 : 0,
          }}
        >
          <div
            style={{
              width: `${Math.round(barProgress * 100)}%`,
              height: "100%",
              backgroundColor: "#DC2626",
            }}
          />
        </div>

        {points.length > 0 && (
          <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            {points.map((pt, i) => {
              const pOpacity = interpolate(frame, [10 + i * 8, 22 + i * 8], [0, 1], CLAMP);
              return (
                <div
                  key={i}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 18,
                    opacity: pOpacity,
                    fontFamily: "'Nirmala UI', 'Poppins', sans-serif",
                    fontSize: 30,
                    fontWeight: 700,
                    color: "#1F2024",
                  }}
                >
                  <span
                    style={{
                      width: 38,
                      height: 38,
                      minWidth: 38,
                      borderRadius: 8,
                      backgroundColor: "#F5B82E",
                      color: "#141518",
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      fontFamily: "'Anton', Impact, sans-serif",
                      fontSize: 24,
                    }}
                  >
                    {i + 1}
                  </span>
                  <span>{pt}</span>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};

export default VectorExplainerTile;
