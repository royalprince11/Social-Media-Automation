import React from "react";
import { VintageFrontPageScene } from "../components/RealNewspaperScenes";
import type { StudioBeatSpec, StudioPalette } from "./types";

/** Full-broadsheet Newspaper Exclusive front-page beat supporting both photo and live muted video clip. */
export const NewspaperBroadsheet: React.FC<{
  beat: StudioBeatSpec;
  palette: StudioPalette;
}> = ({ beat }) => {
  const extra = beat as unknown as { masthead?: string; clip_credit?: string; body_text?: string };
  const headline = String(beat.headline || "SPECIAL REPORT").trim();
  const subHeadline = String(beat.subline || "").trim();
  const bodyText = String(extra.body_text || beat.quote || subHeadline || headline).trim();
  const quoteText = String(beat.quote || subHeadline || headline).trim();
  const masthead = String(extra.masthead || "NEWSPAPER EXCLUSIVE").trim().toUpperCase();
  const bannerText = String(beat.eyebrow || beat.badge || "EXCLUSIVE REPORT").trim().toUpperCase().slice(0, 32);
  const sourceCredit = String(
    extra.clip_credit || beat.photo_credit || beat.source_credit || beat.quote_author || "PRESS DESK"
  ).trim();

  return (
    <VintageFrontPageScene
      masthead={masthead}
      bannerText={bannerText}
      volumeText="INDIA EDITION"
      editionText={String(beat.stamp || "LIVE EDITION").trim().toUpperCase().slice(0, 24)}
      dateText={String(beat.date_label || "SPECIAL DISPATCH").trim().toUpperCase().slice(0, 24)}
      headline={headline}
      subHeadline={subHeadline}
      bodyText={bodyText}
      quoteText={quoteText}
      mediaUrl={String(beat.photo || "")}
      videoUrl={String(beat.video_src || "")}
      sourceCredit={sourceCredit}
      durationFrames={Math.max(45, Number(beat.duration_frames) || 120)}
      noir={beat.theme === "dark"}
      embedded
    />
  );
};
