import React, { useMemo } from "react";
import { Easing, Img, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { evolvePath } from "@remotion/paths";
import rough from "roughjs";
import { RealGlobeArc } from "../../components/RealGlobeArc";
import {
  EditorialPhotoFrame,
  TornPaperEdgeFrame,
  TranslucentTape,
  useOrganicDrift,
} from "../../components/EditorialTextures";
import {
  ArchivalDeskSurface,
  CorkboardString,
  DeskStamp,
  InkAnnotation,
  RedPushpin,
  TapeStripLabel,
  TornPhotoPrint,
} from "../../components/EditorialDeskKit";
import { ThreePaymentCard3D, ThreeExtrudedBars3D } from "../../components/ThreeEditorialScenes";
import {
  asset,
  CLAMP,
  FINANCE_THEME as T,
  FONT_DISPLAY,
  FONT_MONO,
  FONT_SANS,
  FONT_SERIF,
  STAGE_BOX,
} from "./theme";

const StageBox: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div
    style={{
      position: "absolute",
      top: STAGE_BOX.top,
      bottom: STAGE_BOX.bottom,
      left: STAGE_BOX.left,
      right: STAGE_BOX.right,
      overflow: "hidden",
    }}
  >
    {children}
  </div>
);

/* -------------------------------------------------------------------------- */
/* BEAT 01 — Full-Bleed Real Photo + Ink Circle + Giant Type + TRUE 3D Card   */
/* -------------------------------------------------------------------------- */
export const Beat01QrBridge: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const drift = useOrganicDrift("v15-b1", 4, 3, 0.3);
  const slam = spring({ frame, fps, config: { damping: 14, stiffness: 200 } });
  const titleScale = interpolate(slam, [0, 1], [1.08, 1], CLAMP);

  return (
    <StageBox>
      <div
        style={{
          position: "relative",
          width: "100%",
          height: "100%",
          borderRadius: 24,
          overflow: "hidden",
          border: "3px solid #2A2520",
          boxShadow: "0 28px 64px rgba(0,0,0,0.52)",
        }}
      >
        {/* Full-bleed authentic UPI QR photo — ALIVE from frame 0 */}
        <EditorialPhotoFrame
          src={asset("bs_upi_nov.jpg")}
          durationFrames={dur}
          objectPosition="50% 42%"
          grade="cinema_rich"
          halftoneOpacity={0.16}
          zoomFrom={1.06}
          zoomTo={1.18}
          panXFrom={-12}
          panXTo={12}
          borderRadius={0}
          cropMarks
        >
          <div
            style={{
              position: "absolute",
              inset: 0,
              background:
                "linear-gradient(180deg, rgba(16,14,12,0.86) 0%, rgba(16,14,12,0.34) 44%, rgba(6,38,30,0.82) 100%)",
            }}
          />
        </EditorialPhotoFrame>

        {/* Hand-drawn red ink circle directly highlighting the phone payment in the real photo */}
        <InkAnnotation
          kind="circle"
          width={420}
          height={320}
          color="#EF4444"
          strokeWidth={8}
          delayFrames={2}
          drawFrames={18}
          seed={11}
          style={{ left: 108, top: 410 }}
        />
        <InkAnnotation
          kind="arrow"
          width={150}
          height={120}
          color="#FCD34D"
          strokeWidth={7}
          delayFrames={8}
          drawFrames={16}
          seed={17}
          style={{ left: 485, top: 418, transform: "rotate(118deg)" }}
        />

        {/* Giant kinetic headline */}
        <div
          style={{
            position: "absolute",
            top: 38,
            left: 34,
            right: 34,
            transform: `translate3d(${drift.x * 0.5}px, ${drift.y * 0.5}px, 0) scale(${titleScale})`,
            transformOrigin: "left top",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <TapeStripLabel
              text="BREAKING · 21 DEC 2026"
              bg="#F59E0B"
              color="#141210"
              accent="#141210"
              rotate={-1.5}
            />
            <span style={{ fontFamily: FONT_MONO, fontSize: 13.5, fontWeight: 900, color: "rgba(255,255,255,0.82)", backgroundColor: "rgba(0,0,0,0.55)", padding: "5px 12px", borderRadius: 4 }}>
              BS PHOTO
            </span>
          </div>

          <div
            style={{
              marginTop: 18,
              fontFamily: FONT_DISPLAY,
              fontSize: 112,
              lineHeight: 0.90,
              color: "#FAF5E8",
              textShadow: "0 14px 36px rgba(0,0,0,0.68)",
              letterSpacing: "0.01em",
            }}
          >
            COFFEE IN
            <br />
            CANADA,
            <br />
            <span style={{ color: "#6EE7B7" }}>PAID BY UPI?</span>
          </div>
        </div>

        {/* TRUE Three.js Extruded Metallic 3D Payment Card floating over lower half */}
        <div
          style={{
            position: "absolute",
            left: "50%",
            marginLeft: -420,
            bottom: 136,
            width: 840,
            height: 540,
            pointerEvents: "none",
          }}
        >
          <ThreePaymentCard3D width={840} height={540} durationFrames={dur} />
        </div>

        {/* Bottom torn masking tape labels */}
        <div style={{ position: "absolute", left: 34, right: 34, bottom: 30, display: "flex", justifyContent: "space-between", alignItems: "flex-end" }}>
          <TapeStripLabel text="INDIA → CANADA" sub="PROPOSED PAYMENT RAIL" bg="#FAF2DC" color="#141210" accent={T.emerald} rotate={-2} />
          <DeskStamp label="CEPA TALKS" color="#FCD34D" bg="rgba(16,14,12,0.78)" rotate={5} delayFrames={8} fontSize={18} />
        </div>
      </div>
    </StageBox>
  );
};

/* -------------------------------------------------------------------------- */
/* BEAT 02 — Flagship 4K 3D Earth Globe + Survey of India + Editorial Copy    */
/* -------------------------------------------------------------------------- */
export const Beat02IndiaCanadaMap: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const drift = useOrganicDrift("v15-b2", 2, 2, 0);
  void frame;

  return (
    <StageBox>
      <div style={{ display: "flex", flexDirection: "column", height: "100%", justifyContent: "space-between", gap: 16 }}>
        <div style={{ transform: `translate3d(${drift.x * 0.4}px, 0, 0)` }}>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <TapeStripLabel text="CORRIDOR · 3D ORBIT" bg="#065F46" color="#FFFFFF" accent="#FCD34D" rotate={-1.2} />
            <span style={{ fontFamily: FONT_MONO, fontSize: 15, fontWeight: 900, color: "#6EE7B7", letterSpacing: "0.1em" }}>
              DELHI ↔ TORONTO
            </span>
          </div>
          <div style={{ marginTop: 12, fontFamily: FONT_DISPLAY, fontSize: 82, lineHeight: 0.94, color: "#FAF5E8", textShadow: "0 8px 20px rgba(0,0,0,0.45)" }}>
            <span style={{ color: "#6EE7B7" }}>NEW DELHI</span> →{" "}
            <span style={{ color: "#FCD34D" }}>TORONTO</span>
          </div>
        </div>

        {/* Edge-to-edge Real 3D WebGL Physical Earth */}
        <div
          style={{
            width: 992,
            height: 980,
            borderRadius: 24,
            border: "3px solid rgba(250,245,232,0.28)",
            boxShadow: "0 26px 58px rgba(0,0,0,0.58)",
            overflow: "hidden",
            display: "flex",
          }}
        >
          <RealGlobeArc
            fromCoords={[77.209, 28.6139]}
            toCoords={[-79.3832, 43.6532]}
            fromLabel="New Delhi"
            fromSub="INDIA · UPI"
            toLabel="Toronto"
            toSub="CANADA · CEPA"
            fromColor={T.emeraldBright}
            toColor={T.amberBright}
            arcColor="#34D399"
            distanceLabel="~11,600 KM CORRIDOR"
            highlightIndia
            width={986}
            height={974}
            durationFrames={dur}
            fov={34}
            borderRadius={0}
          />
        </div>

        {/* Clean editorial copy — ZERO dev-jargon! */}
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 14 }}>
          <TapeStripLabel text="~11,600 KM" sub="GREAT-CIRCLE ROUTE" bg="#FAF2DC" color="#141210" accent={T.emerald} rotate={-1.5} />
          <TapeStripLabel text="DIASPORA" sub="STUDENTS & FAMILIES" bg="#FEF3C7" color="#141210" accent={T.amber} rotate={1.4} />
          <TapeStripLabel text="FRAMEWORK" sub="CEPA DEC 2026" bg="#ECFDF5" color="#064E3B" accent={T.emerald} rotate={-1} />
        </div>
      </div>
    </StageBox>
  );
};

/* -------------------------------------------------------------------------- */
/* BEAT 03 — Johnny Harris Newsprint Desk + rembg Goyal Cutout + Modi/Carney  */
/* -------------------------------------------------------------------------- */
export const Beat03CepaPressProof: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const drift = useOrganicDrift("v15-b3", 3.5, 2.5, 0.25);
  const hl = interpolate(frame, [4, Math.min(44, dur * 0.48)], [12, 100], CLAMP);
  const cutoutShift = interpolate(frame, [0, dur], [-8, 12], CLAMP);

  const roughUl = useMemo(() => {
    const gen = rough.generator();
    return gen.toPaths(gen.line(0, 6, 330, 3, { stroke: T.amber, strokeWidth: 4.5, roughness: 1.7, seed: 23 }));
  }, []);

  return (
    <StageBox>
      <div style={{ position: "relative", width: "100%", height: "100%" }}>
        {/* Giant background kinetic word layered BEHIND the rembg Piyush Goyal cutout */}
        <div
          style={{
            position: "absolute",
            left: -14,
            bottom: 30,
            fontFamily: FONT_DISPLAY,
            fontSize: 210,
            lineHeight: 0.82,
            color: "rgba(6, 95, 70, 0.14)",
            letterSpacing: "-0.01em",
            pointerEvents: "none",
          }}
        >
          GOYAL
        </div>

        {/* Top-left Headline */}
        <div style={{ position: "absolute", top: 6, left: 4, zIndex: 15 }}>
          <TapeStripLabel text="PRESS ARCHIVE · 21 DEC 2026" bg="#1A1714" color="#FAF5E8" accent="#F59E0B" rotate={-1.6} />
          <div style={{ marginTop: 12, fontFamily: FONT_DISPLAY, fontSize: 68, lineHeight: 0.94, color: "#1A1714" }}>
            &ldquo;WE&apos;LL <span style={{ color: T.emerald }}>START WORKING</span>
            <br />
            ON IT&rdquo;
          </div>
        </div>

        {/* REAL Official Modi + Carney Handshake Polaroid (pinned top-right with red pushpin!) */}
        <div style={{ position: "absolute", top: 10, right: 8, zIndex: 20, transform: `translate3d(${drift.x * 0.5}px, ${drift.y * 0.5}px, 0)` }}>
          <TornPhotoPrint
            src={asset("modi_carney_portrait.jpg")}
            width={340}
            height={426}
            caption="Modi · Carney"
            credit="PIB / COMMONS"
            objectPosition="50% 18%"
            rotate={4.2}
            polaroid
            tape={false}
            pin
            seed={31}
          />
        </div>

        {/* Angled Torn Broadsheet Newsprint Quote Sheet (ALIVE from frame 0!) */}
        <div
          style={{
            position: "absolute",
            left: 6,
            top: 292,
            zIndex: 16,
            transform: `translate3d(${drift.x * 0.35}px, ${drift.y * 0.35}px, 0) rotate(-1.6deg)`,
          }}
        >
          <TranslucentTape width={150} height={34} rotate={-8} style={{ top: -16, left: 56 }} />
          <TornPaperEdgeFrame width={830} height={546} seed={19} paperColor="#F9F2E0">
            <div style={{ padding: "32px 38px 28px 38px", height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
              <div style={{ borderTop: "4px double #1A1714", borderBottom: "2px solid #1A1714", padding: "8px 0", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={{ fontFamily: FONT_SERIF, fontSize: 25, fontWeight: 900, letterSpacing: "0.06em", color: "#1A1714" }}>
                  THE FINANCIAL CHRONICLE
                </span>
                <span style={{ fontFamily: FONT_MONO, fontSize: 13.5, fontWeight: 900, color: T.amber }}>
                  21 DEC 2026
                </span>
              </div>

              <div style={{ fontFamily: FONT_SERIF, fontSize: 41, lineHeight: 1.30, color: "#1A1714", fontWeight: 700, borderLeft: `5px solid ${T.emerald}`, paddingLeft: 20 }}>
                &ldquo;We&apos;ve already discussed{" "}
                <span
                  style={{
                    backgroundImage: `linear-gradient(112deg, rgba(250,204,21,0.84) ${hl}%, transparent ${hl}%)`,
                    padding: "2px 6px",
                    boxDecorationBreak: "clone",
                    WebkitBoxDecorationBreak: "clone",
                  }}
                >
                  linking UPI with Canada&apos;s payment system with PM Carney,
                </span>{" "}
                and now we&apos;ll start working on it.&rdquo;
              </div>

              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end" }}>
                <div>
                  <div style={{ fontFamily: FONT_SERIF, fontSize: 26, fontWeight: 900, color: "#1A1714" }}>
                    Piyush Goyal
                  </div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 18, fontWeight: 600, color: "#57534E" }}>
                    Commerce &amp; Industry Minister, India
                  </div>
                  <svg width={330} height={10} viewBox="0 0 330 10" style={{ display: "block", marginTop: 4 }}>
                    {roughUl.map((p, i) => (
                      <path key={i} d={p.d} stroke={p.stroke} strokeWidth={p.strokeWidth} fill="none" />
                    ))}
                  </svg>
                </div>
                <div style={{ textAlign: "right", fontFamily: FONT_MONO, fontSize: 13, fontWeight: 900, color: T.emerald }}>
                  REF: LIVEMINT
                </div>
              </div>
            </div>
          </TornPaperEdgeFrame>
        </div>

        {/* Red Pushpin string tucked cleanly BEHIND text/cutout & anchored at card margin */}
        <CorkboardString x1={814} y1={24} x2={826} y2={480} sag={28} delayFrames={0} drawFrames={16} zIndex={12} />
        <CorkboardString x1={826} y1={480} x2={520} y2={880} sag={34} delayFrames={8} drawFrames={18} zIndex={12} />
        <RedPushpin x={818} y={480} size={24} />

        {/* REAL rembg Subject Cutout — Piyush Goyal layered cleanly in foreground! */}
        <div
          style={{
            position: "absolute",
            right: -12,
            bottom: -18,
            width: 470,
            height: 586,
            zIndex: 28,
            transform: `translate3d(${cutoutShift}px, ${drift.y * 0.8}px, 0)`,
            filter: "drop-shadow(-14px 20px 28px rgba(16,12,8,0.48))",
            pointerEvents: "none",
          }}
        >
          <Img src={asset("piyush_goyal_cutout.png")} style={{ width: "100%", height: "100%", objectFit: "contain", objectPosition: "bottom right" }} />
        </div>

        {/* Editorial rubber ink stamp bottom-left + clean attribution */}
        <div style={{ position: "absolute", left: 26, bottom: 170, zIndex: 30 }}>
          <DeskStamp label="LIVEMINT REPORT" color="#B45309" bg="rgba(255,251,235,0.92)" rotate={-7} delayFrames={6} fontSize={23} />
        </div>
        <div style={{ position: "absolute", left: 24, bottom: 48, zIndex: 24, maxWidth: 480 }}>
          <TapeStripLabel
            text="CEPA TALKS · 12 DEC 2026"
            sub="PORTRAIT: WIKIMEDIA / PIB"
            bg="#FAF2DC"
            color="#1A1714"
            accent={T.emerald}
            rotate={1.2}
          />
        </div>
      </div>
    </StageBox>
  );
};

/* -------------------------------------------------------------------------- */
/* BEAT 04 — Archival Corkboard + Pinned Hero Photo + Red String Collage      */
/* -------------------------------------------------------------------------- */
export const Beat04GlobalNetwork: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const drift = useOrganicDrift("v15-b4", 3, 2.5, 0.2);

  // Hand-placed natural corkboard tags — ZERO flat 12-box grid! ZERO blank opening frame!
  const pins = [
    { name: "SINGAPORE", sub: "PayNow", x: 34, y: 650, r: -4, bg: "#FAF2DC", ac: T.emerald },
    { name: "UAE", sub: "NeoPay", x: 356, y: 626, r: 3, bg: "#ECFDF5", ac: T.emerald },
    { name: "FRANCE", sub: "Lyra EU", x: 668, y: 662, r: -3, bg: "#FAF2DC", ac: T.emerald },
    { name: "BHUTAN", sub: "First RMA", x: 54, y: 786, r: 2.5, bg: "#ECFDF5", ac: T.emerald },
    { name: "NEPAL", sub: "Fonepay", x: 346, y: 760, r: -2.5, bg: "#FAF2DC", ac: T.emerald },
    { name: "SRI LANKA", sub: "LankaQR", x: 632, y: 798, r: 4, bg: "#ECFDF5", ac: T.emerald },
    { name: "MAURITIUS", sub: "MauCAS", x: 36, y: 924, r: -3.2, bg: "#FAF2DC", ac: T.emerald },
    { name: "QATAR", sub: "QNB", x: 382, y: 896, r: 2.8, bg: "#ECFDF5", ac: T.emerald },
    { name: "CAMBODIA", sub: "KHQR", x: 642, y: 938, r: -2, bg: "#FAF2DC", ac: T.emerald },
    { name: "GREECE", sub: "NIPL Net", x: 84, y: 1054, r: 3.5, bg: "#F5F0E1", ac: "#047857" },
    { name: "MALDIVES", sub: "NIPL Net", x: 368, y: 1044, r: -3, bg: "#F5F0E1", ac: "#047857" },
  ];

  const pulse = 1 + Math.sin(frame * 0.22) * 0.04;
  void dur;

  return (
    <StageBox>
      <div style={{ position: "relative", width: "100%", height: "100%" }}>
        {/* Header pinned top */}
        <div style={{ position: "absolute", top: 6, left: 6, right: 6, display: "flex", justifyContent: "space-between", alignItems: "flex-end", zIndex: 20 }}>
          <div>
            <TapeStripLabel text="GLOBAL FOOTPRINT · 2026" bg="#F59E0B" color="#141210" accent="#141210" rotate={-1.5} />
            <div style={{ marginTop: 10, fontFamily: FONT_DISPLAY, fontSize: 80, lineHeight: 0.94, color: "#FAF5E8", textShadow: "0 8px 22px rgba(0,0,0,0.58)" }}>
              LIVE IN <span style={{ color: "#FCD34D" }}>11 COUNTRIES</span>
            </div>
          </div>
          <DeskStamp label="BS · NPCI" color="#FAF5E8" bg="rgba(20,16,12,0.58)" rotate={5} delayFrames={2} fontSize={16} />
        </div>

        {/* Hero Pinned UPI-PayNow Launch Photo (416px tall, authentic real faces!) */}
        <div style={{ position: "absolute", top: 184, left: 18, zIndex: 14, transform: `translate3d(${drift.x * 0.4}px, ${drift.y * 0.4}px, 0)` }}>
          <TornPhotoPrint
            src={asset("upi_paynow.jpg")}
            width={956}
            height={418}
            objectPosition="50% 24%"
            rotate={-1.2}
            polaroid
            caption="UPI–PayNow India–Singapore Launch"
            credit="WIKIMEDIA COMMONS"
            tape={false}
            pin
            seed={44}
          >
            <InkAnnotation kind="bracket_left" width={36} height={160} color="#FCD34D" strokeWidth={5} delayFrames={2} drawFrames={16} seed={5} style={{ left: 26, top: 82 }} />
            <InkAnnotation kind="bracket_right" width={36} height={160} color="#FCD34D" strokeWidth={5} delayFrames={2} drawFrames={16} seed={6} style={{ right: 26, top: 82 }} />
          </TornPhotoPrint>
        </div>

        {/* Taut Red String Web tucked BEHIND pinned tape labels for clean readability */}
        <CorkboardString x1={496} y1={198} x2={160} y2={668} sag={20} delayFrames={0} drawFrames={16} strokeWidth={4} zIndex={10} />
        <CorkboardString x1={496} y1={198} x2={760} y2={674} sag={22} delayFrames={2} drawFrames={16} strokeWidth={4} zIndex={10} />
        <CorkboardString x1={496} y1={198} x2={785} y2={1125} sag={40} delayFrames={6} drawFrames={22} color="#FCD34D" strokeWidth={5.5} zIndex={10} />

        {/* Organic Hand-Pinned Torn Tape Labels — ALL visible from frame 0! */}
        {pins.map((p, i) => {
          const microPop = interpolate(frame, [0, 8 + i], [0.96, 1.0], CLAMP);
          return (
            <div
              key={p.name}
              style={{
                position: "absolute",
                left: p.x,
                top: p.y,
                zIndex: 18 + (i % 3),
                transform: `scale(${microPop})`,
              }}
            >
              <TapeStripLabel text={p.name} sub={p.sub} bg={p.bg} color="#141210" accent={p.ac} rotate={p.r} />
              <RedPushpin x={24} y={6} size={18} color={i >= 9 ? "#F59E0B" : "#DC2626"} />
            </div>
          );
        })}

        {/* Highlighted NEXT PROPOSED Target: CANADA? with animated red ink circle! */}
        <div style={{ position: "absolute", left: 616, top: 1054, zIndex: 26, transform: `scale(${pulse})` }}>
          <TapeStripLabel text="CANADA?" sub="NEXT PROPOSED" bg="#F59E0B" color="#141210" accent="#7F1D1D" rotate={-4.5} />
          <RedPushpin x={110} y={4} size={24} color="#DC2626" />
          <InkAnnotation kind="circle" width={310} height={140} color="#EF4444" strokeWidth={7} delayFrames={4} drawFrames={18} seed={99} style={{ left: -36, top: -22 }} />
        </div>

        {/* Bottom footnote */}
        <div style={{ position: "absolute", left: 16, right: 16, bottom: 26, display: "flex", justifyContent: "space-between", fontFamily: FONT_MONO, fontSize: 15, fontWeight: 900, color: "#FDE68A", textShadow: "0 2px 8px rgba(0,0,0,0.65)" }}>
          <span>9 CORE + 2 NIPL NETWORK LINKS</span>
          <span>REAL CROSS-BORDER FOOTPRINT</span>
        </div>
      </div>
    </StageBox>
  );
};

/* -------------------------------------------------------------------------- */
/* BEAT 05 — TRUE Three.js 3D Extruded Growth Bars + Bokeh Real Photo Plate   */
/* -------------------------------------------------------------------------- */
export const Beat05UpiGrowthCurve: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const count = interpolate(frame, [0, 32], [23.2, 25.47], CLAMP);

  const items = [
    { label: "JUL 2026", valueLabel: "23.66B", value: 23.66 },
    { label: "SEP 2026", valueLabel: "24.07B", value: 24.07 },
    { label: "OCT 2026", valueLabel: "25.47B", value: 25.47, isPeak: true },
    { label: "NOV 2026", valueLabel: "24.72B", value: 24.72 },
  ];

  return (
    <StageBox>
      <div style={{ position: "relative", width: "100%", height: "100%", borderRadius: 24, overflow: "hidden", border: "3px solid #2A2520", boxShadow: "0 28px 64px rgba(0,0,0,0.55)" }}>
        {/* Deep ambient bokeh real photo plate behind 3D stage */}
        <Img
          src={asset("sansad_bhavan.jpg")}
          style={{
            position: "absolute",
            inset: 0,
            width: "100%",
            height: "100%",
            objectFit: "cover",
            opacity: 0.22,
            filter: "grayscale(65%) blur(2px) contrast(1.15)",
            transform: `scale(${interpolate(frame, [0, dur], [1.05, 1.14], CLAMP)})`,
          }}
        />
        <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, rgba(16,14,12,0.88) 0%, rgba(16,14,12,0.68) 45%, rgba(6,38,30,0.88) 100%)" }} />

        {/* Headline Block */}
        <div style={{ position: "absolute", top: 32, left: 36, right: 36, zIndex: 10 }}>
          <TapeStripLabel text="NPCI MONTHLY VOLUME · 2026" bg="#065F46" color="#FFFFFF" accent="#FCD34D" rotate={-1.2} />
          <div style={{ marginTop: 14, display: "flex", alignItems: "baseline", gap: 20 }}>
            <span style={{ fontFamily: FONT_DISPLAY, fontSize: 138, lineHeight: 0.86, color: "#FCD34D", textShadow: "0 10px 26px rgba(0,0,0,0.5)" }}>
              {count.toFixed(2)}B
            </span>
            <div>
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 44, color: "#FAF5E8", lineHeight: 0.96 }}>
                OCT 2026 PEAK
              </div>
              <div style={{ fontFamily: FONT_MONO, fontSize: 20, fontWeight: 900, color: "#6EE7B7", marginTop: 4 }}>
                ₹31.53 TRILLION VALUE
              </div>
            </div>
          </div>
        </div>

        {/* TRUE Three.js Lit Extruded 3D Bar Pillars */}
        <div style={{ position: "absolute", top: 290, left: 0, right: 0, height: 830, zIndex: 12 }}>
          <ThreeExtrudedBars3D items={items} lo={22.8} hi={26.0} width={992} height={830} durationFrames={dur} />
        </div>

        {/* Bottom torn masking tape proof strip */}
        <div style={{ position: "absolute", left: 32, right: 32, bottom: 32, display: "flex", justifyContent: "space-between", alignItems: "center", zIndex: 20 }}>
          <TapeStripLabel text="+21% YoY" sub="NOV VOLUME" bg="#ECFDF5" color="#064E3B" accent={T.emerald} rotate={-1.6} />
          <TapeStripLabel text="₹31.13T" sub="NOV VALUE (+18%)" bg="#FEF3C7" color="#141210" accent={T.amber} rotate={1.4} />
          <DeskStamp label="BS · NPCI" color="#6EE7B7" bg="rgba(16,14,12,0.82)" rotate={-4} delayFrames={4} fontSize={17} />
        </div>
      </div>
    </StageBox>
  );
};
