import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { DeskStamp, TapeStripLabel } from "../components/EditorialDeskKit";
import { EditorialPhotoFrame } from "../components/EditorialTextures";
import { CLAMP, FONT_DISPLAY, FONT_MONO, FONT_SANS, STAGE_BOX } from "./tokens";
import { resolveMediaSrc, resolveObjectPosition, type StudioBeatSpec, type StudioPalette } from "./types";

const StageBox: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div style={{ position: "absolute", top: STAGE_BOX.top, bottom: STAGE_BOX.bottom, left: STAGE_BOX.left, right: STAGE_BOX.right, overflow: "hidden" }}>
    {children}
  </div>
);

/** Generic Accountability / Verdict / Probe Stack over full-bleed dark-scrimmed Ken Burns photo or textured editorial backdrop. */
export const AccountabilityStack: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const dur = Math.max(30, beat.duration_frames || 120);
  const photoSrc = resolveMediaSrc(beat.photo);
  const headText = String(beat.headline || "").trim();
  const verdictVal = String(beat.verdict_value || beat.stat_value || "").trim();
  const bgScale = interpolate(frame, [0, dur], [1.0, 1.06], CLAMP);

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
          background: `radial-gradient(ellipse at 50% 24%, ${palette.primary}55 0%, ${palette.darkBg} 64%, #090C12 100%)`,
          boxShadow: "0 28px 66px rgba(0,0,0,0.68)",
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
            zoomTo={1.14}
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
                  "linear-gradient(180deg, rgba(8,10,14,0.82) 0%, rgba(8,10,14,0.56) 45%, rgba(8,10,14,0.92) 100%)",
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
                "linear-gradient(rgba(255,248,230,0.05) 1px, transparent 1px), " +
                "linear-gradient(90deg, rgba(255,248,230,0.05) 1px, transparent 1px)",
              backgroundSize: "52px 52px",
            }}
          >
            <div
              style={{
                position: "absolute",
                top: 0,
                left: 0,
                right: 0,
                height: "42%",
                background: `linear-gradient(160deg, ${palette.primary}4D 0%, transparent 72%)`,
              }}
            />
          </div>
        )}

        <div
          style={{
            position: "relative",
            zIndex: 10,
            width: "100%",
            height: "100%",
            padding: "38px 38px",
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            gap: 28,
            boxSizing: "border-box",
          }}
        >
          <div
            style={{
              backgroundColor: "rgba(10,14,22,0.74)",
              borderTop: `4px solid ${palette.accentBright}`,
              borderBottom: "2px solid rgba(255,255,255,0.16)",
              borderRadius: 14,
              padding: "22px 26px",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
              {beat.eyebrow ? (
                <TapeStripLabel text={beat.eyebrow.slice(0, 28)} bg={palette.primary} color="#FFFFFF" accent={palette.accentBright} rotate={-1.2} />
              ) : <span />}
              {beat.stamp && (
                <DeskStamp label={beat.stamp.slice(0, 16)} color={palette.accentBright} bg="rgba(16,14,12,0.88)" rotate={5} delayFrames={4} fontSize={20} />
              )}
            </div>
            <div
              style={{
                marginTop: 18,
                fontFamily: palette.fontDisplay || FONT_DISPLAY,
                fontSize: headText.length > 24 ? 66 : 80,
                lineHeight: 0.94,
                color: palette.inkDark,
                textTransform: "uppercase",
                overflowWrap: "break-word",
                textShadow: "0 10px 26px rgba(0,0,0,0.8)",
              }}
            >
              {headText}
            </div>
          </div>

          {/* Verdict / Primary Stat Card */}
          {verdictVal && (
            <div
              style={{
                backgroundColor: "rgba(18,22,30,0.92)",
                border: `2.5px solid ${palette.primaryBright}`,
                borderRadius: 16,
                padding: "30px 34px",
                boxShadow: "0 18px 42px rgba(0,0,0,0.52)",
              }}
            >
              {beat.verdict_label && (
                <div style={{ fontFamily: FONT_MONO, fontSize: 16, fontWeight: 900, color: palette.primaryBright, letterSpacing: "0.12em" }}>
                  {beat.verdict_label.toUpperCase()}
                </div>
              )}
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: verdictVal.length > 10 ? 78 : 112, lineHeight: 0.9, color: "#FFFFFF", marginTop: 6 }}>
                {verdictVal.toUpperCase()}
              </div>
              {(beat.verdict_desc || beat.subline) && (
                <div style={{ fontFamily: FONT_SANS, fontSize: 25, fontWeight: 600, color: "#E2E8F0", marginTop: 10 }}>
                  {beat.verdict_desc || beat.subline}
                </div>
              )}
            </div>
          )}

          {/* Audit / Probe Card */}
          {(beat.audit_title || beat.audit_desc) && (
            <div
              style={{
                backgroundColor: "rgba(25,32,44,0.94)",
                border: `2px solid ${palette.accent}`,
                borderLeft: `12px solid ${palette.accentBright}`,
                borderRadius: 16,
                padding: "30px 32px",
                boxShadow: "0 18px 42px rgba(0,0,0,0.52)",
              }}
            >
              {beat.audit_label && (
                <div style={{ fontFamily: FONT_MONO, fontSize: 16, fontWeight: 900, color: palette.accentBright, letterSpacing: "0.1em" }}>
                  {beat.audit_label.toUpperCase()}
                </div>
              )}
              {beat.audit_title && (
                <div style={{ marginTop: 10, fontFamily: FONT_DISPLAY, fontSize: 44, color: "#FFFFFF", lineHeight: 1.0 }}>
                  {beat.audit_title.toUpperCase()}
                </div>
              )}
              {beat.audit_desc && (
                <div style={{ marginTop: 10, fontFamily: FONT_SANS, fontSize: 24, fontWeight: 600, color: "#E2E8F0", lineHeight: 1.32 }}>
                  {beat.audit_desc}
                </div>
              )}
            </div>
          )}

          {/* Directive Footer Bar */}
          {(beat.directive_text || beat.source_credit) && (
            <div
              style={{
                backgroundColor: "rgba(30,41,59,0.88)",
                border: "2px solid rgba(148,163,184,0.38)",
                borderRadius: 14,
                padding: "22px 28px",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                gap: 14,
              }}
            >
              <div style={{ minWidth: 0 }}>
                {beat.directive_label && (
                  <div style={{ fontFamily: FONT_MONO, fontSize: 14, fontWeight: 900, color: "#94A3B8" }}>{beat.directive_label.toUpperCase()}</div>
                )}
                {beat.directive_text && (
                  <div style={{ fontFamily: FONT_SANS, fontSize: 24, fontWeight: 800, color: "#FFFFFF", marginTop: 4 }}>
                    {beat.directive_text}
                  </div>
                )}
              </div>
              {beat.source_credit && (
                <span style={{ fontFamily: FONT_MONO, fontSize: 14, fontWeight: 900, color: palette.accentBright, flexShrink: 0 }}>
                  {beat.source_credit.toUpperCase()}
                </span>
              )}
            </div>
          )}
        </div>
      </div>
    </StageBox>
  );
};
