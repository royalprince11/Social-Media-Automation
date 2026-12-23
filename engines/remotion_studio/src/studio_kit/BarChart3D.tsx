import React from "react";
import { Img, interpolate, useCurrentFrame } from "remotion";
import { DeskStamp, TapeStripLabel } from "../components/EditorialDeskKit";
import { ThreeExtrudedBars3D, type Bar3DDatum } from "../components/ThreeEditorialScenes";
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

/** Template 5: Real Three.js rising 3D bars + peak highlight + rolling headline stat. */
export const BarChart3D: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const dur = Math.max(30, beat.duration_frames || 130);
  const photoSrc = resolveMediaSrc(beat.photo);

  const rawBars: Bar3DDatum[] =
    beat.bars && beat.bars.length >= 2
      ? beat.bars.slice(0, 5)
      : [
          { label: "Q1", valueLabel: "42", value: 42 },
          { label: "Q2", valueLabel: "64", value: 64 },
          { label: "Q3", valueLabel: "88", value: 88, isPeak: true },
          { label: "Q4", valueLabel: "76", value: 76 },
        ];

  const vals = rawBars.map((b) => Number(b.value) || 0);
  const minV = Math.min(...vals);
  const maxV = Math.max(...vals);
  const pad = Math.max(1, (maxV - minV) * 0.25);
  const lo = Math.max(0, minV - pad);
  const hi = Math.max(lo + 1, maxV + pad * 0.5);

  const peakBar = rawBars.find((b) => b.isPeak) || rawBars[vals.indexOf(maxV)] || rawBars[0];
  const hasRange = Number.isFinite(beat.stat_from) && Number.isFinite(beat.stat_to);
  const decimals = beat.stat_decimals ?? 0;
  const rolled = hasRange
    ? interpolate(frame, [0, 32], [Number(beat.stat_from), Number(beat.stat_to)], CLAMP)
    : 0;
  const heroStat = hasRange
    ? `${beat.stat_prefix || ""}${rolled.toFixed(decimals)}${beat.stat_suffix || ""}`
    : String(beat.stat_value || peakBar.valueLabel);

  const chips = (beat.chips && beat.chips.length > 0
    ? beat.chips
    : [
        { label: `PEAK ${peakBar.valueLabel}`, sub: peakBar.label },
        { label: beat.badge || "VERIFIED", sub: beat.source_credit || "SOURCE DATA" },
      ]
  ).slice(0, 2);

  return (
    <StageBox>
      <div
        style={{
          position: "relative",
          width: "100%",
          height: "100%",
          borderRadius: 24,
          overflow: "hidden",
          border: "3px solid #2A2520",
          boxShadow: "0 28px 64px rgba(0,0,0,0.55)",
          background: `radial-gradient(ellipse at 50% 25%, ${palette.primary}44 0%, ${palette.darkBg} 68%, #09090B 100%)`,
        }}
      >
        {photoSrc && (
          <Img
            src={photoSrc}
            style={{
              position: "absolute",
              inset: 0,
              width: "100%",
              height: "100%",
              objectFit: "cover",
              opacity: 0.22,
              filter: "grayscale(65%) blur(2px) contrast(1.15)",
              transform: `scale(${interpolate(frame, [0, dur], [1.05, 1.14], CLAMP)})`,
            }}
          />
        )}
        <div
          style={{
            position: "absolute",
            inset: 0,
            background:
              "linear-gradient(180deg, rgba(16,14,12,0.88) 0%, rgba(16,14,12,0.68) 45%, rgba(6,28,22,0.88) 100%)",
          }}
        />

        {/* Rolling Headline Stat */}
        <div style={{ position: "absolute", top: 32, left: 36, right: 36, zIndex: 10 }}>
          <TapeStripLabel
            text={(beat.eyebrow || "KEY METRIC TREND").slice(0, 28)}
            bg={palette.primary}
            color="#FFFFFF"
            accent={palette.accentBright}
            rotate={-1.2}
          />
          <div style={{ marginTop: 14, display: "flex", alignItems: "baseline", gap: 20, flexWrap: "wrap" }}>
            <span
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: heroStat.length > 8 ? 104 : 134,
                lineHeight: 0.86,
                color: palette.accentBright,
                textShadow: "0 10px 26px rgba(0,0,0,0.5)",
              }}
            >
              {heroStat}
            </span>
            <div style={{ minWidth: 200 }}>
              <div
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: 44,
                  color: palette.inkDark,
                  lineHeight: 0.96,
                  textTransform: "uppercase",
                }}
              >
                {beat.headline}
              </div>
              {(beat.stat_label || beat.subline) && (
                <div
                  style={{
                    fontFamily: FONT_MONO,
                    fontSize: 20,
                    fontWeight: 900,
                    color: palette.primaryBright,
                    marginTop: 6,
                  }}
                >
                  {String(beat.stat_label || beat.subline).toUpperCase()}
                </div>
              )}
            </div>
          </div>
        </div>

        {/* True Three.js Extruded 3D Bar Pillars */}
        <div style={{ position: "absolute", top: 292, left: 0, right: 0, height: 828, zIndex: 12 }}>
          <ThreeExtrudedBars3D
            items={rawBars}
            lo={lo}
            hi={hi}
            width={992}
            height={828}
            durationFrames={dur}
          />
        </div>

        {/* Bottom proof chips & stamp */}
        <div
          style={{
            position: "absolute",
            left: 32,
            right: 32,
            bottom: 32,
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            zIndex: 20,
          }}
        >
          {chips.map((c, idx) => (
            <TapeStripLabel
              key={idx}
              text={String(c.label || "").slice(0, 18)}
              sub={c.sub ? String(c.sub).slice(0, 22) : undefined}
              bg={idx === 0 ? palette.primarySoft : palette.accentSoft}
              color="#141210"
              accent={idx === 0 ? palette.primary : palette.accent}
              rotate={idx === 0 ? -1.6 : 1.4}
            />
          ))}
          <DeskStamp
            label={String(beat.stamp || beat.source_credit || "VERIFIED").slice(0, 14)}
            color={palette.primaryBright}
            bg="rgba(16,14,12,0.84)"
            rotate={-4}
            delayFrames={4}
            fontSize={17}
          />
        </div>
      </div>
    </StageBox>
  );
};
