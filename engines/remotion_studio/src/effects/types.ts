import { staticFile } from "remotion";
import type { SceneThemeTokens } from "../components/UniversalDataScenes";
import type { MotionPreset } from "../components/ScenarioMotionAddon";

export type MasterStyleId =
  | "newspaper_cream"
  | "newspaper_noir"
  | "docu_kinetic"
  | "briefing_finance"
  | "pulse_sports";

export type StageEffectId =
  | "fullbleed_depth"
  | "parallax_cutout"
  | "spotlight_focus"
  | "magnifying_reveal"
  | "torn_paper"
  | "evidence_pin"
  | "diagonal_split"
  | "kinetic_type";

export interface EffectStageProps {
  headline: string;
  eyebrow?: string;
  subline?: string;
  statValue?: string;
  statLabel?: string;
  leftTitle?: string;
  leftVal?: string;
  rightTitle?: string;
  rightVal?: string;
  imageUrl?: string;
  cutoutUrl?: string;
  sourceCredit?: string;
  isVerified?: boolean;
  theme: SceneThemeTokens & { masterStyle?: MasterStyleId | string };
  motionPreset?: MotionPreset;
  durationFrames?: number;
  beatIdx?: number;
  highlightPhrase?: string;
}

export const SAFE_TOP = 152;
export const SAFE_BOTTOM = 368;
export const CLAMP = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };

export const FONT_DEVANAGARI_SANS =
  "'Nirmala UI', 'Noto Sans Devanagari', 'Poppins', Inter, -apple-system, 'Segoe UI', sans-serif";
export const FONT_SERIF =
  "'Georgia', 'Times New Roman', 'Nirmala UI', 'Noto Sans Devanagari', serif";
export const FONT_DISPLAY =
  "'Anton', 'Poppins', 'Nirmala UI', 'Noto Sans Devanagari', sans-serif";
export const FONT_MONO = "'Consolas', 'Courier New', monospace";

export function isDevanagariText(txt: string): boolean {
  return /[\u0900-\u097F]/.test(String(txt || ""));
}

export function resolveStageMedia(url?: string): string {
  const s = String(url || "").trim();
  if (!s) return "";
  if (s.startsWith("http://") || s.startsWith("https://") || s.startsWith("data:")) return s;
  return staticFile(s.replace(/^\/+/, ""));
}

export function getMasterStyle(theme: SceneThemeTokens & { masterStyle?: string }): MasterStyleId {
  const explicit = String(theme.masterStyle || "").toLowerCase();
  if (
    explicit === "newspaper_cream" ||
    explicit === "newspaper_noir" ||
    explicit === "docu_kinetic" ||
    explicit === "briefing_finance" ||
    explicit === "pulse_sports"
  ) {
    return explicit;
  }
  if (theme.arch === "noir_dossier") return "newspaper_noir";
  if (theme.arch === "vox_editorial" || theme.isLight) return "newspaper_cream";
  if (theme.arch === "newsroom_split") return "briefing_finance";
  if (theme.arch === "modern_creator") return "pulse_sports";
  return "docu_kinetic";
}

export function getMasterPalette(style: MasterStyleId, theme: SceneThemeTokens) {
  switch (style) {
    case "newspaper_cream":
      return {
        bg: "#F3EDE0",
        desk: "#E4DAC6",
        surface: "#FCF9F2",
        ink: "#141416",
        muted: "#524E45",
        accent: "#B91C1C",
        secondary: "#D97706",
        glassBg: "rgba(252, 249, 242, 0.88)",
        glassBorder: "rgba(20, 20, 22, 0.25)",
        isLight: true,
        isNoir: false,
      };
    case "newspaper_noir":
      return {
        bg: "#111113",
        desk: "#0B0B0D",
        surface: "#18181B",
        ink: "#F1ECE1",
        muted: "#A1A1AA",
        accent: "#DC2626",
        secondary: "#F59E0B",
        glassBg: "rgba(24, 24, 27, 0.82)",
        glassBorder: "rgba(245, 158, 11, 0.38)",
        isLight: false,
        isNoir: true,
      };
    case "briefing_finance":
      return {
        bg: "#F6F4EF",
        desk: "#EAE6DC",
        surface: "#FFFFFF",
        ink: "#111827",
        muted: "#4B5563",
        accent: "#059669",
        secondary: "#B45309",
        glassBg: "rgba(255, 255, 255, 0.86)",
        glassBorder: "rgba(5, 150, 105, 0.28)",
        isLight: true,
        isNoir: false,
      };
    case "pulse_sports":
      return {
        bg: "#09090B",
        desk: "#050506",
        surface: "#131316",
        ink: "#FFFFFF",
        muted: "#A1A1AA",
        accent: theme.accent || "#F97316",
        secondary: "#FACC15",
        glassBg: "rgba(18, 18, 22, 0.78)",
        glassBorder: "rgba(255, 255, 255, 0.22)",
        isLight: false,
        isNoir: false,
      };
    case "docu_kinetic":
    default:
      return {
        bg: "#050608",
        desk: "#030405",
        surface: "#0F1014",
        ink: "#F8FAFC",
        muted: "#9CA3AF",
        accent: theme.accent || "#38BDF8",
        secondary: theme.secondary || "#A78BFA",
        glassBg: "rgba(15, 17, 24, 0.72)",
        glassBorder: "rgba(255, 255, 255, 0.20)",
        isLight: false,
        isNoir: false,
      };
  }
}

export function headlineFontSize(txt: string, base: number): number {
  const n = String(txt || "").trim().length;
  if (n > 58) return Math.round(base * 0.62);
  if (n > 40) return Math.round(base * 0.74);
  if (n > 26) return Math.round(base * 0.86);
  return base;
}
