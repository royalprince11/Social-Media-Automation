import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { DeskStamp, TapeStripLabel, TornPhotoPrint } from "../components/EditorialDeskKit";
import { useOrganicDrift } from "../components/EditorialTextures";
import { ThreeBullionStack3D } from "../components/ThreeEditorialScenes";
import { CLAMP, FONT_DISPLAY, FONT_MONO, FONT_SANS, STAGE_BOX } from "./tokens";
import { resolveMediaSrc, type StudioBeatSpec, type StudioPalette, type StudioRenderMode } from "./types";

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

/** Template 7: 100-block animated grid (ThreeBullionStack3D in local_3d, crisp 2D dot/waffle grid in cloud_2d). */
export const WaffleGrid3D: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
  renderMode?: StudioRenderMode;
}> = ({ beat, palette, renderMode = "local_3d" }) => {
  const frame = useCurrentFrame();
  const dur = Math.max(30, beat.duration_frames || 130);
  const drift = useOrganicDrift(`sk-waf-${beat.id}`, 3, 2, 0.25);
  const photoSrc = resolveMediaSrc(beat.photo);

  const hasRange = Number.isFinite(beat.stat_from) && Number.isFinite(beat.stat_to);
  const dec = beat.stat_decimals ?? 0;
  const heroStat = hasRange
    ? `${beat.stat_prefix || ""}${interpolate(frame, [0, 32], [Number(beat.stat_from), Number(beat.stat_to)], CLAMP).toFixed(dec)}${beat.stat_suffix || ""}`
    : String(beat.stat_value || "100%");

  const hiCount = Number(beat.waffle_highlight_count || 0);
  const useFactualSplit = hiCount > 0 && hiCount < 100;
  const reveal = interpolate(frame, [0, 36], [0, 100], CLAMP);

  return (
    <StageBox>
      <div style={{ position: "relative", width: "100%", height: "100%" }}>
        {/* Header */}
        <div
          style={{
            position: "absolute",
            top: 6,
            left: 6,
            right: 6,
            display: "flex",
            justifyContent: "space-between",
            alignItems: "flex-start",
            zIndex: 20,
          }}
        >
          <div>
            <TapeStripLabel
              text={(beat.eyebrow || beat.source_credit || "REPORT DATA").slice(0, 30)}
              bg={palette.primary}
              color="#FFFFFF"
              accent={palette.accentBright}
              rotate={-1.2}
            />
            <div
              style={{
                marginTop: 10,
                fontFamily: FONT_DISPLAY,
                fontSize: heroStat.length > 8 ? 108 : 140,
                lineHeight: 0.86,
                color: palette.accentBright,
                textShadow: "0 10px 28px rgba(0,0,0,0.55)",
              }}
            >
              {heroStat}
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 28, fontWeight: 900, color: palette.inkDark, marginTop: 6, maxWidth: 820 }}>
              {beat.headline}
            </div>
          </div>
        </div>

        {/* 3D 10x10 Grid Stage */}
        <div
          style={{
            position: "absolute",
            top: 266,
            left: 0,
            right: 0,
            height: 552,
            zIndex: 10,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          {useFactualSplit || renderMode === "cloud_2d" ? (
            <div
              style={{
                width: 680,
                height: 460,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                transform:
                  renderMode === "cloud_2d"
                    ? `scale(${interpolate(frame, [0, 20], [0.94, 1], CLAMP)})`
                    : `perspective(1100px) rotateX(48deg) rotateZ(${interpolate(frame, [0, dur], [-28, -16], CLAMP)}deg)`,
              }}
            >
              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(10, 46px)",
                  gridTemplateRows: "repeat(10, 36px)",
                  gap: 8,
                  padding: 20,
                  backgroundColor: "rgba(24,20,16,0.92)",
                  border: `3px solid ${palette.accentBright}`,
                  borderRadius: 12,
                  boxShadow: "0 36px 48px rgba(0,0,0,0.62)",
                }}
              >
                {Array.from({ length: 100 }).map((_, i) => {
                  const isHi = i < hiCount;
                  const shown = i <= reveal * 1.15;
                  return (
                    <div
                      key={i}
                      style={{
                        borderRadius: 4,
                        backgroundColor: !shown
                          ? "rgba(255,255,255,0.08)"
                          : isHi
                          ? palette.accentBright
                          : palette.primary,
                        boxShadow: isHi && shown
                          ? `0 6px 0 ${palette.accent}, 0 0 12px ${palette.accentBright}55`
                          : "0 5px 0 rgba(0,0,0,0.45)",
                        transform: shown ? "translateZ(12px)" : "translateZ(0px)",
                      }}
                    />
                  );
                })}
              </div>
            </div>
          ) : (
            <ThreeBullionStack3D width={992} height={552} durationFrames={dur} />
          )}
        </div>

        <div
          style={{
            position: "absolute",
            top: 842,
            left: 24,
            right: 24,
            display: "flex",
            justifyContent: "space-between",
            fontFamily: FONT_MONO,
            fontSize: 14.5,
            fontWeight: 900,
            color: palette.primaryBright,
            zIndex: 16,
          }}
        >
          <span>{String(beat.waffle_caption_left || "100-BLOCK SCALE GRID").toUpperCase()}</span>
          <span>{String(beat.waffle_caption_right || (useFactualSplit ? `${hiCount}% HIGHLIGHTED` : "FULL 100% REPRESENTATION")).toUpperCase()}</span>
        </div>

        {/* Lower Mixed-Media Row */}
        <div
          style={{
            position: "absolute",
            left: 20,
            right: 16,
            bottom: 26,
            height: 416,
            display: "flex",
            alignItems: "flex-end",
            justifyContent: "space-between",
            gap: 28,
            zIndex: 22,
          }}
        >
          {photoSrc && (
            <div style={{ transform: `translate3d(${drift.x * 0.5}px, ${drift.y * 0.5}px, 0)` }}>
              <TornPhotoPrint
                src={photoSrc}
                width={292}
                height={400}
                rotate={-4.5}
                tape
                pin={false}
                seed={61 + beat.id}
                objectPosition={beat.object_position || "50% 42%"}
                filter="contrast(1.06) saturate(1.08)"
              />
            </div>
          )}

          <div
            style={{
              flex: 1,
              display: "flex",
              flexDirection: "column",
              justifyContent: "flex-end",
              gap: 20,
              paddingBottom: 14,
            }}
          >
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 92,
                lineHeight: 0.88,
                color: palette.inkDark,
                textShadow: "0 8px 22px rgba(0,0,0,0.6)",
              }}
            >
              {beat.waffle_sub_number || beat.badge || "100"}{" "}
              <span style={{ color: palette.primaryBright }}>
                {beat.waffle_sub_unit || "UNIT SCALE"}
              </span>
            </div>
            {(beat.waffle_sub_desc || beat.subline) && (
              <div style={{ fontFamily: FONT_SANS, fontSize: 27, fontWeight: 700, color: "#E7E5E4", marginTop: -10 }}>
                {beat.waffle_sub_desc || beat.subline}
              </div>
            )}
          <div style={{ display: "flex", gap: 14, alignItems: "center", flexWrap: "wrap" }}>
              {beat.badge && (
                <TapeStripLabel
                  text={beat.badge.slice(0, 22)}
                  sub={beat.source_credit ? beat.source_credit.slice(0, 24) : undefined}
                  bg={palette.accentBright}
                  color="#141210"
                  accent="#141210"
                  rotate={1.8}
                />
              )}
              {beat.stamp && (
                <DeskStamp
                  label={beat.stamp.slice(0, 14)}
                  color={palette.primaryBright}
                  bg="rgba(6,44,34,0.85)"
                  rotate={-5}
                  delayFrames={4}
                  fontSize={19}
                />
              )}
            </div>
          </div>
        </div>
      </div>
    </StageBox>
  );
};
