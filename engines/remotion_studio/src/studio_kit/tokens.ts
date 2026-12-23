import type { StudioNicheWorld, StudioPalette } from "./types";

/* Exact UPI-Canada v15 core design tokens (src/episodes/upi_canada_v1/theme.ts) */
export const FINANCE_THEME = {
  bg: "#F7F4ED",
  bgGrid: "rgba(16, 24, 32, 0.045)",
  surface: "#FFFFFF",
  surfaceAlt: "#EFECE4",
  ink: "#101820",
  muted: "#475467",
  line: "rgba(16, 24, 32, 0.14)",
  emerald: "#065F46",
  emeraldMid: "#047857",
  emeraldBright: "#10B981",
  emeraldSoft: "#ECFDF5",
  amber: "#B45309",
  amberBright: "#F59E0B",
  amberSoft: "#FEF3C7",
  crimson: "#B91C1C",
  crimsonSoft: "#FEE2E2",
  shadow: "0 18px 42px rgba(16, 24, 32, 0.08)",
  cardRadius: 20,
} as const;

export const FONT_SANS =
  "'Nirmala UI', 'Noto Sans Devanagari', 'Poppins', Inter, -apple-system, 'Segoe UI', sans-serif";
export const FONT_SERIF =
  "'Georgia', 'Times New Roman', 'Nirmala UI', serif";
export const FONT_DISPLAY =
  "'Anton', 'Poppins', 'Nirmala UI', sans-serif";
export const FONT_MONO = "'Consolas', 'Courier New', monospace";

export const CLAMP = {
  extrapolateLeft: "clamp" as const,
  extrapolateRight: "clamp" as const,
};

export const STAGE_BOX = {
  top: 176,
  bottom: 424, // 1920 - 1496 = 424 -> stage strictly y: 176..1496 (1320px tall)
  left: 44,
  right: 44,
} as const;

export const NICHE_PALETTES: Record<StudioNicheWorld, StudioPalette> = {
  finance_policy: {
    world: "finance_policy",
    darkBg: "#171614",
    creamBg: "#F7F4ED",
    inkDark: "#FAF5E8",
    inkCream: "#1A1714",
    primary: "#065F46",
    primaryBright: "#6EE7B7",
    primarySoft: "#ECFDF5",
    accent: "#B45309",
    accentBright: "#FCD34D",
    accentSoft: "#FEF3C7",
    crimson: "#B91C1C",
    crimsonSoft: "#FEE2E2",
    darkMood: "dark_mat",
  },
  crime_noir: {
    world: "crime_noir",
    darkBg: "#0E0D0F",
    creamBg: "#F3ECE0",
    inkDark: "#F8FAFC",
    inkCream: "#181512",
    primary: "#991B1B",
    primaryBright: "#FCA5A5",
    primarySoft: "#FEF2F2",
    accent: "#B45309",
    accentBright: "#FBBF24",
    accentSoft: "#FEF3C7",
    crimson: "#DC2626",
    crimsonSoft: "#FEE2E2",
    darkMood: "dark_mat",
  },
  tech_ai: {
    world: "tech_ai",
    darkBg: "#0B1120",
    creamBg: "#F3F4F0",
    inkDark: "#F8FAFC",
    inkCream: "#111827",
    primary: "#0E7490",
    primaryBright: "#67E8F9",
    primarySoft: "#ECFEFF",
    accent: "#4D7C0F",
    accentBright: "#BEF264",
    accentSoft: "#ECFCCB",
    crimson: "#BE123C",
    crimsonSoft: "#FFE4E6",
    darkMood: "dark_mat",
  },
  space_science: {
    world: "space_science",
    darkBg: "#050814",
    creamBg: "#F5F1E6",
    inkDark: "#F8FAFC",
    inkCream: "#111827",
    primary: "#0369A1",
    primaryBright: "#7DD3FC",
    primarySoft: "#F0F9FF",
    accent: "#B45309",
    accentBright: "#FCD34D",
    accentSoft: "#FEF3C7",
    crimson: "#DC2626",
    crimsonSoft: "#FEE2E2",
    darkMood: "dark_mat",
  },
  sports_culture: {
    world: "sports_culture",
    darkBg: "#0D1117",
    creamBg: "#F7F3EA",
    inkDark: "#F8FAFC",
    inkCream: "#111827",
    primary: "#C2410C",
    primaryBright: "#FDBA74",
    primarySoft: "#FFF7ED",
    accent: "#15803D",
    accentBright: "#86EFAC",
    accentSoft: "#F0FDF4",
    crimson: "#B91C1C",
    crimsonSoft: "#FEE2E2",
    darkMood: "dark_mat",
  },
  history_archive: {
    world: "history_archive",
    darkBg: "#241C14",
    creamBg: "#EFE3C8",
    inkDark: "#FAF5E8",
    inkCream: "#292018",
    primary: "#9A3412",
    primaryBright: "#FDBA74",
    primarySoft: "#FFF7ED",
    accent: "#92400E",
    accentBright: "#FCD34D",
    accentSoft: "#FEF3C7",
    crimson: "#991B1B",
    crimsonSoft: "#FEE2E2",
    darkMood: "dark_mat",
  },
};

export function getPalette(world?: StudioNicheWorld): StudioPalette {
  if (world && world in NICHE_PALETTES) return NICHE_PALETTES[world];
  return NICHE_PALETTES.finance_policy;
}
