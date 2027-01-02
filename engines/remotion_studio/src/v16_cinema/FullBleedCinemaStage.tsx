import React from "react";
import { Img, OffthreadVideo, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { resolveV16MediaSrc, type V16Beat } from "./schema";
import { ImpactStamp } from "./NumberedPinAndStamp";

const CLAMP = {
  extrapolateLeft: "clamp" as const,
  extrapolateRight: "clamp" as const,
};

export function isVerified3DOrI2VBeat(beat: V16Beat): boolean {
  const mk = String(beat.media_kind || "").toLowerCase();
  if (!beat.is_video) return false;
  return mk === "real_3d" || mk === "i2v";
}

function renderFullBleedMedia(
  src: string,
  isVideo: boolean,
  scale: number,
  panX: number,
  panY: number,
) {
  const resolved = resolveV16MediaSrc(src);
  if (!resolved) {
    return (
      <div
        style={{
          width: "100%",
          height: "100%",
          background: "radial-gradient(circle at 50% 40%, #272932 0%, #141518 75%)",
        }}
      />
    );
  }
  const mediaStyle: React.CSSProperties = {
    width: "100%",
    height: "100%",
    objectFit: "cover",
    objectPosition: "center center",
    transform: `scale(${scale}) translate(${panX}px, ${panY}px)`,
  };
  if (isVideo) {
    return <OffthreadVideo src={resolved} muted style={mediaStyle} />;
  }
  return <Img src={resolved} style={mediaStyle} />;
}

export interface FullBleedCinemaStageProps {
  beat: V16Beat;
}

/**
 * Full-bleed edge-to-edge 1080x1920 stage for `format_b` and `format_c_tech`.
 * Eliminates shrunk tilted boxes and dead black borders while applying continuous
 * Ken Burns / camera-drift parallax motion and layered editorial vignette.
 */
export const FullBleedCinemaStage: React.FC<FullBleedCinemaStageProps> = ({ beat }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const dur = Math.max(30, beat.duration_frames || 120);
  const enter = spring({
    frame,
    fps,
    config: { damping: 16, stiffness: 155, mass: 0.85 },
  });
  const isSplit = Boolean(beat.secondary_media_url);
  const dir = beat.id % 2 === 0 ? 1 : -1;
  const scale = interpolate(frame, [0, dur], [1.03, 1.13], CLAMP);
  const panX = interpolate(frame, [0, dur], [-16 * dir, 16 * dir], CLAMP);
  const panY = interpolate(frame, [0, dur], [12, -14], CLAMP);

  // Strict 3D VIEW badge rule: ONLY show on verified real_3d or i2v video beats.
  const rawBadge = beat.badge || "";
  const effectiveBadge =
    rawBadge === "3D VIEW" && !isVerified3DOrI2VBeat(beat)
      ? beat.media_kind === "ai_still"
        ? "AI IMAGE"
        : beat.media_kind === "depth3d"
          ? ""
          : "FILE PHOTO"
      : rawBadge;

  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        width: 1080,
        height: 1920,
        overflow: "hidden",
        backgroundColor: "#141518",
      }}
    >
      {/* 100% edge-to-edge media canvas (single or full-bleed top/bottom split) */}
      {isSplit ? (
        <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column" }}>
          <div style={{ flex: 1, overflow: "hidden", position: "relative" }}>
            {renderFullBleedMedia(beat.media_url || "", Boolean(beat.is_video), scale, panX, panY * 0.5)}
          </div>
          <div style={{ height: 6, backgroundColor: "#F5B82E", zIndex: 12, boxShadow: "0 0 18px rgba(245,184,46,0.7)" }} />
          <div style={{ flex: 1, overflow: "hidden", position: "relative" }}>
            {renderFullBleedMedia(
              beat.secondary_media_url || "",
              Boolean(beat.secondary_is_video),
              interpolate(frame, [0, dur], [1.12, 1.03], CLAMP),
              -panX,
              -panY * 0.5,
            )}
          </div>
        </div>
      ) : (
        <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
          {renderFullBleedMedia(beat.media_url || "", Boolean(beat.is_video), scale, panX, panY)}
        </div>
      )}

      {/* Subtle layered newspaper vignette + edge readability scrims */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "linear-gradient(180deg, rgba(16,17,20,0.72) 0%, rgba(16,17,20,0.12) 24%, rgba(16,17,20,0.06) 58%, rgba(16,17,20,0.78) 100%)",
          pointerEvents: "none",
          zIndex: 10,
        }}
      />

      {beat.stamp_text && (
        <ImpactStamp text={beat.stamp_text} tone={beat.stamp_tone || "red"} top={224} right={52} />
      )}

      {/* Floating editorial badge + headline anchored inside safe top zone */}
      <div
        style={{
          position: "absolute",
          top: 150,
          left: 52,
          right: 220,
          zIndex: 24,
          transform: `translateY(${interpolate(enter, [0, 1], [26, 0], CLAMP)}px)`,
          opacity: interpolate(enter, [0, 1], [0.15, 1], CLAMP),
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 14 }}>
          <span
            style={{
              display: "inline-block",
              backgroundColor: "#F5B82E",
              color: "#141518",
              padding: "6px 16px",
              fontFamily: "'Consolas', monospace",
              fontSize: 22,
              fontWeight: 800,
              letterSpacing: 2,
              textTransform: "uppercase",
            }}
          >
            {beat.eyebrow || "SPECIAL REPORT"}
          </span>
          {effectiveBadge && (
            <span
              style={{
                display: "inline-block",
                padding: "5px 14px",
                backgroundColor:
                  effectiveBadge === "AI IMAGE"
                    ? "rgba(220,38,38,0.92)"
                    : "rgba(20,21,24,0.82)",
                border: "2px solid rgba(245,184,46,0.85)",
                color: "#FFFDF7",
                fontFamily: "'Consolas', monospace",
                fontSize: 20,
                fontWeight: 800,
                letterSpacing: 1.4,
              }}
            >
              {effectiveBadge}
            </span>
          )}
        </div>
        <div
          style={{
            fontFamily: "'Anton', 'Nirmala UI', Impact, sans-serif",
            fontSize: 64,
            lineHeight: 1.04,
            color: "#F5F1E8",
            textShadow: "0 6px 26px rgba(0,0,0,0.88), 0 2px 6px rgba(0,0,0,0.9)",
          }}
        >
          {beat.headline}
        </div>
      </div>

      {/* Subline & credit inside safe bottom band */}
      {(beat.subline || beat.source_credit) && (
        <div
          style={{
            position: "absolute",
            left: 52,
            right: 52,
            bottom: 140,
            zIndex: 24,
            display: "flex",
            flexDirection: "column",
            gap: 10,
          }}
        >
          {beat.subline && (
            <div
              style={{
                fontFamily: "'Nirmala UI', 'Poppins', sans-serif",
                fontSize: 30,
                fontWeight: 700,
                color: "#F5F1E8",
                textShadow: "0 4px 18px rgba(0,0,0,0.9)",
              }}
            >
              {beat.subline}
            </div>
          )}
          {beat.source_credit && (
            <div
              style={{
                alignSelf: "flex-start",
                padding: "5px 14px",
                backgroundColor: "rgba(20,21,24,0.78)",
                borderLeft: "3px solid #F5B82E",
                color: "#EAE4D6",
                fontFamily: "'Consolas', monospace",
                fontSize: 18,
              }}
            >
              {beat.source_credit}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default FullBleedCinemaStage;
