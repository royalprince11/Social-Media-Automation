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

  const positions = [
    { x: 24, y: 690, rot: -1.6, bg: palette.primarySoft, ac: palette.primary, px: 156 },
    { x: 186, y: 862, rot: 1.8, bg: palette.accentSoft, ac: palette.accent, px: 334 },
    { x: 34, y: 1034, rot: -1.2, bg: "#FAF2DC", ac: "#1A1714", px: 226 },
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

        {/* Taped primary polaroid OR clean dossier banner if no photo */}
        {photo1 ? (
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
              objectPosition={beat.object_position || "50% 24%"}
              rotate={-1.8}
              polaroid
              tape={false}
              pin
              seed={81 + beat.id}
            >
              <InkAnnotation kind="underline" width={260} height={24} color={palette.accentBright} strokeWidth={5} delayFrames={2} drawFrames={16} seed={82} style={{ left: 182, bottom: 26 }} />
            </TornPhotoPrint>
          </div>
        ) : (
          <div
            style={{
              position: "absolute",
              top: 204,
              left: 24,
              right: 24,
              height: 360,
              zIndex: 16,
              backgroundColor: "#FAF2DC",
              border: "3px solid #1A1714",
              borderLeft: `12px solid ${palette.accent}`,
              boxShadow: "0 18px 34px rgba(24,16,8,0.22)",
              transform: "rotate(-1.2deg)",
              padding: "38px 46px",
              display: "flex",
              flexDirection: "column",
              justifyContent: "center",
            }}
          >
            <RedPushpin x={460} y={8} size={24} />
            <div style={{ fontFamily: FONT_MONO, fontSize: 18, fontWeight: 900, color: palette.accent }}>
              {(beat.badge || "CHRONOLOGY").toUpperCase()}
            </div>
            <div style={{ marginTop: 10, fontFamily: FONT_DISPLAY, fontSize: 82, lineHeight: 0.94, color: "#1A1714" }}>
              {String(beat.stat_value || `${items.length} MILESTONES`).slice(0, 22)}
            </div>
            {beat.subline && (
              <div style={{ marginTop: 12, fontFamily: FONT_SANS, fontSize: 28, fontWeight: 700, color: "#44403C" }}>
                {beat.subline}
              </div>
            )}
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
        <CorkboardString x1={325} y1={198} x2={180} y2={710} sag={26} delayFrames={0} drawFrames={14} strokeWidth={5} zIndex={12} />
        <CorkboardString x1={180} y1={710} x2={520} y2={880} sag={22} delayFrames={8} drawFrames={16} strokeWidth={5} zIndex={12} />
        <CorkboardString x1={520} y1={880} x2={260} y2={1060} sag={22} delayFrames={14} drawFrames={16} strokeWidth={5} zIndex={12} />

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
                width: 786,
                zIndex: 22 + idx,
                transform: `translateX(${microSlide}px) rotate(${p.rot}deg)`,
                backgroundColor: p.bg,
                border: "2.5px solid #1A1714",
                borderLeft: `10px solid ${p.ac}`,
                padding: "18px 26px",
                boxShadow: "0 16px 32px rgba(24,16,8,0.28)",
              }}
            >
              <RedPushpin
                x={p.px}
                y={2}
                size={22}
                color={idx === 0 ? palette.primary : idx === 1 ? palette.accent : "#DC2626"}
              />
              <div style={{ fontFamily: FONT_MONO, fontSize: 15, fontWeight: 900, color: p.ac }}>
                {String(st.date || "").toUpperCase()}
              </div>
              <div style={{ fontFamily: FONT_SERIF, fontSize: 33, fontWeight: 900, color: "#1A1714", marginTop: 2 }}>
                {String(st.title || "").slice(0, 40)}
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 21, fontWeight: 600, color: "#44403C", marginTop: 2 }}>
                {String(st.desc || "").slice(0, 74)}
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
