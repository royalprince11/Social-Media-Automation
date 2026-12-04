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

export interface V2TimelineItem {
  year: string;
  label: string;
}

export interface V2SpecItem {
  label: string;
  value: string;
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
    | "news_collage"
    | "spec_grid"
    | "timeline_reveal"
    | "headline_cutout"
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
  timeline_items?: V2TimelineItem[];
  spec_items?: V2SpecItem[];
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

// Bundled via @fontsource in Root.tsx -> identical cinema typography on Windows & Ubuntu CI!
const FONT_DISPLAY = '"Anton", "Poppins", sans-serif';
const FONT_UI = '"Poppins", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';

interface ThemePalette {
  accent: string;
  accentSoft: string;
  secondary: string;
  bgBase: string;
  pillBg: string;
  pillBorder: string;
  cardBg: string;
  cardBorder: string;
  surfaceMode: "grid_hud" | "paper_grain" | "cyber_grid" | "scanline_noir" | "broadcast_clean";
  hookVariant: "editorial_bar" | "magazine_stamp" | "glass_chip" | "noir_dossier" | "kinetic_burst";
  captionVariant: "dark_gold" | "warm_editorial" | "cyan_glass" | "amber_noir" | "royal_punch";
}

const THEMES: Record<string, ThemePalette> = {
  finance_pro: {
    accent: "#FACC15",
    accentSoft: "rgba(250, 204, 21, 0.28)",
    secondary: "#10B981",
    bgBase: "#070A12",
    pillBg: "rgba(8, 12, 20, 0.90)",
    pillBorder: "rgba(250, 204, 21, 0.34)",
    cardBg: "rgba(10, 15, 26, 0.92)",
    cardBorder: "rgba(250, 204, 21, 0.28)",
    surfaceMode: "grid_hud",
    hookVariant: "editorial_bar",
    captionVariant: "dark_gold",
  },
  aevy_doc: {
    accent: "#FDE047",
    accentSoft: "rgba(253, 224, 71, 0.30)",
    secondary: "#F97316",
    bgBase: "#121110",
    pillBg: "rgba(16, 14, 12, 0.92)",
    pillBorder: "rgba(249, 115, 22, 0.35)",
    cardBg: "rgba(18, 16, 15, 0.92)",
    cardBorder: "rgba(255, 255, 255, 0.18)",
    surfaceMode: "paper_grain",
    hookVariant: "magazine_stamp",
    captionVariant: "warm_editorial",
  },
  tech_glass: {
    accent: "#38BDF8",
    accentSoft: "rgba(56, 189, 248, 0.32)",
    secondary: "#818CF8",
    bgBase: "#030712",
    pillBg: "rgba(6, 14, 32, 0.88)",
    pillBorder: "rgba(56, 189, 248, 0.42)",
    cardBg: "rgba(8, 18, 38, 0.86)",
    cardBorder: "rgba(56, 189, 248, 0.38)",
    surfaceMode: "cyber_grid",
    hookVariant: "glass_chip",
    captionVariant: "cyan_glass",
  },
  mystery_dark: {
    accent: "#F59E0B",
    accentSoft: "rgba(245, 158, 11, 0.30)",
    secondary: "#EF4444",
    bgBase: "#09080D",
    pillBg: "rgba(12, 10, 16, 0.92)",
    pillBorder: "rgba(239, 68, 68, 0.38)",
    cardBg: "rgba(14, 11, 18, 0.93)",
    cardBorder: "rgba(245, 158, 11, 0.30)",
    surfaceMode: "scanline_noir",
    hookVariant: "noir_dossier",
    captionVariant: "amber_noir",
  },
  viral_fast: {
    accent: "#BEF264",
    accentSoft: "rgba(190, 242, 100, 0.32)",
    secondary: "#2563EB",
    bgBase: "#040814",
    pillBg: "rgba(10, 22, 54, 0.92)",
    pillBorder: "rgba(190, 242, 100, 0.40)",
    cardBg: "rgba(8, 16, 36, 0.92)",
    cardBorder: "rgba(56, 189, 248, 0.34)",
    surfaceMode: "broadcast_clean",
    hookVariant: "kinetic_burst",
    captionVariant: "royal_punch",
  },
};

const resolveMedia = (rel?: string): string => {
  if (!rel) return "";
  if (rel.startsWith("http://") || rel.startsWith("https://") || rel.startsWith("data:")) {
    return rel;
  }
  return staticFile(rel.replace(/^\/+/, ""));
};

const SurfaceTextureOverlay: React.FC<{ mode: ThemePalette["surfaceMode"] }> = ({ mode }) => {
  if (mode === "grid_hud" || mode === "cyber_grid") {
    return (
      <AbsoluteFill
        style={{
          pointerEvents: "none",
          opacity: mode === "cyber_grid" ? 0.16 : 0.10,
          backgroundImage:
            mode === "cyber_grid"
              ? "linear-gradient(rgba(56,189,248,0.22) 1px, transparent 1px), linear-gradient(90deg, rgba(56,189,248,0.22) 1px, transparent 1px)"
              : "linear-gradient(rgba(250,204,21,0.16) 1px, transparent 1px), linear-gradient(90deg, rgba(250,204,21,0.16) 1px, transparent 1px)",
          backgroundSize: "54px 54px",
        }}
      />
    );
  }
  if (mode === "scanline_noir") {
    return (
      <AbsoluteFill
        style={{
          pointerEvents: "none",
          opacity: 0.14,
          backgroundImage:
            "repeating-linear-gradient(0deg, rgba(0,0,0,0.55) 0px, rgba(0,0,0,0.55) 2px, transparent 2px, transparent 6px)",
        }}
      />
    );
  }
  if (mode === "paper_grain") {
    return (
      <AbsoluteFill
        style={{
          pointerEvents: "none",
          opacity: 0.08,
          backgroundImage: "radial-gradient(rgba(255,244,214,0.55) 1px, transparent 0)",
          backgroundSize: "16px 16px",
        }}
      />
    );
  }
  return null;
};

const AnimatedBackdrop: React.FC<{
  imageUrl: string;
  durationFrames: number;
  motion?: string;
  blurred?: boolean;
  isFirst?: boolean;
  accentSoft: string;
}> = ({ imageUrl, durationFrames, motion = "zoom_in", blurred = false, isFirst = false, accentSoft }) => {
  const frame = useCurrentFrame();
  const dur = Math.max(15, durationFrames);

  let scale = 1.06;
  let tx = 0;
  let ty = 0;
  if (motion === "zoom_in") {
    scale = interpolate(frame, [0, dur], [1.02, 1.15], { extrapolateRight: "clamp" });
  } else if (motion === "zoom_out") {
    scale = interpolate(frame, [0, dur], [1.16, 1.03], { extrapolateRight: "clamp" });
  } else if (motion === "pan_left") {
    scale = 1.14;
    tx = interpolate(frame, [0, dur], [28, -28], { extrapolateRight: "clamp" });
  } else if (motion === "pan_right") {
    scale = 1.14;
    tx = interpolate(frame, [0, dur], [-28, 28], { extrapolateRight: "clamp" });
  } else if (motion === "whip_zoom") {
    const punch = interpolate(frame, [0, 7], [1.24, 1.05], { extrapolateRight: "clamp" });
    const drift = interpolate(frame, [7, dur], [1.05, 1.13], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    scale = frame < 7 ? punch : drift;
    ty = frame < 7 ? interpolate(frame, [0, 7], [-14, 0], { extrapolateRight: "clamp" }) : 0;
  }

  const cutGlow = !isFirst ? interpolate(frame, [0, 6], [0.22, 0], { extrapolateRight: "clamp" }) : 0;

  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#06080F" }}>
      {imageUrl ? (
        <Img
          src={resolveMedia(imageUrl)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${scale}) translate(${tx}px, ${ty}px)`,
            filter: blurred
              ? "blur(24px) brightness(0.26) saturate(1.18)"
              : "contrast(1.07) saturate(1.08)",
          }}
        />
      ) : null}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(5,7,14,0.74) 0%, rgba(5,7,14,0.08) 25%, rgba(5,7,14,0.14) 64%, rgba(5,7,14,0.92) 100%)",
        }}
      />
      {cutGlow > 0.01 ? (
        <AbsoluteFill
          style={{
            background: `radial-gradient(circle at 50% 30%, ${accentSoft} 0%, transparent 72%)`,
            opacity: cutGlow * 2.2,
          }}
        />
      ) : null}
    </AbsoluteFill>
  );
};

/* Editorial Photo Frame for Real Landscape Photographs */
const RealEditorialPhotoFrame: React.FC<{ beat: V2Beat; theme: ThemePalette; isHook: boolean }> = ({
  beat,
  theme,
  isHook,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 15, stiffness: 195, mass: 0.68 } });
  const innerZoom = interpolate(frame, [0, Math.max(15, beat.duration_frames)], [1.0, 1.10], {
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        position: "absolute",
        top: isHook ? 485 : 310,
        left: 48,
        right: 48,
        display: "flex",
        flexDirection: "column",
        gap: 18,
        transform: `perspective(1200px) rotateY(${interpolate(frame, [0, Math.max(20, beat.duration_frames)], [-2.6, 2.6], { extrapolateRight: 'clamp' })}deg) rotateX(1.2deg) translateY(${(1 - enter) * 30}px) scale(${0.94 + 0.06 * enter})`,
        opacity: Math.min(1, frame / 5),
      }}
    >
      <div
        style={{
          width: "100%",
          height: 680,
          borderRadius: 26,
          overflow: "hidden",
          border: `2px solid ${theme.cardBorder}`,
          boxShadow: "0 32px 84px rgba(0, 0, 0, 0.80)",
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
        {beat.source_badge ? (
          <div
            style={{
              position: "absolute",
              top: 20,
              left: 20,
              padding: "8px 16px",
              borderRadius: 999,
              backgroundColor: "rgba(9, 11, 18, 0.84)",
              border: `1.5px solid ${theme.accentSoft}`,
              color: "#F8FAFC",
              fontFamily: FONT_UI,
              fontSize: 18,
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
      </div>

      {!isHook && beat.photo_caption ? (
        <div
          style={{
            alignSelf: "center",
            padding: "10px 24px",
            borderRadius: 999,
            backgroundColor: theme.cardBg,
            border: `1px solid ${theme.cardBorder}`,
            color: "#F8FAFC",
            fontFamily: FONT_UI,
            fontSize: 22,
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

/* Real Documentary Moving Video Footage Frame */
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
              backgroundColor: "rgba(9, 11, 18, 0.84)",
              border: `1.5px solid ${theme.accent}`,
              color: "#FFFFFF",
              fontFamily: FONT_UI,
              fontSize: 19,
              fontWeight: 800,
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
            borderRadius: 26,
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
                fontFamily: FONT_UI,
                fontSize: 18,
                fontWeight: 800,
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
      </div>
    </AbsoluteFill>
  );
};

/* NEW ARCHETYPE 1: Documentary Chronological Timeline Cascade */
const TimelineRevealOverlay: React.FC<{ beat: V2Beat; theme: ThemePalette }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const items = (beat.timeline_items || []).slice(0, 3);
  const lineH = interpolate(frame, [4, 28], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <div
      style={{
        position: "absolute",
        top: 290,
        left: 56,
        right: 56,
        padding: "36px 34px",
        borderRadius: 28,
        backgroundColor: theme.cardBg,
        border: `1.5px solid ${theme.cardBorder}`,
        boxShadow: "0 32px 88px rgba(0, 0, 0, 0.78)",
        display: "flex",
        flexDirection: "column",
        gap: 24,
      }}
    >
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <div
          style={{
            padding: "6px 16px",
            borderRadius: 999,
            backgroundColor: theme.accentSoft,
            color: theme.accent,
            fontFamily: FONT_UI,
            fontSize: 20,
            fontWeight: 800,
            letterSpacing: "0.10em",
            textTransform: "uppercase",
          }}
        >
          {beat.eyebrow || "TIMELINE BREAKDOWN"}
        </div>
        <div style={{ fontFamily: FONT_UI, fontSize: 18, fontWeight: 700, color: "#94A3B8" }}>CHRONOLOGY</div>
      </div>

      {beat.card_headline ? (
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 52,
            color: "#FFFFFF",
            lineHeight: 1.06,
            letterSpacing: "0.02em",
            textTransform: "uppercase",
          }}
        >
          {beat.card_headline}
        </div>
      ) : null}

      <div style={{ position: "relative", display: "flex", flexDirection: "column", gap: 22, paddingLeft: 34 }}>
        <div
          style={{
            position: "absolute",
            left: 10,
            top: 16,
            width: 4,
            height: `${lineH}%`,
            maxHeight: "calc(100% - 32px)",
            borderRadius: 99,
            background: `linear-gradient(180deg, ${theme.accent}, ${theme.secondary})`,
          }}
        />
        {items.map((it, idx) => {
          const pop = spring({
            frame: Math.max(0, frame - idx * 8),
            fps,
            config: { damping: 15, stiffness: 200, mass: 0.65 },
          });
          return (
            <div
              key={idx}
              style={{
                position: "relative",
                padding: "20px 24px",
                borderRadius: 20,
                backgroundColor: "rgba(255,255,255,0.05)",
                border: idx === items.length - 1 ? `2px solid ${theme.accent}` : "1px solid rgba(255,255,255,0.12)",
                transform: `translateX(${(1 - pop) * 44}px)`,
                opacity: Math.min(1, Math.max(0, (frame - idx * 7) / 6)),
              }}
            >
              <div
                style={{
                  position: "absolute",
                  left: -32,
                  top: "50%",
                  marginTop: -9,
                  width: 18,
                  height: 18,
                  borderRadius: 99,
                  backgroundColor: idx === items.length - 1 ? theme.accent : theme.secondary,
                  boxShadow: `0 0 18px ${theme.accentSoft}`,
                }}
              />
              <div
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: 36,
                  color: theme.accent,
                  letterSpacing: "0.04em",
                  lineHeight: 1.0,
                  marginBottom: 6,
                }}
              >
                {it.year}
              </div>
              <div
                style={{
                  fontFamily: FONT_UI,
                  fontSize: 28,
                  fontWeight: 700,
                  color: "#F8FAFC",
                  lineHeight: 1.25,
                }}
              >
                {it.label}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

/* NEW ARCHETYPE 2: Vox / Aevy TV Press Newspaper Headline Cutout with Highlighter Sweep */
const HeadlineCutoutOverlay: React.FC<{ beat: V2Beat; theme: ThemePalette }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 210, mass: 0.62 } });
  const sweep = interpolate(frame, [9, 28], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  const hlText = beat.card_headline || beat.quote || "BREAKING INVESTIGATION";
  const phrase = beat.highlight_phrase || "";
  let before = hlText;
  let match = "";
  let after = "";
  if (phrase) {
    const idx = hlText.toLowerCase().indexOf(phrase.toLowerCase());
    if (idx !== -1) {
      before = hlText.slice(0, idx);
      match = hlText.slice(idx, idx + phrase.length);
      after = hlText.slice(idx + phrase.length);
    }
  }

  return (
    <div
      style={{
        position: "absolute",
        top: 340,
        left: 52,
        right: 52,
        transform: `translateY(${(1 - enter) * 42}px) rotate(${interpolate(enter, [0, 1], [-4.5, -1.2])}deg) scale(${0.92 + 0.08 * enter})`,
        opacity: Math.min(1, frame / 4),
      }}
    >
      <div
        style={{
          padding: "36px 36px 42px",
          borderRadius: 14,
          backgroundColor: "#F5F1E6",
          color: "#111827",
          borderTop: `10px solid ${theme.secondary}`,
          boxShadow: "0 34px 90px rgba(0,0,0,0.82)",
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            paddingBottom: 14,
            marginBottom: 20,
            borderBottom: "3px double #1F2937",
          }}
        >
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: 30, letterSpacing: "0.08em", color: "#B91C1C" }}>
            {(beat.publisher || "SPECIAL REPORT").toUpperCase()}
          </div>
          <div
            style={{
              padding: "4px 12px",
              backgroundColor: "#111827",
              color: "#FEF08A",
              fontFamily: FONT_UI,
              fontSize: 17,
              fontWeight: 800,
              letterSpacing: "0.08em",
            }}
          >
            VERIFIED DISPATCH
          </div>
        </div>

        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 62,
            lineHeight: 1.08,
            letterSpacing: "0.01em",
            textTransform: "uppercase",
            color: "#09090B",
          }}
        >
          {before}
          {match ? (
            <span
              style={{
                backgroundImage: `linear-gradient(90deg, #FDE047 ${sweep}%, transparent ${sweep}%)`,
                padding: "0 10px",
                boxDecorationBreak: "clone",
              }}
            >
              {match}
            </span>
          ) : null}
          {after}
        </div>

        {beat.quote && beat.quote !== hlText ? (
          <div
            style={{
              marginTop: 22,
              paddingTop: 18,
              borderTop: "1px solid #CBD5E1",
              fontFamily: FONT_UI,
              fontSize: 26,
              fontWeight: 600,
              color: "#334155",
              lineHeight: 1.4,
            }}
          >
            {beat.quote}
          </div>
        ) : null}
      </div>
    </div>
  );
};


/* Pro Beat-Cut Visual Effects Layer (Rotates Chromatic Flash / Film Light-Leak / Cyber Scan Wipe) */
const TransitionFXOverlay: React.FC<{ beatIdx: number; theme: ThemePalette }> = ({ beatIdx, theme }) => {
  const frame = useCurrentFrame();
  if (beatIdx === 0 || frame > 11) return null;
  const fxKind = beatIdx % 3;

  if (fxKind === 0) {
    // Warm Cinema Light-Leak Flare
    const op = interpolate(frame, [0, 3, 11], [0, 0.42, 0], { extrapolateRight: "clamp" });
    const shift = interpolate(frame, [0, 11], [-180, 220], { extrapolateRight: "clamp" });
    return (
      <AbsoluteFill style={{ pointerEvents: "none", opacity: op, mixBlendMode: "screen" }}>
        <div
          style={{
            position: "absolute",
            inset: -120,
            transform: `translateX(${shift}px) rotate(-14deg)`,
            background: `radial-gradient(ellipse 45% 75% at 50% 45%, ${theme.accent} 0%, ${theme.secondary} 38%, transparent 72%)`,
          }}
        />
      </AbsoluteFill>
    );
  }

  if (fxKind === 1) {
    // Cyber Scanline Light Sweep
    const sweepY = interpolate(frame, [0, 10], [-200, 1920], { extrapolateRight: "clamp" });
    const op = interpolate(frame, [0, 2, 10], [0, 0.55, 0], { extrapolateRight: "clamp" });
    return (
      <AbsoluteFill style={{ pointerEvents: "none", opacity: op }}>
        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            top: sweepY,
            height: 160,
            background: `linear-gradient(180deg, transparent 0%, ${theme.accentSoft} 45%, ${theme.accent} 50%, ${theme.accentSoft} 55%, transparent 100%)`,
          }}
        />
      </AbsoluteFill>
    );
  }

  // Crisp RGB Impact Flash
  const op = interpolate(frame, [0, 6], [0.28, 0], { extrapolateRight: "clamp" });
  return (
    <AbsoluteFill
      style={{
        pointerEvents: "none",
        opacity: op,
        background: `linear-gradient(135deg, rgba(56,189,248,0.45) 0%, rgba(255,255,255,0.22) 50%, rgba(249,115,22,0.45) 100%)`,
        mixBlendMode: "screen",
      }}
    />
  );
};

/* NEW ARCHETYPE: 3D Editorial Magazine Real-Photo Collage with Scanner Sweep & Official Brand Chips */
const NewsCollageOverlay: React.FC<{ beat: V2Beat; theme: ThemePalette; isHook: boolean }> = ({
  beat,
  theme,
  isHook,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(20, beat.duration_frames);
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 205, mass: 0.62 } });
  const rotY = interpolate(frame, [0, dur], [3.5, -3.5], { extrapolateRight: "clamp" });
  const innerScale = interpolate(frame, [0, dur], [1.02, 1.13], { extrapolateRight: "clamp" });
  const scanX = interpolate(frame, [6, 32], [-140, 1080], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <div
      style={{
        position: "absolute",
        top: isHook ? 470 : 295,
        left: 46,
        right: 46,
        transform: `perspective(1300px) rotateY(${rotY}deg) rotateZ(${interpolate(enter, [0, 1], [-3.2, -0.8])}deg) scale(${0.92 + 0.08 * enter})`,
        opacity: Math.min(1, frame / 4),
      }}
    >
      {/* Offset editorial paper backplate */}
      <div
        style={{
          position: "absolute",
          inset: 10,
          transform: "translate(14px, 16px) rotate(1.8deg)",
          borderRadius: 24,
          backgroundColor: theme.accentSoft,
          border: `2px solid ${theme.accent}`,
          opacity: 0.55,
        }}
      />
      <div
        style={{
          position: "relative",
          borderRadius: 24,
          overflow: "hidden",
          backgroundColor: "#0B0F1A",
          border: "3px solid rgba(255,255,255,0.88)",
          boxShadow: "0 36px 96px rgba(0,0,0,0.86)",
        }}
      >
        <div style={{ width: "100%", height: 690, overflow: "hidden", position: "relative" }}>
          <Img
            src={resolveMedia(beat.image_url)}
            style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${innerScale})` }}
          />
          {/* Glossy Light-Sweep over real photo */}
          <div
            style={{
              position: "absolute",
              top: 0,
              bottom: 0,
              left: scanX,
              width: 110,
              transform: "skewX(-20deg)",
              background: "linear-gradient(90deg, transparent, rgba(255,255,255,0.28), transparent)",
              pointerEvents: "none",
            }}
          />
          {beat.source_badge ? (
            <div
              style={{
                position: "absolute",
                top: 18,
                left: 18,
                padding: "8px 16px",
                borderRadius: 999,
                backgroundColor: "rgba(9,11,18,0.88)",
                border: `1.5px solid ${theme.accent}`,
                color: "#FFFFFF",
                fontFamily: FONT_UI,
                fontSize: 18,
                fontWeight: 800,
                letterSpacing: "0.08em",
              }}
            >
              {beat.source_badge}
            </div>
          ) : null}

          {beat.brand_logos && beat.brand_logos.length > 0 ? (
            <div
              style={{
                position: "absolute",
                bottom: 18,
                right: 18,
                padding: "10px 16px",
                borderRadius: 16,
                backgroundColor: "rgba(248,250,252,0.95)",
                display: "flex",
                alignItems: "center",
                gap: 12,
                boxShadow: "0 12px 30px rgba(0,0,0,0.55)",
              }}
            >
              {beat.brand_logos.slice(0, 2).map((lg, i) => (
                <Img key={i} src={resolveMedia(lg.url)} style={{ height: 34, maxWidth: 96, objectFit: "contain" }} />
              ))}
            </div>
          ) : null}
        </div>

        {beat.photo_caption ? (
          <div
            style={{
              padding: "16px 24px",
              backgroundColor: theme.cardBg,
              borderTop: `2px solid ${theme.accent}`,
              fontFamily: FONT_DISPLAY,
              fontSize: 34,
              color: "#FFFFFF",
              letterSpacing: "0.03em",
              textTransform: "uppercase",
              textAlign: "center",
            }}
          >
            {beat.photo_caption}
          </div>
        ) : null}
      </div>
    </div>
  );
};

/* NEW ARCHETYPE: 2x2 Apple Dark-Glass Bento Spec Grid (Zero Empty Hallways on Tech/Price/Spec Beats!) */
const SpecGridOverlay: React.FC<{ beat: V2Beat; theme: ThemePalette }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const items = (beat.spec_items || []).slice(0, 4);

  return (
    <div
      style={{
        position: "absolute",
        top: 300,
        left: 52,
        right: 52,
        display: "flex",
        flexDirection: "column",
        gap: 20,
      }}
    >
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 10 }}>
        <div
          style={{
            padding: "7px 20px",
            borderRadius: 999,
            backgroundColor: theme.accentSoft,
            border: `1.5px solid ${theme.accent}`,
            color: theme.accent,
            fontFamily: FONT_UI,
            fontSize: 20,
            fontWeight: 800,
            letterSpacing: "0.1em",
            textTransform: "uppercase",
          }}
        >
          {beat.eyebrow || "KEY BREAKDOWN"}
        </div>
        {beat.card_headline ? (
          <div
            style={{
              fontFamily: FONT_DISPLAY,
              fontSize: 54,
              color: "#FFFFFF",
              textAlign: "center",
              textTransform: "uppercase",
              lineHeight: 1.05,
              textShadow: "0 8px 28px rgba(0,0,0,0.85)",
            }}
          >
            {beat.card_headline}
          </div>
        ) : null}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 18 }}>
        {items.map((it, idx) => {
          const pop = spring({
            frame: Math.max(0, frame - idx * 5),
            fps,
            config: { damping: 14, stiffness: 210, mass: 0.6 },
          });
          return (
            <div
              key={idx}
              style={{
                padding: "28px 24px",
                borderRadius: 24,
                backgroundColor: theme.cardBg,
                border: idx === 0 ? `2px solid ${theme.accent}` : `1.5px solid ${theme.cardBorder}`,
                boxShadow: "0 24px 64px rgba(0,0,0,0.72)",
                transform: `perspective(1000px) translateY(${(1 - pop) * 34}px) scale(${0.90 + 0.10 * pop})`,
                opacity: Math.min(1, Math.max(0, (frame - idx * 4) / 5)),
                display: "flex",
                flexDirection: "column",
                gap: 10,
              }}
            >
              <div style={{ fontFamily: FONT_UI, fontSize: 20, fontWeight: 800, color: "#94A3B8", letterSpacing: "0.08em", textTransform: "uppercase" }}>
                {it.label}
              </div>
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 52, color: idx % 2 === 0 ? theme.accent : "#FFFFFF", lineHeight: 1.05, letterSpacing: "0.01em" }}>
                {it.value}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

/* Official Brand Logo Showcase */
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
            fontFamily: FONT_DISPLAY,
            fontSize: 54,
            color: "#FFFFFF",
            textAlign: "center",
            textTransform: "uppercase",
            letterSpacing: "0.02em",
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
                <div style={{ fontFamily: FONT_DISPLAY, fontSize: 60, color: "#0F172A" }}>
                  {item.name.toUpperCase()}
                </div>
              )}
              <div style={{ fontFamily: FONT_UI, fontSize: 22, fontWeight: 800, color: "#475569", letterSpacing: "0.08em", textTransform: "uppercase" }}>
                {item.name}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

/* Real Vector World Map + Official Survey of India Boundary */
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
  INDIA: [78.9, 22.5], MUMBAI: [72.87, 19.07], DELHI: [77.2, 28.6], GUJARAT: [71.2, 22.3],
  DHOLERA: [72.2, 22.25], ASSAM: [92.9, 26.2], BENGALURU: [77.59, 12.97], VISAKHAPATNAM: [83.22, 17.69],
  TAIWAN: [121.0, 23.7], CHINA: [104.2, 35.8], JAPAN: [138.2, 36.2], KOREA: [127.8, 36.5],
  SINGAPORE: [103.8, 1.35], VIETNAM: [108.2, 14.0], ASIA: [98.0, 30.0], DUBAI: [55.27, 25.2],
  UAE: [54.3, 24.4], SAUDI: [45.0, 24.0], ISRAEL: [34.8, 31.5], RUSSIA: [95.0, 60.0],
  EUROPE: [12.0, 49.0], NETHERLANDS: [5.3, 52.1], GERMANY: [10.4, 51.1], FRANCE: [2.2, 46.2],
  UK: [-1.5, 52.5], LONDON: [-0.12, 51.5], AFRICA: [20.0, 4.0], USA: [-98.5, 39.5],
  AMERICA: [-98.5, 39.5], SILICON: [-122.0, 37.3], CALIFORNIA: [-119.4, 36.7],
  CANADA: [-106.0, 56.0], BRAZIL: [-51.9, -14.2], AUSTRALIA: [133.7, -25.2], GLOBAL: [25.0, 24.0],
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
  const arcProgress = interpolate(frame, [8, Math.min(52, dur - 6)], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  const ll1 = pickLatLon(beat.map_from || "INDIA", [78.9, 22.5]);
  const ll2 = pickLatLon(beat.map_to || "TAIWAN", [121.0, 23.7]);
  const [x1, y1] = projectMiller(ll1[0], ll1[1]);
  const [x2, y2] = projectMiller(ll2[0], ll2[1]);

  const midX = (x1 + x2) / 2;
  const midY = (y1 + y2) / 2;
  const span = Math.max(Math.abs(x2 - x1), Math.abs(y2 - y1) * 1.4, 120);
  const targetScale = Math.max(1.25, Math.min(2.6, 560 / span));
  const curScale = interpolate(frame, [0, dur], [Math.max(1.08, targetScale * 0.84), targetScale], { extrapolateRight: "clamp" });
  const camTx = 450 - midX * curScale;
  const camTy = 250 - midY * curScale;
  const cx = (x1 + x2) / 2;
  const cy = Math.min(y1, y2) - Math.min(95, span * 0.34);
  const approxLen = Math.hypot(x2 - x1, y2 - y1) * 1.35 + 60;
  const pulseR = 7 + 12 * ((frame % 24) / 24);
  const pulseOp = 0.85 * (1 - (frame % 24) / 24);
  const indiaActive = /INDIA|MUMBAI|DELHI|GUJARAT|DHOLERA|ASSAM|BENGALURU|VISAKHAPATNAM/i.test(`${beat.map_from || ""} ${beat.map_to || ""}`);

  return (
    <div style={{ position: "absolute", top: 280, left: 48, right: 48, display: "flex", flexDirection: "column", alignItems: "center", gap: 18, transform: `scale(${0.97 + 0.03 * enter})` }}>
      <div style={{ padding: "7px 20px", borderRadius: 999, backgroundColor: "rgba(56, 189, 248, 0.16)", border: "1px solid rgba(56, 189, 248, 0.45)", color: "#7DD3FC", fontFamily: FONT_UI, fontSize: 20, fontWeight: 800, letterSpacing: "0.1em", textTransform: "uppercase" }}>
        GEOPOLITICAL VECTOR MAP
      </div>
      <div style={{ fontFamily: FONT_DISPLAY, fontSize: 48, color: "#FFFFFF", textAlign: "center", textTransform: "uppercase", letterSpacing: "0.02em", textShadow: "0 6px 24px rgba(0,0,0,0.8)" }}>
        {beat.card_headline || `${beat.map_from || "INDIA"} TO ${beat.map_to || "GLOBAL"}`}
      </div>
      <div style={{ width: "100%", height: 620, borderRadius: 28, overflow: "hidden", background: "radial-gradient(circle at 50% 45%, #0D1B30 0%, #050A14 100%)", border: "1.5px solid rgba(56, 189, 248, 0.34)", boxShadow: "0 30px 84px rgba(0,0,0,0.78)" }}>
        <svg viewBox="0 0 900 480" preserveAspectRatio="xMidYMid slice" style={{ width: "100%", height: "100%" }}>
          <g transform={`translate(${camTx}, ${camTy}) scale(${curScale})`}>
            {[80, 160, 240, 320, 400].map((gy) => (<line key={gy} x1={0} y1={gy} x2={900} y2={gy} stroke="rgba(148,163,184,0.10)" strokeWidth={0.7} />))}
            {[150, 300, 450, 600, 750].map((gx) => (<line key={gx} x1={gx} y1={0} x2={gx} y2={480} stroke="rgba(148,163,184,0.10)" strokeWidth={0.7} />))}
            {(Array.isArray(WORLD_COUNTRY_PATHS) ? WORLD_COUNTRY_PATHS : []).map((c, idx) => (
              <path key={c?.id || idx} d={c?.d || ""} fill="#152742" stroke="#2A4A73" strokeWidth={0.8 / curScale} strokeLinejoin="round" />
            ))}
            {INDIA_OFFICIAL_PATH ? (
              <path d={INDIA_OFFICIAL_PATH} fill={indiaActive ? "rgba(250, 204, 21, 0.32)" : "#1A3254"} stroke={indiaActive ? theme.accent : "#38BDF8"} strokeWidth={(indiaActive ? 1.9 : 1.1) / curScale} strokeLinejoin="round" />
            ) : null}
            <path d={`M ${x1} ${y1} Q ${cx} ${cy} ${x2} ${y2}`} fill="none" stroke={theme.accent} strokeWidth={4.2 / curScale} strokeLinecap="round" strokeDasharray={approxLen} strokeDashoffset={approxLen * (1 - arcProgress)} />
            <circle cx={x1} cy={y1} r={pulseR / curScale} fill="none" stroke={theme.accent} strokeWidth={2.2 / curScale} opacity={pulseOp} />
            <circle cx={x1} cy={y1} r={6.5 / curScale} fill={theme.accent} />
            <text x={x1} y={y1 + 22 / curScale} fill="#FFFFFF" fontSize={18 / curScale} fontWeight={900} textAnchor="middle" fontFamily={FONT_UI} style={{ paintOrder: "stroke", stroke: "#050A14", strokeWidth: `${4 / curScale}px` }}>{beat.map_from || "INDIA"}</text>
            <circle cx={x2} cy={y2} r={pulseR / curScale} fill="none" stroke="#38BDF8" strokeWidth={2.2 / curScale} opacity={pulseOp * arcProgress} />
            <circle cx={x2} cy={y2} r={6.5 / curScale} fill="#38BDF8" opacity={Math.max(0.35, arcProgress)} />
            <text x={x2} y={y2 - 14 / curScale} fill="#7DD3FC" fontSize={18 / curScale} fontWeight={900} textAnchor="middle" fontFamily={FONT_UI} style={{ paintOrder: "stroke", stroke: "#050A14", strokeWidth: `${4 / curScale}px` }}>{beat.map_to || "GLOBAL"}</text>
          </g>
        </svg>
      </div>
    </div>
  );
};

/* Style-Distinct Hook Banners (Each Style Gets Its Own Signature Look!) */
const HookBanner: React.FC<{ topLine: string; yellowLine: string; theme: ThemePalette }> = ({
  topLine,
  yellowLine,
  theme,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 13, stiffness: 215, mass: 0.62 } });

  if (theme.hookVariant === "glass_chip") {
    return (
      <div style={{ position: "absolute", top: 185, left: 52, right: 52, display: "flex", flexDirection: "column", alignItems: "center", gap: 14, transform: `translateY(${(1 - pop) * -28}px) scale(${0.92 + 0.08 * pop})`, opacity: Math.min(1, frame / 5) }}>
        <div style={{ padding: "10px 26px", borderRadius: 999, backgroundColor: "rgba(6, 18, 38, 0.86)", border: `1.5px solid ${theme.accent}`, color: "#E0F2FE", fontFamily: FONT_UI, fontSize: 34, fontWeight: 800, letterSpacing: "0.06em", textTransform: "uppercase", boxShadow: `0 12px 34px ${theme.accentSoft}` }}>
          {topLine}
        </div>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 78, color: "#FFFFFF", textAlign: "center", lineHeight: 1.0, letterSpacing: "0.02em", textTransform: "uppercase", textShadow: `0 10px 34px ${theme.accentSoft}, 0 6px 24px rgba(0,0,0,0.95)` }}>
          {yellowLine}
        </div>
      </div>
    );
  }

  if (theme.hookVariant === "noir_dossier") {
    return (
      <div style={{ position: "absolute", top: 185, left: 52, right: 52, display: "flex", flexDirection: "column", alignItems: "center", gap: 10, transform: `translateY(${(1 - pop) * -28}px)`, opacity: Math.min(1, frame / 5) }}>
        <div style={{ padding: "6px 20px", backgroundColor: "#DC2626", color: "#FFFFFF", fontFamily: FONT_UI, fontSize: 22, fontWeight: 900, letterSpacing: "0.14em", textTransform: "uppercase" }}>
          {topLine}
        </div>
        <div style={{ padding: "12px 28px", backgroundColor: "rgba(9, 8, 13, 0.90)", borderLeft: `6px solid ${theme.accent}`, borderRight: `6px solid ${theme.accent}`, fontFamily: FONT_DISPLAY, fontSize: 66, color: theme.accent, textAlign: "center", lineHeight: 1.04, letterSpacing: "0.03em", textTransform: "uppercase", boxShadow: "0 18px 46px rgba(0,0,0,0.88)" }}>
          {yellowLine}
        </div>
      </div>
    );
  }

  if (theme.hookVariant === "magazine_stamp") {
    return (
      <div style={{ position: "absolute", top: 185, left: 52, right: 52, display: "flex", flexDirection: "column", alignItems: "center", gap: 10, transform: `scale(${0.90 + 0.10 * pop}) rotate(-1.2deg)`, opacity: Math.min(1, frame / 5) }}>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 68, color: "#FFFFFF", textAlign: "center", lineHeight: 1.02, letterSpacing: "0.02em", textTransform: "uppercase", textShadow: "0 8px 28px rgba(0,0,0,0.94)" }}>
          {topLine}
        </div>
        <div style={{ padding: "10px 30px", borderRadius: 8, backgroundColor: theme.accent, color: "#111827", fontFamily: FONT_DISPLAY, fontSize: 58, letterSpacing: "0.03em", lineHeight: 1.05, textTransform: "uppercase", boxShadow: "8px 8px 0px #F97316" }}>
          {yellowLine}
        </div>
      </div>
    );
  }

  // editorial_bar & kinetic_burst
  return (
    <div style={{ position: "absolute", top: 190, left: 56, right: 56, display: "flex", flexDirection: "column", alignItems: "center", gap: 12, transform: `translateY(${(1 - pop) * -30}px) scale(${0.90 + 0.10 * pop})`, opacity: Math.min(1, frame / 5) }}>
      <div style={{ fontFamily: FONT_DISPLAY, fontSize: 66, letterSpacing: "0.02em", color: "#FFFFFF", textAlign: "center", lineHeight: 1.04, textTransform: "uppercase", textShadow: "0 8px 30px rgba(0,0,0,0.92)" }}>
        {topLine}
      </div>
      <div style={{ padding: "10px 28px", borderRadius: 14, backgroundColor: theme.accent, color: "#09090B", fontFamily: FONT_DISPLAY, fontSize: 56, letterSpacing: "0.02em", textAlign: "center", lineHeight: 1.06, textTransform: "uppercase", boxShadow: `0 16px 40px ${theme.accentSoft}` }}>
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
    <div style={{ position: "absolute", top: 335, left: 60, right: 60, padding: "42px 38px", borderRadius: 28, backgroundColor: theme.cardBg, border: `1.5px solid ${theme.cardBorder}`, boxShadow: "0 30px 80px rgba(0, 0, 0, 0.78)", transform: `translateY(${(1 - enter) * 32}px) scale(${0.94 + 0.06 * enter})`, opacity: Math.min(1, frame / 5), display: "flex", flexDirection: "column", alignItems: "center", gap: 16 }}>
      <div style={{ padding: "7px 18px", borderRadius: 999, backgroundColor: theme.accentSoft, border: `1px solid ${theme.cardBorder}`, color: theme.accent, fontFamily: FONT_UI, fontSize: 20, fontWeight: 800, letterSpacing: "0.1em", textTransform: "uppercase" }}>
        {beat.eyebrow || "VERIFIED DATA"}
      </div>
      <div style={{ fontFamily: FONT_DISPLAY, fontSize: 126, letterSpacing: "0.01em", color: theme.accent, lineHeight: 1.0, textAlign: "center" }}>
        {beat.stat_value}
      </div>
      <div style={{ fontFamily: FONT_UI, fontSize: 30, fontWeight: 800, color: "#F8FAFC", textAlign: "center", lineHeight: 1.25, textTransform: "uppercase", letterSpacing: "0.03em" }}>
        {beat.stat_label}
      </div>
      {bars.length < 2 && (
        <div style={{ width: "100%", marginTop: 10, display: "flex", flexDirection: "column", alignItems: "center", gap: 14 }}>
          <svg viewBox="0 0 600 96" style={{ width: "100%", height: 96, overflow: "visible" }}>
            <defs>
              <linearGradient id="sparkFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={theme.accent} stopOpacity="0.34" />
                <stop offset="100%" stopColor={theme.accent} stopOpacity="0.0" />
              </linearGradient>
            </defs>
            <path d="M 10 82 Q 110 76 190 62 T 370 38 T 590 12 L 590 92 L 10 92 Z" fill="url(#sparkFill)" opacity={interpolate(frame, [6, 26], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })} />
            <path d="M 10 82 Q 110 76 190 62 T 370 38 T 590 12" fill="none" stroke={theme.accent} strokeWidth={6} strokeLinecap="round" strokeDasharray={680} strokeDashoffset={680 * (1 - interpolate(frame, [3, 28], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }))} />
            <circle cx={590} cy={12} r={9} fill={theme.accent} opacity={interpolate(frame, [24, 30], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })} />
          </svg>
        </div>
      )}
      {bars.length >= 2 && (
        <div style={{ width: "100%", marginTop: 14, display: "flex", flexDirection: "column", gap: 18 }}>
          {bars.map((bar, idx) => {
            const pct = Math.max(10, Math.min(100, Number(bar.pct || 50)));
            const fillW = interpolate(frame, [4, 24], [0, pct], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
            return (
              <div key={idx} style={{ width: "100%" }}>
                <div style={{ display: "flex", justifyContent: "space-between", fontFamily: FONT_UI, fontSize: 24, fontWeight: 800, color: idx === 0 ? theme.accent : "#CBD5E1", marginBottom: 8 }}>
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
    <div style={{ position: "absolute", top: 360, left: 60, right: 60, padding: "36px 36px 40px", borderRadius: 24, backgroundColor: "#F8FAFC", color: "#0F172A", boxShadow: "0 30px 80px rgba(0, 0, 0, 0.75)", transform: `translateY(${(1 - enter) * 30}px) rotate(${(1 - enter) * -1.8}deg)`, opacity: Math.min(1, frame / 5) }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", paddingBottom: 18, marginBottom: 20, borderBottom: "2px solid #E2E8F0" }}>
        <div style={{ display: "inline-flex", alignItems: "center", gap: 10, fontFamily: FONT_UI, fontSize: 21, fontWeight: 900, letterSpacing: "0.06em", color: "#0F172A", textTransform: "uppercase" }}>
          <span style={{ width: 12, height: 12, borderRadius: 99, backgroundColor: "#EF4444" }} />
          {beat.publisher || "VERIFIED REPORT"}
        </div>
        <div style={{ fontFamily: FONT_UI, fontSize: 18, fontWeight: 700, color: "#64748B" }}>DOCUMENTARY PROOF</div>
      </div>
      {beat.card_headline ? (
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 44, color: "#09090B", lineHeight: 1.12, marginBottom: 16, textTransform: "uppercase" }}>
          {beat.card_headline}
        </div>
      ) : null}
      <div style={{ fontFamily: FONT_UI, fontSize: 30, fontWeight: 600, color: "#1E293B", lineHeight: 1.45 }}>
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
      <div style={{ padding: "32px 34px", borderRadius: 26, backgroundColor: "rgba(30, 14, 22, 0.92)", border: "1.5px solid rgba(248, 113, 113, 0.48)", boxShadow: "0 24px 60px rgba(0,0,0,0.65)", transform: `translateX(${(1 - enterL) * -56}px)`, opacity: Math.min(1, frame / 5) }}>
        <div style={{ fontFamily: FONT_UI, fontSize: 21, fontWeight: 800, color: "#FCA5A5", letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: 8 }}>{topTitle}</div>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 52, color: "#FFFFFF", lineHeight: 1.08, textTransform: "uppercase" }}>{topVal}</div>
      </div>
      <div style={{ display: "flex", justifyContent: "center", margin: "-12px 0" }}>
        <div style={{ width: 74, height: 74, borderRadius: 999, backgroundColor: theme.accent, color: "#09090B", display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_DISPLAY, fontSize: 34, boxShadow: `0 10px 30px ${theme.accentSoft}` }}>VS</div>
      </div>
      <div style={{ padding: "32px 34px", borderRadius: 26, backgroundColor: "rgba(10, 26, 22, 0.92)", border: `2px solid ${theme.secondary}`, boxShadow: "0 24px 60px rgba(0,0,0,0.68)", transform: `translateX(${(1 - enterR) * 56}px)`, opacity: Math.min(1, Math.max(0, (frame - 4) / 6)) }}>
        <div style={{ fontFamily: FONT_UI, fontSize: 21, fontWeight: 800, color: theme.accent, letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: 8 }}>{botTitle}</div>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 52, color: "#FFFFFF", lineHeight: 1.08, textTransform: "uppercase" }}>{botVal}</div>
      </div>
    </div>
  );
};

const V2Captions: React.FC<{ segments: V2CaptionSegment[]; theme: ThemePalette }> = ({ segments, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const seg = segments.find((s) => frame >= s.startFrame && frame <= s.endFrame);
  if (!seg || !seg.words?.length) return null;
  const segPop = spring({ frame: Math.max(0, frame - seg.startFrame), fps, config: { damping: 15, stiffness: 250, mass: 0.48 } });

  return (
    <div style={{ position: "absolute", left: 48, right: 48, bottom: 315, display: "flex", justifyContent: "center", pointerEvents: "none" }}>
      <div
        style={{
          display: "inline-flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "center",
          gap: "8px 16px",
          padding: "16px 30px",
          borderRadius: theme.captionVariant === "royal_punch" ? 999 : 20,
          backgroundColor: theme.pillBg,
          border: `1.5px solid ${theme.pillBorder}`,
          boxShadow: "0 18px 48px rgba(0, 0, 0, 0.72)",
          transform: `scale(${0.92 + 0.08 * segPop})`,
        }}
      >
        {seg.words.map((w, idx) => {
          const active = frame >= w.startFrame && frame <= w.endFrame;
          const wPop = active ? spring({ frame: Math.max(0, frame - w.startFrame), fps, config: { damping: 14, stiffness: 290, mass: 0.4 } }) : 0;
          return (
            <span
              key={`${idx}_${w.text}`}
              style={{
                fontFamily: FONT_UI,
                fontSize: 44,
                fontWeight: 900,
                letterSpacing: "0.01em",
                lineHeight: 1.15,
                textTransform: "uppercase",
                color: active ? theme.accent : "#FFFFFF",
                textShadow: active ? `0 0 18px ${theme.accentSoft}` : "0 2px 8px rgba(0,0,0,0.65)",
                transform: active ? `scale(${1 + 0.07 * wPop})` : "scale(1)",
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
      <AbsoluteFill style={{ backgroundColor: "#06080F", justifyContent: "center", alignItems: "center", color: "#fff", fontFamily: FONT_UI }}>
        V2 Hybrid Studio Ready
      </AbsoluteFill>
    );
  }

  const theme = THEMES[spec.style || "finance_pro"] || THEMES.finance_pro;
  const progressPct = Math.min(100, (frame / Math.max(1, spec.total_frames)) * 100);

  return (
    <AbsoluteFill style={{ backgroundColor: theme.bgBase }}>
      {spec.beats.map((beat, idx) => {
        const hasRealVideo = Boolean(beat.video_url);
        const useEditorialFrame = !hasRealVideo && beat.archetype === "real_photo" && Boolean(beat.is_real_photo) && Boolean(beat.is_landscape);
        const blurredBg =
          useEditorialFrame ||
          beat.archetype === "stat_card" ||
          beat.archetype === "proof_card" ||
          beat.archetype === "split_compare" ||
          beat.archetype === "brand_collage" ||
          beat.archetype === "map_zoom" ||
          beat.archetype === "news_collage" ||
          beat.archetype === "spec_grid" ||
          beat.archetype === "timeline_reveal" ||
          beat.archetype === "headline_cutout";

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
                accentSoft={theme.accentSoft}
              />
            )}

            <SurfaceTextureOverlay mode={theme.surfaceMode} />
            <TransitionFXOverlay beatIdx={idx} theme={theme} />

            {idx === 0 && <HookBanner topLine={spec.hook_top} yellowLine={spec.hook_yellow} theme={theme} />}
            {idx === 0 && beat.brand_logos && beat.brand_logos.length > 0 && beat.archetype !== "brand_collage" && beat.archetype !== "news_collage" ? (
              <div style={{ position: "absolute", top: 418, left: 0, right: 0, display: "flex", justifyContent: "center", gap: 14 }}>
                {beat.brand_logos.slice(0, 2).map((lg, bi) => (
                  <div key={bi} style={{ padding: "8px 18px", borderRadius: 16, backgroundColor: "rgba(248,250,252,0.95)", boxShadow: "0 12px 32px rgba(0,0,0,0.55)", display: "flex", alignItems: "center", gap: 8 }}>
                    <Img src={resolveMedia(lg.url)} style={{ height: 30, maxWidth: 96, objectFit: "contain" }} />
                    <span style={{ fontFamily: FONT_UI, fontSize: 18, fontWeight: 800, color: "#0F172A" }}>{lg.name}</span>
                  </div>
                ))}
              </div>
            ) : null}
            {useEditorialFrame && <RealEditorialPhotoFrame beat={beat} theme={theme} isHook={idx === 0} />}

            {beat.archetype === "real_photo" && beat.is_real_photo && !beat.is_landscape && idx > 0 && beat.source_badge ? (
              <div style={{ position: "absolute", top: 130, left: 56, padding: "8px 18px", borderRadius: 999, backgroundColor: "rgba(9, 11, 18, 0.80)", border: `1px solid ${theme.accentSoft}`, color: "#F8FAFC", fontFamily: FONT_UI, fontSize: 19, fontWeight: 800, letterSpacing: "0.08em" }}>
                {beat.source_badge}
              </div>
            ) : null}

            {beat.archetype === "brand_collage" && <BrandCollageOverlay beat={beat} theme={theme} />}
            {beat.archetype === "map_zoom" && <MapZoomOverlay beat={beat} theme={theme} />}
            {beat.archetype === "stat_card" && <StatCardOverlay beat={beat} theme={theme} />}
            {beat.archetype === "proof_card" && <ProofCardOverlay beat={beat} />}
            {beat.archetype === "split_compare" && <SplitCompareOverlay beat={beat} theme={theme} />}
            {beat.archetype === "timeline_reveal" && <TimelineRevealOverlay beat={beat} theme={theme} />}
            {beat.archetype === "headline_cutout" && <HeadlineCutoutOverlay beat={beat} theme={theme} />}
            {beat.archetype === "news_collage" && <NewsCollageOverlay beat={beat} theme={theme} isHook={idx === 0} />}
            {beat.archetype === "spec_grid" && <SpecGridOverlay beat={beat} theme={theme} />}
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
