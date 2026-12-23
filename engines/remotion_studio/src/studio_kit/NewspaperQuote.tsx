import React, { useMemo } from "react";
import { Img, interpolate, useCurrentFrame } from "remotion";
import rough from "roughjs";
import {
  CorkboardString,
  DeskStamp,
  RedPushpin,
  TapeStripLabel,
  TornPhotoPrint,
} from "../components/EditorialDeskKit";
import {
  TornPaperEdgeFrame,
  TranslucentTape,
  useOrganicDrift,
} from "../components/EditorialTextures";
import { CLAMP, FONT_DISPLAY, FONT_MONO, FONT_SANS, FONT_SERIF, STAGE_BOX } from "./tokens";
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

/** Template 3: Warm cream paper press clipping + yellow highlighter sweep + taped photo + optional cutout portrait. */
export const NewspaperQuote: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const dur = Math.max(30, beat.duration_frames || 120);
  const drift = useOrganicDrift(`sk-news-${beat.id}`, 3.5, 2.5, 0.25);
  const hl = interpolate(frame, [4, Math.min(44, dur * 0.48)], [14, 100], CLAMP);
  const cutoutShift = interpolate(frame, [0, dur], [-8, 12], CLAMP);

  const roughUl = useMemo(() => {
    const gen = rough.generator();
    return gen.toPaths(
      gen.line(0, 6, 330, 3, { stroke: palette.accent, strokeWidth: 4.5, roughness: 1.7, seed: 23 + beat.id })
    );
  }, [palette.accent, beat.id]);

  const photoSrc = resolveMediaSrc(beat.photo);
  const cutoutSrc = resolveMediaSrc(beat.cutout_photo);
  const quoteText = String(beat.quote || beat.subline || beat.headline || "");
  const phrase = String(beat.highlight_phrase || "").trim();
  const qIdx = phrase ? quoteText.toLowerCase().indexOf(phrase.toLowerCase()) : -1;
  const before = qIdx >= 0 ? quoteText.slice(0, qIdx) : "";
  const hit = qIdx >= 0 ? quoteText.slice(qIdx, qIdx + phrase.length) : quoteText;
  const after = qIdx >= 0 ? quoteText.slice(qIdx + phrase.length) : "";
  const bgWord = String(beat.quote_author || beat.badge || "PRESS").split(/\s+/).slice(-1)[0].toUpperCase();

  return (
    <StageBox>
      <div style={{ position: "relative", width: "100%", height: "100%" }}>
        {/* Giant background kinetic word layered behind foreground elements */}
        <div
          style={{
            position: "absolute",
            left: -14,
            bottom: 30,
            fontFamily: FONT_DISPLAY,
            fontSize: 204,
            lineHeight: 0.82,
            color: "rgba(26, 23, 20, 0.08)",
            letterSpacing: "-0.01em",
            pointerEvents: "none",
          }}
        >
          {bgWord.slice(0, 8)}
        </div>

        {/* Top-left Headline */}
        <div style={{ position: "absolute", top: 6, left: 4, maxWidth: photoSrc ? 610 : 940, zIndex: 15 }}>
          <TapeStripLabel
            text={(beat.eyebrow || `PRESS ARCHIVE · ${beat.date_label || "2026"}`).slice(0, 28)}
            bg="#1A1714"
            color="#FAF5E8"
            accent={palette.accentBright}
            rotate={-1.6}
          />
          <div
            style={{
              marginTop: 12,
              fontFamily: FONT_DISPLAY,
              fontSize: beat.headline.length > 24 ? 56 : 68,
              lineHeight: 0.94,
              color: palette.inkCream,
              textTransform: "uppercase",
            }}
          >
            {beat.headline}
          </div>
        </div>

        {/* Optional taped/pinned polaroid photo top-right */}
        {photoSrc && (
          <div
            style={{
              position: "absolute",
              top: 10,
              right: 8,
              zIndex: 20,
              transform: `translate3d(${drift.x * 0.5}px, ${drift.y * 0.5}px, 0)`,
            }}
          >
            <TornPhotoPrint
              src={photoSrc}
              width={340}
              height={420}
              caption={(beat.badge || beat.quote_author || "Archive").slice(0, 20)}
              credit={(beat.photo_credit || beat.source_credit || "PRESS").slice(0, 18).toUpperCase()}
              objectPosition={beat.object_position || "50% 20%"}
              rotate={4.2}
              polaroid
              tape={false}
              pin
              seed={31 + beat.id}
            />
          </div>
        )}

        {/* Angled Torn Broadsheet Newsprint Quote Sheet */}
        <div
          style={{
            position: "absolute",
            left: 6,
            top: 292,
            zIndex: 16,
            transform: `translate3d(${drift.x * 0.35}px, ${drift.y * 0.35}px, 0) rotate(-1.6deg)`,
          }}
        >
          <TranslucentTape width={150} height={34} rotate={-8} style={{ top: -16, left: 56 }} />
          <TornPaperEdgeFrame width={cutoutSrc ? 830 : 960} height={546} seed={19 + beat.id} paperColor="#F9F2E0">
            <div
              style={{
                padding: "32px 38px 28px 38px",
                height: "100%",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div
                style={{
                  borderTop: "4px double #1A1714",
                  borderBottom: "2px solid #1A1714",
                  padding: "8px 0",
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                }}
              >
                <span
                  style={{
                    fontFamily: FONT_SERIF,
                    fontSize: 25,
                    fontWeight: 900,
                    letterSpacing: "0.06em",
                    color: "#1A1714",
                  }}
                >
                  {(beat.masthead || "THE NATIONAL CHRONICLE").slice(0, 32).toUpperCase()}
                </span>
                <span
                  style={{
                    fontFamily: FONT_MONO,
                    fontSize: 13.5,
                    fontWeight: 900,
                    color: palette.accent,
                  }}
                >
                  {(beat.date_label || "2026 EDITION").toUpperCase()}
                </span>
              </div>

              <div
                style={{
                  fontFamily: FONT_SERIF,
                  fontSize: quoteText.length > 130 ? 34 : 40,
                  lineHeight: 1.32,
                  color: "#1A1714",
                  fontWeight: 700,
                  borderLeft: `5px solid ${palette.primary}`,
                  paddingLeft: 20,
                }}
              >
                &ldquo;{before}
                <span
                  style={{
                    backgroundImage: `linear-gradient(112deg, rgba(250,204,21,0.86) ${hl}%, transparent ${hl}%)`,
                    padding: "2px 6px",
                    boxDecorationBreak: "clone",
                    WebkitBoxDecorationBreak: "clone",
                  }}
                >
                  {hit}
                </span>
                {after}&rdquo;
              </div>

              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end" }}>
                <div>
                  {(beat.quote_author || beat.source_credit) && (
                    <div style={{ fontFamily: FONT_SERIF, fontSize: 26, fontWeight: 900, color: "#1A1714" }}>
                      {beat.quote_author || beat.source_credit}
                    </div>
                  )}
                  {(beat.quote_role || beat.subline) && (
                    <div style={{ fontFamily: FONT_SANS, fontSize: 18, fontWeight: 600, color: "#57534E" }}>
                      {beat.quote_role || beat.subline}
                    </div>
                  )}
                  <svg width={330} height={10} viewBox="0 0 330 10" style={{ display: "block", marginTop: 4 }}>
                    {roughUl.map((p, i) => (
                      <path key={i} d={p.d} stroke={p.stroke} strokeWidth={p.strokeWidth} fill="none" />
                    ))}
                  </svg>
                </div>
                <div style={{ textAlign: "right", fontFamily: FONT_MONO, fontSize: 13, fontWeight: 900, color: palette.primary }}>
                  {`REF: ${String(beat.source_credit || "PRESS").slice(0, 18).toUpperCase()}`}
                </div>
              </div>
            </div>
          </TornPaperEdgeFrame>
        </div>

        {/* Red string & pushpins anchored to margin — never overlapping quote text */}
        {photoSrc ? (
          <>
            <CorkboardString x1={814} y1={24} x2={936} y2={480} sag={28} delayFrames={0} drawFrames={16} zIndex={12} />
            <RedPushpin x={936} y={306} size={24} />
          </>
        ) : (
          <RedPushpin x={486} y={292} size={26} />
        )}

        {/* Optional foreground cutout portrait */}
        {cutoutSrc && (
          <div
            style={{
              position: "absolute",
              right: -12,
              bottom: -18,
              width: 460,
              height: 570,
              zIndex: 28,
              transform: `translate3d(${cutoutShift}px, ${drift.y * 0.8}px, 0)`,
              filter: "drop-shadow(-14px 20px 28px rgba(16,12,8,0.48))",
              pointerEvents: "none",
            }}
          >
            <Img
              src={cutoutSrc}
              style={{ width: "100%", height: "100%", objectFit: "contain", objectPosition: "bottom right" }}
            />
          </div>
        )}

        {/* Rubber ink stamp & bottom tape strip */}
        <div style={{ position: "absolute", left: 26, bottom: 168, zIndex: 30 }}>
          <DeskStamp
            label={(beat.stamp || beat.source_credit || "PRESS REPORT").slice(0, 20)}
            color={palette.accent}
            bg="rgba(255,251,235,0.92)"
            rotate={-7}
            delayFrames={6}
            fontSize={23}
          />
        </div>
        <div style={{ position: "absolute", left: 24, bottom: 46, zIndex: 24, maxWidth: 500 }}>
          <TapeStripLabel
            text={(beat.date_label || beat.badge || "ARCHIVAL RECORD").slice(0, 28)}
            sub={beat.source_credit ? `SOURCE: ${beat.source_credit.slice(0, 22).toUpperCase()}` : undefined}
            bg="#FAF2DC"
            color="#1A1714"
            accent={palette.primary}
            rotate={1.2}
          />
        </div>
      </div>
    </StageBox>
  );
};
