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

const PACK_AI_TECH: StudioPalette = {
  world: "ai_tech",
  darkBg: "#0A0F1A",
  creamBg: "#F1F5F9",
  inkDark: "#F8FAFC",
  inkCream: "#0F172A",
  primary: "#0891B2",
  primaryBright: "#22D3EE",
  primarySoft: "#ECFEFF",
  accent: "#7C3AED",
  accentBright: "#C4B5FD",
  accentSoft: "#F5F3FF",
  crimson: "#E11D48",
  crimsonSoft: "#FFE4E6",
  darkMood: "dark_mat",
  fontDisplay: FONT_DISPLAY,
  fontBody: FONT_SANS,
  textureStyle: "grid",
  bgmTrack: "tech_pulse",
};

const PACK_GEOPOLITICS: StudioPalette = {
  world: "geopolitics",
  darkBg: "#0F172A",
  creamBg: "#F4EDE1",
  inkDark: "#F8FAFC",
  inkCream: "#1C1917",
  primary: "#1E3A5F",
  primaryBright: "#93C5FD",
  primarySoft: "#EFF6FF",
  accent: "#B45309",
  accentBright: "#FCD34D",
  accentSoft: "#FEF3C7",
  crimson: "#B91C1C",
  crimsonSoft: "#FEE2E2",
  darkMood: "dark_mat",
  fontDisplay: FONT_SERIF,
  fontBody: FONT_SANS,
  textureStyle: "press",
  bgmTrack: "tense_doc",
};

const PACK_CRICKET_SPORTS: StudioPalette = {
  world: "cricket_sports",
  darkBg: "#071124",
  creamBg: "#F7F4EA",
  inkDark: "#F8FAFC",
  inkCream: "#0F172A",
  primary: "#65A30D",
  primaryBright: "#A3E635",
  primarySoft: "#F7FEE7",
  accent: "#D97706",
  accentBright: "#FBBF24",
  accentSoft: "#FEF3C7",
  crimson: "#DC2626",
  crimsonSoft: "#FEE2E2",
  darkMood: "dark_mat",
  fontDisplay: FONT_DISPLAY,
  fontBody: FONT_SANS,
  textureStyle: "stadium",
  bgmTrack: "tech_pulse",
};

const PACK_BOLLYWOOD_ENT: StudioPalette = {
  world: "bollywood_ent",
  darkBg: "#180A21",
  creamBg: "#FDF2F8",
  inkDark: "#FFF7ED",
  inkCream: "#1E1B4B",
  primary: "#BE185D",
  primaryBright: "#F472B6",
  primarySoft: "#FCE7F3",
  accent: "#CA8A04",
  accentBright: "#FDE047",
  accentSoft: "#FEF9C3",
  crimson: "#E11D48",
  crimsonSoft: "#FFE4E6",
  darkMood: "dark_mat",
  fontDisplay: FONT_DISPLAY,
  fontBody: FONT_SANS,
  textureStyle: "spotlight",
  bgmTrack: "warm_editorial",
};

const PACK_FINANCE_BUSINESS: StudioPalette = {
  world: "finance_business",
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
  fontDisplay: FONT_DISPLAY,
  fontBody: FONT_SANS,
  textureStyle: "editorial",
  bgmTrack: "warm_editorial",
};

const PACK_BREAKING_DISASTER: StudioPalette = {
  world: "breaking_disaster",
  darkBg: "#0E1217",
  creamBg: "#F2EAE0",
  inkDark: "#F8FAFC",
  inkCream: "#181512",
  primary: "#DC2626",
  primaryBright: "#F87171",
  primarySoft: "#FEE2E2",
  accent: "#F59E0B",
  accentBright: "#FCD34D",
  accentSoft: "#FEF3C7",
  crimson: "#DC2626",
  crimsonSoft: "#FEE2E2",
  darkMood: "dark_mat",
  fontDisplay: FONT_DISPLAY,
  fontBody: FONT_SANS,
  textureStyle: "hazard",
  bgmTrack: "tense_doc",
};

const PACK_INDIA_STORIES: StudioPalette = {
  world: "india_stories",
  darkBg: "#1E1614",
  creamBg: "#FBF3E4",
  inkDark: "#FFF7ED",
  inkCream: "#1E1B4B",
  primary: "#C2410C",
  primaryBright: "#FB923C",
  primarySoft: "#FFEDD5",
  accent: "#3730A3",
  accentBright: "#A5B4FC",
  accentSoft: "#EEF2FF",
  crimson: "#B91C1C",
  crimsonSoft: "#FEE2E2",
  darkMood: "dark_mat",
  fontDisplay: FONT_DISPLAY,
  fontBody: FONT_SANS,
  textureStyle: "editorial",
  bgmTrack: "warm_editorial",
};

const PACK_HISTORY_CULTURE: StudioPalette = {
  world: "history_culture",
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
  darkMood: "warm_archive",
  fontDisplay: FONT_SERIF,
  fontBody: FONT_SANS,
  textureStyle: "parchment",
  bgmTrack: "tense_doc",
};

export const NICHE_PALETTES: Record<StudioNicheWorld, StudioPalette> = {
  // 8 primary Theme Packs
  ai_tech: PACK_AI_TECH,
  geopolitics: PACK_GEOPOLITICS,
  cricket_sports: PACK_CRICKET_SPORTS,
  bollywood_ent: PACK_BOLLYWOOD_ENT,
  finance_business: PACK_FINANCE_BUSINESS,
  breaking_disaster: PACK_BREAKING_DISASTER,
  india_stories: PACK_INDIA_STORIES,
  history_culture: PACK_HISTORY_CULTURE,
  // Legacy aliases cleanly mapped
  tech_ai: { ...PACK_AI_TECH, world: "tech_ai" },
  space_science: { ...PACK_AI_TECH, world: "space_science", primary: "#0369A1", primaryBright: "#7DD3FC" },
  sports_culture: { ...PACK_CRICKET_SPORTS, world: "sports_culture" },
  finance_policy: { ...PACK_FINANCE_BUSINESS, world: "finance_policy" },
  crime_noir: { ...PACK_BREAKING_DISASTER, world: "crime_noir" },
  history_archive: { ...PACK_HISTORY_CULTURE, world: "history_archive" },
};

export function getPalette(world?: StudioNicheWorld): StudioPalette {
  if (world && world in NICHE_PALETTES) return NICHE_PALETTES[world];
  return NICHE_PALETTES.finance_business;
}
