import React from "react";
import { Img, OffthreadVideo, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { resolveV16MediaSrc, type V16Beat } from "./schema";
import { ImpactStamp } from "./NumberedPinAndStamp";

const CLAMP = {
  extrapolateLeft: "clamp" as const,
  extrapolateRight: "clamp" as const,
};

function renderMediaSlot(
  src: string,
  isVideo: boolean,
  scale: number,
  objectPosition = "center center",
) {
  const resolved = resolveV16MediaSrc(src);
  if (!resolved) {
    return (
      <div
        style={{
          width: "100%",
          height: "100%",
          background: "linear-gradient(135deg, #27272A, #141518)",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          color: "#F5B82E",
          fontFamily: "'Consolas', monospace",
          fontSize: 28,
          fontWeight: 700,
        }}
      >
        MEDIA FRAME
      </div>
    );
  }
  if (isVideo) {
    return (
      <OffthreadVideo
        src={resolved}
        muted
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          objectPosition,
          transform: `scale(${scale})`,
        }}
      />
    );
  }
  return (
    <Img
      src={resolved}
      style={{
        width: "100%",
        height: "100%",
        objectFit: "cover",
        objectPosition,
        transform: `scale(${scale})`,
      }}
    />
  );
}

export interface DashedMediaCardProps {
  beat: V16Beat;
}

export const DashedMediaCard: React.FC<DashedMediaCardProps> = ({ beat }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const dur = Math.max(30, beat.duration_frames || 120);
  const enter = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 170, mass: 0.8 },
  });
  const isSplit = Boolean(beat.secondary_media_url);
  const kenBurns = interpolate(frame, [0, dur], [1.0, 1.09], CLAMP);
  const curlRotY =
    beat.transition === "page_curl"
      ? interpolate(enter, [0, 1], [-28, 0], CLAMP)
      : 0;
  const slideX =
    beat.transition === "slide_left"
      ? interpolate(enter, [0, 1], [160, 0], CLAMP)
      : 0;
  const tilt = isSplit ? -1.4 : 1.6;
  const isReal3dOrI2v = Boolean(beat.is_video) && (beat.media_kind === "real_3d" || beat.media_kind === "i2v");
  const safeBadge =
    beat.badge === "3D VIEW" && !isReal3dOrI2v
      ? beat.media_kind === "ai_still"
        ? "AI IMAGE"
        : beat.media_kind === "depth3d"
          ? ""
          : "FILE PHOTO"
      : beat.badge;

  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        backgroundColor: "#141518",
        backgroundImage:
          "radial-gradient(circle at 25% 20%, rgba(245,184,46,0.12), transparent 50%), radial-gradient(circle at 80% 80%, rgba(220,38,38,0.12), transparent 52%)",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        padding: "195px 52px 320px",
        perspective: "1400px",
      }}
    >
      {beat.stamp_text && (
        <ImpactStamp text={beat.stamp_text} tone={beat.stamp_tone || "red"} top={215} right={52} />
      )}

      {/* Headline band */}
      <div style={{ width: "100%", marginBottom: 28, textAlign: "left" }}>
        <div
          style={{
            display: "inline-block",
            backgroundColor: "#F5B82E",
            color: "#141518",
            padding: "5px 14px",
            fontFamily: "'Consolas', monospace",
            fontSize: 22,
            fontWeight: 800,
            letterSpacing: 2,
            marginBottom: 12,
          }}
        >
          {beat.eyebrow || "FIELD REPORT"}
        </div>
        <div
          style={{
            fontFamily: "'Anton', 'Nirmala UI', Impact, sans-serif",
            fontSize: 60,
            lineHeight: 1.05,
            color: "#F5F1E8",
            textShadow: "0 8px 24px rgba(0,0,0,0.45)",
          }}
        >
          {beat.headline}
        </div>
      </div>

      {/* Tilted yellow-dashed frame (single or split) */}
      <div
        style={{
          width: "100%",
          height: isSplit ? 900 : 880,
          padding: 16,
          border: "5px dashed #F5B82E",
          borderRadius: 16,
          backgroundColor: "#1D1F24",
          boxShadow: "0 24px 60px rgba(0,0,0,0.55)",
          transform: `translateX(${slideX}px) rotateY(${curlRotY}deg) rotate(${tilt}deg) scale(${interpolate(enter, [0, 1], [0.92, 1], CLAMP)})`,
          display: "flex",
          flexDirection: "column",
          gap: 16,
          position: "relative",
        }}
      >
        <div
          style={{
            flex: 1,
            width: "100%",
            overflow: "hidden",
            borderRadius: 10,
            position: "relative",
          }}
        >
          {renderMediaSlot(beat.media_url || "", Boolean(beat.is_video), kenBurns)}
          {safeBadge && (
            <div
              style={{
                position: "absolute",
                top: 20,
                left: 20,
                padding: "8px 18px",
                borderRadius: 6,
                backgroundColor:
                  safeBadge === "AI IMAGE"
                    ? "rgba(220,38,38,0.94)"
                    : "rgba(20,21,24,0.9)",
                border: "2px solid #F5B82E",
                color: "#FFFDF7",
                fontFamily: "'Consolas', monospace",
                fontSize: 22,
                fontWeight: 800,
                letterSpacing: 1.5,
              }}
            >
              {safeBadge}
            </div>
          )}
        </div>

        {isSplit && (
          <div
            style={{
              flex: 1,
              width: "100%",
              overflow: "hidden",
              borderRadius: 10,
              position: "relative",
            }}
          >
            {renderMediaSlot(
              beat.secondary_media_url || "",
              Boolean(beat.secondary_is_video),
              interpolate(frame, [0, dur], [1.08, 1.0], CLAMP),
            )}
          </div>
        )}

        {beat.source_credit && (
          <div
            style={{
              position: "absolute",
              right: 26,
              bottom: 24,
              padding: "5px 14px",
              backgroundColor: "rgba(20,21,24,0.82)",
              color: "#EAE4D6",
              fontFamily: "'Consolas', monospace",
              fontSize: 18,
              borderRadius: 4,
            }}
          >
            {beat.source_credit}
          </div>
        )}
      </div>

      {beat.subline && (
        <div
          style={{
            marginTop: 28,
            fontFamily: "'Nirmala UI', 'Poppins', sans-serif",
            fontSize: 30,
            fontWeight: 600,
            color: "#D8D3C8",
            textAlign: "center",
          }}
        >
          {beat.subline}
        </div>
      )}
    </div>
  );
};

export default DashedMediaCard;
