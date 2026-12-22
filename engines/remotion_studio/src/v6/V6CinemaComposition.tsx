import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { STYLE_DNA_PRESETS, StyleDNA, StyleDNAName } from "../v4/styles";
import { Earth3DMapRig, Earth3DMapData } from "../v4/Earth3DMapRig";

const FONT_HEAD = "'Arial Black', 'Impact', 'Segoe UI', sans-serif";
const FONT_UI = "'Segoe UI', 'Inter', system-ui, sans-serif";
const FONT_MONO = "'Consolas', 'Courier New', monospace";

export interface PopCaptionChunk {
  text: string;
  highlight?: string;
  start_frame: number;
  end_frame: number;
}

export interface V6ShotSpec {
  shot_id: number;
  layout:
    | "cinema_depth_hook"
    | "cinema_full_bleed"
    | "editorial_highlighter"
    | "split_reveal"
    | "stat_kinetic_slam"
    | "earth_map_clean";
  duration_frames: number;
  sfx?: "whoosh" | "boom" | "pop" | "riser" | "none";
  bg_image?: string;
  fg_cutout?: string;
  behind_word?: string;
  eyebrow?: string;
  headline?: string;
  highlight_phrase?: string;
  source_tag?: string;
  split_left_label?: string;
  split_right_label?: string;
  hero_number?: number;
  hero_suffix?: string;
  hero_label?: string;
  bars?: Array<{ label: string; value_text: string; fill_pct: number; is_hero?: boolean }>;
  auto_palette?: {
    accent?: string;
    secondary?: string;
    banner_bg?: string;
    highlight_bg?: string;
    highlight_text?: string;
    text?: string;
  };
  earth_3d_map?: Earth3DMapData;
  pop_captions: PopCaptionChunk[];
}

export interface V6CinemaProps {
  topic: string;
  style_dna: StyleDNAName;
  top_badge: string;
  voice_url: string;
  bgm_url?: string;
  sfx_dir?: string;
  total_frames: number;
  shots: V6ShotSpec[];
}

// Stacking-context-proof animated marker highlight
const MarkerText: React.FC<{
  text: string;
  phrase?: string;
  bg: string;
  fg: string;
  baseColor: string;
  sweepPct: number;
}> = ({ text, phrase, bg, fg, baseColor, sweepPct }) => {
  const hl = (phrase || "").trim();
  if (!hl || !text.toLowerCase().includes(hl.toLowerCase())) return <span>{text}</span>;
  const idx = text.toLowerCase().indexOf(hl.toLowerCase());
  const pct = Math.max(0, Math.min(100, sweepPct));
  return (
    <>
      <span>{text.slice(0, idx)}</span>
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
        {text.slice(idx, idx + hl.length)}
      </span>
      <span>{text.slice(idx + hl.length)}</span>
    </>
  );
};

// 2-3 Word Viral Synced Kinetic Pop Captions (NEVER truncates a single word!)
const ViralPopCaptions: React.FC<{
  chunks: PopCaptionChunk[];
  dna: StyleDNA;
  accent: string;
  hlText: string;
}> = ({ chunks, dna, accent, hlText }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const active = chunks.find((c) => frame >= c.start_frame && frame < c.end_frame) || chunks[chunks.length - 1];
  if (!active || !active.text) return null;

  const localF = Math.max(0, frame - active.start_frame);
  const pop = spring({ frame: localF, fps, config: { damping: 12, stiffness: 220, mass: 0.65 } });
  const scale = interpolate(pop, [0, 1], [0.84, 1.0]);
  const y = interpolate(pop, [0, 1], [22, 0]);
  const words = active.text.split(/\s+/);
  const hlClean = (active.highlight || "").toLowerCase().replace(/[^a-z0-9]/g, "");

  return (
    <div
      style={{
        position: "absolute",
        left: 44,
        right: 44,
        bottom: 165,
        display: "flex",
        justifyContent: "center",
        pointerEvents: "none",
        zIndex: 60,
      }}
    >
      <div
        style={{
          transform: `translateY(${y}px) scale(${scale})`,
          textAlign: "center",
          maxWidth: 980,
          padding: "10px 22px",
        }}
      >
        <div
          style={{
            fontFamily: FONT_HEAD,
            fontSize: 56,
            lineHeight: 1.16,
            letterSpacing: -0.5,
            color: "#FFFFFF",
            textTransform: "uppercase",
            WebkitTextStroke: "3px rgba(0,0,0,0.92)",
            paintOrder: "stroke fill",
            textShadow: "0 10px 28px rgba(0,0,0,0.95)",
          }}
        >
          {words.map((w, i) => {
            const isHl = hlClean && w.toLowerCase().replace(/[^a-z0-9]/g, "") === hlClean;
            return (
              <React.Fragment key={i}>
                {i > 0 ? " " : ""}
                {isHl ? (
                  <span
                    style={{
                      display: "inline-block",
                      background: accent,
                      color: hlText,
                      padding: "2px 14px",
                      borderRadius: 12,
                      WebkitTextStroke: "0px transparent",
                      textShadow: "none",
                      transform: "rotate(-1.2deg)",
                      boxShadow: `0 8px 26px ${accent}66`,
                    }}
                  >
                    {w}
                  </span>
                ) : (
                  <span>{w}</span>
                )}
              </React.Fragment>
            );
          })}
        </div>
      </div>
    </div>
  );
};

const ShotRenderer: React.FC<{ shot: V6ShotSpec; dna: StyleDNA }> = ({ shot, dna }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(30, shot.duration_frames);

  const pal = {
    accent: shot.auto_palette?.accent || dna.accent,
    secondary: shot.auto_palette?.secondary || dna.secondary,
    bannerBg: shot.auto_palette?.banner_bg || dna.surface,
    hlBg: shot.auto_palette?.highlight_bg || dna.highlightBg,
    hlText: shot.auto_palette?.highlight_text || dna.highlightText,
    text: shot.auto_palette?.text || "#F8FAFC",
  };

  // Cinematic handheld sway + punch-in zoom on cut
  const punch = spring({ frame, fps, config: { damping: 14, stiffness: 160 } });
  const zoomIn = interpolate(frame, [0, dur], [1.03, 1.15], { extrapolateRight: "clamp" });
  const punchScale = interpolate(punch, [0, 1], [1.09, 1.0]);
  const swayX = Math.sin(frame * 0.055) * 9;
  const swayY = Math.cos(frame * 0.042) * 6;
  const sweep = interpolate(frame, [8, 26], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const flashOp = interpolate(frame, [0, 2, 7], [0.24, 0.08, 0], { extrapolateRight: "clamp" });

  const renderVisual = () => {
    // 1. Official Survey of India 3D Satellite Dive
    if (shot.layout === "earth_map_clean" && shot.earth_3d_map) {
      return <Earth3DMapRig data={shot.earth_3d_map} dna={dna} durationFrames={dur} />;
    }

    // 2. 2.5D Depth Hook (Giant Kinetic Impact Text Sliding BEHIND Subject!)
    if (shot.layout === "cinema_depth_hook" && shot.bg_image && shot.fg_cutout) {
      const fgScale = interpolate(frame, [0, dur], [1.02, 1.19], { extrapolateRight: "clamp" });
      const wordY = interpolate(punch, [0, 1], [160, 0]);
      return (
        <AbsoluteFill style={{ backgroundColor: dna.bg, overflow: "hidden" }}>
          <AbsoluteFill style={{ transform: `scale(${zoomIn}) translate(${swayX * 0.4}px, ${swayY * 0.4}px)` }}>
            <Img src={staticFile(shot.bg_image)} style={{ width: "100%", height: "100%", objectFit: "cover", filter: "blur(5px) brightness(0.42) contrast(1.18)" }} />
          </AbsoluteFill>
          <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 42%, ${pal.accent}55 0%, transparent 56%)` }} />
          <div style={{ position: "absolute", top: 340, left: 20, right: 20, textAlign: "center", transform: `translateY(${wordY}px)` }}>
            <div style={{ fontFamily: FONT_HEAD, fontSize: (shot.behind_word || "").length > 8 ? 142 : 196, lineHeight: 0.9, letterSpacing: -4, color: pal.accent, textTransform: "uppercase", textShadow: "0 20px 60px rgba(0,0,0,0.9)" }}>
              {shot.behind_word || "LIVE"}
            </div>
          </div>
          <AbsoluteFill style={{ transform: `scale(${fgScale}) translate(${swayX}px, ${interpolate(frame, [0, dur], [18, -14])}px)` }}>
            <Img src={staticFile(shot.fg_cutout)} style={{ width: "100%", height: "100%", objectFit: "cover", filter: "contrast(1.08) saturate(1.10) drop-shadow(0 26px 52px rgba(0,0,0,0.9))" }} />
          </AbsoluteFill>
          <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(6,8,14,0.55) 0%, transparent 22%, transparent 54%, rgba(6,8,14,0.94) 84%, rgba(6,8,14,0.99) 100%)" }} />
          {shot.headline ? (
            <div style={{ position: "absolute", left: 52, right: 52, bottom: 385, background: pal.bannerBg, borderLeft: `8px solid ${pal.accent}`, borderRadius: 16, padding: "20px 24px", boxShadow: "0 20px 54px rgba(0,0,0,0.85)" }}>
              <div style={{ fontFamily: FONT_MONO, fontSize: 17, fontWeight: 700, color: pal.accent, letterSpacing: 2, marginBottom: 6 }}>{shot.eyebrow || "CRITICAL MOMENT"}</div>
              <div style={{ fontFamily: FONT_HEAD, fontSize: 38, lineHeight: 1.14, color: pal.text, textTransform: "uppercase" }}>
                <MarkerText text={shot.headline} phrase={shot.highlight_phrase} bg={pal.hlBg} fg={pal.hlText} baseColor={pal.text} sweepPct={sweep} />
              </div>
            </div>
          ) : null}
        </AbsoluteFill>
      );
    }

    // 3. Editorial Highlighter Card (3D-Tilted Evidence Plate Over Atmospheric Scene)
    if (shot.layout === "editorial_highlighter" && shot.bg_image) {
      const rotY = interpolate(frame, [0, dur], [-6, 6], { extrapolateRight: "clamp" });
      return (
        <AbsoluteFill style={{ backgroundColor: dna.bg, overflow: "hidden" }}>
          <AbsoluteFill style={{ transform: `scale(${zoomIn})` }}>
            <Img src={staticFile(shot.bg_image)} style={{ width: "100%", height: "100%", objectFit: "cover", filter: "blur(16px) brightness(0.28) saturate(0.75)" }} />
          </AbsoluteFill>
          <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center", perspective: "1400px", paddingBottom: 170 }}>
            <div style={{ width: 936, background: pal.bannerBg, border: `2px solid ${pal.accent}88`, borderRadius: 24, overflow: "hidden", transform: `rotateX(5deg) rotateY(${rotY}deg) scale(${interpolate(punch, [0, 1], [0.90, 1])})`, boxShadow: "0 38px 92px rgba(0,0,0,0.88)" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "16px 26px", background: `${pal.accent}22`, borderBottom: `2px solid ${pal.accent}66` }}>
                <span style={{ fontFamily: FONT_MONO, fontSize: 19, fontWeight: 800, color: pal.accent, letterSpacing: 2 }}>● {shot.source_tag || "VERIFIED FILE"}</span>
                <span style={{ padding: "4px 12px", borderRadius: 6, background: pal.hlBg, color: pal.hlText, fontFamily: FONT_MONO, fontSize: 15, fontWeight: 800 }}>{shot.eyebrow || "FACT"}</span>
              </div>
              <div style={{ height: 560, overflow: "hidden", position: "relative" }}>
                <Img src={staticFile(shot.bg_image)} style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${zoomIn})` }} />
                <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, transparent 58%, rgba(8,11,18,0.88) 100%)" }} />
              </div>
              <div style={{ padding: "24px 30px 30px" }}>
                <div style={{ fontFamily: FONT_HEAD, fontSize: 38, lineHeight: 1.18, color: pal.text, textTransform: "uppercase" }}>
                  <MarkerText text={shot.headline || ""} phrase={shot.highlight_phrase} bg={pal.hlBg} fg={pal.hlText} baseColor={pal.text} sweepPct={sweep} />
                </div>
              </div>
            </div>
          </div>
        </AbsoluteFill>
      );
    }

    // 4. Split Reveal Panel (Dynamic Problem/Solution or Comparison Split)
    if (shot.layout === "split_reveal" && shot.bg_image) {
      const revealW = interpolate(punch, [0, 1], [0, 100]);
      return (
        <AbsoluteFill style={{ backgroundColor: dna.bg, overflow: "hidden" }}>
          <AbsoluteFill style={{ transform: `scale(${zoomIn * punchScale}) translate(${swayX}px, ${swayY}px)` }}>
            <Img src={staticFile(shot.bg_image)} style={{ width: "100%", height: "100%", objectFit: "cover", filter: "contrast(1.12) brightness(0.76)" }} />
          </AbsoluteFill>
          <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(6,8,14,0.68) 0%, transparent 25%, transparent 48%, rgba(6,8,14,0.95) 84%, rgba(6,8,14,0.99) 100%)" }} />
          <div style={{ position: "absolute", top: 190, left: 52, right: 52, display: "flex", gap: 16 }}>
            <div style={{ flex: 1, background: "rgba(10,12,18,0.88)", borderTop: `5px solid ${pal.secondary}`, borderRadius: 14, padding: "16px 20px", opacity: revealW / 100 }}>
              <div style={{ fontFamily: FONT_MONO, fontSize: 15, color: pal.secondary, letterSpacing: 1.8 }}>CHALLENGE</div>
              <div style={{ fontFamily: FONT_HEAD, fontSize: 26, color: "#FFFFFF", marginTop: 6 }}>{shot.split_left_label || "CRITICAL RISK"}</div>
            </div>
            <div style={{ flex: 1, background: "rgba(10,12,18,0.88)", borderTop: `5px solid ${pal.accent}`, borderRadius: 14, padding: "16px 20px", opacity: revealW / 100 }}>
              <div style={{ fontFamily: FONT_MONO, fontSize: 15, color: pal.accent, letterSpacing: 1.8 }}>BREAKTHROUGH</div>
              <div style={{ fontFamily: FONT_HEAD, fontSize: 26, color: "#FFFFFF", marginTop: 6 }}>{shot.split_right_label || "SOLVED"}</div>
            </div>
          </div>
          {shot.headline ? (
            <div style={{ position: "absolute", left: 52, right: 52, bottom: 385, background: pal.bannerBg, border: `2px solid ${pal.accent}88`, borderRadius: 18, padding: "20px 26px" }}>
              <div style={{ fontFamily: FONT_HEAD, fontSize: 38, lineHeight: 1.15, color: pal.text, textTransform: "uppercase" }}>
                <MarkerText text={shot.headline} phrase={shot.highlight_phrase} bg={pal.hlBg} fg={pal.hlText} baseColor={pal.text} sweepPct={sweep} />
              </div>
            </div>
          ) : null}
        </AbsoluteFill>
      );
    }

    // 5. Kinetic Stat Slam (Sleek Broadcast Counter + Glowing Comparison Bars — ZERO plastic 3D cubes!)
    if (shot.layout === "stat_kinetic_slam") {
      const countP = interpolate(frame, [2, 28], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
      const curNum = Math.round((shot.hero_number || 0) * (1 - Math.pow(1 - countP, 3)));
      return (
        <AbsoluteFill style={{ backgroundColor: dna.bg, overflow: "hidden" }}>
          {shot.bg_image ? (
            <AbsoluteFill style={{ transform: `scale(${zoomIn})` }}>
              <Img src={staticFile(shot.bg_image)} style={{ width: "100%", height: "100%", objectFit: "cover", filter: "blur(14px) brightness(0.24) contrast(1.15)" }} />
            </AbsoluteFill>
          ) : (
            <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 34%, ${dna.bgAlt} 0%, ${dna.bg} 74%)` }} />
          )}
          <div style={{ position: "absolute", top: 205, left: 52, right: 52, textAlign: "center" }}>
            <div style={{ display: "inline-block", padding: "7px 18px", borderRadius: 999, background: `${pal.accent}24`, border: `1.5px solid ${pal.accent}`, fontFamily: FONT_MONO, fontSize: 18, fontWeight: 800, color: pal.accent, letterSpacing: 2 }}>
              {shot.eyebrow || "VERIFIED NUMBER"}
            </div>
            <div style={{ fontFamily: FONT_HEAD, fontSize: 156, lineHeight: 0.96, color: pal.accent, marginTop: 18, transform: `scale(${interpolate(punch, [0, 1], [1.28, 1])})`, textShadow: `0 16px 54px ${pal.accent}66` }}>
              {curNum}
              {shot.hero_suffix || ""}
            </div>
            <div style={{ fontFamily: FONT_HEAD, fontSize: 36, color: "#FFFFFF", letterSpacing: 1.2, marginTop: 8 }}>{shot.hero_label || ""}</div>
          </div>

          {shot.bars && shot.bars.length > 0 ? (
            <div style={{ position: "absolute", top: 650, left: 52, right: 52, background: "rgba(8, 11, 18, 0.90)", border: `2px solid ${pal.accent}55`, borderRadius: 22, padding: "28px 30px", display: "flex", flexDirection: "column", gap: 24, boxShadow: "0 24px 64px rgba(0,0,0,0.82)" }}>
              {shot.bars.map((bar, bi) => {
                const bw = interpolate(frame, [8 + bi * 6, 30 + bi * 6], [0, bar.fill_pct], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
                const col = bar.is_hero ? pal.accent : pal.secondary;
                return (
                  <div key={bi}>
                    <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 10 }}>
                      <span style={{ fontFamily: FONT_UI, fontSize: 25, fontWeight: 800, color: "#F8FAFC" }}>{bar.label}</span>
                      <span style={{ fontFamily: FONT_HEAD, fontSize: 27, color: col }}>{bar.value_text}</span>
                    </div>
                    <div style={{ height: 24, borderRadius: 12, background: "rgba(255,255,255,0.09)", overflow: "hidden" }}>
                      <div style={{ width: `${bw}%`, height: "100%", borderRadius: 12, background: `linear-gradient(90deg, ${col}99 0%, ${col} 100%)`, boxShadow: `0 0 24px ${col}88` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          ) : null}

          {shot.headline ? (
            <div style={{ position: "absolute", left: 52, right: 52, bottom: 385, background: pal.bannerBg, borderLeft: `8px solid ${pal.accent}`, borderRadius: 18, padding: "22px 26px", boxShadow: "0 22px 54px rgba(0,0,0,0.85)" }}>
              <div style={{ fontFamily: FONT_MONO, fontSize: 17, fontWeight: 700, color: pal.accent, letterSpacing: 2, marginBottom: 8 }}>● {shot.source_tag || "RECORD"}</div>
              <div style={{ fontFamily: FONT_UI, fontSize: 32, fontWeight: 800, lineHeight: 1.28, color: pal.text }}>
                <MarkerText text={shot.headline} phrase={shot.highlight_phrase} bg={pal.hlBg} fg={pal.hlText} baseColor={pal.text} sweepPct={sweep} />
              </div>
            </div>
          ) : null}
        </AbsoluteFill>
      );
    }

    // 6. Default: Cinema Full-Bleed Shot (Dramatic Punch-In + Kinetic Editorial Lower Plate)
    return (
      <AbsoluteFill style={{ backgroundColor: dna.bg, overflow: "hidden" }}>
        {shot.bg_image ? (
          <AbsoluteFill style={{ transform: `scale(${zoomIn * punchScale}) translate(${swayX}px, ${swayY}px)` }}>
            <Img src={staticFile(shot.bg_image)} style={{ width: "100%", height: "100%", objectFit: "cover", filter: "contrast(1.10) saturate(1.06) brightness(0.84)" }} />
          </AbsoluteFill>
        ) : null}
        <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(6,8,14,0.62) 0%, transparent 22%, transparent 50%, rgba(6,8,14,0.92) 82%, rgba(6,8,14,0.98) 100%)" }} />
        {shot.eyebrow ? (
          <div style={{ position: "absolute", top: 184, left: 52, padding: "7px 16px", borderRadius: 8, background: pal.bannerBg, border: `1.5px solid ${pal.accent}`, fontFamily: FONT_MONO, fontSize: 17, fontWeight: 800, color: pal.accent, letterSpacing: 2 }}>
            {shot.eyebrow}
          </div>
        ) : null}
        {shot.headline ? (
          <div style={{ position: "absolute", left: 52, right: 52, bottom: 385, transform: `translateY(${interpolate(punch, [0, 1], [34, 0])}px)` }}>
            <div style={{ fontFamily: FONT_HEAD, fontSize: 44, lineHeight: 1.12, color: "#FFFFFF", textTransform: "uppercase", textShadow: "0 10px 30px rgba(0,0,0,0.96)" }}>
              <MarkerText text={shot.headline} phrase={shot.highlight_phrase} bg={pal.hlBg} fg={pal.hlText} baseColor="#FFFFFF" sweepPct={sweep} />
            </div>
          </div>
        ) : null}
      </AbsoluteFill>
    );
  };

  return (
    <AbsoluteFill>
      {renderVisual()}
      <ViralPopCaptions chunks={shot.pop_captions || []} dna={dna} accent={pal.accent} hlText={pal.hlText} />
      {flashOp > 0.01 ? <AbsoluteFill style={{ backgroundColor: "#FFFFFF", opacity: flashOp, pointerEvents: "none", zIndex: 75 }} /> : null}
    </AbsoluteFill>
  );
};

export const V6CinemaComposition: React.FC<V6CinemaProps> = (props) => {
  const frame = useCurrentFrame();
  const dna = STYLE_DNA_PRESETS[props.style_dna] || STYLE_DNA_PRESETS.deep_explainer;
  const totalFrames = Math.max(90, props.total_frames || 1200);
  const sfxDir = props.sfx_dir || "v6_assets/sfx";

  let cursor = 0;
  const timeline = (props.shots || []).map((s) => {
    const start = cursor;
    cursor += s.duration_frames;
    return { shot: s, start };
  });

  return (
    <AbsoluteFill style={{ backgroundColor: dna.bg, overflow: "hidden" }}>
      {/* Continuous Expressive Master Voiceover + Ducked Cinema BGM */}
      {props.bgm_url ? <Audio src={staticFile(props.bgm_url)} volume={0.14} /> : null}
      {props.voice_url ? <Audio src={staticFile(props.voice_url)} volume={1.0} /> : null}

      {timeline.map(({ shot, start }) => (
        <Sequence key={shot.shot_id} from={start} durationInFrames={shot.duration_frames}>
          {shot.sfx && shot.sfx !== "none" ? (
            <Audio src={staticFile(`${sfxDir}/${shot.sfx}.wav`)} volume={shot.sfx === "boom" ? 0.34 : 0.24} />
          ) : null}
          <ShotRenderer shot={shot} dna={dna} />
        </Sequence>
      ))}

      {/* Subtle Cinematic Vignette Frame */}
      <AbsoluteFill style={{ boxShadow: "inset 0 0 150px rgba(0,0,0,0.62)", pointerEvents: "none", zIndex: 70 }} />

      {/* Clean Persistent Top HUD Pill */}
      <div style={{ position: "absolute", top: 76, left: 52, right: 52, display: "flex", justifyContent: "space-between", alignItems: "center", zIndex: 80, pointerEvents: "none" }}>
        <div style={{ display: "inline-flex", alignItems: "center", gap: 10, padding: "8px 18px", borderRadius: 999, background: "rgba(6, 8, 14, 0.86)", border: `1.5px solid ${dna.accent}`, fontFamily: FONT_MONO, fontSize: 18, fontWeight: 700, color: dna.accent, letterSpacing: 2 }}>
          <span style={{ width: 9, height: 9, borderRadius: 99, background: dna.accent, display: "inline-block" }} />
          {props.top_badge || "V6 CINEMA"}
        </div>
      </div>

      {/* Bottom Thin Progress Rail */}
      <div style={{ position: "absolute", left: 52, right: 52, bottom: 68, height: 6, borderRadius: 99, background: "rgba(255,255,255,0.18)", zIndex: 80 }}>
        <div style={{ width: `${Math.min(100, (frame / totalFrames) * 100)}%`, height: "100%", borderRadius: 99, background: dna.accent }} />
      </div>
    </AbsoluteFill>
  );
};

export const V6_DEFAULT_PROPS: V6CinemaProps = {
  topic: "V6 Cinema Engine",
  style_dna: "deep_explainer",
  top_badge: "V6 CINEMA",
  voice_url: "",
  total_frames: 900,
  shots: [],
};