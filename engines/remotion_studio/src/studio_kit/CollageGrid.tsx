import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import {
  CorkboardString,
  DeskStamp,
  InkAnnotation,
  RedPushpin,
  TapeStripLabel,
  TornPhotoPrint,
} from "../components/EditorialDeskKit";
import { useOrganicDrift } from "../components/EditorialTextures";
import { CLAMP, FONT_DISPLAY, FONT_MONO, FONT_SANS, STAGE_BOX } from "./tokens";
import { resolveMediaSrc, resolveObjectPosition, type StudioBeatSpec, type StudioPalette } from "./types";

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

/** Compute balanced, generously spaced card coordinates across the lower StageBox (992 x 1320). */
function layoutCollageCards(count: number): Array<{ x: number; y: number; w: number; r: number }> {
  if (count === 1) return [{ x: 146, y: 740, w: 700, r: -1.6 }];
  if (count === 2) return [{ x: 38, y: 690, w: 438, r: -2.2 }, { x: 516, y: 890, w: 438, r: 2.0 }];
  if (count === 3) {
    return [
      { x: 34, y: 706, w: 444, r: -2.4 },
      { x: 514, y: 748, w: 444, r: 2.1 },
      { x: 96, y: 1006, w: 800, r: -1.2 },
    ];
  }
  const cols = count <= 8 ? 2 : 3;
  const rows = Math.ceil(count / cols);
  const topY = 668;
  const availH = rows <= 2 ? 320 : 470;
  const rowStep = rows > 1 ? availH / (rows - 1) : 0;
  const colXs = cols === 2 ? [36, 514] : [26, 344, 662];
  const cardW = cols === 2 ? 442 : 302;

  return Array.from({ length: count }).map((_, i) => {
    const rIdx = Math.floor(i / cols);
    const cIdx = i % cols;
    const jitterY = ((i % 3) - 1) * 12;
    const rot = [-2.6, 2.2, -1.8, 2.4][i % 4];
    const y = Math.min(1120, Math.max(660, topY + rIdx * rowStep + jitterY));
    return { x: colXs[cIdx], y, w: cardW, r: rot };
  });
}

/** Template 4: Archival corkboard + pinned photo header + balanced paper strips + bounded string web. */
export const CollageGrid: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const drift = useOrganicDrift(`sk-col-${beat.id}`, 3, 2.5, 0.2);
  const photoSrc = resolveMediaSrc(beat.photo);
  const pulse = 1 + Math.sin(frame * 0.22) * 0.035;

  const rawItems = (beat.collage_items || [])
    .filter((x) => x && String(x.name || "").trim())
    .slice(0, 9);

  const headlineText = String(beat.headline || "").trim();
  const emptyHeadlineSize =
    headlineText.length > 36 ? 58 : headlineText.length > 26 ? 70 : headlineText.length > 18 ? 80 : 90;
  const headerHeadlineSize =
    headlineText.length > 34 ? 48 : headlineText.length > 26 ? 56 : headlineText.length > 18 ? 64 : 72;

  if (rawItems.length === 0) {
    return (
      <StageBox>
        <div
          style={{
            width: "100%",
            height: "100%",
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            padding: "48px 52px",
            boxSizing: "border-box",
          }}
        >
          {beat.eyebrow && (
            <TapeStripLabel
              text={beat.eyebrow.slice(0, 26)}
              bg={palette.accentBright}
              color="#141210"
              accent="#141210"
              rotate={-1.5}
            />
          )}
          <div
            style={{
              marginTop: 18,
              fontFamily: FONT_DISPLAY,
              fontSize: emptyHeadlineSize,
              lineHeight: 0.96,
              color: palette.inkDark,
              textTransform: "uppercase",
              overflowWrap: "break-word",
              wordBreak: "break-word",
              maxWidth: "100%",
            }}
          >
            {headlineText}
          </div>
          {beat.subline && (
            <div style={{ marginTop: 16, fontFamily: FONT_MONO, fontSize: 28, fontWeight: 700, color: palette.accentBright, overflowWrap: "break-word" }}>
              {beat.subline}
            </div>
          )}
        </div>
      </StageBox>
    );
  }

  const coords = layoutCollageCards(rawItems.length);
  const highlightIdx = rawItems.findIndex((x) => x.highlight);
  const targetIdx = highlightIdx >= 0 ? highlightIdx : rawItems.length - 1;
  const anchorX = 496;
  const anchorY = 204;

  return (
    <StageBox>
      <div style={{ position: "relative", width: "100%", height: "100%" }}>
        {/* Header pinned top (auto-fit headline prevents right-edge clipping) */}
        <div
          style={{
            position: "absolute",
            top: 6,
            left: 8,
            right: 16,
            display: "flex",
            justifyContent: "space-between",
            alignItems: "flex-end",
            gap: 16,
            zIndex: 20,
            boxSizing: "border-box",
          }}
        >
          <div style={{ flex: 1, minWidth: 0, paddingRight: 10 }}>
            {beat.eyebrow && (
              <TapeStripLabel
                text={beat.eyebrow.slice(0, 26)}
                bg={palette.accentBright}
                color="#141210"
                accent="#141210"
                rotate={-1.5}
              />
            )}
            <div
              style={{
                marginTop: 10,
                fontFamily: FONT_DISPLAY,
                fontSize: headerHeadlineSize,
                lineHeight: 0.96,
                color: palette.inkDark,
                textShadow: "0 8px 22px rgba(0,0,0,0.58)",
                textTransform: "uppercase",
                overflowWrap: "break-word",
                wordBreak: "break-word",
                maxWidth: "100%",
              }}
            >
              {headlineText}
            </div>
          </div>
          {beat.stamp && (
            <div style={{ flexShrink: 0 }}>
              <DeskStamp
                label={beat.stamp.slice(0, 16)}
                color="#FAF5E8"
                bg="rgba(20,16,12,0.58)"
                rotate={5}
                delayFrames={2}
                fontSize={16}
              />
            </div>
          )}
        </div>

        {/* Hero pinned photo OR kraft dossier centerpiece */}
        <div
          style={{
            position: "absolute",
            top: 184,
            left: 18,
            zIndex: 14,
            transform: `translate3d(${drift.x * 0.4}px, ${drift.y * 0.4}px, 0)`,
          }}
        >
          {photoSrc ? (
            <TornPhotoPrint
              src={photoSrc}
              width={956}
              height={422}
              objectPosition={resolveObjectPosition(beat, "50% 35%")}
              rotate={-1.2}
              polaroid
              caption={(beat.subline || beat.headline).slice(0, 40)}
              credit={(beat.photo_credit || beat.source_credit || "ARCHIVE").slice(0, 20).toUpperCase()}
              tape={false}
              pin
              seed={44 + beat.id}
            />
          ) : (
            <div
              style={{
                width: 956,
                height: 396,
                backgroundColor: "#FAF2DC",
                border: "3px solid #1A1714",
                borderLeft: `14px solid ${palette.primary}`,
                boxShadow: "0 20px 38px rgba(0,0,0,0.42)",
                transform: "rotate(-1.2deg)",
                display: "flex",
                flexDirection: "column",
                justifyContent: "center",
                padding: "36px 48px",
                position: "relative",
              }}
            >
              <RedPushpin x={478} y={12} size={26} />
              {beat.badge && (
                <div style={{ fontFamily: FONT_MONO, fontSize: 18, fontWeight: 900, color: palette.accent }}>
                  {beat.badge.toUpperCase()}
                </div>
              )}
              <div style={{ marginTop: 12, fontFamily: FONT_DISPLAY, fontSize: 90, lineHeight: 0.94, color: "#1A1714" }}>
                {String(beat.stat_value || beat.headline).slice(0, 22)}
              </div>
              {beat.subline && (
                <div style={{ marginTop: 12, fontFamily: FONT_MONO, fontSize: 22, fontWeight: 700, color: "#44403C" }}>
                  {beat.subline}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Bounded red/gold strings connecting strictly from anchor pin -> actual card pushpins */}
        {coords.map((pt, i) => {
          const isTarget = i === targetIdx;
          if (!isTarget && i > 2) return null;
          return (
            <CorkboardString
              key={`str-${i}`}
              x1={anchorX}
              y1={anchorY}
              x2={pt.x + 28}
              y2={pt.y + 8}
              sag={18}
              delayFrames={i * 3}
              drawFrames={16}
              color={isTarget ? palette.accentBright : "#DC2626"}
              strokeWidth={isTarget ? 5.5 : 4}
              zIndex={10}
            />
          );
        })}

        {/* Balanced, mobile-legible hand-pinned evidence cards */}
        {rawItems.map((it, i) => {
          const isTarget = i === targetIdx;
          const pos = coords[i];
          const microPop = interpolate(frame, [0, 8 + i], [0.96, 1.0], CLAMP);
          const bg = isTarget ? palette.accentBright : i % 2 === 0 ? "#FAF2DC" : palette.primarySoft;
          return (
            <div
              key={`${it.name}-${i}`}
              style={{
                position: "absolute",
                left: pos.x,
                top: pos.y,
                width: pos.w,
                zIndex: isTarget ? 26 : 18 + (i % 3),
                transform: `${isTarget ? `scale(${pulse})` : `scale(${microPop})`} rotate(${pos.r}deg)`,
              }}
            >
              <div
                style={{
                  position: "relative",
                  backgroundColor: bg,
                  border: "3px solid #141210",
                  borderLeft: `12px solid ${isTarget ? "#7F1D1D" : palette.primary}`,
                  borderRadius: 6,
                  padding: "28px 26px 24px 28px",
                  boxShadow: "0 18px 34px rgba(0,0,0,0.42)",
                  boxSizing: "border-box",
                }}
              >
                <div
                  style={{
                    fontFamily: FONT_DISPLAY,
                    fontSize: pos.w >= 600 ? 48 : 38,
                    lineHeight: 0.98,
                    color: "#141210",
                    textTransform: "uppercase",
                    overflowWrap: "break-word",
                  }}
                >
                  {String(it.name || "").slice(0, 26)}
                </div>
                {it.sub && (
                  <div
                    style={{
                      marginTop: 8,
                      fontFamily: FONT_SANS,
                      fontSize: pos.w >= 600 ? 24 : 20,
                      fontWeight: 700,
                      lineHeight: 1.24,
                      color: isTarget ? "#1C1917" : "#44403C",
                      overflowWrap: "break-word",
                    }}
                  >
                    {String(it.sub).slice(0, 48)}
                  </div>
                )}
                <RedPushpin
                  x={pos.w / 2}
                  y={6}
                  size={isTarget ? 26 : 20}
                  color={isTarget ? "#DC2626" : palette.primary}
                />
              </div>
              {isTarget && (
                <InkAnnotation
                  kind="underline"
                  width={Math.min(360, pos.w - 40)}
                  height={22}
                  color="#EF4444"
                  strokeWidth={7}
                  delayFrames={4}
                  drawFrames={18}
                  seed={99 + beat.id}
                  style={{ left: 22, bottom: -16 }}
                />
              )}
            </div>
          );
        })}

        {(beat.footnote_left || beat.footnote_right || beat.source_credit) && (
          <div
            style={{
              position: "absolute",
              left: 16,
              right: 16,
              bottom: 22,
              display: "flex",
              justifyContent: "space-between",
              fontFamily: FONT_MONO,
              fontSize: 15,
              fontWeight: 900,
              color: "#FDE68A",
              textShadow: "0 2px 8px rgba(0,0,0,0.65)",
            }}
          >
            <span>{String(beat.footnote_left || "").toUpperCase()}</span>
            <span>{String(beat.footnote_right || beat.source_credit || "").toUpperCase()}</span>
          </div>
        )}
      </div>
    </StageBox>
  );
};
