import React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { FONT_SANS } from "./tokens";
import type { StudioBeatSpec, StudioCaptionSeg, StudioCaptionWord, StudioPalette } from "./types";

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
  [["इस", "रो"], "इसरो"],
];

/** Join spaced Devanagari acronyms back into clean caption words without splitting mid-acronym. */
export function buildJoinedBeatCaptions(
  rawSegs: StudioCaptionSeg[],
  beats: Array<Pick<StudioBeatSpec, "start_frame" | "duration_frames">>
): StudioCaptionSeg[] {
  const allWords: StudioCaptionWord[] = (rawSegs || []).flatMap((s) =>
    Array.isArray(s.words) ? s.words : []
  );
  if (allWords.length === 0) return rawSegs || [];

  const result: StudioCaptionSeg[] = [];
  for (const beat of beats) {
    const bStart = beat.start_frame;
    const bEnd = beat.start_frame + Math.max(12, beat.duration_frames);
    const bWords = allWords
      .filter((w) => {
        const mid = (w.startFrame + w.endFrame) / 2;
        return mid >= bStart && mid < bEnd;
      })
      .map((w) => ({ ...w }));

    const merged: StudioCaptionWord[] = [];
    let i = 0;
    while (i < bWords.length) {
      let matched = false;
      for (const [seq, joined] of ACRONYM_SEQUENCES) {
        if (i + seq.length <= bWords.length) {
          let ok = true;
          for (let k = 0; k < seq.length; k++) {
            if (String(bWords[i + k].text || "").trim() !== seq[k]) {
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

    let idx = 0;
    while (idx < merged.length) {
      const rem = merged.length - idx;
      const take = rem === 4 ? 2 : Math.min(3, rem);
      const ch = merged.slice(idx, idx + take);
      result.push({
        startFrame: ch[0].startFrame,
        endFrame: ch[ch.length - 1].endFrame,
        words: ch,
      });
      idx += take;
    }
  }
  return result.length > 0 ? result : rawSegs;
}

/** Band 3 (y: 1520..1780px): Word-by-word active-word highlight pill adapting to dark vs cream themes. */
export const AdaptiveCaptions: React.FC<{
  segments: StudioCaptionSeg[];
  isLight: boolean;
  palette?: Pick<StudioPalette, "primary" | "accentBright">;
}> = ({ segments, isLight, palette }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const seg = (segments || []).find((s) => frame >= s.startFrame && frame <= s.endFrame);
  if (!seg || !seg.words?.length) return null;

  const pop = spring({
    frame: Math.max(0, frame - seg.startFrame),
    fps,
    config: { damping: 16, stiffness: 300, mass: 0.5 },
  });

  const activeBgLight = palette?.accentBright || "#F59E0B";
  const activeBgDark = palette?.primary || "#065F46";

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
                backgroundColor: isActive
                  ? isLight
                    ? activeBgLight
                    : activeBgDark
                  : "transparent",
                color: isActive
                  ? isLight
                    ? "#141210"
                    : "#FFFFFF"
                  : isLight
                  ? "#FAF5E8"
                  : "#141210",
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
