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
    | "news_collage"
    | "web_evidence"
    | "brand_collage"
    | "map_zoom"
    | "stat_card"
    | "proof_card"
    | "split_compare"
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
  source_credit?: string;
  kinetic_callout?: string;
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
  evidence_screenshot_url?: string;
  article_url?: string;
  article_domain?: string;
  article_date?: string;
  article_author?: string;
  favicon_url?: string;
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
    pillBg: "rgba(8, 12, 20, 0.92)",
    pillBorder: "rgba(250, 204, 21, 0.36)",
    cardBg: "rgba(10, 15, 26, 0.93)",
    cardBorder: "rgba(250, 204, 21, 0.30)",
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
    pillBorder: "rgba(249, 115, 22, 0.38)",
    cardBg: "rgba(18, 16, 15, 0.93)",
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
    pillBg: "rgba(6, 14, 32, 0.90)",
    pillBorder: "rgba(56, 189, 248, 0.44)",
    cardBg: "rgba(8, 18, 38, 0.88)",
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
    pillBg: "rgba(12, 10, 16, 0.93)",
    pillBorder: "rgba(239, 68, 68, 0.40)",
    cardBg: "rgba(14, 11, 18, 0.94)",
    cardBorder: "rgba(245, 158, 11, 0.32)",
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
    pillBorder: "rgba(190, 242, 100, 0.42)",
    cardBg: "rgba(8, 16, 36, 0.93)",
    cardBorder: "rgba(56, 189, 248, 0.36)",
    surfaceMode: "broadcast_clean",
    hookVariant: "kinetic_burst",
    captionVariant: "royal_punch",
  },
};

const resolveMedia = (rel?: string): string => {
  if (!rel) return "";
  if (rel.startsWith("http://") || rel.startsWith("https://") || rel.startsWith("data:")) return rel;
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
          backgroundSize: "52px 52px",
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
          backgroundImage: "repeating-linear-gradient(0deg, rgba(0,0,0,0.55) 0px, rgba(0,0,0,0.55) 2px, transparent 2px, transparent 6px)",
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

/* Persistent Newsroom Story Header (Eliminates top dark void on body beats!) */
const TopStoryMasthead: React.FC<{ kicker: string; beatIdx: number; totalBeats: number; theme: ThemePalette }> = ({
  kicker,
  beatIdx,
  totalBeats,
  theme,
}) => {
  if (beatIdx === 0) return null;
  return (
    <div
      style={{
        position: "absolute",
        top: 86,
        left: 44,
        right: 44,
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        padding: "12px 20px",
        borderRadius: 18,
        backgroundColor: "rgba(8, 12, 22, 0.78)",
        border: `1.5px solid ${theme.cardBorder}`,
        boxShadow: "0 12px 32px rgba(0,0,0,0.48)",
        pointerEvents: "none",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
        <span style={{ width: 11, height: 11, borderRadius: 99, backgroundColor: "#EF4444", boxShadow: "0 0 12px #EF4444" }} />
        <span style={{ fontFamily: FONT_UI, fontSize: 21, fontWeight: 800, color: "#F8FAFC", letterSpacing: "0.06em", textTransform: "uppercase" }}>
          {kicker}
        </span>
      </div>
      <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
        {Array.from({ length: Math.min(11, totalBeats) }).map((_, i) => (
          <span
            key={i}
            style={{
              width: i === beatIdx ? 22 : 8,
              height: 8,
              borderRadius: 99,
              backgroundColor: i === beatIdx ? theme.accent : i < beatIdx ? theme.secondary : "rgba(255,255,255,0.20)",
            }}
          />
        ))}
      </div>
    </div>
  );
};

/* Interactive Lower-Third Source Attribution Ribbon ("Kisne Kya Bola / Kis News Ka Hai") */
const SourceAttributionRibbon: React.FC<{ beat: V2Beat; theme: ThemePalette }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const label =
    beat.source_credit ||
    (beat.article_author && beat.publisher ? `${beat.article_author} • ${beat.publisher}` : "") ||
    (beat.article_domain ? `SOURCE • ${beat.article_domain.toUpperCase()}` : "") ||
    (beat.source_badge && !beat.source_badge.includes("WEB ARCHIVE") ? beat.source_badge : "");
  if (!label) return null;

  const slide = spring({ frame: Math.max(0, frame - 3), fps, config: { damping: 16, stiffness: 210, mass: 0.6 } });
  return (
    <div
      style={{
        position: "absolute",
        left: 48,
        right: 48,
        bottom: 488,
        display: "flex",
        justifyContent: "flex-start",
        transform: `translateX(${(1 - slide) * -48}px)`,
        opacity: Math.min(1, frame / 5),
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          display: "inline-flex",
          alignItems: "center",
          gap: 12,
          padding: "10px 20px",
          borderRadius: 14,
          backgroundColor: "rgba(9, 13, 24, 0.88)",
          borderLeft: `5px solid ${theme.accent}`,
          borderTop: "1px solid rgba(255,255,255,0.14)",
          borderRight: "1px solid rgba(255,255,255,0.14)",
          borderBottom: "1px solid rgba(255,255,255,0.14)",
          boxShadow: "0 14px 36px rgba(0,0,0,0.62)",
        }}
      >
        {beat.favicon_url ? (
          <Img src={resolveMedia(beat.favicon_url)} style={{ width: 24, height: 24, borderRadius: 6 }} />
        ) : (
          <span style={{ width: 10, height: 10, borderRadius: 99, backgroundColor: theme.accent }} />
        )}
        <span style={{ fontFamily: FONT_UI, fontSize: 21, fontWeight: 800, color: "#F8FAFC", letterSpacing: "0.05em", textTransform: "uppercase" }}>
          {label}
        </span>
      </div>
    </div>
  );
};

/* Kinetic Impact Stamp Overlay (Slams Key Numbers/Phrases Onto Real Photos!) */
const KineticCalloutStamp: React.FC<{ text: string; theme: ThemePalette; isHook: boolean }> = ({ text, theme, isHook }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (!text) return null;
  const slam = spring({ frame: Math.max(0, frame - 4), fps, config: { damping: 12, stiffness: 260, mass: 0.55 } });
  return (
    <div
      style={{
        position: "absolute",
        top: isHook ? 426 : 196,
        right: 48,
        transform: `scale(${1.28 - 0.28 * slam}) rotate(${interpolate(slam, [0, 1], [6, 2.2])}deg)`,
        opacity: Math.min(1, Math.max(0, (frame - 2) / 4)),
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          padding: "12px 24px",
          borderRadius: 14,
          backgroundColor: theme.accent,
          color: "#09090B",
          fontFamily: FONT_DISPLAY,
          fontSize: 40,
          letterSpacing: "0.03em",
          textTransform: "uppercase",
          boxShadow: `0 16px 40px rgba(0,0,0,0.75), 0 0 24px ${theme.accentSoft}`,
          border: "3px solid rgba(255,255,255,0.85)",
        }}
      >
        {text}
      </div>
    </div>
  );
};

/* Beat-Cut Visual Effects Layer */
const TransitionFXOverlay: React.FC<{ beatIdx: number; theme: ThemePalette }> = ({ beatIdx, theme }) => {
  const frame = useCurrentFrame();
  if (beatIdx === 0 || frame > 11) return null;
  const fxKind = beatIdx % 4;

  if (fxKind === 0) {
    const op = interpolate(frame, [0, 3, 11], [0, 0.44, 0], { extrapolateRight: "clamp" });
    const shift = interpolate(frame, [0, 11], [-220, 260], { extrapolateRight: "clamp" });
    return (
      <AbsoluteFill style={{ pointerEvents: "none", opacity: op, mixBlendMode: "screen" }}>
        <div style={{ position: "absolute", inset: -140, transform: `translateX(${shift}px) rotate(-14deg)`, background: `radial-gradient(ellipse 45% 75% at 50% 45%, ${theme.accent} 0%, ${theme.secondary} 38%, transparent 72%)` }} />
      </AbsoluteFill>
    );
  }
  if (fxKind === 1) {
    const sweepY = interpolate(frame, [0, 10], [-200, 1920], { extrapolateRight: "clamp" });
    const op = interpolate(frame, [0, 2, 10], [0, 0.56, 0], { extrapolateRight: "clamp" });
    return (
      <AbsoluteFill style={{ pointerEvents: "none", opacity: op }}>
        <div style={{ position: "absolute", left: 0, right: 0, top: sweepY, height: 170, background: `linear-gradient(180deg, transparent 0%, ${theme.accentSoft} 45%, ${theme.accent} 50%, ${theme.accentSoft} 55%, transparent 100%)` }} />
      </AbsoluteFill>
    );
  }
  if (fxKind === 2) {
    // Whip-pan shutter flash
    const wX = interpolate(frame, [0, 8], [1080, -1080], { extrapolateRight: "clamp" });
    const op = interpolate(frame, [0, 2, 8], [0, 0.48, 0], { extrapolateRight: "clamp" });
    return (
      <AbsoluteFill style={{ pointerEvents: "none", opacity: op }}>
        <div style={{ position: "absolute", top: 0, bottom: 0, left: wX, width: 420, transform: "skewX(-16deg)", background: `linear-gradient(90deg, transparent, ${theme.accent}, transparent)` }} />
      </AbsoluteFill>
    );
  }
  const op = interpolate(frame, [0, 6], [0.28, 0], { extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ pointerEvents: "none", opacity: op, background: "linear-gradient(135deg, rgba(56,189,248,0.45) 0%, rgba(255,255,255,0.22) 50%, rgba(249,115,22,0.45) 100%)", mixBlendMode: "screen" }} />
  );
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
    scale = interpolate(frame, [0, dur], [1.03, 1.17], { extrapolateRight: "clamp" });
  } else if (motion === "zoom_out") {
    scale = interpolate(frame, [0, dur], [1.18, 1.04], { extrapolateRight: "clamp" });
  } else if (motion === "pan_left") {
    scale = 1.15;
    tx = interpolate(frame, [0, dur], [34, -34], { extrapolateRight: "clamp" });
  } else if (motion === "pan_right") {
    scale = 1.15;
    tx = interpolate(frame, [0, dur], [-34, 34], { extrapolateRight: "clamp" });
  } else if (motion === "whip_zoom") {
    const punch = interpolate(frame, [0, 7], [1.26, 1.06], { extrapolateRight: "clamp" });
    const drift = interpolate(frame, [7, dur], [1.06, 1.15], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    scale = frame < 7 ? punch : drift;
    ty = frame < 7 ? interpolate(frame, [0, 7], [-18, 0], { extrapolateRight: "clamp" }) : 0;
  }

  const cutGlow = !isFirst ? interpolate(frame, [0, 6], [0.24, 0], { extrapolateRight: "clamp" }) : 0;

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
            filter: blurred ? "blur(26px) brightness(0.24) saturate(1.20)" : "contrast(1.07) saturate(1.09)",
          }}
        />
      ) : null}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(5,7,14,0.78) 0%, rgba(5,7,14,0.10) 24%, rgba(5,7,14,0.16) 62%, rgba(5,7,14,0.94) 100%)",
        }}
      />
      {cutGlow > 0.01 ? (
        <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 30%, ${accentSoft} 0%, transparent 72%)`, opacity: cutGlow * 2.2 }} />
      ) : null}
    </AbsoluteFill>
  );
};

/* V5 HERO ARCHETYPE: Real News Website Browser Screenshot + Interactive Highlight & Zoom Callout! */
const WebEvidenceOverlay: React.FC<{ beat: V2Beat; theme: ThemePalette }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(20, beat.duration_frames);
  const enter = spring({ frame, fps, config: { damping: 15, stiffness: 200, mass: 0.65 } });
  const sweep = interpolate(frame, [9, 30], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const shotZoom = interpolate(frame, [0, dur], [1.0, 1.12], { extrapolateRight: "clamp" });
  const rotY = interpolate(frame, [0, dur], [-2.2, 2.2], { extrapolateRight: "clamp" });

  const hasLiveShot = Boolean(beat.evidence_screenshot_url);
  const domain = beat.article_domain || (beat.publisher ? `${beat.publisher.toLowerCase().replace(/\s+/g, "")}.com` : "news-report.com");
  const quote = beat.quote || beat.card_headline || beat.caption_text;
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
        top: 196,
        left: 38,
        right: 38,
        display: "flex",
        flexDirection: "column",
        gap: 18,
        transform: `perspective(1400px) rotateY(${rotY}deg) translateY(${(1 - enter) * 36}px) scale(${0.94 + 0.06 * enter})`,
        opacity: Math.min(1, frame / 4),
      }}
    >
      {/* Realistic Browser Frame */}
      <div
        style={{
          borderRadius: 24,
          overflow: "hidden",
          backgroundColor: "#FFFFFF",
          border: `2.5px solid ${theme.accent}`,
          boxShadow: "0 36px 96px rgba(0, 0, 0, 0.86)",
        }}
      >
        {/* Browser Chrome Address Bar */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 12,
            padding: "14px 18px",
            backgroundColor: "#0F172A",
            borderBottom: "1px solid rgba(255,255,255,0.12)",
          }}
        >
          <div style={{ display: "flex", gap: 7 }}>
            <span style={{ width: 12, height: 12, borderRadius: 99, backgroundColor: "#EF4444" }} />
            <span style={{ width: 12, height: 12, borderRadius: 99, backgroundColor: "#F59E0B" }} />
            <span style={{ width: 12, height: 12, borderRadius: 99, backgroundColor: "#10B981" }} />
          </div>
          <div
            style={{
              flex: 1,
              display: "flex",
              alignItems: "center",
              gap: 10,
              padding: "7px 14px",
              borderRadius: 999,
              backgroundColor: "rgba(255,255,255,0.08)",
              color: "#E2E8F0",
              fontFamily: FONT_UI,
              fontSize: 19,
              fontWeight: 700,
              overflow: "hidden",
              whiteSpace: "nowrap",
            }}
          >
            {beat.favicon_url ? (
              <Img src={resolveMedia(beat.favicon_url)} style={{ width: 20, height: 20, borderRadius: 4 }} />
            ) : (
              <span style={{ color: "#10B981" }}>🔒</span>
            )}
            <span>{domain}</span>
          </div>
          <span style={{ padding: "4px 11px", borderRadius: 8, backgroundColor: "#DC2626", color: "#fff", fontFamily: FONT_UI, fontSize: 15, fontWeight: 800 }}>
            {hasLiveShot ? "LIVE PAGE" : "REPORT"}
          </span>
        </div>

        {/* Body: Either REAL Live Website Screenshot OR Interactive Rich Article Reader */}
        {hasLiveShot ? (
          <div style={{ position: "relative", width: "100%", height: 640, overflow: "hidden", backgroundColor: "#F8FAFC" }}>
            <Img
              src={resolveMedia(beat.evidence_screenshot_url)}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                objectPosition: "top center",
                transform: `scale(${shotZoom})`,
                transformOrigin: "50% 24%",
              }}
            />
            {/* Translucent Yellow Marker Band sweeping across the top headline zone */}
            <div
              style={{
                position: "absolute",
                top: 138,
                left: 36,
                width: `${sweep * 0.88}%`,
                height: 54,
                backgroundColor: "rgba(253, 224, 71, 0.34)",
                borderLeft: "6px solid #EAB308",
                borderRadius: 8,
                pointerEvents: "none",
              }}
            />
          </div>
        ) : (
          <div style={{ padding: "26px 28px 30px", backgroundColor: "#FAF9F5", color: "#0F172A" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", paddingBottom: 14, marginBottom: 16, borderBottom: "2.5px solid #0F172A" }}>
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 34, letterSpacing: "0.06em", color: "#B91C1C", textTransform: "uppercase" }}>
                {beat.publisher || domain}
              </div>
              <div style={{ fontFamily: FONT_UI, fontSize: 18, fontWeight: 700, color: "#475569" }}>
                {beat.article_author ? `By ${beat.article_author}` : (beat.article_date || "VERIFIED REPORT")}
              </div>
            </div>

            {beat.card_headline ? (
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 48, lineHeight: 1.08, color: "#09090B", textTransform: "uppercase", marginBottom: 18 }}>
                {beat.card_headline}
              </div>
            ) : null}

            {/* Embedded Real Article Photo inside the browser page */}
            {beat.image_url ? (
              <div style={{ width: "100%", height: 290, borderRadius: 14, overflow: "hidden", marginBottom: 18, border: "1px solid #CBD5E1" }}>
                <Img src={resolveMedia(beat.image_url)} style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${shotZoom})` }} />
              </div>
            ) : null}

            <div style={{ fontFamily: FONT_UI, fontSize: 28, fontWeight: 600, color: "#1E293B", lineHeight: 1.44 }}>
              {before}
              {match ? (
                <span style={{ backgroundImage: `linear-gradient(90deg, #FDE047 ${sweep}%, transparent ${sweep}%)`, padding: "2px 8px", borderRadius: 6, fontWeight: 900, color: "#09090B" }}>
                  {match}
                </span>
              ) : null}
              {after}
            </div>
          </div>
        )}
      </div>

      {/* Magnified Highlighted Excerpt Strip below Live Screenshot */}
      {hasLiveShot && quote ? (
        <div
          style={{
            padding: "22px 26px",
            borderRadius: 20,
            backgroundColor: "rgba(10, 15, 26, 0.94)",
            border: `2px solid ${theme.accent}`,
            boxShadow: "0 20px 52px rgba(0,0,0,0.78)",
            fontFamily: FONT_UI,
            fontSize: 27,
            fontWeight: 700,
            color: "#F8FAFC",
            lineHeight: 1.38,
          }}
        >
          “{before}
          {match ? (
            <span style={{ backgroundImage: `linear-gradient(90deg, ${theme.accent} ${sweep}%, transparent ${sweep}%)`, color: "#09090B", padding: "1px 8px", borderRadius: 6, fontWeight: 900 }}>
              {match}
            </span>
          ) : null}
          {after}”
        </div>
      ) : null}
    </div>
  );
};

/* Editorial 3D Photo Cutaway Frame (Larger, fuller vertical footprint!) */
const RealEditorialPhotoFrame: React.FC<{ beat: V2Beat; theme: ThemePalette; isHook: boolean }> = ({
  beat,
  theme,
  isHook,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 15, stiffness: 195, mass: 0.68 } });
  const innerZoom = interpolate(frame, [0, Math.max(15, beat.duration_frames)], [1.0, 1.12], { extrapolateRight: "clamp" });

  return (
    <div
      style={{
        position: "absolute",
        top: isHook ? 470 : 210,
        left: 38,
        right: 38,
        display: "flex",
        flexDirection: "column",
        gap: 16,
        transform: `perspective(1200px) rotateY(${interpolate(frame, [0, Math.max(20, beat.duration_frames)], [-2.4, 2.4], { extrapolateRight: "clamp" })}deg) translateY(${(1 - enter) * 28}px) scale(${0.94 + 0.06 * enter})`,
        opacity: Math.min(1, frame / 5),
      }}
    >
      <div
        style={{
          width: "100%",
          height: isHook ? 760 : 880,
          borderRadius: 26,
          overflow: "hidden",
          border: `2.5px solid ${theme.cardBorder}`,
          boxShadow: "0 34px 90px rgba(0, 0, 0, 0.84)",
          position: "relative",
          backgroundColor: "#0B0F19",
        }}
      >
        <Img src={resolveMedia(beat.image_url)} style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${innerZoom})` }} />
        {beat.source_badge ? (
          <div
            style={{
              position: "absolute",
              top: 18,
              left: 18,
              padding: "8px 16px",
              borderRadius: 999,
              backgroundColor: "rgba(9, 11, 18, 0.86)",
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
            border: `1.5px solid ${theme.cardBorder}`,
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

/* Real Moving Video Clip Frame */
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
        <OffthreadVideo src={src} muted style={{ width: "100%", height: "100%", objectFit: "cover", filter: "contrast(1.06) saturate(1.08)" }} />
        <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(5,7,14,0.70) 0%, rgba(5,7,14,0.06) 24%, rgba(5,7,14,0.12) 68%, rgba(5,7,14,0.90) 100%)" }} />
      </AbsoluteFill>
    );
  }
  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ overflow: "hidden" }}>
        <OffthreadVideo src={src} muted style={{ width: "100%", height: "100%", objectFit: "cover", filter: "blur(24px) brightness(0.28) scale(1.12)" }} />
      </AbsoluteFill>
      <div style={{ position: "absolute", top: isHook ? 470 : 220, left: 38, right: 38, transform: `translateY(${(1 - enter) * 26}px) scale(${0.95 + 0.05 * enter})` }}>
        <div style={{ width: "100%", height: 760, borderRadius: 26, overflow: "hidden", border: `2.5px solid ${theme.accent}`, boxShadow: "0 34px 90px rgba(0,0,0,0.84)", position: "relative" }}>
          <OffthreadVideo src={src} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* 3D Magazine Real-Photo Collage */
const NewsCollageOverlay: React.FC<{ beat: V2Beat; theme: ThemePalette; isHook: boolean }> = ({ beat, theme, isHook }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(20, beat.duration_frames);
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 205, mass: 0.62 } });
  const rotY = interpolate(frame, [0, dur], [3.2, -3.2], { extrapolateRight: "clamp" });
  const innerScale = interpolate(frame, [0, dur], [1.02, 1.14], { extrapolateRight: "clamp" });
  const scanX = interpolate(frame, [6, 32], [-140, 1080], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <div style={{ position: "absolute", top: isHook ? 465 : 210, left: 42, right: 42, transform: `perspective(1300px) rotateY(${rotY}deg) rotateZ(${interpolate(enter, [0, 1], [-3.2, -0.8])}deg) scale(${0.92 + 0.08 * enter})`, opacity: Math.min(1, frame / 4) }}>
      <div style={{ position: "absolute", inset: 10, transform: "translate(14px, 16px) rotate(1.8deg)", borderRadius: 24, backgroundColor: theme.accentSoft, border: `2px solid ${theme.accent}`, opacity: 0.55 }} />
      <div style={{ position: "relative", borderRadius: 24, overflow: "hidden", backgroundColor: "#0B0F1A", border: "3px solid rgba(255,255,255,0.88)", boxShadow: "0 36px 96px rgba(0,0,0,0.86)" }}>
        <div style={{ width: "100%", height: 780, overflow: "hidden", position: "relative" }}>
          <Img src={resolveMedia(beat.image_url)} style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${innerScale})` }} />
          <div style={{ position: "absolute", top: 0, bottom: 0, left: scanX, width: 110, transform: "skewX(-20deg)", background: "linear-gradient(90deg, transparent, rgba(255,255,255,0.28), transparent)", pointerEvents: "none" }} />
          {beat.source_badge ? (
            <div style={{ position: "absolute", top: 18, left: 18, padding: "8px 16px", borderRadius: 999, backgroundColor: "rgba(9,11,18,0.88)", border: `1.5px solid ${theme.accent}`, color: "#FFFFFF", fontFamily: FONT_UI, fontSize: 18, fontWeight: 800, letterSpacing: "0.08em" }}>
              {beat.source_badge}
            </div>
          ) : null}
          {beat.brand_logos && beat.brand_logos.length > 0 ? (
            <div style={{ position: "absolute", bottom: 18, right: 18, padding: "10px 16px", borderRadius: 16, backgroundColor: "rgba(248,250,252,0.95)", display: "flex", alignItems: "center", gap: 12, boxShadow: "0 12px 30px rgba(0,0,0,0.55)" }}>
              {beat.brand_logos.slice(0, 2).map((lg, i) => (
                <Img key={i} src={resolveMedia(lg.url)} style={{ height: 34, maxWidth: 96, objectFit: "contain" }} />
              ))}
            </div>
          ) : null}
        </div>
        {beat.photo_caption ? (
          <div style={{ padding: "18px 24px", backgroundColor: theme.cardBg, borderTop: `2.5px solid ${theme.accent}`, fontFamily: FONT_DISPLAY, fontSize: 36, color: "#FFFFFF", letterSpacing: "0.03em", textTransform: "uppercase", textAlign: "center" }}>
            {beat.photo_caption}
          </div>
        ) : null}
      </div>
    </div>
  );
};

/* 2x2 Apple Bento Spec Grid */
const SpecGridOverlay: React.FC<{ beat: V2Beat; theme: ThemePalette }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const items = (beat.spec_items || []).slice(0, 4);

  return (
    <div style={{ position: "absolute", top: 230, left: 46, right: 46, display: "flex", flexDirection: "column", gap: 22 }}>
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 10 }}>
        <div style={{ padding: "7px 20px", borderRadius: 999, backgroundColor: theme.accentSoft, border: `1.5px solid ${theme.accent}`, color: theme.accent, fontFamily: FONT_UI, fontSize: 20, fontWeight: 800, letterSpacing: "0.1em", textTransform: "uppercase" }}>
          {beat.eyebrow || "KEY BREAKDOWN"}
        </div>
        {beat.card_headline ? (
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: 56, color: "#FFFFFF", textAlign: "center", textTransform: "uppercase", lineHeight: 1.05, textShadow: "0 8px 28px rgba(0,0,0,0.85)" }}>
            {beat.card_headline}
          </div>
        ) : null}
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 18 }}>
        {items.map((it, idx) => {
          const pop = spring({ frame: Math.max(0, frame - idx * 5), fps, config: { damping: 14, stiffness: 210, mass: 0.6 } });
          return (
            <div key={idx} style={{ padding: "32px 24px", borderRadius: 24, backgroundColor: theme.cardBg, border: idx === 0 ? `2.5px solid ${theme.accent}` : `1.5px solid ${theme.cardBorder}`, boxShadow: "0 24px 64px rgba(0,0,0,0.72)", transform: `perspective(1000px) translateY(${(1 - pop) * 34}px) scale(${0.90 + 0.10 * pop})`, opacity: Math.min(1, Math.max(0, (frame - idx * 4) / 5)), display: "flex", flexDirection: "column", gap: 12 }}>
              <div style={{ fontFamily: FONT_UI, fontSize: 21, fontWeight: 800, color: "#94A3B8", letterSpacing: "0.08em", textTransform: "uppercase" }}>{it.label}</div>
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 54, color: idx % 2 === 0 ? theme.accent : "#FFFFFF", lineHeight: 1.05 }}>{it.value}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

/* Chronological Timeline Cascade */
const TimelineRevealOverlay: React.FC<{ beat: V2Beat; theme: ThemePalette }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const items = (beat.timeline_items || []).slice(0, 3);
  const lineH = interpolate(frame, [4, 28], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <div style={{ position: "absolute", top: 225, left: 48, right: 48, padding: "38px 34px", borderRadius: 28, backgroundColor: theme.cardBg, border: `1.5px solid ${theme.cardBorder}`, boxShadow: "0 32px 88px rgba(0, 0, 0, 0.78)", display: "flex", flexDirection: "column", gap: 24 }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <div style={{ padding: "6px 16px", borderRadius: 999, backgroundColor: theme.accentSoft, color: theme.accent, fontFamily: FONT_UI, fontSize: 20, fontWeight: 800, letterSpacing: "0.10em", textTransform: "uppercase" }}>
          {beat.eyebrow || "TIMELINE BREAKDOWN"}
        </div>
        <div style={{ fontFamily: FONT_UI, fontSize: 18, fontWeight: 700, color: "#94A3B8" }}>CHRONOLOGY</div>
      </div>
      {beat.card_headline ? (
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 52, color: "#FFFFFF", lineHeight: 1.06, textTransform: "uppercase" }}>{beat.card_headline}</div>
      ) : null}
      <div style={{ position: "relative", display: "flex", flexDirection: "column", gap: 24, paddingLeft: 34 }}>
        <div style={{ position: "absolute", left: 10, top: 16, width: 4, height: `${lineH}%`, maxHeight: "calc(100% - 32px)", borderRadius: 99, background: `linear-gradient(180deg, ${theme.accent}, ${theme.secondary})` }} />
        {items.map((it, idx) => {
          const pop = spring({ frame: Math.max(0, frame - idx * 8), fps, config: { damping: 15, stiffness: 200, mass: 0.65 } });
          return (
            <div key={idx} style={{ position: "relative", padding: "24px 24px", borderRadius: 20, backgroundColor: "rgba(255,255,255,0.05)", border: idx === items.length - 1 ? `2px solid ${theme.accent}` : "1px solid rgba(255,255,255,0.12)", transform: `translateX(${(1 - pop) * 44}px)`, opacity: Math.min(1, Math.max(0, (frame - idx * 7) / 6)) }}>
              <div style={{ position: "absolute", left: -32, top: "50%", marginTop: -9, width: 18, height: 18, borderRadius: 99, backgroundColor: idx === items.length - 1 ? theme.accent : theme.secondary, boxShadow: `0 0 18px ${theme.accentSoft}` }} />
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 38, color: theme.accent, letterSpacing: "0.04em", lineHeight: 1.0, marginBottom: 6 }}>{it.year}</div>
              <div style={{ fontFamily: FONT_UI, fontSize: 28, fontWeight: 700, color: "#F8FAFC", lineHeight: 1.25 }}>{it.label}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

/* Press Newspaper Headline Cutout with Highlighter Sweep */
const HeadlineCutoutOverlay: React.FC<{ beat: V2Beat; theme: ThemePalette }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 210, mass: 0.62 } });
  const sweep = interpolate(frame, [9, 28], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  const hlText = beat.card_headline || beat.quote || "BREAKING INVESTIGATION";
  const phrase = beat.highlight_phrase || "";
  let before = hlText, match = "", after = "";
  if (phrase) {
    const idx = hlText.toLowerCase().indexOf(phrase.toLowerCase());
    if (idx !== -1) {
      before = hlText.slice(0, idx);
      match = hlText.slice(idx, idx + phrase.length);
      after = hlText.slice(idx + phrase.length);
    }
  }

  return (
    <div style={{ position: "absolute", top: 235, left: 44, right: 44, transform: `translateY(${(1 - enter) * 42}px) rotate(${interpolate(enter, [0, 1], [-4.2, -1.0])}deg) scale(${0.92 + 0.08 * enter})`, opacity: Math.min(1, frame / 4) }}>
      <div style={{ padding: "36px 36px 40px", borderRadius: 16, backgroundColor: "#F5F1E6", color: "#111827", borderTop: `12px solid ${theme.secondary}`, boxShadow: "0 34px 90px rgba(0,0,0,0.84)" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", paddingBottom: 14, marginBottom: 20, borderBottom: "3px double #1F2937" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            {beat.favicon_url ? <Img src={resolveMedia(beat.favicon_url)} style={{ width: 26, height: 26, borderRadius: 4 }} /> : null}
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 32, letterSpacing: "0.08em", color: "#B91C1C" }}>
              {(beat.publisher || "SPECIAL REPORT").toUpperCase()}
            </div>
          </div>
          <div style={{ padding: "5px 12px", backgroundColor: "#111827", color: "#FEF08A", fontFamily: FONT_UI, fontSize: 17, fontWeight: 800, letterSpacing: "0.08em" }}>
            {beat.article_date || "VERIFIED DISPATCH"}
          </div>
        </div>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 60, lineHeight: 1.08, textTransform: "uppercase", color: "#09090B" }}>
          {before}
          {match ? (
            <span style={{ backgroundImage: `linear-gradient(90deg, #FDE047 ${sweep}%, transparent ${sweep}%)`, padding: "0 10px" }}>{match}</span>
          ) : null}
          {after}
        </div>
        {beat.image_url ? (
          <div style={{ marginTop: 22, width: "100%", height: 320, borderRadius: 12, overflow: "hidden", border: "1.5px solid #CBD5E1" }}>
            <Img src={resolveMedia(beat.image_url)} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          </div>
        ) : null}
        {beat.quote && beat.quote !== hlText ? (
          <div style={{ marginTop: 18, paddingTop: 16, borderTop: "1px solid #CBD5E1", fontFamily: FONT_UI, fontSize: 25, fontWeight: 600, color: "#334155", lineHeight: 1.4 }}>{beat.quote}</div>
        ) : null}
      </div>
    </div>
  );
};

/* Dual-Brand VS Showcase (Always >= 2 brands!) */
const BrandCollageOverlay: React.FC<{ beat: V2Beat; theme: ThemePalette }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 15, stiffness: 195, mass: 0.65 } });
  const logos = beat.brand_logos || [];
  const names = beat.brand_names || ["BRAND A", "BRAND B"];
  const items = logos.length >= 2 ? logos : names.map((n) => ({ name: n, url: "" }));

  return (
    <div style={{ position: "absolute", top: 290, left: 48, right: 48, display: "flex", flexDirection: "column", alignItems: "center", gap: 28, transform: `translateY(${(1 - enter) * 32}px) scale(${0.93 + 0.07 * enter})`, opacity: Math.min(1, frame / 5) }}>
      {beat.card_headline ? (
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 56, color: "#FFFFFF", textAlign: "center", textTransform: "uppercase", textShadow: "0 8px 28px rgba(0,0,0,0.85)" }}>{beat.card_headline}</div>
      ) : null}
      <div style={{ display: "flex", justifyContent: "center", alignItems: "center", gap: 24, width: "100%" }}>
        {items.slice(0, 2).map((item, idx) => {
          const cardPop = spring({ frame: Math.max(0, frame - idx * 6), fps, config: { damping: 15, stiffness: 200, mass: 0.6 } });
          return (
            <div key={idx} style={{ flex: 1, height: 340, borderRadius: 28, backgroundColor: "rgba(248, 250, 252, 0.96)", border: `3px solid ${idx === 0 ? theme.accent : theme.secondary}`, boxShadow: "0 28px 70px rgba(0,0,0,0.72)", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 20, padding: 28, transform: `scale(${0.90 + 0.10 * cardPop})` }}>
              {item.url ? <Img src={resolveMedia(item.url)} style={{ maxWidth: 260, maxHeight: 140, objectFit: "contain" }} /> : <div style={{ fontFamily: FONT_DISPLAY, fontSize: 60, color: "#0F172A" }}>{item.name.toUpperCase()}</div>}
              <div style={{ fontFamily: FONT_UI, fontSize: 22, fontWeight: 800, color: "#475569", letterSpacing: "0.08em", textTransform: "uppercase" }}>{item.name}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

/* Vector World Map */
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
  LADAKH: [77.6, 34.15], BENGALURU: [77.59, 12.97], TAIWAN: [121.0, 23.7], CHINA: [104.2, 35.8],
  JAPAN: [138.2, 36.2], KOREA: [127.8, 36.5], SINGAPORE: [103.8, 1.35], DUBAI: [55.27, 25.2],
  UAE: [54.3, 24.4], SAUDI: [45.0, 24.0], ISRAEL: [34.8, 31.5], RUSSIA: [95.0, 60.0],
  EUROPE: [12.0, 49.0], GERMANY: [10.4, 51.1], FRANCE: [2.2, 46.2], UK: [-1.5, 52.5],
  USA: [-98.5, 39.5], AMERICA: [-98.5, 39.5], AUSTRALIA: [133.7, -25.2], GLOBAL: [25.0, 24.0],
};
const pickLatLon = (label: string, fallback: [number, number]): [number, number] => {
  const up = String(label || "").toUpperCase();
  for (const k of Object.keys(GEO_HUBS)) { if (up.includes(k)) return GEO_HUBS[k]; }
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
  const midX = (x1 + x2) / 2, midY = (y1 + y2) / 2;
  const span = Math.max(Math.abs(x2 - x1), Math.abs(y2 - y1) * 1.4, 120);
  const targetScale = Math.max(1.25, Math.min(2.6, 560 / span));
  const curScale = interpolate(frame, [0, dur], [Math.max(1.08, targetScale * 0.84), targetScale], { extrapolateRight: "clamp" });
  const camTx = 450 - midX * curScale, camTy = 250 - midY * curScale;
  const cx = (x1 + x2) / 2, cy = Math.min(y1, y2) - Math.min(95, span * 0.34);
  const approxLen = Math.hypot(x2 - x1, y2 - y1) * 1.35 + 60;
  const pulseR = 7 + 12 * ((frame % 24) / 24), pulseOp = 0.85 * (1 - (frame % 24) / 24);
  const indiaActive = /INDIA|MUMBAI|DELHI|GUJARAT|LADAKH|BENGALURU/i.test(`${beat.map_from || ""} ${beat.map_to || ""}`);

  return (
    <div style={{ position: "absolute", top: 225, left: 42, right: 42, display: "flex", flexDirection: "column", alignItems: "center", gap: 18, transform: `scale(${0.97 + 0.03 * enter})` }}>
      <div style={{ fontFamily: FONT_DISPLAY, fontSize: 50, color: "#FFFFFF", textAlign: "center", textTransform: "uppercase", textShadow: "0 6px 24px rgba(0,0,0,0.8)" }}>
        {beat.card_headline || `${beat.map_from || "INDIA"} TO ${beat.map_to || "GLOBAL"}`}
      </div>
      <div style={{ width: "100%", height: 720, borderRadius: 28, overflow: "hidden", background: "radial-gradient(circle at 50% 45%, #0D1B30 0%, #050A14 100%)", border: "2px solid rgba(56, 189, 248, 0.38)", boxShadow: "0 30px 84px rgba(0,0,0,0.78)" }}>
        <svg viewBox="0 0 900 480" preserveAspectRatio="xMidYMid slice" style={{ width: "100%", height: "100%" }}>
          <g transform={`translate(${camTx}, ${camTy}) scale(${curScale})`}>
            {[80, 160, 240, 320, 400].map((gy) => (<line key={gy} x1={0} y1={gy} x2={900} y2={gy} stroke="rgba(148,163,184,0.10)" strokeWidth={0.7} />))}
            {[150, 300, 450, 600, 750].map((gx) => (<line key={gx} x1={gx} y1={0} x2={gx} y2={480} stroke="rgba(148,163,184,0.10)" strokeWidth={0.7} />))}
            {(Array.isArray(WORLD_COUNTRY_PATHS) ? WORLD_COUNTRY_PATHS : []).map((c, idx) => (
              <path key={c?.id || idx} d={c?.d || ""} fill="#152742" stroke="#2A4A73" strokeWidth={0.8 / curScale} strokeLinejoin="round" />
            ))}
            {INDIA_OFFICIAL_PATH ? (
              <path d={INDIA_OFFICIAL_PATH} fill={indiaActive ? "rgba(250, 204, 21, 0.34)" : "#1A3254"} stroke={indiaActive ? theme.accent : "#38BDF8"} strokeWidth={(indiaActive ? 1.9 : 1.1) / curScale} strokeLinejoin="round" />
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

/* Style-Distinct Hook Banners */
const HookBanner: React.FC<{ topLine: string; yellowLine: string; theme: ThemePalette }> = ({ topLine, yellowLine, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 13, stiffness: 215, mass: 0.62 } });

  if (theme.hookVariant === "glass_chip") {
    return (
      <div style={{ position: "absolute", top: 175, left: 48, right: 48, display: "flex", flexDirection: "column", alignItems: "center", gap: 14, transform: `translateY(${(1 - pop) * -28}px) scale(${0.92 + 0.08 * pop})`, opacity: Math.min(1, frame / 5) }}>
        <div style={{ padding: "10px 26px", borderRadius: 999, backgroundColor: "rgba(6, 18, 38, 0.88)", border: `1.5px solid ${theme.accent}`, color: "#E0F2FE", fontFamily: FONT_UI, fontSize: 32, fontWeight: 800, letterSpacing: "0.06em", textTransform: "uppercase", boxShadow: `0 12px 34px ${theme.accentSoft}` }}>{topLine}</div>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 78, color: "#FFFFFF", textAlign: "center", lineHeight: 1.0, letterSpacing: "0.02em", textTransform: "uppercase", textShadow: `0 10px 34px ${theme.accentSoft}, 0 6px 24px rgba(0,0,0,0.95)` }}>{yellowLine}</div>
      </div>
    );
  }
  if (theme.hookVariant === "noir_dossier") {
    return (
      <div style={{ position: "absolute", top: 175, left: 48, right: 48, display: "flex", flexDirection: "column", alignItems: "center", gap: 10, transform: `translateY(${(1 - pop) * -28}px)`, opacity: Math.min(1, frame / 5) }}>
        <div style={{ padding: "6px 20px", backgroundColor: "#DC2626", color: "#FFFFFF", fontFamily: FONT_UI, fontSize: 22, fontWeight: 900, letterSpacing: "0.14em", textTransform: "uppercase" }}>{topLine}</div>
        <div style={{ padding: "12px 28px", backgroundColor: "rgba(9, 8, 13, 0.92)", borderLeft: `6px solid ${theme.accent}`, borderRight: `6px solid ${theme.accent}`, fontFamily: FONT_DISPLAY, fontSize: 66, color: theme.accent, textAlign: "center", lineHeight: 1.04, textTransform: "uppercase", boxShadow: "0 18px 46px rgba(0,0,0,0.88)" }}>{yellowLine}</div>
      </div>
    );
  }
  if (theme.hookVariant === "magazine_stamp") {
    return (
      <div style={{ position: "absolute", top: 175, left: 48, right: 48, display: "flex", flexDirection: "column", alignItems: "center", gap: 10, transform: `scale(${0.90 + 0.10 * pop}) rotate(-1.2deg)`, opacity: Math.min(1, frame / 5) }}>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 68, color: "#FFFFFF", textAlign: "center", lineHeight: 1.02, textTransform: "uppercase", textShadow: "0 8px 28px rgba(0,0,0,0.94)" }}>{topLine}</div>
        <div style={{ padding: "10px 30px", borderRadius: 8, backgroundColor: theme.accent, color: "#111827", fontFamily: FONT_DISPLAY, fontSize: 58, lineHeight: 1.05, textTransform: "uppercase", boxShadow: "8px 8px 0px #F97316" }}>{yellowLine}</div>
      </div>
    );
  }
  return (
    <div style={{ position: "absolute", top: 180, left: 52, right: 52, display: "flex", flexDirection: "column", alignItems: "center", gap: 12, transform: `translateY(${(1 - pop) * -30}px) scale(${0.90 + 0.10 * pop})`, opacity: Math.min(1, frame / 5) }}>
      <div style={{ fontFamily: FONT_DISPLAY, fontSize: 66, color: "#FFFFFF", textAlign: "center", lineHeight: 1.04, textTransform: "uppercase", textShadow: "0 8px 30px rgba(0,0,0,0.92)" }}>{topLine}</div>
      <div style={{ padding: "10px 28px", borderRadius: 14, backgroundColor: theme.accent, color: "#09090B", fontFamily: FONT_DISPLAY, fontSize: 56, textAlign: "center", lineHeight: 1.06, textTransform: "uppercase", boxShadow: `0 16px 40px ${theme.accentSoft}` }}>{yellowLine}</div>
    </div>
  );
};

/* Upgraded Stat Card (Zero fake upward stock graph on crisis/prices! Animated counter + impact gauge!) */
const StatCardOverlay: React.FC<{ beat: V2Beat; theme: ThemePalette }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 15, stiffness: 195, mass: 0.68 } });
  const bars = Array.isArray(beat.compare_bars) ? beat.compare_bars.slice(0, 2) : [];
  const gaugeFill = interpolate(frame, [4, 28], [0, 88], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <div style={{ position: "absolute", top: 245, left: 48, right: 48, padding: "44px 38px", borderRadius: 30, backgroundColor: theme.cardBg, border: `2px solid ${theme.cardBorder}`, boxShadow: "0 34px 90px rgba(0, 0, 0, 0.82)", transform: `perspective(1200px) translateY(${(1 - enter) * 34}px) scale(${0.93 + 0.07 * enter})`, opacity: Math.min(1, frame / 5), display: "flex", flexDirection: "column", alignItems: "center", gap: 20 }}>
      <div style={{ padding: "8px 20px", borderRadius: 999, backgroundColor: theme.accentSoft, border: `1.5px solid ${theme.accent}`, color: theme.accent, fontFamily: FONT_UI, fontSize: 21, fontWeight: 800, letterSpacing: "0.1em", textTransform: "uppercase" }}>
        {beat.eyebrow || "VERIFIED DATA"}
      </div>
      <div style={{ fontFamily: FONT_DISPLAY, fontSize: 138, color: theme.accent, lineHeight: 0.98, textAlign: "center", textShadow: `0 12px 36px ${theme.accentSoft}` }}>
        {beat.stat_value}
      </div>
      <div style={{ fontFamily: FONT_UI, fontSize: 32, fontWeight: 800, color: "#F8FAFC", textAlign: "center", lineHeight: 1.25, textTransform: "uppercase", letterSpacing: "0.03em" }}>
        {beat.stat_label}
      </div>

      {bars.length >= 2 ? (
        <div style={{ width: "100%", marginTop: 14, display: "flex", flexDirection: "column", gap: 20 }}>
          {bars.map((bar, idx) => {
            const pct = Math.max(10, Math.min(100, Number(bar.pct || 50)));
            const fillW = interpolate(frame, [4, 24], [0, pct], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
            return (
              <div key={idx} style={{ width: "100%" }}>
                <div style={{ display: "flex", justifyContent: "space-between", fontFamily: FONT_UI, fontSize: 25, fontWeight: 800, color: idx === 0 ? theme.accent : "#CBD5E1", marginBottom: 8 }}>
                  <span>{bar.label}</span>
                  <span>{bar.value || `${pct}%`}</span>
                </div>
                <div style={{ width: "100%", height: 22, borderRadius: 999, backgroundColor: "rgba(255,255,255,0.09)", overflow: "hidden" }}>
                  <div style={{ width: `${fillW}%`, height: "100%", borderRadius: 999, background: idx === 0 ? `linear-gradient(90deg, ${theme.accent}, ${theme.secondary})` : "linear-gradient(90deg, #64748B, #94A3B8)" }} />
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div style={{ width: "100%", marginTop: 10, display: "flex", flexDirection: "column", gap: 14 }}>
          <div style={{ width: "100%", height: 18, borderRadius: 999, backgroundColor: "rgba(255,255,255,0.10)", overflow: "hidden" }}>
            <div style={{ width: `${gaugeFill}%`, height: "100%", borderRadius: 999, background: `linear-gradient(90deg, ${theme.secondary}, ${theme.accent})` }} />
          </div>
          {beat.image_url ? (
            <div style={{ width: "100%", height: 280, borderRadius: 20, overflow: "hidden", border: "1.5px solid rgba(255,255,255,0.16)", marginTop: 6 }}>
              <Img src={resolveMedia(beat.image_url)} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
};

const SplitCompareOverlay: React.FC<{ beat: V2Beat; theme: ThemePalette }> = ({ beat, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enterL = spring({ frame, fps, config: { damping: 16, stiffness: 190, mass: 0.7 } });
  const enterR = spring({ frame: Math.max(0, frame - 6), fps, config: { damping: 16, stiffness: 190, mass: 0.7 } });
  let topTitle = beat.split_left_title || "OLD SYSTEM", topVal = beat.split_left_val || "";
  let botTitle = beat.split_right_title || "NEW REALITY", botVal = beat.split_right_val || "";
  const topLooksWinner = /\b(winner|modern|new|dominant|leader|zero\s*cost)\b/i.test(`${topTitle} ${topVal}`);
  const botLooksCostly = /\b(old|legacy|slow|outdated|traditional|costly)\b/i.test(`${botTitle} ${botVal}`);
  if (topLooksWinner && botLooksCostly) { [topTitle, botTitle] = [botTitle, topTitle]; [topVal, botVal] = [botVal, topVal]; }

  return (
    <div style={{ position: "absolute", top: 265, left: 52, right: 52, display: "flex", flexDirection: "column", gap: 24 }}>
      <div style={{ padding: "36px 34px", borderRadius: 26, backgroundColor: "rgba(30, 14, 22, 0.93)", border: "2px solid rgba(248, 113, 113, 0.52)", boxShadow: "0 24px 60px rgba(0,0,0,0.68)", transform: `translateX(${(1 - enterL) * -56}px)`, opacity: Math.min(1, frame / 5) }}>
        <div style={{ fontFamily: FONT_UI, fontSize: 22, fontWeight: 800, color: "#FCA5A5", letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: 10 }}>{topTitle}</div>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 56, color: "#FFFFFF", lineHeight: 1.08, textTransform: "uppercase" }}>{topVal}</div>
      </div>
      <div style={{ display: "flex", justifyContent: "center", margin: "-14px 0" }}>
        <div style={{ width: 78, height: 78, borderRadius: 999, backgroundColor: theme.accent, color: "#09090B", display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_DISPLAY, fontSize: 36, boxShadow: `0 10px 30px ${theme.accentSoft}` }}>VS</div>
      </div>
      <div style={{ padding: "36px 34px", borderRadius: 26, backgroundColor: "rgba(10, 26, 22, 0.93)", border: `2.5px solid ${theme.secondary}`, boxShadow: "0 24px 60px rgba(0,0,0,0.68)", transform: `translateX(${(1 - enterR) * 56}px)`, opacity: Math.min(1, Math.max(0, (frame - 4) / 6)) }}>
        <div style={{ fontFamily: FONT_UI, fontSize: 22, fontWeight: 800, color: theme.accent, letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: 10 }}>{botTitle}</div>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 56, color: "#FFFFFF", lineHeight: 1.08, textTransform: "uppercase" }}>{botVal}</div>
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
    <div style={{ position: "absolute", left: 44, right: 44, bottom: 300, display: "flex", justifyContent: "center", pointerEvents: "none" }}>
      <div style={{ display: "inline-flex", flexWrap: "wrap", justifyContent: "center", alignItems: "center", gap: "8px 16px", padding: "16px 30px", borderRadius: theme.captionVariant === "royal_punch" ? 999 : 20, backgroundColor: theme.pillBg, border: `1.5px solid ${theme.pillBorder}`, boxShadow: "0 18px 48px rgba(0, 0, 0, 0.74)", transform: `scale(${0.92 + 0.08 * segPop})` }}>
        {seg.words.map((w, idx) => {
          const active = frame >= w.startFrame && frame <= w.endFrame;
          const wPop = active ? spring({ frame: Math.max(0, frame - w.startFrame), fps, config: { damping: 14, stiffness: 290, mass: 0.4 } }) : 0;
          return (
            <span key={`${idx}_${w.text}`} style={{ fontFamily: FONT_UI, fontSize: 44, fontWeight: 900, letterSpacing: "0.01em", lineHeight: 1.15, textTransform: "uppercase", color: active ? theme.accent : "#FFFFFF", textShadow: active ? `0 0 18px ${theme.accentSoft}` : "0 2px 8px rgba(0,0,0,0.65)", transform: active ? `scale(${1 + 0.07 * wPop})` : "scale(1)", display: "inline-block", whiteSpace: "nowrap" }}>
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
        V5 Interactive Documentary Studio Ready
      </AbsoluteFill>
    );
  }

  const theme = THEMES[spec.style || "finance_pro"] || THEMES.finance_pro;
  const progressPct = Math.min(100, (frame / Math.max(1, spec.total_frames)) * 100);
  const mastKicker = (spec.hook_top || spec.title || "LIVE REPORT").slice(0, 28);

  return (
    <AbsoluteFill style={{ backgroundColor: theme.bgBase }}>
      {spec.beats.map((beat, idx) => {
        const hasRealVideo = Boolean(beat.video_url);
        // Alternate full-bleed cinematic photos vs 3D editorial cutaway so it NEVER feels like the same box every beat!
        const useEditorialFrame =
          !hasRealVideo &&
          beat.archetype === "real_photo" &&
          Boolean(beat.is_real_photo) &&
          Boolean(beat.is_landscape) &&
          (idx === 0 || idx % 2 === 1);
        const isEvidenceCard = beat.archetype === "web_evidence" || beat.archetype === "proof_card";
        const blurredBg =
          useEditorialFrame ||
          isEvidenceCard ||
          beat.archetype === "stat_card" ||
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
            <TopStoryMasthead kicker={mastKicker} beatIdx={idx} totalBeats={spec.beats.length} theme={theme} />

            {idx === 0 && <HookBanner topLine={spec.hook_top} yellowLine={spec.hook_yellow} theme={theme} />}
            {useEditorialFrame && <RealEditorialPhotoFrame beat={beat} theme={theme} isHook={idx === 0} />}

            {isEvidenceCard && <WebEvidenceOverlay beat={beat} theme={theme} />}
            {beat.archetype === "brand_collage" && <BrandCollageOverlay beat={beat} theme={theme} />}
            {beat.archetype === "map_zoom" && <MapZoomOverlay beat={beat} theme={theme} />}
            {beat.archetype === "stat_card" && <StatCardOverlay beat={beat} theme={theme} />}
            {beat.archetype === "split_compare" && <SplitCompareOverlay beat={beat} theme={theme} />}
            {beat.archetype === "timeline_reveal" && <TimelineRevealOverlay beat={beat} theme={theme} />}
            {beat.archetype === "headline_cutout" && <HeadlineCutoutOverlay beat={beat} theme={theme} />}
            {beat.archetype === "news_collage" && <NewsCollageOverlay beat={beat} theme={theme} isHook={idx === 0} />}
            {beat.archetype === "spec_grid" && <SpecGridOverlay beat={beat} theme={theme} />}

            {/* Kinetic Impact Callout Stamp on photo/cinematic beats */}
            {beat.kinetic_callout && (beat.archetype === "real_photo" || beat.archetype === "cinematic_scene" || beat.archetype === "news_collage") ? (
              <KineticCalloutStamp text={beat.kinetic_callout} theme={theme} isHook={idx === 0} />
            ) : null}

            {/* Interactive Lower-Third Source Attribution Ribbon */}
            <SourceAttributionRibbon beat={beat} theme={theme} />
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
