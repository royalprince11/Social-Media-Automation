import React from "react";
import { OffthreadVideo } from "remotion";
import { TapeStripLabel } from "../components/EditorialDeskKit";
import { HeroPoster } from "./HeroPoster";
import { FONT_DISPLAY, FONT_MONO, FONT_SANS, STAGE_BOX } from "./tokens";
import { resolveMediaSrc, type StudioBeatSpec, type StudioPalette } from "./types";

const StageBox: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div style={{ position: "absolute", top: STAGE_BOX.top, bottom: STAGE_BOX.bottom, left: STAGE_BOX.left, right: STAGE_BOX.right, overflow: "hidden" }}>
    {children}
  </div>
);

/**
 * Plays a trimmed 4-6s local MP4/WebM B-roll clip muted, with cover framing, dark scrim,
 * headline overlay, and clean source credit pill. Falls back cleanly to HeroPoster if missing.
 */
export const VideoClipBeat: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const videoSrc = resolveMediaSrc(beat.video_src);
  if (!videoSrc) {
    return <HeroPoster beat={beat} palette={palette} />;
  }
  const headText = String(beat.headline || "").trim();

  return (
    <StageBox>
      <div
        style={{
          position: "relative",
          width: "100%",
          height: "100%",
          borderRadius: 24,
          overflow: "hidden",
          border: `3px solid ${palette.accent}`,
          boxShadow: "0 28px 64px rgba(0,0,0,0.58)",
          backgroundColor: palette.darkBg,
        }}
      >
        <OffthreadVideo
          src={videoSrc}
          muted
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            display: "block",
          }}
        />
        <div
          style={{
            position: "absolute",
            inset: 0,
            background:
              "linear-gradient(180deg, rgba(8,10,14,0.82) 0%, rgba(8,10,14,0.14) 38%, rgba(8,10,14,0.18) 64%, rgba(8,10,14,0.88) 100%)",
            pointerEvents: "none",
          }}
        />

        <div style={{ position: "absolute", top: 34, left: 34, right: 34 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
            {beat.eyebrow ? (
              <TapeStripLabel text={beat.eyebrow.slice(0, 26)} bg={palette.accentBright} color="#111318" accent="#111318" rotate={-1.2} />
            ) : <span />}
            <span
              style={{
                fontFamily: FONT_MONO,
                fontSize: 13.5,
                fontWeight: 900,
                color: "#FFFFFF",
                backgroundColor: "rgba(0,0,0,0.68)",
                border: `1.5px solid ${palette.primaryBright}`,
                padding: "5px 12px",
                borderRadius: 99,
              }}
            >
              FOOTAGE · {String(beat.clip_credit || beat.source_credit || "ARCHIVE").slice(0, 18).toUpperCase()}
            </span>
          </div>

          {headText && (
            <div
              style={{
                marginTop: 18,
                fontFamily: palette.fontDisplay || FONT_DISPLAY,
                fontSize: headText.length > 26 ? 68 : 88,
                lineHeight: 0.92,
                color: "#FFFFFF",
                textShadow: "0 12px 32px rgba(0,0,0,0.86)",
                textTransform: "uppercase",
                overflowWrap: "break-word",
              }}
            >
              {headText}
            </div>
          )}
        </div>

        {(beat.subline || beat.stat_value) && (
          <div
            style={{
              position: "absolute",
              left: 34,
              right: 34,
              bottom: 36,
              backgroundColor: "rgba(10,14,20,0.86)",
              borderLeft: `8px solid ${palette.primaryBright}`,
              borderRadius: 12,
              padding: "18px 24px",
              display: "flex",
              alignItems: "baseline",
              justifyContent: "space-between",
              gap: 16,
            }}
          >
            {beat.subline && (
              <div style={{ fontFamily: FONT_SANS, fontSize: 27, fontWeight: 800, color: "#F8FAFC", lineHeight: 1.25 }}>
                {beat.subline}
              </div>
            )}
            {beat.stat_value && (
              <span style={{ fontFamily: FONT_DISPLAY, fontSize: 52, color: palette.accentBright, flexShrink: 0 }}>
                {beat.stat_value}
              </span>
            )}
          </div>
        )}
      </div>
    </StageBox>
  );
};
