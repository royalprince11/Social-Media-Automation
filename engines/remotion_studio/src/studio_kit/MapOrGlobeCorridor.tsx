import React from "react";
import { RealGlobeArc } from "../components/RealGlobeArc";
import { TapeStripLabel } from "../components/EditorialDeskKit";
import { useOrganicDrift } from "../components/EditorialTextures";
import { HeroPoster } from "./HeroPoster";
import { FONT_DISPLAY, FONT_MONO, STAGE_BOX } from "./tokens";
import { cleanUniqueChips, type StudioBeatSpec, type StudioPalette } from "./types";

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

/**
 * Template 2: Animated 3D globe corridor.
 * STRICT NO-HARDCODED-DEFAULTS RULE: If valid from_coords, to_coords, from_label,
 * and to_label are NOT explicitly provided, cleanly fall back to HeroPoster.
 */
export const MapOrGlobeCorridor: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const dur = Math.max(30, beat.duration_frames || 120);
  const drift = useOrganicDrift(`sk-map-${beat.id}`, 2, 2, 0);

  const fromLabel = String(beat.from_label || "").trim();
  const toLabel = String(beat.to_label || "").trim();
  const hasCoords =
    Boolean(fromLabel && toLabel) &&
    Array.isArray(beat.from_coords) &&
    beat.from_coords.length === 2 &&
    Array.isArray(beat.to_coords) &&
    beat.to_coords.length === 2 &&
    beat.from_coords.every((n) => Number.isFinite(Number(n))) &&
    beat.to_coords.every((n) => Number.isFinite(Number(n)));

  if (!hasCoords) {
    return <HeroPoster beat={beat} palette={palette} />;
  }

  const chips = cleanUniqueChips(beat.chips, 3);

  return (
    <StageBox>
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          height: "100%",
          justifyContent: "space-between",
          gap: 16,
        }}
      >
        <div style={{ transform: `translate3d(${drift.x * 0.4}px, 0, 0)` }}>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            {beat.eyebrow ? (
              <TapeStripLabel
                text={beat.eyebrow.slice(0, 26)}
                bg={palette.primary}
                color="#FFFFFF"
                accent={palette.accentBright}
                rotate={-1.2}
              />
            ) : (
              <span />
            )}
            <span
              style={{
                fontFamily: FONT_MONO,
                fontSize: 15,
                fontWeight: 900,
                color: palette.primaryBright,
                letterSpacing: "0.1em",
              }}
            >
              {`${fromLabel.toUpperCase()} ↔ ${toLabel.toUpperCase()}`.slice(0, 28)}
            </span>
          </div>
          <div
            style={{
              marginTop: 12,
              fontFamily: FONT_DISPLAY,
              fontSize: 78,
              lineHeight: 0.94,
              color: palette.inkDark,
              textShadow: "0 8px 20px rgba(0,0,0,0.45)",
              textTransform: "uppercase",
            }}
          >
            <span style={{ color: palette.primaryBright }}>{fromLabel}</span> →{" "}
            <span style={{ color: palette.accentBright }}>{toLabel}</span>
          </div>
        </div>

        <div
          style={{
            width: 992,
            height: chips.length > 0 ? 980 : 1070,
            borderRadius: 24,
            border: "3px solid rgba(250,245,232,0.28)",
            boxShadow: "0 26px 58px rgba(0,0,0,0.58)",
            overflow: "hidden",
            display: "flex",
            position: "relative",
            background: "radial-gradient(circle at 50% 45%, #0D233A 0%, #050C17 72%)",
          }}
        >
          <RealGlobeArc
            fromCoords={[Number(beat.from_coords![0]), Number(beat.from_coords![1])]}
            toCoords={[Number(beat.to_coords![0]), Number(beat.to_coords![1])]}
            fromLabel={fromLabel}
            fromSub={beat.from_sub || ""}
            toLabel={toLabel}
            toSub={beat.to_sub || ""}
            fromColor={palette.primaryBright}
            toColor={palette.accentBright}
            arcColor={palette.primaryBright}
            distanceLabel={beat.distance_label || ""}
            highlightIndia={Boolean(beat.highlight_india)}
            width={986}
            height={chips.length > 0 ? 974 : 1064}
            durationFrames={dur}
            fov={34}
            borderRadius={0}
          />
        </div>

        {chips.length > 0 && (
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 14 }}>
            {chips.map((c, idx) => (
              <TapeStripLabel
                key={idx}
                text={c.label.slice(0, 18)}
                sub={c.sub ? c.sub.slice(0, 22) : undefined}
                bg={idx === 0 ? "#FAF2DC" : idx === 1 ? palette.accentSoft : palette.primarySoft}
                color="#141210"
                accent={idx === 1 ? palette.accent : palette.primary}
                rotate={idx === 1 ? 1.4 : idx === 0 ? -1.5 : -1}
              />
            ))}
          </div>
        )}
      </div>
    </StageBox>
  );
};
