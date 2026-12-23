import React from "react";
import { Img, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { DeskStamp, TapeStripLabel } from "../components/EditorialDeskKit";
import { CLAMP, FONT_DISPLAY, FONT_MONO, FONT_SANS, STAGE_BOX } from "./tokens";
import { resolveMediaSrc, type StudioBeatSpec, type StudioPalette } from "./types";

const StageBox: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div style={{ position: "absolute", top: STAGE_BOX.top, bottom: STAGE_BOX.bottom, left: STAGE_BOX.left, right: STAGE_BOX.right, overflow: "hidden" }}>
    {children}
  </div>
);

/**
 * Copyright-safe X/Twitter, Instagram, or Official Press Statement card.
 * Dark/light adaptive, avatar initial/badge, verified name/handle, date/time,
 * highlighted quote text, and optional clean thumbnail.
 */
export const SocialPostCard: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 16, stiffness: 200 } });
  const hl = interpolate(frame, [6, 36], [10, 100], CLAMP);

  const platform = beat.post_platform || "x";
  const isDark = beat.post_dark !== false;
  const author = String(beat.post_author || beat.quote_author || beat.source_credit || "Official Statement").trim();
  const initial = author.charAt(0).toUpperCase() || "S";
  const handle = String(beat.post_handle || "").trim();
  const postText = String(beat.post_text || beat.quote || beat.subline || beat.headline || "").trim();
  const hiPhrase = String(beat.post_highlight || beat.highlight_phrase || "").trim();
  const photoSrc = resolveMediaSrc(beat.photo);

  const idx = hiPhrase ? postText.toLowerCase().indexOf(hiPhrase.toLowerCase()) : -1;
  const before = idx >= 0 ? postText.slice(0, idx) : "";
  const hit = idx >= 0 ? postText.slice(idx, idx + hiPhrase.length) : "";
  const after = idx >= 0 ? postText.slice(idx + hiPhrase.length) : "";

  const platBadge =
    platform === "instagram"
      ? { label: "INSTAGRAM POST", bg: "#BE185D", ink: "#FFFFFF" }
      : platform === "official_press"
      ? { label: "OFFICIAL STATEMENT", bg: palette.primary, ink: "#FFFFFF" }
      : { label: "X · POST", bg: isDark ? "#FFFFFF" : "#0F172A", ink: isDark ? "#0F172A" : "#FFFFFF" };

  return (
    <StageBox>
      <div
        style={{
          position: "relative",
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          gap: 28,
          padding: "16px 8px",
          boxSizing: "border-box",
        }}
      >
        <div>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
            <TapeStripLabel
              text={(beat.eyebrow || platBadge.label).slice(0, 28)}
              bg={palette.accentBright}
              color="#111318"
              accent="#111318"
              rotate={-1.4}
            />
            {beat.stamp && (
              <DeskStamp label={beat.stamp.slice(0, 16)} color={palette.primaryBright} bg="rgba(16,14,12,0.85)" rotate={4} delayFrames={4} fontSize={18} />
            )}
          </div>
          {beat.headline && (
            <div
              style={{
                marginTop: 14,
                fontFamily: palette.fontDisplay || FONT_DISPLAY,
                fontSize: beat.headline.length > 26 ? 60 : 76,
                lineHeight: 0.94,
                color: palette.inkDark,
                textShadow: "0 10px 26px rgba(0,0,0,0.58)",
                textTransform: "uppercase",
                overflowWrap: "break-word",
              }}
            >
              {beat.headline}
            </div>
          )}
        </div>

        {/* Clean Mock Post Card */}
        <div
          style={{
            transform: `scale(${0.95 + pop * 0.05})`,
            backgroundColor: isDark ? "#11161F" : "#FFFFFF",
            color: isDark ? "#F8FAFC" : "#0F172A",
            border: `2.5px solid ${isDark ? "rgba(148,163,184,0.34)" : "#CBD5E1"}`,
            borderTop: `8px solid ${palette.primaryBright}`,
            borderRadius: 24,
            padding: "36px 38px",
            boxShadow: "0 30px 72px rgba(0,0,0,0.58)",
            display: "flex",
            flexDirection: "column",
            gap: 24,
          }}
        >
          {/* Header Row */}
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 16 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 18, minWidth: 0 }}>
              <div
                style={{
                  width: 74,
                  height: 74,
                  borderRadius: 99,
                  background: `linear-gradient(135deg, ${palette.primary} 0%, ${palette.accent} 100%)`,
                  color: "#FFFFFF",
                  fontFamily: FONT_DISPLAY,
                  fontSize: 38,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  flexShrink: 0,
                  border: `3px solid ${palette.accentBright}`,
                }}
              >
                {initial}
              </div>
              <div style={{ minWidth: 0 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <span style={{ fontFamily: FONT_SANS, fontSize: 30, fontWeight: 900, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {author}
                  </span>
                  {beat.post_verified && (
                    <span
                      style={{
                        width: 24,
                        height: 24,
                        borderRadius: 99,
                        backgroundColor: "#38BDF8",
                        color: "#FFFFFF",
                        fontSize: 15,
                        fontWeight: 900,
                        display: "inline-flex",
                        alignItems: "center",
                        justifyContent: "center",
                        flexShrink: 0,
                      }}
                    >
                      ✓
                    </span>
                  )}
                </div>
                {handle && (
                  <div style={{ fontFamily: FONT_MONO, fontSize: 19, color: isDark ? "#94A3B8" : "#64748B", marginTop: 2 }}>
                    {handle}
                  </div>
                )}
              </div>
            </div>

            <span
              style={{
                backgroundColor: platBadge.bg,
                color: platBadge.ink,
                fontFamily: FONT_MONO,
                fontSize: 14,
                fontWeight: 900,
                padding: "7px 14px",
                borderRadius: 99,
                flexShrink: 0,
              }}
            >
              {platBadge.label}
            </span>
          </div>

          {/* Quote Body */}
          <div
            style={{
              fontFamily: FONT_SANS,
              fontSize: postText.length > 150 ? 32 : 38,
              lineHeight: 1.38,
              fontWeight: 700,
              color: isDark ? "#F1F5F9" : "#0F172A",
              overflowWrap: "break-word",
            }}
          >
            {idx >= 0 ? (
              <>
                {before}
                <span
                  style={{
                    backgroundImage: `linear-gradient(110deg, ${palette.accentBright}CC ${hl}%, transparent ${hl}%)`,
                    color: "#111318",
                    padding: "2px 6px",
                    borderRadius: 4,
                    boxDecorationBreak: "clone",
                    WebkitBoxDecorationBreak: "clone",
                  }}
                >
                  {hit}
                </span>
                {after}
              </>
            ) : (
              postText
            )}
          </div>

          {/* Optional Clean Thumbnail */}
          {photoSrc && (
            <div style={{ width: "100%", height: 320, borderRadius: 16, overflow: "hidden", border: "1.5px solid rgba(148,163,184,0.28)" }}>
              <Img
                src={photoSrc}
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "cover",
                  objectPosition: beat.object_position || "50% 28%",
                  transform: `scale(${interpolate(frame, [0, 120], [1.02, 1.1], CLAMP)})`,
                }}
              />
            </div>
          )}

          {/* Footer timestamp & credit */}
          <div
            style={{
              borderTop: `1.5px solid ${isDark ? "rgba(148,163,184,0.22)" : "#E2E8F0"}`,
              paddingTop: 18,
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              fontFamily: FONT_MONO,
              fontSize: 16,
              fontWeight: 800,
              color: isDark ? "#94A3B8" : "#64748B",
            }}
          >
            <span>{String(beat.post_date || beat.date_label || "").toUpperCase()}</span>
            <span style={{ color: palette.primaryBright }}>
              {String(beat.source_credit ? `SOURCE: ${beat.source_credit}` : "VERIFIED STATEMENT").toUpperCase()}
            </span>
          </div>
        </div>
      </div>
    </StageBox>
  );
};
