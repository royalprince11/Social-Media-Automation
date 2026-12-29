import React from "react";
import {
  AbsoluteFill,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

const CLAMP = {
  extrapolateLeft: "clamp" as const,
  extrapolateRight: "clamp" as const,
};

function fadeWindow(frame: number, startF: number, endF: number, edgeF = 10): number {
  if (endF - startF <= 4) return 0;
  if (frame < startF || frame > endF) return 0;
  const e = Math.min(edgeF, Math.floor((endF - startF) / 2));
  if (e <= 0) return 1;
  if (frame < startF + e) {
    return interpolate(frame, [startF, startF + e], [0, 1], CLAMP);
  }
  if (frame > endF - e) {
    return interpolate(frame, [endF - e, endF], [1, 0], CLAMP);
  }
  return 1;
}

export interface LiveEditionBrandProps {
  handle?: string;
  brandName?: string;
  issueLabel?: string;
  ctaText?: string;
  accentColor?: string;
  surfaceColor?: string;
  inkColor?: string;
  showPill?: boolean;
  showTicker?: boolean;
  showOutro?: boolean;
  outroDurationSec?: number;
  pillWindowsSec?: Array<[number, number]>;
  tickerWindowsSec?: Array<[number, number]>;
  pillTop?: number;
  tickerTop?: number;
}

export interface DiegeticMastheadProps {
  label?: string;
  handle?: string;
  color?: string;
  borderColor?: string;
  style?: React.CSSProperties;
}

export const DiegeticMasthead: React.FC<DiegeticMastheadProps> = ({
  label = "NEWSPAPER.EXCLUSIVE",
  handle = "@newspaper.exclusive",
  color = "#1A1A1A",
  borderColor = "rgba(26,26,26,0.35)",
  style,
}) => {
  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        width: "100%",
        paddingBottom: 6,
        marginBottom: 10,
        borderBottom: `1.5px solid ${borderColor}`,
        fontFamily: 'Georgia, "Times New Roman", serif',
        fontSize: 16,
        letterSpacing: 1.6,
        textTransform: "uppercase",
        color,
        opacity: 0.78,
        ...style,
      }}
    >
      <span style={{ fontWeight: 700 }}>{label}</span>
      <span
        style={{
          fontFamily: "Poppins, system-ui, sans-serif",
          fontSize: 13,
          letterSpacing: 0.4,
          textTransform: "none",
          fontWeight: 600,
        }}
      >
        {handle}
      </span>
    </div>
  );
};

export const LiveEditionBrand: React.FC<LiveEditionBrandProps> = ({
  handle = "@newspaper.exclusive",
  brandName = "NEWSPAPER.EXCLUSIVE",
  issueLabel = "LIVE EDITION",
  ctaText = "Follow for the next exclusive",
  accentColor = "#C93227",
  surfaceColor = "#F4EFE4",
  inkColor = "#141414",
  showPill = true,
  showTicker = true,
  showOutro = true,
  outroDurationSec = 2.2,
  pillWindowsSec,
  tickerWindowsSec,
  pillTop = 166,
  tickerTop = 214,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const totalSec = durationInFrames / fps;
  const safeOutroSec = showOutro ? Math.min(outroDurationSec, Math.max(0, totalSec * 0.25)) : 0;
  const outroFrames = Math.round(safeOutroSec * fps);
  const outroStart = Math.max(0, durationInFrames - outroFrames);

  // Layer 1: Intermittent gliding live pill (never a static corner watermark)
  const midSec = Math.max(8, Math.round(totalSec * 0.56 * 10) / 10);
  const resolvedPills: Array<[number, number]> =
    pillWindowsSec ??
    (totalSec >= 18
      ? [
          [0.8, 3.8],
          [midSec - 1.3, Math.min(totalSec - safeOutroSec - 1.2, midSec + 1.3)],
        ]
      : [[0.6, Math.min(3.2, totalSec - safeOutroSec - 0.6)]]);

  let pillAlpha = 0;
  if (showPill && frame < outroStart) {
    for (const [s, e] of resolvedPills) {
      const a = fadeWindow(frame, Math.round(s * fps), Math.round(e * fps), 10);
      if (a > pillAlpha) pillAlpha = a;
    }
  }
  const pillSlideY = interpolate(pillAlpha, [0, 1], [-14, 0], CLAMP);
  const dotOpacity = 0.4 + 0.6 * Math.abs(Math.sin((frame / fps) * Math.PI * 2.2));

  // Layer 2: Brief micro news-wire strip on a mid-video transition
  const defaultTickerStart = Math.round(totalSec * 0.34);
  const resolvedTickers: Array<[number, number]> =
    tickerWindowsSec ??
    (totalSec >= 22
      ? [
          [
            defaultTickerStart,
            Math.min(totalSec - safeOutroSec - 1.5, defaultTickerStart + 2.0),
          ],
        ]
      : []);

  let tickerAlpha = 0;
  let tickerProgress = 0;
  if (showTicker && frame < outroStart) {
    for (const [s, e] of resolvedTickers) {
      const sf = Math.round(s * fps);
      const ef = Math.round(e * fps);
      const a = fadeWindow(frame, sf, ef, 8);
      if (a > tickerAlpha) {
        tickerAlpha = a;
        tickerProgress = ef > sf ? (frame - sf) / (ef - sf) : 0;
      }
    }
  }
  const tickerX = interpolate(tickerProgress, [0, 1], [60, -180], CLAMP);

  // Layer 4: Animated broadsheet-fold / ink-stamp outro
  const showOutroNow = showOutro && outroFrames >= 12 && frame >= outroStart - 4;
  const localOutroF = frame - outroStart;
  const outroBgAlpha = showOutroNow ? interpolate(localOutroF, [-4, 8], [0, 1], CLAMP) : 0;
  // Keep Newspaper Exclusive brand outro crisp and visible through the final frame (no fade-to-black drop).
  const outroFadeOut = 1;
  const stampSpring = showOutroNow
    ? spring({
        frame: Math.max(0, localOutroF - 4),
        fps,
        config: { damping: 14, stiffness: 190, mass: 0.8 },
      })
    : 0;
  const stampScale = interpolate(stampSpring, [0, 1], [1.32, 1], CLAMP);
  const stampRotate = interpolate(stampSpring, [0, 1], [-4.5, -1.2], CLAMP);
  const ctaAlpha = showOutroNow ? interpolate(localOutroF, [12, 22], [0, 1], CLAMP) : 0;

  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      {pillAlpha > 0.01 && (
        <div
          style={{
            position: "absolute",
            top: pillTop,
            left: "50%",
            transform: `translate(-50%, ${pillSlideY}px)`,
            opacity: pillAlpha,
            display: "flex",
            alignItems: "center",
            gap: 10,
            padding: "6px 16px",
            borderRadius: 999,
            backgroundColor: "rgba(18, 18, 20, 0.78)",
            border: "1px solid rgba(255, 255, 255, 0.22)",
            boxShadow: "0 6px 20px rgba(0, 0, 0, 0.28)",
            fontFamily: "Poppins, system-ui, sans-serif",
            color: "#F8F6F1",
            fontSize: 16,
            fontWeight: 600,
            letterSpacing: 0.6,
            whiteSpace: "nowrap",
          }}
        >
          <span
            style={{
              width: 9,
              height: 9,
              borderRadius: "50%",
              backgroundColor: accentColor,
              opacity: dotOpacity,
              display: "inline-block",
            }}
          />
          <span style={{ fontSize: 14, letterSpacing: 1.4, opacity: 0.88 }}>
            {issueLabel}
          </span>
          <span style={{ opacity: 0.4 }}>|</span>
          <span>{handle}</span>
        </div>
      )}

      {tickerAlpha > 0.01 && (
        <div
          style={{
            position: "absolute",
            top: tickerTop,
            left: 0,
            right: 0,
            opacity: tickerAlpha,
            overflow: "hidden",
            backgroundColor: surfaceColor,
            borderTop: `2px solid ${inkColor}`,
            borderBottom: `2px solid ${inkColor}`,
            padding: "6px 0",
          }}
        >
          <div
            style={{
              transform: `translateX(${tickerX}px)`,
              whiteSpace: "nowrap",
              fontFamily: 'Georgia, "Times New Roman", serif',
              fontSize: 17,
              fontWeight: 700,
              letterSpacing: 2.2,
              color: inkColor,
              textTransform: "uppercase",
            }}
          >
            {`${brandName}  ///  ${issueLabel}  ///  ${brandName}  ///  ${handle}  ///  ${brandName}`}
          </div>
        </div>
      )}

      {showOutroNow && (
        <AbsoluteFill
          style={{
            opacity: outroBgAlpha * outroFadeOut,
            backgroundColor: surfaceColor,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            padding: "0 84px",
          }}
        >
          <div
            style={{
              width: "100%",
              borderTop: `5px solid ${inkColor}`,
              borderBottom: `2px solid ${inkColor}`,
              height: 10,
              marginBottom: 42,
            }}
          />
          <div
            style={{
              transform: `scale(${stampScale}) rotate(${stampRotate}deg)`,
              border: `4px solid ${accentColor}`,
              padding: "8px 26px",
              color: accentColor,
              fontFamily: "Anton, Impact, sans-serif",
              fontSize: 28,
              letterSpacing: 4,
              textTransform: "uppercase",
              marginBottom: 28,
            }}
          >
            {issueLabel}
          </div>
          <div
            style={{
              fontFamily: 'Georgia, "Times New Roman", serif',
              fontSize: 64,
              fontWeight: 700,
              color: inkColor,
              letterSpacing: 2,
              textAlign: "center",
              lineHeight: 1.08,
            }}
          >
            {brandName}
          </div>
          <div
            style={{
              marginTop: 22,
              padding: "10px 26px",
              borderRadius: 999,
              backgroundColor: inkColor,
              color: surfaceColor,
              fontFamily: "Poppins, system-ui, sans-serif",
              fontSize: 24,
              fontWeight: 600,
              letterSpacing: 0.5,
            }}
          >
            {handle}
          </div>
          <div
            style={{
              marginTop: 26,
              opacity: ctaAlpha,
              fontFamily: "Poppins, system-ui, sans-serif",
              fontSize: 23,
              fontWeight: 500,
              color: inkColor,
              letterSpacing: 0.4,
              textAlign: "center",
            }}
          >
            {ctaText}
          </div>
          <div
            style={{
              width: "100%",
              borderTop: `2px solid ${inkColor}`,
              borderBottom: `5px solid ${inkColor}`,
              height: 10,
              marginTop: 42,
            }}
          />
        </AbsoluteFill>
      )}
    </AbsoluteFill>
  );
};

export default LiveEditionBrand;