import React from "react";
import { Composition } from "remotion";
import { AffiliateReel, AffiliateReelProps } from "./AffiliateReel";
import { INTRO_OFFSET } from "./PadukaIntro";

const DEFAULT_PROPS: AffiliateReelProps = {
  category: "Gadget & Elektronik",
  hook: "HP Sering Lemot Saat Ngecas? Coba Cek Kabel Ini!",
  productName: "Kabel Fast Charging GaN 65W Anti Panas",
  priceRange: "Rp45.000 - Rp125.000",
  ratingLabel: "⭐ Toko 4.8+ • Produk Pilihan",
  bullets: [
    "Pengisian super cepat & stabil tanpa bikin HP cepat panas",
    "Serat braided kuat, anti putus dipakai harian di rumah & kantor",
    "Harga ramah kantong dengan kompatibilitas universal Type-C",
  ],
  productImage: "brand/paduka.jpg",
  accentA: "#22d3ee",
  accentB: "#facc15",
  introVariant: "CREST",
  timing: {
    durationInFrames: 780,
    s2Start: 120,
    b1Start: 135,
    b2Start: 270,
    b3Start: 405,
    s3Start: 540,
    s4Start: 645,
    captions: [
      { startFrame: 8, endFrame: 115, speaker: "LARA", text: "HP sering lemot saat ngecas?" },
      { startFrame: 125, endFrame: 265, speaker: "PADUKA", text: "Kabel GaN 65W bikin arus stabil & anti panas" },
      { startFrame: 270, endFrame: 400, speaker: "LARA", text: "Cocok buat kerja & bepergian harian!" },
      { startFrame: 405, endFrame: 535, speaker: "PADUKA", text: "Material braided awet harga hemat" },
      { startFrame: 540, endFrame: 640, speaker: "LARA", text: "Cek rating 4.8+ sebelum checkout!" },
      { startFrame: 645, endFrame: 760, speaker: "LARA", text: "Cek Showcase Paduka Sambas sekarang!" },
    ],
  },
};

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="AffiliateReel"
      component={AffiliateReel}
      durationInFrames={(DEFAULT_PROPS.timing?.durationInFrames ?? 780) + INTRO_OFFSET}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={DEFAULT_PROPS}
      calculateMetadata={({ props }) => {
        const total = (props.timing?.durationInFrames ?? 780) + INTRO_OFFSET;
        return {
          durationInFrames: Math.max(180, total),
        };
      }}
    />
  );
};
