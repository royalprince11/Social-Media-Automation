import React, { useMemo } from "react";
import { geoMercator, geoPath } from "d3-geo";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import indiaOutlineJson from "../data/india_official_outline.json";
import type { V16Beat } from "./schema";
import { ImpactStamp } from "./NumberedPinAndStamp";

const CLAMP = {
  extrapolateLeft: "clamp" as const,
  extrapolateRight: "clamp" as const,
};

const MAP_W = 900;
const MAP_H = 1040;

export interface ExtrudedStateMap3DProps {
  beat: V16Beat;
}

export const ExtrudedStateMap3D: React.FC<ExtrudedStateMap3DProps> = ({ beat }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const isVibrant = (beat.map_mode || "vibrant") === "vibrant";
  const dur = Math.max(45, beat.duration_frames || 150);

  const { dPath, projection } = useMemo(() => {
    const fc = {
      type: "FeatureCollection" as const,
      features: [
        {
          type: "Feature" as const,
          properties: { name: "India" },
          geometry: {
            type: "Polygon" as const,
            coordinates: (indiaOutlineJson as { rings: number[][][] }).rings,
          },
        },
      ],
    };
    const proj = geoMercator().fitExtent(
      [
        [52, 42],
        [MAP_W - 52, MAP_H - 42],
      ],
      fc as any,
    );
    const gen = geoPath(proj);
    return {
      dPath: gen(fc as any) || "",
      projection: proj,
    };
  }, []);

  const enter = spring({
    frame,
    fps,
    config: { damping: 16, stiffness: 120, mass: 0.9 },
  });
  const tiltX = interpolate(frame, [0, dur], [30, 22], CLAMP);
  const rotZ = interpolate(frame, [0, dur], [-4, 2.5], CLAMP);
  const zoom = interpolate(frame, [0, dur], [0.96, 1.07], CLAMP);

  const pins = beat.map_pins || [];

  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        background: isVibrant
          ? "radial-gradient(circle at 50% 42%, #2B2418 0%, #141518 60%, #0A0B0E 100%)"
          : "radial-gradient(circle at 50% 42%, #27272A 0%, #121215 62%, #09090B 100%)",
        overflow: "hidden",
      }}
    >
      {/* Ambient grid floor */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage: isVibrant
            ? "linear-gradient(rgba(245,184,46,0.08) 1px, transparent 1px), linear-gradient(90deg, rgba(245,184,46,0.08) 1px, transparent 1px)"
            : "linear-gradient(rgba(255,255,255,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.06) 1px, transparent 1px)",
          backgroundSize: "64px 64px",
        }}
      />

      {beat.stamp_text && (
        <ImpactStamp text={beat.stamp_text} tone={beat.stamp_tone || "red"} top={220} right={56} />
      )}

      {/* Header */}
      <div style={{ position: "absolute", top: 205, left: 60, right: 60, zIndex: 25 }}>
        <div
          style={{
            display: "inline-block",
            padding: "6px 16px",
            backgroundColor: isVibrant ? "#F5B82E" : "#F5F1E8",
            color: "#141518",
            fontFamily: "'Consolas', monospace",
            fontSize: 22,
            fontWeight: 800,
            letterSpacing: 2,
            marginBottom: 12,
          }}
        >
          {beat.eyebrow || "STRATEGIC MAP"}
        </div>
        <div
          style={{
            fontFamily: "'Anton', 'Nirmala UI', Impact, sans-serif",
            fontSize: 64,
            lineHeight: 1.04,
            color: "#F5F1E8",
            textShadow: "0 8px 24px rgba(0,0,0,0.5)",
          }}
        >
          {beat.headline}
        </div>
      </div>

      {/* Extruded 3D stacked Survey-of-India SVG map */}
      <div
        style={{
          position: "absolute",
          left: (1080 - MAP_W) / 2,
          top: 430,
          width: MAP_W,
          height: MAP_H,
          perspective: "1400px",
          opacity: interpolate(enter, [0, 1], [0.2, 1], CLAMP),
        }}
      >
        <div
          style={{
            position: "relative",
            width: MAP_W,
            height: MAP_H,
            transformStyle: "preserve-3d",
            transform: `scale(${zoom}) rotateX(${tiltX}deg) rotateZ(${rotZ}deg)`,
            transformOrigin: "50% 52%",
          }}
        >
          {/* Extrusion layers (bottom -> top) */}
          {[7, 6, 5, 4, 3, 2, 1].map((layer) => (
            <svg
              key={layer}
              viewBox={`0 0 ${MAP_W} ${MAP_H}`}
              style={{
                position: "absolute",
                inset: 0,
                width: MAP_W,
                height: MAP_H,
                transform: `translateY(${layer * 4.5}px)`,
                opacity: 0.96,
              }}
            >
              <path
                d={dPath}
                fill={
                  isVibrant
                    ? layer > 4
                      ? "#4A2E07"
                      : "#784B0A"
                    : layer > 4
                      ? "#18181B"
                      : "#2E2E34"
                }
                stroke={layer === 7 ? "rgba(0,0,0,0.6)" : "none"}
                strokeWidth={layer === 7 ? 3 : 0}
              />
            </svg>
          ))}

          {/* Top glowing face */}
          <svg
            viewBox={`0 0 ${MAP_W} ${MAP_H}`}
            style={{
              position: "absolute",
              inset: 0,
              width: MAP_W,
              height: MAP_H,
              filter: isVibrant
                ? "drop-shadow(0 0 22px rgba(245,184,46,0.52))"
                : "drop-shadow(0 0 18px rgba(255,255,255,0.28))",
            }}
          >
            <defs>
              <linearGradient id={`v16MapGrad-${beat.id}`} x1="0%" y1="0%" x2="100%" y2="100%">
                {isVibrant ? (
                  <>
                    <stop offset="0%" stopColor="#FDE047" />
                    <stop offset="50%" stopColor="#F59E0B" />
                    <stop offset="100%" stopColor="#B45309" />
                  </>
                ) : (
                  <>
                    <stop offset="0%" stopColor="#71717A" />
                    <stop offset="100%" stopColor="#27272A" />
                  </>
                )}
              </linearGradient>
            </defs>
            <path
              d={dPath}
              fill={`url(#v16MapGrad-${beat.id})`}
              stroke={isVibrant ? "#FFF8DC" : "#E4E4E7"}
              strokeWidth={3.5}
              strokeLinejoin="round"
            />
          </svg>

          {/* Pulsing pin callouts projected onto map */}
          {pins.map((pin, idx) => {
            const pt = projection(pin.coords);
            if (!pt) return null;
            const ps = spring({
              frame: Math.max(0, frame - 8 - idx * 8),
              fps,
              config: { damping: 14, stiffness: 200, mass: 0.7 },
            });
            const ringScale = 1 + 0.45 * ((frame * 0.04 + idx * 0.33) % 1);
            const ringAlpha = 1 - ((frame * 0.04 + idx * 0.33) % 1);
            return (
              <div
                key={`${pin.label}-${idx}`}
                style={{
                  position: "absolute",
                  left: pt[0],
                  top: pt[1],
                  transform: `translate(-50%, -50%) scale(${interpolate(ps, [0, 1], [0.2, 1], CLAMP)})`,
                  zIndex: 15,
                }}
              >
                <div
                  style={{
                    position: "absolute",
                    left: -20,
                    top: -20,
                    width: 40,
                    height: 40,
                    borderRadius: "50%",
                    border: "3px solid #EF4444",
                    transform: `scale(${ringScale})`,
                    opacity: ringAlpha,
                  }}
                />
                <div
                  style={{
                    width: 24,
                    height: 24,
                    marginLeft: -12,
                    marginTop: -12,
                    borderRadius: "50%",
                    backgroundColor: pin.highlight ? "#DC2626" : "#141518",
                    border: "4px solid #FFFDF7",
                    boxShadow: "0 0 18px rgba(220,38,38,0.85)",
                  }}
                />
                <div
                  style={{
                    position: "absolute",
                    left: 18,
                    top: -24,
                    padding: "6px 14px",
                    borderRadius: 6,
                    backgroundColor: "#141518",
                    border: "2.5px solid #F5B82E",
                    color: "#F5F1E8",
                    fontFamily: "'Anton', Impact, sans-serif",
                    fontSize: 26,
                    letterSpacing: 1,
                    whiteSpace: "nowrap",
                    boxShadow: "0 8px 20px rgba(0,0,0,0.45)",
                  }}
                >
                  {pin.number ? `${pin.number} · ` : ""}
                  {pin.label}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {beat.subline && (
        <div
          style={{
            position: "absolute",
            left: 64,
            right: 64,
            bottom: 330,
            textAlign: "center",
            fontFamily: "'Nirmala UI', 'Poppins', sans-serif",
            fontSize: 30,
            fontWeight: 700,
            color: "#EAE4D6",
            textShadow: "0 4px 18px rgba(0,0,0,0.65)",
          }}
        >
          {beat.subline}
        </div>
      )}
    </div>
  );
};

export default ExtrudedStateMap3D;
