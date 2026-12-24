import React from "react";
import { Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import {
  CorkboardString,
  DeskStamp,
  RedPushpin,
  TapeStripLabel,
  TornPhotoPrint,
} from "../../components/EditorialDeskKit";
import { SocialPostCard } from "../../studio_kit";
import {
  BTCQ_STUDIO_PALETTE,
  BTCQ_THEME,
  CLAMP,
  FONT_DISPLAY,
  FONT_MONO,
  FONT_SANS,
  STAGE_BOX,
} from "./theme";
import { ThreeBitcoinQuantumShield3D, ThreePriceCrashCanyon3D } from "./ThreeQuantumScenes";

const Stage: React.FC<{ children: React.ReactNode }> = ({ children }) => (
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

/** Beat 01: HOOK — Full-bleed dark quantum backdrop + 3D Bitcoin coin orbited by Bloch rings */
export const Beat01Hook: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const slam = spring({ frame, fps, config: { damping: 14, stiffness: 260, mass: 0.7 } });
  const bgScale = interpolate(frame, [0, dur], [1.06, 1.15], CLAMP);

  return (
    <Stage>
      {/* Atmospheric background photo with continuous Ken Burns motion */}
      <div style={{ position: "relative", width: "100%", height: "100%", borderRadius: 24, overflow: "hidden", backgroundColor: BTCQ_THEME.bgDeep }}>
        <Img
          src={staticFile("episodes/btc_quantum_v1/ibm_quantum_chandelier.jpg")}
          style={{
            position: "absolute",
            inset: 0,
            width: "100%",
            height: "100%",
            objectFit: "cover",
            objectPosition: "50% 42%",
            transform: `scale(${bgScale})`,
            opacity: 0.42,
          }}
        />
        <div
          style={{
            position: "absolute",
            inset: 0,
            background:
              "radial-gradient(circle at 50% 46%, rgba(34,211,238,0.18) 0%, rgba(7,13,25,0.62) 48%, rgba(4,8,18,0.96) 100%)",
          }}
        />

        {/* Top Tape & Alert Stamp */}
        <div style={{ position: "absolute", top: 34, left: 34, right: 34, display: "flex", justifyContent: "space-between", alignItems: "center", zIndex: 20 }}>
          <TapeStripLabel text="BREAKING · DEC 2026" bg={BTCQ_THEME.crimson} color="#FFFFFF" accent="#FFFFFF" rotate={-1.6} />
          <DeskStamp label="MARKET SHOCK" color={BTCQ_THEME.amber} bg="rgba(7,13,25,0.88)" rotate={4} delayFrames={2} fontSize={18} />
        </div>

        {/* Hero Giant Kinetic Headline (alive on frame 0!) */}
        <div
          style={{
            position: "absolute",
            top: 96,
            left: 30,
            right: 30,
            textAlign: "center",
            zIndex: 18,
            transform: `scale(${0.95 + slam * 0.05})`,
          }}
        >
          <div
            style={{
              fontFamily: FONT_MONO,
              fontSize: 22,
              fontWeight: 900,
              letterSpacing: "0.22em",
              color: BTCQ_THEME.cyan,
              textShadow: "0 4px 18px rgba(0,0,0,0.9)",
            }}
          >
            AI &amp; QUANTUM FEAR
          </div>
          <div
            style={{
              marginTop: 8,
              fontFamily: FONT_DISPLAY,
              fontSize: 132,
              lineHeight: 0.9,
              color: "#FFFFFF",
              textShadow: "0 14px 36px rgba(0,0,0,0.92)",
              letterSpacing: "0.01em",
            }}
          >
            BTC &lt; <span style={{ color: BTCQ_THEME.btcOrange }}>$50,000</span>
          </div>
        </div>

        {/* 3D HERO SCENE #1: Metallic Bitcoin Coin + Quantum Qubit Rings */}
        <div style={{ position: "absolute", top: 298, left: 0, right: 0, display: "flex", justifyContent: "center", zIndex: 14 }}>
          <ThreeBitcoinQuantumShield3D width={992} height={680} dur={dur} />
        </div>

        {/* Bottom Scrim Callout */}
        <div
          style={{
            position: "absolute",
            left: 32,
            right: 32,
            bottom: 34,
            background: "linear-gradient(90deg, rgba(7,13,25,0.92) 0%, rgba(19,31,53,0.9) 100%)",
            borderLeft: `8px solid ${BTCQ_THEME.btcOrange}`,
            borderRadius: 14,
            padding: "20px 26px",
            zIndex: 22,
          }}
        >
          <div style={{ fontFamily: FONT_SANS, fontSize: 32, fontWeight: 800, color: "#FFFFFF", lineHeight: 1.24 }}>
            क्या क्वांटम कंप्यूटिंग बिटकॉइन का सुरक्षा कवच तोड़ देगी?
          </div>
          <div style={{ marginTop: 8, fontFamily: FONT_MONO, fontSize: 15, fontWeight: 900, color: BTCQ_THEME.cyan, letterSpacing: "0.1em" }}>
            SOURCES: REUTERS · INDIAN EXPRESS · NSA ADVISORY
          </div>
        </div>
      </div>
    </Stage>
  );
};

/** Beat 02: STAKES — Reuses studio_kit SocialPostCard for the Dec 2, 2026 U.S. NSA Advisory */
export const Beat02NsaWarning: React.FC<{ dur: number }> = () => (
  <SocialPostCard
    beat={{
      id: 2,
      template: "SocialPostCard",
      headline: "NSA ADVISORY TRIGGERED PANIC",
      eyebrow: "DEC 2, 2026 · OFFICIAL",
      stamp: "PQC ALERT",
      post_platform: "official_press",
      post_dark: true,
      post_author: "U.S. NSA · CISA · ONCD",
      post_handle: "National Security Systems Guidance",
      post_verified: true,
      post_date: "DEC 2, 2026",
      post_text:
        "Organizations must immediately accelerate the transition to post-quantum cryptography following frontier AI math disclosures affecting cryptographic security margins.",
      photo: "episodes/btc_quantum_v1/nsa_utah_datacenter.jpg",
      object_position: "50% 48%",
      source_credit: "NSA / ORF Online",
      start_frame: 0,
      duration_frames: 120,
    }}
    palette={BTCQ_STUDIO_PALETTE}
  />
);

/** Beat 03: CRASH — Full-bleed NYSE facade + torn Bitcoin polaroid + $2T breach */
export const Beat03MarketCrash: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const bgScale = interpolate(frame, [0, dur], [1.02, 1.13], CLAMP);
  const bgY = interpolate(frame, [0, dur], [0, -28], CLAMP);
  const cardTilt = interpolate(frame, [0, dur], [-6, -2.5], CLAMP);

  return (
    <Stage>
      <div style={{ position: "relative", width: "100%", height: "100%", borderRadius: 24, overflow: "hidden", backgroundColor: BTCQ_THEME.bgDeep }}>
        <Img
          src={staticFile("episodes/btc_quantum_v1/nyse_facade.jpg")}
          style={{
            position: "absolute",
            inset: 0,
            width: "100%",
            height: "100%",
            objectFit: "cover",
            objectPosition: "50% 35%",
            transform: `scale(${bgScale}) translateY(${bgY}px)`,
            filter: "saturate(0.75) contrast(1.12)",
          }}
        />
        <div
          style={{
            position: "absolute",
            inset: 0,
            background: "linear-gradient(180deg, rgba(7,13,25,0.88) 0%, rgba(7,13,25,0.45) 45%, rgba(7,13,25,0.92) 100%)",
          }}
        />

        <div style={{ position: "absolute", top: 36, left: 34, right: 34, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <TapeStripLabel text="REUTERS · DEC 4, 2026" bg={BTCQ_THEME.amber} color="#111318" accent="#111318" rotate={-1.2} />
          <DeskStamp label="SELLOFF" color={BTCQ_THEME.crimson} bg="rgba(7,13,25,0.9)" rotate={5} delayFrames={4} fontSize={20} />
        </div>

        {/* Big Impact Metric */}
        <div style={{ position: "absolute", top: 112, left: 36, right: 36 }}>
          <div style={{ fontFamily: FONT_MONO, fontSize: 22, fontWeight: 900, color: BTCQ_THEME.crimson, letterSpacing: "0.14em" }}>
            GLOBAL CRYPTO MARKET CAP
          </div>
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: 138, lineHeight: 0.88, color: "#FFFFFF", textShadow: "0 12px 30px rgba(0,0,0,0.9)", marginTop: 6 }}>
            &lt; $2 TRILLION
          </div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 31, fontWeight: 700, color: "#E2E8F0", marginTop: 14, textShadow: "0 4px 16px rgba(0,0,0,0.9)" }}>
            बिटकॉइन दो साल के निचले स्तर तक फिसला
          </div>
        </div>

        {/* Pinned physical Bitcoin Polaroid print */}
        <div style={{ position: "absolute", right: 54, bottom: 162, zIndex: 18 }}>
          <TornPhotoPrint
            src={staticFile("episodes/btc_quantum_v1/bitcoin_coin_real.jpg")}
            width={430}
            height={420}
            polaroid
            pin
            tape={false}
            rotate={cardTilt}
            seed={14}
            caption="DEC 4 LOW · ~$49,174"
            objectPosition="50% 50%"
          />
        </div>

        {/* Bottom Attribution Strip */}
        <div
          style={{
            position: "absolute",
            left: 36,
            right: 36,
            bottom: 34,
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            borderTop: "2px solid rgba(248,250,252,0.28)",
            paddingTop: 16,
          }}
        >
          <span style={{ fontFamily: FONT_DISPLAY, fontSize: 40, color: BTCQ_THEME.btcOrange }}>
            $1.46B–$2.81B LIQUIDATED
          </span>
          <span style={{ fontFamily: FONT_MONO, fontSize: 14, fontWeight: 800, color: "#CBD5E1" }}>
            REUTERS / THE HINDU
          </span>
        </div>
      </div>
    </Stage>
  );
};

/** Beat 04: 3D SCENE #2 — Extruded 3D Bitcoin Crash Canyon from $126K ATH to ~$44K */
export const Beat04CrashCanyon3D: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const countDrop = Math.round(interpolate(frame, [0, 36], [24, 60], CLAMP));

  return (
    <Stage>
      <div style={{ display: "flex", flexDirection: "column", height: "100%", justifyContent: "space-between", padding: "12px 0" }}>
        <div>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <TapeStripLabel text="PRICE TRAJECTORY · 2025–2026" bg={BTCQ_THEME.cyan} color="#071019" accent="#071019" rotate={-1.1} />
            <span style={{ fontFamily: FONT_MONO, fontSize: 15, fontWeight: 900, color: BTCQ_THEME.muted }}>
              SOURCE: PLUANG / BITKUB
            </span>
          </div>

          <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", marginTop: 18 }}>
            <div>
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 96, lineHeight: 0.9, color: "#FFFFFF" }}>
                −{countDrop}% <span style={{ color: BTCQ_THEME.crimson }}>DROP</span>
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 28, fontWeight: 700, color: "#CBD5E1", marginTop: 8 }}>
                अक्टूबर 2025 के $126,080 पीक से दिसंबर क्रैश तक
              </div>
            </div>
            <div style={{ textAlign: "right", flexShrink: 0 }}>
              <div style={{ fontFamily: FONT_MONO, fontSize: 16, color: BTCQ_THEME.emeraldBright, fontWeight: 900 }}>ATH: $126.1K</div>
              <div style={{ fontFamily: FONT_MONO, fontSize: 16, color: BTCQ_THEME.crimson, fontWeight: 900, marginTop: 4 }}>LOW: &lt; $50K</div>
            </div>
          </div>
        </div>

        {/* True 3D Extruded Price Crash Bars */}
        <ThreePriceCrashCanyon3D width={992} height={820} dur={dur} />

        {/* Honest compact footnote */}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            padding: "14px 24px",
            borderRadius: 12,
            backgroundColor: "rgba(19,31,53,0.92)",
            borderLeft: `6px solid ${BTCQ_THEME.crimson}`,
          }}
        >
          <span style={{ fontFamily: FONT_SANS, fontSize: 24, fontWeight: 700, color: "#F8FAFC" }}>
            साल 2026 की शुरुआत $87,647 से हुई थी — ~46% वार्षिक गिरावट
          </span>
          <span style={{ fontFamily: FONT_MONO, fontSize: 13, fontWeight: 900, color: BTCQ_THEME.amber }}>
            REUTERS DEC 18
          </span>
        </div>
      </div>
    </Stage>
  );
};

/** Beat 05: SCIENCE — Peter Shor Cutout + NASA Quantum Detector Cutout + Taut String Flow */
export const Beat05ShorsAlgorithm: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const detFloat = Math.sin(frame * 0.08) * 14;
  const detScale = interpolate(frame, [0, dur], [0.98, 1.07], CLAMP);
  const shorShift = interpolate(frame, [0, dur], [18, -8], CLAMP);

  return (
    <Stage>
      <div style={{ position: "relative", width: "100%", height: "100%", borderRadius: 24, overflow: "hidden", background: "radial-gradient(circle at 28% 36%, #162B4D 0%, #070D19 72%)" }}>
        {/* Giant background kinetic typography */}
        <div
          style={{
            position: "absolute",
            top: 86,
            left: -10,
            right: -10,
            fontFamily: FONT_DISPLAY,
            fontSize: 192,
            lineHeight: 0.84,
            color: "rgba(34,211,238,0.11)",
            textAlign: "center",
            pointerEvents: "none",
            letterSpacing: "0.02em",
          }}
        >
          SHOR&apos;S<br />MATH
        </div>

        {/* Header Strip */}
        <div style={{ position: "absolute", top: 34, left: 34, right: 34, zIndex: 25 }}>
          <TapeStripLabel text="THE CORE THREAT · 1994 ALGORITHM" bg={BTCQ_THEME.cyan} color="#071019" accent="#071019" rotate={-1.2} />
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: 82, lineHeight: 0.92, color: "#FFFFFF", marginTop: 14, textShadow: "0 10px 26px rgba(0,0,0,0.8)" }}>
            ECDSA <span style={{ color: BTCQ_THEME.crimson }}>VS</span> QUBITS
          </div>
        </div>

        {/* Floating NASA PEACOQ Quantum Detector cutout */}
        <Img
          src={staticFile("episodes/btc_quantum_v1/quantum_detector_cutout.png")}
          style={{
            position: "absolute",
            right: -16,
            top: 230,
            width: 520,
            transform: `translateY(${detFloat}px) scale(${detScale}) rotate(${interpolate(frame, [0, dur], [-4, 4], CLAMP)}deg)`,
            filter: "drop-shadow(0 26px 40px rgba(34,211,238,0.32))",
            zIndex: 10,
          }}
        />

        {/* Real Peter Shor rembg cutout in foreground left */}
        <Img
          src={staticFile("episodes/btc_quantum_v1/peter_shor_cutout.png")}
          style={{
            position: "absolute",
            left: -34,
            bottom: 130,
            height: 820,
            transform: `translateX(${shorShift}px)`,
            filter: "drop-shadow(0 24px 36px rgba(0,0,0,0.75))",
            zIndex: 16,
          }}
        />

        {/* Taut investigative strings connecting attack chain cleanly on badge rails */}
        <CorkboardString x1={578} y1={655} x2={578} y2={830} color={BTCQ_THEME.cyan} sag={0} delayFrames={0} drawFrames={12} zIndex={26} />
        <CorkboardString x1={578} y1={830} x2={578} y2={1005} color={BTCQ_THEME.crimson} sag={0} delayFrames={5} drawFrames={12} zIndex={26} />
        <RedPushpin x={578} y={655} color={BTCQ_THEME.cyan} size={22} />
        <RedPushpin x={578} y={830} color={BTCQ_THEME.amber} size={22} />
        <RedPushpin x={578} y={1005} color={BTCQ_THEME.crimson} size={24} />

        {/* 3 crisp attack-chain tags (zero SaaS cards!) */}
        <div style={{ position: "absolute", right: 34, top: 615, width: 380, backgroundColor: "rgba(7,13,25,0.92)", borderLeft: `6px solid ${BTCQ_THEME.cyan}`, padding: "12px 18px", borderRadius: 10, zIndex: 24 }}>
          <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: BTCQ_THEME.cyan, fontWeight: 900 }}>STEP 01</div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 25, fontWeight: 800, color: "#FFFFFF" }}>Exposed Public Key</div>
        </div>
        <div style={{ position: "absolute", right: 34, top: 790, width: 380, backgroundColor: "rgba(7,13,25,0.92)", borderLeft: `6px solid ${BTCQ_THEME.amber}`, padding: "12px 18px", borderRadius: 10, zIndex: 24 }}>
          <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: BTCQ_THEME.amber, fontWeight: 900 }}>STEP 02</div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 25, fontWeight: 800, color: "#FFFFFF" }}>Future Quantum Solver</div>
        </div>
        <div style={{ position: "absolute", right: 34, top: 965, width: 380, backgroundColor: "rgba(153,27,27,0.92)", borderLeft: `6px solid #FFFFFF`, padding: "12px 18px", borderRadius: 10, zIndex: 24 }}>
          <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: "#FECACA", fontWeight: 900 }}>RISK</div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 25, fontWeight: 800, color: "#FFFFFF" }}>Private Key Derived</div>
        </div>

        {/* Bottom Attribution */}
        <div style={{ position: "absolute", left: 34, right: 34, bottom: 26, display: "flex", justifyContent: "space-between", alignItems: "center", backgroundColor: "rgba(7,13,25,0.9)", padding: "12px 20px", borderRadius: 12, zIndex: 28 }}>
          <span style={{ fontFamily: FONT_SANS, fontSize: 23, fontWeight: 800, color: "#FFFFFF" }}>
            पीटर शोर (MIT) · 1994
          </span>
          <span style={{ fontFamily: FONT_MONO, fontSize: 14, fontWeight: 900, color: BTCQ_THEME.cyan }}>
            PHOTO: WIKIMEDIA / NASA PEACOQ
          </span>
        </div>
      </div>
    </Stage>
  );
};
