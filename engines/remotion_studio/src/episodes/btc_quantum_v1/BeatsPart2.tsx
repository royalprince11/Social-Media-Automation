import React from "react";
import { Img, OffthreadVideo, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import {
  DeskStamp,
  TapeStripLabel,
  TornPhotoPrint,
} from "../../components/EditorialDeskKit";
import {
  BTCQ_THEME,
  CLAMP,
  FONT_DISPLAY,
  FONT_MONO,
  FONT_SANS,
  STAGE_BOX,
} from "./theme";
import { ThreeQuantumCryostat3D } from "./ThreeQuantumScenes";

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

/** Beat 06: HARDWARE — Real muted NASA Supercomputer Video Clip + New Delhi IBM Quantum Demo */
export const Beat06HardwareProof: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const leftScale = interpolate(frame, [0, dur], [1.0, 1.07], CLAMP);
  const rightY = interpolate(frame, [0, dur], [12, -10], CLAMP);

  return (
    <Stage>
      <div style={{ display: "flex", flexDirection: "column", height: "100%", justifyContent: "space-between", padding: "8px 0" }}>
        <div>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <TapeStripLabel text="REAL HARDWARE · GLOBAL TO INDIA" bg={BTCQ_THEME.cyan} color="#071019" accent="#071019" rotate={-1.2} />
            <span style={{ fontFamily: FONT_MONO, fontSize: 14, fontWeight: 900, color: BTCQ_THEME.amber }}>
              NASA · IBM
            </span>
          </div>
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: 80, lineHeight: 0.92, color: "#FFFFFF", marginTop: 12 }}>
            FROM <span style={{ color: BTCQ_THEME.cyan }}>LAB</span> TO REAL WORLD
          </div>
        </div>

        {/* Real 5.5s Muted NASA Modular Supercomputer B-Roll Video */}
        <div
          style={{
            position: "relative",
            width: "100%",
            height: 520,
            borderRadius: 22,
            overflow: "hidden",
            border: `3px solid ${BTCQ_THEME.cyan}`,
            boxShadow: "0 24px 56px rgba(0,0,0,0.62)",
            backgroundColor: BTCQ_THEME.bgDeep,
          }}
        >
          <OffthreadVideo
            src={staticFile("episodes/btc_quantum_v1/nasa_supercomputer_clip.mp4")}
            muted
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
          <div
            style={{
              position: "absolute",
              inset: 0,
              background: "linear-gradient(180deg, rgba(7,13,25,0.2) 0%, transparent 48%, rgba(7,13,25,0.86) 100%)",
              pointerEvents: "none",
            }}
          />
          <div
            style={{
              position: "absolute",
              left: 20,
              right: 20,
              bottom: 16,
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
            }}
          >
            <span style={{ fontFamily: FONT_MONO, fontSize: 15, fontWeight: 900, color: BTCQ_THEME.cyan, backgroundColor: "rgba(7,13,25,0.85)", padding: "5px 14px", borderRadius: 99 }}>
              ● REAL FOOTAGE · NASA MODULAR SUPERCOMPUTER
            </span>
            <span style={{ fontFamily: FONT_MONO, fontSize: 13, color: "#E2E8F0" }}>PUBLIC DOMAIN</span>
          </div>
        </div>

        {/* Overlapping physical photo prints — featuring real New Delhi IBM Quantum Demo */}
        <div style={{ position: "relative", height: 500, width: "100%" }}>
          <div style={{ position: "absolute", left: 10, top: 18, transform: `scale(${leftScale})` }}>
            <TornPhotoPrint
              src={staticFile("episodes/btc_quantum_v1/ibm_quantum_delhi.jpg")}
              width={480}
              height={460}
              polaroid
              tape
              rotate={-3}
              seed={21}
              caption="NEW DELHI · IBM QUANTUM DEMO"
              objectPosition="50% 28%"
            />
          </div>
          <div style={{ position: "absolute", right: 12, top: 38 + rightY }}>
            <TornPhotoPrint
              src={staticFile("episodes/btc_quantum_v1/ibm_quantum_chandelier.jpg")}
              width={460}
              height={400}
              polaroid
              pin
              tape={false}
              rotate={3.2}
              seed={32}
              caption="IBM QUANTUM CRYOSTAT"
              objectPosition="50% 45%"
            />
          </div>
        </div>
      </div>
    </Stage>
  );
};

/** Beat 07: EXPOSED COINS — D-Wave Quantum Wafer + ASIC Mining Hall + 4M-7M BTC Stat */
export const Beat07ExposedCoins: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const s1 = interpolate(frame, [0, dur], [1.02, 1.11], CLAMP);
  const s2 = interpolate(frame, [0, dur], [1.08, 1.01], CLAMP);
  const moveBillions = Math.round(interpolate(frame, [0, 38], [12, 30], CLAMP));

  return (
    <Stage>
      <div style={{ position: "relative", width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-between", padding: "12px 0" }}>
        <div>
          <TapeStripLabel text="ON-CHAIN EXPOSURE · DEC 2026" bg={BTCQ_THEME.amber} color="#111318" accent="#111318" rotate={-1} />
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: 108, lineHeight: 0.9, color: "#FFFFFF", marginTop: 14 }}>
            <span style={{ color: BTCQ_THEME.btcOrange }}>4M–7M</span> BTC
          </div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 30, fontWeight: 700, color: "#E2E8F0", marginTop: 8 }}>
            पुराने व रियूज़्ड वॉलेट्स में पब्लिक की पहले से एक्सपोज़्ड
          </div>
        </div>

        {/* Dual high-res macro photos with counter-Ken Burns motion */}
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 22, height: 590 }}>
          <div style={{ position: "relative", borderRadius: 20, overflow: "hidden", border: `2.5px solid ${BTCQ_THEME.btcOrange}` }}>
            <Img
              src={staticFile("episodes/btc_quantum_v1/btc_mining_facility.jpg")}
              style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${s1})` }}
            />
            <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, transparent 55%, rgba(7,13,25,0.92) 100%)" }} />
            <div style={{ position: "absolute", left: 18, right: 18, bottom: 18 }}>
              <div style={{ fontFamily: FONT_MONO, fontSize: 13, color: BTCQ_THEME.amber, fontWeight: 900 }}>LEGACY P2PK / REUSED</div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 24, fontWeight: 800, color: "#FFFFFF", marginTop: 4 }}>~1.1M Satoshi-Era Coins</div>
            </div>
          </div>

          <div style={{ position: "relative", borderRadius: 20, overflow: "hidden", border: `2.5px solid ${BTCQ_THEME.cyan}` }}>
            <Img
              src={staticFile("episodes/btc_quantum_v1/dwave_wafer.jpg")}
              style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${s2})` }}
            />
            <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, transparent 55%, rgba(7,13,25,0.92) 100%)" }} />
            <div style={{ position: "absolute", left: 18, right: 18, bottom: 18 }}>
              <div style={{ fontFamily: FONT_MONO, fontSize: 13, color: BTCQ_THEME.cyan, fontWeight: 900 }}>QUANTUM WAFER</div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 24, fontWeight: 800, color: "#FFFFFF", marginTop: 4 }}>Migration Race Underway</div>
            </div>
          </div>
        </div>

        {/* Highlight Banner — $30B Migrated */}
        <div
          style={{
            background: "linear-gradient(90deg, rgba(8,145,178,0.28) 0%, rgba(19,31,53,0.95) 100%)",
            border: `2px solid ${BTCQ_THEME.cyan}`,
            borderRadius: 18,
            padding: "24px 30px",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <div>
            <div style={{ fontFamily: FONT_MONO, fontSize: 16, fontWeight: 900, color: BTCQ_THEME.cyan, letterSpacing: "0.1em" }}>
              ONE-WEEK WALLET SHIFT
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 27, fontWeight: 700, color: "#FFFFFF", marginTop: 4 }}>
              सेफ Taproot / SegWit एड्रेस में ट्रांसफर
            </div>
          </div>
          <div style={{ textAlign: "right", flexShrink: 0 }}>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 78, lineHeight: 0.9, color: BTCQ_THEME.emeraldBright }}>
              ${moveBillions}B+
            </div>
            <div style={{ fontFamily: FONT_MONO, fontSize: 13, color: "#CBD5E1", marginTop: 4 }}>CHAINALYSIS / CITI</div>
          </div>
        </div>
      </div>
    </Stage>
  );
};

/** Beat 08: INDIA IMPACT — RBI Mumbai HQ Banner + 3 Numbered Editorial Tax Strips */
export const Beat08IndiaTaxTrap: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const rbiScale = interpolate(frame, [0, dur], [1.02, 1.11], CLAMP);

  const items = [
    { num: "01", title: "30% FLAT TAX", sub: "क्रिप्टो प्रॉफिट पर — कोई इनकम स्लैब छूट नहीं", color: BTCQ_THEME.crimson },
    { num: "02", title: "1% TDS DEDUCTION", sub: "हर योग्य सेल / ट्रांसफर पर कैश-फ्लो कटौती", color: BTCQ_THEME.btcOrange },
    { num: "03", title: "0% LOSS OFFSET", sub: "नुकसान न सेट-ऑफ, न अगले साल कैरी-फॉरवर्ड", color: BTCQ_THEME.cyan },
  ];

  return (
    <Stage>
      <div style={{ display: "flex", flexDirection: "column", height: "100%", justifyContent: "space-between", padding: "8px 0" }}>
        {/* Real RBI Mumbai HQ Hero Frame */}
        <div style={{ position: "relative", height: 470, borderRadius: 22, overflow: "hidden", border: `3px solid ${BTCQ_THEME.amber}` }}>
          <Img
            src={staticFile("episodes/btc_quantum_v1/rbi_mumbai.jpg")}
            style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 35%", transform: `scale(${rbiScale})` }}
          />
          <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, rgba(7,13,25,0.28) 0%, rgba(7,13,25,0.88) 100%)" }} />
          <div style={{ position: "absolute", top: 22, left: 24 }}>
            <TapeStripLabel text="INDIA INVESTOR REALITY" bg={BTCQ_THEME.amber} color="#111318" accent="#111318" rotate={-1.4} />
          </div>
          <div style={{ position: "absolute", left: 26, right: 26, bottom: 22 }}>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 82, lineHeight: 0.9, color: "#FFFFFF", textShadow: "0 10px 26px rgba(0,0,0,0.9)" }}>
              DOUBLE <span style={{ color: BTCQ_THEME.amber }}>TAX HIT</span>
            </div>
            <div style={{ fontFamily: FONT_MONO, fontSize: 15, fontWeight: 900, color: "#E2E8F0", marginTop: 8 }}>
              RESERVE BANK OF INDIA, MUMBAI · SCHEDULE VDA RULES
            </div>
          </div>
        </div>

        {/* 3 Numbered Editorial Strips */}
        <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
          {items.map((it, idx) => {
            const p = spring({ frame: Math.max(0, frame - idx * 6), fps, config: { damping: 18, stiffness: 220 } });
            return (
              <div
                key={it.num}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 24,
                  padding: "26px 28px",
                  borderRadius: 16,
                  backgroundColor: "rgba(19,31,53,0.94)",
                  borderLeft: `10px solid ${it.color}`,
                  transform: `translateX(${(1 - p) * 28}px)`,
                  boxShadow: "0 16px 36px rgba(0,0,0,0.45)",
                }}
              >
                <div style={{ fontFamily: FONT_DISPLAY, fontSize: 66, lineHeight: 1, color: it.color, minWidth: 74 }}>
                  {it.num}
                </div>
                <div>
                  <div style={{ fontFamily: FONT_DISPLAY, fontSize: 48, lineHeight: 0.96, color: "#FFFFFF" }}>
                    {it.title}
                  </div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 27, fontWeight: 700, color: "#CBD5E1", marginTop: 6 }}>
                    {it.sub}
                  </div>
                </div>
              </div>
            );
          })}
        </div>

        <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: BTCQ_THEME.muted, textAlign: "right", letterSpacing: "0.08em" }}>
          SOURCE: INDIA VDA TAX FRAMEWORK · EDUCATIONAL INFO ONLY
        </div>
      </div>
    </Stage>
  );
};

/** Beat 09: TWIST — 3D SCENE #3 (Golden Quantum Cryostat + Emerald BIP-360 Shield) + Adam Back Cutout */
export const Beat09NotHackedTwist: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const adamShift = interpolate(frame, [0, dur], [18, -6], CLAMP);

  return (
    <Stage>
      <div style={{ position: "relative", width: "100%", height: "100%", borderRadius: 24, overflow: "hidden", background: "radial-gradient(circle at 30% 44%, #0B2E26 0%, #070D19 72%)" }}>
        <div style={{ position: "absolute", top: 34, left: 34, right: 34, display: "flex", justifyContent: "space-between", alignItems: "center", zIndex: 25 }}>
          <TapeStripLabel text="THE REALITY CHECK" bg={BTCQ_THEME.emeraldBright} color="#062018" accent="#062018" rotate={-1.2} />
          <DeskStamp label="NOT HACKED" color={BTCQ_THEME.emeraldBright} bg="rgba(6,32,24,0.92)" rotate={-4} delayFrames={3} fontSize={22} />
        </div>

        <div style={{ position: "absolute", top: 102, left: 34, right: 34, zIndex: 24 }}>
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: 90, lineHeight: 0.9, color: "#FFFFFF" }}>
            <span style={{ color: BTCQ_THEME.emeraldBright }}>NO</span> QUANTUM<br />BREAK TODAY
          </div>
        </div>

        {/* 3D Scene #3: Golden Cryostat Quantum Chandelier + Emerald Wireframe Shield */}
        <div style={{ position: "absolute", left: -12, top: 280, zIndex: 14 }}>
          <ThreeQuantumCryostat3D width={580} height={700} />
        </div>

        {/* Real Adam Back cutout (Blockstream CEO) */}
        <Img
          src={staticFile("episodes/btc_quantum_v1/adam_back_cutout.png")}
          style={{
            position: "absolute",
            right: -18,
            bottom: 142,
            height: 785,
            transform: `translateX(${adamShift}px)`,
            filter: "drop-shadow(0 24px 36px rgba(0,0,0,0.78))",
            zIndex: 18,
          }}
        />

        {/* Bottom Defense Roadmap Strip */}
        <div
          style={{
            position: "absolute",
            left: 30,
            right: 30,
            bottom: 30,
            backgroundColor: "rgba(7,13,25,0.94)",
            border: `2.5px solid ${BTCQ_THEME.emerald}`,
            borderRadius: 16,
            padding: "20px 26px",
            zIndex: 26,
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 16 }}>
            <div>
              <div style={{ fontFamily: FONT_MONO, fontSize: 15, fontWeight: 900, color: BTCQ_THEME.emeraldBright }}>
                POST-QUANTUM UPGRADES IN DRAFT
              </div>
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 42, color: "#FFFFFF", marginTop: 4 }}>
                BIP-360 · WAYSTONE · HASHSTONE
              </div>
            </div>
            <div style={{ textAlign: "right", fontFamily: FONT_SANS, fontSize: 22, fontWeight: 800, color: "#CBD5E1" }}>
              Adam Back urged<br />careful review
            </div>
          </div>
        </div>
      </div>
    </Stage>
  );
};

/** Beat 10: OUTRO — Atmospheric IBM Quantum System One + Tension Race Bars */
export const Beat10Outro: React.FC<{ dur: number }> = ({ dur }) => {
  const frame = useCurrentFrame();
  const bgScale = interpolate(frame, [0, dur], [1.12, 1.02], CLAMP);
  const barUpgrade = interpolate(frame, [0, 36], [30, 74], CLAMP);
  const barQuantum = interpolate(frame, [0, 36], [22, 62], CLAMP);

  return (
    <Stage>
      <div style={{ position: "relative", width: "100%", height: "100%", borderRadius: 24, overflow: "hidden", backgroundColor: BTCQ_THEME.bgDeep }}>
        <Img
          src={staticFile("episodes/btc_quantum_v1/ibm_quantum_chandelier.jpg")}
          style={{
            position: "absolute",
            inset: 0,
            width: "100%",
            height: "100%",
            objectFit: "cover",
            objectPosition: "50% 45%",
            transform: `scale(${bgScale})`,
            opacity: 0.65,
          }}
        />
        <div
          style={{
            position: "absolute",
            inset: 0,
            background: "linear-gradient(180deg, rgba(7,13,25,0.88) 0%, rgba(7,13,25,0.34) 46%, rgba(7,13,25,0.95) 100%)",
          }}
        />

        <div style={{ position: "absolute", top: 64, left: 36, right: 36, textAlign: "center" }}>
          <TapeStripLabel text="THE 2027 RACE" bg={BTCQ_THEME.btcOrange} color="#111318" accent="#111318" rotate={-1} />
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: 122, lineHeight: 0.9, color: "#FFFFFF", marginTop: 22, textShadow: "0 14px 36px rgba(0,0,0,0.92)" }}>
            SURVIVE<br />
            <span style={{ color: BTCQ_THEME.cyan }}>Q-DAY?</span>
          </div>
        </div>

        {/* Tension Bars */}
        <div style={{ position: "absolute", left: 42, right: 42, bottom: 138, display: "flex", flexDirection: "column", gap: 22 }}>
          <div>
            <div style={{ display: "flex", justifyContent: "space-between", fontFamily: FONT_MONO, fontSize: 18, fontWeight: 900, color: BTCQ_THEME.emeraldBright, marginBottom: 8 }}>
              <span>POST-QUANTUM UPGRADE (BIP-360)</span>
              <span>ACTIVE R&amp;D</span>
            </div>
            <div style={{ height: 22, borderRadius: 99, backgroundColor: "rgba(255,255,255,0.12)", overflow: "hidden" }}>
              <div style={{ width: `${barUpgrade}%`, height: "100%", background: `linear-gradient(90deg, ${BTCQ_THEME.emerald}, ${BTCQ_THEME.cyan})` }} />
            </div>
          </div>
          <div>
            <div style={{ display: "flex", justifyContent: "space-between", fontFamily: FONT_MONO, fontSize: 18, fontWeight: 900, color: BTCQ_THEME.btcOrange, marginBottom: 8 }}>
              <span>AI + QUANTUM PROGRESS</span>
              <span>ACCELERATING</span>
            </div>
            <div style={{ height: 22, borderRadius: 99, backgroundColor: "rgba(255,255,255,0.12)", overflow: "hidden" }}>
              <div style={{ width: `${barQuantum}%`, height: "100%", background: `linear-gradient(90deg, ${BTCQ_THEME.btcOrange}, ${BTCQ_THEME.crimson})` }} />
            </div>
          </div>
        </div>

        <div style={{ position: "absolute", left: 36, right: 36, bottom: 38, textAlign: "center", fontFamily: FONT_SANS, fontSize: 30, fontWeight: 800, color: "#FFFFFF" }}>
          क्या बिटकॉइन समय रहते अपना कवच बदल पाएगा?
        </div>
      </div>
    </Stage>
  );
};
