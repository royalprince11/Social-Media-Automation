import React from "react";
import { DeskStamp, TapeStripLabel } from "../components/EditorialDeskKit";
import { FONT_DISPLAY, FONT_MONO, FONT_SANS, STAGE_BOX } from "./tokens";
import type { StudioBeatSpec, StudioPalette } from "./types";

const StageBox: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div style={{ position: "absolute", top: STAGE_BOX.top, bottom: STAGE_BOX.bottom, left: STAGE_BOX.left, right: STAGE_BOX.right, overflow: "hidden" }}>
    {children}
  </div>
);

/** Generic Accountability / Verdict / Probe Stack (bold verdict card + audit card + directive bar). */
export const AccountabilityStack: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const headText = String(beat.headline || "").trim();
  const verdictVal = String(beat.verdict_value || beat.stat_value || "").trim();

  return (
    <StageBox>
      <div
        style={{
          width: "100%",
          height: "100%",
          borderRadius: 22,
          border: `3px solid ${palette.accent}`,
          background: `linear-gradient(160deg, ${palette.darkBg} 0%, #0D1117 72%, ${palette.primary}33 100%)`,
          padding: "38px 40px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          boxSizing: "border-box",
          boxShadow: "0 28px 66px rgba(0,0,0,0.68)",
        }}
      >
        <div>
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
            }}
          >
            {headText}
          </div>
        </div>

        {/* Verdict / Primary Stat Card */}
        {verdictVal && (
          <div
            style={{
              backgroundColor: "rgba(18,22,30,0.88)",
              border: `2.5px solid ${palette.primaryBright}`,
              borderRadius: 16,
              padding: "28px 34px",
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
              <div style={{ fontFamily: FONT_SANS, fontSize: 24, fontWeight: 600, color: "#E2E8F0", marginTop: 10 }}>
                {beat.verdict_desc || beat.subline}
              </div>
            )}
          </div>
        )}

        {/* Audit / Probe Card */}
        {(beat.audit_title || beat.audit_desc) && (
          <div
            style={{
              backgroundColor: "rgba(25,32,44,0.92)",
              border: `2px solid ${palette.accent}`,
              borderLeft: `12px solid ${palette.accentBright}`,
              borderRadius: 16,
              padding: "28px 32px",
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
              <div style={{ marginTop: 10, fontFamily: FONT_SANS, fontSize: 23, fontWeight: 600, color: "#E2E8F0", lineHeight: 1.3 }}>
                {beat.audit_desc}
              </div>
            )}
          </div>
        )}

        {/* Directive Footer Bar */}
        {(beat.directive_text || beat.source_credit) && (
          <div
            style={{
              backgroundColor: "rgba(30,41,59,0.78)",
              border: "2px solid rgba(148,163,184,0.35)",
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
    </StageBox>
  );
};
