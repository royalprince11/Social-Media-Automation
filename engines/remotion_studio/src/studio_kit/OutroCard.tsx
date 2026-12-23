import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { ScenarioLottieAsset } from "../components/ScenarioMotionAddon";
import { TapeStripLabel } from "../components/EditorialDeskKit";
import { EditorialPhotoFrame } from "../components/EditorialTextures";
import { CLAMP, FONT_DISPLAY, FONT_MONO, FONT_SANS, STAGE_BOX } from "./tokens";
import { cleanUniqueChips, formatStatWithUnit, normalizeStatString, resolveMediaSrc, resolveObjectPosition, type StudioBeatSpec, type StudioPalette } from "./types";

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

/** Template 10: Full-bleed dusk/dark photo + bold title + rolling big stat + rotating orbit emblem + bottom chips. */
export const OutroCard: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const dur = Math.max(30, beat.duration_frames || 120);
  const photoSrc = resolveMediaSrc(beat.photo);

  const hasRange = Number.isFinite(beat.stat_from) && Number.isFinite(beat.stat_to);
  const dec = beat.stat_decimals ?? 0;
  const heroStat = hasRange
    ? formatStatWithUnit(
        interpolate(frame, [0, 28], [Number(beat.stat_from), Number(beat.stat_to)], CLAMP),
        dec,
        beat.stat_prefix || "",
        beat.stat_suffix || ""
      )
    : normalizeStatString(beat.stat_value || "2026");

  const chips = cleanUniqueChips(beat.chips, 2);

  return (
    <StageBox>
      <div
        style={{
          position: "relative",
          width: "100%",
          height: "100%",
          borderRadius: 24,
          overflow: "hidden",
          border: "3px solid #2A2520",
          boxShadow: "0 28px 64px rgba(0,0,0,0.58)",
          background: `radial-gradient(ellipse at 50% 65%, ${palette.primary}66 0%, ${palette.darkBg} 68%, #070A0F 100%)`,
        }}
      >
        {photoSrc ? (
          <EditorialPhotoFrame
            src={photoSrc}
            durationFrames={dur}
            objectPosition={resolveObjectPosition(beat, "50% 35%")}
            photoAspect={beat.photo_aspect}
            grade="cinema_rich"
            halftoneOpacity={0.12}
            zoomFrom={1.02}
            zoomTo={1.18}
            panXFrom={16}
            panXTo={-16}
            borderRadius={0}
            cropMarks
          >
            <div
              style={{
                position: "absolute",
                inset: 0,
                background:
                  "linear-gradient(180deg, rgba(10,12,18,0.82) 0%, rgba(10,12,18,0.20) 44%, rgba(6,38,30,0.72) 76%, rgba(8,14,18,0.92) 100%)",
              }}
            />
          </EditorialPhotoFrame>
        ) : (
          <div
            style={{
              position: "absolute",
              inset: 0,
              backgroundImage:
                "linear-gradient(rgba(255,255,255,0.05) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.05) 1px, transparent 1px)",
              backgroundSize: "58px 58px",
            }}
          />
        )}

        {/* Top Giant Title */}
        <div style={{ position: "absolute", top: 42, left: 36, right: 36 }}>
          <TapeStripLabel
            text={(beat.eyebrow || "THE BIG PICTURE").slice(0, 28)}
            bg={palette.primary}
            color={palette.accentSoft}
            accent={palette.accentBright}
            rotate={-1.4}
          />
          <div
            style={{
              marginTop: 18,
              fontFamily: FONT_DISPLAY,
              fontSize: beat.headline.length > 26 ? 88 : 108,
              lineHeight: 0.90,
              color: palette.inkDark,
              textShadow: "0 14px 36px rgba(0,0,0,0.68)",
              textTransform: "uppercase",
            }}
          >
            {beat.headline}
          </div>
        </div>

        {/* Lower Big Rolling Stat + Orbital Ring Emblem */}
        <div
          style={{
            position: "absolute",
            left: 36,
            right: 36,
            bottom: 142,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 24,
          }}
        >
          <div style={{ minWidth: 0 }}>
            <div
              style={{
                fontFamily: FONT_MONO,
                fontSize: 16,
                fontWeight: 900,
                color: palette.primaryBright,
                letterSpacing: "0.14em",
                marginBottom: 12,
              }}
            >
              {String(beat.stat_label || beat.source_credit || "HEADLINE NUMBER").toUpperCase()}
            </div>
            <div style={{ display: "flex", alignItems: "baseline", gap: 18, flexWrap: "wrap" }}>
              <span
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: heroStat.length > 6 ? 128 : 176,
                  lineHeight: 0.84,
                  color: palette.accentSoft,
                  textShadow: "0 14px 36px rgba(0,0,0,0.72)",
                }}
              >
                {heroStat}
              </span>
              {beat.subline && (
                <div
                  style={{
                    fontFamily: FONT_SANS,
                    fontSize: 29,
                    fontWeight: 900,
                    color: "#FFFFFF",
                    lineHeight: 1.15,
                    maxWidth: 320,
                  }}
                >
                  {beat.subline}
                </div>
              )}
            </div>
          </div>

          {palette.world === "geopolitics" && (
            <div
              style={{
                position: "relative",
                width: 176,
                height: 176,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                flexShrink: 0,
              }}
            >
              <svg
                width={176}
                height={176}
                viewBox="0 0 176 176"
                style={{ position: "absolute", inset: 0, transform: `rotate(${frame * 1.5}deg)` }}
              >
                <circle cx={88} cy={88} r={80} fill="none" stroke={palette.primaryBright} strokeWidth={3} strokeDasharray="16 12" opacity={0.85} />
                <circle cx={88} cy={88} r={66} fill="none" stroke={palette.accentBright} strokeWidth={2} strokeDasharray="6 10" opacity={0.7} />
              </svg>
              <div
                style={{
                  width: 122,
                  height: 122,
                  borderRadius: 999,
                  backgroundColor: "rgba(6,44,34,0.65)",
                  border: "2px solid rgba(167,243,208,0.4)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                <ScenarioLottieAsset lottieFile="lottie/globe_asia.json" size={98} />
              </div>
            </div>
          )}
        </div>

        {/* Bottom tape chips */}
        <div
          style={{
            position: "absolute",
            left: 36,
            right: 36,
            bottom: 30,
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            gap: 12,
          }}
        >
          {chips.map((c, idx) => (
            <TapeStripLabel
              key={idx}
              text={String(c.label || "").slice(0, 18)}
              sub={c.sub ? String(c.sub).slice(0, 22) : undefined}
              bg={idx === 0 ? palette.primarySoft : palette.accentSoft}
              color="#141210"
              accent={idx === 0 ? palette.primary : palette.accent}
              rotate={idx === 0 ? -1.5 : 1.4}
            />
          ))}
          {(beat.photo_credit || beat.source_credit) && (
            <span
              style={{
                backgroundColor: "rgba(10,12,14,0.78)",
                color: "#E2E8F0",
                fontFamily: FONT_MONO,
                fontSize: 12.5,
                fontWeight: 800,
                padding: "5px 10px",
                borderRadius: 4,
              }}
            >
              {String(beat.photo_credit || beat.source_credit).slice(0, 20).toUpperCase()}
            </span>
          )}
        </div>
      </div>
    </StageBox>
  );
};
