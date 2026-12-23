import React from "react";
import { AbsoluteFill, interpolate, Sequence, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { ArchivalDeskSurface } from "../components/EditorialDeskKit";
import { AnimatedFilmGrain, EditorialVignette } from "../components/EditorialTextures";
import { AdaptiveCaptions, buildJoinedBeatCaptions } from "./AdaptiveCaptions";
import { BarChart3D } from "./BarChart3D";
import { CollageGrid } from "./CollageGrid";
import { CounterSkyline } from "./CounterSkyline";
import { HeroPoster } from "./HeroPoster";
import { MapOrGlobeCorridor } from "./MapOrGlobeCorridor";
import { NewspaperQuote } from "./NewspaperQuote";
import { OutroCard } from "./OutroCard";
import { PinnedTimeline } from "./PinnedTimeline";
import { SegmentedProgress } from "./SegmentedProgress";
import { pickTransitionSfx, StudioSfxTrigger } from "./sfx";
import { SplitCompare } from "./SplitCompare";
import { CLAMP, getPalette } from "./tokens";
import {
  isCreamBeat,
  resolveDeskMood,
  type StudioBeatSpec,
  type StudioKitProps,
  type StudioPalette,
} from "./types";
import { WaffleGrid3D } from "./WaffleGrid3D";

/** Zero-blank-opening camera settle inside Band 2 (opacity 1 on frame 0). */
export const BeatCameraWhip: React.FC<{
  dur: number;
  beatIdx: number;
  children: React.ReactNode;
}> = ({ dur, beatIdx, children }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const whip = spring({ frame, fps, config: { damping: 20, stiffness: 260, mass: 0.65 } });
  const slideX = beatIdx === 0 ? 0 : (beatIdx % 2 === 1 ? 1 : -1) * (1 - whip) * 38;
  const sc = beatIdx === 0 ? 1.0 : 1.035 - whip * 0.035;
  const fadeOut = interpolate(frame, [Math.max(10, dur - 4), dur], [1, 0.88], CLAMP);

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

export const renderStudioBeat = (beat: StudioBeatSpec, palette: StudioPalette) => {
  switch (beat.template) {
    case "HeroPoster":
      return <HeroPoster beat={beat} palette={palette} />;
    case "MapOrGlobeCorridor":
      return <MapOrGlobeCorridor beat={beat} palette={palette} />;
    case "NewspaperQuote":
      return <NewspaperQuote beat={beat} palette={palette} />;
    case "CollageGrid":
      return <CollageGrid beat={beat} palette={palette} />;
    case "BarChart3D":
      return <BarChart3D beat={beat} palette={palette} />;
    case "CounterSkyline":
      return <CounterSkyline beat={beat} palette={palette} />;
    case "WaffleGrid3D":
      return <WaffleGrid3D beat={beat} palette={palette} />;
    case "SplitCompare":
      return <SplitCompare beat={beat} palette={palette} />;
    case "PinnedTimeline":
      return <PinnedTimeline beat={beat} palette={palette} />;
    case "OutroCard":
      return <OutroCard beat={beat} palette={palette} />;
    default:
      return <HeroPoster beat={beat} palette={palette} />;
  }
};

export const STUDIO_KIT_DEFAULT_PROPS: StudioKitProps = {
  title: "StudioKit Preview",
  kicker: "INDIA BRIEFING · 2026",
  niche_world: "finance_policy",
  fps: 30,
  total_frames: 270,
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
      masthead: "THE NATIONAL CHRONICLE",
      date_label: "2026 EDITION",
      quote: "The framework sets clear benchmarks for transparent review and measured rollout across states.",
      highlight_phrase: "clear benchmarks for transparent review",
      quote_author: "Official Briefing",
      quote_role: "Policy Desk",
      source_credit: "PIB INDIA",
      stamp: "REPORTED",
    },
    {
      id: 3,
      template: "SplitCompare",
      start_frame: 180,
      duration_frames: 90,
      eyebrow: "STRUCTURAL SHIFT",
      headline: "OLD MODEL VS NEW RAIL",
      old_title: "LEGACY PROCESS",
      old_badge: "SLOW · HOPS",
      old_tags: ["APPROVAL", "WAIT", "COST"],
      old_desc: "Multiple intermediary stops and slower settlement windows",
      new_title: "DIRECT LINK",
      new_badge: "FAST · CLEAR",
      new_from_code: "SRC",
      new_to_code: "DST",
      new_desc: "Streamlined path reducing turnaround overhead",
      source_credit: "BRIEFING DESK",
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
    {
      startFrame: 90,
      endFrame: 178,
      words: [
        { text: "आधिकारिक", startFrame: 90, endFrame: 120 },
        { text: "रिपोर्ट", startFrame: 121, endFrame: 148 },
        { text: "के अनुसार", startFrame: 149, endFrame: 178 },
      ],
    },
    {
      startFrame: 180,
      endFrame: 268,
      words: [
        { text: "पुराना", startFrame: 180, endFrame: 210 },
        { text: "बनाम", startFrame: 211, endFrame: 238 },
        { text: "नया सिस्टम", startFrame: 239, endFrame: 268 },
      ],
    },
  ],
};

export const StudioKitEpisode: React.FC<StudioKitProps> = ({
  kicker = "INDIA BRIEFING · 2026",
  niche_world = "finance_policy",
  total_frames,
  beats = [],
  captions = [],
  sfx_paths,
  sfx_volume = 0.22,
}) => {
  const frame = useCurrentFrame();
  const palette = getPalette(niche_world);
  const safeBeats = beats.length > 0 ? beats : STUDIO_KIT_DEFAULT_PROPS.beats;
  const activeBeat =
    safeBeats.find(
      (b) => frame >= b.start_frame && frame < b.start_frame + Math.max(12, b.duration_frames)
    ) || safeBeats[safeBeats.length - 1];
  const activeIdx = Math.max(0, safeBeats.indexOf(activeBeat));
  const mood = resolveDeskMood(activeBeat, palette);
  const isLight = isCreamBeat(activeBeat);
  const joinedCaptions = buildJoinedBeatCaptions(captions, safeBeats);
  const computedTotal = Math.max(
    90,
    Number(total_frames) ||
      Math.max(...safeBeats.map((b) => b.start_frame + Math.max(12, b.duration_frames)))
  );

  return (
    <ArchivalDeskSurface mood={mood}>
      {/* Band 2: Prop-driven editorial templates strictly y: 176..1496px */}
      {safeBeats.map((b, idx) => {
        const dur = Math.max(15, Number(b.duration_frames) || 90);
        return (
          <React.Fragment key={`${b.id}-${idx}`}>
            <Sequence from={Math.max(0, Math.round(b.start_frame))} durationInFrames={dur}>
              <BeatCameraWhip dur={dur} beatIdx={idx}>
                {renderStudioBeat(b, palette)}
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

      {/* Band 3: Adaptive Dark/Cream Word-by-Word Captions (y: 1520..1780px) */}
      <AdaptiveCaptions segments={joinedCaptions} isLight={isLight} palette={palette} />
    </ArchivalDeskSurface>
  );
};
