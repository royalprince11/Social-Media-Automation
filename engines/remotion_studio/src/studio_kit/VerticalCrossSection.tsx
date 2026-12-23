import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { DeskStamp, TapeStripLabel } from "../components/EditorialDeskKit";
import { CLAMP, FONT_DISPLAY, FONT_MONO, FONT_SANS, STAGE_BOX } from "./tokens";
import type { StudioBeatSpec, StudioPalette } from "./types";

const StageBox: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div style={{ position: "absolute", top: STAGE_BOX.top, bottom: STAGE_BOX.bottom, left: STAGE_BOX.left, right: STAGE_BOX.right, overflow: "hidden" }}>
    {children}
  </div>
);

/**
 * Generic animated vertical depth/elevation cross-section
 * (mines, boreholes, submarines, skyscrapers, rockets, ocean depth).
 */
export const VerticalCrossSection: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(30, beat.duration_frames || 120);

  const layers = (beat.depth_layers && beat.depth_layers.length >= 2
    ? beat.depth_layers
    : [
        { depth: "0", label: "SURFACE" },
        { depth: "25%", label: "UPPER ZONE" },
        { depth: "50%", label: "MID LAYER" },
        { depth: "75%", label: "TRANSITION" },
        { depth: "100%", label: "TARGET ZONE", highlight: true },
      ]
  ).slice(0, 6);

  const unit = String(beat.depth_unit || "").trim();
  const hiIdx = Math.max(0, layers.findIndex((l) => l.highlight) >= 0 ? layers.findIndex((l) => l.highlight) : layers.length - 1);
  const topY = 172;
  const botY = 852;
  const stepY = layers.length > 1 ? (botY - topY) / (layers.length - 1) : 0;
  const hiY = topY + hiIdx * stepY;

  const dive = interpolate(frame, [0, Math.min(dur * 0.72, 90)], [0, 1], CLAMP);
  const probeY = interpolate(dive, [0, 1], [topY, hiY - 18]);
  const pop = spring({ frame: Math.max(0, frame - 6), fps, config: { damping: 14, stiffness: 190 } });
  const glow = 0.25 + Math.sin(frame * 0.22) * 0.14;
  const headText = String(beat.headline || "").trim();

  return (
    <StageBox>
      <div style={{ display: "flex", flexDirection: "column", height: "100%", gap: 14 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", gap: 14 }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            {beat.eyebrow && (
              <TapeStripLabel text={beat.eyebrow.slice(0, 28)} bg={palette.primary} color="#FFFFFF" accent={palette.accentBright} rotate={-1.2} />
            )}
            <div
              style={{
                marginTop: 10,
                fontFamily: palette.fontDisplay || FONT_DISPLAY,
                fontSize: headText.length > 26 ? 54 : 68,
                lineHeight: 0.94,
                color: palette.inkDark,
                textTransform: "uppercase",
                overflowWrap: "break-word",
              }}
            >
              {headText}
            </div>
          </div>
          {beat.stamp && (
            <div style={{ flexShrink: 0 }}>
              <DeskStamp label={beat.stamp.slice(0, 16)} color={palette.accentBright} bg="rgba(16,14,12,0.88)" rotate={4} delayFrames={4} fontSize={18} />
            </div>
          )}
        </div>

        <div
          style={{
            flex: 1,
            minHeight: 0,
            borderRadius: 20,
            overflow: "hidden",
            backgroundColor: palette.darkBg,
            border: `2.5px solid ${palette.accent}`,
            boxShadow: "0 26px 64px rgba(0,0,0,0.68)",
            position: "relative",
          }}
        >
          <svg width="992" height="1010" viewBox="0 0 992 1010" style={{ display: "block", width: "100%", height: "100%" }}>
            <defs>
              <linearGradient id="skCrossEarth" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#1E293B" />
                <stop offset="18%" stopColor="#1A191B" />
                <stop offset="100%" stopColor="#07090D" />
              </linearGradient>
              <linearGradient id="skZoneGlow" x1="0" y1="0" x2="1" y2="0">
                <stop offset="0%" stopColor={palette.primary} stopOpacity="0.62" />
                <stop offset="100%" stopColor={palette.accent} stopOpacity="0.14" />
              </linearGradient>
            </defs>

            <rect x={0} y={0} width={992} height={topY} fill="#172030" />
            <rect x={0} y={topY} width={992} height={1010 - topY} fill="url(#skCrossEarth)" />
            <line x1={0} y1={topY} x2={992} y2={topY} stroke={palette.accentBright} strokeWidth={5} />

            {/* Subtle geological / altitude strata bands */}
            {layers.map((ly, i) => {
              const yy = topY + i * stepY;
              return (
                <g key={`${ly.depth}-${i}`}>
                  {i > 0 && (
                    <rect
                      x={0}
                      y={yy - 26}
                      width={992}
                      height={52}
                      fill={ly.highlight ? palette.primary : i % 2 === 0 ? "rgba(255,255,255,0.03)" : "rgba(0,0,0,0.22)"}
                      opacity={ly.highlight ? 0.32 : 1}
                    />
                  )}
                  <line
                    x1={140}
                    y1={yy}
                    x2={336}
                    y2={yy}
                    stroke={ly.highlight ? palette.accentBright : "rgba(148,163,184,0.38)"}
                    strokeWidth={ly.highlight ? 2.8 : 1.5}
                    strokeDasharray="6 6"
                  />
                  <text
                    x={126}
                    y={yy + (i === 0 ? -8 : 6)}
                    textAnchor="end"
                    fill={ly.highlight ? palette.accentBright : "#E2E8F0"}
                    fontFamily={FONT_MONO}
                    fontSize={22}
                    fontWeight={900}
                  >
                    {`${ly.depth}${unit && !String(ly.depth).includes(unit) ? unit : ""}`}
                  </text>
                  <text
                    x={126}
                    y={yy + (i === 0 ? 18 : 26)}
                    textAnchor="end"
                    fill={ly.highlight ? palette.primaryBright : "#94A3B8"}
                    fontFamily={FONT_MONO}
                    fontSize={12.5}
                    fontWeight={900}
                  >
                    {String(ly.label || "").slice(0, 14).toUpperCase()}
                  </text>
                </g>
              );
            })}

            {/* Central vertical shaft / column */}
            <rect x={274} y={topY} width={66} height={botY - topY + 34} fill="#05070B" stroke="#64748B" strokeWidth={4} />
            <line x1={307} y1={topY - 40} x2={307} y2={probeY} stroke={palette.accentBright} strokeWidth={3} strokeDasharray="8 4" />
            <g transform={`translate(284, ${probeY})`}>
              <rect x={0} y={0} width={46} height={36} rx={5} fill={palette.accentBright} stroke="#FFFFFF" strokeWidth={2.5} />
              <polygon points="23,36 -18,100 64,100" fill={`${palette.accentBright}33`} />
            </g>

            {/* Highlight Zone horizontal chamber */}
            <rect x={340} y={hiY - 46} width={596} height={92} rx={8} fill="#07090D" stroke={palette.primaryBright} strokeWidth={4} />
            <rect x={344} y={hiY - 42} width={588} height={84} rx={6} fill="url(#skZoneGlow)" opacity={glow + 0.25} />
            {beat.highlight_zone_label && (
              <text x={368} y={hiY + 8} fill="#FFFFFF" fontFamily={FONT_DISPLAY} fontSize={36} letterSpacing="0.03em">
                {String(beat.highlight_zone_label).slice(0, 28).toUpperCase()}
              </text>
            )}

            {/* Primary callout card */}
            {(beat.highlight_zone_value || beat.stat_value) && (
              <g transform={`translate(384, 212) scale(${0.92 + pop * 0.08})`}>
                <rect x={0} y={0} width={554} height={212} rx={16} fill="rgba(12,14,18,0.92)" stroke={palette.accentBright} strokeWidth={3} />
                {beat.eyebrow && (
                  <text x={28} y={42} fill={palette.accentBright} fontFamily={FONT_MONO} fontSize={17} fontWeight={900} letterSpacing="0.1em">
                    {beat.eyebrow.slice(0, 32).toUpperCase()}
                  </text>
                )}
                <text x={28} y={128} fill="#FFFFFF" fontFamily={FONT_DISPLAY} fontSize={Math.min(88, String(beat.highlight_zone_value || beat.stat_value).length > 10 ? 64 : 88)}>
                  {String(beat.highlight_zone_value || beat.stat_value).slice(0, 18).toUpperCase()}
                </text>
                {(beat.highlight_zone_sub || beat.subline) && (
                  <text x={28} y={178} fill="#E2E8F0" fontFamily={FONT_SANS} fontSize={23} fontWeight={700}>
                    {String(beat.highlight_zone_sub || beat.subline).slice(0, 38)}
                  </text>
                )}
              </g>
            )}

            {/* Optional secondary marker */}
            {beat.secondary_marker_value && (
              <g transform="translate(384, 474)">
                <rect x={0} y={0} width={356} height={82} rx={10} fill="rgba(15,23,42,0.92)" stroke={palette.primaryBright} strokeWidth={2.5} />
                <text x={22} y={30} fill={palette.primaryBright} fontFamily={FONT_MONO} fontSize={14} fontWeight={900}>
                  {String(beat.secondary_marker_label || "MARKER").slice(0, 22).toUpperCase()}
                </text>
                <text x={22} y={66} fill="#FFFFFF" fontFamily={FONT_DISPLAY} fontSize={36}>
                  {String(beat.secondary_marker_value).slice(0, 18).toUpperCase()}
                </text>
              </g>
            )}

            {beat.source_credit && (
              <text x={42} y={962} fill={palette.accentBright} fontFamily={FONT_MONO} fontSize={16} fontWeight={900}>
                {`PROFILE · ${beat.source_credit.slice(0, 36).toUpperCase()}`}
              </text>
            )}
          </svg>
        </div>
      </div>
    </StageBox>
  );
};
