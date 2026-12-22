import React from "react";
import { AbsoluteFill, Img, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { evolvePath } from "@remotion/paths";
import {
  CLAMP,
  FONT_DEVANAGARI_SANS,
  FONT_MONO,
  FONT_SERIF,
  type EffectStageProps,
  headlineFontSize,
  isDevanagariText,
  resolveStageMedia,
} from "./types";

export const EvidencePinStage: React.FC<EffectStageProps> = ({
  headline,
  eyebrow = "CASE FILE",
  subline = "",
  statValue = "",
  imageUrl = "",
  sourceCredit = "",
  durationFrames = 110,
  beatIdx = 0,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(30, Number(durationFrames) || 110);
  const src = resolveStageMedia(imageUrl);

  const pinEnter = spring({ frame, fps, config: { damping: 14, stiffness: 175 } });
  const noteEnter = spring({ frame: Math.max(0, frame - 10), fps, config: { damping: 14, stiffness: 175 } });
  const threadProg = interpolate(frame, [8, Math.min(34, dur * 0.42)], [0, 1], CLAMP);
  const redactSlide = interpolate(frame, [16, Math.min(42, dur * 0.55)], [100, 0], CLAMP);
  const threadD = "M 320 790 C 440 860, 560 910, 690 990";
  const ev = evolvePath(Math.max(0.005, threadProg), threadD);
  const devHead = isDevanagariText(headline);
  const rotPhoto = beatIdx % 2 === 0 ? -3.4 : 2.8;

  return (
    <AbsoluteFill style={{ backgroundColor: "#111113", overflow: "hidden" }}>
      {/* Charcoal investigative grid surface (ZERO navy blue) */}
      <AbsoluteFill
        style={{
          backgroundImage:
            "radial-gradient(circle at 50% 42%, rgba(220,38,38,0.12) 0%, transparent 62%), linear-gradient(rgba(255,255,255,0.045) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.045) 1px, transparent 1px)",
          backgroundSize: "100% 100%, 48px 48px, 48px 48px",
          pointerEvents: "none",
        }}
      />

      {/* Top Case Stamp */}
      <div style={{ position: "absolute", top: 186, left: 48, right: 48, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span style={{ fontFamily: FONT_MONO, fontSize: 16, fontWeight: 900, letterSpacing: "0.14em", color: "#F59E0B", borderBottom: "2px solid #F59E0B", paddingBottom: 4 }}>
          {eyebrow} · FILE #{String(beatIdx + 101)}
        </span>
        {statValue && (
          <span style={{ fontFamily: FONT_MONO, fontSize: 20, fontWeight: 900, color: "#FEF2F2", backgroundColor: "#DC2626", padding: "5px 14px", borderRadius: 4 }}>
            {statValue}
          </span>
        )}
      </div>

      {/* Pinned tilted Polaroid photo */}
      <div
        style={{
          position: "absolute",
          top: 256,
          left: 88,
          width: 720,
          backgroundColor: "#ECE7DB",
          padding: "20px 20px 64px 20px",
          boxShadow: "0 32px 68px rgba(0,0,0,0.75)",
          transform: `translateY(${(1 - pinEnter) * 40}px) rotate(${rotPhoto}deg) scale(${0.92 + pinEnter * 0.08})`,
          opacity: Math.min(1, pinEnter * 1.5),
        }}
      >
        {/* Red pushpin */}
        <div style={{ position: "absolute", top: -18, left: "50%", width: 34, height: 34, marginLeft: -17, borderRadius: 999, backgroundColor: "#DC2626", border: "4px solid #7F1D1D", boxShadow: "0 8px 16px rgba(0,0,0,0.55)", zIndex: 4 }} />
        <div style={{ width: "100%", height: 472, overflow: "hidden", backgroundColor: "#18181B" }}>
          {src && (
            <Img
              src={src}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                objectPosition: "50% 24%",
                filter: "grayscale(92%) contrast(1.32) brightness(0.92)",
              }}
            />
          )}
        </div>
        <div style={{ position: "absolute", bottom: 16, left: 22, right: 22, display: "flex", justifyContent: "space-between", fontFamily: FONT_MONO, fontSize: 14, fontWeight: 800, color: "#18181B" }}>
          <span>EVIDENCE PHOTO</span>
          <span>{sourceCredit ? sourceCredit.slice(0, 22).toUpperCase() : "RECORD"}</span>
        </div>
      </div>

      {/* Animated red string connector line */}
      <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 5 }}>
        <path
          d={threadD}
          fill="none"
          stroke="#DC2626"
          strokeWidth={6}
          strokeLinecap="round"
          strokeDasharray={ev.strokeDasharray}
          strokeDashoffset={ev.strokeDashoffset}
        />
        {threadProg > 0.85 && <circle cx={690} cy={990} r={12} fill="#DC2626" stroke="#FEF2F2" strokeWidth={3} />}
      </svg>

      {/* Dossier note card with sliding redacted-bar reveal */}
      <div
        style={{
          position: "absolute",
          left: 56,
          right: 56,
          bottom: 420,
          backgroundColor: "#1C1C20",
          border: "2px solid rgba(245,158,11,0.45)",
          borderLeft: "8px solid #DC2626",
          padding: "28px 32px",
          boxShadow: "0 24px 54px rgba(0,0,0,0.72)",
          transform: `translateY(${(1 - noteEnter) * 30}px)`,
          opacity: Math.min(1, noteEnter * 1.5),
          zIndex: 6,
        }}
      >
        <div style={{ position: "relative", display: "inline-block" }}>
          <div style={{ fontFamily: devHead ? FONT_DEVANAGARI_SANS : FONT_SERIF, fontSize: headlineFontSize(headline, 48), fontWeight: 900, lineHeight: devHead ? 1.2 : 1.08, color: "#F1ECE1" }}>
            {headline}
          </div>
          {/* Sliding redaction wipe revealing the headline */}
          <div
            style={{
              position: "absolute",
              inset: 0,
              left: `${100 - redactSlide}%`,
              backgroundColor: "#09090B",
              pointerEvents: "none",
            }}
          />
        </div>
        {subline && subline.trim().toLowerCase() !== headline.trim().toLowerCase() && (
          <div style={{ marginTop: 12, fontFamily: FONT_DEVANAGARI_SANS, fontSize: 22, fontWeight: 500, color: "#A1A1AA", lineHeight: 1.35 }}>
            {subline.slice(0, 96)}
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
