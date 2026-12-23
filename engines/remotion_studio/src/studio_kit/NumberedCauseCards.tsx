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

/** Generic 01 / 02 / 03 staggered cause or step cards over subtle Ken Burns photo or textured backdrop. */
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
          background: `radial-gradient(ellipse at 50% 25%, ${palette.primary}55 0%, ${palette.darkBg} 68%, #07090D 100%)`,
        }}
      >
        {photoSrc && (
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
                  "linear-gradient(180deg, rgba(8,10,14,0.90) 0%, rgba(8,10,14,0.34) 38%, rgba(8,10,14,0.90) 68%, rgba(8,10,14,0.97) 100%)",
              }}
            />
          </EditorialPhotoFrame>
        )}

        <div style={{ position: "absolute", top: 34, left: 34, right: 34 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
            {beat.eyebrow ? (
              <TapeStripLabel text={beat.eyebrow.slice(0, 28)} bg={palette.accentBright} color="#111318" accent="#111318" rotate={-1.4} />
            ) : <span />}
            {(beat.photo_credit || beat.source_credit) && (
              <span style={{ fontFamily: FONT_MONO, fontSize: 13.5, fontWeight: 900, color: "#E2E8F0", backgroundColor: "rgba(0,0,0,0.68)", padding: "5px 12px", borderRadius: 4 }}>
                {String(beat.photo_credit || beat.source_credit).slice(0, 20).toUpperCase()}
              </span>
            )}
          </div>
          <div
            style={{
              marginTop: 18,
              fontFamily: palette.fontDisplay || FONT_DISPLAY,
              fontSize: headText.length > 26 ? 68 : 88,
              lineHeight: 0.92,
              color: palette.inkDark,
              textShadow: "0 12px 30px rgba(0,0,0,0.85)",
              textTransform: "uppercase",
              overflowWrap: "break-word",
            }}
          >
            {headText}
          </div>
        </div>

        <div style={{ position: "absolute", left: 34, right: 34, bottom: 42, display: "flex", flexDirection: "column", gap: 18 }}>
          {cards.map((c, idx) => {
            const slide = interpolate(frame, [idx * 6, idx * 6 + 14], [24, 0], CLAMP);
            const col = c.color || (idx % 3 === 0 ? palette.crimson : idx % 3 === 1 ? palette.accentBright : palette.primaryBright);
            return (
              <div
                key={`${c.title}-${idx}`}
                style={{
                  transform: `translateX(${slide}px)`,
                  backgroundColor: "rgba(15,20,27,0.94)",
                  border: "2px solid rgba(148,163,184,0.32)",
                  borderLeft: `10px solid ${col}`,
                  borderRadius: 12,
                  padding: "20px 26px",
                  display: "flex",
                  alignItems: "center",
                  gap: 22,
                  boxShadow: "0 14px 34px rgba(0,0,0,0.55)",
                }}
              >
                <span style={{ fontFamily: FONT_DISPLAY, fontSize: 54, color: col, lineHeight: 1, flexShrink: 0 }}>
                  {String(c.code || `0${idx + 1}`).slice(0, 3)}
                </span>
                <div style={{ minWidth: 0 }}>
                  <div style={{ fontFamily: FONT_DISPLAY, fontSize: 36, color: "#FFFFFF", lineHeight: 1.0, overflowWrap: "break-word" }}>
                    {String(c.title).toUpperCase()}
                  </div>
                  {c.desc && (
                    <div style={{ fontFamily: FONT_SANS, fontSize: 22, fontWeight: 600, color: "#CBD5E1", marginTop: 4 }}>
                      {String(c.desc)}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </StageBox>
  );
};
