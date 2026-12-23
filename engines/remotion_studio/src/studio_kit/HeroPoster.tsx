import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import {
  DeskStamp,
  InkAnnotation,
  TapeStripLabel,
} from "../components/EditorialDeskKit";
import { EditorialPhotoFrame, useOrganicDrift } from "../components/EditorialTextures";
import { CLAMP, FONT_DISPLAY, FONT_MONO, FONT_SANS, STAGE_BOX } from "./tokens";
import { normalizeStatString, resolveMediaSrc, resolveObjectPosition, type StudioBeatSpec, type StudioPalette } from "./types";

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

/** Template 1: Bold poster title + optional graphic card + opt-in graphic annotations (never over faces). */
export const HeroPoster: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(24, beat.duration_frames || 120);
  const drift = useOrganicDrift(`sk-hero-${beat.id}`, 4, 3, 0.3);
  const slam = spring({ frame, fps, config: { damping: 14, stiffness: 200 } });
  const titleScale = interpolate(slam, [0, 1], [1.08, 1], CLAMP);
  const cardTilt = interpolate(frame, [0, dur], [-3.2, 1.2], CLAMP);
  const photoSrc = resolveMediaSrc(beat.photo);

  const headline = String(beat.headline || "").trim();
  const accentWord = String(beat.accent_word || "").trim();
  const parts =
    accentWord && headline.toLowerCase().includes(accentWord.toLowerCase())
      ? headline.split(
          new RegExp(`(${accentWord.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})`, "i")
        )
      : [headline];

  const rawStatVal = normalizeStatString(beat.stat_value);
  const statLabel = String(beat.stat_label || "").trim();
  const isShortUnit =
    Boolean(rawStatVal && statLabel) &&
    statLabel.split(/\s+/).length <= 2 &&
    statLabel.length <= 14 &&
    !rawStatVal.toLowerCase().includes(statLabel.toLowerCase());
  const statVal = isShortUnit ? `${rawStatVal} ${statLabel}` : rawStatVal;
  const pillEyebrow = isShortUnit ? "" : statLabel;
  const showStatCard = Boolean(statVal || pillEyebrow);
  // Pointer annotations are ONLY allowed when explicitly requested AND targeting a graphic card (never over a photo/face)
  const allowGraphicAnnotations = Boolean(beat.show_annotations && !photoSrc && showStatCard);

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
          background: `radial-gradient(ellipse at 70% 24%, ${palette.primary}66 0%, ${palette.darkBg} 64%, #09090B 100%)`,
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
            zoomFrom={1.03}
            zoomTo={1.17}
            panXFrom={-16}
            panXTo={16}
            borderRadius={0}
            cropMarks
          >
            <div
              style={{
                position: "absolute",
                inset: 0,
                background:
                  "linear-gradient(180deg, rgba(16,14,12,0.84) 0%, rgba(16,14,12,0.18) 46%, rgba(6,24,20,0.86) 100%)",
              }}
            />
          </EditorialPhotoFrame>
        ) : (
          <div
            style={{
              position: "absolute",
              inset: 0,
              backgroundImage:
                "linear-gradient(rgba(255,248,230,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(255,248,230,0.06) 1px, transparent 1px)",
              backgroundSize: "54px 54px",
            }}
          >
            {statVal && (
              <div
                style={{
                  position: "absolute",
                  right: -24,
                  bottom: 240,
                  fontFamily: FONT_DISPLAY,
                  fontSize: 250,
                  lineHeight: 0.85,
                  color: "rgba(255,255,255,0.06)",
                  pointerEvents: "none",
                }}
              >
                {statVal.slice(0, 6)}
              </div>
            )}
          </div>
        )}

        {/* Giant kinetic poster title */}
        <div
          style={{
            position: "absolute",
            top: 38,
            left: 34,
            right: 34,
            zIndex: 18,
            transform: `translate3d(${drift.x * 0.5}px, ${drift.y * 0.5}px, 0) scale(${titleScale})`,
            transformOrigin: "left top",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12 }}>
            {beat.eyebrow ? (
              <TapeStripLabel
                text={beat.eyebrow.slice(0, 30)}
                bg={palette.accentBright}
                color="#141210"
                accent="#141210"
                rotate={-1.5}
              />
            ) : (
              <span />
            )}
            {(beat.photo_credit || beat.source_credit) && (
              <span
                style={{
                  fontFamily: FONT_MONO,
                  fontSize: 13.5,
                  fontWeight: 900,
                  color: "rgba(255,255,255,0.88)",
                  backgroundColor: "rgba(0,0,0,0.58)",
                  padding: "5px 12px",
                  borderRadius: 4,
                  flexShrink: 0,
                }}
              >
                {String(beat.photo_credit || beat.source_credit).slice(0, 22).toUpperCase()}
              </span>
            )}
          </div>

          <div
            style={{
              marginTop: 22,
              fontFamily: FONT_DISPLAY,
              fontSize: headline.length > 26 ? 84 : 106,
              lineHeight: 0.92,
              color: palette.inkDark,
              textShadow: "0 14px 36px rgba(0,0,0,0.72)",
              letterSpacing: "0.01em",
              textTransform: "uppercase",
            }}
          >
            {parts.map((pt, i) => {
              const isAcc =
                accentWord && pt.toLowerCase() === accentWord.toLowerCase();
              return (
                <span key={i} style={{ color: isAcc ? palette.primaryBright : undefined }}>
                  {pt}
                </span>
              );
            })}
          </div>
          {beat.subline && (
            <div
              style={{
                marginTop: 18,
                fontFamily: FONT_SANS,
                fontSize: 30,
                fontWeight: 700,
                color: palette.accentBright,
                textShadow: "0 4px 16px rgba(0,0,0,0.88)",
                maxWidth: 840,
              }}
            >
              {beat.subline}
            </div>
          )}
        </div>

        {/* Tilted tactile accent card — fit-content badge joining number + unit cleanly */}
        {showStatCard && (
          <div
            style={{
              position: "absolute",
              left: 34,
              right: 34,
              bottom: 182,
              zIndex: 16,
              display: "flex",
              justifyContent: "center",
              pointerEvents: "none",
            }}
          >
            <div
              style={{
                position: "relative",
                width: "fit-content",
                minWidth: 260,
                maxWidth: 860,
                transform: `rotate(${cardTilt}deg) translate3d(${drift.x * 0.4}px, ${drift.y * 0.6}px, 0)`,
                background: `linear-gradient(135deg, ${palette.primary}EE 0%, #0D1614F2 100%)`,
                border: `2.5px solid ${palette.accentBright}`,
                borderRadius: 22,
                padding: "24px 38px",
                boxShadow: "0 26px 56px rgba(0,0,0,0.58)",
                textAlign: "center",
              }}
            >
              {pillEyebrow && (
                <div
                  style={{
                    fontFamily: FONT_MONO,
                    fontSize: 16,
                    fontWeight: 900,
                    color: palette.primaryBright,
                    letterSpacing: "0.14em",
                    marginBottom: statVal ? 8 : 0,
                  }}
                >
                  {pillEyebrow.toUpperCase()}
                </div>
              )}
              {statVal && (
                <div
                  style={{
                    fontFamily: FONT_DISPLAY,
                    fontSize: statVal.length > 14 ? 58 : statVal.length > 10 ? 68 : 84,
                    lineHeight: 0.94,
                    color: "#FFFFFF",
                    whiteSpace: "nowrap",
                  }}
                >
                  {statVal.slice(0, 26)}
                </div>
              )}
              {allowGraphicAnnotations && (
                <InkAnnotation
                  kind="underline"
                  width={260}
                  height={20}
                  color={palette.accentBright}
                  strokeWidth={6}
                  delayFrames={6}
                  drawFrames={16}
                  seed={19 + beat.id}
                  style={{ left: "50%", marginLeft: -130, bottom: -14 }}
                />
              )}
            </div>
          </div>
        )}

        {/* Bottom tape & rubber stamp (real source/stamp only) */}
        <div
          style={{
            position: "absolute",
            left: 34,
            right: 34,
            bottom: 30,
            zIndex: 22,
            display: "flex",
            justifyContent: "space-between",
            alignItems: "flex-end",
          }}
        >
          {beat.source_credit ? (
            <TapeStripLabel
              text={beat.source_credit.slice(0, 26)}
              sub={beat.badge ? beat.badge.slice(0, 26) : undefined}
              bg="#FAF2DC"
              color="#141210"
              accent={palette.primary}
              rotate={-2}
            />
          ) : (
            <span />
          )}
          {beat.stamp && (
            <DeskStamp
              label={beat.stamp.slice(0, 18)}
              color={palette.accentBright}
              bg="rgba(16,14,12,0.82)"
              rotate={5}
              delayFrames={8}
              fontSize={18}
            />
          )}
        </div>
      </div>
    </StageBox>
  );
};
