import React, { useEffect, useMemo, useState } from "react";
import { AbsoluteFill, continueRender, delayRender, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Lottie, type LottieAnimationData } from "@remotion/lottie";
import { evolvePath } from "@remotion/paths";
import { noise2D } from "@remotion/noise";
import * as LucideIcons from "lucide-react";
import type { SceneThemeTokens } from "./UniversalDataScenes";

export interface MotionPreset {
  id: string;
  scenario: string;
  label: string;
  icon: string;
  engine: string;
  ambient: string;
  transition: string;
  lottie_file?: string;
}

const _lottieMemoryCache = new Map<string, LottieAnimationData>();
const _lottiePendingCache = new Map<string, Promise<LottieAnimationData | null>>();

function loadOfflineLottie(relPath: string): Promise<LottieAnimationData | null> {
  const clean = String(relPath || "").trim().replace(/^\/+/, "");
  if (!clean) return Promise.resolve(null);
  const hit = _lottieMemoryCache.get(clean);
  if (hit) return Promise.resolve(hit);
  const pending = _lottiePendingCache.get(clean);
  if (pending) return pending;

  const p = fetch(staticFile(clean))
    .then((res) => (res.ok ? res.json() : null))
    .then((json) => {
      if (json && typeof json === "object" && "op" in json && "fr" in json) {
        const data = json as LottieAnimationData;
        _lottieMemoryCache.set(clean, data);
        return data;
      }
      return null;
    })
    .catch(() => null);
  _lottiePendingCache.set(clean, p);
  return p;
}

export const ScenarioLottieAsset: React.FC<{
  lottieFile?: string;
  size?: number;
  fallbackIcon?: string;
  fallbackEngine?: string;
  fallbackColor?: string;
  style?: React.CSSProperties;
}> = ({
  lottieFile,
  size = 42,
  fallbackIcon,
  fallbackEngine = "pulse_ring",
  fallbackColor = "#FFFFFF",
  style,
}) => {
  const clean = String(lottieFile || "").trim().replace(/^\/+/, "");
  const [animData, setAnimData] = useState<LottieAnimationData | null>(() =>
    clean ? _lottieMemoryCache.get(clean) || null : null
  );

  useEffect(() => {
    if (!clean) {
      setAnimData(null);
      return;
    }
    const cached = _lottieMemoryCache.get(clean);
    if (cached) {
      setAnimData(cached);
      return;
    }
    let active = true;
    let released = false;
    const handle = delayRender(`Loading offline Lottie: ${clean}`);
    const release = () => {
      if (!released) {
        released = true;
        continueRender(handle);
      }
    };
    loadOfflineLottie(clean)
      .then((data) => {
        if (active && data) {
          setAnimData(data);
        }
      })
      .finally(release);
    return () => {
      active = false;
      release();
    };
  }, [clean]);

  if (!animData) {
    return fallbackIcon ? (
      <ScenarioInlineIcon icon={fallbackIcon} engine={fallbackEngine} color={fallbackColor} size={Math.round(size * 0.6)} />
    ) : null;
  }

  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        justifyContent: "center",
        width: size,
        height: size,
        flexShrink: 0,
        ...style,
      }}
    >
      <Lottie
        animationData={animData}
        loop
        playbackRate={1}
        style={{ width: size, height: size }}
      />
    </span>
  );
};

const CLAMP = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };

function getLucideIcon(name?: string): React.ComponentType<{ size?: number; color?: string; strokeWidth?: number }> {
  const dict = LucideIcons as unknown as Record<string, React.ComponentType<{ size?: number; color?: string; strokeWidth?: number }>>;
  return (name && dict[name]) || dict.Sparkles || (() => null);
}

/* ============================================================================
 * 1. ScenarioInlineIcon — Lives inside eyebrow pills & floating callout chips
 *    (Zero overlap with DynamicTopHeader!)
 * ============================================================================ */
export const ScenarioInlineIcon: React.FC<{
  icon?: string;
  engine?: string;
  color?: string;
  size?: number;
  delay?: number;
}> = ({ icon = "Sparkles", engine = "pulse_ring", color = "#FFFFFF", size = 18, delay = 0 }) => {
  const frame = Math.max(0, useCurrentFrame() - delay);
  const { fps } = useVideoConfig();
  const IconComp = useMemo(() => getLucideIcon(icon), [icon]);
  const pop = spring({ frame, fps, config: { damping: 12, stiffness: 230 } });

  let tx = 0;
  let ty = 0;
  let rot = 0;
  let sc = 0.65 + pop * 0.35;

  if (engine === "arrow_surge") {
    tx = (1 - pop) * -6;
    ty = (1 - pop) * 6 + Math.sin(frame / 7) * -1.8;
  } else if (engine === "shake_alert") {
    const decay = Math.max(0, 1 - frame / 30);
    rot = Math.sin(frame * 2.1) * 14 * decay;
  } else if (engine === "orbit_spin") {
    rot = (frame * 3.5) % 360;
  } else if (engine === "pulse_ring" || engine === "spark_burst") {
    sc = (0.7 + pop * 0.3) * (1 + Math.sin(frame / 6) * 0.12);
  } else if (engine === "waveform") {
    ty = Math.sin(frame / 5) * -2.2;
  } else if (engine === "stamp_slam") {
    sc = interpolate(pop, [0, 1], [1.7, 1], CLAMP);
  }

  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        justifyContent: "center",
        transform: `translate(${tx}px, ${ty}px) scale(${sc}) rotate(${rot}deg)`,
        flexShrink: 0,
      }}
    >
      <IconComp size={size} color={color} strokeWidth={2.6} />
    </span>
  );
};

/* ============================================================================
 * 2. BeatAmbientMotionLayer — Rich procedural 2D motion behind stage cards
 * ============================================================================ */
export const BeatAmbientMotionLayer: React.FC<{
  preset: MotionPreset;
  theme: SceneThemeTokens;
  durationFrames: number;
}> = ({ preset, theme, durationFrames }) => {
  const frame = useCurrentFrame();
  const dur = Math.max(30, durationFrames || 90);
  const isLight = Boolean(theme.isLight);
  const stroke = isLight ? "#0F172A" : theme.accent || "#10B981";
  const sec = isLight ? "#B91C1C" : theme.secondary || "#38BDF8";
  const op = isLight ? 0.095 : 0.20;
  const ambient = preset.ambient || "dot_matrix";
  const prog = interpolate(frame, [0, dur], [0, 1], CLAMP);

  if (ambient === "rising_bars" || ambient === "falling_grid") {
    const dir = ambient === "rising_bars" ? 1 : -1;
    return (
      <AbsoluteFill style={{ pointerEvents: "none", overflow: "hidden", opacity: op }}>
        <svg width={1080} height={1920} viewBox="0 0 1080 1920">
          {Array.from({ length: 14 }, (_, i) => {
            const x = 18 + i * 76;
            const n = (noise2D("bar", i * 0.38, frame * 0.03) + 1) * 0.5;
            const h = 180 + n * 480;
            const y = dir > 0 ? 1920 - h : 0;
            return <rect key={i} x={x} y={y} width={40} height={h} rx={4} fill={i % 3 === 0 ? sec : stroke} />;
          })}
        </svg>
      </AbsoluteFill>
    );
  }

  if (ambient === "radar_grid" || ambient === "scan_rings" || ambient === "star_orbit") {
    const rot = (frame * 2.4) % 360;
    const scanY = (frame * 12) % 1920;
    return (
      <AbsoluteFill style={{ pointerEvents: "none", overflow: "hidden", opacity: op }}>
        <svg width={1080} height={1920} viewBox="0 0 1080 1920">
          {[220, 420, 640, 860, 1060].map((r, idx) => (
            <circle key={r} cx={540} cy={880} r={r} fill="none" stroke={idx % 2 === 0 ? stroke : sec} strokeWidth={1.6} strokeDasharray="10 12" />
          ))}
          <g transform={`translate(540, 880) rotate(${rot})`}>
            <line x1={0} y1={0} x2={0} y2={-960} stroke={sec} strokeWidth={3} />
            <circle cx={0} cy={-640} r={8} fill={stroke} />
          </g>
          <line x1={0} y1={scanY} x2={1080} y2={scanY} stroke={stroke} strokeWidth={2} opacity={0.5} />
        </svg>
      </AbsoluteFill>
    );
  }

  if (ambient === "spark_lines" || ambient === "pulse_wave" || ambient === "heat_waves") {
    const buildWave = (seed: string, yBase: number, amp: number) => {
      const pts: string[] = [];
      for (let i = 0; i <= 26; i++) {
        const x = (i / 26) * 1080;
        const y = yBase + noise2D(seed, i * 0.32 + frame * 0.032, 0.5) * amp;
        pts.push(`${i === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`);
      }
      return pts.join(" ");
    };
    const d1 = buildWave("w1", 260, 110);
    const d2 = buildWave("w2", 1620, 140);
    const ev = evolvePath(Math.max(0.05, Math.min(1, 0.3 + prog * 0.7)), d1);
    return (
      <AbsoluteFill style={{ pointerEvents: "none", overflow: "hidden", opacity: op * 1.2 }}>
        <svg width={1080} height={1920} viewBox="0 0 1080 1920">
          <path d={d1} fill="none" stroke={stroke} strokeWidth={3} strokeDasharray={ev.strokeDasharray} strokeDashoffset={ev.strokeDashoffset} />
          <path d={d2} fill="none" stroke={sec} strokeWidth={3} />
          <path d={d2} fill="none" stroke={stroke} strokeWidth={1.5} transform="translate(0, 38)" opacity={0.65} />
        </svg>
      </AbsoluteFill>
    );
  }

  if (ambient === "circuit_nodes" || ambient === "blueprint_grid") {
    return (
      <AbsoluteFill style={{ pointerEvents: "none", overflow: "hidden", opacity: op }}>
        <svg width={1080} height={1920} viewBox="0 0 1080 1920">
          {Array.from({ length: 14 }, (_, i) => (
            <line key={`h${i}`} x1={0} y1={i * 140} x2={1080} y2={i * 140} stroke={stroke} strokeWidth={1} />
          ))}
          {Array.from({ length: 8 }, (_, i) => (
            <line key={`v${i}`} x1={i * 140} y1={0} x2={i * 140} y2={1920} stroke={stroke} strokeWidth={1} />
          ))}
          {Array.from({ length: 10 }, (_, i) => {
            const x = ((i * 280 + frame * 3) % 1080);
            const y = 140 * ((i % 12) + 1);
            return <circle key={`p${i}`} cx={x} cy={y} r={5} fill={i % 2 === 0 ? sec : stroke} />;
          })}
        </svg>
      </AbsoluteFill>
    );
  }

  return (
    <AbsoluteFill style={{ pointerEvents: "none", overflow: "hidden", opacity: op }}>
      <svg width={1080} height={1920} viewBox="0 0 1080 1920">
        {Array.from({ length: 32 }, (_, i) => {
          const col = i % 4;
          const row = Math.floor(i / 4);
          const bx = 110 + col * 285;
          const by = 120 + row * 235;
          const dx = noise2D("nx", i, frame * 0.018) * 34;
          const dy = noise2D("ny", i, frame * 0.018) * 34;
          return <circle key={i} cx={bx + dx} cy={by + dy} r={i % 3 === 0 ? 5.5 : 3} fill={i % 4 === 0 ? sec : stroke} />;
        })}
      </svg>
    </AbsoluteFill>
  );
};

/* Kept as harmless no-op export so legacy imports never break */
export const ScenarioMotionBadge: React.FC<{
  preset: MotionPreset;
  theme: SceneThemeTokens;
  durationFrames: number;
  isMap?: boolean;
}> = () => null;

/* ============================================================================
 * 3. BeatTransitionOverlay — 12 Frame-Synced Beat Entrance Transitions (0..13f)
 * ============================================================================ */
export const BeatTransitionOverlay: React.FC<{
  preset: MotionPreset;
  theme: SceneThemeTokens;
  durationFrames: number;
}> = ({ preset, theme }) => {
  const frame = useCurrentFrame();
  const total = 13;
  if (frame >= total) return null;

  const t = interpolate(frame, [0, total], [0, 1], CLAMP);
  const ease = 1 - Math.pow(1 - t, 3);
  const isLight = Boolean(theme.isLight);
  const c1 = isLight ? "#0F172A" : theme.accent || "#10B981";
  const c2 = isLight ? "#EDE4D3" : "#040812";
  const tr = preset.transition || "wipe_right";

  const base: React.CSSProperties = { position: "absolute", inset: 0, pointerEvents: "none", zIndex: 86, overflow: "hidden" };

  if (tr === "wipe_right" || tr === "wipe_left") {
    const dir = tr === "wipe_right" ? 1 : -1;
    const x = dir * ease * 1080;
    return (
      <div style={base}>
        <div style={{ position: "absolute", inset: 0, backgroundColor: c2, transform: `translateX(${x}px)` }} />
        <div style={{ position: "absolute", top: 0, bottom: 0, [dir > 0 ? "left" : "right"]: 0, width: 28, backgroundColor: c1, transform: `translateX(${x}px)` }} />
      </div>
    );
  }
  if (tr === "wipe_up" || tr === "wipe_down") {
    const dir = tr === "wipe_down" ? 1 : -1;
    const y = dir * ease * 1920;
    return (
      <div style={base}>
        <div style={{ position: "absolute", inset: 0, backgroundColor: c2, transform: `translateY(${y}px)` }} />
        <div style={{ position: "absolute", left: 0, right: 0, [dir > 0 ? "top" : "bottom"]: 0, height: 28, backgroundColor: c1, transform: `translateY(${y}px)` }} />
      </div>
    );
  }
  if (tr === "shutter_h") {
    const h = (1 - ease) * 960;
    return (
      <div style={base}>
        <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: h, backgroundColor: c2, borderBottom: `6px solid ${c1}` }} />
        <div style={{ position: "absolute", bottom: 0, left: 0, right: 0, height: h, backgroundColor: c2, borderTop: `6px solid ${c1}` }} />
      </div>
    );
  }
  if (tr === "shutter_v") {
    const w = (1 - ease) * 540;
    return (
      <div style={base}>
        <div style={{ position: "absolute", top: 0, bottom: 0, left: 0, width: w, backgroundColor: c2, borderRight: `6px solid ${c1}` }} />
        <div style={{ position: "absolute", top: 0, bottom: 0, right: 0, width: w, backgroundColor: c2, borderLeft: `6px solid ${c1}` }} />
      </div>
    );
  }
  if (tr === "blinds") {
    const bands = 6;
    const bh = 1920 / bands;
    return (
      <div style={base}>
        {Array.from({ length: bands }, (_, i) => (
          <div key={i} style={{ position: "absolute", left: 0, right: 0, top: i * bh, height: bh * (1 - ease), backgroundColor: i % 2 === 0 ? c2 : c1, opacity: i % 2 === 0 ? 1 : 0.78 }} />
        ))}
      </div>
    );
  }
  if (tr === "iris_open" || tr === "diamond_wipe") {
    const r = ease * 1350;
    return (
      <div style={base}>
        <svg width={1080} height={1920} viewBox="0 0 1080 1920">
          <defs>
            <mask id={`iris-${preset.id}`}>
              <rect width={1080} height={1920} fill="white" />
              <circle cx={540} cy={900} r={r} fill="black" />
            </mask>
          </defs>
          <rect width={1080} height={1920} fill={c2} mask={`url(#iris-${preset.id})`} />
          <circle cx={540} cy={900} r={r} fill="none" stroke={c1} strokeWidth={12 * (1 - ease)} />
        </svg>
      </div>
    );
  }
  if (tr === "corner_fold") {
    const s = (1 - ease) * 140;
    return <div style={base}><div style={{ position: "absolute", inset: 0, backgroundColor: c2, clipPath: `polygon(${100 - s}% 0%, 100% 0%, 100% ${s}%)` }} /></div>;
  }
  if (tr === "diagonal_slash") {
    const x = ease * 1650;
    return <div style={base}><div style={{ position: "absolute", top: -300, bottom: -300, left: -200, width: 1500, backgroundColor: c2, borderLeft: `22px solid ${c1}`, transform: `translateX(${x}px) skewX(-16deg)` }} /></div>;
  }
  return <div style={{ ...base, backgroundColor: isLight ? "#FAF6EC" : c1, opacity: (1 - ease) * 0.65 }} />;
};