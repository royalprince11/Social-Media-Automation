import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Audio,
  Easing,
  Img,
  Sequence,
  Video,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { geoMercator, geoPath } from "d3-geo";
import { feature } from "topojson-client";
import { WORLD_ATLAS_110M } from "./worldAtlasData";
import { FONT_DISPLAY, FONT_UI, SAFE_ZONES, V3Palette, resolvePalette } from "./theme";
import { V3Beat, V3CaptionSegment, V3SceneSpec } from "./types";

const resolveMediaSrc = (raw?: string): string => {
  const s = (raw || "").trim();
  if (!s) return "";
  if (/^(https?:|data:|blob:)/i.test(s)) return s;
  return staticFile(s.replace(/^\/+/, ""));
};

// Global coordinates [lon, lat] for D3-Geo Tactical Map
const GEO_COORDS: Record<string, [number, number]> = {
  INDIA: [78.96, 21.5],
  "NEW DELHI": [77.21, 28.61],
  MUMBAI: [72.88, 19.08],
  BENGALURU: [77.59, 12.97],
  JAPAN: [138.25, 36.2],
  TOKYO: [139.69, 35.69],
  CHINA: [104.2, 35.86],
  BEIJING: [116.4, 39.9],
  TAIWAN: [121.0, 23.7],
  PAKISTAN: [69.35, 30.37],
  SINGAPORE: [103.82, 1.35],
  "SOUTH KOREA": [127.77, 35.91],
  USA: [-95.7, 37.1],
  WASHINGTON: [-77.03, 38.9],
  "SILICON VALLEY": [-122.08, 37.38],
  UK: [-2.0, 54.0],
  EUROPE: [10.2, 50.1],
  RUSSIA: [90.0, 61.5],
  IRAN: [53.69, 32.43],
  HORMUZ: [56.25, 26.56],
  "STRAIT OF HORMUZ": [56.25, 26.56],
  UAE: [53.85, 23.42],
  "SAUDI ARABIA": [45.08, 23.88],
  ISRAEL: [34.85, 31.05],
  AUSTRALIA: [133.77, -25.27],
  "INDO-PACIFIC": [112.0, 14.0],
  GLOBAL: [20.0, 20.0],
};

const lookupLonLat = (name?: string, fallback: [number, number] = [78.96, 21.5]): [number, number] => {
  const k = (name || "").trim().toUpperCase();
  if (GEO_COORDS[k]) return GEO_COORDS[k];
  for (const [key, val] of Object.entries(GEO_COORDS)) {
    if (k.includes(key) || key.includes(k)) return val;
  }
  return fallback;
};

// ---------------------------------------------------------------------------
// Ambient Obsidian Studio Backdrop (Shared across Coded Graphics for Cohesion)
// ---------------------------------------------------------------------------
const ObsidianBackdrop: React.FC<{ palette: V3Palette }> = ({ palette }) => {
  return (
    <AbsoluteFill style={{ backgroundColor: palette.bgDeep }}>
      {/* Soft Radial Studio Keylight */}
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle at 50% 34%, ${palette.accentSoft} 0%, rgba(6,11,20,0) 64%)`,
        }}
      />
      {/* Ultra-Subtle Architectural Grid (4% Opacity — Never Clutters Text) */}
      <AbsoluteFill
        style={{
          backgroundImage:
            "linear-gradient(rgba(255,255,255,0.035) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.035) 1px, transparent 1px)",
          backgroundSize: "64px 64px",
        }}
      />
      {/* Soft Edge Vignette */}
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse at center, rgba(0,0,0,0) 52%, rgba(2,5,12,0.78) 100%)",
        }}
      />
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// MODULE 1: REAL MEDIA STAGE (Full-Bleed Crisp Photo / HD Video + Lower Third)
// ---------------------------------------------------------------------------
const RealMediaStage: React.FC<{ beat: V3Beat; palette: V3Palette; isHook: boolean }> = ({
  beat,
  palette,
  isHook,
}) => {
  const frame = useCurrentFrame();
  const dur = Math.max(20, beat.duration_frames || 90);
  const vidSrc = resolveMediaSrc(beat.video_url);
  const imgSrc = resolveMediaSrc(beat.image_url);

  const driftScale = isHook
    ? interpolate(frame, [0, dur], [1.08, 1.01], {
        extrapolateRight: "clamp",
        easing: Easing.out(Easing.cubic),
      })
    : interpolate(frame, [0, dur], [1.01, 1.07], {
        extrapolateRight: "clamp",
        easing: Easing.out(Easing.quad),
      });

  return (
    <AbsoluteFill style={{ backgroundColor: palette.bgDeep }}>
      {vidSrc ? (
        <Video
          src={vidSrc}
          muted
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${driftScale})`,
            filter: "contrast(1.06) saturate(1.06)",
          }}
        />
      ) : imgSrc ? (
        <Img
          src={imgSrc}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${driftScale})`,
            filter: "contrast(1.06) saturate(1.05)",
          }}
        />
      ) : (
        <ObsidianBackdrop palette={palette} />
      )}

      {/* Editorial Top + Bottom Gradient Scrim (Guarantees 100% Text Readability) */}
      <AbsoluteFill
        style={{
          background: isHook
            ? "linear-gradient(180deg, rgba(4,7,14,0.82) 0%, rgba(4,7,14,0.18) 30%, rgba(4,7,14,0.12) 64%, rgba(4,7,14,0.92) 100%)"
            : "linear-gradient(180deg, rgba(4,7,14,0.52) 0%, rgba(4,7,14,0.06) 24%, rgba(4,7,14,0.10) 64%, rgba(4,7,14,0.92) 100%)",
        }}
      />

      {/* Minimalist Lower-Third Tag + Source Credit */}
      {(beat.lower_third_tag || beat.source_credit) && (
        <div
          style={{
            position: "absolute",
            left: SAFE_ZONES.SIDE_PAD,
            top: SAFE_ZONES.LOWER_THIRD_Y,
            display: "flex",
            alignItems: "center",
            gap: 14,
            opacity: interpolate(frame, [4, 14], [0, 1], { extrapolateRight: "clamp" }),
            transform: `translateY(${interpolate(frame, [4, 14], [14, 0], { extrapolateRight: "clamp" })}px)`,
          }}
        >
          {beat.lower_third_tag && (
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: 10,
                backgroundColor: "rgba(8, 13, 24, 0.86)",
                border: `1.5px solid ${palette.glassBorder}`,
                borderLeft: `5px solid ${palette.accent}`,
                borderRadius: 10,
                padding: "10px 18px",
                boxShadow: "0 12px 32px rgba(0,0,0,0.55)",
              }}
            >
              <span
                style={{
                  fontFamily: FONT_UI,
                  fontWeight: 800,
                  fontSize: 22,
                  letterSpacing: 1.4,
                  color: palette.inkPrimary,
                  textTransform: "uppercase",
                }}
              >
                {beat.lower_third_tag}
              </span>
            </div>
          )}
          {beat.source_credit && (
            <span
              style={{
                fontFamily: FONT_UI,
                fontWeight: 600,
                fontSize: 19,
                letterSpacing: 0.8,
                color: "rgba(226, 232, 240, 0.78)",
                textTransform: "uppercase",
                textShadow: "0 2px 10px rgba(0,0,0,0.8)",
              }}
            >
              SOURCE: {beat.source_credit}
            </span>
          )}
        </div>
      )}
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// MODULE 2: BROADCAST DATA GRAPHIC (Obsidian Glass — stat_focus / leaderboard / bar_compare / trend_line)
// ---------------------------------------------------------------------------
const DataGraphicStage: React.FC<{ beat: V3Beat; palette: V3Palette }> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dg = beat.data_graphic || {};
  const ctype = dg.chart_type || ((dg.points || []).length >= 2 ? "bar_compare" : "stat_focus");
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 160, mass: 0.7 } });
  const title = (dg.title || "VERIFIED DATA").toUpperCase();
  const eyebrow = (dg.eyebrow || beat.source_credit || "DATA INTELLIGENCE").toUpperCase();
  const points = (dg.points || []).slice(0, 5);

  return (
    <AbsoluteFill>
      <ObsidianBackdrop palette={palette} />
      <div
        style={{
          position: "absolute",
          top: SAFE_ZONES.STAGE_TOP,
          bottom: 1920 - SAFE_ZONES.STAGE_BOTTOM,
          left: SAFE_ZONES.SIDE_PAD,
          right: SAFE_ZONES.SIDE_PAD,
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          transform: `translateY(${(1 - enter) * 32}px)`,
          opacity: enter,
        }}
      >
        {/* Unified Eyebrow + Display Header */}
        <div style={{ marginBottom: 34, textAlign: ctype === "stat_focus" ? "center" : "left" }}>
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 10,
              padding: "8px 18px",
              borderRadius: 999,
              backgroundColor: palette.accentSoft,
              border: `1.5px solid ${palette.glassBorder}`,
              marginBottom: 18,
            }}
          >
            <div style={{ width: 9, height: 9, borderRadius: 99, backgroundColor: palette.accent }} />
            <span
              style={{
                fontFamily: FONT_UI,
                fontWeight: 800,
                fontSize: 20,
                letterSpacing: 2,
                color: palette.accent,
              }}
            >
              {eyebrow}
            </span>
          </div>
          <div
            style={{
              fontFamily: FONT_DISPLAY,
              fontSize: 64,
              lineHeight: 1.06,
              letterSpacing: 1.2,
              color: palette.inkPrimary,
            }}
          >
            {title}
          </div>
        </div>

        {/* SUB-FORMAT A: STAT FOCUS (Monumental Single Verified Metric + Halo Arc) */}
        {ctype === "stat_focus" && (
          <div
            style={{
              backgroundColor: palette.glassFill,
              border: `1.5px solid ${palette.glassBorder}`,
              borderRadius: 34,
              padding: "64px 42px",
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              boxShadow: `0 28px 80px rgba(0,0,0,0.65), inset 0 1px 0 rgba(255,255,255,0.08)`,
            }}
          >
            {(() => {
              const pStr = String(dg.primary_value || "14.04%");
              const pctM = pStr.match(/(\d+(?:\.\d+)?)\s*%/);
              const arcFrac = pctM ? Math.max(0.18, Math.min(0.92, parseFloat(pctM[1]) / 100)) : 0.72;
              const circ = 1345;
              const targetOff = Math.round(circ * (1 - arcFrac));
              const fSize = pStr.length >= 7 ? 78 : pStr.length >= 5 ? 92 : 114;
              return (
            <div style={{ position: "relative", width: 480, height: 480, display: "flex", alignItems: "center", justifyContent: "center" }}>
              <svg width={480} height={480} style={{ position: "absolute", top: 0, left: 0, transform: "rotate(-90deg)" }}>
                <circle cx={240} cy={240} r={214} fill="none" stroke="rgba(255,255,255,0.09)" strokeWidth={16} />
                <circle
                  cx={240}
                  cy={240}
                  r={214}
                  fill="none"
                  stroke={palette.accent}
                  strokeWidth={16}
                  strokeLinecap="round"
                  strokeDasharray={circ}
                  strokeDashoffset={interpolate(frame, [4, 34], [circ, targetOff], {
                    extrapolateLeft: "clamp",
                    extrapolateRight: "clamp",
                    easing: Easing.out(Easing.cubic),
                  })}
                />
              </svg>
              <div style={{ textAlign: "center", padding: "0 52px" }}>
                <div
                  style={{
                    fontFamily: FONT_DISPLAY,
                    fontSize: fSize,
                    lineHeight: 1,
                    color: palette.inkPrimary,
                    textShadow: `0 0 36px ${palette.accentGlow}`,
                  }}
                >
                  {dg.primary_value || "14.04%"}
                </div>
                <div
                  style={{
                    marginTop: 14,
                    fontFamily: FONT_UI,
                    fontWeight: 700,
                    fontSize: 22,
                    letterSpacing: 1.5,
                    color: palette.accent,
                    textTransform: "uppercase",
                  }}
                >
                  {(dg.primary_label || "VERIFIED STAKE").slice(0, 26)}
                </div>
              </div>
            </div>
              );
            })()}
            {dg.sub_badge && (
              <div
                style={{
                  marginTop: 34,
                  padding: "14px 30px",
                  borderRadius: 16,
                  backgroundColor: "rgba(255,255,255,0.06)",
                  border: "1px solid rgba(255,255,255,0.14)",
                  fontFamily: FONT_UI,
                  fontWeight: 800,
                  fontSize: 26,
                  letterSpacing: 1.2,
                  color: palette.secondary,
                }}
              >
                {dg.sub_badge}
              </div>
            )}
          </div>
        )}

        {/* SUB-FORMAT B: LEADERBOARD & BAR COMPARE (Obsidian Glass Proportional Bars) */}
        {(ctype === "leaderboard" || ctype === "bar_compare") && points.length > 0 && (
          <div
            style={{
              backgroundColor: palette.glassFill,
              border: `1.5px solid ${palette.glassBorder}`,
              borderRadius: 30,
              padding: "38px 36px",
              display: "flex",
              flexDirection: "column",
              gap: 28,
              boxShadow: "0 28px 80px rgba(0,0,0,0.65)",
            }}
          >
            {(() => {
              const maxVal = Math.max(...points.map((p) => Math.abs(Number(p.value) || 0)), 1);
              return points.map((pt, idx) => {
                const rowSpring = spring({
                  frame: Math.max(0, frame - idx * 5),
                  fps,
                  config: { damping: 16, stiffness: 150, mass: 0.7 },
                });
                const pct = Math.max(10, (Math.abs(Number(pt.value) || 0) / maxVal) * 100) * rowSpring;
                const isHi = Boolean(pt.highlight) || idx === 0;
                const barCol = isHi ? palette.accent : "rgba(148, 163, 184, 0.55)";
                return (
                  <div key={idx} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
                      <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
                        {ctype === "leaderboard" && (
                          <span
                            style={{
                              fontFamily: FONT_UI,
                              fontWeight: 800,
                              fontSize: 24,
                              color: isHi ? palette.accent : palette.inkMuted,
                              minWidth: 42,
                            }}
                          >
                            #{idx + 1}
                          </span>
                        )}
                        <span
                          style={{
                            fontFamily: FONT_UI,
                            fontWeight: 800,
                            fontSize: 30,
                            color: isHi ? palette.inkPrimary : "#CBD5E1",
                            letterSpacing: 0.6,
                          }}
                        >
                          {pt.label.toUpperCase()}
                        </span>
                      </div>
                      <span
                        style={{
                          fontFamily: FONT_DISPLAY,
                          fontSize: 40,
                          color: isHi ? palette.accent : palette.inkPrimary,
                          letterSpacing: 1,
                        }}
                      >
                        {pt.display || `${pt.value}${dg.unit || ""}`}
                      </span>
                    </div>
                    <div
                      style={{
                        width: "100%",
                        height: 22,
                        borderRadius: 12,
                        backgroundColor: "rgba(255,255,255,0.07)",
                        overflow: "hidden",
                      }}
                    >
                      <div
                        style={{
                          width: `${pct}%`,
                          height: "100%",
                          borderRadius: 12,
                          background: isHi
                            ? `linear-gradient(90deg, ${palette.accent} 0%, ${palette.secondary} 100%)`
                            : barCol,
                          boxShadow: isHi ? `0 0 22px ${palette.accentGlow}` : "none",
                        }}
                      />
                    </div>
                  </div>
                );
              });
            })()}
          </div>
        )}

        {/* SUB-FORMAT C: TREND LINE (Smooth Animated Obsidian Spline Chart) */}
        {ctype === "trend_line" && points.length >= 2 && (
          <div
            style={{
              backgroundColor: palette.glassFill,
              border: `1.5px solid ${palette.glassBorder}`,
              borderRadius: 30,
              padding: "42px 32px 34px",
              boxShadow: "0 28px 80px rgba(0,0,0,0.65)",
            }}
          >
            {(() => {
              const W = 890;
              const H = 460;
              const padX = 72;
              const padY = 64;
              const vals = points.map((p) => Number(p.value) || 0);
              const minV = Math.min(...vals) * 0.85;
              const maxV = Math.max(...vals, minV + 1);
              const coords = points.map((p, i) => ({
                x: padX + ((W - padX * 2) * i) / Math.max(1, points.length - 1),
                y: H - padY - ((Number(p.value) - minV) / (maxV - minV)) * (H - padY * 2),
                p,
              }));
              const lineD = coords.map((c, i) => `${i === 0 ? "M" : "L"} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(" ");
              const areaD = `${lineD} L ${coords[coords.length - 1].x.toFixed(1)} ${H - padY} L ${coords[0].x.toFixed(1)} ${H - padY} Z`;
              const drawProg = interpolate(frame, [4, 34], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

              return (
                <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", height: "auto" }}>
                  <defs>
                    <linearGradient id="v3AreaGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor={palette.accent} stopOpacity="0.38" />
                      <stop offset="100%" stopColor={palette.accent} stopOpacity="0.0" />
                    </linearGradient>
                  </defs>
                  {[0.25, 0.5, 0.75, 1].map((g, gi) => {
                    const gy = padY + (H - padY * 2) * g;
                    return <line key={gi} x1={padX} y1={gy} x2={W - padX} y2={gy} stroke="rgba(255,255,255,0.08)" strokeWidth={1.5} />;
                  })}
                  <path d={areaD} fill="url(#v3AreaGrad)" opacity={drawProg} />
                  <path
                    d={lineD}
                    fill="none"
                    stroke={palette.accent}
                    strokeWidth={7}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeDasharray={1800}
                    strokeDashoffset={1800 * (1 - drawProg)}
                  />
                  {coords.map((c, ci) => (
                    <g key={ci} opacity={interpolate(frame, [8 + ci * 5, 16 + ci * 5], [0, 1], { extrapolateRight: "clamp" })}>
                      <circle cx={c.x} cy={c.y} r={12} fill={ci === coords.length - 1 ? palette.secondary : palette.accent} stroke={palette.bgDeep} strokeWidth={4} />
                      <text x={c.x} y={c.y - 24} textAnchor="middle" fill={palette.inkPrimary} fontFamily={FONT_UI} fontWeight={800} fontSize={26}>
                        {c.p.display || `${c.p.value}${dg.unit || ""}`}
                      </text>
                      <text x={c.x} y={H - 18} textAnchor="middle" fill={palette.inkMuted} fontFamily={FONT_UI} fontWeight={700} fontSize={24}>
                        {c.p.label}
                      </text>
                    </g>
                  ))}
                </svg>
              );
            })()}
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// MODULE 3: MECHANISM DIAGRAM (Manim MP4 1:1 OR Crisp Dark-Glass 3-Step Vector Flow)
// ---------------------------------------------------------------------------
const MechanismStage: React.FC<{ beat: V3Beat; palette: V3Palette }> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const vidSrc = resolveMediaSrc(beat.video_url);

  if (vidSrc) {
    return (
      <AbsoluteFill style={{ backgroundColor: palette.bgDeep }}>
        <Video src={vidSrc} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        <AbsoluteFill
          style={{
            background: "linear-gradient(180deg, rgba(6,11,20,0) 74%, rgba(6,11,20,0.82) 100%)",
            pointerEvents: "none",
          }}
        />
      </AbsoluteFill>
    );
  }

  const md = beat.mechanism_diagram || {};
  const steps = (md.steps || []).slice(0, 3);
  const title = (md.title || "HOW IT WORKS").toUpperCase();
  const eyebrow = (md.eyebrow || "SYSTEM MECHANISM").toUpperCase();
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 165, mass: 0.7 } });

  return (
    <AbsoluteFill>
      <ObsidianBackdrop palette={palette} />
      <div
        style={{
          position: "absolute",
          top: SAFE_ZONES.STAGE_TOP,
          bottom: 1920 - SAFE_ZONES.STAGE_BOTTOM,
          left: SAFE_ZONES.SIDE_PAD,
          right: SAFE_ZONES.SIDE_PAD,
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          opacity: enter,
        }}
      >
        <div style={{ marginBottom: 42 }}>
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 10,
              padding: "8px 18px",
              borderRadius: 999,
              backgroundColor: palette.accentSoft,
              border: `1.5px solid ${palette.glassBorder}`,
              marginBottom: 16,
            }}
          >
            <span style={{ fontFamily: FONT_UI, fontWeight: 800, fontSize: 20, letterSpacing: 2, color: palette.accent }}>
              {eyebrow}
            </span>
          </div>
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: 64, lineHeight: 1.05, color: palette.inkPrimary }}>
            {title}
          </div>
        </div>

        <div style={{ display: "flex", flexDirection: "column", alignItems: "stretch" }}>
          {steps.map((st, idx) => {
            const stSpring = spring({
              frame: Math.max(0, frame - idx * 10),
              fps,
              config: { damping: 16, stiffness: 150, mass: 0.7 },
            });
            const isLast = idx === steps.length - 1;
            const edgeCol = isLast ? palette.secondary : palette.accent;
            return (
              <React.Fragment key={idx}>
                <div
                  style={{
                    backgroundColor: palette.glassFill,
                    border: `1.5px solid ${isLast ? "rgba(250, 204, 21, 0.45)" : palette.glassBorder}`,
                    borderLeft: `7px solid ${edgeCol}`,
                    borderRadius: 24,
                    padding: "30px 32px",
                    display: "flex",
                    alignItems: "center",
                    gap: 26,
                    opacity: stSpring,
                    transform: `translateY(${(1 - stSpring) * 26}px)`,
                    boxShadow: "0 20px 52px rgba(0,0,0,0.52)",
                  }}
                >
                  <div
                    style={{
                      width: 68,
                      height: 68,
                      borderRadius: 18,
                      backgroundColor: isLast ? "rgba(250,204,21,0.16)" : palette.accentSoft,
                      border: `1.5px solid ${edgeCol}`,
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      fontFamily: FONT_DISPLAY,
                      fontSize: 34,
                      color: edgeCol,
                      flexShrink: 0,
                    }}
                  >
                    0{idx + 1}
                  </div>
                  <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    <span
                      style={{
                        fontFamily: FONT_UI,
                        fontWeight: 800,
                        fontSize: 19,
                        letterSpacing: 1.8,
                        color: edgeCol,
                        textTransform: "uppercase",
                      }}
                    >
                      {st.tag}
                    </span>
                    <span
                      style={{
                        fontFamily: FONT_UI,
                        fontWeight: 800,
                        fontSize: 34,
                        color: palette.inkPrimary,
                        lineHeight: 1.15,
                      }}
                    >
                      {st.text}
                    </span>
                  </div>
                </div>
                {idx < steps.length - 1 && (
                  <div style={{ height: 44, display: "flex", justifyContent: "center", alignItems: "center" }}>
                    <div
                      style={{
                        width: 4,
                        height: `${36 * stSpring}px`,
                        background: `linear-gradient(180deg, ${palette.accent} 0%, ${palette.secondary} 100%)`,
                        borderRadius: 4,
                      }}
                    />
                  </div>
                )}
              </React.Fragment>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// MODULE 4: GLOWING TACTICAL GEO MAP (Real Natural Earth Borders + Curved Arc)
// ---------------------------------------------------------------------------
const GeoMapStage: React.FC<{ beat: V3Beat; palette: V3Palette }> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const fromName = (beat.map_from || "INDIA").toUpperCase();
  const toName = (beat.map_to || "HORMUZ").toUpperCase();
  const p1 = lookupLonLat(fromName, [78.96, 21.5]);
  const p2 = lookupLonLat(toName, [56.25, 26.56]);

  const mapData = useMemo(() => {
    const topo = WORLD_ATLAS_110M as unknown as Parameters<typeof feature>[0];
    const objs = (WORLD_ATLAS_110M as { objects: Record<string, Parameters<typeof feature>[1]> }).objects;
    const fc = feature(topo, objs.countries) as unknown as { features: Array<{ id?: string | number; geometry: unknown }> };
    const midLon = (p1[0] + p2[0]) / 2;
    const midLat = Math.max(-35, Math.min(55, (p1[1] + p2[1]) / 2));
    const span = Math.max(Math.abs(p1[0] - p2[0]), Math.abs(p1[1] - p2[1]), 18);
    const scale = Math.max(320, Math.min(1350, 21500 / (span + 14)));
    const proj = geoMercator().center([midLon, midLat]).scale(scale).translate([540, 880]);
    const pathGen = geoPath().projection(proj);
    const paths = (fc.features || []).map((f, idx) => ({
      id: String(f.id ?? idx),
      d: pathGen(f as unknown as Parameters<typeof pathGen>[0]) || "",
    }));
    const xy1 = proj(p1) || [400, 880];
    const xy2 = proj(p2) || [680, 820];
    return { paths, xy1, xy2 };
  }, [fromName, toName]);

  const arcProg = interpolate(frame, [6, 40], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });
  const zoom = interpolate(frame, [0, 110], [1.0, 1.07], { extrapolateRight: "clamp" });

  const [x1, y1] = mapData.xy1;
  const [x2, y2] = mapData.xy2;
  const cx = (x1 + x2) / 2;
  const cy = Math.min(y1, y2) - Math.max(95, Math.abs(x2 - x1) * 0.28);
  const arcD = `M ${x1} ${y1} Q ${cx} ${cy} ${x2} ${y2}`;

  return (
    <AbsoluteFill style={{ backgroundColor: "#040812" }}>
      <svg width={1080} height={1920} style={{ transform: `scale(${zoom})`, transformOrigin: "540px 880px" }}>
        {mapData.paths.map((c) => (
          <path key={c.id} d={c.d} fill="#172844" stroke="#315282" strokeWidth={1.4} />
        ))}
        {/* Glowing Route Halo + Core Arc */}
        <path d={arcD} fill="none" stroke={palette.accent} strokeWidth={12} opacity={0.25} strokeDasharray={1400} strokeDashoffset={1400 * (1 - arcProg)} />
        <path d={arcD} fill="none" stroke={palette.accent} strokeWidth={4.5} strokeLinecap="round" strokeDasharray={1400} strokeDashoffset={1400 * (1 - arcProg)} />
        {/* Pulsing Origin & Destination Beacons */}
        {[
          { xy: [x1, y1], lbl: fromName, col: palette.accent },
          { xy: [x2, y2], lbl: toName, col: palette.secondary },
        ].map((pt, idx) => (
          <g key={idx}>
            <circle cx={pt.xy[0]} cy={pt.xy[1]} r={24 + (frame % 24) * 0.6} fill="none" stroke={pt.col} strokeWidth={2} opacity={0.55 - (frame % 24) * 0.02} />
            <circle cx={pt.xy[0]} cy={pt.xy[1]} r={10} fill={pt.col} stroke="#040812" strokeWidth={3} />
            <rect x={pt.xy[0] - 86} y={idx === 0 ? pt.xy[1] + 24 : pt.xy[1] - 64} width={172} height={38} rx={10} fill="rgba(6,11,20,0.92)" stroke={pt.col} strokeWidth={1.5} />
            <text x={pt.xy[0]} y={idx === 0 ? pt.xy[1] + 50 : pt.xy[1] - 38} textAnchor="middle" fill="#F8FAFC" fontFamily={FONT_UI} fontWeight={800} fontSize={20}>
              {pt.lbl.slice(0, 12)}
            </text>
          </g>
        ))}
      </svg>

      {/* Top Tactical Header Pill */}
      <div
        style={{
          position: "absolute",
          top: SAFE_ZONES.STAGE_TOP,
          left: SAFE_ZONES.SIDE_PAD,
          right: SAFE_ZONES.SIDE_PAD,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          backgroundColor: palette.glassFill,
          border: `1.5px solid ${palette.glassBorder}`,
          borderRadius: 20,
          padding: "20px 28px",
        }}
      >
        <div>
          <div style={{ fontFamily: FONT_UI, fontWeight: 800, fontSize: 18, letterSpacing: 2, color: palette.accent }}>
            GEOPOLITICAL CORRIDOR
          </div>
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: 44, color: palette.inkPrimary, letterSpacing: 1 }}>
            {beat.map_label || `${fromName} → ${toName}`}
          </div>
        </div>
      </div>

      <AbsoluteFill
        style={{
          background: "linear-gradient(180deg, rgba(4,8,18,0.65) 0%, rgba(4,8,18,0) 20%, rgba(4,8,18,0) 74%, rgba(4,8,18,0.92) 100%)",
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// MODULE 5: PURPOSEFUL HERO 3D (Uncropped 1:1 Blender 5.3.1 Studio Clip)
// ---------------------------------------------------------------------------
const Hero3DStage: React.FC<{ beat: V3Beat; palette: V3Palette }> = ({ beat, palette }) => {
  const vidSrc = resolveMediaSrc(beat.video_url);
  if (!vidSrc) {
    return <RealMediaStage beat={beat} palette={palette} isHook={false} />;
  }
  return (
    <AbsoluteFill style={{ backgroundColor: palette.bgDeep }}>
      <Video src={vidSrc} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
      <AbsoluteFill
        style={{
          background: "linear-gradient(180deg, rgba(4,7,14,0.18) 0%, rgba(4,7,14,0) 20%, rgba(4,7,14,0) 74%, rgba(4,7,14,0.88) 100%)",
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// MODULE 6: DARK EDITORIAL PRESS QUOTE (Zero Blinding White Screen!)
// ---------------------------------------------------------------------------
const EditorialQuoteStage: React.FC<{ beat: V3Beat; palette: V3Palette }> = ({ beat, palette }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const eq = beat.editorial_quote || {};
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 155, mass: 0.72 } });
  const publisher = (eq.publisher || beat.source_credit || "VERIFIED REPORT").toUpperCase();
  const headline = eq.headline || beat.caption_text;
  const highlight = (eq.highlight_phrase || "").trim();
  const hlSweep = interpolate(frame, [10, 32], [0, 100], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });

  const renderHeadline = () => {
    if (!highlight) return headline;
    const idx = headline.toLowerCase().indexOf(highlight.toLowerCase());
    if (idx < 0) return headline;
    const pre = headline.slice(0, idx);
    const mid = headline.slice(idx, idx + highlight.length);
    const post = headline.slice(idx + highlight.length);
    return (
      <>
        {pre}
        <span
          style={{
            position: "relative",
            display: "inline",
            color: palette.inkBadge,
            backgroundImage: `linear-gradient(90deg, ${palette.accent} ${hlSweep}%, transparent ${hlSweep}%)`,
            padding: "2px 10px",
            borderRadius: 8,
            boxDecorationBreak: "clone",
          }}
        >
          {mid}
        </span>
        {post}
      </>
    );
  };

  return (
    <AbsoluteFill>
      <ObsidianBackdrop palette={palette} />
      <div
        style={{
          position: "absolute",
          top: SAFE_ZONES.STAGE_TOP,
          bottom: 1920 - SAFE_ZONES.STAGE_BOTTOM,
          left: SAFE_ZONES.SIDE_PAD,
          right: SAFE_ZONES.SIDE_PAD,
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          opacity: enter,
          transform: `translateY(${(1 - enter) * 28}px) scale(${0.96 + 0.04 * enter})`,
        }}
      >
        <div
          style={{
            backgroundColor: palette.glassFill,
            border: `1.5px solid ${palette.glassBorder}`,
            borderTop: `6px solid ${palette.accent}`,
            borderRadius: 30,
            padding: "52px 46px",
            boxShadow: `0 34px 96px rgba(0,0,0,0.72), 0 0 42px ${palette.accentSoft}`,
          }}
        >
          {/* Publisher Masthead */}
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 34, paddingBottom: 22, borderBottom: "1px solid rgba(255,255,255,0.10)" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
              <div style={{ width: 12, height: 12, borderRadius: 99, backgroundColor: palette.accent, boxShadow: `0 0 14px ${palette.accent}` }} />
              <span style={{ fontFamily: FONT_UI, fontWeight: 800, fontSize: 26, letterSpacing: 2.5, color: palette.accent }}>
                {publisher}
              </span>
            </div>
            <span style={{ fontFamily: FONT_UI, fontWeight: 600, fontSize: 20, color: palette.inkMuted, letterSpacing: 1 }}>
              {eq.date_label || "VERIFIED REPORT"}
            </span>
          </div>

          {/* Crisp Editorial Headline with Animated Accent Sweep */}
          <div
            style={{
              fontFamily: FONT_UI,
              fontWeight: 800,
              fontSize: 48,
              lineHeight: 1.28,
              color: palette.inkPrimary,
              letterSpacing: -0.3,
            }}
          >
            “{renderHeadline()}”
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// TOP HOOK BANNER (Beat 1 Only — Strictly Locked Inside Top Safe Zone)
// ---------------------------------------------------------------------------
const HookBanner: React.FC<{ topText: string; accentText: string; palette: V3Palette }> = ({
  topText,
  accentText,
  palette,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 210, mass: 0.6 } });

  return (
    <div
      style={{
        position: "absolute",
        top: SAFE_ZONES.HOOK_TOP_Y,
        left: SAFE_ZONES.SIDE_PAD,
        right: SAFE_ZONES.SIDE_PAD,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 10,
        transform: `scale(${0.88 + 0.12 * pop}) translateY(${(1 - pop) * -18}px)`,
        opacity: pop,
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          fontFamily: FONT_DISPLAY,
          fontSize: 64,
          lineHeight: 1,
          letterSpacing: 1.8,
          color: "#FFFFFF",
          textTransform: "uppercase",
          textShadow: "0 6px 26px rgba(0,0,0,0.88)",
        }}
      >
        {topText}
      </div>
      <div
        style={{
          backgroundColor: palette.accent,
          color: palette.inkBadge,
          fontFamily: FONT_DISPLAY,
          fontSize: 56,
          lineHeight: 1,
          letterSpacing: 1.5,
          padding: "10px 26px",
          borderRadius: 14,
          textTransform: "uppercase",
          boxShadow: `0 12px 34px ${palette.accentGlow}`,
        }}
      >
        {accentText}
      </div>
    </div>
  );
};

// ---------------------------------------------------------------------------
// BOTTOM KINETIC KARAOKE CAPTIONS (Strictly Locked Inside Bottom Safe Zone)
// ---------------------------------------------------------------------------
const KineticCaptionBar: React.FC<{ captions: V3CaptionSegment[]; palette: V3Palette }> = ({
  captions,
  palette,
}) => {
  const frame = useCurrentFrame();
  const active = captions.find((c) => frame >= c.start_frame && frame < c.end_frame);
  if (!active || !active.text) return null;

  const words = active.text.trim().split(/\s+/);
  const segDur = Math.max(1, active.end_frame - active.start_frame);
  const rel = Math.max(0, frame - active.start_frame);
  const activeWordIdx = Math.min(words.length - 1, Math.floor((rel / segDur) * words.length));

  return (
    <div
      style={{
        position: "absolute",
        top: SAFE_ZONES.CAPTION_Y,
        left: 44,
        right: 44,
        display: "flex",
        justifyContent: "center",
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          display: "inline-flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "center",
          gap: "8px 14px",
          padding: "14px 28px",
          borderRadius: 20,
          backgroundColor: "rgba(5, 9, 18, 0.84)",
          border: "1px solid rgba(255,255,255,0.12)",
          boxShadow: "0 18px 46px rgba(0,0,0,0.72)",
        }}
      >
        {words.map((w, wi) => {
          const isCur = wi === activeWordIdx;
          return (
            <span
              key={wi}
              style={{
                fontFamily: FONT_UI,
                fontWeight: 900,
                fontSize: 44,
                lineHeight: 1.15,
                textTransform: "uppercase",
                letterSpacing: 0.6,
                color: isCur ? palette.inkBadge : "#FFFFFF",
                backgroundColor: isCur ? palette.accent : "transparent",
                padding: isCur ? "2px 12px" : "2px 2px",
                borderRadius: isCur ? 10 : 0,
              }}
            >
              {w}
            </span>
          );
        })}
      </div>
    </div>
  );
};

// ---------------------------------------------------------------------------
// MASTER V3 COMPOSITION
// ---------------------------------------------------------------------------
export const DEFAULT_V3_SPEC: V3SceneSpec = {
  title: "V3 Studio Preview",
  domain: "tech_ai",
  hook_top: "NVIDIA'S $24M",
  hook_accent: "INDIA AI BET",
  accent_mood: "cyan_tech",
  fps: 30,
  total_frames: 240,
  beats: [
    {
      beat_id: 1,
      role: "hook",
      caption_text: "Nvidia ne India ke L&T AI unit mein seedha $24M laga diye!",
      visual_need: "real_media",
      start_frame: 0,
      end_frame: 240,
      duration_frames: 240,
      lower_third_tag: "NVIDIA × L&T DEAL",
      source_credit: "REUTERS",
    },
  ],
  captions: [{ text: "NVIDIA NE SEEDHA $24M", start_frame: 0, end_frame: 240 }],
};

export const V3StudioComposition: React.FC<{ spec?: V3SceneSpec }> = ({ spec }) => {
  const safeSpec = spec || DEFAULT_V3_SPEC;
  const palette = resolvePalette(safeSpec.accent_mood);
  const frame = useCurrentFrame();
  const total = Math.max(1, safeSpec.total_frames || 300);
  const progressPct = Math.min(100, (frame / total) * 100);
  const audioSrc = resolveMediaSrc(safeSpec.audio_url);

  return (
    <AbsoluteFill style={{ backgroundColor: palette.bgDeep, overflow: "hidden" }}>
      {audioSrc ? <Audio src={audioSrc} /> : null}

      {(safeSpec.beats || []).map((beat, idx) => {
        const start = Math.max(0, Math.round(beat.start_frame || 0));
        const dur = Math.max(15, Math.round(beat.duration_frames || (beat.end_frame - beat.start_frame) || 90));
        const isHook = idx === 0;
        return (
          <Sequence key={beat.beat_id || idx} from={start} durationInFrames={dur}>
            {beat.visual_need === "data_graphic" ? (
              <DataGraphicStage beat={beat} palette={palette} />
            ) : beat.visual_need === "mechanism_diagram" ? (
              <MechanismStage beat={beat} palette={palette} />
            ) : beat.visual_need === "geo_map" ? (
              <GeoMapStage beat={beat} palette={palette} />
            ) : beat.visual_need === "hero_3d" ? (
              <Hero3DStage beat={beat} palette={palette} />
            ) : beat.visual_need === "editorial_quote" ? (
              <EditorialQuoteStage beat={beat} palette={palette} />
            ) : (
              <RealMediaStage beat={beat} palette={palette} isHook={isHook} />
            )}
            {isHook && (
              <HookBanner
                topText={safeSpec.hook_top || "BREAKING SHIFT"}
                accentText={safeSpec.hook_accent || "INSIDE THE DEAL"}
                palette={palette}
              />
            )}
          </Sequence>
        );
      })}

      {/* Bottom Kinetic Karaoke Captions */}
      <KineticCaptionBar captions={safeSpec.captions || []} palette={palette} />

      {/* Ultra-Clean Top Progress Hairline */}
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 6, backgroundColor: "rgba(255,255,255,0.08)" }}>
        <div style={{ width: `${progressPct}%`, height: "100%", backgroundColor: palette.accent }} />
      </div>
    </AbsoluteFill>
  );
};
