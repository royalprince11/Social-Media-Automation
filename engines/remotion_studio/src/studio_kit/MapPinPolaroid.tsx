import React, { useMemo } from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { TapeStripLabel, TornPhotoPrint } from "../components/EditorialDeskKit";
import { useOrganicDrift } from "../components/EditorialTextures";
import indiaOutlineJson from "../data/india_official_outline.json";
import { HeroPoster } from "./HeroPoster";
import { CLAMP, FONT_DISPLAY, FONT_MONO, FONT_SANS, STAGE_BOX } from "./tokens";
import { resolveMediaSrc, type StudioBeatSpec, type StudioPalette } from "./types";

const StageBox: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div style={{ position: "absolute", top: STAGE_BOX.top, bottom: STAGE_BOX.bottom, left: STAGE_BOX.left, right: STAGE_BOX.right, overflow: "hidden" }}>
    {children}
  </div>
);

const RINGS: number[][][] = (indiaOutlineJson as any)?.rings || [];
const COS_LAT = Math.cos((22.5 * Math.PI) / 180);

function projectIndia([lon, lat]: [number, number]): [number, number] {
  const xSpan = (98.4 - 67.2) * COS_LAT;
  const ySpan = 37.8 - 6.2;
  const scale = Math.min(920 / xSpan, 740 / ySpan);
  const offX = (1000 - xSpan * scale) / 2;
  const offY = (820 - ySpan * scale) / 2;
  return [offX + (lon - 67.2) * COS_LAT * scale, offY + (37.8 - lat) * scale];
}

function projectWorld([lon, lat]: [number, number]): [number, number] {
  return [((lon + 180) / 360) * 1000, ((90 - Math.max(-60, Math.min(82, lat))) / 150) * 820];
}

/**
 * Generic 2D/3D-aware map zoom + pulsing pin + taped photo + 3-line profile card.
 * Falls back cleanly to HeroPoster if no valid `pin_coords` are provided.
 */
export const MapPinPolaroid: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const dur = Math.max(30, beat.duration_frames || 120);
  const drift = useOrganicDrift(`sk-mp-${beat.id}`, 3, 2, 0.15);
  const photoSrc = resolveMediaSrc(beat.photo);

  const hasPin =
    Array.isArray(beat.pin_coords) &&
    beat.pin_coords.length === 2 &&
    beat.pin_coords.every((n) => Number.isFinite(Number(n)));

  const pathData = useMemo(() => {
    const lon = hasPin ? Number(beat.pin_coords![0]) : 78;
    const lat = hasPin ? Number(beat.pin_coords![1]) : 22;
    const inIndia = lon >= 66 && lon <= 99 && lat >= 5 && lat <= 38;
    const proj = inIndia ? projectIndia : projectWorld;
    return RINGS.filter((r) => Array.isArray(r) && r.length >= 3)
      .map((r) => {
        const pts = r.map((pt) => proj([Number(pt[0]), Number(pt[1])]));
        return `M ${pts[0][0].toFixed(1)} ${pts[0][1].toFixed(1)} ` + pts.slice(1).map((q) => `L ${q[0].toFixed(1)} ${q[1].toFixed(1)}`).join(" ") + " Z";
      })
      .join(" ");
  }, [hasPin, beat.pin_coords]);

  if (!hasPin) {
    return <HeroPoster beat={beat} palette={palette} />;
  }

  const lon = Number(beat.pin_coords![0]);
  const lat = Number(beat.pin_coords![1]);
  const inIndia = lon >= 66 && lon <= 99 && lat >= 5 && lat <= 38;
  const [px, py] = inIndia ? projectIndia([lon, lat]) : projectWorld([lon, lat]);
  const ease = 1 - Math.pow(1 - interpolate(frame, [0, dur * 0.7], [0, 1], CLAMP), 3);
  const vbW = interpolate(ease, [0, 1], [1000, inIndia ? 420 : 520]);
  const vbH = (vbW / 1000) * 820;
  const vbX = Math.max(0, Math.min(1000 - vbW, px - vbW / 2));
  const vbY = Math.max(0, Math.min(820 - vbH, py - vbH / 2));
  const pulse = ((frame * 2.3) % 54) / 54;
  const lines = (beat.profile_lines || []).filter((x) => x && x.label && x.value).slice(0, 3);

  return (
    <StageBox>
      <div style={{ display: "flex", flexDirection: "column", height: "100%", gap: 18 }}>
        <div
          style={{
            height: photoSrc || lines.length > 0 ? 790 : 1280,
            flexShrink: 0,
            position: "relative",
            borderRadius: 20,
            overflow: "hidden",
            background: `radial-gradient(ellipse at 60% 45%, ${palette.primary}38 0%, ${palette.darkBg} 68%, #07090D 100%)`,
            border: `2.5px solid ${palette.accent}`,
            boxShadow: "0 24px 60px rgba(0,0,0,0.65)",
          }}
        >
          <svg viewBox={`${vbX.toFixed(1)} ${vbY.toFixed(1)} ${vbW.toFixed(1)} ${vbH.toFixed(1)}`} style={{ width: "100%", height: "100%", display: "block" }}>
            <path d={pathData} fill="#1E293B" stroke={palette.primaryBright} strokeWidth={interpolate(ease, [0, 1], [2.2, 1.3])} strokeLinejoin="round" />
            <circle cx={px} cy={py} r={interpolate(pulse, [0, 1], [6, 52]) * interpolate(ease, [0, 1], [1.2, 0.72])} fill="none" stroke={palette.accentBright} strokeWidth={2.4} opacity={1 - pulse} />
            <circle cx={px} cy={py} r={interpolate(ease, [0, 1], [10, 6.2])} fill={palette.crimson} stroke="#FFFFFF" strokeWidth={2} />
            {beat.pin_label && (
              <text x={px} y={py - 16} textAnchor="middle" fill="#FFFFFF" fontFamily={FONT_DISPLAY} fontSize={interpolate(ease, [0, 1], [26, 15])}>
                {String(beat.pin_label).slice(0, 22).toUpperCase()}
              </text>
            )}
          </svg>
          <div style={{ position: "absolute", top: 20, left: 22, right: 22, display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
            <div style={{ backgroundColor: "rgba(10,12,16,0.88)", borderLeft: `6px solid ${palette.primaryBright}`, padding: "10px 18px", borderRadius: 6 }}>
              {beat.pin_region && (
                <div style={{ fontFamily: FONT_MONO, fontSize: 14, fontWeight: 900, color: palette.accentBright }}>{beat.pin_region.toUpperCase()}</div>
              )}
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 42, color: "#FFFFFF", lineHeight: 1.0 }}>
                {String(beat.pin_label || beat.headline).slice(0, 26).toUpperCase()}
              </div>
            </div>
            <div style={{ backgroundColor: "rgba(10,12,16,0.88)", border: `2px solid ${palette.accent}`, padding: "8px 14px", borderRadius: 6, fontFamily: FONT_MONO, fontSize: 14, fontWeight: 900, color: palette.accentBright, textAlign: "right" }}>
              {`${Math.abs(lat).toFixed(2)}° ${lat >= 0 ? "N" : "S"}`}
              <br />
              {`${Math.abs(lon).toFixed(2)}° ${lon >= 0 ? "E" : "W"}`}
            </div>
          </div>
        </div>

        {(photoSrc || lines.length > 0) && (
          <div style={{ flex: 1, display: "flex", gap: 20, alignItems: "stretch", transform: `translate3d(${drift.x * 0.3}px, 0, 0)` }}>
            {photoSrc && (
              <div style={{ flexShrink: 0 }}>
                <TornPhotoPrint
                  src={photoSrc}
                  width={lines.length > 0 ? 480 : 960}
                  height={468}
                  objectPosition={beat.object_position || "50% 35%"}
                  caption={(beat.subline || beat.pin_label || "").slice(0, 32)}
                  credit={(beat.photo_credit || beat.source_credit || "PRESS").slice(0, 18).toUpperCase()}
                  rotate={-1.5}
                  polaroid
                  tape
                  pin={false}
                  seed={22 + beat.id}
                />
              </div>
            )}
            {lines.length > 0 && (
              <div style={{ flex: 1, backgroundColor: palette.darkBg, border: `2px solid ${palette.accent}`, borderTop: `8px solid ${palette.primary}`, borderRadius: 14, padding: "24px 26px", display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
                <div>
                  <TapeStripLabel text={(beat.eyebrow || "LOCATION PROFILE").slice(0, 22)} bg={palette.accentBright} color="#111318" accent="#111318" rotate={-1} />
                  <div style={{ marginTop: 14, fontFamily: FONT_DISPLAY, fontSize: 44, lineHeight: 0.96, color: palette.inkDark }}>
                    {beat.headline.slice(0, 28).toUpperCase()}
                  </div>
                </div>
                <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
                  {lines.map((ln, idx) => (
                    <div key={idx} style={{ borderLeft: `4px solid ${idx === 0 ? palette.primaryBright : palette.accentBright}`, paddingLeft: 14 }}>
                      <div style={{ fontFamily: FONT_MONO, fontSize: 13.5, fontWeight: 900, color: "#94A3B8" }}>{ln.label.toUpperCase()}</div>
                      <div style={{ fontFamily: FONT_SANS, fontSize: 24, fontWeight: 800, color: "#F8FAFC" }}>{ln.value}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </StageBox>
  );
};
