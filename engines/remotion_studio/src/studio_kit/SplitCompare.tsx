import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { DeskStamp, TapeStripLabel } from "../components/EditorialDeskKit";
import { HeroPoster } from "./HeroPoster";
import { CLAMP, FONT_DISPLAY, FONT_MONO, FONT_SANS, STAGE_BOX } from "./tokens";
import type { StudioBeatSpec, StudioPalette } from "./types";

const PLACEHOLDER_SIDE_RE = /^(side\s*[ab]|option\s*[ab]|old|new|[ab])$/i;
const PLACEHOLDER_CODE_RE = /^(a|b|src|dst|x|y)$/i;

/** Reject empty or generic placeholder comparisons (e.g. SIDE A / SIDE B / A / B). */
export function hasValidSplitCompare(beat: StudioBeatSpec): boolean {
  const oldTitle = String(beat.old_title || "").trim();
  const newTitle = String(beat.new_title || "").trim();
  if (!oldTitle || !newTitle) return false;
  if (PLACEHOLDER_SIDE_RE.test(oldTitle) || PLACEHOLDER_SIDE_RE.test(newTitle)) {
    return false;
  }
  const hasOldDetail = Boolean(
    String(beat.old_desc || "").trim() ||
      String(beat.old_badge || "").trim() ||
      (beat.old_tags || []).some((t) => String(t || "").trim())
  );
  const fromCode = String(beat.new_from_code || "").trim();
  const toCode = String(beat.new_to_code || "").trim();
  const hasCodes = Boolean(
    fromCode && toCode && !PLACEHOLDER_CODE_RE.test(fromCode) && !PLACEHOLDER_CODE_RE.test(toCode)
  );
  const hasNewDetail = Boolean(
    String(beat.new_desc || "").trim() || String(beat.new_badge || "").trim() || hasCodes
  );
  return hasOldDetail && hasNewDetail;
}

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

const TrackToken: React.FC<{
  icon: NonNullable<StudioBeatSpec["icon"]>;
  x: number;
  frame: number;
  fromCode: string;
  toCode: string;
}> = ({ icon, x, frame, fromCode, toCode }) => {
  if (icon === "none") return null;
  const wobble = Math.sin(frame * 0.22) * 3.5;

  if (icon === "money") {
    return (
      <g transform={`translate(${x}, 110) rotate(${wobble})`}>
        <circle r={34} fill="#FAF2DC" stroke="#7F1D1D" strokeWidth={4} />
        <circle r={24} fill="none" stroke="#B91C1C" strokeWidth={2.5} strokeDasharray="5 4" />
        <path d="M -9 -10 H 9 M -9 -2 H 9 M -5 -10 C 4 -10 4 4 -6 4 L 8 14" fill="none" stroke="#1A1714" strokeWidth={3.5} strokeLinecap="round" strokeLinejoin="round" />
      </g>
    );
  }
  if (icon === "clock") {
    const handRot = (frame * 6) % 360;
    return (
      <g transform={`translate(${x}, 110)`}>
        <circle r={34} fill="#FAF2DC" stroke="#7F1D1D" strokeWidth={5} />
        <line x1={0} y1={0} x2={0} y2={-18} stroke="#B91C1C" strokeWidth={4} strokeLinecap="round" transform={`rotate(${handRot})`} />
        <line x1={0} y1={0} x2={12} y2={0} stroke="#1A1714" strokeWidth={4} strokeLinecap="round" />
        <circle r={4} fill="#1A1714" />
      </g>
    );
  }
  if (icon === "versus") {
    return (
      <g transform={`translate(${x}, 110) rotate(${wobble})`}>
        <polygon points="0,-34 38,0 0,34 -38,0" fill="#991B1B" stroke="#FCD34D" strokeWidth={4} />
        <text y={8} textAnchor="middle" fill="#FFFFFF" fontSize={22} fontFamily={FONT_DISPLAY}>
          VS
        </text>
      </g>
    );
  }
  // Default neutral directional chevron ("arrow")
  return (
    <g transform={`translate(${x}, 110)`}>
      <circle r={32} fill="#FAF2DC" stroke="#991B1B" strokeWidth={4} />
      <path d="M -14 0 L 10 0 M 2 -10 L 14 0 L 2 10" fill="none" stroke="#B91C1C" strokeWidth={5} strokeLinecap="round" strokeLinejoin="round" />
      {fromCode && toCode && (
        <text y={48} textAnchor="middle" fill="#FECACA" fontSize={12} fontFamily={FONT_MONO} fontWeight={900}>
          {fromCode}→{toCode}
        </text>
      )}
    </g>
  );
};

/** Template 8: Top red OLD/A card with neutral/niche-appropriate prop vs bottom emerald NEW/B smooth beam. */
export const SplitCompare: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  if (!hasValidSplitCompare(beat)) {
    return <HeroPoster beat={beat} palette={palette} />;
  }

  const iconKind: NonNullable<StudioBeatSpec["icon"]> = beat.icon || "arrow";
  const markerX = interpolate(
    frame % 150,
    [0, 35, 55, 85, 110, 150],
    [70, 240, 260, 500, 520, 820],
    CLAMP
  );
  const beamT = ((frame * 2.8) % 100) / 100;
  const beamX = 120 + beamT * 750;
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 190 } });

  const oldTags = (beat.old_tags || []).map((t) => String(t || "").trim()).filter(Boolean).slice(0, 3);
  const tagPos = [
    { left: 170, top: 122, rot: -8, delay: 2, color: "#FCA5A5" },
    { left: 452, top: 204, rot: 6, delay: 10, color: "#FCD34D" },
    { left: 668, top: 120, rot: -5, delay: 18, color: "#FCA5A5" },
  ];
  const rawFrom = String(beat.new_from_code || "").trim().slice(0, 4).toUpperCase();
  const rawTo = String(beat.new_to_code || "").trim().slice(0, 4).toUpperCase();
  const hasRealCodes = Boolean(
    rawFrom && rawTo && !PLACEHOLDER_CODE_RE.test(rawFrom) && !PLACEHOLDER_CODE_RE.test(rawTo)
  );
  const fromCode = hasRealCodes ? rawFrom : "";
  const toCode = hasRealCodes ? rawTo : "";
  const oldTitle = String(beat.old_title || "").trim();
  const newTitle = String(beat.new_title || "").trim();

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
          {beat.eyebrow && (
            <TapeStripLabel
              text={beat.eyebrow.slice(0, 28)}
              bg="#FAF2DC"
              color="#141210"
              accent={palette.crimson}
              rotate={-1.4}
            />
          )}
          <div
            style={{
              marginTop: 12,
              fontFamily: FONT_DISPLAY,
              fontSize: beat.headline.length > 26 ? 74 : 88,
              lineHeight: 0.92,
              color: palette.inkDark,
              textShadow: "0 8px 24px rgba(0,0,0,0.55)",
              textTransform: "uppercase",
            }}
          >
            {beat.headline}
          </div>
        </div>

        {/* TOP CARD: OLD / A */}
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
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 14 }}>
            <span style={{ fontFamily: FONT_DISPLAY, fontSize: oldTitle.length > 22 ? 40 : 48, color: "#FCA5A5", textTransform: "uppercase" }}>
              {oldTitle}
            </span>
            {beat.old_badge && (
              <TapeStripLabel
                text={beat.old_badge.slice(0, 18)}
                bg="#991B1B"
                color="#FFFFFF"
                accent="#FEE2E2"
                rotate={2}
              />
            )}
          </div>

          <svg width="920" height="220" viewBox="0 0 920 220" style={{ marginTop: 22, overflow: "visible" }}>
            <line x1={30} y1={110} x2={890} y2={110} stroke="#EF4444" strokeWidth={8} strokeDasharray="18 14" opacity={0.55} />
            {[290, 560, 770].map((bx, i) => (
              <line key={i} x1={bx} y1={36} x2={bx} y2={184} stroke="#F87171" strokeWidth={5} strokeDasharray="8 6" opacity={0.75} />
            ))}
            <TrackToken icon={iconKind} x={markerX} frame={frame} fromCode={fromCode} toCode={toCode} />
          </svg>

          {oldTags.map((tag, i) => {
            const p = tagPos[i];
            return (
              <DeskStamp
                key={i}
                label={tag.slice(0, 14)}
                color={p.color}
                bg="rgba(69,10,10,0.92)"
                rotate={p.rot}
                delayFrames={p.delay}
                fontSize={19}
                style={{ position: "absolute", left: p.left, top: p.top }}
              />
            );
          })}

          {beat.old_desc && (
            <div style={{ fontFamily: FONT_SANS, fontSize: 25, fontWeight: 700, color: "#FECACA", marginTop: 18 }}>
              {beat.old_desc}
            </div>
          )}
        </div>

        {/* BOTTOM CARD: NEW / B */}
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
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 14 }}>
            <span style={{ fontFamily: FONT_DISPLAY, fontSize: newTitle.length > 22 ? 40 : 48, color: "#6EE7B7", textTransform: "uppercase" }}>
              {newTitle}
            </span>
            {beat.new_badge && (
              <TapeStripLabel
                text={beat.new_badge.slice(0, 18)}
                bg="#065F46"
                color="#FEF3C7"
                accent="#FCD34D"
                rotate={-1.8}
              />
            )}
          </div>

          <svg width="920" height="190" viewBox="0 0 920 190" style={{ marginTop: 24, overflow: "visible" }}>
            <line x1={110} y1={95} x2={810} y2={95} stroke="#34D399" strokeWidth={28} strokeLinecap="round" opacity={0.18} />
            <line x1={110} y1={95} x2={810} y2={95} stroke="#6EE7B7" strokeWidth={10} strokeLinecap="round" />

            {hasRealCodes ? (
              <>
                <g transform="translate(88, 95)">
                  <circle r={52} fill="#141210" stroke="#FCD34D" strokeWidth={6} />
                  <text y={8} textAnchor="middle" fill="#FCD34D" fontSize={24} fontFamily={FONT_DISPLAY}>
                    {fromCode}
                  </text>
                </g>
                <g transform="translate(832, 95)">
                  <circle r={52} fill="#065F46" stroke="#6EE7B7" strokeWidth={6} />
                  <text y={8} textAnchor="middle" fill="#FFFFFF" fontSize={24} fontFamily={FONT_DISPLAY}>
                    {toCode}
                  </text>
                </g>
              </>
            ) : (
              <>
                <circle cx={110} cy={95} r={18} fill="#FCD34D" stroke="#141210" strokeWidth={5} />
                <circle cx={810} cy={95} r={22} fill="#34D399" stroke="#FFFFFF" strokeWidth={5} />
              </>
            )}

            <line x1={Math.max(140, beamX - 165)} y1={95} x2={beamX} y2={95} stroke="#FEF3C7" strokeWidth={10} strokeLinecap="round" opacity={0.85} />
            <circle cx={beamX} cy={95} r={22} fill="#FCD34D" fillOpacity={0.35} />
            <circle cx={beamX} cy={95} r={12} fill="#FFFFFF" stroke="#065F46" strokeWidth={4} />
          </svg>

          {beat.new_desc && (
            <div style={{ fontFamily: FONT_SANS, fontSize: 25, fontWeight: 700, color: "#D1FAE5", marginTop: 22 }}>
              {beat.new_desc}
            </div>
          )}
        </div>

        {beat.source_credit && (
          <div style={{ fontFamily: FONT_MONO, fontSize: 14, fontWeight: 900, color: "rgba(250,245,232,0.72)", textAlign: "right" }}>
            {`SOURCE: ${beat.source_credit}`.toUpperCase()}
          </div>
        )}
      </div>
    </StageBox>
  );
};
