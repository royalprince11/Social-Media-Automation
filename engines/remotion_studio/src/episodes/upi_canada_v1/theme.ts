import { staticFile } from "remotion";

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
  bottom: 424, // 1920 - 1496 = 424 -> stage strictly 176..1496 (1320px tall)
  left: 44,
  right: 44,
} as const;

export const asset = (filename: string) =>
  staticFile(`episodes/upi_canada_v1/${filename}`);
