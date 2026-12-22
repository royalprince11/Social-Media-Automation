import React, { useMemo } from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import rough from "roughjs";

const SERIF = "'Georgia', 'Times New Roman', serif";
const SANS = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
const MONO = "'Consolas', 'Courier New', monospace";

const PersonIcon: React.FC<{ color: string; slashed?: boolean }> = ({ color, slashed = false }) => (
  <svg width="78%" height="78%" viewBox="0 0 24 24" style={{ display: "block" }}>
    <circle cx="12" cy="7.2" r="3.6" fill={color} />
    <path d="M5 20.5c0-4.1 3.1-7.2 7-7.2s7 3.1 7 7.2H5z" fill={color} />
    {slashed && <line x1="3" y1="3" x2="21" y2="21" stroke="#FAF6EC" strokeWidth="2.8" strokeLinecap="round" />}
  </svg>
);

/* ============================================================================
 * 1. NewspaperDepthCalendar — Broadsheet Cutaway Gauge + Milestone Day Ledger
 * ============================================================================ */
export interface NewspaperDepthCalendarProps {
  count: number;
  unit?: string;
  eyebrow?: string;
  title?: string;
  subtitle?: string;
  accent?: string;
  durationFrames?: number;
}

export const NewspaperDepthCalendar: React.FC<NewspaperDepthCalendarProps> = ({
  count = 4,
  unit = "days",
  eyebrow = "320 FEET DEEP",
  title = "TIME UNDERGROUND",
  subtitle = "",
  accent = "#B91C1C",
  durationFrames = 120,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(40, Number(durationFrames) || 120);
  const n = Math.max(2, Math.min(8, Math.round(Number(count) || 4)));
  const cleanUnit = String(unit || "days").trim().replace(/s$/i, "").toUpperCase();
  const pluralUnit = n === 1 ? cleanUnit : `${cleanUnit}S`;

  const depthMatch = `${eyebrow} ${title} ${subtitle}`.match(/\b(\d{2,5})\s*(ft|feet|m|meters?|km)\b/i);
  const depthVal = depthMatch ? Number(depthMatch[1]) : 0;
  const depthUnit = depthMatch ? depthMatch[2].toUpperCase().replace("FEET", "FT").replace(/METERS?/, "M") : "";

  const hlSweep = interpolate(frame, [4, 22], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const shaftProg = interpolate(frame, [6, dur * 0.52], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const waterRise = interpolate(frame, [12, dur * 0.68], [0.16, 0.72], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const curDepth = Math.round(depthVal * shaftProg);

  const roughMarks = useMemo(() => {
    const gen = rough.generator();
    const x1 = gen.line(18, 18, 82, 82, { stroke: accent, strokeWidth: 5, roughness: 2.2 });
    const x2 = gen.line(82, 18, 18, 82, { stroke: accent, strokeWidth: 5, roughness: 2.2 });
    return { cross: [...gen.toPaths(x1), ...gen.toPaths(x2)] };
  }, [accent]);

  const cardEnter = spring({ frame, fps, config: { damping: 16, stiffness: 170 } });
  const defaultMilestones =
    depthVal > 0
      ? ["FLOOD HITS SHAFT", "TRAPPED IN DARK", "BOREHOLE DRILLING", "RESCUE CAPSULE"]
      : ["INITIAL EVENT", "CRISIS DEEPENS", "TURNING POINT", "RESOLUTION"];
  const ticks = depthVal > 0 ? [0.25, 0.5, 0.75] : [];

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "transparent",
        padding: "184px 44px 452px 44px",
        display: "flex",
        flexDirection: "column",
        fontFamily: SERIF,
        color: "#0F172A",
      }}
    >
      <div
        style={{
          flex: 1,
          backgroundColor: "rgba(250, 246, 236, 0.97)",
          border: "3px solid #0F172A",
          borderTop: `10px solid ${accent}`,
          boxShadow: "12px 12px 0px rgba(15, 23, 42, 0.18)",
          padding: "24px 28px 20px 28px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          transform: `translateY(${(1 - cardEnter) * 24}px)`,
          opacity: Math.min(1, cardEnter * 1.5),
        }}
      >
        {/* Header */}
        <div style={{ borderBottom: "3px double #0F172A", paddingBottom: 14 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
            <span
              style={{
                backgroundColor: "#0F172A",
                color: "#FAF6EC",
                fontFamily: SANS,
                fontSize: 15,
                fontWeight: 800,
                letterSpacing: "0.12em",
                padding: "4px 12px",
                textTransform: "uppercase",
              }}
            >
              {eyebrow || "SPECIAL REPORT"}
            </span>
            <span style={{ fontFamily: MONO, fontSize: 15, fontWeight: 700, color: "#475569" }}>
              FIG. 01 · CROSS-SECTION
            </span>
          </div>
          <div style={{ fontSize: 44, fontWeight: 900, lineHeight: 1.06, letterSpacing: "-0.02em" }}>
            <span
              style={{
                backgroundImage: `linear-gradient(120deg, #FDE047 ${hlSweep}%, transparent ${hlSweep}%)`,
                padding: "0 8px 2px 2px",
              }}
            >
              {n} {pluralUnit}
            </span>{" "}
            <span>{title.replace(new RegExp(`^${n}\\s*${pluralUnit}?`, "i"), "").trim() || "UNDERGROUND"}</span>
          </div>
        </div>

        {/* Middle Visual Stage */}
        <div style={{ flex: 1, display: "flex", gap: 24, alignItems: "stretch", padding: "20px 0" }}>
          {depthVal > 0 && (
            <div
              style={{
                width: 268,
                display: "flex",
                flexDirection: "column",
                border: "3px solid #0F172A",
                backgroundColor: "#EFE8D6",
                position: "relative",
                overflow: "hidden",
                boxShadow: "6px 6px 0px rgba(15,23,42,0.12)",
              }}
            >
              {/* Surface ground strip */}
              <div
                style={{
                  backgroundColor: "#0F172A",
                  color: "#FAF6EC",
                  fontFamily: MONO,
                  fontSize: 14,
                  fontWeight: 800,
                  padding: "7px 10px",
                  textAlign: "center",
                  letterSpacing: "0.08em",
                }}
              >
                SURFACE · 0 {depthUnit}
              </div>

              <div
                style={{
                  flex: 1,
                  position: "relative",
                  background:
                    "repeating-linear-gradient(180deg, #DFD4BA 0px, #DFD4BA 24px, #CFC1A0 24px, #CFC1A0 48px, #C4B48F 48px, #C4B48F 72px)",
                }}
              >
                {/* Graduated depth ruler ticks */}
                {ticks.map((frac) => (
                  <div
                    key={frac}
                    style={{
                      position: "absolute",
                      top: `${frac * 82}%`,
                      left: 0,
                      right: 0,
                      borderTop: "1.5px dashed rgba(15,23,42,0.42)",
                      display: "flex",
                      justifyContent: "flex-start",
                      paddingLeft: 8,
                    }}
                  >
                    <span
                      style={{
                        fontFamily: MONO,
                        fontSize: 13,
                        fontWeight: 800,
                        color: "#0F172A",
                        backgroundColor: "rgba(250,246,236,0.78)",
                        padding: "1px 5px",
                        marginTop: 2,
                      }}
                    >
                      -{Math.round(depthVal * frac)} {depthUnit}
                    </span>
                  </div>
                ))}

                {/* Rising floodwater */}
                <div
                  style={{
                    position: "absolute",
                    left: 0,
                    right: 0,
                    bottom: 0,
                    height: `${waterRise * 100}%`,
                    background: "linear-gradient(180deg, rgba(14, 116, 144, 0.62), rgba(8, 47, 73, 0.94))",
                    borderTop: "3.5px solid #38BDF8",
                  }}
                />

                {/* Bottom trapped chamber pocket */}
                <div
                  style={{
                    position: "absolute",
                    left: 20,
                    right: 20,
                    bottom: 64,
                    height: 56,
                    borderRadius: "24px 24px 8px 8px",
                    backgroundColor: "#0F172A",
                    border: "2.5px solid #F59E0B",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    gap: 8,
                    boxShadow: "0 0 20px rgba(245,158,11,0.35)",
                  }}
                >
                  {[0, 1, 2, 3].map((mi) => (
                    <div key={mi} style={{ width: 22, height: 22 }}>
                      <PersonIcon color="#FDE047" />
                    </div>
                  ))}
                </div>

                {/* Vertical borehole shaft */}
                <div
                  style={{
                    position: "absolute",
                    left: "58%",
                    top: 0,
                    width: 38,
                    marginLeft: -19,
                    height: `${Math.max(8, shaftProg * 78)}%`,
                    backgroundColor: "#1E293B",
                    borderLeft: "3px solid #0F172A",
                    borderRight: "3px solid #0F172A",
                  }}
                />

                {/* Animated rescue capsule */}
                <div
                  style={{
                    position: "absolute",
                    left: "58%",
                    top: `${Math.max(6, shaftProg * 75)}%`,
                    transform: "translate(-50%, -50%)",
                    width: 26,
                    height: 48,
                    borderRadius: 13,
                    background: "linear-gradient(180deg, #FDE047, #F59E0B)",
                    border: "3px solid #0F172A",
                    boxShadow: "0 0 16px rgba(245,158,11,0.75)",
                  }}
                />

                {/* Live depth badge */}
                <div
                  style={{
                    position: "absolute",
                    left: 10,
                    right: 10,
                    bottom: 10,
                    backgroundColor: accent,
                    color: "#FFFFFF",
                    fontFamily: MONO,
                    fontSize: 21,
                    fontWeight: 900,
                    textAlign: "center",
                    padding: "7px 6px",
                    border: "2px solid #FAF6EC",
                    letterSpacing: "0.04em",
                  }}
                >
                  -{curDepth} {depthUnit}
                </div>
              </div>
            </div>
          )}

          {/* Right: Stacked Vintage Day Tear-Off Sheets with Milestone Tags */}
          <div style={{ flex: 1, display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 12 }}>
            {Array.from({ length: n }, (_, i) => {
              const enter = spring({ frame: frame - (4 + i * 9), fps, config: { damping: 14, stiffness: 180 } });
              const isLast = i === n - 1;
              const stampFrame = 18 + i * Math.max(10, Math.floor((dur * 0.42) / n));
              const stamped = frame >= stampFrame;
              const stampScale = stamped
                ? spring({ frame: frame - stampFrame, fps, config: { damping: 10, stiffness: 260 } })
                : 0;
              const milestone = defaultMilestones[i] || (isLast ? "BREAKTHROUGH" : `${cleanUnit} ${i + 1} LOG`);
              return (
                <div
                  key={i}
                  style={{
                    flex: 1,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    backgroundColor: isLast && stamped ? "#E6F4EE" : "#F5EFE0",
                    border: `2.5px solid ${isLast && stamped ? "#047857" : "#0F172A"}`,
                    borderLeft: `12px solid ${isLast ? "#047857" : accent}`,
                    padding: "10px 20px",
                    transform: `translateX(${(1 - enter) * 34}px)`,
                    opacity: Math.min(1, enter * 1.5),
                    boxShadow: "5px 5px 0px rgba(15,23,42,0.12)",
                  }}
                >
                  <div>
                    <div style={{ fontFamily: MONO, fontSize: 14, fontWeight: 800, color: isLast ? "#047857" : accent, letterSpacing: "0.08em" }}>
                      {cleanUnit} 0{i + 1} · {milestone}
                    </div>
                    <div style={{ fontSize: 36, fontWeight: 900, lineHeight: 1.08, color: "#0F172A", marginTop: 2 }}>
                      {cleanUnit} {i + 1}
                    </div>
                  </div>

                  {!isLast ? (
                    <svg width={72} height={72} viewBox="0 0 100 100" style={{ transform: `scale(${stampScale})` }}>
                      {roughMarks.cross.map((p, pi) => (
                        <path key={pi} d={p.d} stroke={p.stroke} strokeWidth={p.strokeWidth} fill="none" strokeLinecap="round" />
                      ))}
                    </svg>
                  ) : (
                    <div
                      style={{
                        border: "3.5px solid #047857",
                        color: "#047857",
                        fontFamily: SANS,
                        fontSize: 18,
                        fontWeight: 900,
                        letterSpacing: "0.09em",
                        padding: "6px 12px",
                        transform: `rotate(-6deg) scale(${stampScale})`,
                        textTransform: "uppercase",
                      }}
                    >
                      RESCUE
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>

        {/* Bottom 3-Column Broadsheet Fact Ledger */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1fr 1fr 1fr",
            borderTop: "3px solid #0F172A",
            borderBottom: "1.5px solid #0F172A",
            padding: "10px 0",
            fontFamily: SANS,
            textAlign: "center",
          }}
        >
          <div style={{ borderRight: "1.5px solid rgba(15,23,42,0.3)" }}>
            <div style={{ fontSize: 12.5, fontWeight: 800, color: "#64748B", letterSpacing: "0.08em" }}>DURATION</div>
            <div style={{ fontSize: 22, fontWeight: 900 }}>{n} {pluralUnit}</div>
          </div>
          <div style={{ borderRight: "1.5px solid rgba(15,23,42,0.3)" }}>
            <div style={{ fontSize: 12.5, fontWeight: 800, color: "#64748B", letterSpacing: "0.08em" }}>
              {depthVal > 0 ? "DEPTH" : "STATUS"}
            </div>
            <div style={{ fontSize: 22, fontWeight: 900, color: accent }}>
              {depthVal > 0 ? `${depthVal} ${depthUnit}` : "CRITICAL"}
            </div>
          </div>
          <div>
            <div style={{ fontSize: 12.5, fontWeight: 800, color: "#64748B", letterSpacing: "0.08em" }}>CONDITIONS</div>
            <div style={{ fontSize: 22, fontWeight: 900 }}>ZERO LIGHT</div>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ============================================================================
 * 2. NewspaperWaffleMatrix — Mini Silhouette Matrix + Clean Circled Stat
 * ============================================================================ */
export interface WaffleItem {
  label: string;
  value: number;
  unit?: string;
  color?: string;
}

export interface NewspaperWaffleMatrixProps {
  title?: string;
  eyebrow?: string;
  items?: WaffleItem[];
  multiplier?: string;
  durationFrames?: number;
}

export const NewspaperWaffleMatrix: React.FC<NewspaperWaffleMatrixProps> = ({
  title = "THE RESULT",
  eyebrow = "OFFICIAL RECORD",
  items = [],
  multiplier = "",
  durationFrames = 120,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(40, Number(durationFrames) || 120);

  const safeItems: WaffleItem[] =
    Array.isArray(items) && items.length >= 2
      ? items.slice(0, 3).map((x, i) => ({
          label: String(x.label || `GROUP ${i + 1}`).toUpperCase(),
          value: Math.max(0, Number(x.value) || 0),
          unit: String(x.unit || ""),
          color: i === 0 ? "#047857" : i === 1 ? "#B91C1C" : "#1D4ED8",
        }))
      : [
          { label: "SAVED", value: 65, color: "#047857" },
          { label: "LOST", value: 6, color: "#B91C1C" },
        ];

  const total = Math.max(1, safeItems.reduce((acc, it) => acc + it.value, 0));
  const useExact = total <= 100;
  const gridTotal = useExact ? Math.round(total) : 100;
  const isPeople =
    useExact &&
    /saved|lost|dead|miner|people|lives|survivor|rescue|victim|person|worker|जान|मज़दूर/i.test(
      `${safeItems.map((x) => x.label).join(" ")} ${title}`
    );

  const tileColors: Array<{ color: string; isLoss: boolean }> = [];
  let assigned = 0;
  safeItems.forEach((it, idx) => {
    const share = idx === safeItems.length - 1 ? gridTotal - assigned : Math.round((it.value / total) * gridTotal);
    const isLoss = /lost|dead|fatal|miss|fail|kill|drop/i.test(it.label) || idx === 1;
    for (let k = 0; k < Math.max(0, share); k++) {
      tileColors.push({ color: it.color || "#047857", isLoss });
    }
    assigned += Math.max(0, share);
  });

  const primary = safeItems[0];
  const primaryPct = (primary.value / total) * 100;
  const countProg = interpolate(frame, [5, dur * 0.48], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const shownPct = (primaryPct * countProg).toFixed(1);
  const stampEnter = spring({ frame: frame - Math.round(dur * 0.36), fps, config: { damping: 10, stiffness: 240 } });
  const barProg = interpolate(frame, [8, dur * 0.56], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  // Tightly hugs ONLY the 91.5% number — zero overlap with SAVED badge below
  const roughCircle = useMemo(() => {
    const gen = rough.generator();
    return gen.toPaths(gen.ellipse(135, 44, 240, 72, { stroke: "#047857", strokeWidth: 4, roughness: 2.1 }));
  }, []);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "transparent",
        padding: "184px 44px 452px 44px",
        display: "flex",
        flexDirection: "column",
        fontFamily: SERIF,
        color: "#0F172A",
      }}
    >
      <div
        style={{
          flex: 1,
          backgroundColor: "rgba(250, 246, 236, 0.97)",
          border: "3px solid #0F172A",
          borderTop: "10px solid #047857",
          boxShadow: "12px 12px 0px rgba(15, 23, 42, 0.18)",
          padding: "24px 28px 20px 28px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
        }}
      >
        {/* Top Hero Percentage + Non-Overlapping Badge */}
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 16, borderBottom: "3px double #0F172A", paddingBottom: 16 }}>
          <div style={{ flex: 1 }}>
            <span
              style={{
                display: "inline-block",
                backgroundColor: "#0F172A",
                color: "#FAF6EC",
                fontFamily: SANS,
                fontSize: 14,
                fontWeight: 800,
                letterSpacing: "0.12em",
                padding: "4px 10px",
                marginBottom: 8,
              }}
            >
              {eyebrow}
            </span>
            <div style={{ fontSize: 38, fontWeight: 900, lineHeight: 1.08, marginBottom: 6 }}>{title}</div>
            <div style={{ fontFamily: MONO, fontSize: 15, fontWeight: 700, color: "#475569" }}>
              {isPeople ? `EACH ICON = 1 PERSON (${total} TOTAL)` : useExact ? `EACH BLOCK = 1 UNIT (${total} TOTAL)` : `EACH BLOCK = 1%`}
            </div>
          </div>

          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", width: 270, flexShrink: 0 }}>
            <div style={{ position: "relative", width: 270, height: 88, display: "flex", alignItems: "center", justifyContent: "center" }}>
              <svg width={270} height={88} viewBox="0 0 270 88" style={{ position: "absolute", inset: 0, opacity: stampEnter }}>
                {roughCircle.map((p, i) => (
                  <path key={i} d={p.d} stroke={p.stroke} strokeWidth={p.strokeWidth} fill="none" strokeLinecap="round" />
                ))}
              </svg>
              <div style={{ fontSize: 58, fontWeight: 900, lineHeight: 1, color: "#047857", fontFamily: SANS }}>
                {shownPct}%
              </div>
            </div>
            <div
              style={{
                marginTop: 10,
                backgroundColor: "#047857",
                color: "#FFFFFF",
                fontFamily: SANS,
                fontSize: 15,
                fontWeight: 900,
                letterSpacing: "0.12em",
                padding: "4px 16px",
                border: "2px solid #0F172A",
                transform: `rotate(-2deg) scale(${stampEnter})`,
              }}
            >
              {multiplier || primary.label}
            </div>
          </div>
        </div>

        {/* Center: Animated Person-Silhouette / Unit Matrix */}
        <div
          style={{
            flex: 1,
            display: "grid",
            gridTemplateColumns: "repeat(10, 1fr)",
            gap: 9,
            alignContent: "center",
            padding: "18px 2px",
          }}
        >
          {tileColors.map((tile, i) => {
            const delay = (i / Math.max(1, gridTotal)) * (dur * 0.4);
            const pop = spring({ frame: frame - delay, fps, config: { damping: 14, stiffness: 270 } });
            return (
              <div
                key={i}
                style={{
                  aspectRatio: "1 / 1",
                  borderRadius: 7,
                  backgroundColor: tile.color,
                  border: "2px solid #0F172A",
                  transform: `scale(${pop})`,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  position: "relative",
                  overflow: "hidden",
                  boxShadow: "2px 2px 0px rgba(15,23,42,0.18)",
                }}
              >
                {isPeople ? (
                  <PersonIcon color="#FAF6EC" slashed={tile.isLoss} />
                ) : tile.isLoss ? (
                  <div
                    style={{
                      position: "absolute",
                      inset: 0,
                      background: "linear-gradient(135deg, transparent 43%, #FAF6EC 43%, #FAF6EC 57%, transparent 57%)",
                    }}
                  />
                ) : null}
              </div>
            );
          })}
        </div>

        {/* Bottom Proportion Bar + Ledger */}
        <div>
          <div style={{ display: "flex", height: 20, width: "100%", border: "2.5px solid #0F172A", overflow: "hidden", marginBottom: 12, backgroundColor: "#E5DEC9" }}>
            {safeItems.map((it, idx) => (
              <div key={idx} style={{ width: `${(it.value / total) * 100 * barProg}%`, height: "100%", backgroundColor: it.color }} />
            ))}
          </div>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: `repeat(${safeItems.length + 1}, 1fr)`,
              borderTop: "3px solid #0F172A",
              borderBottom: "1.5px solid #0F172A",
              padding: "10px 0",
              fontFamily: SANS,
              textAlign: "center",
            }}
          >
            {safeItems.map((it, idx) => (
              <div key={idx} style={{ borderRight: "1.5px solid rgba(15,23,42,0.3)" }}>
                <div style={{ fontSize: 13, fontWeight: 800, color: "#475569", letterSpacing: "0.08em" }}>{it.label}</div>
                <div style={{ fontSize: 34, fontWeight: 900, color: it.color }}>
                  {it.value.toLocaleString()} {it.unit}
                </div>
              </div>
            ))}
            <div>
              <div style={{ fontSize: 13, fontWeight: 800, color: "#475569", letterSpacing: "0.08em" }}>TOTAL</div>
              <div style={{ fontSize: 34, fontWeight: 900, color: "#0F172A" }}>{total.toLocaleString()}</div>
            </div>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};