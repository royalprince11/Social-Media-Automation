import React from "react";
import {
  AbsoluteFill,
  Audio,
  Sequence,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { HeadlineCutout } from "../components/HeadlineCutout";
import { RealGlobeArc } from "../components/RealGlobeArc";
import { EvidencePinStage } from "../effects/EvidencePinStage";
import { MagnifyingRevealStage } from "../effects/MagnifyingRevealStage";
import { ParallaxCutoutStage } from "../effects/ParallaxCutoutStage";
import { TornPaperClippingStage } from "../effects/TornPaperClippingStage";
import { BarChart3D } from "../studio_kit/BarChart3D";
import { DiegeticMasthead, LiveEditionBrand } from "../studio_kit/LiveEditionBrand";
import { NewspaperQuote } from "../studio_kit/NewspaperQuote";
import { SocialPostCard } from "../studio_kit/SocialPostCard";
import { SplitCompare } from "../studio_kit/SplitCompare";
import { WaffleGrid3D } from "../studio_kit/WaffleGrid3D";
import { getPalette } from "../studio_kit/tokens";
import type { StudioBeatSpec } from "../studio_kit/types";
import { DashedMediaCard } from "./DashedMediaCard";
import { ExtrudedStateMap3D } from "./ExtrudedStateMap3D";
import { FullBleedCinemaStage } from "./FullBleedCinemaStage";
import { HandDrawnCircle } from "./HandDrawnCircle";
import { InkSplatterTransition } from "./InkSplatterTransition";
import { KineticImpactText } from "./KineticImpactText";
import { NumberedPinAndStamp } from "./NumberedPinAndStamp";
import { RouteTracker } from "./RouteTracker";
import { VectorExplainerTile } from "./VectorExplainerTile";
import {
  V16_DEFAULT_TIMELINE,
  resolveOutroDurationSec,
  resolveV16MediaSrc,
  type V16Beat,
  type V16Timeline,
} from "./schema";

const V16_CHARCOAL = "#141518";
const V16_CREAM = "#F5F1E8";
const V16_YELLOW = "#F5B82E";
const V16_RED = "#DC2626";

const V16_EFFECT_THEME = {
  isLight: false,
  accent: V16_YELLOW,
  secondary: V16_RED,
  bgBase: V16_CHARCOAL,
  cardBg: "#1E2026",
  ink: V16_CREAM,
  inkMuted: "#BEB8AA",
  arch: "noir_dossier",
  masterStyle: "newspaper_noir" as const,
};

function toStudioBeat(beat: V16Beat): StudioBeatSpec {
  return {
    id: beat.id,
    template: "HeroPoster",
    theme: "dark",
    start_frame: beat.start_frame,
    duration_frames: beat.duration_frames,
    eyebrow: beat.eyebrow,
    headline: beat.headline,
    accent_word: beat.accent_word,
    subline: beat.subline,
    badge: beat.badge,
    stamp: beat.stamp_text,
    source_credit: beat.source_credit,
    photo: beat.media_url,
    secondary_photo: beat.secondary_media_url,
    cutout_photo: beat.cutout_url,
    stat_value: beat.stat_value,
    stat_label: beat.stat_label,
    stat_to: beat.stat_to,
    stat_suffix: beat.stat_suffix,
    bars: beat.bars,
    left_label: beat.left_title,
    left_value: beat.left_val,
    right_label: beat.right_title,
    right_value: beat.right_val,
    quote: beat.quote,
    quote_author: beat.quote_author,
    quote_role: beat.quote_role,
    highlight_phrase: beat.highlight_phrase,
    masthead: beat.publication || "NEWSPAPER EXCLUSIVE",
    date_label: beat.date_label,
    social_handle: beat.social_handle,
    social_name: beat.social_name,
    social_text: beat.social_text,
    social_time: beat.social_time,
    timeline_items: beat.timeline_items,
  } as StudioBeatSpec;
}

const BeatRenderer: React.FC<{
  beat: V16Beat;
  formatId: V16Timeline["format_id"];
  nichePalette: ReturnType<typeof getPalette>;
  showConstantSubtitles: boolean;
}> = ({ beat, formatId, nichePalette, showConstantSubtitles }) => {
  let content: React.ReactNode;
  const studioBeat = toStudioBeat(beat);
  // Reserve DashedMediaCard strictly for format_a (quick list/roundup beats).
  const isFullBleedFormat = formatId === "format_b" || formatId === "format_c_tech";
  const resolvedType =
    beat.type === "dashed_media" && isFullBleedFormat ? "full_bleed" : beat.type;

  switch (resolvedType) {
    case "full_bleed":
      content = <FullBleedCinemaStage beat={beat} />;
      break;
    case "extruded_map":
      content = <ExtrudedStateMap3D beat={beat} />;
      break;
    case "dashed_media":
      content = <DashedMediaCard beat={beat} />;
      break;
    case "route_tracker":
      content = <RouteTracker beat={beat} />;
      break;
    case "vector_tile":
      content = <VectorExplainerTile beat={beat} />;
      break;
    case "numbered_pin":
      content = (
        <NumberedPinAndStamp
          eyebrow={beat.eyebrow}
          headline={beat.headline}
          subline={beat.subline}
          stampText={beat.stamp_text}
          stampTone={beat.stamp_tone}
          pins={beat.callout_pins}
        />
      );
      break;
    case "torn_paper":
      content = (
        <TornPaperClippingStage
          headline={beat.headline}
          eyebrow={beat.eyebrow}
          subline={beat.subline}
          imageUrl={beat.media_url}
          cutoutUrl={beat.cutout_url}
          sourceCredit={beat.source_credit}
          highlightPhrase={beat.highlight_phrase}
          theme={V16_EFFECT_THEME}
          durationFrames={beat.duration_frames}
          beatIdx={beat.id}
        />
      );
      break;
    case "evidence_pin":
      content = (
        <EvidencePinStage
          headline={beat.headline}
          eyebrow={beat.eyebrow}
          subline={beat.subline}
          imageUrl={beat.media_url}
          sourceCredit={beat.source_credit}
          statValue={beat.stat_value}
          statLabel={beat.stat_label}
          theme={V16_EFFECT_THEME}
          durationFrames={beat.duration_frames}
          beatIdx={beat.id}
        />
      );
      break;
    case "parallax_cutout":
      content = (
        <ParallaxCutoutStage
          headline={beat.headline}
          eyebrow={beat.eyebrow}
          subline={beat.subline}
          imageUrl={beat.media_url}
          cutoutUrl={beat.cutout_url}
          sourceCredit={beat.source_credit}
          theme={V16_EFFECT_THEME}
          durationFrames={beat.duration_frames}
          beatIdx={beat.id}
        />
      );
      break;
    case "headline_cutout":
      content = (
        <HeadlineCutout
          headline={beat.headline}
          subHeadline={beat.subline}
          publication={beat.publication || "NEWSPAPER EXCLUSIVE"}
          dateStamp={beat.date_label}
          highlightText={beat.highlight_phrase}
          mediaUrl={beat.media_url}
          sourceCitation={beat.source_credit}
          primaryColor={V16_YELLOW}
          secondaryColor={V16_RED}
          stampText={beat.stamp_text}
          skinBg={V16_CHARCOAL}
        />
      );
      break;
    case "magnifying_reveal":
      content = (
        <MagnifyingRevealStage
          headline={beat.headline}
          eyebrow={beat.eyebrow}
          subline={beat.subline}
          imageUrl={beat.media_url}
          sourceCredit={beat.source_credit}
          theme={V16_EFFECT_THEME}
          durationFrames={beat.duration_frames}
          beatIdx={beat.id}
        />
      );
      break;
    case "real_globe_arc":
      content = (
        <RealGlobeArc
          fromCoords={beat.from_coords || [77.21, 28.61]}
          toCoords={beat.to_coords || [55.27, 25.2]}
          fromLabel={beat.from_label || "INDIA"}
          toLabel={beat.to_label || "TARGET"}
          fromSub={beat.from_sub}
          toSub={beat.to_sub}
          arcColor={beat.route_color || V16_YELLOW}
          distanceLabel={beat.distance_label}
          highlightIndia
          width={1080}
          height={1920}
          durationFrames={beat.duration_frames}
          backgroundColor={V16_CHARCOAL}
        />
      );
      break;
    case "bar_chart_3d":
      content = <BarChart3D beat={studioBeat} palette={nichePalette} />;
      break;
    case "waffle_grid_3d":
      content = <WaffleGrid3D beat={studioBeat} palette={nichePalette} />;
      break;
    case "split_compare":
      content = <SplitCompare beat={studioBeat} palette={nichePalette} />;
      break;
    case "newspaper_quote":
      content = <NewspaperQuote beat={studioBeat} palette={nichePalette} />;
      break;
    case "social_post":
      content = <SocialPostCard beat={studioBeat} palette={nichePalette} />;
      break;
    default:
      content = isFullBleedFormat ? <FullBleedCinemaStage beat={beat} /> : <DashedMediaCard beat={beat} />;
      break;
  }

  const wrapped =
    beat.transition === "ink_splatter" ? (
      <InkSplatterTransition durationFrames={14} inkColor={V16_CHARCOAL} accentColor={V16_YELLOW}>
        {content}
      </InkSplatterTransition>
    ) : (
      content
    );

  return (
    <AbsoluteFill>
      {wrapped}
      {beat.highlight_circle && (
        <HandDrawnCircle
          xPct={beat.highlight_circle.x_pct}
          yPct={beat.highlight_circle.y_pct}
          rx={beat.highlight_circle.rx}
          ry={beat.highlight_circle.ry}
          arrowFrom={beat.highlight_circle.arrow_from}
          color={V16_RED}
        />
      )}
      <KineticImpactText
        words={beat.impact_words}
        showConstantSubtitles={showConstantSubtitles}
        subtitleText={showConstantSubtitles ? beat.subline || "" : ""}
      />
    </AbsoluteFill>
  );
};

export interface V16CinemaEpisodeProps {
  timeline?: V16Timeline;
}

export const V16CinemaEpisode: React.FC<V16CinemaEpisodeProps> = ({
  timeline = V16_DEFAULT_TIMELINE,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const outroSec = resolveOutroDurationSec(timeline.outro?.duration_sec);
  const outroFrames = Math.round(outroSec * fps);
  const outroStart = Math.max(0, durationInFrames - outroFrames);
  const inOutro = frame >= outroStart;
  const outroProgress = interpolate(frame, [outroStart, Math.max(outroStart + 1, durationInFrames - 1)], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const nichePalette = getPalette(timeline.niche || "india_stories");
  const showConstantSubtitles = Boolean(timeline.show_constant_subtitles === true);
  const grainOffsetX = (frame * 37) % 120;
  const grainOffsetY = (frame * 53) % 120;

  return (
    <AbsoluteFill style={{ backgroundColor: V16_CHARCOAL, overflow: "hidden" }}>
      {/* Audio tracks */}
      {timeline.audio_master_src && (
        <Audio src={resolveV16MediaSrc(timeline.audio_master_src)} />
      )}
      {timeline.bgm_src && (
        <Audio
          src={resolveV16MediaSrc(timeline.bgm_src)}
          volume={typeof timeline.bgm_volume === "number" ? timeline.bgm_volume : 0.16}
        />
      )}
      {(timeline.sfx_tracks || []).map((sfx, idx) => (
        <Sequence key={`sfx-${idx}`} from={Math.max(0, sfx.start_frame || 0)} durationInFrames={sfx.duration_frames || 90}>
          <Audio src={resolveV16MediaSrc(sfx.src)} volume={sfx.volume ?? 0.32} />
        </Sequence>
      ))}

      {/* Content beats strictly clipped before mandatory outro */}
      {(timeline.beats || []).map((beat) => {
        const safeStart = Math.max(0, beat.start_frame);
        if (safeStart >= outroStart) return null;
        const safeDur = Math.max(1, Math.min(beat.duration_frames, outroStart - safeStart));
        return (
          <Sequence key={`beat-${beat.id}`} from={safeStart} durationInFrames={safeDur}>
            <BeatRenderer
              beat={{ ...beat, duration_frames: safeDur }}
              formatId={timeline.format_id}
              nichePalette={nichePalette}
              showConstantSubtitles={showConstantSubtitles}
            />
          </Sequence>
        );
      })}

      {/* Permanently locked subtle paper-grain overlay */}
      <svg
        viewBox="0 0 1080 1920"
        style={{
          position: "absolute",
          inset: 0,
          width: "100%",
          height: "100%",
          opacity: 0.06,
          pointerEvents: "none",
          zIndex: 60,
          mixBlendMode: "overlay",
        }}
      >
        <filter id="v16PaperGrain">
          <feTurbulence
            type="fractalNoise"
            baseFrequency="0.82"
            numOctaves="2"
            seed={(Math.floor(frame / 3) % 12) + 1}
          />
        </filter>
        <rect
          x={-grainOffsetX}
          y={-grainOffsetY}
          width={1260}
          height={2100}
          filter="url(#v16PaperGrain)"
        />
      </svg>

      {/* Permanently locked Newspaper Exclusive dark charcoal + yellow masthead */}
      {!inOutro && (
        <div
          style={{
            position: "absolute",
            top: 0,
            left: 0,
            right: 0,
            padding: "46px 48px 18px",
            background: "linear-gradient(180deg, rgba(20,21,24,0.92) 0%, rgba(20,21,24,0.55) 75%, rgba(20,21,24,0) 100%)",
            pointerEvents: "none",
            zIndex: 70,
          }}
        >
          <DiegeticMasthead
            label="NEWSPAPER EXCLUSIVE"
            handle={timeline.handle || "@newspaper.exclusive"}
            color={V16_YELLOW}
            borderColor="rgba(245,184,46,0.55)"
            style={{ fontSize: 20, letterSpacing: 2.2, opacity: 0.96 }}
          />
        </div>
      )}

      {/* Permanently locked subtle corner watermark */}
      {!inOutro && (
        <div
          style={{
            position: "absolute",
            right: 40,
            bottom: 54,
            padding: "6px 14px",
            borderRadius: 4,
            backgroundColor: "rgba(20,21,24,0.55)",
            border: "1px solid rgba(245,184,46,0.32)",
            color: "rgba(245,241,232,0.58)",
            fontFamily: "'Consolas', monospace",
            fontSize: 16,
            letterSpacing: 1.2,
            pointerEvents: "none",
            zIndex: 72,
          }}
        >
          {timeline.handle || "@newspaper.exclusive"}
        </div>
      )}

      {/* Permanently locked original dark-charcoal/yellow Newspaper Exclusive outro (1.8-2.5s) */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          zIndex: 90,
          pointerEvents: "none",
          backgroundColor: inOutro ? V16_CHARCOAL : "transparent",
        }}
      >
        <LiveEditionBrand
          brandName={timeline.outro?.brand_name || "NEWSPAPER EXCLUSIVE"}
          handle={timeline.outro?.handle || timeline.handle || "@newspaper.exclusive"}
          issueLabel={timeline.outro?.issue_label || timeline.issue_label || "LIVE EDITION"}
          ctaText={timeline.outro?.cta_text || "Follow for the next exclusive"}
          surfaceColor={V16_CHARCOAL}
          inkColor={V16_CREAM}
          accentColor={V16_YELLOW}
          showPill={false}
          showTicker={false}
          showOutro={true}
          outroDurationSec={outroSec}
        />

        {/* Continuous gentle motion sweep during outro so tail is never frozen */}
        {inOutro && (
          <>
            <div
              style={{
                position: "absolute",
                top: 0,
                bottom: 0,
                left: `${interpolate(outroProgress, [0, 1], [-30, 118])}%`,
                width: "26%",
                background:
                  "linear-gradient(90deg, transparent 0%, rgba(245,184,46,0.14) 50%, transparent 100%)",
                transform: "skewX(-16deg)",
              }}
            />
            <div
              style={{
                position: "absolute",
                left: 84,
                right: 84,
                bottom: 132,
                height: 6,
                borderRadius: 99,
                backgroundColor: "rgba(245,241,232,0.18)",
                overflow: "hidden",
              }}
            >
              <div
                style={{
                  width: `${Math.round(outroProgress * 100)}%`,
                  height: "100%",
                  backgroundColor: V16_YELLOW,
                }}
              />
            </div>
          </>
        )}
      </div>
    </AbsoluteFill>
  );
};

export default V16CinemaEpisode;
