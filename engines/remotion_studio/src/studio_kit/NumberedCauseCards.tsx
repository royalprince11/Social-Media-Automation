import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { TapeStripLabel } from "../components/EditorialDeskKit";
import { EditorialPhotoFrame } from "../components/EditorialTextures";
import { CLAMP, FONT_DISPLAY, FONT_MONO, FONT_SANS, STAGE_BOX } from "./tokens";
import { resolveMediaSrc, resolveObjectPosition, type StudioBeatSpec, type StudioPalette } from "./types";

const StageBox: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div style={{ position: "absolute", top: STAGE_BOX.top, bottom: STAGE_BOX.bottom, left: STAGE_BOX.left, right: STAGE_BOX.right, overflow: "hidden" }}>
    {children}
  </div>
);

/** Generic 01 / 02 / 03 staggered cause or step cards over full-bleed dark-scrimmed Ken Burns photo or rich editorial header backdrop. */
export const NumberedCauseCards: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const dur = Math.max(30, beat.duration_frames || 120);
  const photoSrc = resolveMediaSrc(beat.photo);
  const cards = (beat.cause_cards || [])
    .filter((c) => c && String(c.title || "").trim())
    .slice(0, 4);
  const headText = String(beat.headline || "").trim();
  const subText = String(beat.subline || "").trim();
  const bgScale = interpolate(frame, [0, dur], [1.0, 1.07], CLAMP);

  return (
    <StageBox>
      <div
        style={{
          position: "relative",
          width: "100%",
          height: "100%",
          borderRadius: 22,
          overflow: "hidden",
          border: `3px solid ${palette.accent}`,
          boxShadow: "0 26px 64px rgba(0,0,0,0.65)",
          background: `radial-gradient(ellipse at 50% 28%, ${palette.primary}66 0%, ${palette.darkBg} 64%, #07090D 100%)`,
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
            zoomTo={1.15}
            panXFrom={-12}
            panXTo={12}
            borderRadius={0}
            cropMarks
          >
            <div
              style={{
                position: "absolute",
                inset: 0,
                background:
                  "linear-gradient(180deg, rgba(8,10,14,0.80) 0%, rgba(8,10,14,0.44) 38%, rgba(8,10,14,0.80) 70%, rgba(8,10,14,0.95) 100%)",
              }}
            />
          </EditorialPhotoFrame>
        ) : (
          <div
            style={{
              position: "absolute",
              inset: 0,
              transform: `scale(${bgScale})`,
              backgroundImage:
                `linear-gradient(rgba(255,248,230,0.055) 1px, transparent 1px), ` +
                `linear-gradient(90deg, rgba(255,248,230,0.055) 1px, transparent 1px)`,
              backgroundSize: "52px 52px",
            }}
          >
            <div
              style={{
                position: "absolute",
                top: 0,
                left: 0,
                right: 0,
                height: "44%",
                background: `linear-gradient(160deg, ${palette.primary}55 0%, rgba(12,16,24,0.18) 65%, transparent 100%)`,
              }}
            />
            <div
              style={{
                position: "absolute",
                right: -18,
                top: 64,
                fontFamily: FONT_DISPLAY,
                fontSize: 280,
                lineHeight: 0.85,
                color: "rgba(255,255,255,0.05)",
                pointerEvents: "none",
              }}
            >
              {String(beat.stat_value || `0${cards.length || 3}`).slice(0, 6)}
            </div>
          </div>
        )}

        <div
          style={{
            position: "relative",
            zIndex: 10,
            width: "100%",
            height: "100%",
            padding: "40px 36px 40px 36px",
            boxSizing: "border-box",
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            gap: 34,
          }}
        >
          {/* Balanced Editorial Header */}
          <div
            style={{
              backgroundColor: "rgba(10,14,22,0.72)",
              borderTop: `4px solid ${palette.accentBright}`,
              borderBottom: "2px solid rgba(255,255,255,0.16)",
              padding: "24px 26px",
              borderRadius: 14,
              backdropFilter: "blur(2px)",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
              {beat.eyebrow ? (
                <TapeStripLabel text={beat.eyebrow.slice(0, 28)} bg={palette.accentBright} color="#111318" accent="#111318" rotate={-1.2} />
              ) : <span />}
              {(beat.photo_credit || beat.source_credit) && (
                <span style={{ fontFamily: FONT_MONO, fontSize: 13.5, fontWeight: 900, color: "#E2E8F0", backgroundColor: "rgba(0,0,0,0.68)", padding: "5px 12px", borderRadius: 4 }}>
                  {String(beat.photo_credit || beat.source_credit).slice(0, 22).toUpperCase()}
                </span>
              )}
            </div>
            <div
              style={{
                marginTop: 18,
                fontFamily: palette.fontDisplay || FONT_DISPLAY,
                fontSize: headText.length > 26 ? 68 : 88,
                lineHeight: 0.94,
                color: palette.inkDark,
                textShadow: "0 12px 30px rgba(0,0,0,0.85)",
                textTransform: "uppercase",
                overflowWrap: "break-word",
              }}
            >
              {headText}
            </div>
            {subText && (
              <div
                style={{
                  marginTop: 14,
                  fontFamily: FONT_SANS,
                  fontSize: 27,
                  fontWeight: 700,
                  color: palette.accentBright,
                  lineHeight: 1.25,
                }}
              >
                {subText}
              </div>
            )}
          </div>

          {/* Vertically Centered / Balanced Numbered Cause Cards */}
          <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>
            {cards.map((c, idx) => {
              const slide = interpolate(frame, [idx * 6, idx * 6 + 14], [24, 0], CLAMP);
              const col = c.color || (idx % 3 === 0 ? palette.crimson : idx % 3 === 1 ? palette.accentBright : palette.primaryBright);
              return (
                <div
                  key={`${c.title}-${idx}`}
                  style={{
                    transform: `translateX(${slide}px)`,
                    backgroundColor: "rgba(15,20,27,0.92)",
                    border: "2px solid rgba(148,163,184,0.34)",
                    borderLeft: `12px solid ${col}`,
                    borderRadius: 14,
                    padding: "28px 30px",
                    display: "flex",
                    alignItems: "center",
                    gap: 24,
                    boxShadow: "0 16px 38px rgba(0,0,0,0.58)",
                  }}
                >
                  <span style={{ fontFamily: FONT_DISPLAY, fontSize: 64, color: col, lineHeight: 1, flexShrink: 0 }}>
                    {String(c.code || `0${idx + 1}`).slice(0, 3)}
                  </span>
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontFamily: FONT_DISPLAY, fontSize: 40, color: "#FFFFFF", lineHeight: 1.02, overflowWrap: "break-word" }}>
                      {String(c.title).toUpperCase()}
                    </div>
                    {c.desc && (
                      <div style={{ fontFamily: FONT_SANS, fontSize: 24, fontWeight: 600, color: "#E2E8F0", marginTop: 6, lineHeight: 1.28 }}>
                        {String(c.desc)}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </StageBox>
  );
};
