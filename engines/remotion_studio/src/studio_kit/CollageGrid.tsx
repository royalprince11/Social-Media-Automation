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
import { CLAMP, FONT_DISPLAY, FONT_MONO, STAGE_BOX } from "./tokens";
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

/** Compute balanced, bounded card coordinates inside StageBox (992 x 1320) so strings never dangle off-frame. */
function layoutCollageCards(count: number): Array<{ x: number; y: number; r: number }> {
  const cols = count <= 4 ? 2 : count <= 8 ? 2 : 3;
  const rows = Math.ceil(count / cols);
  const topY = 670;
  const availH = 510;
  const rowStep = rows > 1 ? availH / (rows - 1) : 0;
  const colXs = cols === 2 ? [92, 540] : [48, 358, 650];

  return Array.from({ length: count }).map((_, i) => {
    const rIdx = Math.floor(i / cols);
    const cIdx = i % cols;
    const jitterY = ((i % 3) - 1) * 14;
    const rot = [-3.2, 2.6, -2.0, 3.0][i % 4];
    const y = rows === 1 ? 820 : Math.min(1150, Math.max(660, topY + rIdx * rowStep + jitterY));
    return { x: colXs[cIdx], y, r: rot };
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
              objectPosition={beat.object_position || "50% 28%"}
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

        {/* Balanced hand-pinned paper strips */}
        {rawItems.map((it, i) => {
          const isTarget = i === targetIdx;
          const pos = coords[i];
          const microPop = interpolate(frame, [0, 8 + i], [0.96, 1.0], CLAMP);
          return (
            <div
              key={`${it.name}-${i}`}
              style={{
                position: "absolute",
                left: pos.x,
                top: pos.y,
                zIndex: isTarget ? 26 : 18 + (i % 3),
                transform: isTarget ? `scale(${pulse})` : `scale(${microPop})`,
              }}
            >
              <TapeStripLabel
                text={String(it.name || "").slice(0, 16).toUpperCase()}
                sub={it.sub ? String(it.sub).slice(0, 20) : undefined}
                bg={isTarget ? palette.accentBright : i % 2 === 0 ? "#FAF2DC" : palette.primarySoft}
                color="#141210"
                accent={isTarget ? "#7F1D1D" : palette.primary}
                rotate={pos.r}
              />
              <RedPushpin
                x={28}
                y={6}
                size={isTarget ? 24 : 18}
                color={isTarget ? "#DC2626" : palette.primary}
              />
              {isTarget && (
                <InkAnnotation
                  kind="circle"
                  width={290}
                  height={128}
                  color="#EF4444"
                  strokeWidth={6}
                  delayFrames={4}
                  drawFrames={18}
                  seed={99 + beat.id}
                  style={{ left: -24, top: -18 }}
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
