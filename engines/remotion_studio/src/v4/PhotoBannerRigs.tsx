import React from "react";
import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { StyleDNA } from "./styles";

const FONT_HEAD = "'Arial Black', 'Impact', 'Segoe UI', sans-serif";
const FONT_UI = "'Segoe UI', 'Inter', system-ui, sans-serif";
const FONT_MONO = "'Consolas', 'Courier New', monospace";

export interface PhotoBannerData {
  layout:
    | "magazine_cover_depth"
    | "editorial_split_banner"
    | "classified_dossier"
    | "newsroom_breaking"
    | "polaroid_stack_3d"
    | "dual_contrast_panel"
    | "cinema_letterbox"
    | "spotlight_card"
    | "ticker_headline"
    | "kinetic_quote";
  bg_image: string;
  fg_cutout?: string;
  behind_word?: string;
  eyebrow?: string;
  headline: string;
  subtext?: string;
  highlight_phrase?: string;
  source_tag?: string;
  auto_palette?: {
    accent?: string;
    secondary?: string;
    banner_bg?: string;
    highlight_bg?: string;
    highlight_text?: string;
    text?: string;
  };
}

// 100% Stacking-Context-Proof Animated Highlighter Sweep (NEVER disappears behind background!)
const HighlightText: React.FC<{
  text: string;
  phrase?: string;
  bg: string;
  fg: string;
  baseColor: string;
  sweepPct: number;
}> = ({ text, phrase, bg, fg, baseColor, sweepPct }) => {
  const hl = (phrase || "").trim();
  if (!hl || !text.toLowerCase().includes(hl.toLowerCase())) {
    return <span>{text}</span>;
  }
  const idx = text.toLowerCase().indexOf(hl.toLowerCase());
  const before = text.slice(0, idx);
  const match = text.slice(idx, idx + hl.length);
  const after = text.slice(idx + hl.length);
  const pct = Math.max(0, Math.min(100, sweepPct));

  return (
    <>
      <span>{before}</span>
      <span
        style={{
          display: "inline",
          padding: "2px 10px",
          borderRadius: 6,
          color: pct > 35 ? fg : baseColor,
          backgroundImage: `linear-gradient(90deg, ${bg} 0%, ${bg} 100%)`,
          backgroundSize: `${pct}% 100%`,
          backgroundRepeat: "no-repeat",
          boxDecorationBreak: "clone",
          WebkitBoxDecorationBreak: "clone",
        }}
      >
        {match}
      </span>
      <span>{after}</span>
    </>
  );
};

export const PhotoBannerRig: React.FC<{
  data: PhotoBannerData;
  dna: StyleDNA;
  durationFrames: number;
}> = ({ data, dna, durationFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const pal = {
    accent: data.auto_palette?.accent || dna.accent,
    secondary: data.auto_palette?.secondary || dna.secondary,
    bannerBg: data.auto_palette?.banner_bg || dna.surface,
    hlBg: data.auto_palette?.highlight_bg || dna.highlightBg,
    hlText: data.auto_palette?.highlight_text || dna.highlightText,
    text: data.auto_palette?.text || dna.text,
  };

  const bgScale = interpolate(frame, [0, durationFrames], [1.04, 1.14], { extrapolateRight: "clamp" });
  const fgScale = interpolate(frame, [0, durationFrames], [1.02, 1.18], { extrapolateRight: "clamp" });
  const enter = spring({ frame: Math.max(0, frame - 3), fps, config: { damping: 14, stiffness: 115 } });
  const sweep = interpolate(frame, [10, 30], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const lay = data.layout;

  // LAYOUT 1: Magazine Cover 2.5D Depth Cutout (Giant Text Behind Subject + Auto-Contrast Banner)
  if (lay === "magazine_cover_depth" && data.fg_cutout) {
    return (
      <AbsoluteFill style={{ backgroundColor: dna.bg, overflow: "hidden" }}>
        <AbsoluteFill style={{ transform: `scale(${bgScale})` }}>
          <Img src={staticFile(data.bg_image)} style={{ width: "100%", height: "100%", objectFit: "cover", filter: "blur(6px) brightness(0.42) contrast(1.16)" }} />
        </AbsoluteFill>
        <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 42%, ${pal.accent}48 0%, transparent 58%)` }} />
        <div style={{ position: "absolute", top: 340, left: 20, right: 20, textAlign: "center", transform: `translateY(${interpolate(enter, [0, 1], [140, 0])}px)`, opacity: interpolate(enter, [0, 1], [0, 0.96]) }}>
          <div style={{ fontFamily: FONT_HEAD, fontSize: (data.behind_word || "").length > 8 ? 140 : 186, lineHeight: 0.92, letterSpacing: -3, color: pal.accent, textTransform: "uppercase", textShadow: "0 18px 60px rgba(0,0,0,0.85)" }}>
            {data.behind_word || "LIVE"}
          </div>
        </div>
        <AbsoluteFill style={{ transform: `scale(${fgScale}) translateY(${interpolate(frame, [0, durationFrames], [20, -12])}px)` }}>
          <Img src={staticFile(data.fg_cutout)} style={{ width: "100%", height: "100%", objectFit: "cover", filter: "contrast(1.06) saturate(1.08) drop-shadow(0 24px 48px rgba(0,0,0,0.88))" }} />
        </AbsoluteFill>
        <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(6,8,14,0.52) 0%, transparent 24%, transparent 52%, rgba(6,8,14,0.92) 82%, rgba(6,8,14,0.98) 100%)" }} />
        <div style={{ position: "absolute", left: 52, right: 52, bottom: 320, background: pal.bannerBg, borderLeft: `8px solid ${pal.accent}`, borderRadius: 18, padding: "24px 28px", boxShadow: "0 20px 52px rgba(0,0,0,0.8)" }}>
          <div style={{ fontFamily: FONT_MONO, fontSize: 18, fontWeight: 700, color: pal.accent, letterSpacing: 2, marginBottom: 10 }}>{data.source_tag || data.eyebrow}</div>
          <div style={{ fontFamily: FONT_HEAD, fontSize: 42, lineHeight: 1.15, color: pal.text, textTransform: "uppercase" }}>
            <HighlightText text={data.headline} phrase={data.highlight_phrase} bg={pal.hlBg} fg={pal.hlText} baseColor={pal.text} sweepPct={sweep} />
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  // LAYOUT 2: Classified Dossier (3D-Tilted Glass File + Photo + Stamp)
  if (lay === "classified_dossier") {
    const rotY = interpolate(frame, [0, durationFrames], [-6, 5], { extrapolateRight: "clamp" });
    return (
      <AbsoluteFill style={{ backgroundColor: dna.bg, overflow: "hidden" }}>
        <AbsoluteFill style={{ transform: `scale(${bgScale})` }}>
          <Img src={staticFile(data.bg_image)} style={{ width: "100%", height: "100%", objectFit: "cover", filter: "blur(18px) brightness(0.28) saturate(0.7)" }} />
        </AbsoluteFill>
        <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center", perspective: "1400px", paddingBottom: 140 }}>
          <div style={{ width: 930, background: pal.bannerBg, border: `2px solid ${pal.accent}88`, borderRadius: 26, overflow: "hidden", transform: `rotateX(5deg) rotateY(${rotY}deg) scale(${interpolate(enter, [0, 1], [0.9, 1])})`, boxShadow: "0 36px 90px rgba(0,0,0,0.85)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "18px 28px", background: `${pal.accent}22`, borderBottom: `2px solid ${pal.accent}66` }}>
              <span style={{ fontFamily: FONT_MONO, fontSize: 20, fontWeight: 700, color: pal.accent, letterSpacing: 2.2 }}>FILE // {data.source_tag || "DOSSIER"}</span>
              <span style={{ padding: "4px 12px", borderRadius: 6, background: pal.hlBg, color: pal.hlText, fontFamily: FONT_MONO, fontSize: 16, fontWeight: 800 }}>VERIFIED</span>
            </div>
            <div style={{ height: 610, overflow: "hidden", position: "relative" }}>
              <Img src={staticFile(data.bg_image)} style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${bgScale})` }} />
              <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, transparent 60%, rgba(8,11,18,0.85) 100%)" }} />
            </div>
            <div style={{ padding: "28px 32px 34px" }}>
              <div style={{ fontFamily: FONT_HEAD, fontSize: 40, lineHeight: 1.16, color: pal.text, textTransform: "uppercase" }}>
                <HighlightText text={data.headline} phrase={data.highlight_phrase} bg={pal.hlBg} fg={pal.hlText} baseColor={pal.text} sweepPct={sweep} />
              </div>
              {data.subtext ? <div style={{ fontFamily: FONT_UI, fontSize: 24, color: dna.muted, marginTop: 12, fontWeight: 600 }}>{data.subtext}</div> : null}
            </div>
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  // LAYOUT 3: Polaroid Stack 3D (Floating Tilted Photo Frame Over Dynamic Backdrop)
  if (lay === "polaroid_stack_3d") {
    const tilt = interpolate(frame, [0, durationFrames], [-4.5, 3.2], { extrapolateRight: "clamp" });
    return (
      <AbsoluteFill style={{ backgroundColor: dna.bg, overflow: "hidden" }}>
        <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 36%, ${pal.accent}35 0%, ${dna.bg} 74%)` }} />
        <div style={{ position: "absolute", top: 220, left: 86, right: 86, transform: `rotate(${tilt}deg) scale(${interpolate(enter, [0, 1], [0.88, 1])})`, background: "#F8FAFC", borderRadius: 16, padding: "24px 24px 72px", boxShadow: "0 36px 80px rgba(0,0,0,0.82)" }}>
          <div style={{ height: 760, borderRadius: 8, overflow: "hidden", background: "#0F172A" }}>
            <Img src={staticFile(data.bg_image)} style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${bgScale})` }} />
          </div>
          <div style={{ marginTop: 22, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <span style={{ fontFamily: FONT_MONO, fontSize: 20, fontWeight: 800, color: "#0F172A", letterSpacing: 1.5 }}>{data.source_tag || "ARCHIVAL FRAME"}</span>
            <span style={{ padding: "4px 12px", borderRadius: 6, background: pal.hlBg, color: pal.hlText, fontFamily: FONT_MONO, fontSize: 16, fontWeight: 800 }}>{data.eyebrow || "CASE"}</span>
          </div>
        </div>
        <div style={{ position: "absolute", left: 52, right: 52, bottom: 320, background: pal.bannerBg, border: `2px solid ${pal.accent}`, borderRadius: 18, padding: "22px 26px", boxShadow: "0 18px 48px rgba(0,0,0,0.8)" }}>
          <div style={{ fontFamily: FONT_HEAD, fontSize: 38, lineHeight: 1.16, color: pal.text, textTransform: "uppercase" }}>
            <HighlightText text={data.headline} phrase={data.highlight_phrase} bg={pal.hlBg} fg={pal.hlText} baseColor={pal.text} sweepPct={sweep} />
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  // LAYOUT 4: Newsroom Breaking Banner (Full-Bleed Photo + High-Contrast Broadcast Lower-Third Plate)
  if (lay === "newsroom_breaking" || lay === "ticker_headline") {
    return (
      <AbsoluteFill style={{ backgroundColor: dna.bg, overflow: "hidden" }}>
        <AbsoluteFill style={{ transform: `scale(${bgScale})` }}>
          <Img src={staticFile(data.bg_image)} style={{ width: "100%", height: "100%", objectFit: "cover", filter: "contrast(1.08) brightness(0.86)" }} />
        </AbsoluteFill>
        <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(6,8,14,0.58) 0%, transparent 25%, transparent 50%, rgba(6,8,14,0.94) 84%, rgba(6,8,14,0.99) 100%)" }} />
        <div style={{ position: "absolute", left: 48, right: 48, bottom: 318, transform: `translateX(${interpolate(enter, [0, 1], [-80, 0])}px)` }}>
          <div style={{ display: "inline-block", padding: "8px 18px", background: pal.hlBg, color: pal.hlText, fontFamily: FONT_HEAD, fontSize: 20, letterSpacing: 2, borderRadius: "10px 10px 0 0" }}>
            {data.eyebrow || "BREAKING REPORT"}
          </div>
          <div style={{ background: pal.bannerBg, borderTop: `4px solid ${pal.accent}`, borderRadius: "0 16px 16px 16px", padding: "24px 28px", boxShadow: "0 22px 60px rgba(0,0,0,0.85)" }}>
            <div style={{ fontFamily: FONT_HEAD, fontSize: 42, lineHeight: 1.14, color: pal.text, textTransform: "uppercase" }}>
              <HighlightText text={data.headline} phrase={data.highlight_phrase} bg={pal.hlBg} fg={pal.hlText} baseColor={pal.text} sweepPct={sweep} />
            </div>
            {data.source_tag ? <div style={{ fontFamily: FONT_MONO, fontSize: 17, color: pal.secondary, marginTop: 12, letterSpacing: 1.8 }}>SOURCE: {data.source_tag}</div> : null}
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  // LAYOUT 5: Cinema Letterbox / Spotlight / Editorial Split (Adaptive Color-Matched Split Frame)
  return (
    <AbsoluteFill style={{ backgroundColor: dna.bg, overflow: "hidden" }}>
      <AbsoluteFill style={{ transform: `scale(${bgScale})` }}>
        <Img src={staticFile(data.bg_image)} style={{ width: "100%", height: "100%", objectFit: "cover", filter: "blur(20px) brightness(0.30)" }} />
      </AbsoluteFill>
      {/* Top Crisp Framed Photo Stage */}
      <div style={{ position: "absolute", top: 186, left: 52, right: 52, height: 840, borderRadius: 24, overflow: "hidden", border: `2.5px solid ${pal.accent}88`, boxShadow: "0 28px 72px rgba(0,0,0,0.82)", transform: `scale(${interpolate(enter, [0, 1], [0.94, 1])})` }}>
        <Img src={staticFile(data.bg_image)} style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${bgScale})` }} />
        <div style={{ position: "absolute", top: 20, left: 20, padding: "8px 16px", borderRadius: 10, background: pal.bannerBg, border: `1.5px solid ${pal.accent}`, fontFamily: FONT_MONO, fontSize: 17, fontWeight: 700, color: pal.accent, letterSpacing: 1.8 }}>
          {data.source_tag || "VERIFIED VISUAL"}
        </div>
      </div>
      {/* Bottom Color-Matched Editorial Banner */}
      <div style={{ position: "absolute", top: 1054, left: 52, right: 52, background: pal.bannerBg, borderLeft: `8px solid ${pal.accent}`, borderRadius: 20, padding: "26px 30px", boxShadow: "0 20px 56px rgba(0,0,0,0.78)" }}>
        <div style={{ fontFamily: FONT_MONO, fontSize: 18, fontWeight: 700, color: pal.accent, letterSpacing: 2, marginBottom: 10 }}>{data.eyebrow || "EDITORIAL FOCUS"}</div>
        <div style={{ fontFamily: FONT_HEAD, fontSize: 40, lineHeight: 1.16, color: pal.text, textTransform: "uppercase" }}>
          <HighlightText text={data.headline} phrase={data.highlight_phrase} bg={pal.hlBg} fg={pal.hlText} baseColor={pal.text} sweepPct={sweep} />
        </div>
        {data.subtext ? <div style={{ fontFamily: FONT_UI, fontSize: 23, color: dna.muted, marginTop: 10, fontWeight: 600 }}>{data.subtext}</div> : null}
      </div>
    </AbsoluteFill>
  );
};