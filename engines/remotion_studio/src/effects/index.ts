export { GlassWidgetOverlay } from "./GlassWidgetOverlay";
export { FullBleedDepthStage } from "./FullBleedDepthStage";
export { ParallaxCutoutStage } from "./ParallaxCutoutStage";
export { SpotlightFocusStage } from "./SpotlightFocusStage";
export { MagnifyingRevealStage } from "./MagnifyingRevealStage";
export { TornPaperClippingStage } from "./TornPaperClippingStage";
export { EvidencePinStage } from "./EvidencePinStage";
export { DiagonalSplitStage } from "./DiagonalSplitStage";
export { KineticTypeBeat } from "./KineticTypeBeat";
export type { EffectStageProps, MasterStyleId, StageEffectId } from "./types";
export { getMasterPalette, getMasterStyle } from "./types";

import type { MasterStyleId, StageEffectId } from "./types";

const STYLE_EFFECT_ROTATION: Record<MasterStyleId, StageEffectId[]> = {
  newspaper_cream: [
    "torn_paper",
    "magnifying_reveal",
    "fullbleed_depth",
    "diagonal_split",
    "kinetic_type",
    "parallax_cutout",
  ],
  newspaper_noir: [
    "evidence_pin",
    "spotlight_focus",
    "torn_paper",
    "magnifying_reveal",
    "fullbleed_depth",
    "kinetic_type",
  ],
  docu_kinetic: [
    "fullbleed_depth",
    "parallax_cutout",
    "spotlight_focus",
    "magnifying_reveal",
    "kinetic_type",
    "diagonal_split",
  ],
  briefing_finance: [
    "diagonal_split",
    "magnifying_reveal",
    "fullbleed_depth",
    "kinetic_type",
    "parallax_cutout",
    "torn_paper",
  ],
  pulse_sports: [
    "spotlight_focus",
    "diagonal_split",
    "fullbleed_depth",
    "parallax_cutout",
    "kinetic_type",
    "magnifying_reveal",
  ],
};

/**
 * Deterministically select a dynamic stage effect for a beat while guaranteeing
 * NO two consecutive beats reuse the exact same effect.
 */
export function selectStageEffect(
  style: MasterStyleId,
  beatIdx: number,
  archetype: string,
  hasPhoto: boolean,
  hasCutout: boolean,
  prevEffect?: StageEffectId | "",
): StageEffectId {
  if (!hasPhoto) return "kinetic_type";
  if (hasCutout && prevEffect !== "parallax_cutout" && archetype !== "split_compare") {
    return "parallax_cutout";
  }
  const rot = STYLE_EFFECT_ROTATION[style] || STYLE_EFFECT_ROTATION.docu_kinetic;
  let pick: StageEffectId;
  if (archetype === "split_compare") {
    pick = "diagonal_split";
  } else if (archetype === "proof_card" && style === "newspaper_noir") {
    pick = "evidence_pin";
  } else if (archetype === "proof_card" && (style === "newspaper_cream" || style === "briefing_finance")) {
    pick = "torn_paper";
  } else if (archetype === "headline_cutout" && beatIdx === 0) {
    pick = style === "newspaper_noir" ? "evidence_pin" : style === "newspaper_cream" ? "torn_paper" : "fullbleed_depth";
  } else {
    pick = rot[beatIdx % rot.length];
  }
  if (pick === prevEffect) {
    for (let i = 0; i < rot.length; i++) {
      const cand = rot[(beatIdx + 1 + i) % rot.length];
      if (cand !== prevEffect) {
        pick = cand;
        break;
      }
    }
  }
  return pick;
}
