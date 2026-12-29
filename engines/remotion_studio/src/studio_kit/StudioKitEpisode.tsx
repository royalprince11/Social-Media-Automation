import React from "react";
import { AbsoluteFill, Audio, interpolate, Sequence, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { ArchivalDeskSurface } from "../components/EditorialDeskKit";
import { AnimatedFilmGrain, EditorialVignette } from "../components/EditorialTextures";
import { AccountabilityStack } from "./AccountabilityStack";
import { AdaptiveCaptions, buildJoinedBeatCaptions } from "./AdaptiveCaptions";
import { BarChart3D } from "./BarChart3D";
import { CollageGrid } from "./CollageGrid";
import { CounterSkyline } from "./CounterSkyline";
import { HeroPoster } from "./HeroPoster";
import { LiveEditionBrand } from "./LiveEditionBrand";
import { MapOrGlobeCorridor } from "./MapOrGlobeCorridor";
import { MapPinPolaroid } from "./MapPinPolaroid";
import { NewspaperBroadsheet } from "./NewspaperBroadsheet";
import { NewspaperQuote } from "./NewspaperQuote";
import { NumberedCauseCards } from "./NumberedCauseCards";
import { OutroCard } from "./OutroCard";
import { PinnedTimeline } from "./PinnedTimeline";
import { SegmentedProgress } from "./SegmentedProgress";
import { pickTransitionSfx, StudioSfxTrigger } from "./sfx";
import { SocialPostCard } from "./SocialPostCard";
import { SplitCompare } from "./SplitCompare";
import { CLAMP, FONT_DISPLAY, FONT_MONO, FONT_SANS, getPalette } from "./tokens";
import {
  isCreamBeat,
  resolveDeskMood,
  resolveMediaSrc,
  type StudioBeatSpec,
  type StudioKitProps,
  type StudioPalette,
  type StudioRenderMode,
} from "./types";
import { VerticalCrossSection } from "./VerticalCrossSection";
import { VideoClipBeat } from "./VideoClipBeat";
import { WaffleGrid3D } from "./WaffleGrid3D";

/** Zero-blank-opening camera settle inside Band 2 (opacity 1 on frame 0). */
export const BeatCameraWhip: React.FC<{
  dur: number;
  beatIdx: number;
  children: React.ReactNode;
}> = ({ dur, beatIdx, children }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const whip = spring({ frame, fps, config: { damping: 14, stiffness: 360, mass: 0.55 } });
  const slideX = beatIdx === 0 ? 0 : (beatIdx % 2 === 1 ? 1 : -1) * (1 - whip) * 58;
  const sc = beatIdx === 0 ? 1.0 : 1.06 - whip * 0.06;
  const fadeOut = interpolate(frame, [Math.max(8, dur - 3), dur], [1, 0.9], CLAMP);

  return (
    <AbsoluteFill
      style={{
        opacity: fadeOut,
        transform: `translate3d(${slideX}px, 0, 0) scale(${sc})`,
      }}
    >
      {children}
    </AbsoluteFill>
  );
};

export const renderStudioBeat = (
  beat: StudioBeatSpec,
  palette: StudioPalette,
  renderMode: StudioRenderMode = "local_3d"
) => {
  switch (beat.template) {
    case "HeroPoster":
      return <HeroPoster beat={beat} palette={palette} />;
    case "MapOrGlobeCorridor":
      return <MapOrGlobeCorridor beat={beat} palette={palette} renderMode={renderMode} />;
    case "NewspaperQuote":
      return <NewspaperQuote beat={beat} palette={palette} />;
    case "NewspaperBroadsheet":
      return <NewspaperBroadsheet beat={beat} palette={palette} />;
    case "CollageGrid":
      return <CollageGrid beat={beat} palette={palette} />;
    case "BarChart3D":
      return <BarChart3D beat={beat} palette={palette} renderMode={renderMode} />;
    case "CounterSkyline":
      return <CounterSkyline beat={beat} palette={palette} />;
    case "WaffleGrid3D":
      return <WaffleGrid3D beat={beat} palette={palette} renderMode={renderMode} />;
    case "SplitCompare":
      return <SplitCompare beat={beat} palette={palette} />;
    case "PinnedTimeline":
      return <PinnedTimeline beat={beat} palette={palette} />;
    case "VerticalCrossSection":
      return <VerticalCrossSection beat={beat} palette={palette} />;
    case "NumberedCauseCards":
      return <NumberedCauseCards beat={beat} palette={palette} />;
    case "MapPinPolaroid":
      return <MapPinPolaroid beat={beat} palette={palette} />;
    case "AccountabilityStack":
      return <AccountabilityStack beat={beat} palette={palette} />;
    case "VideoClipBeat":
      return <VideoClipBeat beat={beat} palette={palette} />;
    case "SocialPostCard":
      return <SocialPostCard beat={beat} palette={palette} />;
    case "OutroCard":
      return <OutroCard beat={beat} palette={palette} />;
    default:
      return <HeroPoster beat={beat} palette={palette} />;
  }
};

export const STUDIO_KIT_DEFAULT_PROPS: StudioKitProps = {
  title: "StudioKit Preview",
  kicker: "INDIA BRIEFING · 2026",
  niche_world: "finance_business",
  renderMode: "cloud_2d",
  fps: 30,
  total_frames: 336,
  outro_tail_frames: 66,
  beats: [
    {
      id: 1,
      template: "BarChart3D",
      start_frame: 0,
      duration_frames: 90,
      eyebrow: "MONTHLY TREND · 2026",
      headline: "RECORD PEAK",
      stat_from: 23.0,
      stat_to: 25.47,
      stat_decimals: 2,
      stat_suffix: "B",
      stat_label: "PEAK VOLUME INDEX",
      source_credit: "NPCI",
      stamp: "VERIFIED",
      bars: [
        { label: "JUL", valueLabel: "23.66B", value: 23.66 },
        { label: "SEP", valueLabel: "24.07B", value: 24.07 },
        { label: "OCT", valueLabel: "25.47B", value: 25.47, isPeak: true },
        { label: "NOV", valueLabel: "24.72B", value: 24.72 },
      ],
    },
    {
      id: 2,
      template: "NewspaperQuote",
      theme: "cream",
      start_frame: 90,
      duration_frames: 90,
      eyebrow: "PRESS ARCHIVE · 2026",
      headline: "OFFICIAL STATEMENT",
      masthead: "NEWSPAPER EXCLUSIVE",
      date_label: "2026 EDITION",
      quote: "The framework sets clear benchmarks for transparent review and measured rollout across states.",
      highlight_phrase: "clear benchmarks for transparent review",
      quote_author: "Press Information Bureau",
      quote_role: "Official Release",
      source_credit: "PIB INDIA",
      stamp: "REPORTED",
    },
    {
      id: 3,
      template: "VerticalCrossSection",
      start_frame: 180,
      duration_frames: 90,
      eyebrow: "SUBSURFACE PROFILE",
      headline: "400M DEPTH PROFILE",
      depth_unit: "m",
      depth_layers: [
        { depth: "0", label: "SURFACE" },
        { depth: "150", label: "UPPER DRIFT" },
        { depth: "280", label: "MID LEVEL" },
        { depth: "400", label: "TARGET ZONE", highlight: true },
      ],
      highlight_zone_label: "TARGET CHAMBER",
      highlight_zone_value: "400M DEEP",
      highlight_zone_sub: "Illustrative vertical cutaway",
      source_credit: "STUDIOKIT",
    },
  ],
  captions: [
    {
      startFrame: 0,
      endFrame: 88,
      words: [
        { text: "देखिए", startFrame: 0, endFrame: 28 },
        { text: "25.47B", startFrame: 29, endFrame: 58 },
        { text: "रिकॉर्ड", startFrame: 59, endFrame: 88 },
      ],
    },
  ],
};

export const StudioKitEpisode: React.FC<StudioKitProps> = ({
  title,
  kicker = "INDIA BRIEFING · 2026",
  niche_world = "finance_business",
  renderMode = "cloud_2d",
  total_frames,
  outro_tail_frames = 66,
  outro_cta = "Aapki kya ray hai? Comments mein batao",
  bgm_src,
  bgm_volume = 0.085,
  beats = [],
  captions = [],
  sfx_paths,
  sfx_volume = 0.22,
}) => {
  const frame = useCurrentFrame();
  const palette = getPalette(niche_world);
  const safeBeats = beats.length > 0 ? beats : STUDIO_KIT_DEFAULT_PROPS.beats;
  const lastBeatEnd = Math.max(...safeBeats.map((b) => b.start_frame + Math.max(12, b.duration_frames)));
  // Structurally guarantee >= 2.0s (60 frames) animated Newspaper Exclusive outro tail on every render.
  const tailFrames = Math.max(60, Math.min(75, Number.isFinite(Number(outro_tail_frames)) && Number(outro_tail_frames) > 0 ? Number(outro_tail_frames) : 66));
  const computedTotal = Math.max(lastBeatEnd + tailFrames, Number(total_frames) || 0);

  const inOutroTail = tailFrames > 0 && frame >= lastBeatEnd;
  const outroProg = inOutroTail ? interpolate(frame, [lastBeatEnd, computedTotal], [0, 1], CLAMP) : 0;
  const captionOpacity = inOutroTail ? interpolate(frame, [lastBeatEnd, lastBeatEnd + 10], [1, 0], CLAMP) : 1;
  // Never dip the mandatory Newspaper Exclusive end banner into a pure black frame.
  const fadeBlack = 0;
  // Gentle continuous zoom-out across the closing tail
  const stageScale = inOutroTail ? interpolate(outroProg, [0, 1], [1.0, 0.96]) : 1.0;

  const activeBeat =
    safeBeats.find(
      (b) => frame >= b.start_frame && frame < b.start_frame + Math.max(12, b.duration_frames)
    ) || safeBeats[safeBeats.length - 1];
  const activeIdx = Math.max(0, safeBeats.indexOf(activeBeat));
  const mood = resolveDeskMood(activeBeat, palette);
  const isLight = isCreamBeat(activeBeat);
  const joinedCaptions = buildJoinedBeatCaptions(captions, safeBeats);
  const bgmResolved = resolveMediaSrc(bgm_src);

  // Low-volume BGM bed smoothly ducking to 0 over the 1.8s outro tail
  const getBgmVol = (f: number) => {
    const base = Math.max(0, Math.min(0.18, bgm_volume));
    const fadeIn = interpolate(f, [0, 24], [0, 1], CLAMP);
    const fadeOut = tailFrames > 0 ? interpolate(f, [lastBeatEnd, computedTotal], [1, 0], CLAMP) : 1;
    return base * fadeIn * fadeOut;
  };

  return (
    <ArchivalDeskSurface mood={mood}>
      {/* Subtle ducked ambient BGM bed (fades cleanly to 0 across outro tail) */}
      {bgmResolved && <Audio src={bgmResolved} volume={getBgmVol} loop />}

      {/* Band 2: Prop-driven editorial templates strictly y: 176..1496px */}
      <AbsoluteFill style={{ transform: `scale(${stageScale})`, transformOrigin: "center center" }}>
        {safeBeats.map((b, idx) => {
          const isLast = idx === safeBeats.length - 1;
          const dur = Math.max(15, Number(b.duration_frames) || 90) + (isLast ? tailFrames : 0);
          return (
            <React.Fragment key={`${b.id}-${idx}`}>
              <Sequence from={Math.max(0, Math.round(b.start_frame))} durationInFrames={dur}>
                <BeatCameraWhip dur={dur} beatIdx={idx}>
                  {renderStudioBeat(b, palette, renderMode)}
                </BeatCameraWhip>
              </Sequence>
              <StudioSfxTrigger
                sfxPaths={sfx_paths}
                kind={pickTransitionSfx(b.template, idx)}
                atFrame={Math.max(0, Math.round(b.start_frame))}
                volume={sfx_volume}
                durationFrames={24}
              />
            </React.Fragment>
          );
        })}
      </AbsoluteFill>

      {/* Subtle closing CTA lockup during the 1.8s outro tail (visibly animated in BEFORE 0.6s fade-to-black) */}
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
            gap: 10,
            opacity: interpolate(frame, [lastBeatEnd, lastBeatEnd + 10], [0, 1], CLAMP),
            transform: `translateY(${interpolate(frame, [lastBeatEnd, lastBeatEnd + 12], [18, 0], CLAMP)}px) scale(${interpolate(frame, [lastBeatEnd, lastBeatEnd + 12], [0.94, 1], CLAMP)})`,
            zIndex: 75,
            pointerEvents: "none",
          }}
        >
          <div
            style={{
              backgroundColor: "rgba(10,12,18,0.95)",
              border: `3px solid ${palette.accentBright}`,
              borderRadius: 18,
              padding: "18px 36px",
              textAlign: "center",
              boxShadow: "0 20px 48px rgba(0,0,0,0.72)",
            }}
          >
            <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 800, color: "#FFFFFF", lineHeight: 1.2 }}>
              {outro_cta}
            </div>
            <div
              style={{
                display: "inline-block",
                marginTop: 10,
                padding: "4px 14px",
                borderRadius: 999,
                backgroundColor: `${palette.primary}CC`,
                fontFamily: FONT_MONO,
                fontSize: 15,
                fontWeight: 900,
                color: palette.accentBright,
                letterSpacing: "0.08em",
              }}
            >
              {`${kicker || title}`.slice(0, 40).toUpperCase()}
            </div>
          </div>
        </div>
      )}

      {/* Tactile film grain & subtle vignette */}
      <AnimatedFilmGrain opacity={isLight ? 0.055 : 0.045} isDark={!isLight} seed={15} />
      <EditorialVignette strength={isLight ? 0.22 : 0.34} color="rgba(12, 10, 8, 1)" />

      {/* Band 1: Press Chrome + Multi-Segment Progress Bar (y: 0..160px) */}
      <SegmentedProgress
        totalFrames={computedTotal}
        activeIdx={activeIdx}
        totalBeats={safeBeats.length}
        kicker={kicker}
        isLight={isLight}
        palette={palette}
      />

      {/* Band 3: Adaptive Dark/Cream Word-by-Word Captions (smooth fade out at outro tail) */}
      <div style={{ opacity: captionOpacity }}>
        <AdaptiveCaptions segments={joinedCaptions} isLight={isLight} palette={palette} />
      </div>

      {/* Mandatory animated Newspaper Exclusive outro (2.0-2.5s, cannot be omitted) */}
      <AbsoluteFill style={{ zIndex: 85, pointerEvents: "none" }}>
        <LiveEditionBrand showOutro={true} outroDurationSec={Math.max(2.0, Math.min(2.5, tailFrames / 30))} />
      </AbsoluteFill>

      {fadeBlack > 0 && (
        <AbsoluteFill style={{ backgroundColor: "#000000", opacity: fadeBlack, zIndex: 99, pointerEvents: "none" }} />
      )}
    </ArchivalDeskSurface>
  );
};
