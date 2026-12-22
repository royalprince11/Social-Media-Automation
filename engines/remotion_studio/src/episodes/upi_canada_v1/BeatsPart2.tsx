import React from "react";
import { Img, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { ScenarioLottieAsset } from "../../components/ScenarioMotionAddon";
import { EditorialPhotoFrame, useOrganicDrift } from "../../components/EditorialTextures";
import {
  CorkboardString,
  DeskStamp,
  InkAnnotation,
  RedPushpin,
  TapeStripLabel,
  TornPhotoPrint,
} from "../../components/EditorialDeskKit";
import { ThreeBullionStack3D } from "../../components/ThreeEditorialScenes";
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
/* BEAT 06 — Full-Bleed Toronto Dusk + Annotated Numbers (NO boxes!)          */
/* -------------------------------------------------------------------------- */
export const Beat06DailyScaleToronto: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const drift = useOrganicDrift("v15-b6", 3, 2.5, 0.25);
  const dailyTxns = interpolate(frame, [0, 34], [520, 824], CLAMP);
  const dailyVal = interpolate(frame, [0, 36], [68000, 103764], CLAMP);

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
        {/* 100% Full-bleed CN Tower dusk photo — completely unobstructed! */}
        <EditorialPhotoFrame
          src={asset("toronto_skyline.jpg")}
          durationFrames={dur}
          objectPosition="50% 44%"
          grade="cinema_rich"
          halftoneOpacity={0.14}
          zoomFrom={1.04}
          zoomTo={1.16}
          panXFrom={-14}
          panXTo={14}
          borderRadius={0}
          cropMarks
        >
          <div
            style={{
              position: "absolute",
              inset: 0,
              background:
                "linear-gradient(180deg, rgba(12,14,18,0.82) 0%, rgba(12,14,18,0.18) 38%, rgba(6,28,22,0.58) 66%, rgba(8,14,18,0.92) 100%)",
            }}
          />
        </EditorialPhotoFrame>

        {/* Top Editorial Title directly on dusk sky */}
        <div style={{ position: "absolute", top: 38, left: 36, right: 36, transform: `translate3d(${drift.x * 0.4}px, 0, 0)` }}>
          <TapeStripLabel text="NOV 2026 · DAILY AVERAGE" bg="#F59E0B" color="#141210" accent="#141210" rotate={-1.5} />
          <div style={{ marginTop: 14, fontFamily: FONT_DISPLAY, fontSize: 102, lineHeight: 0.90, color: "#FAF5E8", textShadow: "0 12px 30px rgba(0,0,0,0.68)" }}>
            EVERY <span style={{ color: "#6EE7B7" }}>SINGLE</span>
            <br />
            DAY ON UPI
          </div>
        </div>

        {/* Annotated chalk/gold bracket calling out the skyline directly */}
        <InkAnnotation kind="bracket_left" width={36} height={190} color="#6EE7B7" strokeWidth={5} delayFrames={0} drawFrames={16} seed={71} style={{ left: 32, top: 690 }} />
        <InkAnnotation kind="arrow" width={160} height={120} color="#FCD34D" strokeWidth={5} delayFrames={4} drawFrames={16} seed={72} style={{ left: 320, top: 530 }} />

        {/* Raw bold editorial figures straight over dusk horizon (NO SaaS box cards!) */}
        <div style={{ position: "absolute", left: 74, right: 38, bottom: 148, display: "flex", flexDirection: "column", gap: 36 }}>
          <div>
            <div style={{ fontFamily: FONT_MONO, fontSize: 17, fontWeight: 900, color: "#6EE7B7", letterSpacing: "0.14em" }}>
              TRANSACTIONS PER DAY · +21% YoY
            </div>
            <div style={{ display: "flex", alignItems: "baseline", gap: 18 }}>
              <span style={{ fontFamily: FONT_DISPLAY, fontSize: 156, lineHeight: 0.86, color: "#FFFFFF", textShadow: "0 12px 34px rgba(0,0,0,0.72)" }}>
                {Math.round(dailyTxns)}M
              </span>
              <span style={{ fontFamily: FONT_SANS, fontSize: 30, fontWeight: 900, color: "#FCD34D" }}>
                = 82.4 Cr / day
              </span>
            </div>
          </div>

          <div style={{ borderTop: "2.5px dashed rgba(250,245,232,0.34)", paddingTop: 26 }}>
            <div style={{ fontFamily: FONT_MONO, fontSize: 17, fontWeight: 900, color: "#FCD34D", letterSpacing: "0.14em" }}>
              DAILY VALUE MOVED · +18% YoY
            </div>
            <div style={{ display: "flex", alignItems: "baseline", gap: 16 }}>
              <span style={{ fontFamily: FONT_DISPLAY, fontSize: 112, lineHeight: 0.88, color: "#6EE7B7", textShadow: "0 12px 34px rgba(0,0,0,0.72)" }}>
                ₹{Math.round(dailyVal).toLocaleString("en-IN")}
              </span>
              <span style={{ fontFamily: FONT_DISPLAY, fontSize: 56, color: "#FAF5E8" }}>
                CRORE
              </span>
            </div>
          </div>
        </div>

        {/* Bottom tape attribution */}
        <div style={{ position: "absolute", left: 36, right: 36, bottom: 32, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <TapeStripLabel text="TORONTO, CANADA" sub="PROPOSED FUTURE LINK HUB" bg="#FAF2DC" color="#141210" accent={T.amber} rotate={-1.4} />
          <span style={{ backgroundColor: "rgba(10,12,14,0.76)", color: "#E2E8F0", fontFamily: FONT_MONO, fontSize: 13, fontWeight: 800, padding: "5px 12px", borderRadius: 4 }}>
            WIKIMEDIA · NPCI
          </span>
        </div>
      </div>
    </StageBox>
  );
};

/* -------------------------------------------------------------------------- */
/* BEAT 07 — TRUE Three.js 3D Bullion Stack ($138B) + Official India Passport */
/* -------------------------------------------------------------------------- */
export const Beat07RemittanceWaffle: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const drift = useOrganicDrift("v15-b7", 3, 2, 0.25);
  const money = interpolate(frame, [0, 32], [92, 138], CLAMP);

  return (
    <StageBox>
      <div style={{ position: "relative", width: "100%", height: "100%" }}>
        {/* Header — alive immediately on frame 0 */}
        <div style={{ position: "absolute", top: 6, left: 6, right: 6, display: "flex", justifyContent: "space-between", alignItems: "flex-start", zIndex: 20 }}>
          <div>
            <TapeStripLabel text="IOM WORLD MIGRATION REPORT 2026" bg="#065F46" color="#FFFFFF" accent="#FCD34D" rotate={-1.2} />
            <div style={{ marginTop: 10, fontFamily: FONT_DISPLAY, fontSize: 146, lineHeight: 0.86, color: "#FCD34D", textShadow: "0 10px 28px rgba(0,0,0,0.55)" }}>
              ${Math.round(money)}B
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 29, fontWeight: 900, color: "#FAF5E8", marginTop: 6 }}>
              India ranked #1 globally in remittances (2024)
            </div>
          </div>
          <div style={{ width: 96, height: 96, borderRadius: 99, backgroundColor: "rgba(254,243,199,0.16)", border: "2px solid #FCD34D", display: "flex", alignItems: "center", justifyContent: "center" }}>
            <ScenarioLottieAsset lottieFile="lottie/coin.json" size={72} />
          </div>
        </div>

        {/* TRUE Three.js 3D 10x10 Uniform Emerald Bullion Stack (100% factual!) */}
        <div style={{ position: "absolute", top: 258, left: 0, right: 0, height: 556, zIndex: 10 }}>
          <ThreeBullionStack3D width={992} height={556} durationFrames={dur} />
        </div>

        <div style={{ position: "absolute", top: 842, left: 24, right: 24, display: "flex", justifyContent: "space-between", fontFamily: FONT_MONO, fontSize: 14.5, fontWeight: 900, color: "#A7F3D0", zIndex: 16 }}>
          <span>100 UNIFORM 3D BLOCKS = 100% OF $138B</span>
          <span>1 BLOCK = $1.38B · NO FAKE SPLIT</span>
        </div>

        {/* Lower Mixed-Media Collage: REAL Official Republic of India e-Passport + Taped Diaspora Callouts */}
        <div style={{ position: "absolute", left: 20, right: 16, bottom: 26, height: 420, display: "flex", alignItems: "flex-end", justifyContent: "space-between", gap: 28, zIndex: 22 }}>
          <div style={{ transform: `translate3d(${drift.x * 0.5}px, ${drift.y * 0.5}px, 0)` }}>
            <TornPhotoPrint
              src={asset("indian_passport.jpg")}
              width={292}
              height={406}
              rotate={-4.5}
              tape
              pin={false}
              seed={61}
              objectPosition="50% 50%"
              filter="contrast(1.06) saturate(1.08)"
            />
          </div>

          <div style={{ flex: 1, display: "flex", flexDirection: "column", justifyContent: "flex-end", gap: 22, paddingBottom: 14 }}>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 96, lineHeight: 0.88, color: "#FAF5E8", textShadow: "0 8px 22px rgba(0,0,0,0.6)" }}>
              19 <span style={{ color: "#6EE7B7" }}>MILLION</span>
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 27, fontWeight: 700, color: "#E7E5E4", marginTop: -12 }}>
              Indians living abroad sending money home
            </div>
            <div style={{ display: "flex", gap: 14, alignItems: "center", flexWrap: "wrap" }}>
              <TapeStripLabel text="CANADA HUB" sub="STUDENTS & FAMILIES" bg="#F59E0B" color="#141210" accent="#141210" rotate={1.8} />
              <DeskStamp label="#1 GLOBAL" color="#6EE7B7" bg="rgba(6,44,34,0.85)" rotate={-5} delayFrames={4} fontSize={19} />
            </div>
          </div>
        </div>
      </div>
    </StageBox>
  );
};

/* -------------------------------------------------------------------------- */
/* BEAT 08 — Dramatic Metaphor: Wire Envelope vs Slamming Stamps vs UPI Beam  */
/* -------------------------------------------------------------------------- */
export const Beat08PaymentRailFlow: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  void dur;

  // Legacy wire envelope crawls slowly and stalls near barriers
  const envX = interpolate(frame % 150, [0, 35, 55, 85, 110, 150], [40, 240, 260, 500, 520, 820], CLAMP);
  // Proposed direct UPI lightning streak zips rapidly end-to-end
  const beamT = ((frame * 2.8) % 100) / 100;
  const beamX = 110 + beamT * 770;
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 190 } });

  return (
    <StageBox>
      <div style={{ position: "relative", width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
        <div>
          <TapeStripLabel text="WHY THIS LINK MATTERS" bg="#FAF2DC" color="#141210" accent="#B91C1C" rotate={-1.4} />
          <div style={{ marginTop: 12, fontFamily: FONT_DISPLAY, fontSize: 92, lineHeight: 0.92, color: "#FAF5E8", textShadow: "0 8px 24px rgba(0,0,0,0.55)" }}>
            OLD WIRE <span style={{ color: "#EF4444" }}>VS</span>{" "}
            <span style={{ color: "#6EE7B7" }}>DIRECT UPI</span>
          </div>
        </div>

        {/* UPPER DESK TRACK: Legacy Bank Wire — crawling paper envelope blocked by slamming red stamps! */}
        <div
          style={{
            position: "relative",
            height: 460,
            borderRadius: 16,
            background: "linear-gradient(135deg, rgba(64,20,20,0.72) 0%, rgba(28,16,16,0.88) 100%)",
            border: "2.5px dashed rgba(239,68,68,0.55)",
            padding: "28px 34px",
            boxShadow: "0 20px 44px rgba(0,0,0,0.42)",
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <span style={{ fontFamily: FONT_DISPLAY, fontSize: 48, color: "#FCA5A5" }}>
              TRADITIONAL BANK WIRE
            </span>
            <TapeStripLabel text="SLOW · FEES" bg="#991B1B" color="#FFFFFF" accent="#FEE2E2" rotate={2} />
          </div>

          {/* Dashed ink road */}
          <svg width="920" height="220" viewBox="0 0 920 220" style={{ marginTop: 22, overflow: "visible" }}>
            <line x1={30} y1={130} x2={890} y2={130} stroke="#EF4444" strokeWidth={8} strokeDasharray="18 14" opacity={0.55} />
            {/* Vertical friction barrier walls */}
            {[290, 560, 770].map((bx, i) => (
              <line key={i} x1={bx} y1={42} x2={bx} y2={190} stroke="#F87171" strokeWidth={5} strokeDasharray="8 6" opacity={0.75} />
            ))}
            {/* Crawling paper airmail envelope SVG */}
            <g transform={`translate(${envX}, 94) rotate(${Math.sin(frame * 0.25) * 4})`}>
              <rect x={-48} y={-28} width={96} height={58} rx={4} fill="#FAF2DC" stroke="#7F1D1D" strokeWidth={4} />
              <path d="M -46 -26 L 0 8 L 46 -26" fill="none" stroke="#B91C1C" strokeWidth={4} />
              <text x={0} y={24} textAnchor="middle" fill="#1A1714" fontSize={14} fontFamily={FONT_MONO} fontWeight={900}>
                C$→₹
              </text>
            </g>
          </svg>

          {/* 3 Slamming Red Rubber Friction Stamps directly over the barriers */}
          <DeskStamp label="MIDDLE BANK" color="#FCA5A5" bg="rgba(69,10,10,0.92)" rotate={-9} delayFrames={2} fontSize={19} style={{ position: "absolute", left: 192, top: 132 }} />
          <DeskStamp label="FX CUT" color="#FCD34D" bg="rgba(69,10,10,0.92)" rotate={7} delayFrames={10} fontSize={22} style={{ position: "absolute", left: 486, top: 214 }} />
          <DeskStamp label="3–5 DAYS" color="#FCA5A5" bg="rgba(69,10,10,0.92)" rotate={-6} delayFrames={18} fontSize={20} style={{ position: "absolute", left: 678, top: 128 }} />

          <div style={{ fontFamily: FONT_SANS, fontSize: 25, fontWeight: 700, color: "#FECACA", marginTop: 18 }}>
            Multiple intermediary hops, currency spreads &amp; slow settlement
          </div>
        </div>

        {/* LOWER DESK TRACK: Proposed Direct UPI Laser Beam! */}
        <div
          style={{
            position: "relative",
            height: 430,
            borderRadius: 16,
            background: "linear-gradient(135deg, rgba(6,78,59,0.78) 0%, rgba(4,42,32,0.92) 100%)",
            border: "3px solid #34D399",
            padding: "28px 34px",
            boxShadow: "0 22px 48px rgba(16,185,129,0.22)",
            transform: `scale(${0.97 + pop * 0.03})`,
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <span style={{ fontFamily: FONT_DISPLAY, fontSize: 48, color: "#6EE7B7" }}>
              PROPOSED DIRECT LINK
            </span>
            <TapeStripLabel text="DIRECT · SECONDS" bg="#065F46" color="#FEF3C7" accent="#FCD34D" rotate={-1.8} />
          </div>

          <svg width="920" height="190" viewBox="0 0 920 190" style={{ marginTop: 24, overflow: "visible" }}>
            {/* Luminous laser ink beam */}
            <line x1={110} y1={95} x2={810} y2={95} stroke="#34D399" strokeWidth={28} strokeLinecap="round" opacity={0.18} />
            <line x1={110} y1={95} x2={810} y2={95} stroke="#6EE7B7" strokeWidth={10} strokeLinecap="round" />

            {/* Endpoints */}
            <g transform="translate(88, 95)">
              <circle r={52} fill="#141210" stroke="#FCD34D" strokeWidth={6} />
              <text y={8} textAnchor="middle" fill="#FCD34D" fontSize={24} fontFamily={FONT_DISPLAY}>
                CAN
              </text>
            </g>
            <g transform="translate(832, 95)">
              <circle r={52} fill="#065F46" stroke="#6EE7B7" strokeWidth={6} />
              <text y={8} textAnchor="middle" fill="#FFFFFF" fontSize={24} fontFamily={FONT_DISPLAY}>
                IND
              </text>
            </g>

            {/* High-speed golden glowing packet + motion trail */}
            <line x1={Math.max(140, beamX - 165)} y1={95} x2={beamX} y2={95} stroke="#FEF3C7" strokeWidth={10} strokeLinecap="round" opacity={0.85} />
            <circle cx={beamX} cy={95} r={22} fill="#FCD34D" fillOpacity={0.35} />
            <circle cx={beamX} cy={95} r={12} fill="#FFFFFF" stroke="#065F46" strokeWidth={4} />
          </svg>

          <div style={{ fontFamily: FONT_SANS, fontSize: 25, fontWeight: 700, color: "#D1FAE5", marginTop: 22 }}>
            Direct bank-to-bank settlement goal for diaspora &amp; students
          </div>
        </div>

        <div style={{ fontFamily: FONT_MONO, fontSize: 14, fontWeight: 900, color: "rgba(250,245,232,0.72)", textAlign: "right" }}>
          CONCEPTUAL COMPARISON · ACTUAL FEES &amp; TIMELINE TBD POST-AGREEMENT
        </div>
      </div>
    </StageBox>
  );
};

/* -------------------------------------------------------------------------- */
/* BEAT 09 — Continuous Archival Filmstrip Desk + Modi/Carney Meeting + Pins  */
/* -------------------------------------------------------------------------- */
export const Beat09CepaTimeline: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const drift = useOrganicDrift("v15-b9", 3, 2, 0.2);
  void dur;

  return (
    <StageBox>
      <div style={{ position: "relative", width: "100%", height: "100%" }}>
        {/* Header */}
        <div style={{ position: "absolute", top: 6, left: 6, right: 6, display: "flex", justifyContent: "space-between", alignItems: "flex-end", zIndex: 20 }}>
          <div>
            <TapeStripLabel text="REALITY CHECK · TIMELINE" bg="#B45309" color="#FFFFFF" accent="#FEF3C7" rotate={-1.6} />
            <div style={{ marginTop: 10, fontFamily: FONT_DISPLAY, fontSize: 74, lineHeight: 0.94, color: "#1A1714" }}>
              NOT <span style={{ color: T.amber }}>LIVE YET</span> — 3 STEPS AHEAD
            </div>
          </div>
        </div>

        {/* REAL Official Modi + Carney Bilateral Talks Photo pinned directly on the desk! */}
        <div style={{ position: "absolute", top: 186, left: 10, zIndex: 18, transform: `translate3d(${drift.x * 0.4}px, ${drift.y * 0.4}px, 0)` }}>
          <TornPhotoPrint
            src={asset("modi_carney_meeting.jpg")}
            width={630}
            height={442}
            caption="Bilateral Talks · PM Modi & PM Carney"
            credit="PIB / COMMONS"
            objectPosition="50% 24%"
            rotate={-1.8}
            polaroid
            tape={false}
            pin
            seed={81}
          >
            <InkAnnotation kind="underline" width={260} height={24} color="#F59E0B" strokeWidth={5} delayFrames={2} drawFrames={16} seed={82} style={{ left: 182, bottom: 26 }} />
          </TornPhotoPrint>
        </div>

        {/* Secondary crisp Parliament Polaroid overlapping top-right */}
        <div style={{ position: "absolute", top: 224, right: 8, zIndex: 16 }}>
          <TornPhotoPrint
            src={asset("sansad_bhavan.jpg")}
            width={344}
            height={286}
            caption="New Delhi"
            credit="COMMONS"
            objectPosition="50% 42%"
            rotate={3.6}
            polaroid
            tape
            pin={false}
            seed={83}
          />
        </div>

        {/* Taut Red Pushpin String tucked cleanly behind dossier cards so zero text gets crossed */}
        <CorkboardString x1={325} y1={198} x2={180} y2={710} sag={26} delayFrames={0} drawFrames={14} strokeWidth={5} zIndex={12} />
        <CorkboardString x1={180} y1={710} x2={520} y2={880} sag={22} delayFrames={8} drawFrames={16} strokeWidth={5} zIndex={12} />
        <CorkboardString x1={520} y1={880} x2={260} y2={1060} sag={22} delayFrames={14} drawFrames={16} strokeWidth={5} zIndex={12} />

        {/* 3 Overlapping Physical Taped Dossier Notes — ALL visible from frame 0! */}
        {[
          { date: "12 DEC 2026 · DONE", title: "CEPA Talks Concluded", desc: "Broad economic partnership framework agreed.", x: 24, y: 690, rot: -1.6, bg: "#ECFDF5", ac: T.emerald, px: 156 },
          { date: "YEAR 2027 · TARGET", title: "Formal Signing Targeted", desc: "Governments aim to sign official pact next year.", x: 186, y: 862, rot: 1.8, bg: "#FEF3C7", ac: T.amber, px: 334 },
          { date: "POST-SIGN · PENDING", title: "Tech & Bank Linkage", desc: "Consumer UPI payments go live only after rules set.", x: 34, y: 1034, rot: -1.2, bg: "#FAF2DC", ac: "#1A1714", px: 226 },
        ].map((st, idx) => {
          const microSlide = interpolate(frame, [0, 10 + idx * 4], [10, 0], CLAMP);
          return (
            <div
              key={st.date}
              style={{
                position: "absolute",
                left: st.x,
                top: st.y,
                width: 786,
                zIndex: 22 + idx,
                transform: `translateX(${microSlide}px) rotate(${st.rot}deg)`,
                backgroundColor: st.bg,
                border: "2.5px solid #1A1714",
                borderLeft: `10px solid ${st.ac}`,
                padding: "18px 26px",
                boxShadow: "0 16px 32px rgba(24,16,8,0.28)",
              }}
            >
              <RedPushpin x={st.px} y={2} size={22} color={idx === 0 ? T.emerald : idx === 1 ? T.amber : "#DC2626"} />
              <div style={{ fontFamily: FONT_MONO, fontSize: 15, fontWeight: 900, color: st.ac }}>
                {st.date}
              </div>
              <div style={{ fontFamily: FONT_SERIF, fontSize: 33, fontWeight: 900, color: "#1A1714", marginTop: 2 }}>
                {st.title}
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 21, fontWeight: 600, color: "#44403C", marginTop: 2 }}>
                {st.desc}
              </div>
            </div>
          );
        })}

        {/* Slamming honest disclaimer rubber stamp */}
        <div style={{ position: "absolute", right: 20, bottom: 38, zIndex: 32 }}>
          <DeskStamp label="FRAMEWORK ONLY" color="#B91C1C" bg="rgba(255,248,236,0.95)" rotate={-8} delayFrames={8} fontSize={23} />
        </div>
        <div style={{ position: "absolute", left: 32, bottom: 18, zIndex: 24, fontFamily: FONT_MONO, fontSize: 14, fontWeight: 900, color: "#44403C" }}>
          NO LAUNCH DATE ANNOUNCED YET · REF: LIVEMINT
        </div>
      </div>
    </StageBox>
  );
};

/* -------------------------------------------------------------------------- */
/* BEAT 10 — Full-Bleed Mumbai Night Hero + Inverted Kinetic Title + Orbit    */
/* -------------------------------------------------------------------------- */
export const Beat10MumbaiOutro: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const dpiCount = interpolate(frame, [0, 28], [14, 23], CLAMP);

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
          boxShadow: "0 28px 64px rgba(0,0,0,0.58)",
        }}
      >
        {/* 100% Full-bleed glowing Mumbai Financial District night skyline */}
        <EditorialPhotoFrame
          src={asset("mumbai_skyline.jpg")}
          durationFrames={dur}
          objectPosition="50% 44%"
          grade="cinema_rich"
          halftoneOpacity={0.12}
          zoomFrom={1.03}
          zoomTo={1.16}
          panXFrom={10}
          panXTo={-10}
          borderRadius={0}
          cropMarks
        >
          <div
            style={{
              position: "absolute",
              inset: 0,
              background:
                "linear-gradient(180deg, rgba(10,12,18,0.82) 0%, rgba(10,12,18,0.16) 44%, rgba(6,44,34,0.68) 76%, rgba(8,14,18,0.92) 100%)",
            }}
          />
        </EditorialPhotoFrame>

        {/* Top Giant Kinetic Title straight over night sky */}
        <div style={{ position: "absolute", top: 42, left: 36, right: 36 }}>
          <TapeStripLabel text="INDIA'S FINTECH EXPORT" bg="#065F46" color="#FEF3C7" accent="#FCD34D" rotate={-1.4} />
          <div style={{ marginTop: 18, fontFamily: FONT_DISPLAY, fontSize: 112, lineHeight: 0.89, color: "#FAF5E8", textShadow: "0 14px 36px rgba(0,0,0,0.68)" }}>
            FROM <span style={{ color: "#6EE7B7" }}>MUMBAI</span>
            <br />
            TO THE WORLD
          </div>
        </div>

        {/* Lower Floating Orbital Focal Showcase (ZERO giant opaque box covering skyline!) */}
        <div style={{ position: "absolute", left: 36, right: 36, bottom: 138, display: "flex", alignItems: "center", justifyContent: "space-between", gap: 24 }}>
          <div>
            <div style={{ fontFamily: FONT_MONO, fontSize: 16, fontWeight: 900, color: "#A7F3D0", letterSpacing: "0.14em" }}>
              PIB INDIA · INDIA STACK / DPI MoUs
            </div>
            <div style={{ display: "flex", alignItems: "baseline", gap: 18 }}>
              <span style={{ fontFamily: FONT_DISPLAY, fontSize: 184, lineHeight: 0.84, color: "#FEF3C7", textShadow: "0 14px 36px rgba(0,0,0,0.72)" }}>
                {Math.round(dpiCount)}
              </span>
              <div style={{ fontFamily: FONT_SANS, fontSize: 30, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.15, maxWidth: 320 }}>
                Countries signed digital-public-infra MoUs
              </div>
            </div>
          </div>

          <div style={{ position: "relative", width: 176, height: 176, display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
            <svg width={176} height={176} viewBox="0 0 176 176" style={{ position: "absolute", inset: 0, transform: `rotate(${frame * 1.5}deg)` }}>
              <circle cx={88} cy={88} r={80} fill="none" stroke="#6EE7B7" strokeWidth={3} strokeDasharray="16 12" opacity={0.85} />
              <circle cx={88} cy={88} r={66} fill="none" stroke="#FCD34D" strokeWidth={2} strokeDasharray="6 10" opacity={0.7} />
            </svg>
            <div style={{ width: 122, height: 122, borderRadius: 999, backgroundColor: "rgba(6,44,34,0.65)", border: "2px solid rgba(167,243,208,0.4)", display: "flex", alignItems: "center", justifyContent: "center" }}>
              <ScenarioLottieAsset lottieFile="lottie/globe_asia.json" size={98} />
            </div>
          </div>
        </div>

        {/* Bottom crisp tape proof strip */}
        <div style={{ position: "absolute", left: 36, right: 36, bottom: 30, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <TapeStripLabel text="11 LIVE" sub="COUNTRIES ON UPI" bg="#ECFDF5" color="#064E3B" accent={T.emerald} rotate={-1.5} />
          <TapeStripLabel text="25.47B" sub="OCT 2026 PEAK" bg="#FEF3C7" color="#141210" accent={T.amber} rotate={1.4} />
          <span style={{ backgroundColor: "rgba(10,12,14,0.78)", color: "#E2E8F0", fontFamily: FONT_MONO, fontSize: 12.5, fontWeight: 800, padding: "5px 10px", borderRadius: 4 }}>
            WIKIMEDIA · PIB · BS
          </span>
        </div>
      </div>
    </StageBox>
  );
};
