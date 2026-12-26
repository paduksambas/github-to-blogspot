import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  OffthreadVideo,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

// Standar Identitas Terkunci — studio-reels-lokal/PANDUAN_SISTEM.md
const NAVY = "#0A1931";
const MAROON = "#8B1538";
const GOLD = "#FFD700";
const GREEN = "#22C55E";
const RED = "#EF4444";
const FPS = 30;

export type CueWord = {
  text: string;
  start: number;
  end: number;
};

export type Cue = {
  speaker: string;
  text: string;
  start: number;
  end: number;
  words?: CueWord[];
};

export type PadukaNewsProps = {
  headline: string;
  categoryBadge?: string;
  facts?: string[];
  factTitle: string;
  sourceLabel: string;
  impactText: string;
  checklist: string[];
  choiceLeft: string;
  choiceRight: string;
  cues: Cue[];
  audioFile: string;
  imageFile: string;
  videoFile?: string;
  brandLogoFile?: string;
  lionSpeakingFile?: string;
  lionClosedFile?: string;
  layoutMode?: "berita" | "clipping";
  imageLabel: string;
  audioDuration: number;
};

const MONEY_WIN_KW = [
  "rp", "rupiah", "juta", "miliar", "triliun", "cuan", "bonus", "bansos",
  "blt", "gratis", "menang", "juara", "turun", "diskon", "untung", "gaji",
  "thr", "subsidi", "cair", "naik gaji", "hemat", "saldo",
];

const DANGER_NEG_KW = [
  "bahaya", "awas", "waspada", "korupsi", "penjara", "vonis", "tersangka",
  "ditangkap", "batal", "gagal", "dilarang", "tidak", "jangan", "stop",
  "banjir", "longsor", "darurat", "kritis", "penipuan", "scam", "naik",
  "mahal", "rugi", "tewas", "korban", "sanksi", "ancaman", "bui",
];

const pickKeywordColor = (word: string, fallback: string): string => {
  const clean = word.toLowerCase().replace(/[^a-z0-9]/g, "");
  if (!clean) return fallback;
  if (DANGER_NEG_KW.some((k) => clean === k || (k.length >= 5 && clean.includes(k)))) {
    return RED;
  }
  if (MONEY_WIN_KW.some((k) => clean === k || (k.length >= 5 && clean.includes(k)))) {
    return GREEN;
  }
  return fallback;
};

const springIn = (frame: number, fps: number, delay = 0) =>
  spring({
    frame: frame - delay,
    fps,
    config: {damping: 14, stiffness: 180, mass: 0.65},
  });

export const PadukaNews: React.FC<PadukaNewsProps> = (props) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const hasCues = Boolean(props.cues && props.cues.length > 0);
  const cues = hasCues ? props.cues : [{speaker: "PADUKA", text: "", start: 0, end: 3}];
  const tSec = frame / FPS;
  const totalSec = Math.max(1, durationInFrames / FPS);
  const progress = Math.min(1, Math.max(0, frame / Math.max(1, durationInFrames - 1)));

  let cueIdx = cues.findIndex((c) => tSec >= c.start && tSec < c.end);
  if (cueIdx < 0) cueIdx = tSec < (cues[0]?.start ?? 0) ? 0 : cues.length - 1;
  const cue = cues[cueIdx];
  const rawWords = (cue.text || "").split(/\s+/).filter(Boolean);

  // Deteksi kata aktif eksak (zero-drift WordBoundary) + status mulut singa
  let activeWord = 0;
  let isWordSounding = false;
  if (cue.words && cue.words.length > 0) {
    const wi = cue.words.findIndex((w) => tSec >= w.start && tSec <= w.end + 0.05);
    if (wi >= 0) {
      activeWord = wi;
      isWordSounding = true;
    } else {
      activeWord = tSec < cue.words[0].start ? 0 : cue.words.length - 1;
      isWordSounding = false;
    }
  } else {
    const cueProgress = Math.min(1, Math.max(0, (tSec - cue.start) / Math.max(cue.end - cue.start, 0.1)));
    activeWord = Math.min(Math.max(0, rawWords.length - 1), Math.floor(cueProgress * rawWords.length));
    isWordSounding = tSec >= cue.start && tSec <= cue.end;
  }

  // Batasi tampilan subtitle maksimal 3 kata per baris (standar Clipping Viral)
  const displayWords = cue.words && cue.words.length > 0
    ? cue.words.map((w) => w.text)
    : rawWords;

  // Fase adegan berbasis progres durasi (hook 0-2.8s -> 3 fakta -> CTA penutup 4.5s terakhir)
  const isHookScene = tSec < Math.min(3.0, totalSec * 0.14);
  const isCtaScene = hasCues && tSec >= Math.max(totalSec - 4.8, totalSec * 0.78);
  const isFactsScene = !isHookScene && !isCtaScene;
  const layoutMode = props.layoutMode === "clipping" ? "clipping" : "berita";

  const headlineWords = props.headline.toUpperCase().split(/\s+/).filter(Boolean).slice(0, 7);
  const categoryBadge = (props.categoryBadge || "BERITA PADUKA").toUpperCase();
  const factsList = (props.facts && props.facts.length > 0
    ? props.facts
    : [props.factTitle, props.impactText, props.checklist[0] || ""]
  ).filter((f) => f && f.trim().length > 0).slice(0, 3);

  const bgPunch = interpolate(
    frame,
    [0, 14, Math.max(15, Math.round((totalSec - 4.8) * FPS)), Math.max(16, Math.round((totalSec - 4.3) * FPS))],
    [0.06, 0, 0, 0.03],
    {extrapolateLeft: "clamp", extrapolateRight: "clamp"}
  );
  const bgScale = interpolate(frame, [0, durationInFrames], [1.04, 1.14]) + bgPunch;

  // Maskot singa tunggal bermahkota (mulut buka/tutup mengikuti kata aktif + napas halus)
  const mouthOpen = isWordSounding && Math.sin(frame * 1.15) > -0.22;
  const lionFile = mouthOpen
    ? (props.lionSpeakingFile || "lion_speaking.jpg")
    : (props.lionClosedFile || "lion_closed.jpg");
  const lionBob = isWordSounding ? Math.sin(frame * 0.42) * 5 : Math.sin(frame * 0.09) * 2.5;
  const lionScale = isWordSounding ? 1.035 : 1.0;

  const hookIn = springIn(frame, fps, 0);
  const ctaStartFrame = Math.max(0, Math.round((totalSec - 4.8) * FPS));
  const factsStartFrame = Math.round(Math.min(3.0, totalSec * 0.14) * FPS);
  const factsIn = springIn(frame, fps, factsStartFrame);
  const ctaIn = springIn(frame, fps, ctaStartFrame);

  return (
    <AbsoluteFill style={{background: NAVY, fontFamily: "Poppins", overflow: "hidden"}}>
      <Audio src={staticFile(props.audioFile)} />
      <style>{`
        @font-face { font-family: "TitanOne"; src: url(${staticFile("TitanOne-Regular.ttf")}); font-weight: 400; }
        @font-face { font-family: "Anton"; src: url(${staticFile("Anton-Regular.ttf")}); font-weight: 400; }
        @font-face { font-family: "Poppins"; src: url(${staticFile("Poppins-Bold.ttf")}); font-weight: 700; }
      `}</style>

      {/* FULL-SCREEN 9:16 B-ROLL / GAMBAR LATAR */}
      {props.videoFile ? (
        <OffthreadVideo
          src={staticFile(props.videoFile)}
          muted
          style={{
            position: "absolute",
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${1.02 + bgPunch})`,
            filter: "saturate(1.12) contrast(1.08) brightness(.90)",
          }}
        />
      ) : (
        <Img
          src={staticFile(props.imageFile)}
          style={{
            position: "absolute",
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${bgScale})`,
            filter: "saturate(1.12) contrast(1.08) brightness(.86)",
          }}
        />
      )}

      {/* VIGNETTE NAVY BERSIH — area tengah tetap lega untuk visual berita */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(10,25,49,.88) 0%, rgba(10,25,49,.32) 26%, rgba(10,25,49,.08) 50%, rgba(10,25,49,.42) 72%, rgba(10,25,49,.94) 100%)",
        }}
      />

      {/* TOP PROGRESS BAR (Maroon -> Gold) */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 10,
          background: "rgba(255,255,255,.12)",
        }}
      >
        <div
          style={{
            height: "100%",
            width: `${progress * 100}%`,
            background: `linear-gradient(90deg, ${MAROON} 0%, ${GOLD} 100%)`,
          }}
        />
      </div>

      {/* HEADER IDENTITAS PADUKA SAMBAS (SAFE-ZONE ATAS) */}
      <div
        style={{
          position: "absolute",
          top: 76,
          left: 44,
          right: 44,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 16,
        }}
      >
        {/* Tag Maroon sejajar penuh */}
        <div
          style={{
            background: MAROON,
            borderLeft: `7px solid ${GOLD}`,
            borderRadius: 12,
            padding: "13px 24px",
            color: "#FFFFFF",
            fontFamily: "Poppins",
            fontWeight: 700,
            fontSize: 28,
            letterSpacing: 1.5,
            boxShadow: "0 10px 26px rgba(0,0,0,.42)",
            display: "flex",
            alignItems: "center",
            gap: 10,
          }}
        >
          <span style={{color: GOLD, fontSize: 22}}>●</span>
          <span>{categoryBadge}</span>
        </div>

        {/* Logo Resmi Neon Singa Bermahkota + Strip Emas */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 12,
            background: "rgba(10,25,49,.82)",
            border: `2px solid ${GOLD}`,
            borderRadius: 16,
            padding: "8px 16px 8px 10px",
            boxShadow: "0 10px 26px rgba(0,0,0,.42)",
          }}
        >
          <Img
            src={staticFile(props.brandLogoFile || "brand_logo.png")}
            style={{
              width: 54,
              height: 54,
              borderRadius: 12,
              objectFit: "cover",
              border: `2px solid rgba(255,215,0,.7)`,
            }}
          />
          <div style={{lineHeight: 1.05}}>
            <div style={{fontFamily: "TitanOne", fontSize: 24, color: "#FFFFFF", letterSpacing: 0.6}}>
              PADUKA <span style={{color: GOLD}}>SAMBAS</span>
            </div>
            <div
              style={{
                marginTop: 4,
                background: GOLD,
                color: NAVY,
                fontSize: 13,
                fontWeight: 700,
                letterSpacing: 1.4,
                padding: "2px 8px",
                borderRadius: 4,
                textAlign: "center",
              }}
            >
              BERITA • INFO • SAMBAS
            </div>
          </div>
        </div>
      </div>

      {/* SCENE 0: HEADLINE TITAN ONE HOOK (0–3 DETIK, TERBACA TANPA SUARA) */}
      {isHookScene && (
        <div
          style={{
            position: "absolute",
            top: 230,
            left: 44,
            right: 44,
            textAlign: "center",
            transform: `translateY(${interpolate(hookIn, [0, 1], [55, 0])}px) scale(${interpolate(hookIn, [0, 1], [0.88, 1])})`,
            opacity: hookIn,
          }}
        >
          <div
            style={{
              fontFamily: "TitanOne",
              fontSize: headlineWords.length <= 5 ? 96 : 82,
              lineHeight: 1.08,
              letterSpacing: 1,
              textTransform: "uppercase",
              paintOrder: "stroke fill",
              WebkitTextStroke: "8px #071126",
              textShadow: "0 10px 30px rgba(0,0,0,.78)",
            }}
          >
            {headlineWords.map((w, i) => {
              const isGoldTail = i >= headlineWords.length - 2;
              const color = pickKeywordColor(w, isGoldTail ? GOLD : "#FFFFFF");
              return (
                <span key={`${w}-${i}`} style={{color, marginRight: 18, display: "inline-block"}}>
                  {w}
                </span>
              );
            })}
          </div>
        </div>
      )}

      {/* SCENE 1..N: PANEL MAKSIMAL 3 FAKTA BERNOMOR (MODEL BERITA) */}
      {isFactsScene && layoutMode === "berita" && factsList.length > 0 && (
        <div
          style={{
            position: "absolute",
            top: 222,
            left: 48,
            right: 48,
            background: "rgba(10,25,49,.78)",
            border: "1.5px solid rgba(255,215,0,.35)",
            borderLeft: `8px solid ${GOLD}`,
            borderRadius: 22,
            padding: "24px 28px",
            boxShadow: "0 20px 50px rgba(0,0,0,.55)",
            transform: `translateY(${interpolate(factsIn, [0, 1], [44, 0])}px)`,
            opacity: factsIn,
          }}
        >
          <div
            style={{
              color: GOLD,
              fontSize: 24,
              fontWeight: 700,
              letterSpacing: 1.8,
              marginBottom: 14,
            }}
          >
            POIN FAKTA UTAMA
          </div>
          <div style={{display: "flex", flexDirection: "column", gap: 14}}>
            {factsList.map((fact, idx) => {
              const revealAt = factsStartFrame + idx * Math.max(24, Math.round(((totalSec - 8.5) * FPS) / Math.max(2, factsList.length)));
              const s = springIn(frame, fps, idx === 0 ? factsStartFrame : revealAt);
              return (
                <div
                  key={`fact-${idx}`}
                  style={{
                    display: "flex",
                    alignItems: "flex-start",
                    gap: 16,
                    opacity: idx === 0 ? 1 : s,
                    transform: `translateX(${interpolate(idx === 0 ? 1 : s, [0, 1], [-36, 0])}px)`,
                  }}
                >
                  <div
                    style={{
                      width: 44,
                      height: 44,
                      borderRadius: 12,
                      background: idx === 0 ? MAROON : GOLD,
                      color: idx === 0 ? "#FFFFFF" : NAVY,
                      fontFamily: "TitanOne",
                      fontSize: 24,
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      flexShrink: 0,
                      marginTop: 2,
                    }}
                  >
                    {idx + 1}
                  </div>
                  <div
                    style={{
                      color: "#FFFFFF",
                      fontSize: 34,
                      fontWeight: 700,
                      lineHeight: 1.28,
                    }}
                  >
                    {fact}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* SCENE CTA PENUTUP: DUA PILIHAN DISKUSI */}
      {isCtaScene && (
        <div
          style={{
            position: "absolute",
            top: 235,
            left: 48,
            right: 48,
            textAlign: "center",
            opacity: ctaIn,
            transform: `translateY(${interpolate(ctaIn, [0, 1], [40, 0])}px)`,
          }}
        >
          <div
            style={{
              fontFamily: "TitanOne",
              fontSize: 72,
              color: "#FFFFFF",
              letterSpacing: 1,
              WebkitTextStroke: "5px #071126",
              textShadow: "0 8px 24px rgba(0,0,0,.7)",
            }}
          >
            MENURUT <span style={{color: GOLD}}>KALIAN?</span>
          </div>
          <div style={{display: "flex", gap: 22, marginTop: 28}}>
            <div
              style={{
                flex: 1,
                background: GREEN,
                color: "#FFFFFF",
                fontFamily: "TitanOne",
                fontSize: 44,
                borderRadius: 22,
                padding: "28px 14px",
                boxShadow: "0 16px 36px rgba(0,0,0,.5)",
              }}
            >
              {props.choiceLeft}
            </div>
            <div
              style={{
                flex: 1,
                background: MAROON,
                border: `3px solid ${GOLD}`,
                color: "#FFFFFF",
                fontFamily: "TitanOne",
                fontSize: 44,
                borderRadius: 22,
                padding: "28px 14px",
                boxShadow: "0 16px 36px rgba(0,0,0,.5)",
              }}
            >
              {props.choiceRight}
            </div>
          </div>
          <div
            style={{
              marginTop: 22,
              fontSize: 32,
              fontWeight: 700,
              color: GOLD,
              textShadow: "0 4px 16px rgba(0,0,0,.85)",
            }}
          >
            Tulis pendapatmu di kolom komentar!
          </div>
        </div>
      )}

      {/* SUBTITLE KINETIK VIRAL (~60% TINGGI FRAME, TANPA KOTAK, 2–3 KATA, KAPITAL + OUTLINE TEBAL) */}
      {hasCues && (
      <div
        style={{
          position: "absolute",
          top: 1125,
          left: 44,
          right: 118,
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "center",
          gap: "8px 18px",
          textAlign: "center",
        }}
      >
        {displayWords.map((word, idx) => {
          const isActive = idx === activeWord;
          const color = isActive ? pickKeywordColor(word, GOLD) : "#FFFFFF";
          return (
            <span
              key={`${cueIdx}-${idx}-${word}`}
              style={{
                fontFamily: "Anton",
                fontSize: 78,
                lineHeight: 1.08,
                letterSpacing: 1.5,
                textTransform: "uppercase",
                color,
                paintOrder: "stroke fill",
                WebkitTextStroke: "10px #000000",
                textShadow: "0 8px 0 rgba(0,0,0,.9), 0 12px 26px rgba(0,0,0,.85)",
                transform: isActive ? "scale(1.12)" : "scale(1)",
                display: "inline-block",
              }}
            >
              {word}
            </span>
          );
        })}
      </div>
      )}

      {/* SATU MASKOT SINGA BERMAHKOTA HIDUP (MODE BERITA ONLY — MODE CLIPPING TANPA MASKOT) */}
      {layoutMode === "berita" && (
        <div
          style={{
            position: "absolute",
            left: 46,
            bottom: 332,
            transform: `translateY(${lionBob}px) scale(${lionScale})`,
          }}
        >
          <div
            style={{
              width: 214,
              height: 268,
              borderRadius: 26,
              overflow: "hidden",
              border: `4px solid ${isWordSounding ? GOLD : "rgba(255,215,0,.65)"}`,
              boxShadow: isWordSounding
                ? "0 0 0 5px rgba(255,215,0,.22), 0 20px 44px rgba(0,0,0,.7)"
                : "0 18px 40px rgba(0,0,0,.62)",
              background: NAVY,
              position: "relative",
            }}
          >
            <Img
              src={staticFile(lionFile)}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                objectPosition: "center top",
              }}
            />
            <div
              style={{
                position: "absolute",
                left: 0,
                right: 0,
                bottom: 0,
                background: `linear-gradient(180deg, transparent 0%, rgba(10,25,49,.94) 100%)`,
                padding: "16px 10px 8px",
                textAlign: "center",
              }}
            >
              <span
                style={{
                  fontSize: 16,
                  fontWeight: 700,
                  letterSpacing: 1.2,
                  color: isWordSounding ? GOLD : "#E2E8F0",
                }}
              >
                {cue.speaker === "LARA" ? "LARA • REDAKSI" : "PADUKA • HOST"}
              </span>
            </div>
          </div>
        </div>
      )}

      {/* KREDIT SUMBER & LABEL VISUAL JUJUR (SAFE-ZONE DI ATAS TOMBOL PLATFORM) */}
      <div
        style={{
          position: "absolute",
          left: 46,
          right: 120,
          bottom: 258,
          display: "flex",
          alignItems: "center",
          gap: 10,
          flexWrap: "wrap",
        }}
      >
        <div
          style={{
            background: "rgba(10,25,49,.86)",
            border: "1px solid rgba(255,215,0,.45)",
            borderRadius: 10,
            padding: "8px 16px",
            color: "#F8FAFC",
            fontSize: 21,
            fontWeight: 700,
            letterSpacing: 0.3,
          }}
        >
          {props.sourceLabel}
        </div>
        {props.imageLabel ? (
          <div
            style={{
              background: "rgba(139,21,56,.88)",
              borderRadius: 10,
              padding: "8px 14px",
              color: "#FFFFFF",
              fontSize: 19,
              fontWeight: 700,
              letterSpacing: 0.6,
            }}
          >
            {props.imageLabel}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};
