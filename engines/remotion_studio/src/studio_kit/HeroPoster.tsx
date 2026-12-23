import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import {
  DeskStamp,
  InkAnnotation,
  TapeStripLabel,
} from "../components/EditorialDeskKit";
import { EditorialPhotoFrame, useOrganicDrift } from "../components/EditorialTextures";
import { CLAMP, FONT_DISPLAY, FONT_MONO, FONT_SANS, STAGE_BOX } from "./tokens";
import { resolveMediaSrc, type StudioBeatSpec, type StudioPalette } from "./types";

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

/** Template 1: Bold poster title + accent card + hand-drawn circle/arrow (UPI-Canada Beat 01 craft). */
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
  const cardTilt = interpolate(frame, [0, dur], [-4.5, 1.5], CLAMP);
  const photoSrc = resolveMediaSrc(beat.photo);

  const headline = String(beat.headline || "KEY UPDATE");
  const accentWord = String(beat.accent_word || "").trim();
  const parts = accentWord && headline.toLowerCase().includes(accentWord.toLowerCase())
    ? headline.split(new RegExp(`(${accentWord.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})`, "i"))
    : [headline];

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
            objectPosition={beat.object_position || "50% 40%"}
            grade="cinema_rich"
            halftoneOpacity={0.16}
            zoomFrom={1.05}
            zoomTo={1.17}
            panXFrom={-10}
            panXTo={10}
            borderRadius={0}
            cropMarks
          >
            <div
              style={{
                position: "absolute",
                inset: 0,
                background:
                  "linear-gradient(180deg, rgba(16,14,12,0.86) 0%, rgba(16,14,12,0.34) 44%, rgba(6,24,20,0.88) 100%)",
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
            <div
              style={{
                position: "absolute",
                right: -36,
                bottom: 220,
                fontFamily: FONT_DISPLAY,
                fontSize: 280,
                lineHeight: 0.85,
                color: "rgba(255,255,255,0.06)",
                pointerEvents: "none",
              }}
            >
              {(beat.stat_value || "BRIEF").slice(0, 6)}
            </div>
          </div>
        )}

        {/* Hand-drawn red ink circle + amber pointer arrow */}
        <InkAnnotation
          kind="circle"
          width={420}
          height={290}
          color="#EF4444"
          strokeWidth={8}
          delayFrames={2}
          drawFrames={18}
          seed={11 + beat.id}
          style={{ left: 96, top: 536, zIndex: 14 }}
        />
        <InkAnnotation
          kind="arrow"
          width={150}
          height={120}
          color={palette.accentBright}
          strokeWidth={7}
          delayFrames={8}
          drawFrames={16}
          seed={17 + beat.id}
          style={{ left: 492, top: 500, transform: "rotate(116deg)", zIndex: 14 }}
        />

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
            <TapeStripLabel
              text={(beat.eyebrow || "BREAKING REPORT").slice(0, 30)}
              bg={palette.accentBright}
              color="#141210"
              accent="#141210"
              rotate={-1.5}
            />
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
              fontSize: headline.length > 26 ? 86 : 108,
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
                textShadow: "0 4px 16px rgba(0,0,0,0.85)",
                maxWidth: 820,
              }}
            >
              {beat.subline}
            </div>
          )}
        </div>

        {/* Tilted tactile accent callout card in lower half */}
        <div
          style={{
            position: "absolute",
            left: "50%",
            marginLeft: -370,
            bottom: 186,
            width: 740,
            zIndex: 16,
            transform: `rotate(${cardTilt}deg) translate3d(${drift.x * 0.4}px, ${drift.y * 0.6}px, 0)`,
            background: `linear-gradient(135deg, ${palette.primary}EE 0%, #0D1614F2 100%)`,
            border: `2.5px solid ${palette.accentBright}`,
            borderRadius: 22,
            padding: "28px 34px",
            boxShadow: "0 26px 56px rgba(0,0,0,0.58)",
          }}
        >
          <div
            style={{
              fontFamily: FONT_MONO,
              fontSize: 16,
              fontWeight: 900,
              color: palette.primaryBright,
              letterSpacing: "0.14em",
            }}
          >
            {String(beat.stat_label || beat.badge || "KEY TAKEAWAY").toUpperCase()}
          </div>
          <div
            style={{
              marginTop: 8,
              fontFamily: FONT_DISPLAY,
              fontSize: 82,
              lineHeight: 0.92,
              color: "#FFFFFF",
            }}
          >
            {String(beat.stat_value || beat.badge || "WATCH NOW").slice(0, 18)}
          </div>
        </div>

        {/* Bottom tape & rubber stamp */}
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
          <TapeStripLabel
            text={String(beat.source_credit || beat.eyebrow || "EDITORIAL BRIEF").slice(0, 26)}
            sub={beat.subline ? beat.subline.slice(0, 28) : undefined}
            bg="#FAF2DC"
            color="#141210"
            accent={palette.primary}
            rotate={-2}
          />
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
