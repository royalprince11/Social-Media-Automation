import React from "react";
import { AbsoluteFill, interpolate, Sequence, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { ArchivalDeskSurface, type DeskMood } from "../../components/EditorialDeskKit";
import { AnimatedFilmGrain, EditorialVignette } from "../../components/EditorialTextures";
import {
  AdaptiveCaptions,
  LiveEditionBrand,
  SegmentedProgress,
  StudioSfxTrigger,
  type StudioCaptionSeg,
  type StudioSfxKind,
} from "../../studio_kit";
import {
  Beat01Hook,
  Beat02NsaWarning,
  Beat03MarketCrash,
  Beat04CrashCanyon3D,
  Beat05ShorsAlgorithm,
} from "./BeatsPart1";
import {
  Beat06HardwareProof,
  Beat07ExposedCoins,
  Beat08IndiaTaxTrap,
  Beat09NotHackedTwist,
  Beat10Outro,
} from "./BeatsPart2";
import { BTCQ_STUDIO_PALETTE, BTCQ_THEME, CLAMP, FONT_MONO, FONT_SANS } from "./theme";
import timingsData from "./timings.json";

interface BeatTiming {
  beat_id: number;
  role: string;
  headline: string;
  start_frame: number;
  end_frame: number;
  duration_frames: number;
}

const tAny = timingsData as unknown as {
  audio_frames?: number;
  outro_tail_frames?: number;
  total_frames: number;
  beats: BeatTiming[];
  captions: StudioCaptionSeg[];
};

export const BTC_QUANTUM_TOTAL_FRAMES = Math.max(120, Number(tAny.total_frames) || 1500);
const AUDIO_FRAMES = Math.max(90, Number(tAny.audio_frames) || BTC_QUANTUM_TOTAL_FRAMES - 54);
const TAIL_FRAMES = Math.max(0, BTC_QUANTUM_TOTAL_FRAMES - AUDIO_FRAMES);
const BEATS: BeatTiming[] = tAny.beats || [];
const CAPTIONS: StudioCaptionSeg[] = tAny.captions || [];

const BEAT_MOOD: Record<number, DeskMood> = {
  1: "dark_mat",
  2: "dark_mat",
  3: "dark_mat",
  4: "dark_mat",
  5: "dark_mat",
  6: "dark_mat",
  7: "corkboard",
  8: "dark_mat",
  9: "dark_mat",
  10: "dark_mat",
};

const BEAT_SFX: Record<number, StudioSfxKind> = {
  1: "impact",
  2: "paper",
  3: "whoosh",
  4: "impact",
  5: "pop",
  6: "whoosh",
  7: "paper",
  8: "pop",
  9: "impact",
  10: "whoosh",
};

const SFX_PATHS = {
  whoosh: "episodes/btc_quantum_v1/_sfx/whoosh.wav",
  pop: "episodes/btc_quantum_v1/_sfx/ui_pop.wav",
  paper: "episodes/btc_quantum_v1/_sfx/paper_flip.wav",
  impact: "episodes/btc_quantum_v1/_sfx/sub_impact.wav",
  tick: "episodes/btc_quantum_v1/_sfx/tick.wav",
};

const BeatCameraWhip: React.FC<{ dur: number; beatId: number; children: React.ReactNode }> = ({
  dur,
  beatId,
  children,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const whip = spring({ frame, fps, config: { damping: 20, stiffness: 260, mass: 0.65 } });
  const slideX = beatId === 1 ? 0 : (beatId % 2 === 0 ? 1 : -1) * (1 - whip) * 32;
  const sc = beatId === 1 ? 1.0 : 1.028 - whip * 0.028;
  const fadeOut = interpolate(frame, [Math.max(10, dur - 4), dur], [1, 0.94], CLAMP);

  return (
    <AbsoluteFill style={{ opacity: fadeOut, transform: `translate3d(${slideX}px, 0, 0) scale(${sc})` }}>
      {children}
    </AbsoluteFill>
  );
};

const renderBeat = (bid: number, dur: number) => {
  switch (bid) {
    case 1: return <Beat01Hook dur={dur} />;
    case 2: return <Beat02NsaWarning dur={dur} />;
    case 3: return <Beat03MarketCrash dur={dur} />;
    case 4: return <Beat04CrashCanyon3D dur={dur} />;
    case 5: return <Beat05ShorsAlgorithm dur={dur} />;
    case 6: return <Beat06HardwareProof dur={dur} />;
    case 7: return <Beat07ExposedCoins dur={dur} />;
    case 8: return <Beat08IndiaTaxTrap dur={dur} />;
    case 9: return <Beat09NotHackedTwist dur={dur} />;
    case 10: return <Beat10Outro dur={dur} />;
    default: return <Beat01Hook dur={dur} />;
  }
};

export const EpisodeBtcQuantum: React.FC = () => {
  const frame = useCurrentFrame();
  const activeBeat =
    BEATS.find((b) => frame >= b.start_frame && frame < b.end_frame) || BEATS[BEATS.length - 1];
  const activeIdx = Math.max(0, BEATS.indexOf(activeBeat));
  const mood: DeskMood = BEAT_MOOD[activeBeat?.beat_id || 1] || "dark_mat";

  const inOutroTail = TAIL_FRAMES > 0 && frame >= AUDIO_FRAMES;
  const outroProg = inOutroTail
    ? interpolate(frame, [AUDIO_FRAMES, BTC_QUANTUM_TOTAL_FRAMES], [0, 1], CLAMP)
    : 0;
  const stageScale = inOutroTail ? interpolate(outroProg, [0, 1], [1.0, 0.96]) : 1.0;
  const captionOpacity = inOutroTail
    ? interpolate(frame, [AUDIO_FRAMES, AUDIO_FRAMES + 10], [1, 0], CLAMP)
    : 1;
  // Smooth 0.6s (18 frames @ 30fps) fade-to-black at end
  const fadeBlack =
    TAIL_FRAMES > 0
      ? interpolate(
          frame,
          [Math.max(AUDIO_FRAMES, BTC_QUANTUM_TOTAL_FRAMES - 18), BTC_QUANTUM_TOTAL_FRAMES],
          [0, 1],
          CLAMP
        )
      : 0;

  return (
    <ArchivalDeskSurface mood={mood}>
      {/* Subtle blueprint steel-grid sheen for ai_tech theme pack */}
      <AbsoluteFill
        style={{
          backgroundImage:
            "linear-gradient(rgba(34,211,238,0.04) 1px, transparent 1px), linear-gradient(90deg, rgba(34,211,238,0.04) 1px, transparent 1px)",
          backgroundSize: "64px 64px",
          pointerEvents: "none",
        }}
      />

      <AbsoluteFill style={{ transform: `scale(${stageScale})`, transformOrigin: "center center" }}>
        {BEATS.map((b, idx) => {
          const isLast = idx === BEATS.length - 1;
          const dur = Math.max(15, b.duration_frames) + (isLast ? TAIL_FRAMES : 0);
          return (
            <React.Fragment key={b.beat_id}>
              <Sequence from={Math.max(0, b.start_frame)} durationInFrames={dur}>
                <BeatCameraWhip dur={dur} beatId={b.beat_id}>
                  {renderBeat(b.beat_id, dur)}
                </BeatCameraWhip>
              </Sequence>
              <StudioSfxTrigger
                sfxPaths={SFX_PATHS}
                kind={BEAT_SFX[b.beat_id] || "whoosh"}
                atFrame={Math.max(0, b.start_frame)}
                volume={0.22}
                durationFrames={24}
              />
            </React.Fragment>
          );
        })}
      </AbsoluteFill>

      {/* Closing CTA Lockup during 1.8s Outro Tail */}
      {inOutroTail && (
        <div
          style={{
            position: "absolute",
            left: 48,
            right: 48,
            top: 1510,
            bottom: 138,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            opacity: interpolate(frame, [AUDIO_FRAMES, AUDIO_FRAMES + 10], [0, 1], CLAMP),
            transform: `translateY(${interpolate(frame, [AUDIO_FRAMES, AUDIO_FRAMES + 12], [18, 0], CLAMP)}px)`,
            zIndex: 75,
            pointerEvents: "none",
          }}
        >
          <div
            style={{
              backgroundColor: "rgba(4,8,18,0.95)",
              border: `3px solid ${BTCQ_THEME.cyan}`,
              borderRadius: 18,
              padding: "18px 34px",
              textAlign: "center",
              boxShadow: "0 20px 48px rgba(0,0,0,0.75)",
            }}
          >
            <div style={{ fontFamily: FONT_SANS, fontSize: 33, fontWeight: 800, color: "#FFFFFF", lineHeight: 1.2 }}>
              क्या बिटकॉइन क्वांटम रेस जीत पाएगा? कमेंट में बताएं
            </div>
            <div
              style={{
                display: "inline-block",
                marginTop: 10,
                padding: "4px 16px",
                borderRadius: 999,
                backgroundColor: "rgba(34,211,238,0.2)",
                fontFamily: FONT_MONO,
                fontSize: 15,
                fontWeight: 900,
                color: BTCQ_THEME.cyan,
                letterSpacing: "0.08em",
              }}
            >
              AI · QUANTUM · BITCOIN 2026
            </div>
          </div>
        </div>
      )}

      <AnimatedFilmGrain opacity={0.04} isDark seed={41} />
      <EditorialVignette strength={0.34} color="rgba(4, 8, 18, 1)" />

      <SegmentedProgress
        totalFrames={BTC_QUANTUM_TOTAL_FRAMES}
        activeIdx={activeIdx}
        totalBeats={BEATS.length}
        kicker="AI & QUANTUM · BITCOIN 2026"
        isLight={false}
        palette={BTCQ_STUDIO_PALETTE}
      />

      <div style={{ opacity: captionOpacity }}>
        <AdaptiveCaptions segments={CAPTIONS} isLight={false} palette={BTCQ_STUDIO_PALETTE} />
      </div>

      <AbsoluteFill style={{ zIndex: 85, pointerEvents: "none" }}>
        <LiveEditionBrand outroDurationSec={1.8} />
      </AbsoluteFill>

      {fadeBlack > 0 && (
        <AbsoluteFill style={{ backgroundColor: "#000000", opacity: fadeBlack, zIndex: 99, pointerEvents: "none" }} />
      )}
    </ArchivalDeskSurface>
  );
};
