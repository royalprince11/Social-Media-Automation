import React from "react";
import { AbsoluteFill, interpolate, Sequence, spring, useCurrentFrame, useVideoConfig } from "remotion";
import timingsData from "./timings.json";
import {
  Beat01QrBridge,
  Beat02IndiaCanadaMap,
  Beat03CepaPressProof,
  Beat04GlobalNetwork,
  Beat05UpiGrowthCurve,
} from "./BeatsPart1";
import {
  Beat06DailyScaleToronto,
  Beat07RemittanceWaffle,
  Beat08PaymentRailFlow,
  Beat09CepaTimeline,
  Beat10MumbaiOutro,
} from "./BeatsPart2";
import { AnimatedFilmGrain, EditorialVignette } from "../../components/EditorialTextures";
import { ArchivalDeskSurface, type DeskMood } from "../../components/EditorialDeskKit";
import { CLAMP, FINANCE_THEME as T, FONT_MONO, FONT_SANS } from "./theme";

export interface UpiCaptionWord {
  text: string;
  startFrame: number;
  endFrame: number;
}

export interface UpiCaptionSeg {
  startFrame: number;
  endFrame: number;
  words: UpiCaptionWord[];
}

export interface UpiBeatTiming {
  beat_id: number;
  role: string;
  spoken_text: string;
  start_frame: number;
  end_frame: number;
  duration_frames: number;
}

export const UPI_CANADA_TOTAL_FRAMES = Number(timingsData.total_frames) || 1500;
const BEATS: UpiBeatTiming[] = timingsData.beats as UpiBeatTiming[];
const RAW_CAPTIONS: UpiCaptionSeg[] = timingsData.captions as UpiCaptionSeg[];

/* Match desk surface mood per beat for continuous tactile world shifts */
const BEAT_DESK_MOOD: Record<number, DeskMood> = {
  1: "dark_mat",
  2: "dark_mat",
  3: "warm_archive",
  4: "corkboard",
  5: "dark_mat",
  6: "dark_mat",
  7: "dark_mat",
  8: "dark_mat",
  9: "warm_archive",
  10: "dark_mat",
};

/**
 * Reusable Devanagari Caption Acronym Merger:
 * Joins spaced Devanagari (`यू पी आई`, `यू ए ई`, `पी एम`) back into clean single
 * words (`यूपीआई`, `यूएई`, `पीएम`) BEFORE grouping into pills so captions never split mid-acronym.
 */
const ACRONYM_SEQUENCES: Array<[string[], string]> = [
  [["एन", "पी", "सी", "आई"], "एनपीसीआई"],
  [["यू", "पी", "आई"], "यूपीआई"],
  [["यू", "ए", "ई"], "यूएई"],
  [["आर", "बी", "आई"], "आरबीआई"],
  [["एस", "बी", "आई"], "एसबीआई"],
  [["जी", "डी", "पी"], "जीडीपी"],
  [["ई", "एम", "आई"], "ईएमआई"],
  [["आई", "पी", "ओ"], "आईपीओ"],
  [["ए", "आई"], "एआई"],
  [["पी", "एम"], "पीएम"],
  [["यू", "एस"], "यूएस"],
  [["यू", "के"], "यूके"],
  [["से", "बी"], "सेबी"],
];

function buildJoinedBeatCaptions(
  rawSegs: UpiCaptionSeg[],
  beats: UpiBeatTiming[]
): UpiCaptionSeg[] {
  const allWords: UpiCaptionWord[] = rawSegs.flatMap((s) => s.words || []);
  const result: UpiCaptionSeg[] = [];

  for (const beat of beats) {
    const bWords = allWords
      .filter((w) => {
        const mid = (w.startFrame + w.endFrame) / 2;
        return mid >= beat.start_frame && mid < beat.end_frame;
      })
      .map((w) => ({ ...w }));

    const merged: UpiCaptionWord[] = [];
    let i = 0;
    while (i < bWords.length) {
      let matched = false;
      for (const [seq, joined] of ACRONYM_SEQUENCES) {
        if (i + seq.length <= bWords.length) {
          let ok = true;
          for (let k = 0; k < seq.length; k++) {
            if (bWords[i + k].text.trim() !== seq[k]) {
              ok = false;
              break;
            }
          }
          if (ok) {
            merged.push({
              text: joined,
              startFrame: bWords[i].startFrame,
              endFrame: bWords[i + seq.length - 1].endFrame,
            });
            i += seq.length;
            matched = true;
            break;
          }
        }
      }
      if (!matched) {
        merged.push(bWords[i]);
        i += 1;
      }
    }

    const chunks: UpiCaptionWord[][] = [];
    let idx = 0;
    while (idx < merged.length) {
      const rem = merged.length - idx;
      const take = rem === 4 ? 2 : Math.min(3, rem);
      chunks.push(merged.slice(idx, idx + take));
      idx += take;
    }
    for (const ch of chunks) {
      result.push({
        startFrame: ch[0].startFrame,
        endFrame: ch[ch.length - 1].endFrame,
        words: ch,
      });
    }
  }
  return result;
}

const CAPTIONS: UpiCaptionSeg[] = buildJoinedBeatCaptions(RAW_CAPTIONS, BEATS);

/* Strict Band 1: Editorial Press Chrome ONLY (y: 0..160px) — adapts ink to dark/light desk */
const TopChrome: React.FC<{ totalFrames: number; activeIdx: number; totalBeats: number; isLight: boolean }> = ({
  totalFrames,
  activeIdx,
  totalBeats,
  isLight,
}) => {
  const frame = useCurrentFrame();
  const pct = Math.min(100, (frame / Math.max(1, totalFrames)) * 100);
  const ink = isLight ? "#1A1714" : "#FAF5E8";
  const line = isLight ? "#1A1714" : "rgba(250,245,232,0.34)";
  const dotOff = isLight ? "rgba(26,23,20,0.22)" : "rgba(250,245,232,0.24)";

  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        right: 0,
        height: 160,
        padding: "0 44px",
        display: "flex",
        flexDirection: "column",
        justifyContent: "flex-end",
        paddingBottom: 18,
        zIndex: 50,
        pointerEvents: "none",
      }}
    >
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 9, backgroundColor: isLight ? "rgba(26,23,20,0.12)" : "rgba(255,255,255,0.12)" }}>
        <div
          style={{
            height: "100%",
            width: `${pct}%`,
            background: `linear-gradient(90deg, ${T.emeraldBright}, #FCD34D)`,
          }}
        />
      </div>

      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          borderBottom: `2px solid ${line}`,
          paddingBottom: 12,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <span style={{ width: 12, height: 12, borderRadius: 99, backgroundColor: isLight ? T.emerald : "#6EE7B7" }} />
          <span style={{ fontFamily: FONT_MONO, fontSize: 18, fontWeight: 900, letterSpacing: "0.14em", color: ink }}>
            INDIA FINANCE BRIEF · DEC 2026
          </span>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          {Array.from({ length: totalBeats }).map((_, i) => (
            <span
              key={i}
              style={{
                width: i === activeIdx ? 28 : 9,
                height: 9,
                borderRadius: 99,
                backgroundColor:
                  i === activeIdx
                    ? isLight ? T.emerald : "#FCD34D"
                    : i < activeIdx
                    ? T.emeraldBright
                    : dotOff,
              }}
            />
          ))}
        </div>
      </div>
    </div>
  );
};

/* ZERO-BLANK-OPENING Camera Whip Transition inside Band 2 (y: 176..1496px) */
const BeatCameraWhip: React.FC<{ dur: number; beatId: number; children: React.ReactNode }> = ({
  dur,
  beatId,
  children,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  // Always opacity 1 on frame 0 — ZERO blank opening frames! Crisp spring camera settle only.
  const whip = spring({ frame, fps, config: { damping: 20, stiffness: 260, mass: 0.65 } });
  const slideX = beatId === 1 ? 0 : (beatId % 2 === 0 ? 1 : -1) * (1 - whip) * 38;
  const sc = beatId === 1 ? 1.0 : 1.035 - whip * 0.035;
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

/* Strict Band 3: Synced Joined-Acronym Devanagari Captions ONLY (y: 1520..1780px) */
const SyncedDevanagariCaptions: React.FC<{ segments: UpiCaptionSeg[]; isLight: boolean }> = ({
  segments,
  isLight,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const seg = segments.find((s) => frame >= s.startFrame && frame <= s.endFrame);
  if (!seg || !seg.words?.length) return null;

  const pop = spring({
    frame: Math.max(0, frame - seg.startFrame),
    fps,
    config: { damping: 16, stiffness: 300, mass: 0.5 },
  });

  return (
    <div
      style={{
        position: "absolute",
        top: 1520,
        bottom: 140,
        left: 40,
        right: 40,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        pointerEvents: "none",
        zIndex: 70,
        transform: `translateY(${(1 - pop) * 10}px) scale(${0.96 + pop * 0.04})`,
      }}
    >
      <div
        style={{
          display: "inline-flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "center",
          gap: "6px 10px",
          padding: "14px 26px",
          borderRadius: 12,
          backgroundColor: isLight ? "#1A1714" : "#FAF4E6",
          border: `3px solid ${isLight ? "#FAF4E6" : "#1A1714"}`,
          boxShadow: "0 14px 32px rgba(0,0,0,0.34)",
          maxWidth: "96%",
        }}
      >
        {seg.words.map((w, wi) => {
          const isActive = frame >= w.startFrame && frame <= w.endFrame;
          return (
            <span
              key={wi}
              style={{
                fontFamily: FONT_SANS,
                fontSize: 42,
                fontWeight: 800,
                lineHeight: 1.24,
                padding: isActive ? "2px 12px" : "2px 4px",
                borderRadius: 7,
                backgroundColor: isActive ? (isLight ? "#F59E0B" : T.emerald) : "transparent",
                color: isActive ? (isLight ? "#141210" : "#FFFFFF") : (isLight ? "#FAF5E8" : "#141210"),
              }}
            >
              {w.text}
            </span>
          );
        })}
      </div>
    </div>
  );
};

const renderBeatComponent = (bid: number, dur: number) => {
  switch (bid) {
    case 1: return <Beat01QrBridge dur={dur} />;
    case 2: return <Beat02IndiaCanadaMap dur={dur} />;
    case 3: return <Beat03CepaPressProof dur={dur} />;
    case 4: return <Beat04GlobalNetwork dur={dur} />;
    case 5: return <Beat05UpiGrowthCurve dur={dur} />;
    case 6: return <Beat06DailyScaleToronto dur={dur} />;
    case 7: return <Beat07RemittanceWaffle dur={dur} />;
    case 8: return <Beat08PaymentRailFlow dur={dur} />;
    case 9: return <Beat09CepaTimeline dur={dur} />;
    case 10: return <Beat10MumbaiOutro dur={dur} />;
    default: return <Beat01QrBridge dur={dur} />;
  }
};

export const EpisodeUpiCanada: React.FC = () => {
  const frame = useCurrentFrame();
  const activeBeat =
    BEATS.find((b) => frame >= b.start_frame && frame < b.end_frame) || BEATS[BEATS.length - 1];
  const activeIdx = Math.max(0, BEATS.indexOf(activeBeat));
  const mood: DeskMood = BEAT_DESK_MOOD[activeBeat?.beat_id || 1] || "dark_mat";
  const isLight = mood === "warm_archive";

  return (
    <ArchivalDeskSurface mood={mood}>
      {/* Band 2: Mixed-Media + Real 3D Stage strictly 176..1496px */}
      {BEATS.map((b) => (
        <Sequence
          key={b.beat_id}
          from={b.start_frame}
          durationInFrames={Math.max(15, b.duration_frames)}
        >
          <BeatCameraWhip dur={Math.max(15, b.duration_frames)} beatId={b.beat_id}>
            {renderBeatComponent(b.beat_id, Math.max(15, b.duration_frames))}
          </BeatCameraWhip>
        </Sequence>
      ))}

      {/* Lean narrow-band cached film grain (6-frame boil -> crisp & <50MB H.264) */}
      <AnimatedFilmGrain opacity={isLight ? 0.055 : 0.045} isDark={!isLight} seed={15} />
      <EditorialVignette strength={isLight ? 0.22 : 0.34} color="rgba(12, 10, 8, 1)" />

      {/* Band 1: Press Chrome strictly 0..160px */}
      <TopChrome
        totalFrames={UPI_CANADA_TOTAL_FRAMES}
        activeIdx={activeIdx}
        totalBeats={BEATS.length}
        isLight={isLight}
      />

      {/* Band 3: Synced Joined-Acronym Devanagari Captions strictly 1520..1780px */}
      <SyncedDevanagariCaptions segments={CAPTIONS} isLight={isLight} />
    </ArchivalDeskSurface>
  );
};
