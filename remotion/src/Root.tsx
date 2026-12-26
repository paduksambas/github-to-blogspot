import React from "react";
import {Composition} from "remotion";
import {PadukaNews, PadukaNewsProps} from "./PadukaNews";
import cuesData from "./cues.json";

const defaultProps: PadukaNewsProps = {
  headline: "Becak Listrik Uji Coba Daerah",
  categoryBadge: "BERITA PADUKA",
  facts: [
    "Uji coba kendaraan listrik digelar di acara resmi daerah.",
    "Sistem rem dan keseimbangan wajib dicek sebelum jalan umum.",
    "Warga diimbau tetap memakai helm standar saat berkendara.",
  ],
  factTitle: "Uji coba kendaraan listrik di acara resmi daerah",
  sourceLabel: "Sumber: Media Nasional • Hari ini",
  impactText: "Kendaraan listrik tetap harus diuji rem dan keseimbangannya sebelum dipakai di jalan umum.",
  checklist: ["Cek rem sebelum jalan", "Pakai helm standar", "Uji keseimbangan dulu"],
  choiceLeft: "AMAN",
  choiceRight: "BAHAYA",
  cues: cuesData.cues,
  audioFile: "voice.wav",
  imageFile: "ilustrasi.jpg",
  videoFile: "",
  brandLogoFile: "brand_logo.png",
  lionSpeakingFile: "lion_speaking.jpg",
  lionClosedFile: "lion_closed.jpg",
  layoutMode: "berita",
  imageLabel: "(ILUSTRASI)",
  audioDuration: cuesData.duration,
};

export const Root: React.FC = () => (
  <Composition
    id="PadukaNews"
    component={PadukaNews}
    durationInFrames={934}
    fps={30}
    width={1080}
    height={1920}
    defaultProps={defaultProps}
    calculateMetadata={({props}) => ({
      durationInFrames: Math.ceil((props.audioDuration + 0.8) * 30),
    })}
  />
);
