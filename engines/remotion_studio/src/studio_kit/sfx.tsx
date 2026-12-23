import React from "react";
import { Audio, Sequence } from "remotion";
import { resolveMediaSrc, type StudioSfxPaths, type StudioTemplateName } from "./types";

export type StudioSfxKind = keyof StudioSfxPaths;

export function pickTransitionSfx(
  template: StudioTemplateName,
  beatIndex: number
): StudioSfxKind {
  if (beatIndex === 0) return "impact";
  if (template === "NewspaperQuote" || template === "PinnedTimeline") return "paper";
  if (template === "BarChart3D" || template === "WaffleGrid3D" || template === "OutroCard") return "impact";
  if (template === "CollageGrid" || template === "SplitCompare") return "pop";
  return "whoosh";
}

/** Graceful silent-fallback SFX trigger — renders nothing if file path is absent. */
export const StudioSfxTrigger: React.FC<{
  sfxPaths?: StudioSfxPaths;
  kind: StudioSfxKind;
  atFrame: number;
  volume?: number;
  durationFrames?: number;
}> = ({ sfxPaths, kind, atFrame, volume = 0.22, durationFrames = 24 }) => {
  const raw = sfxPaths?.[kind];
  if (!raw || !String(raw).trim()) return null;
  const src = resolveMediaSrc(raw);
  if (!src) return null;

  return (
    <Sequence from={Math.max(0, Math.round(atFrame))} durationInFrames={Math.max(6, durationFrames)}>
      <Audio src={src} volume={Math.max(0, Math.min(1, volume))} />
    </Sequence>
  );
};
