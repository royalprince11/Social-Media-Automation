export const CLAMP = {
  extrapolateLeft: "clamp" as const,
  extrapolateRight: "clamp" as const,
};

export const FONT_DISPLAY = "Anton, Impact, 'Arial Narrow', sans-serif";
export const FONT_SANS = "'Nirmala UI', 'Noto Sans Devanagari', Poppins, Inter, sans-serif";
export const FONT_SERIF = "Georgia, 'Times New Roman', serif";
export const FONT_MONO = "'Consolas', 'Courier New', monospace";

/** ai_tech Theme Pack — Deep Slate + Electric Cyan + Bitcoin Amber + Alert Crimson */
export const BTCQ_THEME = {
  bg: "#070D19",
  bgDeep: "#040812",
  steel: "#131F35",
  steelLine: "#233658",
  cream: "#F1F5F9",
  paper: "#EAE6DC",
  inkDark: "#F8FAFC",
  inkCream: "#0F172A",
  muted: "#94A3B8",
  cyan: "#22D3EE",
  cyanMid: "#0891B2",
  cyanSoft: "#ECFEFF",
  btcOrange: "#F7931A",
  amber: "#FBBF24",
  crimson: "#EF4444",
  crimsonDark: "#991B1B",
  emerald: "#10B981",
  emeraldBright: "#34D399",
  violet: "#8B5CF6",
};

/** Compatible with studio_kit SegmentedProgress, AdaptiveCaptions, SocialPostCard */
export const BTCQ_STUDIO_PALETTE = {
  world: "ai_tech" as const,
  darkBg: BTCQ_THEME.bg,
  creamBg: BTCQ_THEME.cream,
  inkDark: BTCQ_THEME.inkDark,
  inkCream: BTCQ_THEME.inkCream,
  primary: BTCQ_THEME.cyanMid,
  primaryBright: BTCQ_THEME.cyan,
  primarySoft: BTCQ_THEME.cyanSoft,
  accent: BTCQ_THEME.btcOrange,
  accentBright: BTCQ_THEME.amber,
  accentSoft: "#FEF3C7",
  crimson: BTCQ_THEME.crimson,
  crimsonSoft: "#FEE2E2",
  darkMood: "dark_mat" as const,
  fontDisplay: FONT_DISPLAY,
  fontBody: FONT_SANS,
  textureStyle: "grid" as const,
  bgmTrack: "tech_pulse" as const,
};

export const STAGE_BOX = {
  top: 176,
  bottom: 424, // strictly y: 176..1496 (1320px tall)
  left: 44,
  right: 44,
};
