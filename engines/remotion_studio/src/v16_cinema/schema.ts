import { staticFile } from "remotion";
import type { StudioBarItem, StudioNicheWorld, StudioTimelineItem } from "../studio_kit/types";

export type V16FormatId = "format_a" | "format_b" | "format_c_tech";

export type V16MediaKind =
  | "photo"
  | "video"
  | "depth3d"
  | "real_3d"
  | "i2v"
  | "ai_still"
  | "meme"
  | "graphic";

export type V16MediaBadge = "FILE PHOTO" | "AI IMAGE" | "ARCHIVE" | "3D VIEW" | "LIVE DATA" | "";

export type V16TransitionType = "none" | "ink_splatter" | "page_curl" | "slide_left";

export type V16BeatType =
  | "full_bleed"
  | "extruded_map"
  | "dashed_media"
  | "route_tracker"
  | "vector_tile"
  | "numbered_pin"
  | "torn_paper"
  | "evidence_pin"
  | "parallax_cutout"
  | "headline_cutout"
  | "magnifying_reveal"
  | "real_globe_arc"
  | "bar_chart_3d"
  | "waffle_grid_3d"
  | "split_compare"
  | "newspaper_quote"
  | "social_post";

export interface V16ImpactWord {
  text: string;
  start_frame: number;
  end_frame: number;
  accent?: "white" | "red" | "yellow";
}

export interface V16MapPin {
  label: string;
  coords: [number, number]; // [lon, lat]
  sub?: string;
  number?: string;
  highlight?: boolean;
}

export interface V16CalloutPin {
  number: string;
  label: string;
  x_pct: number;
  y_pct: number;
  tone?: "red" | "yellow" | "white";
}

export interface V16Beat {
  id: number;
  type: V16BeatType;
  start_frame: number;
  duration_frames: number;
  media_kind?: V16MediaKind;
  transition?: V16TransitionType;
  eyebrow?: string;
  headline: string;
  subline?: string;
  accent_word?: string;
  media_url?: string;
  secondary_media_url?: string;
  cutout_url?: string;
  is_video?: boolean;
  secondary_is_video?: boolean;
  badge?: V16MediaBadge;
  source_credit?: string;
  stamp_text?: string;
  stamp_tone?: "red" | "white" | "yellow";
  // ExtrudedStateMap3D / RealGlobeArc / RouteTracker
  map_mode?: "vibrant" | "monochrome";
  map_pins?: V16MapPin[];
  from_label?: string;
  from_sub?: string;
  to_label?: string;
  to_sub?: string;
  from_coords?: [number, number];
  to_coords?: [number, number];
  distance_label?: string;
  route_icon?: "plane" | "train" | "truck" | "ship" | "pin";
  route_color?: string;
  // VectorExplainerTile
  icon_name?:
    | "cpu"
    | "globe"
    | "landmark"
    | "shield"
    | "flame"
    | "zap"
    | "trend"
    | "alert"
    | "lock"
    | "rocket"
    | "radio"
    | "database"
    | "clock";
  tile_stat?: string;
  tile_stat_label?: string;
  tile_points?: string[];
  // NumberedPinAndStamp
  callout_pins?: V16CalloutPin[];
  // HandDrawnCircle highlight
  highlight_circle?: {
    x_pct: number;
    y_pct: number;
    rx?: number;
    ry?: number;
    arrow_from?: [number, number];
  };
  // Reused studio_kit payloads
  bars?: StudioBarItem[];
  stat_value?: string;
  stat_label?: string;
  stat_to?: number;
  stat_suffix?: string;
  left_title?: string;
  left_val?: string;
  right_title?: string;
  right_val?: string;
  quote?: string;
  quote_author?: string;
  quote_role?: string;
  highlight_phrase?: string;
  publication?: string;
  date_label?: string;
  social_handle?: string;
  social_name?: string;
  social_text?: string;
  social_time?: string;
  timeline_items?: StudioTimelineItem[];
  impact_words?: V16ImpactWord[];
}

export interface V16OutroConfig {
  duration_sec?: number; // clamped strictly to [1.8, 2.5], default 2.2
  brand_name?: string;
  handle?: string;
  issue_label?: string;
  cta_text?: string;
}

export interface V16AudioTrack {
  src: string;
  volume?: number;
  start_frame?: number;
  duration_frames?: number;
}

export interface V16Timeline {
  schema_version: "v16.1";
  episode_id: string;
  format_id: V16FormatId;
  niche?: StudioNicheWorld;
  fps?: number;
  width?: number;
  height?: number;
  total_frames: number;
  title?: string;
  issue_label?: string;
  handle?: string;
  show_constant_subtitles?: boolean; // MUST remain false by default in v16
  audio_master_src?: string;
  bgm_src?: string;
  bgm_volume?: number;
  sfx_tracks?: V16AudioTrack[];
  beats: V16Beat[];
  outro?: V16OutroConfig;
}

export const V16_OUTRO_MIN_SEC = 1.8;
export const V16_OUTRO_MAX_SEC = 2.5;
export const V16_OUTRO_DEFAULT_SEC = 2.2;

export function resolveOutroDurationSec(raw?: number): number {
  const n = Number(raw);
  if (!Number.isFinite(n) || n <= 0) return V16_OUTRO_DEFAULT_SEC;
  return Math.max(V16_OUTRO_MIN_SEC, Math.min(V16_OUTRO_MAX_SEC, n));
}

export function resolveV16MediaSrc(url?: string): string {
  const s = String(url || "").trim();
  if (!s) return "";
  if (
    s.startsWith("http://") ||
    s.startsWith("https://") ||
    s.startsWith("data:") ||
    s.startsWith("file://")
  ) {
    return s;
  }
  return staticFile(s.replace(/^\/+/, ""));
}

export const V16_DEFAULT_TIMELINE: V16Timeline = {
  schema_version: "v16.1",
  episode_id: "v16_cinema_preview",
  format_id: "format_a",
  niche: "india_stories",
  fps: 30,
  width: 1080,
  height: 1920,
  total_frames: 366, // 10s content + 2.2s mandatory outro
  title: "NEWSPAPER EXCLUSIVE V16 PREVIEW",
  issue_label: "LIVE EDITION",
  handle: "@newspaper.exclusive",
  show_constant_subtitles: false,
  beats: [
    {
      id: 1,
      type: "extruded_map",
      start_frame: 0,
      duration_frames: 150,
      media_kind: "graphic",
      transition: "none",
      eyebrow: "BREAKING CORRIDOR",
      headline: "India Rail Freight Speed Shift",
      subline: "New dedicated tracks slash Delhi-Mumbai transit",
      map_mode: "vibrant",
      map_pins: [
        { label: "DELHI", coords: [77.21, 28.61], number: "01", highlight: true },
        { label: "MUMBAI", coords: [72.88, 19.08], number: "02", highlight: true },
      ],
      impact_words: [
        { text: "48 HRS", start_frame: 8, end_frame: 44, accent: "white" },
        { text: "TO 18 HRS", start_frame: 45, end_frame: 95, accent: "red" },
      ],
    },
    {
      id: 2,
      type: "route_tracker",
      start_frame: 150,
      duration_frames: 150,
      media_kind: "graphic",
      transition: "ink_splatter",
      eyebrow: "LOGISTICS TRACKER",
      headline: "Non-Stop Freight Express",
      from_label: "DADRI HUB",
      from_sub: "NCR",
      to_label: "JNPT PORT",
      to_sub: "MUMBAI",
      distance_label: "1,506 KM",
      route_icon: "train",
      stamp_text: "VERIFIED ROUTE",
      stamp_tone: "red",
    },
  ],
  outro: {
    duration_sec: 2.2,
    brand_name: "NEWSPAPER EXCLUSIVE",
    handle: "@newspaper.exclusive",
    issue_label: "LIVE EDITION",
    cta_text: "Follow for the next exclusive",
  },
};
