import React, { useMemo } from "react";
import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { evolvePath } from "@remotion/paths";
import { area, curveMonotoneX, line } from "d3-shape";
import rough from "roughjs";
import { ScenarioInlineIcon, type MotionPreset } from "./ScenarioMotionAddon";

const SERIF = "'Georgia', 'Times New Roman', serif";
const SANS = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
const MONO = "'Consolas', 'Courier New', monospace";
const CLAMP = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };

export interface SceneThemeTokens {
  isLight: boolean;
  accent: string;
  secondary: string;
  bgBase: string;
  cardBg: string;
  ink: string;
  inkMuted: string;
  arch: string;
}

export interface CompareItem {
  label: string;
  value: number;
  unit?: string;
  color?: string;
}

function resolveMedia(url?: string): string {
  const s = String(url || "").trim();
  if (!s) return "";
  if (s.startsWith("http://") || s.startsWith("https://") || s.startsWith("data:")) return s;
  return staticFile(s.replace(/^\/+/, ""));
}

function getCardChrome(t: SceneThemeTokens) {
  const isLight = Boolean(t.isLight) || t.arch === "vox_editorial" || t.arch === "newsroom_split";
  const isNoir = t.arch === "noir_dossier";
  const isBento = t.arch === "apple_bento" || t.arch === "modern_creator";
  const accent = isLight ? (t.arch === "newsroom_split" ? "#059669" : "#B91C1C") : isNoir ? "#F59E0B" : t.accent || "#10B981";
  const secondary = isLight ? (t.arch === "newsroom_split" ? "#B45309" : "#D97706") : isNoir ? "#DC2626" : t.secondary || "#FACC15";
  return {
    isLight,
    accent,
    secondary,
    // ZERO generic dark-navy rectangle boxes — pure cream, warm magazine white, charcoal noir, or obsidian!
    surface: isLight ? "rgba(252, 249, 242, 0.98)" : isNoir ? "#141416" : "#0A0A0D",
    surfaceAlt: isLight ? "#EFE8D6" : isNoir ? "#1C1C20" : "#15151A",
    ink: isLight ? "#141416" : isNoir ? "#F1ECE1" : "#F8FAFC",
    muted: isLight ? "#524E45" : isNoir ? "#A1A1AA" : "#A1A1AA",
    border: isLight ? "#141416" : isNoir ? "rgba(245, 158, 11, 0.42)" : "rgba(255, 255, 255, 0.16)",
    borderW: isLight ? 3 : isNoir ? 2 : 1.5,
    radius: isLight || isNoir ? 4 : isBento ? 24 : 12,
    shadow: isLight ? "10px 10px 0px rgba(20, 20, 22, 0.18)" : "0 28px 70px rgba(0, 0, 0, 0.64)",
    headFont: isLight || isNoir ? SERIF : SANS,
    pillBg: isLight ? "#141416" : isNoir ? "#DC2626" : accent,
    pillInk: isLight ? "#FCF9F2" : isNoir ? "#FEF2F2" : "#050608",
    trackBg: isLight ? "#DDD4C0" : isNoir ? "rgba(63, 63, 70, 0.65)" : "rgba(39, 39, 42, 0.85)",
    divider: isLight ? "3px double #141416" : isNoir ? "3px double #F59E0B" : "1px solid rgba(255, 255, 255, 0.16)",
    gridLine: isLight ? "rgba(20,20,22,0.10)" : isNoir ? "rgba(245,158,11,0.12)" : "rgba(255,255,255,0.08)",
  };
}

const PersonIcon: React.FC<{ color: string; slashed?: boolean }> = ({ color, slashed = false }) => (
  <svg width="76%" height="76%" viewBox="0 0 24 24" style={{ display: "block" }}>
    <circle cx="12" cy="7.2" r="3.6" fill={color} />
    <path d="M5 20.5c0-4.1 3.1-7.2 7-7.2s7 3.1 7 7.2H5z" fill={color} />
    {slashed && <line x1="3" y1="3" x2="21" y2="21" stroke="#FAF6EC" strokeWidth="2.8" strokeLinecap="round" />}
  </svg>
);

const EyebrowPill: React.FC<{ text: string; preset?: MotionPreset; c: ReturnType<typeof getCardChrome> }> = ({ text, preset, c }) => (
  <span
    style={{
      display: "inline-flex",
      alignItems: "center",
      gap: 9,
      backgroundColor: c.pillBg,
      color: c.pillInk,
      fontFamily: SANS,
      fontSize: 15,
      fontWeight: 900,
      letterSpacing: "0.12em",
      padding: "6px 14px",
      borderRadius: c.isLight ? 2 : 999,
      textTransform: "uppercase",
    }}
  >
    {preset && <ScenarioInlineIcon icon={preset.icon} engine={preset.engine} color={c.pillInk} size={17} />}
    {text}
  </span>
);

function parseNumberFromText(s: string): { num: number | null; unit: string } {
  const clean = String(s || "").trim();
  const m = clean.match(/([+-]?\d+(?:,\d+)*(?:\.\d+)?)\s*(%|bps|cr|crore|lakh|bn|b|mn|m|k|x|ft|km|hrs|hours|days)?/i);
  if (!m) return { num: null, unit: "" };
  const val = parseFloat(m[1].replace(/,/g, ""));
  const unit = (m[2] || "").trim();
  // Skip bare 4-digit years like 1983 or 2026 when there is no unit
  if (!unit && Number.isInteger(val) && val >= 1800 && val <= 2099) return { num: null, unit: "" };
  return { num: Number.isFinite(val) ? val : null, unit };
}

/* ============================================================================
 * 1. UniversalHeroStatScene — Animated Radial Gauge + Odometer Hero Metric
 * ============================================================================ */
export const UniversalHeroStatScene: React.FC<{
  value: string;
  unit?: string;
  label: string;
  headline?: string;
  eyebrow?: string;
  subtitle?: string;
  theme: SceneThemeTokens;
  motionPreset?: MotionPreset;
  durationFrames?: number;
}> = ({ value, unit = "", label, headline = "", eyebrow = "KEY METRIC", subtitle = "", theme, motionPreset, durationFrames = 120 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(40, Number(durationFrames) || 120);
  const c = getCardChrome(theme);

  const raw = String(value || "").trim();
  const numMatch = raw.match(/([+-]?\d+(?:,\d+)*(?:\.\d+)?)/);
  const prefix = numMatch ? raw.slice(0, numMatch.index).trim() : "";
  const targetNum = numMatch ? parseFloat(numMatch[1].replace(/,/g, "")) : NaN;
  const decimals = numMatch && numMatch[1].includes(".") ? numMatch[1].split(".")[1].length : 0;
  const suffixFromVal = numMatch ? raw.slice((numMatch.index || 0) + numMatch[1].length).trim() : "";
  const cleanUnit = suffixFromVal || String(unit || "").trim();
  const isPct = cleanUnit.includes("%") || raw.includes("%");

  const enter = spring({ frame, fps, config: { damping: 15, stiffness: 165 } });
  const prog = interpolate(frame, [4, Math.min(dur * 0.5, 44)], [0, 1], CLAMP);
  const eased = 1 - Math.pow(1 - prog, 3);
  const displayNum = Number.isFinite(targetNum)
    ? `${prefix}${(targetNum * eased).toLocaleString(undefined, { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}`
    : raw;

  const gaugeFrac = isPct && Number.isFinite(targetNum) ? Math.max(0.12, Math.min(0.96, targetNum <= 15 ? targetNum / 12 : targetNum / 100)) : 0.72;
  const arcD = "M 90 380 A 210 210 0 1 1 510 380";
  const arcEv = evolvePath(Math.max(0.01, Math.min(1, gaugeFrac * eased)), arcD);
  const hlSweep = interpolate(frame, [10, 32], [0, 100], CLAMP);
  const subPop = spring({ frame: Math.max(0, frame - 22), fps, config: { damping: 14, stiffness: 180 } });

  return (
    <AbsoluteFill style={{ padding: "174px 40px 432px 40px", display: "flex", flexDirection: "column" }}>
      <div
        style={{
          flex: 1,
          backgroundColor: c.surface,
          border: `${c.borderW}px solid ${c.border}`,
          borderTop: `10px solid ${c.accent}`,
          borderRadius: c.radius,
          boxShadow: c.shadow,
          padding: "28px 32px 24px 32px",
          color: c.ink,
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          transform: `translateY(${(1 - enter) * 24}px)`,
          opacity: Math.min(1, enter * 1.6),
          position: "relative",
          overflow: "hidden",
        }}
      >
        {/* Subtle drafting grid */}
        <div style={{ position: "absolute", inset: 0, backgroundImage: `linear-gradient(${c.gridLine} 1px, transparent 1px), linear-gradient(90deg, ${c.gridLine} 1px, transparent 1px)`, backgroundSize: "48px 48px", pointerEvents: "none" }} />

        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", borderBottom: c.divider, paddingBottom: 14, position: "relative" }}>
          <EyebrowPill text={eyebrow} preset={motionPreset} c={c} />
          <span style={{ fontFamily: MONO, fontSize: 15, fontWeight: 800, color: c.muted }}>LIVE TELEMETRY</span>
        </div>

        {/* Center Animated Radial Arc Gauge + Hero Number */}
        <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", position: "relative" }}>
          <div style={{ position: "relative", width: 600, height: 420, display: "flex", alignItems: "center", justifyContent: "center" }}>
            <svg width={600} height={420} viewBox="0 0 600 420" style={{ position: "absolute", inset: 0 }}>
              <path d={arcD} fill="none" stroke={c.trackBg} strokeWidth={28} strokeLinecap="round" />
              <path d={arcD} fill="none" stroke={c.accent} strokeWidth={28} strokeLinecap="round" strokeDasharray={arcEv.strokeDasharray} strokeDashoffset={arcEv.strokeDashoffset} />
              <circle cx={300} cy={260} r={168} fill="none" stroke={c.border} strokeWidth={1.5} strokeDasharray="6 10" opacity={0.45} />
            </svg>
            <div style={{ textAlign: "center", marginTop: 40, zIndex: 2 }}>
              <div style={{ fontFamily: SANS, fontSize: displayNum.length > 7 ? 88 : 118, fontWeight: 900, lineHeight: 0.95, letterSpacing: "-0.03em", color: c.isLight ? c.ink : "#FFFFFF", display: "inline-flex", alignItems: "baseline", gap: 8 }}>
                <span>{displayNum}</span>
                {cleanUnit && (
                  <span style={{ fontSize: cleanUnit.length > 3 ? 34 : 58, fontWeight: 900, color: c.accent }}>
                    {cleanUnit.toUpperCase()}
                  </span>
                )}
              </div>
            </div>
          </div>

          <div style={{ fontFamily: c.headFont, fontSize: 44, fontWeight: 900, textAlign: "center", lineHeight: 1.08, textTransform: "uppercase", marginTop: -12, padding: "0 16px" }}>
            <span style={c.isLight ? { backgroundImage: `linear-gradient(120deg, rgba(253,224,71,0.78) ${hlSweep}%, transparent ${hlSweep}%)`, padding: "0 8px" } : undefined}>
              {label || headline}
            </span>
          </div>

          {subtitle && subtitle.toLowerCase() !== (label || "").toLowerCase() && (
            <div style={{ fontFamily: SANS, fontSize: 22, color: c.muted, marginTop: 14, textAlign: "center", maxWidth: "88%", lineHeight: 1.35, opacity: subPop, transform: `translateY(${(1 - subPop) * 14}px)` }}>
              {subtitle}
            </div>
          )}
        </div>

        {/* Bottom scale strip */}
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", borderTop: c.divider, paddingTop: 14, textAlign: "center", position: "relative" }}>
          <div>
            <div style={{ fontFamily: MONO, fontSize: 13, fontWeight: 800, color: c.muted }}>FIGURE</div>
            <div style={{ fontFamily: SANS, fontSize: 26, fontWeight: 900 }}>{raw}{cleanUnit && !raw.includes(cleanUnit) ? ` ${cleanUnit}` : ""}</div>
          </div>
          <div style={{ borderLeft: `1px solid ${c.border}`, borderRight: `1px solid ${c.border}` }}>
            <div style={{ fontFamily: MONO, fontSize: 13, fontWeight: 800, color: c.muted }}>CATEGORY</div>
            <div style={{ fontFamily: SANS, fontSize: 24, fontWeight: 900, color: c.accent }}>{motionPreset?.label || "DATA"}</div>
          </div>
          <div>
            <div style={{ fontFamily: MONO, fontSize: 13, fontWeight: 800, color: c.muted }}>STATUS</div>
            <div style={{ fontFamily: SANS, fontSize: 24, fontWeight: 900 }}>VERIFIED</div>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ============================================================================
 * 2. UniversalDeltaCompareScene — Broadcast Vertical Columns + Zoomed Baseline
 *    + Curved SVG Trajectory Arrow (NO Flat Empty Void, NO Fake Total!)
 * ============================================================================ */
export const UniversalDeltaCompareScene: React.FC<{
  title: string;
  eyebrow?: string;
  items: CompareItem[];
  multiplier?: string;
  theme: SceneThemeTokens;
  motionPreset?: MotionPreset;
  durationFrames?: number;
}> = ({ title, eyebrow = "COMPARISON", items = [], multiplier = "", theme, motionPreset, durationFrames = 120 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(40, Number(durationFrames) || 120);
  const c = getCardChrome(theme);

  const safe = (Array.isArray(items) && items.length >= 2 ? items.slice(0, 4) : []).map((it, idx) => ({
    label: String(it.label || `ITEM ${idx + 1}`).toUpperCase(),
    value: Number(it.value) || 0,
    unit: String(it.unit || ""),
  }));
  if (safe.length < 2) return null;

  const isRate = safe.some((x) => x.unit.includes("%")) || /rate|repo|inflation|gdp|interest|yield|emi|cut|hike|tax|bps|basis|policy|jump|sdf|msf|crr|slr|fd|cpi|percent/i.test(`${title} ${eyebrow}`);
  const displayUnit = (it: CompareItem) => (it.unit ? it.unit : isRate ? "%" : "");
  const hasDec = safe.some((s) => s.value % 1 !== 0);
  const fmt = (v: number) => v.toLocaleString(undefined, { minimumFractionDigits: hasDec && isRate ? 2 : v % 1 === 0 ? 0 : 2, maximumFractionDigits: 2 });

  const vals = safe.map((x) => x.value);
  const minVal = Math.min(...vals);
  const maxVal = Math.max(...vals);
  const span = maxVal - minVal;
  // Honest zoomed baseline when values are close (e.g. 5.50% vs 6.00%) so the jump is dramatic & readable
  const useZoom = minVal > 0 && span > 0 && minVal / maxVal > 0.6;
  const floor = useZoom ? Math.max(0, Math.floor((minVal - span * 0.9) * 2) / 2) : 0;
  const ceil = maxVal + (span > 0 ? span * 0.22 : Math.max(1, maxVal * 0.2));
  const norm = (v: number) => Math.max(0.14, Math.min(1, (v - floor) / Math.max(0.001, ceil - floor)));

  const v0 = safe[0].value;
  const v1 = safe[safe.length - 1].value;
  const diff = v1 - v0;
  const absDiff = Math.abs(diff);
  const sign = diff > 0 ? "+" : diff < 0 ? "-" : "";
  const arrowSym = diff > 0 ? "▲ " : diff < 0 ? "▼ " : "";
  const pctChange = v0 !== 0 ? (diff / Math.abs(v0)) * 100 : 0;
  let deltaText = multiplier ? multiplier.toUpperCase() : "";
  if (!deltaText && safe.length === 2) {
    if (isRate && absDiff < 10) {
      deltaText = `${arrowSym}${sign}${absDiff.toFixed(2)}% (${sign}${Math.round(absDiff * 100)} BPS)`;
    } else {
      deltaText = `${arrowSym}${sign}${fmt(absDiff)}${displayUnit(safe[0])}`.trim();
    }
  }
  const deltaColor = diff > 0 ? "#DC2626" : diff < 0 ? "#047857" : c.muted;

  const enter = spring({ frame, fps, config: { damping: 15, stiffness: 165 } });
  const arrowProg = interpolate(frame, [20, Math.min(48, dur * 0.45)], [0, 1], CLAMP);
  const badgePop = spring({ frame: Math.max(0, frame - 26), fps, config: { damping: 10, stiffness: 250 } });
  const hlSweep = interpolate(frame, [6, 26], [0, 100], CLAMP);

  // Curved trajectory SVG between first and last column for 2-item comparison
  const yStart = 500 - norm(v0) * 390 - 46;
  const yEnd = 500 - norm(v1) * 390 - 46;
  const midY = Math.min(yStart, yEnd) - 78;
  const curveD = `M 255 ${yStart.toFixed(1)} Q 450 ${midY.toFixed(1)} 645 ${yEnd.toFixed(1)}`;
  const curveEv = evolvePath(Math.max(0.001, Math.min(1, arrowProg)), curveD);

  const ticks = [0, 0.33, 0.66, 1].map((f) => floor + f * (ceil - floor));

  return (
    <AbsoluteFill style={{ padding: "174px 40px 432px 40px", display: "flex", flexDirection: "column" }}>
      <div
        style={{
          flex: 1,
          backgroundColor: c.surface,
          border: `${c.borderW}px solid ${c.border}`,
          borderTop: `10px solid ${c.accent}`,
          borderRadius: c.radius,
          boxShadow: c.shadow,
          padding: "26px 30px 22px 30px",
          color: c.ink,
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          transform: `translateY(${(1 - enter) * 24}px)`,
          opacity: Math.min(1, enter * 1.6),
          position: "relative",
          overflow: "hidden",
        }}
      >
        {/* Header */}
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 14, borderBottom: c.divider, paddingBottom: 16 }}>
          <div style={{ flex: 1 }}>
            <EyebrowPill text={eyebrow} preset={motionPreset} c={c} />
            <div style={{ fontFamily: c.headFont, fontSize: 44, fontWeight: 900, lineHeight: 1.06, marginTop: 12 }}>
              <span style={c.isLight ? { backgroundImage: `linear-gradient(120deg, rgba(253,224,71,0.72) ${hlSweep}%, transparent ${hlSweep}%)`, padding: "0 6px" } : undefined}>
                {title}
              </span>
            </div>
          </div>
          {useZoom && (
            <span style={{ fontFamily: MONO, fontSize: 13, fontWeight: 800, color: c.muted, backgroundColor: c.surfaceAlt, border: `1.5px solid ${c.border}`, padding: "5px 10px", borderRadius: 4, marginTop: 4, whiteSpace: "nowrap" }}>
              SCALE ≥ {fmt(floor)}{displayUnit(safe[0])}
            </span>
          )}
        </div>

        {/* Center Full-Stage Vertical Column Chart */}
        <div style={{ flex: 1, position: "relative", margin: "18px 0 12px 0", display: "flex", alignItems: "flex-end" }}>
          <svg width="100%" height="100%" viewBox="0 0 900 560" preserveAspectRatio="none" style={{ position: "absolute", inset: 0, overflow: "visible" }}>
            {ticks.map((tv, i) => {
              const y = 500 - (i / 3) * 410;
              return (
                <g key={i}>
                  <line x1={82} y1={y} x2={875} y2={y} stroke={c.gridLine} strokeWidth={2} strokeDasharray={i === 0 ? undefined : "7 7"} />
                  <text x={70} y={y + 6} textAnchor="end" fill={c.muted} fontSize={18} fontFamily={MONO} fontWeight={700}>
                    {fmt(tv)}{displayUnit(safe[0])}
                  </text>
                </g>
              );
            })}
            <line x1={82} y1={500} x2={875} y2={500} stroke={c.border} strokeWidth={3} />

            {/* Curved animated delta arrow for 2-column comparison */}
            {safe.length === 2 && arrowProg > 0.02 && (
              <>
                <path d={curveD} fill="none" stroke={deltaColor} strokeWidth={6} strokeLinecap="round" strokeDasharray={curveEv.strokeDasharray} strokeDashoffset={curveEv.strokeDashoffset} />
                {arrowProg > 0.9 && (
                  <circle cx={645} cy={yEnd} r={10} fill={deltaColor} stroke={c.surface} strokeWidth={3} />
                )}
              </>
            )}
          </svg>

          {/* Floating center-top Delta Stamp Pill */}
          {deltaText && (
            <div
              style={{
                position: "absolute",
                top: 10,
                left: "50%",
                transform: `translateX(-50%) scale(${badgePop}) rotate(${c.isLight ? -2 : 0}deg)`,
                backgroundColor: deltaColor,
                color: "#FFFFFF",
                fontFamily: MONO,
                fontSize: 22,
                fontWeight: 900,
                padding: "10px 22px",
                borderRadius: c.isLight ? 4 : 999,
                border: c.isLight ? "3px solid #0F172A" : "2px solid rgba(255,255,255,0.28)",
                boxShadow: "0 14px 32px rgba(0,0,0,0.28)",
                zIndex: 6,
                whiteSpace: "nowrap",
              }}
            >
              {deltaText}
              {safe.length === 2 && !isRate && Number.isFinite(pctChange) && (
                <span style={{ opacity: 0.9, marginLeft: 8, fontSize: 16 }}>({sign}{Math.abs(pctChange).toFixed(1)}%)</span>
              )}
            </div>
          )}

          {/* Animated Columns */}
          <div style={{ position: "absolute", left: 108, right: 34, bottom: 72, top: 105, display: "flex", alignItems: "flex-end", justifyContent: "space-around", gap: 28 }}>
            {safe.map((it, idx) => {
              const p = spring({ frame: Math.max(0, frame - (4 + idx * 10)), fps, config: { damping: 13, stiffness: 120 } });
              const hPct = norm(it.value) * 100 * Math.min(1, p);
              const isLatest = idx === safe.length - 1;
              const colBg = isLatest
                ? (c.isLight ? c.accent : `linear-gradient(180deg, ${c.accent}, ${c.secondary})`)
                : (c.isLight ? "#52627A" : "#334155");
              return (
                <div key={idx} style={{ flex: 1, maxWidth: 240, height: "100%", display: "flex", flexDirection: "column", justifyContent: "flex-end", alignItems: "center" }}>
                  <div style={{ fontFamily: SANS, fontSize: safe.length > 2 ? 36 : 54, fontWeight: 900, color: isLatest ? c.accent : c.ink, marginBottom: 10, opacity: Math.min(1, p * 1.8) }}>
                    {fmt(it.value * Math.min(1, p))}{displayUnit(it)}
                  </div>
                  <div
                    style={{
                      width: "100%",
                      height: `${hPct}%`,
                      background: colBg,
                      border: `3px solid ${c.border}`,
                      borderBottom: "none",
                      borderRadius: c.isLight ? "4px 4px 0 0" : "16px 16px 0 0",
                      boxShadow: isLatest ? `0 -10px 30px ${c.accent}33` : "none",
                      position: "relative",
                      overflow: "hidden",
                    }}
                  >
                    <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, rgba(255,255,255,0.22) 0%, transparent 40%)" }} />
                  </div>
                </div>
              );
            })}
          </div>

          {/* X-axis Labels */}
          <div style={{ position: "absolute", left: 108, right: 34, bottom: 18, display: "flex", justifyContent: "space-around", gap: 28 }}>
            {safe.map((it, idx) => (
              <div key={idx} style={{ flex: 1, maxWidth: 240, textAlign: "center", fontFamily: SANS, fontSize: 22, fontWeight: 900, color: idx === safe.length - 1 ? c.ink : c.muted, letterSpacing: "0.05em" }}>
                {it.label}
              </div>
            ))}
          </div>
        </div>

        {/* Bottom Summary Strip (NO bogus sum/total) */}
        <div style={{ display: "grid", gridTemplateColumns: safe.length === 2 ? "1fr auto 1fr" : `repeat(${safe.length}, 1fr)`, alignItems: "center", borderTop: c.divider, paddingTop: 14, textAlign: "center", gap: 12 }}>
          {safe.length === 2 ? (
            <>
              <div>
                <div style={{ fontFamily: MONO, fontSize: 13, fontWeight: 800, color: c.muted }}>{safe[0].label}</div>
                <div style={{ fontFamily: SANS, fontSize: 34, fontWeight: 900 }}>{fmt(safe[0].value)}{displayUnit(safe[0])}</div>
              </div>
              <div style={{ fontFamily: SANS, fontSize: 34, fontWeight: 900, color: deltaColor }}>&#8594;</div>
              <div>
                <div style={{ fontFamily: MONO, fontSize: 13, fontWeight: 800, color: c.muted }}>{safe[1].label}</div>
                <div style={{ fontFamily: SANS, fontSize: 34, fontWeight: 900, color: c.accent }}>{fmt(safe[1].value)}{displayUnit(safe[1])}</div>
              </div>
            </>
          ) : (
            safe.map((it, idx) => (
              <div key={idx}>
                <div style={{ fontFamily: MONO, fontSize: 13, fontWeight: 800, color: c.muted }}>{it.label}</div>
                <div style={{ fontFamily: SANS, fontSize: 26, fontWeight: 900, color: idx === safe.length - 1 ? c.accent : c.ink }}>{fmt(it.value)}{displayUnit(it)}</div>
              </div>
            ))
          )}
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ============================================================================
 * 3. UniversalUnitMatrixScene — ONLY for true part-to-whole compositions
 * ============================================================================ */
export const UniversalUnitMatrixScene: React.FC<{
  title: string;
  eyebrow?: string;
  items: CompareItem[];
  multiplier?: string;
  theme: SceneThemeTokens;
  motionPreset?: MotionPreset;
  durationFrames?: number;
}> = ({ title, eyebrow = "OFFICIAL RECORD", items = [], multiplier = "", theme, motionPreset, durationFrames = 120 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(40, Number(durationFrames) || 120);
  const c = getCardChrome(theme);

  const safe = items.slice(0, 3).map((x, i) => ({
    label: String(x.label || `GROUP ${i + 1}`).toUpperCase(),
    value: Math.max(0, Math.round(Number(x.value) || 0)),
    unit: String(x.unit || ""),
    color: i === 0 ? "#047857" : i === 1 ? "#B91C1C" : "#1D4ED8",
  }));
  const total = Math.max(1, safe.reduce((a, b) => a + b.value, 0));
  const useExact = total <= 100;
  const gridTotal = useExact ? total : 100;
  const isPeople = useExact && /saved|lost|dead|miner|people|lives|survivor|rescue|victim|person|worker/i.test(`${safe.map((x) => x.label).join(" ")} ${title}`);

  const tiles: Array<{ color: string; isLoss: boolean }> = [];
  let assigned = 0;
  safe.forEach((it, idx) => {
    const share = idx === safe.length - 1 ? gridTotal - assigned : Math.round((it.value / total) * gridTotal);
    const isLoss = /lost|dead|fatal|miss|fail|kill|no|against/i.test(it.label) || idx === 1;
    for (let k = 0; k < Math.max(0, share); k++) tiles.push({ color: it.color, isLoss });
    assigned += Math.max(0, share);
  });

  const primary = safe[0];
  const primaryPct = (primary.value / total) * 100;
  const countProg = interpolate(frame, [5, dur * 0.48], [0, 1], CLAMP);
  const stampEnter = spring({ frame: Math.max(0, frame - Math.round(dur * 0.34)), fps, config: { damping: 10, stiffness: 240 } });

  const roughCircle = useMemo(() => {
    const gen = rough.generator();
    return gen.toPaths(gen.ellipse(135, 44, 240, 72, { stroke: "#047857", strokeWidth: 4, roughness: 2.1 }));
  }, []);

  return (
    <AbsoluteFill style={{ padding: "174px 40px 432px 40px", display: "flex", flexDirection: "column" }}>
      <div style={{ flex: 1, backgroundColor: c.surface, border: `${c.borderW}px solid ${c.border}`, borderTop: "10px solid #047857", borderRadius: c.radius, boxShadow: c.shadow, padding: "24px 28px 20px 28px", color: c.ink, display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 16, borderBottom: c.divider, paddingBottom: 14 }}>
          <div style={{ flex: 1 }}>
            <EyebrowPill text={eyebrow} preset={motionPreset} c={c} />
            <div style={{ fontFamily: c.headFont, fontSize: 36, fontWeight: 900, lineHeight: 1.08, margin: "10px 0 6px 0" }}>{title}</div>
            <div style={{ fontFamily: MONO, fontSize: 14, fontWeight: 700, color: c.muted }}>
              {isPeople ? `EACH ICON = 1 PERSON (${total} TOTAL)` : useExact ? `EACH BLOCK = 1 UNIT (${total} TOTAL)` : `EACH BLOCK = 1% (${total.toLocaleString()} TOTAL)`}
            </div>
          </div>
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", width: 270, flexShrink: 0 }}>
            <div style={{ position: "relative", width: 270, height: 88, display: "flex", alignItems: "center", justifyContent: "center" }}>
              <svg width={270} height={88} viewBox="0 0 270 88" style={{ position: "absolute", inset: 0, opacity: stampEnter }}>
                {roughCircle.map((p, i) => <path key={i} d={p.d} stroke={p.stroke} strokeWidth={p.strokeWidth} fill="none" strokeLinecap="round" />)}
              </svg>
              <div style={{ fontSize: 56, fontWeight: 900, lineHeight: 1, color: "#10B981", fontFamily: SANS }}>{(primaryPct * countProg).toFixed(1)}%</div>
            </div>
            <div style={{ marginTop: 10, backgroundColor: "#047857", color: "#FFFFFF", fontFamily: SANS, fontSize: 14, fontWeight: 900, letterSpacing: "0.12em", padding: "4px 14px", border: `2px solid ${c.border}`, transform: `rotate(-2deg) scale(${stampEnter})` }}>
              {multiplier || primary.label}
            </div>
          </div>
        </div>

        <div style={{ flex: 1, display: "grid", gridTemplateColumns: "repeat(10, 1fr)", gap: 9, alignContent: "center", padding: "16px 2px" }}>
          {tiles.map((tile, i) => {
            const delay = (i / Math.max(1, gridTotal)) * (dur * 0.38);
            const pop = spring({ frame: Math.max(0, frame - delay), fps, config: { damping: 14, stiffness: 270 } });
            return (
              <div key={i} style={{ aspectRatio: "1 / 1", borderRadius: 6, backgroundColor: tile.color, border: `2px solid ${c.border}`, transform: `scale(${pop})`, display: "flex", alignItems: "center", justifyContent: "center", position: "relative", overflow: "hidden" }}>
                {isPeople ? <PersonIcon color="#FAF6EC" slashed={tile.isLoss} /> : tile.isLoss ? <div style={{ position: "absolute", inset: 0, background: "linear-gradient(135deg, transparent 43%, #FAF6EC 43%, #FAF6EC 57%, transparent 57%)" }} /> : null}
              </div>
            );
          })}
        </div>

        <div style={{ display: "grid", gridTemplateColumns: `repeat(${safe.length + 1}, 1fr)`, borderTop: c.divider, paddingTop: 12, fontFamily: SANS, textAlign: "center" }}>
          {safe.map((it, idx) => (
            <div key={idx}>
              <div style={{ fontSize: 13, fontWeight: 800, color: c.muted }}>{it.label}</div>
              <div style={{ fontSize: 32, fontWeight: 900, color: it.color }}>{it.value.toLocaleString()}</div>
            </div>
          ))}
          <div>
            <div style={{ fontSize: 13, fontWeight: 800, color: c.muted }}>TOTAL</div>
            <div style={{ fontSize: 32, fontWeight: 900, color: c.ink }}>{total.toLocaleString()}</div>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ============================================================================
 * 4. UniversalDepthTimelineScene — Small integer durations (depth only if relevant)
 * ============================================================================ */
export const UniversalDepthTimelineScene: React.FC<{
  count: number;
  unit?: string;
  eyebrow?: string;
  title?: string;
  subtitle?: string;
  theme: SceneThemeTokens;
  motionPreset?: MotionPreset;
  durationFrames?: number;
}> = ({ count = 4, unit = "days", eyebrow = "TIMELINE", title = "DURATION", subtitle = "", theme, motionPreset, durationFrames = 120 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(40, Number(durationFrames) || 120);
  const c = getCardChrome(theme);
  const n = Math.max(2, Math.min(8, Math.round(Number(count) || 4)));
  const cleanUnit = String(unit || "days").trim().replace(/s$/i, "").toUpperCase();
  const pluralUnit = n === 1 ? cleanUnit : `${cleanUnit}S`;

  const blob = `${eyebrow} ${title} ${subtitle}`;
  const isUnderground = /deep|depth|underground|mine|tunnel|shaft|ocean|sea|below|borehole/i.test(blob);
  const depthMatch = isUnderground ? blob.match(/\b(\d{2,5})\s*(ft|feet|m|meters?|km)\b/i) : null;
  const depthVal = depthMatch ? Number(depthMatch[1]) : 0;
  const depthUnit = depthMatch ? depthMatch[2].toUpperCase().replace("FEET", "FT").replace(/METERS?/, "M") : "";

  const shaftProg = interpolate(frame, [6, dur * 0.55], [0, 1], CLAMP);
  const cardEnter = spring({ frame, fps, config: { damping: 16, stiffness: 170 } });

  return (
    <AbsoluteFill style={{ padding: "174px 40px 432px 40px", display: "flex", flexDirection: "column" }}>
      <div style={{ flex: 1, backgroundColor: c.surface, border: `${c.borderW}px solid ${c.border}`, borderTop: `10px solid ${c.accent}`, borderRadius: c.radius, boxShadow: c.shadow, padding: "24px 28px 20px 28px", color: c.ink, display: "flex", flexDirection: "column", justifyContent: "space-between", transform: `translateY(${(1 - cardEnter) * 24}px)` }}>
        <div style={{ borderBottom: c.divider, paddingBottom: 14 }}>
          <EyebrowPill text={eyebrow} preset={motionPreset} c={c} />
          <div style={{ fontFamily: c.headFont, fontSize: 42, fontWeight: 900, lineHeight: 1.06, marginTop: 10 }}>
            {n} {pluralUnit} — {title}
          </div>
        </div>

        <div style={{ flex: 1, display: "flex", gap: 22, padding: "20px 0" }}>
          {depthVal > 0 && (
            <div style={{ width: 220, border: `2.5px solid ${c.border}`, backgroundColor: c.surfaceAlt, position: "relative", overflow: "hidden", display: "flex", flexDirection: "column" }}>
              <div style={{ backgroundColor: c.ink, color: c.isLight ? "#FAF6EC" : "#0F172A", fontFamily: MONO, fontSize: 13, fontWeight: 800, padding: "6px", textAlign: "center" }}>
                0 {depthUnit}
              </div>
              <div style={{ flex: 1, position: "relative" }}>
                <div style={{ position: "absolute", left: "50%", top: 0, width: 32, marginLeft: -16, height: `${Math.max(8, shaftProg * 86)}%`, backgroundColor: c.accent }} />
                <div style={{ position: "absolute", left: 10, right: 10, bottom: 12, backgroundColor: c.accent, color: "#FFF", fontFamily: MONO, fontSize: 20, fontWeight: 900, textAlign: "center", padding: "6px" }}>
                  -{Math.round(depthVal * shaftProg)} {depthUnit}
                </div>
              </div>
            </div>
          )}

          <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 12, justifyContent: "space-between" }}>
            {Array.from({ length: n }, (_, i) => {
              const enter = spring({ frame: Math.max(0, frame - (4 + i * 8)), fps, config: { damping: 14, stiffness: 180 } });
              const isLast = i === n - 1;
              return (
                <div key={i} style={{ flex: 1, display: "flex", alignItems: "center", justifyContent: "space-between", backgroundColor: c.surfaceAlt, border: `2px solid ${isLast ? c.accent : c.border}`, borderLeft: `10px solid ${isLast ? "#047857" : c.accent}`, borderRadius: c.isLight ? 3 : 12, padding: "10px 20px", transform: `translateX(${(1 - enter) * 30}px)`, opacity: Math.min(1, enter * 1.5) }}>
                  <div>
                    <div style={{ fontFamily: MONO, fontSize: 13, fontWeight: 800, color: c.muted }}>STEP {i + 1} OF {n}</div>
                    <div style={{ fontFamily: c.headFont, fontSize: 32, fontWeight: 900 }}>{cleanUnit} {i + 1}</div>
                  </div>
                  <div style={{ fontFamily: MONO, fontSize: 15, fontWeight: 900, color: isLast ? "#047857" : c.accent }}>{isLast ? "FINAL" : "RECORDED"}</div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ============================================================================
 * 5. UniversalTimelineScene — Auto Live Area/Line Chart (when numeric) OR Kinetic Spline
 * ============================================================================ */
export const UniversalTimelineScene: React.FC<{
  title: string;
  eyebrow?: string;
  items: Array<{ year?: string; date?: string; label?: string; event?: string }>;
  imageUrl?: string;
  theme: SceneThemeTokens;
  motionPreset?: MotionPreset;
  durationFrames?: number;
}> = ({ title, eyebrow = "TIMELINE", items = [], imageUrl = "", theme, motionPreset, durationFrames = 120 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(40, Number(durationFrames) || 120);
  const c = getCardChrome(theme);
  const src = resolveMedia(imageUrl);
  const safe = (Array.isArray(items) ? items : []).slice(0, 5);
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 165 } });
  const hlSweep = interpolate(frame, [6, 26], [0, 100], CLAMP);

  const parsed = safe.map((it) => {
    const lbl = String(it.label || it.event || "").trim();
    const yr = String(it.year || it.date || "").trim();
    const { num, unit } = parseNumberFromText(lbl);
    return { yr, lbl, num, unit };
  });
  const numericPts = parsed.filter((p) => p.num !== null);
  const distinctVals = new Set(numericPts.map((p) => p.num));
  const showChart = numericPts.length >= 2 && numericPts.length === parsed.length && distinctVals.size >= 2;

  const chartData = useMemo(() => {
    if (!showChart) return null;
    const vals = parsed.map((p) => p.num as number);
    const minV = Math.min(...vals);
    const maxV = Math.max(...vals);
    const sp = Math.max(0.01, maxV - minV);
    const lo = minV > 0 && minV / maxV > 0.45 ? Math.max(0, minV - sp * 0.35) : 0;
    const hi = maxV + sp * 0.25;
    const W = 860;
    const H = 430;
    const padL = 78;
    const padR = 54;
    const padT = 46;
    const padB = 56;
    const pts = parsed.map((p, i) => ({
      x: padL + (i / Math.max(1, parsed.length - 1)) * (W - padL - padR),
      y: padT + (1 - ((p.num as number) - lo) / (hi - lo)) * (H - padT - padB),
      yr: p.yr,
      lbl: p.lbl,
      val: p.num as number,
      unit: p.unit,
    }));
    const lineD = line<typeof pts[0]>().x((d) => d.x).y((d) => d.y).curve(curveMonotoneX)(pts) || "";
    const areaD = area<typeof pts[0]>().x((d) => d.x).y0(H - padB).y1((d) => d.y).curve(curveMonotoneX)(pts) || "";
    return { pts, lineD, areaD, lo, hi, W, H, padL, padR, padT, padB };
  }, [showChart, parsed]);

  const drawProg = interpolate(frame, [8, Math.min(54, dur * 0.55)], [0, 1], CLAMP);
  const spineProg = interpolate(frame, [6, 38], [0, 100], CLAMP);
  const pulse = 1 + Math.sin(frame / 4.5) * 0.28;

  return (
    <AbsoluteFill style={{ padding: "174px 40px 432px 40px", display: "flex", flexDirection: "column" }}>
      <div style={{ flex: 1, backgroundColor: c.surface, border: `${c.borderW}px solid ${c.border}`, borderTop: `10px solid ${c.accent}`, borderRadius: c.radius, boxShadow: c.shadow, padding: "24px 28px 22px 28px", color: c.ink, display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 18, transform: `translateY(${(1 - enter) * 24}px)` }}>
        <div style={{ borderBottom: c.divider, paddingBottom: 14, display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12 }}>
          <div style={{ flex: 1 }}>
            <EyebrowPill text={eyebrow} preset={motionPreset} c={c} />
            <div style={{ fontFamily: c.headFont, fontSize: 42, fontWeight: 900, lineHeight: 1.06, marginTop: 10 }}>
              <span style={c.isLight ? { backgroundImage: `linear-gradient(120deg, rgba(253,224,71,0.72) ${hlSweep}%, transparent ${hlSweep}%)`, padding: "0 6px" } : undefined}>
                {title}
              </span>
            </div>
          </div>
          <span style={{ fontFamily: MONO, fontSize: 13.5, fontWeight: 800, color: c.muted, marginTop: 6 }}>
            {showChart ? "TREND CURVE" : "CHRONOLOGY"}
          </span>
        </div>

        {showChart && chartData && chartData.lineD ? (
          <>
            {/* Live Animated SVG Area/Line Chart */}
            <div style={{ flex: 1, position: "relative", backgroundColor: c.surfaceAlt, border: `2px solid ${c.border}`, borderRadius: c.isLight ? 4 : 16, padding: "12px 10px" }}>
              <svg width="100%" height="100%" viewBox={`0 0 ${chartData.W} ${chartData.H}`} preserveAspectRatio="xMidYMid meet">
                <defs>
                  <linearGradient id="tlAreaGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={c.accent} stopOpacity={c.isLight ? 0.34 : 0.45} />
                    <stop offset="100%" stopColor={c.accent} stopOpacity={0.02} />
                  </linearGradient>
                  <clipPath id="tlRevealClip">
                    <rect x={0} y={0} width={chartData.W * drawProg} height={chartData.H} />
                  </clipPath>
                </defs>

                {[0, 0.33, 0.66, 1].map((f, i) => {
                  const y = chartData.H - chartData.padB - f * (chartData.H - chartData.padT - chartData.padB);
                  const tv = chartData.lo + f * (chartData.hi - chartData.lo);
                  const u = chartData.pts[0]?.unit || "";
                  return (
                    <g key={i}>
                      <line x1={chartData.padL} y1={y} x2={chartData.W - chartData.padR} y2={y} stroke={c.gridLine} strokeWidth={1.8} strokeDasharray={i === 0 ? undefined : "6 6"} />
                      <text x={chartData.padL - 12} y={y + 6} textAnchor="end" fill={c.muted} fontSize={17} fontFamily={MONO} fontWeight={700}>
                        {tv.toFixed(tv % 1 === 0 ? 0 : 1)}{u}
                      </text>
                    </g>
                  );
                })}

                <path d={chartData.areaD} fill="url(#tlAreaGrad)" clipPath="url(#tlRevealClip)" />
                <path
                  d={chartData.lineD}
                  fill="none"
                  stroke={c.accent}
                  strokeWidth={7}
                  strokeLinecap="round"
                  strokeDasharray={evolvePath(Math.max(0.001, Math.min(1, drawProg)), chartData.lineD).strokeDasharray}
                  strokeDashoffset={evolvePath(Math.max(0.001, Math.min(1, drawProg)), chartData.lineD).strokeDashoffset}
                />

                {chartData.pts.map((pt, i) => {
                  const ptProg = i / Math.max(1, chartData.pts.length - 1);
                  const reached = drawProg >= ptProg - 0.05;
                  const pScale = reached ? spring({ frame: Math.max(0, frame - (8 + i * 14)), fps, config: { damping: 11, stiffness: 250 } }) : 0;
                  const isLast = i === chartData.pts.length - 1;
                  return (
                    <g key={i}>
                      <text x={pt.x} y={chartData.H - 18} textAnchor="middle" fill={isLast ? c.ink : c.muted} fontSize={21} fontFamily={SANS} fontWeight={900}>
                        {pt.yr}
                      </text>
                      {reached && (
                        <g transform={`translate(${pt.x}, ${pt.y}) scale(${pScale})`}>
                          {isLast && <circle cx={0} cy={0} r={22 * pulse} fill={c.accent} fillOpacity={0.22} />}
                          <circle cx={0} cy={0} r={isLast ? 13 : 10} fill={isLast ? c.accent : c.surface} stroke={c.accent} strokeWidth={5} />
                          <rect x={-62} y={-52} width={124} height={36} rx={6} fill={isLast ? c.accent : c.ink} />
                          <text x={0} y={-28} textAnchor="middle" fill={isLast ? "#FFFFFF" : c.isLight ? "#FAF6EC" : "#0F172A"} fontSize={20} fontFamily={MONO} fontWeight={900}>
                            {pt.val}{pt.unit}
                          </text>
                        </g>
                      )}
                    </g>
                  );
                })}
              </svg>
            </div>

            {/* Compact Milestone Cards Strip */}
            <div style={{ display: "grid", gridTemplateColumns: `repeat(${safe.length}, 1fr)`, gap: 12 }}>
              {parsed.map((pt, idx) => {
                const p = spring({ frame: Math.max(0, frame - (10 + idx * 10)), fps, config: { damping: 14, stiffness: 190 } });
                const isLast = idx === parsed.length - 1;
                return (
                  <div key={idx} style={{ backgroundColor: isLast ? (c.isLight ? "#FEE2E2" : `${c.accent}22`) : c.surfaceAlt, border: `2px solid ${isLast ? c.accent : c.border}`, borderTop: `5px solid ${isLast ? c.accent : c.muted}`, borderRadius: c.isLight ? 4 : 12, padding: "14px 12px", textAlign: "center", transform: `translateY(${(1 - p) * 18}px)`, opacity: Math.min(1, p * 1.6) }}>
                    <div style={{ fontFamily: MONO, fontSize: 17, fontWeight: 900, color: isLast ? c.accent : c.muted }}>{pt.yr}</div>
                    <div style={{ fontFamily: SANS, fontSize: 21, fontWeight: 800, color: c.ink, marginTop: 4, lineHeight: 1.2 }}>{pt.lbl}</div>
                  </div>
                );
              })}
            </div>
          </>
        ) : (
          <>
            {src && (
              <div style={{ width: "100%", height: 290, borderRadius: c.isLight ? 4 : 14, border: `2.5px solid ${c.border}`, overflow: "hidden", backgroundColor: "#0F172A", flexShrink: 0 }}>
                <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 28%", filter: c.isLight ? "grayscale(35%) contrast(1.08)" : "contrast(1.06)" }} />
              </div>
            )}
            <div style={{ flex: 1, position: "relative", paddingLeft: 48, display: "flex", flexDirection: "column", justifyContent: "space-around", gap: 14 }}>
              <div style={{ position: "absolute", left: 16, top: 14, bottom: 14, width: 5, backgroundColor: c.trackBg }}>
                <div style={{ width: "100%", height: `${spineProg}%`, backgroundColor: c.accent }} />
              </div>
              {parsed.map((pt, idx) => {
                const p = spring({ frame: Math.max(0, frame - (8 + idx * 9)), fps, config: { damping: 14, stiffness: 185 } });
                const isLast = idx === parsed.length - 1;
                return (
                  <div key={idx} style={{ position: "relative", backgroundColor: c.surfaceAlt, border: `2.5px solid ${isLast ? c.accent : c.border}`, borderLeft: `10px solid ${isLast ? c.accent : c.muted}`, borderRadius: c.isLight ? 4 : 14, padding: "18px 24px", transform: `translateX(${(1 - p) * 32}px)`, opacity: Math.min(1, p * 1.5) }}>
                    <div style={{ position: "absolute", left: -41, top: "50%", marginTop: -11, width: 22, height: 22, borderRadius: 99, backgroundColor: isLast ? c.accent : c.surface, border: `4px solid ${c.accent}` }} />
                    <div style={{ fontFamily: MONO, fontSize: 20, fontWeight: 900, color: c.accent }}>{pt.yr}</div>
                    <div style={{ fontFamily: SANS, fontSize: 30, fontWeight: 900, color: c.ink, lineHeight: 1.18, marginTop: 4 }}>{pt.lbl}</div>
                  </div>
                );
              })}
            </div>
          </>
        )}
      </div>
    </AbsoluteFill>
  );
};

/* ============================================================================
 * 6. UniversalSplitCompareScene — Dramatic Slamming VS Badge + Motion Photo
 * ============================================================================ */
export const UniversalSplitCompareScene: React.FC<{
  title: string;
  eyebrow?: string;
  leftTitle: string;
  leftVal: string;
  rightTitle: string;
  rightVal: string;
  imageUrl?: string;
  theme: SceneThemeTokens;
  motionPreset?: MotionPreset;
  durationFrames?: number;
}> = ({ title, eyebrow = "KEY CONTRAST", leftTitle, leftVal, rightTitle, rightVal, imageUrl = "", theme, motionPreset, durationFrames = 120 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(40, Number(durationFrames) || 120);
  const c = getCardChrome(theme);
  const src = resolveMedia(imageUrl);
  const pL = spring({ frame: Math.max(0, frame - 3), fps, config: { damping: 14, stiffness: 180 } });
  const pR = spring({ frame: Math.max(0, frame - 11), fps, config: { damping: 14, stiffness: 180 } });
  const vsPop = spring({ frame: Math.max(0, frame - 16), fps, config: { damping: 9, stiffness: 280 } });
  const zoom = interpolate(frame, [0, dur], [1.06, 1.15], CLAMP);

  return (
    <AbsoluteFill style={{ padding: "174px 40px 432px 40px", display: "flex", flexDirection: "column" }}>
      <div style={{ flex: 1, backgroundColor: c.surface, border: `${c.borderW}px solid ${c.border}`, borderTop: `10px solid ${c.accent}`, borderRadius: c.radius, boxShadow: c.shadow, padding: "24px 28px", color: c.ink, display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 20 }}>
        <div style={{ borderBottom: c.divider, paddingBottom: 14 }}>
          <EyebrowPill text={eyebrow} preset={motionPreset} c={c} />
          <div style={{ fontFamily: c.headFont, fontSize: 42, fontWeight: 900, lineHeight: 1.06, marginTop: 10 }}>{title}</div>
        </div>

        <div style={{ position: "relative", display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20, alignItems: "stretch" }}>
          <div style={{ backgroundColor: c.surfaceAlt, border: `3px solid ${c.accent}`, borderTop: `10px solid ${c.accent}`, borderRadius: c.isLight ? 4 : 18, padding: "28px 18px", textAlign: "center", transform: `translateX(${(1 - pL) * -32}px)`, opacity: Math.min(1, pL * 1.6) }}>
            <div style={{ fontFamily: MONO, fontSize: 16, fontWeight: 900, color: c.accent, letterSpacing: "0.08em", marginBottom: 10 }}>
              {String(leftTitle || "SIDE A").toUpperCase()}
            </div>
            <div style={{ fontFamily: SANS, fontSize: 46, fontWeight: 900, lineHeight: 1.04, color: c.ink }}>
              {String(leftVal || "—").toUpperCase()}
            </div>
          </div>

          <div style={{ backgroundColor: c.surfaceAlt, border: `3px solid ${c.secondary}`, borderTop: `10px solid ${c.secondary}`, borderRadius: c.isLight ? 4 : 18, padding: "28px 18px", textAlign: "center", transform: `translateX(${(1 - pR) * 32}px)`, opacity: Math.min(1, pR * 1.6) }}>
            <div style={{ fontFamily: MONO, fontSize: 16, fontWeight: 900, color: c.secondary, letterSpacing: "0.08em", marginBottom: 10 }}>
              {String(rightTitle || "SIDE B").toUpperCase()}
            </div>
            <div style={{ fontFamily: SANS, fontSize: 46, fontWeight: 900, lineHeight: 1.04, color: c.ink }}>
              {String(rightVal || "—").toUpperCase()}
            </div>
          </div>

          {/* Center slamming VS medallion */}
          <div style={{ position: "absolute", left: "50%", top: "50%", width: 68, height: 68, marginLeft: -34, marginTop: -34, borderRadius: 999, backgroundColor: c.ink, color: c.isLight ? "#FAF6EC" : "#060B14", border: `4px solid ${c.surface}`, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: SANS, fontSize: 24, fontWeight: 900, transform: `scale(${vsPop}) rotate(${(1 - vsPop) * -45}deg)`, boxShadow: "0 10px 24px rgba(0,0,0,0.35)", zIndex: 4 }}>
            VS
          </div>
        </div>

        {src && (
          <div style={{ flex: 1, minHeight: 280, borderRadius: c.isLight ? 4 : 16, border: `2.5px solid ${c.border}`, overflow: "hidden", position: "relative" }}>
            <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 28%", transform: `scale(${zoom})`, filter: c.isLight ? "grayscale(20%) contrast(1.08)" : "contrast(1.06)" }} />
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};

/* ============================================================================
 * 7. UniversalSpecGridScene — Radial Arc Gauges + Counting Metrics (val / value)
 * ============================================================================ */
export const UniversalSpecGridScene: React.FC<{
  title: string;
  eyebrow?: string;
  items: Array<{ label?: string; title?: string; name?: string; value?: string | number; val?: string | number }>;
  imageUrl?: string;
  sourceCredit?: string;
  theme: SceneThemeTokens;
  motionPreset?: MotionPreset;
  durationFrames?: number;
}> = ({ title, eyebrow = "KEY SPECS", items = [], imageUrl = "", sourceCredit = "", theme, motionPreset, durationFrames = 120 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(40, Number(durationFrames) || 120);
  const c = getCardChrome(theme);
  const src = resolveMedia(imageUrl);
  const safe = (Array.isArray(items) ? items : []).slice(0, 4).map((it, idx) => ({
    label: String(it.label || it.title || it.name || `METRIC ${idx + 1}`).toUpperCase(),
    value: String(it.value ?? it.val ?? "—").trim() || "—",
  }));
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 165 } });
  const zoom = interpolate(frame, [0, dur], [1.05, 1.13], CLAMP);

  const ringD = "M 64 12 A 52 52 0 1 1 63.99 12 Z";

  return (
    <AbsoluteFill style={{ padding: "174px 40px 432px 40px", display: "flex", flexDirection: "column" }}>
      <div style={{ flex: 1, backgroundColor: c.surface, border: `${c.borderW}px solid ${c.border}`, borderTop: `10px solid ${c.accent}`, borderRadius: c.radius, boxShadow: c.shadow, padding: "26px 28px 22px 28px", color: c.ink, display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 20, transform: `translateY(${(1 - enter) * 24}px)` }}>
        <div style={{ borderBottom: c.divider, paddingBottom: 14, display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
          <div>
            <EyebrowPill text={eyebrow} preset={motionPreset} c={c} />
            <div style={{ fontFamily: c.headFont, fontSize: 44, fontWeight: 900, lineHeight: 1.06, marginTop: 10 }}>{title}</div>
          </div>
          <span style={{ fontFamily: MONO, fontSize: 13.5, fontWeight: 800, color: c.muted, marginTop: 6 }}>KEY METRICS</span>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: safe.length === 1 ? "1fr" : "1fr 1fr", gap: 18, alignItems: "stretch" }}>
          {safe.map((it, idx) => {
            const p = spring({ frame: Math.max(0, frame - (5 + idx * 8)), fps, config: { damping: 13, stiffness: 185 } });
            const spanFull = safe.length === 3 && idx === 0;
            const col = idx % 2 === 0 ? c.accent : c.secondary;
            const { num } = parseNumberFromText(it.value);
            const frac = num !== null ? Math.max(0.22, Math.min(0.95, it.value.includes("%") ? (num <= 15 ? num / 10 : num / 100) : 0.72)) : 0.65;
            const ev = evolvePath(Math.max(0.01, Math.min(1, frac * Math.min(1, p))), ringD);
            return (
              <div key={idx} style={{ gridColumn: spanFull ? "1 / -1" : undefined, backgroundColor: c.surfaceAlt, border: `2.5px solid ${idx === 0 ? c.accent : c.border}`, borderTop: `7px solid ${col}`, borderRadius: c.isLight ? 4 : 18, padding: "26px 22px", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", textAlign: "center", gap: 10, transform: `translateY(${(1 - p) * 24}px) scale(${0.93 + p * 0.07})`, opacity: Math.min(1, p * 1.6) }}>
                <div style={{ position: "relative", width: 128, height: 128, display: "flex", alignItems: "center", justifyContent: "center" }}>
                  <svg width={128} height={128} viewBox="0 0 128 128" style={{ position: "absolute", inset: 0 }}>
                    <path d={ringD} fill="none" stroke={c.trackBg} strokeWidth={10} />
                    <path d={ringD} fill="none" stroke={col} strokeWidth={10} strokeLinecap="round" strokeDasharray={ev.strokeDasharray} strokeDashoffset={ev.strokeDashoffset} />
                  </svg>
                  <div style={{ fontFamily: SANS, fontSize: it.value.length > 6 ? 26 : 34, fontWeight: 900, color: col }}>{it.value}</div>
                </div>
                <div style={{ fontFamily: MONO, fontSize: 17, fontWeight: 900, color: c.ink, letterSpacing: "0.08em", marginTop: 4 }}>{it.label}</div>
              </div>
            );
          })}
        </div>

        {src ? (
          <div style={{ flex: 1, minHeight: 220, borderRadius: c.isLight ? 4 : 16, border: `2px solid ${c.border}`, overflow: "hidden", position: "relative" }}>
            <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 35%", transform: `scale(${zoom})`, filter: c.isLight ? "grayscale(30%) contrast(1.06)" : "contrast(1.06)" }} />
          </div>
        ) : (
          <div style={{ fontFamily: MONO, fontSize: 14, fontWeight: 700, color: c.muted, textAlign: "right", borderTop: c.divider, paddingTop: 12 }}>
            {sourceCredit ? `SOURCE: ${sourceCredit.toUpperCase()}` : "VERIFIED DATA"}
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};