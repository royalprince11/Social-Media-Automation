import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Audio,
  interpolate,
  staticFile,
  useCurrentFrame,
} from "remotion";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { slide } from "@remotion/transitions/slide";
import { wipe } from "@remotion/transitions/wipe";
import { fade } from "@remotion/transitions/fade";
import { flip } from "@remotion/transitions/flip";
import { geoMercator, geoPath } from "d3-geo";
import { feature } from "topojson-client";
import { STYLE_DNA_PRESETS, StyleDNA, StyleDNAName } from "./styles";
import { WORLD_110M } from "./world110m";
import { GlbStudio3DRig, Data3DStageRig } from "./ThreeStudioRig";
import { PhotoBannerRig, PhotoBannerData } from "./PhotoBannerRigs";
import { Earth3DMapRig, Earth3DMapData } from "./Earth3DMapRig";
import { AreaReconstructionRig, AreaReconstructionData } from "./AreaReconstructionRig";
import { INDIA_OFFICIAL_GEO } from "./indiaOfficial";

export interface V4BeatSpec {
  beat_id: number;
  rig: "glb_studio_3d" | "data_3d_stage" | "photo_banner" | "vector_map" | "earth_3d_map" | "area_reconstruction";
  duration_frames: number;
  transition?: string;
  caption_style?: string;
  caption?: string;
  highlight_word?: string;
  glb_studio_3d?: {
    glb_url: string;
    eyebrow?: string;
    title: string;
    callouts: string[];
    explode?: boolean;
    is_human?: boolean;
    animation_name?: string;
    rotate_y_offset?: number;
  };
  data_3d_stage?: {
    eyebrow?: string;
    hero_number: number;
    hero_suffix?: string;
    hero_label: string;
    bars: Array<{ label: string; value_text: string; height_pct: number; is_hero?: boolean }>;
    card_source?: string;
    card_headline: string;
  };
  photo_banner?: PhotoBannerData;
  earth_3d_map?: Earth3DMapData;
  area_reconstruction?: AreaReconstructionData;
  audio_url?: string;
  vector_map?: {
    region_title: string;
    target_country: string;
    target_iso: string;
    target_label: string;
    target_coords: [number, number];
    origin_label?: string;
    origin_coords?: [number, number];
    start_scale?: number;
    end_scale?: number;
    telemetry_metric?: string;
  };
}

export interface V4BroadcastProps {
  topic: string;
  style_dna: StyleDNAName;
  top_badge?: string;
  bgm_url?: string;
  voice_url?: string;
  transition_frames?: number;
  total_frames: number;
  beats: V4BeatSpec[];
}

const FONT_HEAD = "'Arial Black', 'Impact', 'Segoe UI', sans-serif";
const FONT_UI = "'Segoe UI', 'Inter', system-ui, sans-serif";
const FONT_MONO = "'Consolas', 'Courier New', monospace";

function getPresentation(name?: string): any {
  switch (name) {
    case "slide_right":
      return slide({ direction: "from-left" });
    case "slide_up":
      return slide({ direction: "from-bottom" });
    case "wipe_right":
      return wipe({ direction: "from-left" });
    case "wipe_left":
      return wipe({ direction: "from-right" });
    case "wipe_down":
      return wipe({ direction: "from-top" });
    case "flip_left":
      return flip({ direction: "from-right" });
    case "fade":
      return fade();
    case "slide_left":
    default:
      return slide({ direction: "from-right" });
  }
}

const BroadcastBackdrop: React.FC<{ dna: StyleDNA; frame: number }> = ({ dna, frame }) => {
  const drift = (frame * 0.4) % 60;
  return (
    <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 34%, ${dna.bgAlt} 0%, ${dna.bg} 72%)`, overflow: "hidden" }}>
      <div
        style={{
          position: "absolute",
          inset: -60,
          transform: `translateY(${drift}px)`,
          backgroundImage: `linear-gradient(${dna.gridColor} 1px, transparent 1px), linear-gradient(90deg, ${dna.gridColor} 1px, transparent 1px)`,
          backgroundSize: "60px 60px",
        }}
      />
    </AbsoluteFill>
  );
};

// 6 Non-Repeating Broadcast Caption Styles
const DynamicCaptionBar: React.FC<{
  caption?: string;
  highlight?: string;
  styleName?: string;
  dna: StyleDNA;
  frame: number;
}> = ({ caption, highlight, styleName, dna, frame }) => {
  if (!caption) return null;
  const op = interpolate(frame, [0, 8], [0, 1], { extrapolateRight: "clamp" });
  const y = interpolate(frame, [0, 10], [18, 0], { extrapolateRight: "clamp" });
  const words = caption.trim().split(/\s+/);
  const hl = (highlight || "").toLowerCase().replace(/[^a-z0-9]/g, "");
  const st = styleName || "boxed_highlight";

  const isMinimal = st === "minimal_shadow" || st === "karaoke_pop";
  const isLowerThird = st === "broadcast_lower_third";

  return (
    <div
      style={{
        position: "absolute",
        left: 48,
        right: 48,
        bottom: 122,
        display: "flex",
        justifyContent: "center",
        boxSizing: "border-box",
        opacity: op,
        transform: `translateY(${y}px)`,
        zIndex: 50,
      }}
    >
      <div
        style={
          isMinimal
            ? { width: "100%", maxWidth: 960, textAlign: "center", padding: "10px 18px" }
            : isLowerThird
            ? {
                width: "100%",
                maxWidth: 960,
                boxSizing: "border-box",
                background: "rgba(6, 9, 15, 0.92)",
                borderLeft: `8px solid ${dna.accent}`,
                borderRadius: "6px 16px 16px 6px",
                padding: "16px 26px",
                boxShadow: "0 18px 46px rgba(0,0,0,0.82)",
                textAlign: "left",
              }
            : {
                width: "100%",
                maxWidth: 960,
                boxSizing: "border-box",
                background: "rgba(6, 8, 14, 0.90)",
                border: `2px solid ${dna.accent}66`,
                borderRadius: st === "pill_badge" ? 999 : 18,
                padding: "16px 26px",
                boxShadow: "0 18px 46px rgba(0,0,0,0.80)",
                textAlign: "center",
              }
        }
      >
        <div
          style={{
            fontFamily: st === "karaoke_pop" ? FONT_HEAD : FONT_UI,
            fontSize: st === "karaoke_pop" ? 33 : 30,
            fontWeight: 800,
            lineHeight: 1.3,
            color: dna.text,
            textShadow: isMinimal ? "0 6px 22px rgba(0,0,0,0.96), 0 2px 6px rgba(0,0,0,0.95)" : "none",
          }}
        >
          {words.map((w, i) => {
            const isHl = hl && w.toLowerCase().replace(/[^a-z0-9]/g, "") === hl;
            return (
              <React.Fragment key={i}>
                {i > 0 ? " " : ""}
                {isHl ? (
                  <span
                    style={
                      st === "editorial_underline"
                        ? { borderBottom: `5px solid ${dna.accent}`, color: dna.accent, paddingBottom: 2 }
                        : {
                            backgroundColor: dna.highlightBg,
                            color: dna.highlightText,
                            padding: "1px 10px",
                            borderRadius: 8,
                            display: "inline-block",
                          }
                    }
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

// 3D Tabletop Tilted Vector Map Rig
const VectorMapRig: React.FC<{
  data: NonNullable<V4BeatSpec["vector_map"]>;
  dna: StyleDNA;
  durationFrames: number;
}> = ({ data, dna, durationFrames }) => {
  const frame = useCurrentFrame();
  const countries = useMemo(() => {
    const fc: any = feature(WORLD_110M, WORLD_110M.objects.countries);
    return (fc?.features || []) as any[];
  }, []);

  const progress = interpolate(frame, [0, durationFrames * 0.80], [0, 1], { extrapolateRight: "clamp" });
  const eased = 1 - Math.pow(1 - progress, 3);
  const curScale = (data.start_scale || 520) + ((data.end_scale || 1850) - (data.start_scale || 520)) * eased;
  const startCenter: [number, number] = [data.target_coords[0] - 8, data.target_coords[1] + 4];
  const curLon = startCenter[0] + (data.target_coords[0] - startCenter[0]) * eased;
  const curLat = startCenter[1] + (data.target_coords[1] - startCenter[1]) * eased;

  const projection = geoMercator().center([curLon, curLat]).scale(curScale).translate([540, 940]);
  const pathGen = geoPath().projection(projection);
  const targetPt = projection(data.target_coords) || [540, 940];
  const originPt = data.origin_coords ? projection(data.origin_coords) : null;

  const pulseR = 18 + ((frame * 2.4) % 54);
  const pulseOp = interpolate((frame * 2.4) % 54, [0, 54], [0.95, 0]);
  const arcDraw = interpolate(frame, [14, 54], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const tiltX = interpolate(eased, [0, 1], [32, 16]);
  const tiltZ = interpolate(eased, [0, 1], [-6, 2]);

  let arcPathD = "";
  if (originPt) {
    const mx = (originPt[0] + targetPt[0]) / 2;
    const my = Math.min(originPt[1], targetPt[1]) - 110;
    arcPathD = `M ${originPt[0]} ${originPt[1]} Q ${mx} ${my} ${targetPt[0]} ${targetPt[1]}`;
  }

  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <BroadcastBackdrop dna={dna} frame={frame} />
      <AbsoluteFill style={{ perspective: "1300px" }}>
        <div style={{ width: "100%", height: "100%", transform: `rotateX(${tiltX}deg) rotateZ(${tiltZ}deg) scale(1.08)` }}>
          <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
            <defs>
              <filter id="v5MapGlow">
                <feGaussianBlur stdDeviation="5" result="blur" />
                <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
              </filter>
            </defs>
            {countries.map((feat, idx) => {
              const d = pathGen(feat);
              if (!d) return null;
              const isIndia = String(feat.id || "") === "356" || String(feat.properties?.name || "").toLowerCase() === "india";
              if (isIndia) return null; // Replaced by official Survey of India polygon below!
              const isTarget =
                String(feat.id || "") === String(data.target_iso || "") ||
                String(feat.properties?.name || "").toLowerCase() === String(data.target_country || "").toLowerCase();
              return (
                <path
                  key={feat.id || idx}
                  d={d}
                  fill={isTarget ? `${dna.accent}48` : "rgba(255,255,255,0.06)"}
                  stroke={isTarget ? dna.accent : "rgba(255,255,255,0.20)"}
                  strokeWidth={isTarget ? 3.2 : 1.1}
                />
              );
            })}
            {INDIA_OFFICIAL_GEO.outer_rings.map((ring, rIdx) => {
              const d = pathGen({ type: "Polygon", coordinates: [ring] } as any);
              if (!d) return null;
              const isT = String(data.target_iso || "") === "356" || String(data.target_country || "").toLowerCase() === "india";
              return (
                <path key={`in_${rIdx}`} d={d} fill={isT ? `${dna.accent}48` : "rgba(255,255,255,0.08)"} stroke={isT ? dna.accent : "rgba(255,255,255,0.28)"} strokeWidth={isT ? 3.2 : 1.4} />
              );
            })}
            {arcPathD ? (
              <path d={arcPathD} fill="none" stroke={dna.secondary} strokeWidth={5.5} strokeLinecap="round" strokeDasharray="600" strokeDashoffset={600 * (1 - arcDraw)} filter="url(#v5MapGlow)" />
            ) : null}
            {originPt ? (
              <g>
                <circle cx={originPt[0]} cy={originPt[1]} r={9} fill={dna.secondary} />
                <circle cx={originPt[0]} cy={originPt[1]} r={18} fill="none" stroke={dna.secondary} strokeWidth={2} opacity={0.65} />
              </g>
            ) : null}
            <circle cx={targetPt[0]} cy={targetPt[1]} r={pulseR} fill="none" stroke={dna.accent} strokeWidth={3.5} opacity={pulseOp} />
            <circle cx={targetPt[0]} cy={targetPt[1]} r={13} fill={dna.accent} filter="url(#v5MapGlow)" />
            <circle cx={targetPt[0]} cy={targetPt[1]} r={5} fill="#FFFFFF" />
          </svg>
        </div>
      </AbsoluteFill>

      <div style={{ position: "absolute", top: 172, left: 52, right: 52 }}>
        <div style={{ display: "inline-block", padding: "6px 14px", borderRadius: 8, background: dna.surface, border: `1.5px solid ${dna.accent}88`, fontFamily: FONT_MONO, fontSize: 18, color: dna.accent, letterSpacing: 2, marginBottom: 10 }}>
          3D SATELLITE VECTOR • {data.target_coords[1].toFixed(2)}°N, {data.target_coords[0].toFixed(2)}°E
        </div>
        <div style={{ fontFamily: FONT_HEAD, fontSize: 48, color: dna.text, lineHeight: 1.06, textShadow: "0 8px 26px rgba(0,0,0,0.85)" }}>
          {data.region_title}
        </div>
      </div>

      <div style={{ position: "absolute", left: 52, right: 52, bottom: 324, display: "flex", justifyContent: "space-between", alignItems: "center", background: dna.surface, border: `2px solid ${dna.accent}66`, borderLeft: `8px solid ${dna.accent}`, borderRadius: 16, padding: "20px 26px", opacity: interpolate(frame, [12, 26], [0, 1], { extrapolateRight: "clamp" }), boxShadow: "0 20px 50px rgba(0,0,0,0.75)" }}>
        <div>
          <div style={{ fontFamily: FONT_MONO, fontSize: 16, color: dna.muted, letterSpacing: 1.6 }}>TARGET ZONE</div>
          <div style={{ fontFamily: FONT_HEAD, fontSize: 32, color: dna.text, marginTop: 4 }}>{data.target_label}</div>
          {data.origin_label ? <div style={{ fontFamily: FONT_MONO, fontSize: 16, color: dna.secondary, marginTop: 6 }}>ROUTE FROM: {data.origin_label}</div> : null}
        </div>
        {data.telemetry_metric ? (
          <div style={{ background: dna.accentSoft, border: `1.5px solid ${dna.accent}`, borderRadius: 12, padding: "12px 18px", fontFamily: FONT_HEAD, fontSize: 28, color: dna.accent }}>
            {data.telemetry_metric}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};

const BeatFrameWrapper: React.FC<{ beat: V4BeatSpec; dna: StyleDNA }> = ({ beat, dna }) => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill>
      {beat.audio_url ? <Audio src={staticFile(beat.audio_url)} volume={1.0} /> : null}
      {beat.rig === "glb_studio_3d" && beat.glb_studio_3d ? (
        <GlbStudio3DRig data={beat.glb_studio_3d} dna={dna} durationFrames={beat.duration_frames} />
      ) : beat.rig === "data_3d_stage" && beat.data_3d_stage ? (
        <Data3DStageRig data={beat.data_3d_stage} dna={dna} durationFrames={beat.duration_frames} />
      ) : beat.rig === "photo_banner" && beat.photo_banner ? (
        <PhotoBannerRig data={beat.photo_banner} dna={dna} durationFrames={beat.duration_frames} />
      ) : beat.rig === "area_reconstruction" && beat.area_reconstruction ? (
        <AreaReconstructionRig data={beat.area_reconstruction} dna={dna} durationFrames={beat.duration_frames} />
      ) : beat.rig === "earth_3d_map" && beat.earth_3d_map ? (
        <Earth3DMapRig data={beat.earth_3d_map} dna={dna} durationFrames={beat.duration_frames} />
      ) : beat.rig === "vector_map" && beat.vector_map ? (
        <VectorMapRig data={beat.vector_map} dna={dna} durationFrames={beat.duration_frames} />
      ) : (
        <BroadcastBackdrop dna={dna} frame={frame} />
      )}

      <DynamicCaptionBar
        caption={beat.caption}
        highlight={beat.highlight_word}
        styleName={beat.caption_style}
        dna={dna}
        frame={frame}
      />
    </AbsoluteFill>
  );
};

export const V4BroadcastComposition: React.FC<V4BroadcastProps> = (props) => {
  const frame = useCurrentFrame();
  const dna = STYLE_DNA_PRESETS[props.style_dna] || STYLE_DNA_PRESETS.deep_explainer;
  const transDur = Math.max(6, Math.min(20, Number(props.transition_frames || 12)));
  const beats = props.beats || [];
  const totalFrames = Math.max(90, props.total_frames || 552);

  return (
    <AbsoluteFill style={{ backgroundColor: dna.bg, overflow: "hidden" }}>
      {props.bgm_url ? <Audio src={staticFile(props.bgm_url)} volume={0.18} /> : null}
      {props.voice_url ? <Audio src={staticFile(props.voice_url)} volume={1.0} /> : null}

      <TransitionSeries>
        {beats.map((beat, idx) => (
          <React.Fragment key={beat.beat_id}>
            <TransitionSeries.Sequence durationInFrames={beat.duration_frames}>
              <BeatFrameWrapper beat={beat} dna={dna} />
            </TransitionSeries.Sequence>
            {idx < beats.length - 1 ? (
              <TransitionSeries.Transition
                presentation={getPresentation(beat.transition)}
                timing={linearTiming({ durationInFrames: transDur })}
              />
            ) : null}
          </React.Fragment>
        ))}
      </TransitionSeries>

      {/* Clean Persistent Top HUD Pill */}
      <div style={{ position: "absolute", top: 76, left: 52, right: 52, display: "flex", justifyContent: "space-between", alignItems: "center", zIndex: 60, pointerEvents: "none" }}>
        <div style={{ display: "inline-flex", alignItems: "center", gap: 10, padding: "8px 18px", borderRadius: 999, background: "rgba(6, 8, 14, 0.86)", border: `1.5px solid ${dna.accent}`, fontFamily: FONT_MONO, fontSize: 18, fontWeight: 700, color: dna.accent, letterSpacing: 2 }}>
          <span style={{ width: 9, height: 9, borderRadius: 99, background: dna.accent, display: "inline-block" }} />
          {props.top_badge || "V5 BROADCAST"}
        </div>
      </div>

      {/* Bottom Progress Rail */}
      <div style={{ position: "absolute", left: 52, right: 52, bottom: 72, height: 6, borderRadius: 99, background: "rgba(255,255,255,0.16)", zIndex: 60 }}>
        <div style={{ width: `${Math.min(100, (frame / totalFrames) * 100)}%`, height: "100%", borderRadius: 99, background: dna.accent }} />
      </div>
    </AbsoluteFill>
  );
};

export const V4_DEFAULT_PROPS: V4BroadcastProps = {
  topic: "V5 Real 3D + Matrix Proof",
  style_dna: "deep_explainer",
  top_badge: "V5 ENGINE PROOF",
  transition_frames: 12,
  total_frames: 552,
  beats: [],
};