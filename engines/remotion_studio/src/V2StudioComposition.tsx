import React from "react";
import { WORLD_COUNTRY_PATHS, INDIA_OFFICIAL_PATH } from "./data/worldMapPaths";
import {
  AbsoluteFill,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

export interface V2CompareBar {
  label: string;
  pct: number;
  value?: string;
}

export interface V2BrandLogo {
  name: string;
  url: string;
}

export interface V2Beat {
  beat_id: number;
  role: string;
  archetype:
    | "real_video"
    | "real_photo"
    | "brand_collage"
    | "map_zoom"
    | "stat_card"
    | "proof_card"
    | "split_compare"
    | "cinematic_scene";
  caption_text: string;
  image_url: string;
  video_url?: string;
  is_real_photo?: boolean;
  is_landscape?: boolean;
  source_badge?: string;
  photo_caption?: string;
  brand_names?: string[];
  brand_logos?: V2BrandLogo[];
  map_from?: string;
  map_to?: string;
  motion?: "zoom_in" | "zoom_out" | "pan_left" | "pan_right" | "whip_zoom";
  start_frame: number;
  end_frame: number;
  duration_frames: number;
  stat_value?: string;
  stat_label?: string;
  eyebrow?: string;
  compare_bars?: V2CompareBar[];
  publisher?: string;
  card_headline?: string;
  quote?: string;
  highlight_phrase?: string;
  split_left_title?: string;
  split_left_val?: string;
  split_right_title?: string;
  split_right_val?: string;
}

export interface V2CaptionWord {
  text: string;
  startFrame: number;
  endFrame: number;
}

export interface V2CaptionSegment {
  startFrame: number;
  endFrame: number;
  words: V2CaptionWord[];
}

export interface V2SceneSpec {
  title: string;
  style?: string;
  hook_top: string;
  hook_yellow: string;
  fps: number;
  total_frames: number;
  beats: V2Beat[];
  captions: V2CaptionSegment[];
}

const FONT_STACK =
  '-apple-system, BlinkMacSystemFont, "Inter", "SF Pro Display", "Segoe UI", Roboto, sans-serif';

interface ThemePalette {
  accent: string;
  accentSoft: string;
  secondary: string;
  pillBg: string;
}

const THEMES: Record<string, ThemePalette> = {
  finance_pro: {
    accent: "#FACC15",
    accentSoft: "rgba(250, 204, 21, 0.24)",
    secondary: "#10B981",
    pillBg: "rgba(9, 13, 22, 0.88)",
  },
  aevy_doc: {
    accent: "#FACC15",
    accentSoft: "rgba(250, 204, 21, 0.28)",
    secondary: "#F97316",
    pillBg: "rgba(12, 12, 16, 0.90)",
  },
  tech_glass: {
    accent: "#38BDF8",
    accentSoft: "rgba(56, 189, 248, 0.26)",
    secondary: "#818CF8",
    pillBg: "rgba(7, 11, 24, 0.88)",
  },
  mystery_dark: {
    accent: "#F59E0B",
    accentSoft: "rgba(245, 158, 11, 0.28)",
    secondary: "#EF4444",
    pillBg: "rgba(10, 9, 15, 0.90)",
  },
  viral_fast: {
    accent: "#FEF08A",
    accentSoft: "rgba(190, 242, 100, 0.26)",
    secondary: "#38BDF8",
    pillBg: "rgba(8, 10, 18, 0.90)",
  },
};

const resolveMedia = (rel?: string): string => {
  if (!rel) return "";
  if (rel.startsWith("http://") || rel.startsWith("https://") || rel.startsWith("data:")) {
    return rel;
  }
  return staticFile(rel.replace(/^\/+/, ""));
};

const AnimatedBackdrop: React.FC<{
  imageUrl: string;
  durationFrames: number;
  motion?: string;
  blurred?: boolean;
  isFirst?: boolean;
}> = ({ imageUrl, durationFrames, motion = "zoom_in", blurred = false, isFirst = false }) => {
  const frame = useCurrentFrame();
  const dur = Math.max(15, durationFrames);

  let scale = 1.06;
  let tx = 0;
  if (motion === "zoom_in") {
    scale = interpolate(frame, [0, dur], [1.02, 1.14], { extrapolateRight: "clamp" });
  } else if (motion === "zoom_out") {
    scale = interpolate(frame, [0, dur], [1.15, 1.03], { extrapolateRight: "clamp" });
  } else if (motion === "pan_left") {
    scale = 1.13;
    tx = interpolate(frame, [0, dur], [26, -26], { extrapolateRight: "clamp" });
  } else if (motion === "pan_right") {
    scale = 1.13;
    tx = interpolate(frame, [0, dur], [-26, 26], { extrapolateRight: "clamp" });
  } else if (motion === "whip_zoom") {
    const punch = interpolate(frame, [0, 7], [1.22, 1.05], { extrapolateRight: "clamp" });
    const drift = interpolate(frame, [7, dur], [1.05, 1.13], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    scale = frame < 7 ? punch : drift;
  }

  const cutFlash = !isFirst ? interpolate(frame, [0, 4], [0.18, 0], { extrapolateRight: "clamp" }) : 0;

  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#06080F" }}>
      {imageUrl ? (
        <Img
          src={resolveMedia(imageUrl)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${scale}) translateX(${tx}px)`,
            filter: blurred
              ? "blur(22px) brightness(0.28) saturate(1.15)"
              : "contrast(1.06) saturate(1.06)",
          }}
        />
      ) : null}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(5,7,14,0.72) 0%, rgba(5,7,14,0.10) 26%, rgba(5,7,14,0.14) 64%, rgba(5,7,14,0.90) 100%)",
        }}
      />
      {cutFlash > 0.01 ? <AbsoluteFill style={{ backgroundColor: `rgba(255,255,255,${cutFlash})` }} /> : null}
    </AbsoluteFill>
  );
};

/* Vox / Aevy TV Editorial Photo Frame for Real Landscape Photographs */
const RealEditorialPhotoFrame: React.FC<{ beat: V2Beat; theme: ThemePalette; isHook: boolean }> = ({
  beat,
  theme,
  isHook,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 190, mass: 0.7 } });
  const innerZoom = interpolate(frame, [0, Math.max(15, beat.duration_frames)], [1.0, 1.09], {
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        position: "absolute",
        top: isHook ? 485 : 320,
        left: 52,
        right: 52,
        display: "flex",
        flexDirection: "column",
        gap: 18,
        transform: `translateY(${(1 - enter) * 28}px) scale(${0.95 + 0.05 * enter})`,
        opacity: Math.min(1, frame / 5),
      }}
    >
      <div
        style={{
          width: "100%",
          height: 680,
          borderRadius: 28,
          overflow: "hidden",
          border: "2px solid rgba(255, 255, 255, 0.22)",
          boxShadow: "0 32px 84px rgba(0, 0, 0, 0.78)",
          position: "relative",
          backgroundColor: "#0B0F19",
        }}
      >
        <Img
          src={resolveMedia(beat.image_url)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${innerZoom})`,
          }}
        />
        {/* Crisp Documentary Archive Pill */}
        {beat.source_badge ? (
          <div
            style={{
              position: "absolute",
              top: 20,
              left: 20,
              padding: "8px 16px",
              borderRadius: 999,
              backgroundColor: "rgba(9, 11, 18, 0.80)",
              border: `1px solid ${theme.accentSoft}`,
              color: "#F8FAFC",
              fontFamily: FONT_STACK,
              fontSize: 19,
              fontWeight: 800,
              letterSpacing: "0.08em",
              display: "inline-flex",
              alignItems: "center",
              gap: 8,
            }}
          >
            <span style={{ width: 9, height: 9, borderRadius: 99, backgroundColor: theme.secondary }} />
            {beat.source_badge}
          </div>
        ) : null}

        {/* Optional floating official brand logo chip on real photo */}
        {beat.brand_logos && beat.brand_logos.length > 0 ? (
          <div
            style={{
              position: "absolute",
              bottom: 20,
              right: 20,
              padding: "10px 18px",
              borderRadius: 16,
              backgroundColor: "rgba(248, 250, 252, 0.94)",
              boxShadow: "0 12px 30px rgba(0,0,0,0.45)",
              display: "flex",
              alignItems: "center",
              gap: 12,
            }}
          >
            <Img
              src={resolveMedia(beat.brand_logos[0].url)}
              style={{ height: 34, maxWidth: 110, objectFit: "contain" }}
            />
          </div>
        ) : null}
      </div>

      {!isHook && beat.photo_caption ? (
        <div
          style={{
            alignSelf: "center",
            padding: "10px 24px",
            borderRadius: 999,
            backgroundColor: "rgba(11, 15, 26, 0.84)",
            border: "1px solid rgba(255,255,255,0.14)",
            color: "#E2E8F0",
            fontFamily: FONT_STACK,
            fontSize: 24,
            fontWeight: 800,
            letterSpacing: "0.06em",
            textTransform: "uppercase",
          }}
        >
          {beat.photo_caption}
        </div>
      ) : null}
    </div>
  );
};


/* Real Documentary Moving Video Footage Frame (Full-Bleed for Portrait, Editorial Glass Frame for Landscape) */
const RealVideoClipLayer: React.FC<{ beat: V2Beat; theme: ThemePalette; isHook: boolean }> = ({
  beat,
  theme,
  isHook,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 200, mass: 0.65 } });
  const src = resolveMedia(beat.video_url);
  if (!src) return null;

  if (!beat.is_landscape) {
    // Full-bleed vertical 9:16 real video clip!
    return (
      <AbsoluteFill>
        <OffthreadVideo
          src={src}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover", filter: "contrast(1.06) saturate(1.08)" }}
        />
        <AbsoluteFill
          style={{
            background:
              "linear-gradient(180deg, rgba(5,7,14,0.68) 0%, rgba(5,7,14,0.06) 24%, rgba(5,7,14,0.10) 68%, rgba(5,7,14,0.88) 100%)",
          }}
        />
        {beat.source_badge && !isHook ? (
          <div
            style={{
              position: "absolute",
              top: 130,
              left: 56,
              padding: "8px 18px",
              borderRadius: 999,
              backgroundColor: "rgba(9, 11, 18, 0.82)",
              border: `1.5px solid ${theme.accent}`,
              color: "#FFFFFF",
              fontFamily: FONT_STACK,
              fontSize: 20,
              fontWeight: 900,
              letterSpacing: "0.08em",
              display: "inline-flex",
              alignItems: "center",
              gap: 9,
            }}
          >
            <span style={{ width: 10, height: 10, borderRadius: 99, backgroundColor: "#EF4444" }} />
            {beat.source_badge}
          </div>
        ) : null}
      </AbsoluteFill>
    );
  }

  // Landscape 16:9 real footage -> blurred ambient moving backdrop + crisp Vox/Aevy editorial video frame!
  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ overflow: "hidden" }}>
        <OffthreadVideo
          src={src}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover", filter: "blur(24px) brightness(0.32) scale(1.12)" }}
        />
      </AbsoluteFill>
      <div
        style={{
          position: "absolute",
          top: isHook ? 485 : 320,
          left: 48,
          right: 48,
          display: "flex",
          flexDirection: "column",
          gap: 18,
          transform: `translateY(${(1 - enter) * 26}px) scale(${0.95 + 0.05 * enter})`,
        }}
      >
        <div
          style={{
            width: "100%",
            height: 620,
            borderRadius: 28,
            overflow: "hidden",
            border: `2.5px solid ${theme.accent}`,
            boxShadow: "0 32px 84px rgba(0, 0, 0, 0.82)",
            position: "relative",
            backgroundColor: "#05070E",
          }}
        >
          <OffthreadVideo src={src} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          {beat.source_badge ? (
            <div
              style={{
                position: "absolute",
                top: 18,
                left: 18,
                padding: "8px 16px",
                borderRadius: 999,
                backgroundColor: "rgba(9, 11, 18, 0.84)",
                border: "1px solid rgba(255,255,255,0.22)",
                color: "#FFFFFF",
                fontFamily: FONT_STACK,
                fontSize: 19,
                fontWeight: 900,
                letterSpacing: "0.08em",
                display: "inline-flex",
                alignItems: "center",
                gap: 8,
              }}
            >
              <span style={{ width: 10, height: 10, borderRadius: 99, backgroundColor: "#EF4444" }} />
              {beat.source_badge}
            </div>
          ) : null}
        </div>
        {!isHook && beat.photo_caption ? (
          <div
            style={{
              alignSelf: "center",
              padding: "10px 24px",
              borderRadius: 999,
              backgroundColor: "rgba(11, 15, 26, 0.88)",
              border: "1px solid rgba(255,255,255,0.16)",
              color: "#F8FAFC",
              fontFamily: FONT_STACK,
              fontSize: 24,
              fontWeight: 800,
              letterSpacing: "0.06em",
              textTransform: "uppercase",
            }}
          >
            {beat.photo_caption}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};

/* Official Brand Logo Showcase (Zero AI misspelled 'AVISA') */
const BrandCollageOverlay: React.FC<{ beat: V2Beat; theme: ThemePalette }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 15, stiffness: 195, mass: 0.65 } });
  const logos = beat.brand_logos || [];
  const names = beat.brand_names || ["BRAND"];
  const items = logos.length > 0 ? logos : names.map((n) => ({ name: n, url: "" }));

  return (
    <div
      style={{
        position: "absolute",
        top: 340,
        left: 60,
        right: 60,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 28,
        transform: `translateY(${(1 - enter) * 32}px) scale(${0.93 + 0.07 * enter})`,
        opacity: Math.min(1, frame / 5),
      }}
    >
      {beat.card_headline ? (
        <div
          style={{
            fontFamily: FONT_STACK,
            fontSize: 44,
            fontWeight: 900,
            color: "#FFFFFF",
            textAlign: "center",
            textTransform: "uppercase",
            letterSpacing: "-0.02em",
            textShadow: "0 8px 28px rgba(0,0,0,0.85)",
          }}
        >
          {beat.card_headline}
        </div>
      ) : null}

      <div style={{ display: "flex", justifyContent: "center", alignItems: "center", gap: 26, width: "100%" }}>
        {items.slice(0, 2).map((item, idx) => {
          const cardPop = spring({
            frame: Math.max(0, frame - idx * 6),
            fps,
            config: { damping: 15, stiffness: 200, mass: 0.6 },
          });
          return (
            <div
              key={idx}
              style={{
                flex: 1,
                maxWidth: 420,
                height: 300,
                borderRadius: 28,
                backgroundColor: "rgba(248, 250, 252, 0.96)",
                border: `3px solid ${idx === 0 ? theme.accent : "rgba(255,255,255,0.4)"}`,
                boxShadow: "0 28px 70px rgba(0,0,0,0.72)",
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                gap: 18,
                padding: 28,
                transform: `scale(${0.90 + 0.10 * cardPop})`,
              }}
            >
              {item.url ? (
                <Img
                  src={resolveMedia(item.url)}
                  style={{ maxWidth: 260, maxHeight: 130, objectFit: "contain" }}
                />
              ) : (
                <div
                  style={{
                    fontFamily: FONT_STACK,
                    fontSize: 56,
                    fontWeight: 900,
                    color: "#0F172A",
                    letterSpacing: "-0.03em",
                  }}
                >
                  {item.name.toUpperCase()}
                </div>
              )}
              <div
                style={{
                  fontFamily: FONT_STACK,
                  fontSize: 22,
                  fontWeight: 800,
                  color: "#475569",
                  letterSpacing: "0.08em",
                  textTransform: "uppercase",
                }}
              >
                {item.name}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

/* Real Vector World Map + Official Survey of India Boundary + Dynamic Camera Zoom */
const projectMiller = (lon: number, lat: number): [number, number] => {
  const x = ((lon + 170) / 350) * 900;
  const latC = Math.max(-56, Math.min(78, lat));
  const rad = (latC * Math.PI) / 180;
  const my = 1.25 * Math.log(Math.tan(Math.PI / 4 + 0.4 * rad));
  const myMax = 1.25 * Math.log(Math.tan(Math.PI / 4 + 0.4 * ((78 * Math.PI) / 180)));
  const myMin = 1.25 * Math.log(Math.tan(Math.PI / 4 + 0.4 * ((-56 * Math.PI) / 180)));
  const y = ((myMax - my) / (myMax - myMin)) * 480;
  return [x, y];
};

const GEO_HUBS: Record<string, [number, number]> = {
  INDIA: [78.9, 22.5],
  MUMBAI: [72.87, 19.07],
  DELHI: [77.2, 28.6],
  GUJARAT: [71.2, 22.3],
  DHOLERA: [72.2, 22.25],
  ASSAM: [92.9, 26.2],
  BENGALURU: [77.59, 12.97],
  TAIWAN: [121.0, 23.7],
  CHINA: [104.2, 35.8],
  JAPAN: [138.2, 36.2],
  KOREA: [127.8, 36.5],
  SINGAPORE: [103.8, 1.35],
  VIETNAM: [108.2, 14.0],
  ASIA: [98.0, 30.0],
  DUBAI: [55.27, 25.2],
  UAE: [54.3, 24.4],
  SAUDI: [45.0, 24.0],
  ISRAEL: [34.8, 31.5],
  RUSSIA: [95.0, 60.0],
  EUROPE: [12.0, 49.0],
  NETHERLANDS: [5.3, 52.1],
  GERMANY: [10.4, 51.1],
  FRANCE: [2.2, 46.2],
  UK: [-1.5, 52.5],
  LONDON: [-0.12, 51.5],
  AFRICA: [20.0, 4.0],
  USA: [-98.5, 39.5],
  AMERICA: [-98.5, 39.5],
  SILICON: [-122.0, 37.3],
  CALIFORNIA: [-119.4, 36.7],
  CANADA: [-106.0, 56.0],
  BRAZIL: [-51.9, -14.2],
  AUSTRALIA: [133.7, -25.2],
  GLOBAL: [25.0, 24.0],
};

const pickLatLon = (label: string, fallback: [number, number]): [number, number] => {
  const up = String(label || "").toUpperCase();
  for (const k of Object.keys(GEO_HUBS)) {
    if (up.includes(k)) return GEO_HUBS[k];
  }
  return fallback;
};

const MapZoomOverlay: React.FC<{ beat: V2Beat; theme: ThemePalette }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(20, beat.duration_frames);
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 180, mass: 0.7 } });
  const arcProgress = interpolate(frame, [8, Math.min(52, dur - 6)], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const ll1 = pickLatLon(beat.map_from || "INDIA", [78.9, 22.5]);
  const ll2 = pickLatLon(beat.map_to || "TAIWAN", [121.0, 23.7]);
  const [x1, y1] = projectMiller(ll1[0], ll1[1]);
  const [x2, y2] = projectMiller(ll2[0], ll2[1]);

  // Smart dynamic camera zoom directly into the active countries!
  const midX = (x1 + x2) / 2;
  const midY = (y1 + y2) / 2;
  const span = Math.max(Math.abs(x2 - x1), Math.abs(y2 - y1) * 1.4, 120);
  const targetScale = Math.max(1.25, Math.min(2.6, 560 / span));
  const curScale = interpolate(frame, [0, dur], [Math.max(1.08, targetScale * 0.84), targetScale], {
    extrapolateRight: "clamp",
  });
  const camTx = 450 - midX * curScale;
  const camTy = 250 - midY * curScale;

  const cx = (x1 + x2) / 2;
  const cy = Math.min(y1, y2) - Math.min(95, span * 0.34);
  const approxLen = Math.hypot(x2 - x1, y2 - y1) * 1.35 + 60;
  const pulseR = 7 + 12 * ((frame % 24) / 24);
  const pulseOp = 0.85 * (1 - (frame % 24) / 24);

  const indiaActive = /INDIA|MUMBAI|DELHI|GUJARAT|DHOLERA|ASSAM|BENGALURU/i.test(
    `${beat.map_from || ""} ${beat.map_to || ""}`
  );

  return (
    <div
      style={{
        position: "absolute",
        top: 280,
        left: 48,
        right: 48,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 20,
        opacity: interpolate(frame, [0, 3], [0.85, 1], { extrapolateRight: "clamp" }),
        transform: `scale(${0.97 + 0.03 * enter})`,
      }}
    >
      <div
        style={{
          padding: "8px 20px",
          borderRadius: 999,
          backgroundColor: "rgba(56, 189, 248, 0.16)",
          border: "1px solid rgba(56, 189, 248, 0.45)",
          color: "#7DD3FC",
          fontFamily: FONT_STACK,
          fontSize: 22,
          fontWeight: 800,
          letterSpacing: "0.1em",
          textTransform: "uppercase",
        }}
      >
        GEOPOLITICAL VECTOR MAP
      </div>

      <div
        style={{
          fontFamily: FONT_STACK,
          fontSize: 40,
          fontWeight: 900,
          color: "#FFFFFF",
          textAlign: "center",
          textTransform: "uppercase",
          letterSpacing: "-0.02em",
          textShadow: "0 6px 24px rgba(0,0,0,0.8)",
        }}
      >
        {beat.card_headline || `${beat.map_from || "INDIA"} TO ${beat.map_to || "GLOBAL"}`}
      </div>

      <div
        style={{
          width: "100%",
          height: 620,
          borderRadius: 28,
          overflow: "hidden",
          background: "radial-gradient(circle at 50% 45%, #0D1B30 0%, #050A14 100%)",
          border: "1.5px solid rgba(56, 189, 248, 0.34)",
          boxShadow: "0 30px 84px rgba(0,0,0,0.78)",
          position: "relative",
        }}
      >
        <svg viewBox="0 0 900 480" preserveAspectRatio="xMidYMid slice" style={{ width: "100%", height: "100%" }}>
          <g transform={`translate(${camTx}, ${camTy}) scale(${curScale})`}>
            {/* Subtle Geo Lat/Lon Grid */}
            {[80, 160, 240, 320, 400].map((gy) => (
              <line key={gy} x1={0} y1={gy} x2={900} y2={gy} stroke="rgba(148,163,184,0.10)" strokeWidth={0.7} />
            ))}
            {[150, 300, 450, 600, 750].map((gx) => (
              <line key={gx} x1={gx} y1={0} x2={gx} y2={480} stroke="rgba(148,163,184,0.10)" strokeWidth={0.7} />
            ))}

            {/* Real World Vector Coastlines (null/empty-safe for resilient CI bundling) */}
            {(Array.isArray(WORLD_COUNTRY_PATHS) ? WORLD_COUNTRY_PATHS : []).map((c, idx) => (
              <path
                key={c?.id || idx}
                d={c?.d || ""}
                fill="#152742"
                stroke="#2A4A73"
                strokeWidth={0.8 / curScale}
                strokeLinejoin="round"
              />
            ))}

            {/* Official Survey of India Accurate Composite Boundary (Full J&K + Ladakh) */}
            {INDIA_OFFICIAL_PATH ? (
              <path
                d={INDIA_OFFICIAL_PATH}
                fill={indiaActive ? "rgba(250, 204, 21, 0.32)" : "#1A3254"}
                stroke={indiaActive ? theme.accent : "#38BDF8"}
                strokeWidth={(indiaActive ? 1.9 : 1.1) / curScale}
                strokeLinejoin="round"
              />
            ) : null}

            {/* Animated Glowing Geodesic Flight Arc */}
            <path
              d={`M ${x1} ${y1} Q ${cx} ${cy} ${x2} ${y2}`}
              fill="none"
              stroke={theme.accent}
              strokeWidth={4.2 / curScale}
              strokeLinecap="round"
              strokeDasharray={approxLen}
              strokeDashoffset={approxLen * (1 - arcProgress)}
            />

            {/* Origin Pin */}
            <circle cx={x1} cy={y1} r={pulseR / curScale} fill="none" stroke={theme.accent} strokeWidth={2.2 / curScale} opacity={pulseOp} />
            <circle cx={x1} cy={y1} r={6.5 / curScale} fill={theme.accent} />
            <text
              x={x1}
              y={y1 + 22 / curScale}
              fill="#FFFFFF"
              fontSize={18 / curScale}
              fontWeight={900}
              textAnchor="middle"
              fontFamily={FONT_STACK}
              style={{ paintOrder: "stroke", stroke: "#050A14", strokeWidth: `${4 / curScale}px` }}
            >
              {beat.map_from || "INDIA"}
            </text>

            {/* Destination Pin */}
            <circle cx={x2} cy={y2} r={pulseR / curScale} fill="none" stroke="#38BDF8" strokeWidth={2.2 / curScale} opacity={pulseOp * arcProgress} />
            <circle cx={x2} cy={y2} r={6.5 / curScale} fill="#38BDF8" opacity={Math.max(0.35, arcProgress)} />
            <text
              x={x2}
              y={y2 - 14 / curScale}
              fill="#7DD3FC"
              fontSize={18 / curScale}
              fontWeight={900}
              textAnchor="middle"
              fontFamily={FONT_STACK}
              style={{ paintOrder: "stroke", stroke: "#050A14", strokeWidth: `${4 / curScale}px` }}
            >
              {beat.map_to || "GLOBAL"}
            </text>
          </g>
        </svg>
      </div>
    </div>
  );
};

const HookBanner: React.FC<{ topLine: string; yellowLine: string; theme: ThemePalette }> = ({
  topLine,
  yellowLine,
  theme,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 13, stiffness: 210, mass: 0.65 } });

  return (
    <div
      style={{
        position: "absolute",
        top: 195,
        left: 56,
        right: 56,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 12,
        transform: `translateY(${(1 - pop) * -30}px) scale(${0.90 + 0.10 * pop})`,
        opacity: Math.min(1, frame / 5),
      }}
    >
      <div
        style={{
          fontFamily: FONT_STACK,
          fontSize: 56,
          fontWeight: 900,
          letterSpacing: "-0.02em",
          color: "#FFFFFF",
          textAlign: "center",
          lineHeight: 1.06,
          textTransform: "uppercase",
          textShadow: "0 8px 30px rgba(0,0,0,0.92)",
        }}
      >
        {topLine}
      </div>
      <div
        style={{
          padding: "11px 28px",
          borderRadius: 14,
          backgroundColor: theme.accent,
          color: "#09090B",
          fontFamily: FONT_STACK,
          fontSize: 46,
          fontWeight: 900,
          letterSpacing: "-0.02em",
          textAlign: "center",
          lineHeight: 1.12,
          textTransform: "uppercase",
          boxShadow: `0 16px 40px ${theme.accentSoft}`,
        }}
      >
        {yellowLine}
      </div>
    </div>
  );
};

const StatCardOverlay: React.FC<{ beat: V2Beat; theme: ThemePalette }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 190, mass: 0.7 } });
  const bars = Array.isArray(beat.compare_bars) ? beat.compare_bars.slice(0, 2) : [];

  return (
    <div
      style={{
        position: "absolute",
        top: 340,
        left: 64,
        right: 64,
        padding: "42px 38px",
        borderRadius: 30,
        backgroundColor: "rgba(11, 15, 26, 0.90)",
        border: "1.5px solid rgba(255, 255, 255, 0.16)",
        boxShadow: "0 30px 80px rgba(0, 0, 0, 0.75)",
        transform: `translateY(${(1 - enter) * 32}px) scale(${0.94 + 0.06 * enter})`,
        opacity: Math.min(1, frame / 5),
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 18,
      }}
    >
      <div
        style={{
          padding: "7px 18px",
          borderRadius: 999,
          backgroundColor: "rgba(56, 189, 248, 0.16)",
          border: "1px solid rgba(56, 189, 248, 0.42)",
          color: "#7DD3FC",
          fontFamily: FONT_STACK,
          fontSize: 22,
          fontWeight: 800,
          letterSpacing: "0.1em",
          textTransform: "uppercase",
        }}
      >
        {beat.eyebrow || "VERIFIED DATA"}
      </div>

      <div
        style={{
          fontFamily: FONT_STACK,
          fontSize: 112,
          fontWeight: 900,
          letterSpacing: "-0.04em",
          color: theme.accent,
          lineHeight: 1.0,
          textAlign: "center",
        }}
      >
        {beat.stat_value}
      </div>

      <div style={{ fontFamily: FONT_STACK, fontSize: 32, fontWeight: 800, color: "#F8FAFC", textAlign: "center", lineHeight: 1.25, textTransform: "uppercase", letterSpacing: "0.03em" }}>
        {beat.stat_label}
      </div>

      {bars.length < 2 && (
        <div style={{ width: "100%", marginTop: 12, display: "flex", flexDirection: "column", alignItems: "center", gap: 14 }}>
          <svg viewBox="0 0 600 96" style={{ width: "100%", height: 96, overflow: "visible" }}>
            <defs>
              <linearGradient id="sparkFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={theme.accent} stopOpacity="0.34" />
                <stop offset="100%" stopColor={theme.accent} stopOpacity="0.0" />
              </linearGradient>
            </defs>
            <path
              d="M 10 82 Q 110 76 190 62 T 370 38 T 590 12 L 590 92 L 10 92 Z"
              fill="url(#sparkFill)"
              opacity={interpolate(frame, [6, 26], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })}
            />
            <path
              d="M 10 82 Q 110 76 190 62 T 370 38 T 590 12"
              fill="none"
              stroke={theme.accent}
              strokeWidth={6}
              strokeLinecap="round"
              strokeDasharray={680}
              strokeDashoffset={680 * (1 - interpolate(frame, [3, 28], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }))}
            />
            <circle
              cx={590}
              cy={12}
              r={9}
              fill={theme.accent}
              opacity={interpolate(frame, [24, 30], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })}
            />
          </svg>
          <div style={{ width: "100%", height: 10, borderRadius: 999, backgroundColor: "rgba(255,255,255,0.10)", overflow: "hidden" }}>
            <div
              style={{
                width: `${interpolate(frame, [4, 28], [0, 86], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })}%`,
                height: "100%",
                borderRadius: 999,
                background: `linear-gradient(90deg, ${theme.secondary}, ${theme.accent})`,
              }}
            />
          </div>
        </div>
      )}

      {bars.length >= 2 && (
        <div style={{ width: "100%", marginTop: 14, display: "flex", flexDirection: "column", gap: 18 }}>
          {bars.map((bar, idx) => {
            const pct = Math.max(10, Math.min(100, Number(bar.pct || 50)));
            const fillW = interpolate(frame, [4, 24], [0, pct], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
            return (
              <div key={idx} style={{ width: "100%" }}>
                <div style={{ display: "flex", justifyContent: "space-between", fontFamily: FONT_STACK, fontSize: 25, fontWeight: 800, color: idx === 0 ? theme.accent : "#CBD5E1", marginBottom: 8 }}>
                  <span>{bar.label}</span>
                  <span>{bar.value || `${pct}%`}</span>
                </div>
                <div style={{ width: "100%", height: 20, borderRadius: 999, backgroundColor: "rgba(255,255,255,0.09)", overflow: "hidden" }}>
                  <div style={{ width: `${fillW}%`, height: "100%", borderRadius: 999, background: idx === 0 ? `linear-gradient(90deg, ${theme.accent}, ${theme.secondary})` : "linear-gradient(90deg, #64748B, #94A3B8)" }} />
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

const ProofCardOverlay: React.FC<{ beat: V2Beat }> = ({ beat }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 185, mass: 0.7 } });
  const sweep = interpolate(frame, [8, 28], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const quote = beat.quote || "";
  const hl = beat.highlight_phrase || "";
  let before = quote, match = "", after = "";
  if (hl) {
    const idx = quote.toLowerCase().indexOf(hl.toLowerCase());
    if (idx !== -1) {
      before = quote.slice(0, idx);
      match = quote.slice(idx, idx + hl.length);
      after = quote.slice(idx + hl.length);
    }
  }
  return (
    <div
      style={{
        position: "absolute",
        top: 360,
        left: 60,
        right: 60,
        padding: "36px 36px 40px",
        borderRadius: 24,
        backgroundColor: "#F8FAFC",
        color: "#0F172A",
        boxShadow: "0 30px 80px rgba(0, 0, 0, 0.75)",
        transform: `translateY(${(1 - enter) * 30}px) rotate(${(1 - enter) * -1.8}deg)`,
        opacity: Math.min(1, frame / 5),
      }}
    >
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", paddingBottom: 18, marginBottom: 20, borderBottom: "2px solid #E2E8F0" }}>
        <div style={{ display: "inline-flex", alignItems: "center", gap: 10, fontFamily: FONT_STACK, fontSize: 22, fontWeight: 900, letterSpacing: "0.06em", color: "#0F172A", textTransform: "uppercase" }}>
          <span style={{ width: 12, height: 12, borderRadius: 99, backgroundColor: "#EF4444" }} />
          {beat.publisher || "VERIFIED REPORT"}
        </div>
        <div style={{ fontFamily: FONT_STACK, fontSize: 20, fontWeight: 700, color: "#64748B" }}>DOCUMENTARY PROOF</div>
      </div>
      {beat.card_headline ? (
        <div style={{ fontFamily: FONT_STACK, fontSize: 38, fontWeight: 900, color: "#09090B", lineHeight: 1.18, marginBottom: 18 }}>
          {beat.card_headline}
        </div>
      ) : null}
      <div style={{ fontFamily: FONT_STACK, fontSize: 32, fontWeight: 600, color: "#1E293B", lineHeight: 1.45 }}>
        {before}
        {match ? (
          <span style={{ backgroundImage: `linear-gradient(90deg, #FEF08A ${sweep}%, transparent ${sweep}%)`, padding: "2px 8px", borderRadius: 6, fontWeight: 900, color: "#09090B" }}>
            {match}
          </span>
        ) : null}
        {after}
      </div>
    </div>
  );
};

const SplitCompareOverlay: React.FC<{ beat: V2Beat; theme: ThemePalette }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enterL = spring({ frame, fps, config: { damping: 16, stiffness: 190, mass: 0.7 } });
  const enterR = spring({ frame: Math.max(0, frame - 6), fps, config: { damping: 16, stiffness: 190, mass: 0.7 } });
  let topTitle = beat.split_left_title || "OLD SYSTEM";
  let topVal = beat.split_left_val || "";
  let botTitle = beat.split_right_title || "NEW REALITY";
  let botVal = beat.split_right_val || "";
  const topLooksWinner = /\b(winner|modern|new|dominant|leader|zero\s*cost)\b/i.test(`${topTitle} ${topVal}`);
  const botLooksCostly = /\b(old|legacy|slow|outdated|traditional|costly)\b/i.test(`${botTitle} ${botVal}`);
  if (topLooksWinner && botLooksCostly) {
    [topTitle, botTitle] = [botTitle, topTitle];
    [topVal, botVal] = [botVal, topVal];
  }
  return (
    <div style={{ position: "absolute", top: 320, left: 60, right: 60, display: "flex", flexDirection: "column", gap: 22 }}>
      <div style={{ padding: "34px 34px", borderRadius: 26, backgroundColor: "rgba(30, 14, 22, 0.90)", border: "1.5px solid rgba(248, 113, 113, 0.45)", boxShadow: "0 24px 60px rgba(0,0,0,0.65)", transform: `translateX(${(1 - enterL) * -56}px)`, opacity: Math.min(1, frame / 5) }}>
        <div style={{ fontFamily: FONT_STACK, fontSize: 22, fontWeight: 800, color: "#FCA5A5", letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: 8 }}>
          {topTitle}
        </div>
        <div style={{ fontFamily: FONT_STACK, fontSize: 46, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.14 }}>
          {topVal}
        </div>
      </div>
      <div style={{ display: "flex", justifyContent: "center", margin: "-12px 0" }}>
        <div style={{ width: 72, height: 72, borderRadius: 999, backgroundColor: theme.accent, color: "#09090B", display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_STACK, fontSize: 28, fontWeight: 900, boxShadow: `0 10px 30px ${theme.accentSoft}` }}>
          VS
        </div>
      </div>
      <div style={{ padding: "34px 34px", borderRadius: 26, backgroundColor: "rgba(10, 26, 22, 0.92)", border: `2px solid ${theme.secondary}`, boxShadow: "0 24px 60px rgba(0,0,0,0.68)", transform: `translateX(${(1 - enterR) * 56}px)`, opacity: Math.min(1, Math.max(0, (frame - 4) / 6)) }}>
        <div style={{ fontFamily: FONT_STACK, fontSize: 22, fontWeight: 800, color: theme.accent, letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: 8 }}>
          {botTitle}
        </div>
        <div style={{ fontFamily: FONT_STACK, fontSize: 46, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.14 }}>
          {botVal}
        </div>
      </div>
    </div>
  );
};

const V2Captions: React.FC<{ segments: V2CaptionSegment[]; theme: ThemePalette }> = ({ segments, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const seg = segments.find((s) => frame >= s.startFrame && frame <= s.endFrame);
  if (!seg || !seg.words?.length) return null;
  const segPop = spring({ frame: Math.max(0, frame - seg.startFrame), fps, config: { damping: 16, stiffness: 240, mass: 0.5 } });

  return (
    <div style={{ position: "absolute", left: 52, right: 52, bottom: 320, display: "flex", justifyContent: "center", pointerEvents: "none" }}>
      <div
        style={{
          display: "inline-flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "center",
          gap: "8px 18px",
          padding: "16px 30px",
          borderRadius: 22,
          backgroundColor: theme.pillBg,
          border: "1.5px solid rgba(255, 255, 255, 0.16)",
          boxShadow: "0 18px 48px rgba(0, 0, 0, 0.66)",
          transform: `scale(${0.93 + 0.07 * segPop})`,
        }}
      >
        {seg.words.map((w, idx) => {
          const active = frame >= w.startFrame && frame <= w.endFrame;
          const wPop = active ? spring({ frame: Math.max(0, frame - w.startFrame), fps, config: { damping: 14, stiffness: 280, mass: 0.4 } }) : 0;
          return (
            <span
              key={`${idx}_${w.text}`}
              style={{
                fontFamily: FONT_STACK,
                fontSize: 46,
                fontWeight: 900,
                letterSpacing: "0.01em",
                lineHeight: 1.15,
                textTransform: "uppercase",
                color: active ? theme.accent : "#FFFFFF",
                transform: active ? `scale(${1 + 0.06 * wPop})` : "scale(1)",
                display: "inline-block",
                whiteSpace: "nowrap",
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

export const V2StudioComposition: React.FC<{ spec?: V2SceneSpec }> = ({ spec }) => {
  const frame = useCurrentFrame();
  if (!spec || !Array.isArray(spec.beats) || spec.beats.length === 0) {
    return (
      <AbsoluteFill style={{ backgroundColor: "#06080F", justifyContent: "center", alignItems: "center", color: "#fff" }}>
        V2 Hybrid Studio Ready
      </AbsoluteFill>
    );
  }

  const theme = THEMES[spec.style || "finance_pro"] || THEMES.finance_pro;
  const progressPct = Math.min(100, (frame / Math.max(1, spec.total_frames)) * 100);

  return (
    <AbsoluteFill style={{ backgroundColor: "#06080F" }}>
      {spec.beats.map((beat, idx) => {
        const hasRealVideo = Boolean(beat.video_url);
        const useEditorialFrame = !hasRealVideo && beat.archetype === "real_photo" && Boolean(beat.is_real_photo) && Boolean(beat.is_landscape);
        const blurredBg =
          useEditorialFrame ||
          beat.archetype === "stat_card" ||
          beat.archetype === "proof_card" ||
          beat.archetype === "split_compare" ||
          beat.archetype === "brand_collage" ||
          beat.archetype === "map_zoom";

        return (
          <Sequence key={beat.beat_id} from={beat.start_frame} durationInFrames={beat.duration_frames}>
            {hasRealVideo ? (
              <RealVideoClipLayer beat={beat} theme={theme} isHook={idx === 0} />
            ) : (
              <AnimatedBackdrop
                imageUrl={beat.image_url}
                durationFrames={beat.duration_frames}
                motion={beat.motion}
                blurred={blurredBg}
                isFirst={idx === 0}
              />
            )}

            {idx === 0 && <HookBanner topLine={spec.hook_top} yellowLine={spec.hook_yellow} theme={theme} />}

            {/* Real Landscape Documentary Photo in Crisp Editorial Frame */}
            {useEditorialFrame && <RealEditorialPhotoFrame beat={beat} theme={theme} isHook={idx === 0} />}

            {/* Full-bleed Portrait Real Photo subtle archive tag */}
            {beat.archetype === "real_photo" && beat.is_real_photo && !beat.is_landscape && idx > 0 && beat.source_badge ? (
              <div
                style={{
                  position: "absolute",
                  top: 130,
                  left: 56,
                  padding: "8px 18px",
                  borderRadius: 999,
                  backgroundColor: "rgba(9, 11, 18, 0.78)",
                  border: `1px solid ${theme.accentSoft}`,
                  color: "#F8FAFC",
                  fontFamily: FONT_STACK,
                  fontSize: 20,
                  fontWeight: 800,
                  letterSpacing: "0.08em",
                }}
              >
                {beat.source_badge}
              </div>
            ) : null}

            {beat.archetype === "brand_collage" && <BrandCollageOverlay beat={beat} theme={theme} />}
            {beat.archetype === "map_zoom" && <MapZoomOverlay beat={beat} theme={theme} />}
            {beat.archetype === "stat_card" && <StatCardOverlay beat={beat} theme={theme} />}
            {beat.archetype === "proof_card" && <ProofCardOverlay beat={beat} />}
            {beat.archetype === "split_compare" && <SplitCompareOverlay beat={beat} theme={theme} />}
          </Sequence>
        );
      })}

      {/* Retention Top Progress Bar */}
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 6, backgroundColor: "rgba(255,255,255,0.10)" }}>
        <div style={{ width: `${progressPct}%`, height: "100%", background: `linear-gradient(90deg, ${theme.secondary}, ${theme.accent})` }} />
      </div>

      {/* Exact Script-Locked 3-Word Captions */}
      <V2Captions segments={spec.captions || []} theme={theme} />
    </AbsoluteFill>
  );
};
