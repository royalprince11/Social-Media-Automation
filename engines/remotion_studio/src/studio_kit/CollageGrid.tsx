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

const SLOT_COORDS = [
  { x: 34, y: 650, r: -4 },
  { x: 356, y: 626, r: 3 },
  { x: 668, y: 662, r: -3 },
  { x: 54, y: 786, r: 2.5 },
  { x: 346, y: 760, r: -2.5 },
  { x: 632, y: 798, r: 4 },
  { x: 36, y: 924, r: -3.2 },
  { x: 382, y: 896, r: 2.8 },
  { x: 642, y: 938, r: -2 },
  { x: 84, y: 1054, r: 3.5 },
  { x: 368, y: 1044, r: -3 },
  { x: 616, y: 1054, r: -4.5 },
];

/** Template 4: Archival corkboard + pinned photo header + angled paper strips + circled highlight. */
export const CollageGrid: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const drift = useOrganicDrift(`sk-col-${beat.id}`, 3, 2.5, 0.2);
  const photoSrc = resolveMediaSrc(beat.photo);
  const pulse = 1 + Math.sin(frame * 0.22) * 0.04;

  const rawItems = (beat.collage_items && beat.collage_items.length > 0
    ? beat.collage_items
    : [
        { name: beat.headline.slice(0, 14), sub: "KEY POINT", highlight: true },
        { name: "DATA", sub: beat.stat_value || "VERIFIED" },
        { name: "POLICY", sub: "IMPACT" },
        { name: "SOURCE", sub: beat.source_credit || "REPORT" },
      ]
  ).slice(0, 12);

  const highlightIdx = rawItems.findIndex((x) => x.highlight);
  const targetIdx = highlightIdx >= 0 ? highlightIdx : rawItems.length - 1;

  return (
    <StageBox>
      <div style={{ position: "relative", width: "100%", height: "100%" }}>
        {/* Header pinned top */}
        <div
          style={{
            position: "absolute",
            top: 6,
            left: 6,
            right: 6,
            display: "flex",
            justifyContent: "space-between",
            alignItems: "flex-end",
            zIndex: 20,
          }}
        >
          <div>
            <TapeStripLabel
              text={(beat.eyebrow || "CONNECTED NETWORK").slice(0, 26)}
              bg={palette.accentBright}
              color="#141210"
              accent="#141210"
              rotate={-1.5}
            />
            <div
              style={{
                marginTop: 10,
                fontFamily: FONT_DISPLAY,
                fontSize: 76,
                lineHeight: 0.94,
                color: palette.inkDark,
                textShadow: "0 8px 22px rgba(0,0,0,0.58)",
                textTransform: "uppercase",
              }}
            >
              {beat.headline}
            </div>
          </div>
          {beat.stamp && (
            <DeskStamp
              label={beat.stamp.slice(0, 16)}
              color="#FAF5E8"
              bg="rgba(20,16,12,0.58)"
              rotate={5}
              delayFrames={2}
              fontSize={16}
            />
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
              height={418}
              objectPosition={beat.object_position || "50% 28%"}
              rotate={-1.2}
              polaroid
              caption={(beat.subline || beat.headline).slice(0, 40)}
              credit={(beat.photo_credit || beat.source_credit || "ARCHIVE").slice(0, 20).toUpperCase()}
              tape={false}
              pin
              seed={44 + beat.id}
            >
              <InkAnnotation kind="bracket_left" width={36} height={160} color={palette.accentBright} strokeWidth={5} delayFrames={2} drawFrames={16} seed={5} style={{ left: 26, top: 82 }} />
              <InkAnnotation kind="bracket_right" width={36} height={160} color={palette.accentBright} strokeWidth={5} delayFrames={2} drawFrames={16} seed={6} style={{ right: 26, top: 82 }} />
            </TornPhotoPrint>
          ) : (
            <div
              style={{
                width: 956,
                height: 390,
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
              <div style={{ fontFamily: FONT_MONO, fontSize: 18, fontWeight: 900, color: palette.accent }}>
                {(beat.badge || "FACT BOARD").toUpperCase()}
              </div>
              <div style={{ marginTop: 12, fontFamily: FONT_DISPLAY, fontSize: 94, lineHeight: 0.92, color: "#1A1714" }}>
                {(beat.stat_value || `${rawItems.length} KEY FACTORS`).slice(0, 20)}
              </div>
              {beat.subline && (
                <div style={{ marginTop: 12, fontFamily: FONT_MONO, fontSize: 22, fontWeight: 700, color: "#44403C" }}>
                  {beat.subline}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Red & gold string web tucked behind tape strips */}
        <CorkboardString x1={496} y1={198} x2={160} y2={668} sag={20} delayFrames={0} drawFrames={16} strokeWidth={4} zIndex={10} />
        <CorkboardString x1={496} y1={198} x2={760} y2={674} sag={22} delayFrames={2} drawFrames={16} strokeWidth={4} zIndex={10} />
        <CorkboardString x1={496} y1={198} x2={760} y2={1080} sag={40} delayFrames={6} drawFrames={22} color={palette.accentBright} strokeWidth={5.5} zIndex={10} />

        {/* Organic hand-pinned paper strips */}
        {rawItems.map((it, i) => {
          const isTarget = i === targetIdx;
          const pos = SLOT_COORDS[isTarget ? Math.min(11, Math.max(i, rawItems.length - 1)) : i % SLOT_COORDS.length];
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
                text={String(it.name || "").slice(0, 14).toUpperCase()}
                sub={it.sub ? String(it.sub).slice(0, 18) : undefined}
                bg={isTarget ? palette.accentBright : i % 2 === 0 ? "#FAF2DC" : palette.primarySoft}
                color="#141210"
                accent={isTarget ? "#7F1D1D" : palette.primary}
                rotate={pos.r}
              />
              <RedPushpin
                x={isTarget ? 110 : 24}
                y={isTarget ? 4 : 6}
                size={isTarget ? 24 : 18}
                color={isTarget ? "#DC2626" : i >= 9 ? "#F59E0B" : "#DC2626"}
              />
              {isTarget && (
                <InkAnnotation
                  kind="circle"
                  width={310}
                  height={140}
                  color="#EF4444"
                  strokeWidth={7}
                  delayFrames={4}
                  drawFrames={18}
                  seed={99 + beat.id}
                  style={{ left: -36, top: -22 }}
                />
              )}
            </div>
          );
        })}

        <div
          style={{
            position: "absolute",
            left: 16,
            right: 16,
            bottom: 26,
            display: "flex",
            justifyContent: "space-between",
            fontFamily: FONT_MONO,
            fontSize: 15,
            fontWeight: 900,
            color: "#FDE68A",
            textShadow: "0 2px 8px rgba(0,0,0,0.65)",
          }}
        >
          <span>{(beat.footnote_left || `${rawItems.length} LINKED ITEMS`).toUpperCase()}</span>
          <span>{(beat.footnote_right || beat.source_credit || "EVIDENCE BOARD").toUpperCase()}</span>
        </div>
      </div>
    </StageBox>
  );
};
