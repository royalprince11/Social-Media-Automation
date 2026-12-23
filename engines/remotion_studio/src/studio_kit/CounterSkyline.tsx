import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { InkAnnotation, TapeStripLabel } from "../components/EditorialDeskKit";
import { EditorialPhotoFrame, useOrganicDrift } from "../components/EditorialTextures";
import { CLAMP, FONT_DISPLAY, FONT_MONO, FONT_SANS, STAGE_BOX } from "./tokens";
import { formatStatWithUnit, normalizeStatString, resolveMediaSrc, resolveObjectPosition, type StudioBeatSpec, type StudioPalette } from "./types";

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

/** Template 6: Full-bleed background photo + rolling dual counters + subtle accent particles. */
export const CounterSkyline: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const dur = Math.max(30, beat.duration_frames || 120);
  const drift = useOrganicDrift(`sk-cnt-${beat.id}`, 3, 2.5, 0.25);
  const photoSrc = resolveMediaSrc(beat.photo);

  const hasRange1 = Number.isFinite(beat.stat_from) && Number.isFinite(beat.stat_to);
  const dec1 = beat.stat_decimals ?? 0;
  const val1 = hasRange1
    ? formatStatWithUnit(
        interpolate(frame, [0, 34], [Number(beat.stat_from), Number(beat.stat_to)], CLAMP),
        dec1,
        beat.stat_prefix || "",
        beat.stat_suffix || ""
      )
    : normalizeStatString(beat.stat_value);

  const hasRange2 = Number.isFinite(beat.secondary_stat_from) && Number.isFinite(beat.secondary_stat_to);
  const val2 = hasRange2
    ? formatStatWithUnit(
        Math.round(interpolate(frame, [0, 36], [Number(beat.secondary_stat_from), Number(beat.secondary_stat_to)], CLAMP)),
        0,
        beat.secondary_stat_prefix || "",
        beat.secondary_stat_suffix || ""
      )
    : "";

  const particles = Array.from({ length: 14 }).map((_, i) => ({
    left: ((i * 73) % 92) + 4,
    baseTop: ((i * 59) % 82) + 8,
    size: 4 + (i % 4) * 2.5,
    speed: 0.4 + (i % 5) * 0.16,
  }));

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
          boxShadow: "0 28px 64px rgba(0,0,0,0.52)",
          background: `radial-gradient(ellipse at 50% 42%, ${palette.primary}55 0%, ${palette.darkBg} 72%, #070A0F 100%)`,
        }}
      >
        {photoSrc ? (
          <EditorialPhotoFrame
            src={photoSrc}
            durationFrames={dur}
            objectPosition={resolveObjectPosition(beat, "50% 35%")}
            photoAspect={beat.photo_aspect}
            grade="cinema_rich"
            halftoneOpacity={0.14}
            zoomFrom={1.04}
            zoomTo={1.16}
            panXFrom={-14}
            panXTo={14}
            borderRadius={0}
            cropMarks
          >
            <div
              style={{
                position: "absolute",
                inset: 0,
                background:
                  "linear-gradient(180deg, rgba(12,14,18,0.82) 0%, rgba(12,14,18,0.22) 38%, rgba(6,24,20,0.62) 66%, rgba(8,14,18,0.92) 100%)",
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
              backgroundSize: "64px 64px",
            }}
          />
        )}

        {/* Subtle ambient accent particles */}
        {particles.map((pt, i) => (
          <div
            key={i}
            style={{
              position: "absolute",
              left: `${pt.left}%`,
              top: `${((pt.baseTop - frame * pt.speed * 0.14) % 96 + 96) % 96}%`,
              width: pt.size,
              height: pt.size,
              borderRadius: 99,
              backgroundColor: i % 2 === 0 ? palette.primaryBright : palette.accentBright,
              opacity: 0.28 + Math.sin(frame * 0.08 + i) * 0.14,
              pointerEvents: "none",
            }}
          />
        ))}

        {/* Top Editorial Title */}
        <div
          style={{
            position: "absolute",
            top: 38,
            left: 36,
            right: 36,
            transform: `translate3d(${drift.x * 0.4}px, 0, 0)`,
          }}
        >
          <TapeStripLabel
            text={(beat.eyebrow || "SCALE BY THE NUMBERS").slice(0, 28)}
            bg={palette.accentBright}
            color="#141210"
            accent="#141210"
            rotate={-1.5}
          />
          <div
            style={{
              marginTop: 14,
              fontFamily: FONT_DISPLAY,
              fontSize: beat.headline.length > 26 ? 82 : 98,
              lineHeight: 0.90,
              color: palette.inkDark,
              textShadow: "0 12px 30px rgba(0,0,0,0.68)",
              textTransform: "uppercase",
            }}
          >
            {beat.headline}
          </div>
        </div>

        {/* Hand-drawn brackets only when a real photo backdrop exists (no orphan overlays on empty grids) */}
        {photoSrc && val1 && (
          <>
            <InkAnnotation kind="bracket_left" width={36} height={190} color={palette.primaryBright} strokeWidth={5} delayFrames={0} drawFrames={16} seed={71 + beat.id} style={{ left: 32, top: 690 }} />
            <InkAnnotation kind="arrow" width={160} height={120} color={palette.accentBright} strokeWidth={5} delayFrames={4} drawFrames={16} seed={72 + beat.id} style={{ left: 320, top: 530 }} />
          </>
        )}

        {/* Rolling Counter Figures directly on dusk backdrop */}
        <div
          style={{
            position: "absolute",
            left: photoSrc ? 74 : 44,
            right: 38,
            bottom: 148,
            display: "flex",
            flexDirection: "column",
            gap: 36,
          }}
        >
          {val1 ? (
            <div>
              <div style={{ fontFamily: FONT_MONO, fontSize: 17, fontWeight: 900, color: palette.primaryBright, letterSpacing: "0.14em" }}>
                {String(beat.stat_label || "KEY FIGURE").toUpperCase()}
              </div>
              <div style={{ display: "flex", alignItems: "baseline", gap: 18, flexWrap: "wrap" }}>
                <span
                  style={{
                    fontFamily: FONT_DISPLAY,
                    fontSize: val1.length > 9 ? 112 : 152,
                    lineHeight: 0.86,
                    color: "#FFFFFF",
                    textShadow: "0 12px 34px rgba(0,0,0,0.72)",
                  }}
                >
                  {val1}
                </span>
                {beat.subline && (
                  <span style={{ fontFamily: FONT_SANS, fontSize: 28, fontWeight: 900, color: palette.accentBright }}>
                    {beat.subline}
                  </span>
                )}
              </div>
            </div>
          ) : (
            beat.subline && (
              <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 800, lineHeight: 1.28, color: "#F8FAFC", textShadow: "0 8px 24px rgba(0,0,0,0.72)" }}>
                {beat.subline}
              </div>
            )
          )}

          {val2 && (
            <div style={{ borderTop: "2.5px dashed rgba(250,245,232,0.34)", paddingTop: 26 }}>
              <div style={{ fontFamily: FONT_MONO, fontSize: 17, fontWeight: 900, color: palette.accentBright, letterSpacing: "0.14em" }}>
                {String(beat.secondary_stat_label || "COMPARISON").toUpperCase()}
              </div>
              <div style={{ display: "flex", alignItems: "baseline", gap: 16 }}>
                <span
                  style={{
                    fontFamily: FONT_DISPLAY,
                    fontSize: 108,
                    lineHeight: 0.88,
                    color: palette.primaryBright,
                    textShadow: "0 12px 34px rgba(0,0,0,0.72)",
                  }}
                >
                  {val2}
                </span>
              </div>
            </div>
          )}
        </div>

        {/* Bottom attribution strip */}
        {(beat.badge || beat.photo_credit || beat.source_credit) && (
          <div
            style={{
              position: "absolute",
              left: 36,
              right: 36,
              bottom: 32,
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
            }}
          >
            {beat.badge ? (
              <TapeStripLabel
                text={beat.badge.slice(0, 24)}
                bg="#FAF2DC"
                color="#141210"
                accent={palette.accent}
                rotate={-1.4}
              />
            ) : (
              <span />
            )}
            {(beat.photo_credit || beat.source_credit) && (
              <span
                style={{
                  backgroundColor: "rgba(10,12,14,0.78)",
                  color: "#E2E8F0",
                  fontFamily: FONT_MONO,
                  fontSize: 13,
                  fontWeight: 800,
                  padding: "5px 12px",
                  borderRadius: 4,
                }}
              >
                {String(beat.photo_credit || beat.source_credit).slice(0, 24).toUpperCase()}
              </span>
            )}
          </div>
        )}
      </div>
    </StageBox>
  );
};
