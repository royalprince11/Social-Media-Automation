export type StyleDNAName = "breaking_news" | "deep_explainer" | "finance_elite" | "comedy_punch";

export interface StyleDNA {
  name: StyleDNAName;
  bg: string;
  bgAlt: string;
  surface: string;
  accent: string;
  accentSoft: string;
  secondary: string;
  highlightBg: string;
  highlightText: string;
  text: string;
  muted: string;
  gridColor: string;
}

export const STYLE_DNA_PRESETS: Record<StyleDNAName, StyleDNA> = {
  breaking_news: {
    name: "breaking_news",
    bg: "#09070A",
    bgAlt: "#160A0E",
    surface: "rgba(22, 12, 16, 0.88)",
    accent: "#EF4444",
    accentSoft: "rgba(239, 68, 68, 0.22)",
    secondary: "#F59E0B",
    highlightBg: "#FACC15",
    highlightText: "#09090B",
    text: "#F8FAFC",
    muted: "#94A3B8",
    gridColor: "rgba(255,255,255,0.04)",
  },
  deep_explainer: {
    name: "deep_explainer",
    bg: "#0B0907",
    bgAlt: "#19130D",
    surface: "rgba(22, 18, 13, 0.90)",
    accent: "#F59E0B",
    accentSoft: "rgba(245, 158, 11, 0.22)",
    secondary: "#38BDF8",
    highlightBg: "#F59E0B",
    highlightText: "#0B0907",
    text: "#F8FAFC",
    muted: "#CBD5E1",
    gridColor: "rgba(245, 158, 11, 0.06)",
  },
  finance_elite: {
    name: "finance_elite",
    bg: "#040D0A",
    bgAlt: "#0A1E16",
    surface: "rgba(10, 28, 21, 0.90)",
    accent: "#10B981",
    accentSoft: "rgba(16, 185, 129, 0.22)",
    secondary: "#FACC15",
    highlightBg: "#10B981",
    highlightText: "#040D0A",
    text: "#F8FAFC",
    muted: "#94A3B8",
    gridColor: "rgba(16, 185, 129, 0.06)",
  },
  comedy_punch: {
    name: "comedy_punch",
    bg: "#0B0714",
    bgAlt: "#1B1032",
    surface: "rgba(25, 16, 46, 0.90)",
    accent: "#FACC15",
    accentSoft: "rgba(250, 204, 21, 0.24)",
    secondary: "#FB7185",
    highlightBg: "#FACC15",
    highlightText: "#0B0714",
    text: "#FFFFFF",
    muted: "#CBD5E1",
    gridColor: "rgba(255,255,255,0.05)",
  },
};