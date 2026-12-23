import React from "react";
import { Img, interpolate, useCurrentFrame } from "remotion";
import { DeskStamp, TapeStripLabel } from "../components/EditorialDeskKit";
import { ThreeExtrudedBars3D, type Bar3DDatum } from "../components/ThreeEditorialScenes";
import { HeroPoster } from "./HeroPoster";
import { CLAMP, FONT_DISPLAY, FONT_MONO, STAGE_BOX } from "./tokens";
import { cleanUniqueChips, resolveMediaSrc, type StudioBeatSpec, type StudioPalette, type StudioRenderMode } from "./types";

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

/** Reject trivial/placeholder charts ([1,2,3,4,5], T1..T5, flat equal values, 0 vs X two-bar, or LEGACY placeholders). */
export function isTrivialBarData(bars?: Bar3DDatum[]): boolean {
  if (!Array.isArray(bars) || bars.length < 2) return true;
  const vals = bars.map((b) => Number(b?.value));
  if (vals.some((v) => !Number.isFinite(v) || v < 0)) return true;
  const labels = bars.map((b) => String(b?.label || "").trim());
  const placeholderLabels = labels.every((lb) => /^(t|b|bar|item|step|point)\s*\d+$/i.test(lb));
  const hasPlaceholderWord = labels.some((lb) => /\b(legacy|baseline|dummy|placeholder|sample|none|n\/a|tbd)\b/i.test(lb));
  const seqInc = vals.every((v, i) => i === 0 || v === vals[0] + i);
  const allEqual = vals.every((v) => v === vals[0]);
  const zeroVsXTwoBar = bars.length === 2 && vals.some((v) => v === 0);
  if (placeholderLabels || hasPlaceholderWord || allEqual || zeroVsXTwoBar) return true;
  if (seqInc && vals[0] === 1 && bars.every((b) => !/[%$₹A-Za-z]/.test(String(b.valueLabel || "")))) {
    return true;
  }
  return false;
}

/** Template 5: Real Three.js rising 3D bars in local_3d, crisp animated 2D SVG/CSS bevel bars in cloud_2d. */
export const BarChart3D: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
  renderMode?: StudioRenderMode;
}> = ({ beat, palette, renderMode = "local_3d" }) => {
  const frame = useCurrentFrame();
  const dur = Math.max(30, beat.duration_frames || 130);
  const photoSrc = resolveMediaSrc(beat.photo);

  if (isTrivialBarData(beat.bars)) {
    return <HeroPoster beat={beat} palette={palette} />;
  }

  const rawBars: Bar3DDatum[] = (beat.bars || []).slice(0, 5);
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

  const chips = cleanUniqueChips(beat.chips, 2);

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
              opacity: 0.20,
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
          {beat.eyebrow && (
            <TapeStripLabel
              text={beat.eyebrow.slice(0, 28)}
              bg={palette.primary}
              color="#FFFFFF"
              accent={palette.accentBright}
              rotate={-1.2}
            />
          )}
          <div style={{ marginTop: 14, display: "flex", alignItems: "baseline", gap: 20, flexWrap: "wrap" }}>
            <span
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: heroStat.length > 8 ? 102 : 132,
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

        {/* Centered chart container — 2D animated SVG/CSS in cloud_2d (zero WebGL hang), Three.js in local_3d */}
        <div
          style={{
            position: "absolute",
            top: 292,
            left: 28,
            right: 28,
            height: 828,
            zIndex: 12,
            display: "flex",
            justifyContent: "center",
            alignItems: "flex-end",
          }}
        >
          {renderMode === "cloud_2d" ? (
            <div
              style={{
                width: "100%",
                height: "100%",
                padding: "36px 28px 20px 28px",
                boxSizing: "border-box",
                display: "flex",
                flexDirection: "column",
                justifyContent: "flex-end",
              }}
            >
              <div
                style={{
                  position: "relative",
                  flex: 1,
                  display: "flex",
                  alignItems: "flex-end",
                  justifyContent: "space-around",
                  gap: 20,
                  borderBottom: `4px solid ${palette.accentBright}`,
                  paddingBottom: 14,
                  backgroundImage:
                    "linear-gradient(rgba(255,255,255,0.06) 1px, transparent 1px)",
                  backgroundSize: "100% 130px",
                }}
              >
                {rawBars.map((b, i) => {
                  const numVal = Number(b.value) || 0;
                  const isZero = numVal <= 0;
                  const baseLo = minV <= 0 ? 0 : lo;
                  const pct = isZero ? 0 : Math.max(0.08, Math.min(1, (numVal - baseLo) / Math.max(0.01, hi - baseLo)));
                  const animH = isZero ? 0 : interpolate(frame, [i * 4, i * 4 + 24], [8, Math.round(pct * 560)], CLAMP);
                  const isHi = !isZero && Boolean(b.isPeak || numVal === maxV);
                  const fillTop = isHi ? palette.accentBright : palette.primaryBright;
                  const fillBot = isHi ? palette.accent : palette.primary;
                  return (
                    <div
                      key={`${b.label}-${i}`}
                      style={{
                        flex: 1,
                        maxWidth: 164,
                        display: "flex",
                        flexDirection: "column",
                        alignItems: "center",
                        justifyContent: "flex-end",
                        height: "100%",
                      }}
                    >
                      <div
                        style={{
                          fontFamily: FONT_DISPLAY,
                          fontSize: 34,
                          color: isHi ? palette.accentBright : "#FFFFFF",
                          marginBottom: 10,
                          textShadow: "0 6px 18px rgba(0,0,0,0.7)",
                          whiteSpace: "nowrap",
                        }}
                      >
                        {String(b.valueLabel || b.value)}
                      </div>
                      <div
                        style={{
                          width: "100%",
                          height: animH,
                          borderRadius: isZero ? 0 : "12px 12px 2px 2px",
                          background: isZero ? "transparent" : `linear-gradient(180deg, ${fillTop} 0%, ${fillBot} 100%)`,
                          border: isZero ? "none" : isHi ? "2.5px solid #FFFFFF" : "1.5px solid rgba(255,255,255,0.28)",
                          boxShadow: isZero
                            ? "none"
                            : isHi
                            ? `14px -10px 0 rgba(0,0,0,0.34), 0 0 28px ${palette.accentBright}55`
                            : "12px -8px 0 rgba(0,0,0,0.30)",
                          position: "relative",
                        }}
                      />
                    </div>
                  );
                })}
              </div>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-around",
                  gap: 20,
                  marginTop: 14,
                }}
              >
                {rawBars.map((b, i) => (
                  <div
                    key={`lb-${i}`}
                    style={{
                      flex: 1,
                      maxWidth: 164,
                      textAlign: "center",
                      fontFamily: FONT_MONO,
                      fontSize: 22,
                      fontWeight: 900,
                      color: b.isPeak ? palette.accentBright : "#E2E8F0",
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                      whiteSpace: "nowrap",
                    }}
                  >
                    {String(b.label || "").toUpperCase()}
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <ThreeExtrudedBars3D
              items={rawBars}
              lo={lo}
              hi={hi}
              width={930}
              height={828}
              durationFrames={dur}
            />
          )}
        </div>

        {/* Bottom strip — unique chips & source stamp only (zero placeholder repetition) */}
        {(chips.length > 0 || beat.stamp || beat.source_credit) && (
          <div
            style={{
              position: "absolute",
              left: 32,
              right: 32,
              bottom: 32,
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              gap: 14,
              zIndex: 20,
            }}
          >
            <div style={{ display: "flex", gap: 16, alignItems: "center" }}>
              {chips.map((c, idx) => (
                <TapeStripLabel
                  key={idx}
                  text={c.label.slice(0, 18)}
                  sub={c.sub ? c.sub.slice(0, 22) : undefined}
                  bg={idx === 0 ? palette.primarySoft : palette.accentSoft}
                  color="#141210"
                  accent={idx === 0 ? palette.primary : palette.accent}
                  rotate={idx === 0 ? -1.6 : 1.4}
                />
              ))}
            </div>
            {(beat.stamp || beat.source_credit) && (
              <DeskStamp
                label={String(beat.stamp || beat.source_credit).slice(0, 16)}
                color={palette.primaryBright}
                bg="rgba(16,14,12,0.84)"
                rotate={-4}
                delayFrames={4}
                fontSize={17}
              />
            )}
          </div>
        )}
      </div>
    </StageBox>
  );
};
