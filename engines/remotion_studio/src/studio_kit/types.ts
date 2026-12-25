import { staticFile } from "remotion";
import type { DeskMood } from "../components/EditorialDeskKit";

export type StudioTemplateName =
  | "HeroPoster"
  | "MapOrGlobeCorridor"
  | "NewspaperQuote"
  | "NewspaperBroadsheet"
  | "CollageGrid"
  | "BarChart3D"
  | "CounterSkyline"
  | "WaffleGrid3D"
  | "SplitCompare"
  | "PinnedTimeline"
  | "OutroCard"
  | "VerticalCrossSection"
  | "NumberedCauseCards"
  | "MapPinPolaroid"
  | "AccountabilityStack"
  | "VideoClipBeat"
  | "SocialPostCard";

export type StudioRenderMode = "cloud_2d" | "local_3d";

/** 8 distinct niche theme packs + legacy aliases mapped seamlessly in tokens.ts */
export type StudioNicheWorld =
  | "ai_tech"
  | "geopolitics"
  | "cricket_sports"
  | "bollywood_ent"
  | "finance_business"
  | "breaking_disaster"
  | "india_stories"
  | "history_culture"
  | "finance_policy"
  | "crime_noir"
  | "tech_ai"
  | "space_science"
  | "sports_culture"
  | "history_archive";

export type StudioBeatTheme = "dark" | "cream";

export interface StudioCaptionWord {
  text: string;
  startFrame: number;
  endFrame: number;
}

export interface StudioCaptionSeg {
  startFrame: number;
  endFrame: number;
  words: StudioCaptionWord[];
}

export interface StudioBarItem {
  label: string;
  valueLabel: string;
  value: number;
  isPeak?: boolean;
}

export interface StudioCollageItem {
  name: string;
  sub?: string;
  highlight?: boolean;
}

export interface StudioTimelineItem {
  date: string;
  title: string;
  desc: string;
}

export interface StudioMetricChip {
  label: string;
  sub?: string;
}

export interface StudioSfxPaths {
  whoosh?: string;
  pop?: string;
  paper?: string;
  impact?: string;
  tick?: string;
}

export interface StudioBeatSpec {
  id: number;
  template: StudioTemplateName;
  theme?: StudioBeatTheme;
  start_frame: number;
  duration_frames: number;
  eyebrow?: string;
  headline: string;
  accent_word?: string;
  subline?: string;
  badge?: string;
  stamp?: string;
  source_credit?: string;
  /** Optional neutral icon mode for SplitCompare (never bank-wire by default) */
  icon?: "none" | "versus" | "arrow" | "money" | "clock";
  /** Only render hand-drawn pointer shapes when explicitly aligned to a graphic card */
  show_annotations?: boolean;
  /** Relative path under public/ (e.g. episodes/foo/photo_01.jpg) OR https/data URI OR empty string */
  photo?: string;
  secondary_photo?: string;
  cutout_photo?: string;
  photo_credit?: string;
  object_position?: string;
  subject_type?: "person" | "scene" | "object" | "graphic";
  photo_aspect?: number;
  /* HeroPoster / OutroCard / CounterSkyline / BarChart3D / WaffleGrid3D */
  stat_value?: string;
  stat_label?: string;
  stat_prefix?: string;
  stat_suffix?: string;
  stat_from?: number;
  stat_to?: number;
  stat_decimals?: number;
  secondary_stat_label?: string;
  secondary_stat_prefix?: string;
  secondary_stat_suffix?: string;
  secondary_stat_from?: number;
  secondary_stat_to?: number;
  /* MapOrGlobeCorridor */
  from_label?: string;
  from_sub?: string;
  to_label?: string;
  to_sub?: string;
  from_coords?: [number, number];
  to_coords?: [number, number];
  distance_label?: string;
  highlight_india?: boolean;
  /* NewspaperQuote */
  masthead?: string;
  date_label?: string;
  quote?: string;
  highlight_phrase?: string;
  quote_author?: string;
  quote_role?: string;
  /* CollageGrid */
  collage_items?: StudioCollageItem[];
  footnote_left?: string;
  footnote_right?: string;
  /* BarChart3D */
  bars?: StudioBarItem[];
  /* WaffleGrid3D */
  waffle_caption_left?: string;
  waffle_caption_right?: string;
  waffle_highlight_count?: number;
  waffle_sub_number?: string;
  waffle_sub_unit?: string;
  waffle_sub_desc?: string;
  /* SplitCompare */
  old_title?: string;
  old_badge?: string;
  old_tags?: string[];
  old_desc?: string;
  new_title?: string;
  new_badge?: string;
  new_from_code?: string;
  new_to_code?: string;
  new_desc?: string;
  /* PinnedTimeline */
  timeline_items?: StudioTimelineItem[];
  /* VerticalCrossSection */
  depth_unit?: string;
  depth_layers?: Array<{ depth: string; label: string; highlight?: boolean }>;
  highlight_zone_label?: string;
  highlight_zone_value?: string;
  highlight_zone_sub?: string;
  secondary_marker_label?: string;
  secondary_marker_value?: string;
  /* NumberedCauseCards */
  cause_cards?: Array<{ code?: string; title: string; desc: string; color?: string }>;
  /* MapPinPolaroid */
  pin_coords?: [number, number];
  pin_label?: string;
  pin_region?: string;
  profile_lines?: Array<{ label: string; value: string }>;
  /* AccountabilityStack */
  verdict_label?: string;
  verdict_value?: string;
  verdict_desc?: string;
  audit_label?: string;
  audit_title?: string;
  audit_desc?: string;
  directive_label?: string;
  directive_text?: string;
  /* VideoClipBeat */
  video_src?: string;
  clip_credit?: string;
  /* SocialPostCard */
  post_platform?: "x" | "instagram" | "official_press";
  post_author?: string;
  post_handle?: string;
  post_verified?: boolean;
  post_date?: string;
  post_text?: string;
  post_highlight?: string;
  post_dark?: boolean;
  /* Shared chips */
  chips?: StudioMetricChip[];
}

export interface StudioPalette {
  world: StudioNicheWorld;
  darkBg: string;
  creamBg: string;
  inkDark: string;
  inkCream: string;
  primary: string;
  primaryBright: string;
  primarySoft: string;
  accent: string;
  accentBright: string;
  accentSoft: string;
  crimson: string;
  crimsonSoft: string;
  darkMood: DeskMood;
  fontDisplay: string;
  fontBody: string;
  textureStyle: "grid" | "press" | "stadium" | "spotlight" | "editorial" | "hazard" | "parchment";
  bgmTrack: "tense_doc" | "tech_pulse" | "warm_editorial";
}

export interface StudioKitProps {
  title: string;
  kicker?: string;
  niche_world?: StudioNicheWorld;
  renderMode?: StudioRenderMode;
  fps?: number;
  total_frames: number;
  /** Outro tail appended after the final spoken beat (default 54 frames = 1.8s @ 30fps) */
  outro_tail_frames?: number;
  outro_cta?: string;
  /** Optional relative path under public/ (or https URI) to ducked BGM MP3/WAV */
  bgm_src?: string;
  bgm_volume?: number;
  beats: StudioBeatSpec[];
  captions?: StudioCaptionSeg[];
  sfx_paths?: StudioSfxPaths;
  sfx_volume?: number;
}

export const CREAM_DEFAULT_TEMPLATES: ReadonlySet<StudioTemplateName> = new Set([
  "NewspaperQuote",
  "PinnedTimeline",
]);

export function resolveMediaSrc(raw?: string): string {
  const s = String(raw || "").trim();
  if (!s) return "";
  if (s.startsWith("http://") || s.startsWith("https://") || s.startsWith("data:")) {
    return s;
  }
  return staticFile(s.replace(/^\/+/, ""));
}

/** Smart head-safe focal positioning: top-weighted for people, balanced center-top otherwise. */
export function resolveObjectPosition(
  beat: Pick<StudioBeatSpec, "object_position" | "subject_type">,
  fallback = "50% 35%"
): string {
  if (beat.object_position && String(beat.object_position).trim()) {
    return String(beat.object_position).trim();
  }
  if (beat.subject_type === "person") return "50% 20%";
  return fallback;
}

/** Format numeric counters with Indian commas and clean spacing before multi-letter units (e.g., "10,000 GPUs"). */
export function formatStatWithUnit(
  value: number,
  decimals = 0,
  prefix = "",
  suffix = ""
): string {
  const dec = Math.max(0, Math.min(4, Math.round(decimals || 0)));
  const numStr = value.toLocaleString("en-IN", {
    minimumFractionDigits: dec,
    maximumFractionDigits: dec,
  });
  const rawSuf = String(suffix || "");
  const trimSuf = rawSuf.trim();
  const needsSpace = trimSuf.length >= 2 && /^[A-Za-z]/.test(trimSuf) && !/^(cr|lk|bn|mn|kg|km|gb|tb|mb|mw|gw|kw|rs|hr|ms)$/i.test(trimSuf) && !rawSuf.startsWith(" ");
  const sufOut = needsSpace ? ` ${trimSuf}` : rawSuf;
  return `${prefix || ""}${numStr}${sufOut}`;
}

/** Clean pre-formatted stat string so e.g. "10000GPUs" -> "10,000 GPUs". */
export function normalizeStatString(raw?: string): string {
  const s = String(raw || "").trim();
  if (!s) return "";
  const m = s.match(/^([^\d\-+]*)(\d+(?:\.\d+)?)\s*([A-Za-z%]+.*)$/);
  if (!m) return s;
  const [, pre, numPart, rest] = m;
  const n = Number(numPart);
  if (!Number.isFinite(n)) return s;
  const dec = numPart.includes(".") ? numPart.split(".")[1].length : 0;
  const formatted = n >= 1000 ? n.toLocaleString("en-IN", { minimumFractionDigits: dec, maximumFractionDigits: dec }) : numPart;
  const rTrim = rest.trim();
  const needsSpace = rTrim.length >= 2 && /^[A-Za-z]/.test(rTrim) && !/^(cr|lk|bn|mn|kg|km|gb|tb|mb|mw|gw|kw|ms|bps)$/i.test(rTrim);
  return `${pre}${formatted}${needsSpace ? " " : ""}${rTrim}`;
}

export function isCreamBeat(beat: Pick<StudioBeatSpec, "template" | "theme">): boolean {
  if (beat.theme === "cream") return true;
  if (beat.theme === "dark") return false;
  return CREAM_DEFAULT_TEMPLATES.has(beat.template);
}

/** Return unique, non-empty chips only (zero placeholder/repeated fallback text). */
export function cleanUniqueChips(
  chips?: StudioMetricChip[],
  limit = 3
): StudioMetricChip[] {
  const seen = new Set<string>();
  const out: StudioMetricChip[] = [];
  for (const c of chips || []) {
    const label = String(c?.label || "").trim();
    if (!label) continue;
    const k = label.toLowerCase();
    if (seen.has(k)) continue;
    seen.add(k);
    const sub = String(c?.sub || "").trim();
    out.push(sub ? { label, sub } : { label });
    if (out.length >= limit) break;
  }
  return out;
}

export function resolveDeskMood(
  beat: Pick<StudioBeatSpec, "template" | "theme">,
  palette: StudioPalette
): DeskMood {
  if (isCreamBeat(beat)) return "warm_archive";
  if (beat.template === "CollageGrid") return "corkboard";
  return palette.darkMood;
}
