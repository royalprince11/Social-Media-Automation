import React from "react";
import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import type { SceneThemeTokens } from "./UniversalDataScenes";
import { ScenarioInlineIcon, ScenarioLottieAsset, type MotionPreset } from "./ScenarioMotionAddon";

const SERIF = "'Georgia', 'Times New Roman', serif";
const SANS = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
const MONO = "'Consolas', 'Courier New', monospace";
const CLAMP = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };

function resolveMedia(url?: string): string {
  const s = String(url || "").trim();
  if (!s) return "";
  if (s.startsWith("http://") || s.startsWith("https://") || s.startsWith("data:")) return s;
  return staticFile(s.replace(/^\/+/, ""));
}

const SERIOUS_SCENARIOS = new Set([
  "crime_scam", "war_defense", "rescue_disaster", "breaking_alert",
  "court_law", "stock_crash", "history_archive", "geopolitics", "cyber_security",
]);

function shouldUseLottieForScene(t: SceneThemeTokens, preset?: MotionPreset): boolean {
  if (!preset?.lottie_file) return false;
  // v13 RULE: Never drop playful Noto emojis onto serious news/finance/crime/history/noir/newspaper themes!
  const ms = String((t as any).masterStyle || "").toLowerCase();
  if (
    t.isLight ||
    t.arch === "noir_dossier" ||
    t.arch === "vox_editorial" ||
    t.arch === "newsroom_split" ||
    ms === "newspaper_cream" ||
    ms === "newspaper_noir" ||
    ms === "briefing_finance"
  ) {
    return false;
  }
  if (SERIOUS_SCENARIOS.has(String(preset.scenario || ""))) return false;
  return true;
}

function getMediaChrome(t: SceneThemeTokens) {
  const arch = String(t.arch || "fullbleed_kinetic");
  const isLight = Boolean(t.isLight) || arch === "vox_editorial" || arch === "newsroom_split";
  const isBento = arch === "apple_bento";
  const isNews = arch === "newsroom_split";
  const isNoir = arch === "noir_dossier";
  const isKinetic = arch === "fullbleed_kinetic";
  const isCreator = arch === "modern_creator";
  const accent = isLight ? (isNews ? "#059669" : "#B91C1C") : isNoir ? "#DC2626" : t.accent || "#10B981";
  const secondary = isLight ? (isNews ? "#B45309" : "#D97706") : isNoir ? "#F59E0B" : t.secondary || "#FACC15";

  return {
    arch, isLight, isBento, isNews, isNoir, isKinetic, isCreator, accent, secondary,
    surface: isLight ? "rgba(252, 249, 242, 0.98)" : isNoir ? "#141416" : "#09090B",
    ink: isLight ? "#141416" : isNoir ? "#F1ECE1" : "#F8FAFC",
    muted: isLight ? "#524E45" : isNoir ? "#A1A1AA" : "#A1A1AA",
    border: isLight ? "#141416" : isNoir ? "rgba(245,158,11,0.45)" : isBento ? "rgba(255,255,255,0.16)" : isCreator ? accent : "rgba(255,255,255,0.16)",
    borderW: isLight || isCreator ? 3 : isNoir ? 2 : 1.5,
    radius: isLight || isNoir ? 4 : isBento ? 26 : isCreator ? 16 : isNews ? 6 : 12,
    shadow: isLight ? "10px 10px 0px rgba(20,20,22,0.20)" : isNoir ? "0 28px 72px rgba(0,0,0,0.80)" : isCreator ? `10px 10px 0px ${accent}` : "0 28px 72px rgba(0,0,0,0.68)",
    headFont: isLight || isNoir ? SERIF : SANS,
    pillBg: isLight ? "#141416" : isNoir ? "#DC2626" : accent,
    pillInk: isLight ? "#FCF9F2" : isNoir ? "#FEF2F2" : "#050608",
  };
}

function renderAccentHeadline(text: string, accent: string, isLight: boolean, sweep = 100, isNoir = false): React.ReactNode {
  const parts = String(text || "").split(/(₹\s?\d[\d,.]*[KMBCLkmbcl]*|\$\s?\d[\d,.]*[KMBkmb]*|\d+(?:,\d+)*(?:\.\d+)?%|\b\d+(?:,\d+)*(?:\.\d+)?\b)/g);
  return parts.map((part, i) => {
    if (!part) return null;
    if (i % 2 !== 1) return <React.Fragment key={i}>{part}</React.Fragment>;
    return (
      <span
        key={i}
        style={
          isLight
            ? { backgroundImage: `linear-gradient(120deg, rgba(253,224,71,0.85) ${sweep}%, transparent ${sweep}%)`, padding: "0 6px" }
            : isNoir
              ? { backgroundImage: `linear-gradient(120deg, rgba(220,38,38,0.72) ${sweep}%, rgba(245,158,11,0.45) ${sweep}%)`, padding: "0 6px", color: "#FEF2F2" }
              : { color: accent }
        }
      >
        {part}
      </span>
    );
  });
}

function extractHighlightChip(statValue: string, headline: string, caption: string): string {
  if (statValue && statValue.trim()) return statValue.trim().toUpperCase().slice(0, 18);
  const m = `${headline} ${caption}`.match(/(₹\s?\d[\d,.]*\s*(?:Cr|Crore|Lakh|L|K)?|\$\s?\d[\d,.]*\s*(?:B|Billion|M|Million|K)?|\d+(?:,\d+)*(?:\.\d+)?\s*(?:%|bps|hours|hrs|days|years|ft|km|x))/i);
  return m ? m[0].trim().toUpperCase() : "";
}

const CornerBrackets: React.FC<{ color: string; progress: number }> = ({ color, progress }) => {
  const op = Math.min(1, progress * 1.4);
  const off = (1 - progress) * 18;
  const s: React.CSSProperties = { position: "absolute", width: 28, height: 28, borderColor: color, borderStyle: "solid", pointerEvents: "none", opacity: op };
  return (
    <>
      <div style={{ ...s, top: 14 + off, left: 14 + off, borderWidth: "4px 0 0 4px" }} />
      <div style={{ ...s, top: 14 + off, right: 14 + off, borderWidth: "4px 4px 0 0" }} />
      <div style={{ ...s, bottom: 14 + off, left: 14 + off, borderWidth: "0 0 4px 4px" }} />
      <div style={{ ...s, bottom: 14 + off, right: 14 + off, borderWidth: "0 4px 4px 0" }} />
    </>
  );
};

/* ============================================================================
 * 1. UniversalHeroCardScene — Modern Dark Opening & Closing Hero Card
 * ============================================================================ */
export const UniversalHeroCardScene: React.FC<{
  headline: string;
  eyebrow?: string;
  subHeadline?: string;
  statValue?: string;
  statLabel?: string;
  imageUrl?: string;
  sourceCredit?: string;
  theme: SceneThemeTokens;
  motionPreset?: MotionPreset;
  durationFrames?: number;
}> = ({ headline, eyebrow = "BREAKING", subHeadline = "", statValue = "", statLabel = "", imageUrl = "", sourceCredit = "", theme, motionPreset, durationFrames = 120 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(40, Number(durationFrames) || 120);
  const c = getMediaChrome(theme);
  const src = resolveMedia(imageUrl);

  const enter = spring({ frame, fps, config: { damping: 15, stiffness: 175 } });
  const textSlide = spring({ frame: Math.max(0, frame - 6), fps, config: { damping: 15, stiffness: 190 } });
  const zoom = interpolate(frame, [0, dur], [1.04, 1.14], CLAMP);
  const panX = interpolate(frame, [0, dur], [-8, 8], CLAMP);
  const statPop = spring({ frame: Math.max(0, frame - 14), fps, config: { damping: 11, stiffness: 250 } });
  const showSub = Boolean(subHeadline && subHeadline.trim().toLowerCase() !== headline.trim().toLowerCase());
  const chip = extractHighlightChip(statValue, headline, subHeadline);

  if (c.isKinetic && src) {
    return (
      <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#040812" }}>
        <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 20%", transform: `scale(${zoom}) translateX(${panX}px)`, filter: "contrast(1.1) brightness(0.72)" }} />
        <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(4,8,18,0.55) 0%, rgba(4,8,18,0.18) 38%, rgba(4,8,18,0.92) 78%, rgba(4,8,18,0.98) 100%)" }} />
        <div style={{ position: "absolute", left: 48, right: 48, bottom: 455, transform: `translateY(${(1 - enter) * 32}px)`, opacity: Math.min(1, enter * 1.6) }}>
          <div style={{ display: "inline-flex", alignItems: "center", gap: 10, backgroundColor: c.accent, color: "#04100C", fontFamily: SANS, fontSize: 17, fontWeight: 900, letterSpacing: "0.14em", padding: "7px 16px", borderRadius: 4, marginBottom: 16, textTransform: "uppercase" }}>
            {motionPreset && <ScenarioInlineIcon icon={motionPreset.icon} engine={motionPreset.engine} color="#04100C" size={18} />}
            {eyebrow}
          </div>
          <div style={{ fontFamily: SANS, fontSize: 64, fontWeight: 900, lineHeight: 1.02, color: "#FFFFFF", letterSpacing: "-0.025em", textTransform: "uppercase" }}>
            {renderAccentHeadline(headline, c.accent, false)}
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  return (
    <AbsoluteFill style={{ padding: "174px 40px 432px 40px", display: "flex", flexDirection: "column" }}>
      <div style={{ flex: 1, backgroundColor: c.surface, border: `${c.borderW}px solid ${c.border}`, borderTop: `8px solid ${c.accent}`, borderRadius: c.radius, boxShadow: c.shadow, overflow: "hidden", display: "flex", flexDirection: "column", transform: `translateY(${(1 - enter) * 28}px) scale(${0.96 + enter * 0.04})`, opacity: Math.min(1, enter * 1.6), position: "relative" }}>
        {!c.isLight && <div style={{ position: "absolute", top: -120, right: -120, width: 380, height: 380, borderRadius: 999, background: c.accent, opacity: 0.16, filter: "blur(90px)", pointerEvents: "none" }} />}

        <div style={{ position: "relative", flex: showSub ? 1.15 : 1.35, minHeight: 500, overflow: "hidden", backgroundColor: "#060A12" }}>
          {src && (
            <>
              <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 18%", transform: `scale(${zoom}) translateX(${panX}px)`, filter: c.isNoir ? "grayscale(100%) contrast(1.32) brightness(0.90)" : "contrast(1.06) saturate(1.06)" }} />
              {c.isNoir && <div style={{ position: "absolute", inset: 0, pointerEvents: "none", backgroundImage: "radial-gradient(circle, rgba(8,8,10,0.62) 1.15px, transparent 1.3px)", backgroundSize: "6px 6px", opacity: 0.56 }} />}
            </>
          )}
          <div style={{ position: "absolute", inset: 0, background: `linear-gradient(180deg, rgba(6,10,18,0.28) 0%, transparent 45%, ${c.isLight ? "rgba(250,246,236,0.92)" : "rgba(10,18,30,0.96)"} 100%)` }} />
          <CornerBrackets color={c.accent} progress={enter} />

          <div style={{ position: "absolute", top: 24, left: 24, display: "inline-flex", alignItems: "center", gap: 9, backgroundColor: c.pillBg, color: c.pillInk, fontFamily: SANS, fontSize: 16, fontWeight: 900, letterSpacing: "0.12em", padding: "7px 16px", borderRadius: c.isBento ? 999 : 4, textTransform: "uppercase" }}>
            {motionPreset && <ScenarioInlineIcon icon={motionPreset.icon} engine={motionPreset.engine} color={c.pillInk} size={18} />}
            {eyebrow}
          </div>

          {shouldUseLottieForScene(theme, motionPreset) && !chip && (
            <div style={{ position: "absolute", top: 20, right: 20, width: 108, height: 108, borderRadius: 24, backgroundColor: "rgba(6, 12, 22, 0.72)", border: `2px solid ${c.accent}`, display: "flex", alignItems: "center", justifyContent: "center", transform: `scale(${statPop})`, boxShadow: "0 14px 32px rgba(0,0,0,0.45)" }}>
              <ScenarioLottieAsset lottieFile={motionPreset!.lottie_file} size={86} />
            </div>
          )}

          {chip && (
            <div style={{ position: "absolute", top: 24, right: 24, backgroundColor: "rgba(6, 12, 20, 0.92)", border: `2px solid ${c.accent}`, borderRadius: c.isBento ? 18 : 6, padding: "10px 18px", textAlign: "right", transform: `scale(${statPop})`, boxShadow: "0 14px 32px rgba(0,0,0,0.45)" }}>
              <div style={{ fontFamily: SANS, fontSize: 36, fontWeight: 900, lineHeight: 1, color: c.accent }}>{chip}</div>
              {statLabel && <div style={{ fontFamily: MONO, fontSize: 12, fontWeight: 800, color: "#E2E8F0", letterSpacing: "0.08em", marginTop: 4, textTransform: "uppercase" }}>{statLabel}</div>}
            </div>
          )}
        </div>

        <div style={{ padding: "24px 34px 26px 34px", display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 14 }}>
          <div>
            <div style={{ fontFamily: c.headFont, fontSize: headline.length > 44 ? 36 : headline.length > 30 ? 44 : 54, fontWeight: 900, lineHeight: 1.10, letterSpacing: "-0.02em", color: c.ink, transform: `translateY(${(1 - textSlide) * 40}px)`, opacity: Math.min(1, textSlide * 1.6), overflowWrap: "break-word" }}>
              {renderAccentHeadline(headline, c.accent, c.isLight, 100, c.isNoir)}
            </div>
          </div>
          {showSub && <div style={{ fontFamily: SANS, fontSize: 22, fontWeight: 500, lineHeight: 1.35, color: c.muted }}>{subHeadline}</div>}
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", borderTop: c.isNoir ? "3px double #F59E0B" : `1px solid ${c.border}`, paddingTop: 12, marginTop: 4 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <span style={{ width: 28, height: 4, borderRadius: 99, backgroundColor: c.accent }} />
              <span style={{ fontFamily: MONO, fontSize: 14, fontWeight: 800, color: c.accent, letterSpacing: "0.1em", textTransform: "uppercase" }}>
                {motionPreset?.label || "KEY BRIEF"}
              </span>
            </div>
            {sourceCredit && <span style={{ fontFamily: MONO, fontSize: 13.5, fontWeight: 700, color: c.muted, textTransform: "uppercase" }}>REF: {sourceCredit.slice(0, 26)}</span>}
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ============================================================================
 * 2. UniversalFeaturePhotoScene — Kinetic Photo Beat with Mid-Beat Callout Chip
 * ============================================================================ */
export const UniversalFeaturePhotoScene: React.FC<{
  headline: string;
  eyebrow?: string;
  caption?: string;
  statValue?: string;
  imageUrl?: string;
  sourceCredit?: string;
  isLandscape?: boolean;
  theme: SceneThemeTokens;
  motionPreset?: MotionPreset;
  durationFrames?: number;
  variant?: "feature" | "collage";
}> = ({ headline, eyebrow = "REPORT", caption = "", statValue = "", imageUrl = "", sourceCredit = "", theme, motionPreset, durationFrames = 120, variant = "feature" }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(40, Number(durationFrames) || 120);
  const c = getMediaChrome(theme);
  const src = resolveMedia(imageUrl);

  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 180 } });
  const headSlide = spring({ frame: Math.max(0, frame - 5), fps, config: { damping: 14, stiffness: 190 } });
  const hlSweep = interpolate(frame, [8, 28], [0, 100], CLAMP);
  const chipPop = spring({ frame: Math.max(0, frame - 20), fps, config: { damping: 10, stiffness: 260 } });
  const capSlide = spring({ frame: Math.max(0, frame - Math.min(34, Math.round(dur * 0.32))), fps, config: { damping: 15, stiffness: 175 } });

  const zoom = interpolate(frame, [0, dur], [1.05, 1.15], CLAMP);
  const panX = interpolate(frame, [0, dur], [variant === "collage" ? 10 : -10, variant === "collage" ? -10 : 10], CLAMP);
  const scanProg = interpolate(frame, [0, 38], [0, 1], CLAMP);
  const showCap = Boolean(caption && caption.trim().toLowerCase() !== headline.trim().toLowerCase());
  const chip = extractHighlightChip(statValue, headline, caption);

  return (
    <AbsoluteFill style={{ padding: "174px 40px 432px 40px", display: "flex", flexDirection: "column" }}>
      <div style={{ flex: 1, backgroundColor: c.surface, border: `${c.borderW}px solid ${c.border}`, borderTop: `8px solid ${c.accent}`, borderRadius: c.radius, boxShadow: c.shadow, padding: "24px 26px 20px 26px", display: "flex", flexDirection: "column", gap: 16, transform: `translateY(${(1 - enter) * 24}px)`, opacity: Math.min(1, enter * 1.6), position: "relative", overflow: "hidden" }}>
        {/* Header with inline animated scenario icon */}
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 9, backgroundColor: c.pillBg, color: c.pillInk, fontFamily: SANS, fontSize: 15, fontWeight: 900, letterSpacing: "0.12em", padding: "6px 14px", borderRadius: c.isBento ? 999 : 4, textTransform: "uppercase" }}>
              {motionPreset && <ScenarioInlineIcon icon={motionPreset.icon} engine={motionPreset.engine} color={c.pillInk} size={17} />}
              {eyebrow}
            </span>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 8, fontFamily: MONO, fontSize: 13.5, fontWeight: 800, color: c.muted, letterSpacing: "0.08em" }}>
              {motionPreset?.label || "DISPATCH"}
            </span>
          </div>
          {headline && (
            <div>
              <div style={{ fontFamily: c.headFont, fontSize: headline.length > 44 ? 32 : headline.length > 28 ? 38 : 46, fontWeight: 900, lineHeight: 1.12, letterSpacing: "-0.02em", color: c.ink, transform: `translateY(${(1 - headSlide) * 34}px)`, overflowWrap: "break-word" }}>
                {renderAccentHeadline(headline, c.accent, c.isLight, hlSweep, c.isNoir)}
              </div>
            </div>
          )}
        </div>

        {/* Photo Stage with Viewfinder Brackets + Mid-Beat Floating Callout Chip */}
        <div style={{ flex: 1, position: "relative", minHeight: 460 }}>
          {variant === "collage" && (
            <div style={{ position: "absolute", inset: "10px -8px -10px 8px", borderRadius: c.isBento ? 20 : 6, backgroundColor: c.accent, opacity: 0.25, transform: "rotate(1.6deg)" }} />
          )}
          <div style={{ position: "relative", width: "100%", height: "100%", borderRadius: c.isBento ? 20 : 4, border: `2.5px solid ${c.border}`, overflow: "hidden", backgroundColor: "#060A12" }}>
            {src && (
              <>
                <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 22%", transform: `scale(${zoom}) translateX(${panX}px)`, filter: c.isNoir ? "grayscale(100%) contrast(1.32) brightness(0.90)" : c.isLight ? "contrast(1.08) saturate(0.92)" : "contrast(1.06) saturate(1.06)" }} />
                {c.isNoir && <div style={{ position: "absolute", inset: 0, pointerEvents: "none", backgroundImage: "radial-gradient(circle, rgba(8,8,10,0.62) 1.15px, transparent 1.3px)", backgroundSize: "6px 6px", opacity: 0.56 }} />}
              </>
            )}
            <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, transparent 62%, rgba(6,10,18,0.62) 100%)", pointerEvents: "none" }} />
            <CornerBrackets color={c.isLight ? "#FAF6EC" : c.accent} progress={scanProg} />

            {/* High-impact Lottie accent ONLY on upbeat modern explainer themes */}
            {shouldUseLottieForScene(theme, motionPreset) && !chip && (
              <div style={{ position: "absolute", top: 18, right: 18, width: 98, height: 98, borderRadius: 22, backgroundColor: "rgba(6, 12, 22, 0.72)", border: `2px solid ${c.accent}`, display: "flex", alignItems: "center", justifyContent: "center", transform: `scale(${chipPop})` }}>
                <ScenarioLottieAsset lottieFile={motionPreset!.lottie_file} size={78} />
              </div>
            )}

            {/* Mid-beat floating stat callout chip */}
            {chip && (
              <div style={{ position: "absolute", bottom: 22, right: 22, display: "inline-flex", alignItems: "center", gap: 10, backgroundColor: c.isLight ? "#0F172A" : "rgba(6,12,22,0.92)", color: "#FFFFFF", border: `3px solid ${c.isLight ? "#FDE047" : c.accent}`, borderRadius: c.isLight ? 4 : 14, padding: "10px 18px", fontFamily: SANS, fontSize: 28, fontWeight: 900, transform: `scale(${chipPop}) rotate(${c.isLight ? -2 : 0}deg)`, boxShadow: "0 12px 28px rgba(0,0,0,0.45)" }}>
                {motionPreset && <ScenarioInlineIcon icon={motionPreset.icon} engine={motionPreset.engine} color={c.isLight ? "#FDE047" : c.accent} size={24} delay={20} />}
                {chip}
              </div>
            )}

            {/* Animated lower-third photo tag */}
            {showCap && (
              <div style={{ position: "absolute", bottom: 22, left: 22, maxWidth: chip ? "62%" : "86%", backgroundColor: c.isLight ? "rgba(250,246,236,0.95)" : "rgba(8,14,26,0.88)", color: c.ink, borderLeft: `6px solid ${c.accent}`, padding: "10px 16px", fontFamily: SANS, fontSize: 19, fontWeight: 800, lineHeight: 1.22, transform: `translateX(${(1 - capSlide) * -28}px)`, opacity: Math.min(1, capSlide * 1.6) }}>
                {caption.slice(0, 72)}
              </div>
            )}
          </div>
        </div>

        {/* Footer Rule */}
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", borderTop: `1.5px solid ${c.border}`, paddingTop: 10 }}>
          <div style={{ fontFamily: MONO, fontSize: 13.5, fontWeight: 800, color: c.muted, letterSpacing: "0.06em" }}>
            {sourceCredit ? `VISUAL RECORD · ${sourceCredit.toUpperCase()}` : "VERIFIED VISUAL"}
          </div>
          <div style={{ width: 64, height: 4, backgroundColor: c.accent, borderRadius: 99 }} />
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ============================================================================
 * 3. UniversalQuoteProofScene — Sleek Broadsheet Dossier (Light) & Bento Quote (Dark)
 * ============================================================================ */
export const UniversalQuoteProofScene: React.FC<{
  headline: string;
  quote?: string;
  eyebrow?: string;
  imageUrl?: string;
  sourceCredit?: string;
  isVerified?: boolean;
  theme: SceneThemeTokens;
  motionPreset?: MotionPreset;
  durationFrames?: number;
}> = ({ headline, quote = "", eyebrow = "KEY EVIDENCE", imageUrl = "", sourceCredit = "", isVerified = false, theme, motionPreset, durationFrames = 120 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(40, Number(durationFrames) || 120);
  const c = getMediaChrome(theme);
  const src = resolveMedia(imageUrl);

  const enter = spring({ frame, fps, config: { damping: 15, stiffness: 175 } });
  const zoom = interpolate(frame, [0, dur], [1.04, 1.13], CLAMP);
  const barProg = interpolate(frame, [6, 30], [0, 100], CLAMP);
  const hlSweep = interpolate(frame, [10, 34], [0, 100], CLAMP);
  const stampPop = spring({ frame: Math.max(0, frame - 22), fps, config: { damping: 9, stiffness: 270 } });
  const showQuote = Boolean(quote && quote.trim().toLowerCase() !== headline.trim().toLowerCase());

  return (
    <AbsoluteFill style={{ padding: "174px 40px 432px 40px", display: "flex", flexDirection: "column" }}>
      <div style={{ flex: 1, backgroundColor: c.surface, border: `${c.borderW}px solid ${c.border}`, borderTop: `10px solid ${c.accent}`, borderRadius: c.radius, boxShadow: c.shadow, overflow: "hidden", display: "flex", flexDirection: "column", transform: `translateY(${(1 - enter) * 26}px)`, opacity: Math.min(1, enter * 1.6), position: "relative" }}>
        {src && (
          <div style={{ flex: showQuote ? 1.15 : 2.15, minHeight: 420, overflow: "hidden", position: "relative", backgroundColor: "#060A12" }}>
            <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 20%", transform: `scale(${zoom})`, filter: c.isNoir ? "grayscale(100%) contrast(1.34) brightness(0.90)" : c.isLight ? "grayscale(85%) contrast(1.16) sepia(10%)" : "contrast(1.08) saturate(0.95)" }} />
            {c.isNoir && <div style={{ position: "absolute", inset: 0, pointerEvents: "none", backgroundImage: "radial-gradient(circle, rgba(8,8,10,0.62) 1.15px, transparent 1.3px)", backgroundSize: "6px 6px", opacity: 0.56 }} />}
            <div style={{ position: "absolute", top: 22, left: 22, display: "inline-flex", alignItems: "center", gap: 9, backgroundColor: c.pillBg, color: c.pillInk, fontFamily: SANS, fontSize: 15, fontWeight: 900, letterSpacing: "0.12em", padding: "6px 14px", borderRadius: c.isBento ? 999 : 4, textTransform: "uppercase" }}>
              {motionPreset && <ScenarioInlineIcon icon={motionPreset.icon} engine={motionPreset.engine} color={c.pillInk} size={17} />}
              {eyebrow}
            </div>
            {/* Show VERIFIED stamp ONLY when Vision QA actually verified this image! */}
            {isVerified && (
              <div style={{ position: "absolute", bottom: 20, right: 20, border: `4px solid ${c.isLight ? "#B91C1C" : c.accent}`, backgroundColor: c.isLight ? "rgba(250,246,236,0.92)" : "rgba(10,10,12,0.86)", color: c.isLight ? "#B91C1C" : c.accent, fontFamily: MONO, fontSize: 18, fontWeight: 900, letterSpacing: "0.14em", padding: "5px 14px", transform: `rotate(-5deg) scale(${stampPop})` }}>
                VERIFIED
              </div>
            )}
          </div>
        )}

        <div style={{ flex: showQuote ? 0.85 : 0.45, padding: "26px 32px 24px 32px", display: "flex", flexDirection: "column", justifyContent: "space-between", borderTop: c.isLight ? "3px double #0F172A" : c.isNoir ? "3px double #F59E0B" : `2px solid ${c.border}` }}>
          <div>
            <div style={{ fontFamily: SERIF, fontSize: 64, lineHeight: 0.58, color: c.accent, fontWeight: 900, marginBottom: 12 }}>&ldquo;</div>
            <div style={{ fontFamily: c.headFont, fontSize: headline.length > 32 ? 40 : 48, fontWeight: 900, lineHeight: 1.08, color: c.ink, textTransform: c.isLight || c.isNoir ? "uppercase" : "none" }}>
              {renderAccentHeadline(headline, c.accent, c.isLight, hlSweep, c.isNoir)}
            </div>
            <div style={{ width: `${barProg}%`, maxWidth: 180, height: 5, backgroundColor: c.accent, borderRadius: 99, marginTop: 16, marginBottom: showQuote ? 16 : 0 }} />
            {showQuote && (
              <div style={{ fontFamily: c.isLight ? SERIF : SANS, fontStyle: c.isLight ? "italic" : "normal", fontSize: 24, fontWeight: 500, lineHeight: 1.38, color: c.isLight ? "#1E293B" : c.muted }}>
                <span style={c.isLight ? { backgroundImage: `linear-gradient(120deg, rgba(253,224,71,0.55) ${hlSweep}%, transparent ${hlSweep}%)`, padding: "0 4px" } : undefined}>
                  {quote}
                </span>
              </div>
            )}
          </div>

          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", borderTop: `1.5px solid ${c.border}`, paddingTop: 12 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <span style={{ fontFamily: MONO, fontSize: 14, fontWeight: 800, color: c.accent, letterSpacing: "0.1em", textTransform: "uppercase" }}>
                {motionPreset?.label || "EDITORIAL RECORD"}
              </span>
            </div>
            {sourceCredit && <span style={{ fontFamily: MONO, fontSize: 13.5, fontWeight: 700, color: c.muted, textTransform: "uppercase" }}>{sourceCredit.slice(0, 26)}</span>}
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};