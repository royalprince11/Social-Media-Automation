import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { DeskStamp, TapeStripLabel } from "../components/EditorialDeskKit";
import { CLAMP, FONT_DISPLAY, FONT_MONO, FONT_SANS, STAGE_BOX } from "./tokens";
import type { StudioBeatSpec, StudioPalette } from "./types";

const StageBox: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div
    style={{
      position: "absolute",
      top: STAGE_BOX.top,
      bottom: STAGE_BOX.bottom,
      left: STAGE_BOX.left,
      right: STAGE_BOX.right,
      overflow: "hidden",
    }}
  >
    {children}
  </div>
);

/** Template 8: Top red OLD/A card with friction hops/tags vs bottom green NEW/B smooth line card. */
export const SplitCompare: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const envX = interpolate(
    frame % 150,
    [0, 35, 55, 85, 110, 150],
    [40, 240, 260, 500, 520, 820],
    CLAMP
  );
  const beamT = ((frame * 2.8) % 100) / 100;
  const beamX = 110 + beamT * 770;
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 190 } });

  const oldTags = (beat.old_tags && beat.old_tags.length > 0
    ? beat.old_tags
    : ["STEP 1", "FRICTION", "DELAY"]
  ).slice(0, 3);

  const tagPos = [
    { left: 190, top: 132, rot: -9, delay: 2, color: "#FCA5A5" },
    { left: 472, top: 214, rot: 7, delay: 10, color: "#FCD34D" },
    { left: 680, top: 128, rot: -6, delay: 18, color: "#FCA5A5" },
  ];

  return (
    <StageBox>
      <div
        style={{
          position: "relative",
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
        }}
      >
        <div>
          <TapeStripLabel
            text={(beat.eyebrow || "SIDE-BY-SIDE COMPARISON").slice(0, 28)}
            bg="#FAF2DC"
            color="#141210"
            accent={palette.crimson}
            rotate={-1.4}
          />
          <div
            style={{
              marginTop: 12,
              fontFamily: FONT_DISPLAY,
              fontSize: beat.headline.length > 26 ? 76 : 90,
              lineHeight: 0.92,
              color: palette.inkDark,
              textShadow: "0 8px 24px rgba(0,0,0,0.55)",
              textTransform: "uppercase",
            }}
          >
            {beat.headline}
          </div>
        </div>

        {/* TOP CARD: OLD / A (Red friction path) */}
        <div
          style={{
            position: "relative",
            height: 460,
            borderRadius: 16,
            background: "linear-gradient(135deg, rgba(64,20,20,0.78) 0%, rgba(28,16,16,0.92) 100%)",
            border: "2.5px dashed rgba(239,68,68,0.58)",
            padding: "28px 34px",
            boxShadow: "0 20px 44px rgba(0,0,0,0.42)",
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <span style={{ fontFamily: FONT_DISPLAY, fontSize: 48, color: "#FCA5A5", textTransform: "uppercase" }}>
              {beat.old_title || "OLD SYSTEM"}
            </span>
            <TapeStripLabel
              text={(beat.old_badge || "SLOW · FRICTION").slice(0, 18)}
              bg="#991B1B"
              color="#FFFFFF"
              accent="#FEE2E2"
              rotate={2}
            />
          </div>

          <svg width="920" height="220" viewBox="0 0 920 220" style={{ marginTop: 22, overflow: "visible" }}>
            <line x1={30} y1={130} x2={890} y2={130} stroke="#EF4444" strokeWidth={8} strokeDasharray="18 14" opacity={0.55} />
            {[290, 560, 770].map((bx, i) => (
              <line key={i} x1={bx} y1={42} x2={bx} y2={190} stroke="#F87171" strokeWidth={5} strokeDasharray="8 6" opacity={0.75} />
            ))}
            <g transform={`translate(${envX}, 94) rotate(${Math.sin(frame * 0.25) * 4})`}>
              <rect x={-48} y={-28} width={96} height={58} rx={4} fill="#FAF2DC" stroke="#7F1D1D" strokeWidth={4} />
              <path d="M -46 -26 L 0 8 L 46 -26" fill="none" stroke="#B91C1C" strokeWidth={4} />
              <text x={0} y={24} textAnchor="middle" fill="#1A1714" fontSize={14} fontFamily={FONT_MONO} fontWeight={900}>
                {String(beat.new_from_code || "A").slice(0, 4)}→{String(beat.new_to_code || "B").slice(0, 4)}
              </text>
            </g>
          </svg>

          {oldTags.map((tag, i) => {
            const p = tagPos[i];
            return (
              <DeskStamp
                key={i}
                label={String(tag || "").slice(0, 14)}
                color={p.color}
                bg="rgba(69,10,10,0.92)"
                rotate={p.rot}
                delayFrames={p.delay}
                fontSize={19}
                style={{ position: "absolute", left: p.left, top: p.top }}
              />
            );
          })}

          <div style={{ fontFamily: FONT_SANS, fontSize: 25, fontWeight: 700, color: "#FECACA", marginTop: 18 }}>
            {beat.old_desc || "Multiple bottlenecks, delays & hidden overhead"}
          </div>
        </div>

        {/* BOTTOM CARD: NEW / B (Emerald smooth beam) */}
        <div
          style={{
            position: "relative",
            height: 430,
            borderRadius: 16,
            background: "linear-gradient(135deg, rgba(6,78,59,0.82) 0%, rgba(4,42,32,0.94) 100%)",
            border: "3px solid #34D399",
            padding: "28px 34px",
            boxShadow: "0 22px 48px rgba(16,185,129,0.22)",
            transform: `scale(${0.97 + pop * 0.03})`,
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <span style={{ fontFamily: FONT_DISPLAY, fontSize: 48, color: "#6EE7B7", textTransform: "uppercase" }}>
              {beat.new_title || "NEW SYSTEM"}
            </span>
            <TapeStripLabel
              text={(beat.new_badge || "DIRECT · FAST").slice(0, 18)}
              bg="#065F46"
              color="#FEF3C7"
              accent="#FCD34D"
              rotate={-1.8}
            />
          </div>

          <svg width="920" height="190" viewBox="0 0 920 190" style={{ marginTop: 24, overflow: "visible" }}>
            <line x1={110} y1={95} x2={810} y2={95} stroke="#34D399" strokeWidth={28} strokeLinecap="round" opacity={0.18} />
            <line x1={110} y1={95} x2={810} y2={95} stroke="#6EE7B7" strokeWidth={10} strokeLinecap="round" />

            <g transform="translate(88, 95)">
              <circle r={52} fill="#141210" stroke="#FCD34D" strokeWidth={6} />
              <text y={8} textAnchor="middle" fill="#FCD34D" fontSize={24} fontFamily={FONT_DISPLAY}>
                {String(beat.new_from_code || "A").slice(0, 4).toUpperCase()}
              </text>
            </g>
            <g transform="translate(832, 95)">
              <circle r={52} fill="#065F46" stroke="#6EE7B7" strokeWidth={6} />
              <text y={8} textAnchor="middle" fill="#FFFFFF" fontSize={24} fontFamily={FONT_DISPLAY}>
                {String(beat.new_to_code || "B").slice(0, 4).toUpperCase()}
              </text>
            </g>

            <line x1={Math.max(140, beamX - 165)} y1={95} x2={beamX} y2={95} stroke="#FEF3C7" strokeWidth={10} strokeLinecap="round" opacity={0.85} />
            <circle cx={beamX} cy={95} r={22} fill="#FCD34D" fillOpacity={0.35} />
            <circle cx={beamX} cy={95} r={12} fill="#FFFFFF" stroke="#065F46" strokeWidth={4} />
          </svg>

          <div style={{ fontFamily: FONT_SANS, fontSize: 25, fontWeight: 700, color: "#D1FAE5", marginTop: 22 }}>
            {beat.new_desc || "Streamlined direct path with fewer intermediaries"}
          </div>
        </div>

        <div style={{ fontFamily: FONT_MONO, fontSize: 14, fontWeight: 900, color: "rgba(250,245,232,0.72)", textAlign: "right" }}>
          {String(beat.source_credit ? `SOURCE: ${beat.source_credit}` : "STRUCTURAL COMPARISON").toUpperCase()}
        </div>
      </div>
    </StageBox>
  );
};
