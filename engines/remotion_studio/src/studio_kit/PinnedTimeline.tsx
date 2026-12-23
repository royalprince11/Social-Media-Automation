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
import { CLAMP, FONT_DISPLAY, FONT_MONO, FONT_SANS, FONT_SERIF, STAGE_BOX } from "./tokens";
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

/** Template 9: Warm cream paper theme + taped polaroid photos + 3 angled milestone cards + stamp badge. */
export const PinnedTimeline: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const drift = useOrganicDrift(`sk-tl-${beat.id}`, 3, 2, 0.2);
  const photo1 = resolveMediaSrc(beat.photo);
  const photo2 = resolveMediaSrc(beat.secondary_photo);

  const items = (beat.timeline_items && beat.timeline_items.length > 0
    ? beat.timeline_items
    : [
        { date: "STAGE 1", title: "Initial Proposal", desc: "Key milestone documented." },
        { date: "STAGE 2", title: "Review & Debate", desc: "Stakeholder feedback phase." },
        { date: "STAGE 3", title: "Next Decision", desc: "Final rule or rollout awaited." },
      ]
  ).slice(0, 3);

  const positions = photo1
    ? [
        { x: 24, y: 690, w: 786, rot: -1.6, bg: palette.primarySoft, ac: palette.primary, px: 156, pad: "18px 26px" },
        { x: 186, y: 862, w: 786, rot: 1.8, bg: palette.accentSoft, ac: palette.accent, px: 334, pad: "18px 26px" },
        { x: 34, y: 1034, w: 786, rot: -1.2, bg: "#FAF2DC", ac: "#1A1714", px: 226, pad: "18px 26px" },
      ]
    : [
        { x: 26, y: 238, w: 928, rot: -1.1, bg: palette.primarySoft, ac: palette.primary, px: 464, pad: "38px 40px" },
        { x: 40, y: 556, w: 920, rot: 1.2, bg: palette.accentSoft, ac: palette.accent, px: 460, pad: "38px 40px" },
        { x: 28, y: 874, w: 926, rot: -0.9, bg: "#FAF2DC", ac: "#1A1714", px: 463, pad: "38px 40px" },
      ];

  return (
    <StageBox>
      <div style={{ position: "relative", width: "100%", height: "100%" }}>
        {/* Header */}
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
              text={(beat.eyebrow || "TIMELINE · KEY STEPS").slice(0, 28)}
              bg={palette.accent}
              color="#FFFFFF"
              accent={palette.accentSoft}
              rotate={-1.6}
            />
            <div
              style={{
                marginTop: 10,
                fontFamily: FONT_DISPLAY,
                fontSize: beat.headline.length > 26 ? 64 : 74,
                lineHeight: 0.94,
                color: palette.inkCream,
                textTransform: "uppercase",
              }}
            >
              {beat.headline}
            </div>
          </div>
        </div>

        {/* Taped primary polaroid (when photo exists — otherwise expanded milestone cards fill the whole stage) */}
        {photo1 && (
          <div
            style={{
              position: "absolute",
              top: 186,
              left: 10,
              zIndex: 18,
              transform: `translate3d(${drift.x * 0.4}px, ${drift.y * 0.4}px, 0)`,
            }}
          >
            <TornPhotoPrint
              src={photo1}
              width={photo2 ? 620 : 880}
              height={438}
              caption={(beat.subline || beat.badge || "Key Milestone").slice(0, 36)}
              credit={(beat.photo_credit || beat.source_credit || "ARCHIVE").slice(0, 18).toUpperCase()}
              objectPosition={resolveObjectPosition(beat, "50% 35%")}
              rotate={-1.8}
              polaroid
              tape={false}
              pin
              seed={81 + beat.id}
            >
              <InkAnnotation kind="underline" width={260} height={24} color={palette.accentBright} strokeWidth={5} delayFrames={2} drawFrames={16} seed={82} style={{ left: 182, bottom: 26 }} />
            </TornPhotoPrint>
          </div>
        )}

        {photo2 && (
          <div style={{ position: "absolute", top: 224, right: 8, zIndex: 16 }}>
            <TornPhotoPrint
              src={photo2}
              width={340}
              height={286}
              caption={(beat.badge || "Context").slice(0, 18)}
              credit={(beat.source_credit || "PRESS").slice(0, 14).toUpperCase()}
              objectPosition="50% 42%"
              rotate={3.6}
              polaroid
              tape
              pin={false}
              seed={83 + beat.id}
            />
          </div>
        )}

        {/* Red string behind milestone cards */}
        {photo1 ? (
          <>
            <CorkboardString x1={325} y1={198} x2={180} y2={710} sag={26} delayFrames={0} drawFrames={14} strokeWidth={5} zIndex={12} />
            <CorkboardString x1={180} y1={710} x2={520} y2={880} sag={22} delayFrames={8} drawFrames={16} strokeWidth={5} zIndex={12} />
            <CorkboardString x1={520} y1={880} x2={260} y2={1060} sag={22} delayFrames={14} drawFrames={16} strokeWidth={5} zIndex={12} />
          </>
        ) : (
          <>
            <CorkboardString x1={490} y1={246} x2={500} y2={564} sag={22} delayFrames={0} drawFrames={14} strokeWidth={5} zIndex={12} />
            <CorkboardString x1={500} y1={564} x2={492} y2={882} sag={22} delayFrames={8} drawFrames={16} strokeWidth={5} zIndex={12} />
          </>
        )}

        {/* 3 Angled Milestone Dossier Cards */}
        {items.map((st, idx) => {
          const p = positions[idx % positions.length];
          const microSlide = interpolate(frame, [0, 10 + idx * 4], [10, 0], CLAMP);
          return (
            <div
              key={`${st.date}-${idx}`}
              style={{
                position: "absolute",
                left: p.x,
                top: p.y,
                width: p.w,
                zIndex: 22 + idx,
                transform: `translateX(${microSlide}px) rotate(${p.rot}deg)`,
                backgroundColor: p.bg,
                border: "2.5px solid #1A1714",
                borderLeft: `10px solid ${p.ac}`,
                padding: p.pad,
                boxShadow: "0 16px 32px rgba(24,16,8,0.28)",
                boxSizing: "border-box",
              }}
            >
              <RedPushpin
                x={p.px}
                y={2}
                size={22}
                color={idx === 0 ? palette.primary : idx === 1 ? palette.accent : "#DC2626"}
              />
              <div style={{ fontFamily: FONT_MONO, fontSize: photo1 ? 15 : 18, fontWeight: 900, color: p.ac }}>
                {String(st.date || "").toUpperCase()}
              </div>
              <div style={{ fontFamily: FONT_SERIF, fontSize: photo1 ? 33 : 42, fontWeight: 900, color: "#1A1714", marginTop: photo1 ? 2 : 6, lineHeight: 1.12 }}>
                {String(st.title || "").slice(0, 44)}
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: photo1 ? 21 : 27, fontWeight: 600, color: "#44403C", marginTop: photo1 ? 2 : 8, lineHeight: 1.28 }}>
                {String(st.desc || "").slice(0, 96)}
              </div>
            </div>
          );
        })}

        {/* Slamming Stamp Badge */}
        <div style={{ position: "absolute", right: 20, bottom: 38, zIndex: 32 }}>
          <DeskStamp
            label={(beat.stamp || "TIMELINE").slice(0, 18)}
            color={palette.crimson}
            bg="rgba(255,248,236,0.95)"
            rotate={-8}
            delayFrames={8}
            fontSize={23}
          />
        </div>
        <div
          style={{
            position: "absolute",
            left: 32,
            bottom: 18,
            zIndex: 24,
            fontFamily: FONT_MONO,
            fontSize: 14,
            fontWeight: 900,
            color: "#44403C",
          }}
        >
          {String(beat.source_credit ? `REF: ${beat.source_credit}` : "VERIFIED CHRONOLOGY").toUpperCase()}
        </div>
      </div>
    </StageBox>
  );
};
