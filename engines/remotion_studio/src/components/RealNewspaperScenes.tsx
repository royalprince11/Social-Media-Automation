import React from "react";
import { AbsoluteFill, Img, OffthreadVideo, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";

const SERIF = "'Georgia', 'Times New Roman', serif";
const CONDENSED = "'Impact', 'Arial Narrow', 'Franklin Gothic Heavy', 'Segoe UI Black', sans-serif";
const SANS = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
const MONO = "'Consolas', 'Courier New', monospace";

function resolveMedia(url?: string): string {
  const s = String(url || "").trim();
  if (!s) return "";
  if (s.startsWith("http://") || s.startsWith("https://") || s.startsWith("data:")) return s;
  return staticFile(s.replace(/^\/+/, ""));
}

/** Subtle SVG/CSS newsprint grain overlay supporting both vintage cream and dark noir stocks */
const PaperGrain: React.FC<{ opacity?: number; isNoir?: boolean }> = ({ opacity = 0.08, isNoir = false }) => (
  <div
    style={{
      position: "absolute",
      inset: 0,
      opacity,
      pointerEvents: "none",
      backgroundImage: isNoir
        ? "radial-gradient(rgba(229,224,213,0.22) 0.75px, transparent 0.75px), radial-gradient(rgba(245,158,11,0.12) 0.6px, transparent 0.6px)"
        : "radial-gradient(rgba(43,38,35,0.28) 0.7px, transparent 0.7px), radial-gradient(rgba(120,105,85,0.2) 0.6px, transparent 0.6px)",
      backgroundSize: isNoir ? "11px 11px, 19px 19px" : "14px 14px, 23px 23px",
      backgroundPosition: "0 0, 7px 9px",
      mixBlendMode: isNoir ? "screen" : "multiply",
    }}
  />
);

/** Crisp halftone dot screen & ink press contrast layer for newspaper noir photos */
const HalftoneRasterOverlay: React.FC<{ isNoir?: boolean }> = ({ isNoir = false }) => (
  <>
    <div
      style={{
        position: "absolute",
        inset: 0,
        pointerEvents: "none",
        backgroundImage: isNoir
          ? "radial-gradient(circle, rgba(8,8,10,0.68) 1.2px, transparent 1.35px)"
          : "radial-gradient(circle, rgba(38,33,29,0.26) 0.9px, transparent 1.1px)",
        backgroundSize: isNoir ? "6px 6px" : "7px 7px",
        opacity: isNoir ? 0.62 : 0.32,
      }}
    />
    {isNoir && (
      <div
        style={{
          position: "absolute",
          inset: 0,
          pointerEvents: "none",
          background: "linear-gradient(180deg, rgba(18,18,22,0.18) 0%, rgba(220,38,38,0.08) 55%, rgba(9,9,12,0.52) 100%)",
        }}
      />
    )}
  </>
);

/* ============================================================================
 * 1. VintageFrontPageScene — Classic Full Broadsheet & Noir Broadsheet Edition
 * ============================================================================ */
export interface VintageFrontPageProps {
  masthead?: string;
  bannerText?: string;
  volumeText?: string;
  editionText?: string;
  dateText?: string;
  headline: string;
  subHeadline?: string;
  bodyText?: string;
  quoteText?: string;
  mediaUrl?: string;
  videoUrl?: string;
  sourceCredit?: string;
  durationFrames?: number;
  noir?: boolean;
  embedded?: boolean;
}

export const VintageFrontPageScene: React.FC<VintageFrontPageProps> = ({
  masthead = "THE CHRONICLE",
  bannerText = "BREAKING NEWS",
  volumeText = "SPECIAL DISPATCH",
  editionText = "ARCHIVE EDITION",
  dateText = "SPECIAL REPORT",
  headline,
  subHeadline = "",
  bodyText = "",
  quoteText = "",
  mediaUrl = "",
  videoUrl = "",
  sourceCredit = "",
  durationFrames = 150,
  noir = false,
  embedded = false,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(45, Number(durationFrames) || 150);

  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 240, mass: 0.65 } });
  const driftScale = interpolate(frame, [0, dur], [0.985, 1.018], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const hlSweep = interpolate(frame, [4, 18], [0, 100], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const src = resolveMedia(mediaUrl);
  const vidSrc = resolveMedia(videoUrl);
  const ink = noir ? "#ECE7DB" : "#26211D";
  const mutedInk = noir ? "#CBD5E1" : "#332C26";
  const paper = noir ? "#15161B" : "#EDE4D3";
  const ruleAccent = noir ? "#F59E0B" : ink;
  const redAccent = noir ? "#EF4444" : "#B91C1C";
  const effectiveMasthead = noir && masthead === "THE CHRONICLE" ? "THE NOIR CHRONICLE" : masthead;
  const _baseLead = (bodyText || subHeadline || headline).trim();
  const leadCopy = sourceCredit && _baseLead.length < 130 ? `${_baseLead} — ${sourceCredit}.` : _baseLead;
  const rightCopy = (subHeadline && subHeadline.trim() !== _baseLead ? subHeadline : (quoteText || headline)).trim();
  const finalQuote = (quoteText || subHeadline || headline).trim().slice(0, 86);

  return (
    <AbsoluteFill
      style={{
        background: embedded
          ? "transparent"
          : noir
            ? "radial-gradient(circle at 50% 42%, #1E1F26 0%, #090A0E 100%)"
            : "radial-gradient(circle at 50% 42%, #D4CAB5 0%, #B8AC94 100%)",
        padding: embedded ? "185px 46px 415px 46px" : "225px 72px 455px 72px",
        display: "flex",
        justifyContent: "center",
        alignItems: "stretch",
        overflow: "hidden",
      }}
    >
      <div
        style={{
          position: "relative",
          flex: 1,
          display: "flex",
          transform: `translateY(${(1 - enter) * 30}px) rotate(-1.3deg) scale(${driftScale})`,
          opacity: Math.min(1, enter * 1.6),
        }}
      >
        {/* Subtle underlying sheet for physical framed look */}
        <div
          style={{
            position: "absolute",
            inset: "12px -12px -12px 12px",
            backgroundColor: noir ? "#0D0E12" : "#CFC4AE",
            border: noir ? "1.5px solid rgba(245,158,11,0.28)" : "1.5px solid rgba(38,33,29,0.28)",
            transform: "rotate(2.1deg)",
            boxShadow: noir ? "0 30px 68px rgba(0, 0, 0, 0.72)" : "0 30px 68px rgba(20, 16, 12, 0.36)",
          }}
        />
        <div
          style={{
            flex: 1,
            backgroundColor: paper,
            color: ink,
            position: "relative",
            padding: "26px 32px 22px 32px",
            boxShadow: noir
              ? "0 24px 60px rgba(0, 0, 0, 0.75), inset 0 0 80px rgba(245, 158, 11, 0.06)"
              : "0 22px 52px rgba(20, 16, 12, 0.34), inset 0 0 72px rgba(139, 115, 85, 0.22)",
            border: noir ? "2.5px solid rgba(245,158,11,0.52)" : "2.5px solid rgba(38,33,29,0.52)",
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            overflow: "hidden",
          }}
        >
        <PaperGrain opacity={noir ? 0.26 : 0.14} isNoir={noir} />

        {/* Top double rule */}
        <div style={{ borderTop: `5px solid ${ink}`, borderBottom: `2px solid ${ruleAccent}`, height: 10 }} />

        {/* Massive condensed serif/editorial masthead */}
        <div
          style={{
            fontFamily: noir ? SERIF : CONDENSED,
            fontSize: effectiveMasthead.length > 13 ? 78 : 108,
            fontWeight: 900,
            lineHeight: 0.92,
            letterSpacing: "0.03em",
            textAlign: "center",
            textTransform: "uppercase",
            margin: "14px 0 12px 0",
            color: ink,
          }}
        >
          {effectiveMasthead}
        </div>

        {/* Dateline metadata strip */}
        <div
          style={{
            borderTop: `2.5px solid ${ink}`,
            borderBottom: `2.5px solid ${ruleAccent}`,
            padding: "8px 4px",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            fontFamily: SANS,
            fontSize: 17,
            fontWeight: 800,
            letterSpacing: "0.08em",
            textTransform: "uppercase",
            color: noir ? "#FDE68A" : ink,
          }}
        >
          <span>{volumeText}</span>
          <span style={{ fontSize: 22, color: redAccent }}>&#10035;</span>
          <span>{editionText}</span>
          <span style={{ fontSize: 22, color: redAccent }}>&#10035;</span>
          <span>{dateText}</span>
        </div>

        {/* Huge BREAKING NEWS serif banner */}
        <div
          style={{
            fontFamily: SERIF,
            fontSize: 64,
            fontWeight: 900,
            lineHeight: 1.0,
            letterSpacing: "0.04em",
            textAlign: "center",
            textTransform: "uppercase",
            padding: "14px 0 10px 0",
            borderBottom: `2px solid ${ink}`,
            color: noir ? redAccent : ink,
          }}
        >
          {bannerText}
        </div>
        <div style={{ borderBottom: `5px solid ${ruleAccent}`, height: 6, marginBottom: 22 }} />

        {/* 2-Column Editorial Grid */}
        <div style={{ flex: 1, display: "grid", gridTemplateColumns: "0.86fr 1.14fr", gap: 30, alignItems: "stretch" }}>
          {/* Left Column: Subhead + Italic Copy + Pull-Quote Box */}
          <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
            <div>
              <div
                style={{
                  fontFamily: SERIF,
                  fontSize: 34,
                  fontWeight: 800,
                  lineHeight: 1.14,
                  textTransform: "uppercase",
                  marginBottom: 14,
                  color: ink,
                }}
              >
                <span
                  style={{
                    backgroundImage: noir
                      ? `linear-gradient(120deg, rgba(220,38,38,0.72) ${hlSweep}%, transparent ${hlSweep}%)`
                      : `linear-gradient(120deg, rgba(253,224,71,0.72) ${hlSweep}%, transparent ${hlSweep}%)`,
                    padding: "0 4px",
                  }}
                >
                  {headline}
                </span>
              </div>
              <div
                style={{
                  fontFamily: SERIF,
                  fontStyle: "italic",
                  fontSize: 19.5,
                  lineHeight: 1.48,
                  textAlign: "justify",
                  color: mutedInk,
                }}
              >
                {leadCopy}
              </div>
            </div>

            {/* Bordered Pull-Quote Box */}
            <div
              style={{
                marginTop: 18,
                border: `2.5px solid ${ruleAccent}`,
                borderLeft: `6px solid ${redAccent}`,
                padding: "14px 16px",
                textAlign: "center",
                fontFamily: SERIF,
                fontSize: 20,
                fontWeight: 700,
                lineHeight: 1.25,
                textTransform: "uppercase",
                backgroundColor: noir ? "rgba(245,158,11,0.08)" : "rgba(255,255,255,0.22)",
                color: ink,
              }}
            >
              &ldquo;{finalQuote}&rdquo;
            </div>
          </div>

          {/* Right Column: High-Contrast Halftone Photo + Italic Body Copy */}
          <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
            <div
              style={{
                width: "100%",
                height: 360,
                border: `3px solid ${noir ? ruleAccent : ink}`,
                overflow: "hidden",
                backgroundColor: (vidSrc || src) ? "#111216" : (noir ? "#1E2028" : "#E3D8C3"),
                position: "relative",
              }}
            >
              {vidSrc ? (
                <>
                  <OffthreadVideo
                    src={vidSrc}
                    muted
                    style={{
                      width: "100%",
                      height: "100%",
                      objectFit: "cover",
                      display: "block",
                      filter: noir
                        ? "contrast(1.18) saturate(0.75) brightness(0.94)"
                        : "contrast(1.12) sepia(8%)",
                    }}
                  />
                  <HalftoneRasterOverlay isNoir={noir} />
                </>
              ) : src ? (
                <>
                  <Img
                    src={src}
                    style={{
                      width: "100%",
                      height: "100%",
                      objectFit: "cover",
                      objectPosition: "50% 25%",
                      filter: noir
                        ? "grayscale(100%) contrast(1.36) brightness(0.92)"
                        : "grayscale(100%) contrast(1.22) sepia(12%)",
                    }}
                  />
                  <HalftoneRasterOverlay isNoir={noir} />
                </>
              ) : (
                /* SPECIAL DISPATCH FALLBACK — never render a dead black media box */
                <div
                  style={{
                    width: "100%",
                    height: "100%",
                    padding: "22px 20px",
                    boxSizing: "border-box",
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "space-between",
                    border: `4px double ${noir ? ruleAccent : ink}`,
                    margin: 0,
                    color: ink,
                  }}
                >
                  <div
                    style={{
                      fontFamily: MONO,
                      fontSize: 13,
                      fontWeight: 800,
                      letterSpacing: "0.12em",
                      color: redAccent,
                      borderBottom: `2px solid ${noir ? ruleAccent : ink}`,
                      paddingBottom: 8,
                    }}
                  >
                    {bannerText || "EXCLUSIVE DISPATCH"}
                  </div>
                  <div
                    style={{
                      fontFamily: CONDENSED,
                      fontSize: 34,
                      lineHeight: 1.08,
                      textTransform: "uppercase",
                      letterSpacing: "0.02em",
                      color: ink,
                    }}
                  >
                    {finalQuote || headline}
                  </div>
                  <div
                    style={{
                      fontFamily: MONO,
                      fontSize: 12,
                      fontWeight: 700,
                      letterSpacing: "0.08em",
                      color: mutedInk,
                      borderTop: `1px solid ${noir ? ruleAccent : ink}`,
                      paddingTop: 8,
                      display: "flex",
                      justifyContent: "space-between",
                    }}
                  >
                    <span>{effectiveMasthead}</span>
                    <span>NEWS DESK</span>
                  </div>
                </div>
              )}
            </div>
            {sourceCredit && (
              <div style={{ fontFamily: MONO, fontSize: 12.5, fontWeight: 700, color: noir ? "#FCD34D" : "#574D43", marginTop: 6, textAlign: "right", letterSpacing: "0.05em" }}>
                REF: {sourceCredit.toUpperCase()}
              </div>
            )}
            <div
              style={{
                fontFamily: SERIF,
                fontStyle: "italic",
                fontSize: 19,
                lineHeight: 1.46,
                textAlign: "justify",
                color: mutedInk,
                marginTop: 10,
              }}
            >
              {rightCopy}
            </div>
          </div>
        </div>

        {/* Bottom double rule */}
        <div style={{ borderTop: `2px solid ${ruleAccent}`, borderBottom: `5px solid ${ink}`, height: 10, marginTop: 14 }} />
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ============================================================================
 * 2. NewspaperStackSpreadScene — Overlapping Indian Broadsheets on Desk
 * ============================================================================ */
export interface SpreadPaperItem {
  headline: string;
  subline?: string;
  imageUrl?: string;
  date?: string;
  source?: string;
}

export interface NewspaperStackSpreadProps {
  papers: SpreadPaperItem[];
  mainHeadline: string;
  mainSubline?: string;
  mainImageUrl?: string;
  dateText?: string;
  durationFrames?: number;
  noir?: boolean;
}

const MASTHEADS = [
  { name: "MORNING DISPATCH", color: "#B91C1C", font: SERIF, bg: "#F4F1EA" },
  { name: "ARCHIVE GAZETTE", color: "#1E293B", font: SERIF, bg: "#EFECE4" },
  { name: "The Weekly LEDGER", color: "#0F172A", font: CONDENSED, bg: "#F7F3E8", stripe: "#D97706" },
  { name: "HERITAGE POST", color: "#1E3A8A", font: SERIF, bg: "#F5F2EB" },
  { name: "THE CHRONICLE", color: "#991B1B", font: SERIF, bg: "#F2ECE1" },
];

const NOIR_MASTHEADS = [
  { name: "THE NOIR CHRONICLE", color: "#EF4444", font: SERIF, bg: "#14151A", stripe: "#DC2626" },
  { name: "MIDNIGHT DISPATCH", color: "#F59E0B", font: SERIF, bg: "#17181E", stripe: "#F59E0B" },
  { name: "DOSSIER GAZETTE", color: "#F87171", font: SERIF, bg: "#121318", stripe: "#B91C1C" },
  { name: "OBSIDIAN HERALD", color: "#FBBF24", font: SERIF, bg: "#181920", stripe: "#D97706" },
  { name: "THE SHADOW LEDGER", color: "#EF4444", font: SERIF, bg: "#14151A", stripe: "#F59E0B" },
];

export const NewspaperStackSpreadScene: React.FC<NewspaperStackSpreadProps> = ({
  papers = [],
  mainHeadline,
  mainSubline = "",
  mainImageUrl = "",
  dateText = "SPECIAL EDITION",
  noir = false,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const pool: SpreadPaperItem[] = [
    ...papers.filter((p) => p && p.headline).slice(0, 4),
    { headline: mainHeadline, subline: mainSubline, imageUrl: mainImageUrl, date: dateText },
  ];
  while (pool.length < 5) {
    pool.unshift({ headline: mainHeadline, subline: mainSubline, imageUrl: mainImageUrl, date: dateText });
  }
  const items = pool.slice(-5);

  const placements = [
    { top: 195, left: 240, rot: 2.2, w: 740, delay: 0 },
    { top: 265, left: 10, rot: -13, w: 720, delay: 7 },
    { top: 525, left: 270, rot: 10, w: 740, delay: 14 },
    { top: 770, left: 46, rot: -2, w: 780, delay: 21 },
    { top: 895, left: 195, rot: -8.5, w: 800, delay: 28 },
  ];

  return (
    <AbsoluteFill
      style={{
        backgroundColor: noir ? "#0A0B0F" : "#CFC6B4",
        overflow: "hidden",
      }}
    >
      <PaperGrain opacity={noir ? 0.25 : 0.18} isNoir={noir} />
      {items.map((item, i) => {
        const deck = noir ? NOIR_MASTHEADS : MASTHEADS;
        const mh = deck[i % deck.length];
        const pl = placements[i];
        const drop = spring({
          frame: Math.max(0, frame - pl.delay),
          fps,
          config: { damping: 14, stiffness: 190, mass: 0.7 },
        });
        const src = resolveMedia(item.imageUrl);
        const isHero = i === items.length - 1;
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              top: pl.top,
              left: pl.left,
              width: pl.w,
              backgroundColor: mh.bg,
              border: noir ? "1.5px solid rgba(245,158,11,0.38)" : "1.5px solid rgba(15,23,42,0.35)",
              padding: "18px 24px 22px 24px",
              boxShadow: isHero
                ? noir
                  ? "0 30px 72px rgba(0,0,0,0.82)"
                  : "0 30px 70px rgba(10,10,10,0.48)"
                : noir
                  ? "0 16px 42px rgba(0,0,0,0.68)"
                  : "0 16px 38px rgba(15,15,15,0.32)",
              transform: `translateY(${(1 - drop) * -220}px) rotate(${pl.rot + (1 - drop) * 8}deg) scale(${0.88 + drop * 0.12})`,
              opacity: Math.min(1, drop * 2.2),
              color: noir ? "#ECE7DB" : "#141414",
              overflow: "hidden",
            }}
          >
            <PaperGrain opacity={noir ? 0.22 : 0.1} isNoir={noir} />
            {mh.stripe && <div style={{ height: 6, backgroundColor: mh.stripe, marginBottom: 8 }} />}
            <div
              style={{
                fontFamily: mh.font,
                fontSize: isHero ? 44 : 38,
                fontWeight: 900,
                color: mh.color,
                textAlign: "center",
                letterSpacing: "0.04em",
                borderTop: noir ? `2px solid ${mh.color}` : undefined,
                borderBottom: `3px double ${mh.color}`,
                paddingTop: noir ? 4 : 0,
                paddingBottom: 6,
                marginBottom: 10,
                textTransform: "uppercase",
              }}
            >
              {mh.name}
            </div>
            <div style={{ display: "flex", gap: 18, alignItems: "flex-start" }}>
              <div style={{ flex: 1.2 }}>
                <div
                  style={{
                    fontFamily: SERIF,
                    fontSize: isHero ? 36 : 30,
                    fontWeight: 900,
                    lineHeight: 1.08,
                    marginBottom: 8,
                    color: noir ? "#F8FAFC" : "#0F172A",
                  }}
                >
                  {item.headline}
                </div>
                {item.subline && (
                  <div style={{ fontFamily: SANS, fontSize: 17, fontWeight: 600, color: noir ? "#CBD5E1" : "#334155", lineHeight: 1.3 }}>
                    {item.subline}
                  </div>
                )}
              </div>
              {src && (
                <div
                  style={{
                    width: 240,
                    height: 165,
                    border: noir ? "2px solid #F59E0B" : "2px solid #1E293B",
                    overflow: "hidden",
                    flexShrink: 0,
                    backgroundColor: "#0F172A",
                    position: "relative",
                  }}
                >
                  <Img
                    src={src}
                    style={{
                      width: "100%",
                      height: "100%",
                      objectFit: "cover",
                      objectPosition: "50% 25%",
                      filter: noir
                        ? "grayscale(100%) contrast(1.32) brightness(0.90)"
                        : isHero
                          ? "contrast(1.1) saturate(0.95)"
                          : "contrast(1.08) saturate(0.75)",
                    }}
                  />
                  {noir && <HalftoneRasterOverlay isNoir />}
                </div>
              )}
            </div>
            <div
              style={{
                marginTop: 10,
                borderTop: noir ? "1px solid rgba(245,158,11,0.34)" : "1px solid rgba(15,23,42,0.3)",
                paddingTop: 5,
                display: "flex",
                justifyContent: "space-between",
                fontFamily: MONO,
                fontSize: 12,
                fontWeight: 700,
                color: noir ? "#FCD34D" : "#475569",
              }}
            >
              <span>{String(item.date || dateText).toUpperCase()}</span>
              <span>{item.source ? `REF: ${String(item.source).toUpperCase().slice(0, 26)}` : "ARCHIVE DESK"}</span>
            </div>
          </div>
        );
      })}
    </AbsoluteFill>
  );
};

/* ============================================================================
 * 3. FoldedNewspaperStackScene — Angled Folded Physical Stack ("DAILY NEWS")
 * ============================================================================ */
export interface FoldedNewspaperStackProps {
  masthead?: string;
  headline: string;
  subHeadline?: string;
  bodyText?: string;
  mediaUrl?: string;
  dateText?: string;
  durationFrames?: number;
  noir?: boolean;
}

export const FoldedNewspaperStackScene: React.FC<FoldedNewspaperStackProps> = ({
  masthead = "DAILY NEWS",
  headline,
  subHeadline = "",
  bodyText = "",
  mediaUrl = "",
  dateText = "FINAL EDITION",
  durationFrames = 150,
  noir = false,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(45, Number(durationFrames) || 150);

  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 155 } });
  const driftRot = interpolate(frame, [0, dur], [-2.2, -0.6], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const hlSweep = interpolate(frame, [10, 30], [0, 100], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const src = resolveMedia(mediaUrl);

  const colA = (bodyText || headline) + " — Verified reports compiled from official archives and field correspondents across the region.";
  const colB = (subHeadline || headline) + ". The landmark episode remains a defining chapter studied by historians and analysts alike.";
  const effectiveMasthead = noir && masthead === "DAILY NEWS" ? "MIDNIGHT DISPATCH" : masthead;
  const ink = noir ? "#ECE7DB" : "#1C1917";
  const bodyColor = noir ? "#CBD5E1" : "#292524";
  const accentRule = noir ? "#F59E0B" : "#1C1917";

  return (
    <AbsoluteFill
      style={{
        backgroundColor: noir ? "#0B0C10" : "#EAE5DA",
        padding: "210px 44px 430px 44px",
        display: "flex",
        justifyContent: "center",
        alignItems: "center",
        overflow: "hidden",
      }}
    >
      <PaperGrain opacity={noir ? 0.24 : 0.08} isNoir={noir} />
      <div
        style={{
          position: "relative",
          width: "100%",
          maxWidth: 960,
          transform: `translateY(${(1 - enter) * 44}px) rotate(${driftRot}deg) scale(${0.94 + enter * 0.06})`,
          opacity: Math.min(1, enter * 1.6),
        }}
      >
        {/* Bottom folded stack sheets for physical thickness */}
        <div
          style={{
            position: "absolute",
            inset: "34px -8px -48px 10px",
            backgroundColor: noir ? "#0D0E12" : "#C9C4B8",
            border: noir ? "1px solid rgba(245,158,11,0.22)" : "1px solid rgba(0,0,0,0.22)",
            transform: "rotate(2.2deg)",
            boxShadow: noir ? "0 34px 74px rgba(0,0,0,0.75)" : "0 34px 70px rgba(0,0,0,0.34)",
          }}
        />
        <div
          style={{
            position: "absolute",
            inset: "20px 6px -28px -12px",
            backgroundColor: noir ? "#111218" : "#DAD5CA",
            border: noir ? "1px solid rgba(239,68,68,0.25)" : "1px solid rgba(0,0,0,0.2)",
            transform: "rotate(-1.5deg)",
            boxShadow: "0 20px 44px rgba(0,0,0,0.22)",
          }}
        />
        <div
          style={{
            position: "absolute",
            inset: "10px -4px -14px 4px",
            backgroundColor: noir ? "#14151B" : "#E5E1D8",
            border: noir ? "1px solid rgba(255,255,255,0.08)" : "1px solid rgba(0,0,0,0.18)",
            transform: "rotate(0.8deg)",
          }}
        />

        {/* Top Folded Broadsheet Front */}
        <div
          style={{
            position: "relative",
            backgroundColor: noir ? "#17181E" : "#F0EDE6",
            border: noir ? "2px solid rgba(245,158,11,0.48)" : "1.5px solid rgba(24,24,27,0.28)",
            padding: "32px 40px 36px 40px",
            color: ink,
            boxShadow: "0 18px 42px rgba(0,0,0,0.28), inset 0 -18px 28px rgba(0,0,0,0.06)",
            overflow: "hidden",
          }}
        >
          <PaperGrain opacity={noir ? 0.24 : 0.14} isNoir={noir} />

          {/* Serif Double Rule Top & Masthead */}
          {noir && <div style={{ borderTop: "4px solid #EF4444", borderBottom: "1.5px solid #F59E0B", height: 7, marginBottom: 10 }} />}
          <div
            style={{
              fontFamily: SERIF,
              fontSize: effectiveMasthead.length > 13 ? 68 : 96,
              fontWeight: 900,
              textAlign: "center",
              letterSpacing: "0.05em",
              lineHeight: 0.95,
              textTransform: "uppercase",
              marginBottom: 14,
              color: ink,
            }}
          >
            {effectiveMasthead}
          </div>

          <div style={{ borderTop: `5px solid ${accentRule}`, borderBottom: `2px solid ${noir ? "#EF4444" : "#1C1917"}`, height: 10, marginBottom: 18 }} />

          {/* Main photo */}
          {src && (
            <div
              style={{
                width: "100%",
                height: 360,
                border: `2.5px solid ${noir ? "#F59E0B" : "#1C1917"}`,
                overflow: "hidden",
                marginBottom: 20,
                backgroundColor: "#18181B",
                position: "relative",
              }}
            >
              <Img
                src={src}
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "cover",
                  objectPosition: "50% 30%",
                  filter: noir ? "grayscale(100%) contrast(1.34) brightness(0.92)" : "grayscale(100%) contrast(1.18)",
                }}
              />
              {noir && <HalftoneRasterOverlay isNoir />}
            </div>
          )}

          {/* 3-Column Folded Print Grid */}
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1.15fr 1fr", gap: 22 }}>
            <div style={{ borderRight: noir ? "1px solid rgba(245,158,11,0.32)" : "1px solid rgba(28,25,23,0.3)", paddingRight: 16 }}>
              <div style={{ fontFamily: SERIF, fontSize: 22, fontWeight: 900, textTransform: "uppercase", marginBottom: 8, color: noir ? "#F59E0B" : ink }}>
                {noir ? "DOSSIER NOTE" : "TOP NEWS"}
              </div>
              <div style={{ fontFamily: SERIF, fontSize: 15.5, lineHeight: 1.48, textAlign: "justify", color: bodyColor }}>
                {colA}
              </div>
            </div>

            <div style={{ borderRight: noir ? "1px solid rgba(245,158,11,0.32)" : "1px solid rgba(28,25,23,0.3)", paddingRight: 16, textAlign: "center" }}>
              <div style={{ fontFamily: MONO, fontSize: 12.5, fontWeight: 800, color: noir ? "#EF4444" : "#57534E", letterSpacing: "0.1em", marginBottom: 8 }}>
                {dateText.toUpperCase()}
              </div>
              <div style={{ fontFamily: SERIF, fontSize: 30, fontWeight: 900, lineHeight: 1.14, marginBottom: 10, color: ink }}>
                <span
                  style={{
                    backgroundImage: noir
                      ? `linear-gradient(120deg, rgba(220,38,38,0.72) ${hlSweep}%, transparent ${hlSweep}%)`
                      : `linear-gradient(120deg, rgba(253,224,71,0.78) ${hlSweep}%, transparent ${hlSweep}%)`,
                    padding: "0 5px",
                  }}
                >
                  {headline}
                </span>
              </div>
              {subHeadline && (
                <div style={{ fontFamily: SERIF, fontStyle: "italic", fontSize: 16.5, color: noir ? "#FDE68A" : "#44403C", lineHeight: 1.35 }}>
                  {subHeadline}
                </div>
              )}
            </div>

            <div>
              <div style={{ fontFamily: SERIF, fontSize: 22, fontWeight: 900, textTransform: "uppercase", marginBottom: 8, color: noir ? "#EF4444" : ink }}>
                {noir ? "REF ARCHIVE" : "EXTRA! EXTRA!"}
              </div>
              <div style={{ fontFamily: SERIF, fontSize: 15.5, lineHeight: 1.48, textAlign: "justify", color: bodyColor }}>
                {colB}
              </div>
            </div>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};