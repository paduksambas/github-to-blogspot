import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  interpolate,
  Sequence,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

import { INTRO_DURATION, INTRO_OFFSET, PadukaIntro, PadukaIntroVariant } from "./PadukaIntro";

export type CaptionCue = {
  startFrame: number;
  endFrame: number;
  text: string;
  speaker?: "PADUKA" | "LARA";
};

export type AffiliateTiming = {
  durationInFrames: number;
  s2Start: number;
  b1Start: number;
  b2Start: number;
  b3Start: number;
  s3Start: number;
  s4Start: number;
  captions: CaptionCue[];
};

export type AffiliateReelProps = {
  category: string;
  hook: string;
  productName: string;
  priceRange: string;
  ratingLabel: string;
  bullets: string[];
  productImage: string;
  accentA: string;
  accentB: string;
  voiceoverFile?: string;
  timing?: AffiliateTiming;
  introVariant?: PadukaIntroVariant;
};

const MainAffiliateContent: React.FC<AffiliateReelProps> = ({
  category,
  hook,
  productName,
  priceRange,
  ratingLabel,
  bullets,
  productImage,
  accentA,
  accentB,
  voiceoverFile,
  timing,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames: totalCompFrames } = useVideoConfig();
  const durationInFrames = Math.max(240, totalCompFrames - INTRO_OFFSET);

  // Beat-reactive continuous motion (122 BPM)
  const timeSec = frame / fps;
  const beatPhase = (timeSec * (122 / 60)) % 1;
  const beatPulse = Math.exp(-beatPhase * 5.2);
  const gridOffset = (frame * 1.35) % 58;
  const glowShiftX = Math.sin(frame / 30) * 80;
  const glowShiftY = Math.cos(frame / 36) * 65;
  const progressPct = Math.min(100, (frame / durationInFrames) * 100);
  const floatY = Math.sin(frame / 15) * 9;
  const prodTilt = Math.sin(frame / 22) * 1.8;
  const shimmerPos = interpolate((frame - 90) % 80, [0, 48], [-40, 140], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Scene cut timings synchronized to PADUKA & LARA speech cues
  const s2Start = timing?.s2Start ?? Math.round(durationInFrames * 0.2);
  const s1End = s2Start + 3;
  const bStarts = [
    timing?.b1Start ?? s2Start + 10,
    timing?.b2Start ?? Math.round(durationInFrames * 0.36),
    timing?.b3Start ?? Math.round(durationInFrames * 0.52),
  ];
  const s3Start = timing?.s3Start ?? Math.round(durationInFrames * 0.68);
  const s2End = s3Start + 3;
  const s4Start = timing?.s4Start ?? Math.round(durationInFrames * 0.82);
  const s3End = s4Start + 2;

  const cutPoints = [s2Start, s3Start, s4Start];
  let cutFlash = 0;
  let cutZoom = 1;
  for (const cp of cutPoints) {
    const dt = frame - cp;
    if (dt >= 0 && dt <= 14) {
      cutFlash = Math.max(cutFlash, interpolate(dt, [0, 3, 14], [0, 0.24, 0]));
      cutZoom = Math.max(cutZoom, 1 + Math.sin((dt / 14) * Math.PI) * 0.03);
    }
  }

  const activeCaption = timing?.captions.find(
    (c) => frame >= c.startFrame && frame <= c.endFrame
  );
  const activeSpeaker = activeCaption?.speaker ?? "LARA";
  const captionSpring = activeCaption
    ? spring({
        frame: Math.max(0, frame - activeCaption.startFrame),
        fps,
        config: { damping: 12, stiffness: 230 },
      })
    : 0;

  // Scene 1: Kinetic Hook + Floating Product Teaser
  const hookSpring = spring({ frame, fps, config: { damping: 11, stiffness: 150 } });
  const hookExit = interpolate(frame, [s1End - 10, s1End], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const hookExitScale = interpolate(frame, [s1End - 10, s1End], [1, 1.09], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const hookWords = hook.split(" ");

  // Scene 2: Product Showcase Stage + 3 Benefits
  const s2Frame = frame - s2Start;
  const cardIn = spring({ frame: Math.max(0, s2Frame), fps, config: { damping: 12, stiffness: 135 } });
  const cardExit = interpolate(frame, [s2End - 10, s2End], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const cardExitY = interpolate(frame, [s2End - 10, s2End], [0, -75], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  // Scene 3: Paduka & Lara Host Verdict + Trust Pillars
  const s3Frame = frame - s3Start;
  const s3Exit = interpolate(frame, [s3End - 10, s3End], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  // Scene 4: CTA Keranjang Kuning Finale
  const s4Frame = frame - s4Start;
  const ctaIn = spring({ frame: Math.max(0, s4Frame), fps, config: { damping: 11, stiffness: 140 } });
  const ctaPulse = 1 + beatPulse * 0.05;
  const arrowBounceY = Math.sin(Math.max(0, s4Frame) / 3.0) * 10;
  const rippleScale = interpolate(Math.max(0, s4Frame) % 26, [0, 26], [1, 1.25]);
  const rippleOpacity = interpolate(Math.max(0, s4Frame) % 26, [0, 26], [0.58, 0]);

  const particles = Array.from({ length: 12 }, (_, i) => {
    const px = ((i * 89 + 45) % 820) + 50;
    const speed = 1.15 + (i % 4) * 0.5;
    const py = 1960 - ((frame * speed + i * 165) % 2000);
    const size = 6 + (i % 3) * 4;
    const opacity = 0.2 + (i % 3) * 0.14 + beatPulse * 0.12;
    return { px, py, size, opacity, color: i % 2 === 0 ? accentA : accentB };
  });

  const eqBars = Array.from({ length: 16 }, (_, i) => {
    const wave = Math.abs(Math.sin(timeSec * 8.2 + i * 0.72));
    const centerWeight = 1 - Math.abs(i - 7.5) / 10;
    const h = 8 + (wave * 22 + beatPulse * 26) * centerWeight;
    return Math.max(7, Math.round(h));
  });

  const productSrc = productImage.startsWith("http") ? productImage : staticFile(productImage);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#070c18",
        fontFamily: "'Segoe UI', Roboto, Arial, sans-serif",
        color: "#f8fafc",
        overflow: "hidden",
        transform: `scale(${cutZoom})`,
      }}
    >
      {/* AUDIO: Beat BGM (ducks cleanly on voiceover, boosts on Finale CTA) + 2-Voice Dialogue + SFX Pops */}
      <Audio
        src={staticFile("audio/bgm-affiliate.wav")}
        loop
        volume={(f) => {
          const fadeOutStart = Math.max(40, durationInFrames - 18);
          const duckPoint = Math.min(Math.max(20, s4Start - 5), fadeOutStart - 16);
          const boostPoint = Math.min(duckPoint + 14, fadeOutStart - 1);
          return interpolate(
            f,
            [0, 10, duckPoint, boostPoint, fadeOutStart, Math.max(fadeOutStart + 1, durationInFrames)],
            [0, 0.28, 0.28, 0.52, 0.52, 0],
            { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
          );
        }}
      />
      {voiceoverFile ? (
        <Sequence from={6}>
          <Audio src={staticFile(`audio/${voiceoverFile}`)} volume={1.0} />
        </Sequence>
      ) : null}
      {[0, s2Start, s3Start, s4Start].map((startF) => (
        <Sequence key={`sc-${startF}`} from={startF} durationInFrames={12}>
          <Audio src={staticFile("audio/sfx-pop.wav")} volume={0.28} />
        </Sequence>
      ))}
      {bStarts.slice(1).map((bf, i) => (
        <Sequence key={`bul-${i}-${bf}`} from={bf} durationInFrames={10}>
          <Audio src={staticFile("audio/sfx-pop.wav")} volume={0.16} />
        </Sequence>
      ))}

      {/* Subtle Ambient Product Backdrop */}
      <Img
        src={productSrc}
        style={{
          position: "absolute",
          inset: 0,
          width: "100%",
          height: "100%",
          objectFit: "cover",
          opacity: 0.14,
          filter: "blur(24px) saturate(1.2)",
          transform: `scale(${1.08 + beatPulse * 0.02})`,
        }}
      />

      {/* Ambient Neon Glows + CAD Grid */}
      <div
        style={{
          position: "absolute",
          left: 60 + glowShiftX,
          top: 200 + glowShiftY,
          width: 600,
          height: 600,
          borderRadius: "50%",
          background: accentA,
          opacity: 0.22 + beatPulse * 0.13,
          filter: "blur(145px)",
        }}
      />
      <div
        style={{
          position: "absolute",
          right: 40 - glowShiftX,
          bottom: 240 - glowShiftY,
          width: 640,
          height: 640,
          borderRadius: "50%",
          background: accentB,
          opacity: 0.2 + beatPulse * 0.12,
          filter: "blur(145px)",
        }}
      />
      <div
        style={{
          position: "absolute",
          inset: -60,
          backgroundImage: `linear-gradient(${accentA}14 1px, transparent 1px), linear-gradient(90deg, ${accentA}14 1px, transparent 1px)`,
          backgroundSize: "58px 58px",
          transform: `translate(${gridOffset}px, ${gridOffset}px)`,
        }}
      />

      {particles.map((p, idx) => (
        <div
          key={idx}
          style={{
            position: "absolute",
            left: p.px,
            top: p.py,
            width: p.size,
            height: p.size,
            borderRadius: "50%",
            background: p.color,
            opacity: p.opacity,
            boxShadow: `0 0 ${p.size * 2.4}px ${p.color}`,
          }}
        />
      ))}

      {/* TOP SAFE-ZONE BAR (y=120, right=168 -> 100% bebas UI TikTok!) */}
      <div
        style={{
          position: "absolute",
          top: 118,
          left: 56,
          right: 168,
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 10,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <div
            style={{
              width: 58,
              height: 58,
              borderRadius: "50%",
              padding: 3,
              background: `linear-gradient(135deg, ${accentA}, ${accentB})`,
              transform: `scale(${1 + beatPulse * 0.05})`,
              flexShrink: 0,
            }}
          >
            <Img
              src={staticFile("brand/logo.png")}
              style={{ width: "100%", height: "100%", borderRadius: "50%", objectFit: "cover" }}
            />
          </div>
          <div style={{ fontSize: 28, fontWeight: 900, letterSpacing: "0.02em", whiteSpace: "nowrap" }}>
            <span style={{ color: accentA }}>PADUKA</span>{" "}
            <span style={{ color: "#facc15" }}>SAMBAS</span>
          </div>
        </div>
        <div
          style={{
            padding: "8px 16px",
            borderRadius: 999,
            background: `${accentA}24`,
            border: `2px solid ${accentA}`,
            fontSize: 17,
            fontWeight: 800,
            letterSpacing: "0.03em",
            whiteSpace: "nowrap",
            boxShadow: `0 0 ${14 + beatPulse * 14}px ${accentA}55`,
          }}
        >
          {category.toUpperCase()}
        </div>
      </div>

      {/* ================= SCENE 1: KINETIC HOOK + FLOATING PRODUCT CARD ================= */}
      <Sequence from={0} durationInFrames={s1End + 2}>
        <AbsoluteFill
          style={{
            paddingTop: 215,
            paddingBottom: 560,
            paddingLeft: 56,
            paddingRight: 168,
            justifyContent: "center",
            alignItems: "center",
            opacity: hookExit,
            transform: `scale(${hookExitScale})`,
          }}
        >
          <div
            style={{
              padding: "11px 26px",
              borderRadius: 999,
              background: "rgba(250, 204, 21, 0.16)",
              border: "2px solid rgba(250, 204, 21, 0.85)",
              color: "#fef08a",
              fontSize: 23,
              fontWeight: 900,
              marginBottom: 24,
              letterSpacing: "0.05em",
              transform: `scale(${interpolate(hookSpring, [0, 1], [0.72, 1])})`,
            }}
          >
            🔥 REKOMENDASI VIRAL TIKTOK SHOP
          </div>

          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              justifyContent: "center",
              gap: "8px 15px",
              fontSize: 54,
              fontWeight: 900,
              lineHeight: 1.16,
              textAlign: "center",
              marginBottom: 28,
            }}
          >
            {hookWords.map((word, wi) => {
              const wSp = spring({
                frame: Math.max(0, frame - 2 - wi * 3),
                fps,
                config: { damping: 11, stiffness: 190 },
              });
              const isHot = wi === 0 || wi >= hookWords.length - 2 || word.includes("!");
              return (
                <span
                  key={wi}
                  style={{
                    display: "inline-block",
                    opacity: wSp,
                    transform: `translateY(${interpolate(wSp, [0, 1], [36, 0])}px) scale(${interpolate(wSp, [0, 1], [0.76, 1])})`,
                    color: isHot ? accentA : "#ffffff",
                    textShadow: isHot ? `0 8px 28px ${accentA}66` : "0 8px 28px rgba(0,0,0,0.7)",
                  }}
                >
                  {word}
                </span>
              );
            })}
          </div>

          {/* Floating Hero Product Preview Card right in Hook Scene */}
          <div
            style={{
              position: "relative",
              width: 520,
              background: "rgba(15, 23, 42, 0.9)",
              border: `3px solid ${accentA}`,
              borderRadius: 30,
              padding: 16,
              boxShadow: `0 24px 64px rgba(0,0,0,0.65), 0 0 36px ${accentA}44`,
              transform: `translateY(${interpolate(hookSpring, [0, 1], [90, 0]) + floatY}px) rotate(${prodTilt}deg) scale(${interpolate(hookSpring, [0, 1], [0.85, 1])})`,
            }}
          >
            <Img
              src={productSrc}
              style={{ width: "100%", height: 340, objectFit: "cover", borderRadius: 20 }}
            />
            <div
              style={{
                position: "absolute",
                top: 28,
                left: 28,
                padding: "8px 18px",
                borderRadius: 999,
                background: "#facc15",
                color: "#070d19",
                fontSize: 20,
                fontWeight: 900,
                boxShadow: "0 8px 20px rgba(0,0,0,0.45)",
              }}
            >
              {priceRange || "CEK KERANJANG KUNING"}
            </div>
            <div
              style={{
                marginTop: 12,
                fontSize: 25,
                fontWeight: 800,
                textAlign: "center",
                color: "#f8fafc",
              }}
            >
              {productName}
            </div>
          </div>
        </AbsoluteFill>
      </Sequence>

      {/* ================= SCENE 2: STUDIO PRODUCT SHOWCASE + 3 KEUNGGULAN ================= */}
      <Sequence from={s2Start} durationInFrames={s2End - s2Start + 2}>
        <AbsoluteFill
          style={{
            paddingTop: 192,
            paddingBottom: 545,
            paddingLeft: 56,
            paddingRight: 168,
            justifyContent: "center",
            alignItems: "center",
            opacity: cardExit,
            transform: `translateY(${cardExitY}px)`,
          }}
        >
          <div
            style={{
              position: "relative",
              overflow: "hidden",
              width: "100%",
              background: "rgba(13, 21, 38, 0.90)",
              border: `2.5px solid ${accentA}77`,
              borderRadius: 34,
              padding: "24px 28px",
              boxShadow: `0 26px 70px rgba(0,0,0,0.62), 0 0 ${24 + beatPulse * 20}px ${accentA}33`,
              transform: `translateY(${interpolate(cardIn, [0, 1], [85, 0]) + floatY * 0.6}px) scale(${interpolate(cardIn, [0, 1], [0.92, 1])})`,
            }}
          >
            {/* Shimmer sweep */}
            <div
              style={{
                position: "absolute",
                top: -120,
                bottom: -120,
                left: `${shimmerPos}%`,
                width: 170,
                background: "linear-gradient(90deg, transparent, rgba(255,255,255,0.09), transparent)",
                transform: "skewX(-22deg)",
                pointerEvents: "none",
              }}
            />

            {/* Hero Product Banner + Price & Title Showcase */}
            <div
              style={{
                position: "relative",
                width: "100%",
                height: 330,
                borderRadius: 24,
                overflow: "hidden",
                border: `3px solid ${accentB}`,
                marginBottom: 18,
                boxShadow: `0 16px 38px rgba(0,0,0,0.5), 0 0 26px ${accentB}33`,
              }}
            >
              <Img
                src={productSrc}
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "cover",
                  transform: `scale(${1.02 + beatPulse * 0.025})`,
                }}
              />
              <div
                style={{
                  position: "absolute",
                  inset: 0,
                  background: "linear-gradient(180deg, rgba(7,12,24,0.12) 40%, rgba(7,12,24,0.92) 100%)",
                }}
              />
              <div
                style={{
                  position: "absolute",
                  top: 16,
                  left: 16,
                  display: "flex",
                  gap: 10,
                  alignItems: "center",
                }}
              >
                <div
                  style={{
                    padding: "6px 15px",
                    borderRadius: 999,
                    background: "rgba(7, 13, 25, 0.88)",
                    border: "1.5px solid #facc15",
                    color: "#fde047",
                    fontSize: 17,
                    fontWeight: 800,
                    display: "inline-flex",
                    alignItems: "center",
                    gap: 6,
                  }}
                >
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="#facc15">
                    <path d="M12 2l3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1z" />
                  </svg>
                  <span>{ratingLabel}</span>
                </div>
              </div>
              <div
                style={{
                  position: "absolute",
                  top: 16,
                  right: 16,
                  padding: "7px 16px",
                  borderRadius: 999,
                  background: "#facc15",
                  color: "#070d19",
                  fontSize: 19,
                  fontWeight: 900,
                  boxShadow: "0 8px 20px rgba(0,0,0,0.45)",
                }}
              >
                {priceRange}
              </div>
              <div
                style={{
                  position: "absolute",
                  bottom: 16,
                  left: 20,
                  right: 20,
                  fontSize: 33,
                  fontWeight: 900,
                  lineHeight: 1.18,
                  color: "#ffffff",
                  textShadow: "0 4px 16px rgba(0,0,0,0.85)",
                }}
              >
                {productName}
              </div>
            </div>

            {/* 3 Animated Selling Point Bullets (all visible calmly; active glows brightly!) */}
            {bullets.slice(0, 3).map((b, idx) => {
              const bStart = bStarts[idx] ?? s2Start + 8 + idx * 32;
              const bEnd = idx < bStarts.length - 1 ? bStarts[idx + 1] : s3Start;
              const isSpoken = frame >= bStart && frame < bEnd;
              const unlocked = frame >= bStart;
              const bSpring = spring({
                frame: Math.max(0, frame - bStart),
                fps,
                config: { damping: 11, stiffness: 175 },
              });
              return (
                <div
                  key={idx}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 15,
                    marginBottom: idx < 2 ? 12 : 0,
                    padding: "13px 18px",
                    borderRadius: 18,
                    background: isSpoken ? `${accentA}26` : "rgba(30, 41, 59, 0.48)",
                    border: isSpoken ? `2px solid ${accentA}` : "2px solid rgba(148,163,184,0.16)",
                    boxShadow: isSpoken ? `0 0 22px ${accentA}44` : "none",
                    opacity: unlocked ? (frame >= bEnd ? 0.85 : 1) : 0.42,
                    transform: unlocked
                      ? `translateX(${interpolate(bSpring, [0, 1], [-40, 0])}px) scale(${isSpoken ? 1.02 : 1})`
                      : "translateX(0px) scale(0.98)",
                  }}
                >
                  <div
                    style={{
                      width: 38,
                      height: 38,
                      borderRadius: 11,
                      background: `linear-gradient(135deg, ${accentA}, ${accentB})`,
                      color: "#070d19",
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      flexShrink: 0,
                    }}
                  >
                    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#070d19" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round">
                      <polyline points="20 6 9 17 4 12" />
                    </svg>
                  </div>
                  <div
                    style={{
                      fontSize: 24,
                      fontWeight: isSpoken ? 800 : 600,
                      lineHeight: 1.25,
                      color: isSpoken ? "#ffffff" : "#cbd5e1",
                    }}
                  >
                    {b}
                  </div>
                </div>
              );
            })}
          </div>
        </AbsoluteFill>
      </Sequence>

      {/* ================= SCENE 3: PADUKA & LARA VERDICT + TRUST PILLARS ================= */}
      <Sequence from={s3Start} durationInFrames={s3End - s3Start + 2}>
        <AbsoluteFill
          style={{
            paddingTop: 205,
            paddingBottom: 550,
            paddingLeft: 56,
            paddingRight: 168,
            justifyContent: "center",
            alignItems: "center",
            gap: 20,
            opacity: s3Exit,
          }}
        >
          {/* Mini Dual Host Strip */}
          <div
            style={{
              width: "100%",
              background: "rgba(15, 23, 42, 0.9)",
              border: "2px solid rgba(250,204,21,0.45)",
              borderRadius: 26,
              padding: "18px 24px",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 16,
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
              <Img
                src={staticFile("brand/paduka.jpg")}
                style={{
                  width: 96,
                  height: 96,
                  borderRadius: 22,
                  objectFit: "cover",
                  border: `3px solid ${activeSpeaker === "PADUKA" ? "#facc15" : "#475569"}`,
                }}
              />
              <div>
                <div style={{ fontSize: 22, fontWeight: 900, color: "#facc15" }}>PADUKA</div>
                <div style={{ fontSize: 18, color: "#cbd5e1" }}>Kurator Produk</div>
              </div>
            </div>
            <div style={{ fontSize: 26, fontWeight: 900, color: accentA }}>⚡ TERKURASI</div>
            <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
              <div style={{ textAlign: "right" }}>
                <div style={{ fontSize: 22, fontWeight: 900, color: accentA }}>LARA</div>
                <div style={{ fontSize: 18, color: "#cbd5e1" }}>Host Review</div>
              </div>
              <Img
                src={staticFile("brand/lara.jpg")}
                style={{
                  width: 96,
                  height: 96,
                  borderRadius: 22,
                  objectFit: "cover",
                  border: `3px solid ${activeSpeaker === "LARA" ? accentA : "#475569"}`,
                }}
              />
            </div>
          </div>

          {[
            { icon: "🔎", t: "KENALI FUNGSI & KEGUNAAN", sub: "Review singkat agar sesuai dengan kebutuhan harian Anda" },
            { icon: "🛡️", t: "TANPA KLAIM BERLEBIHAN", sub: "Informasi wajar, aman & sesuai detail produk etalase" },
            { icon: "🛒", t: "CEK KERANJANG KIRI BAWAH", sub: "Lihat harga resmi, stok & varian terbaru langsung di toko" },
          ].map((it, idx) => {
            const pSp = spring({
              frame: Math.max(0, s3Frame - idx * 7),
              fps,
              config: { damping: 12, stiffness: 160 },
            });
            return (
              <div
                key={idx}
                style={{
                  width: "100%",
                  background: "rgba(13, 21, 38, 0.9)",
                  border: `2px solid ${idx === 0 ? "#facc15" : idx === 1 ? "#10b981" : accentA}`,
                  borderRadius: 24,
                  padding: "22px 26px",
                  display: "flex",
                  alignItems: "center",
                  gap: 20,
                  opacity: pSp,
                  transform: `translateX(${interpolate(pSp, [0, 1], [idx % 2 === 0 ? -90 : 90, 0])}px)`,
                }}
              >
                <div style={{ fontSize: 48, transform: `scale(${1 + beatPulse * 0.08})` }}>{it.icon}</div>
                <div>
                  <div style={{ fontSize: 27, fontWeight: 900 }}>{it.t}</div>
                  <div style={{ fontSize: 20, color: "#cbd5e1", marginTop: 4 }}>{it.sub}</div>
                </div>
              </div>
            );
          })}
        </AbsoluteFill>
      </Sequence>

      {/* ================= SCENE 4: KERANJANG KUNING / BIO CTA FINALE ================= */}
      {durationInFrames > s4Start ? (
        <Sequence from={s4Start} durationInFrames={Math.max(1, durationInFrames - s4Start)}>
          <AbsoluteFill
            style={{
              paddingTop: 200,
              paddingBottom: 530,
              paddingLeft: 56,
              paddingRight: 168,
              justifyContent: "center",
              alignItems: "center",
              transform: `scale(${interpolate(ctaIn, [0, 1], [0.85, 1])})`,
            }}
          >
            <div style={{ position: "relative", display: "flex", alignItems: "center", justifyContent: "center" }}>
              <div
                style={{
                  position: "absolute",
                  width: 300,
                  height: 300,
                  borderRadius: 44,
                  border: `3px dashed ${accentA}99`,
                  transform: `rotate(${frame * 1.4}deg) scale(${1 + beatPulse * 0.06})`,
                }}
              />
              <Img
                src={productSrc}
                style={{
                  width: 248,
                  height: 248,
                  borderRadius: 34,
                  objectFit: "cover",
                  border: `4px solid ${accentB}`,
                  boxShadow: `0 20px 55px rgba(0,0,0,0.65), 0 0 36px ${accentA}55`,
                }}
              />
            </div>

            <div style={{ fontSize: 38, fontWeight: 900, marginTop: 32, textAlign: "center", lineHeight: 1.2 }}>
              {productName}
            </div>
            <div style={{ fontSize: 25, color: "#fde047", fontWeight: 800, marginTop: 8 }}>
              {priceRange || "Detail lengkap di Keranjang Kuning"}
            </div>

            <div style={{ fontSize: 27, color: "#cbd5e1", marginTop: 18, display: "flex", alignItems: "center", gap: 10 }}>
              <span>Lihat Varian &amp; Stok Resmi di Sini</span>
              <span style={{ display: "inline-block", transform: `translateY(${arrowBounceY}px)` }}>👇</span>
            </div>

            <div style={{ position: "relative", marginTop: 24 }}>
              <div
                style={{
                  position: "absolute",
                  inset: 0,
                  borderRadius: 999,
                  border: `4px solid ${accentB}`,
                  opacity: rippleOpacity,
                  transform: `scale(${rippleScale})`,
                }}
              />
              <div
                style={{
                  padding: "20px 38px",
                  borderRadius: 999,
                  background: "linear-gradient(135deg, #facc15, #f97316)",
                  border: "3px solid #fef08a",
                  color: "#070d19",
                  fontSize: 26,
                  fontWeight: 900,
                  whiteSpace: "nowrap",
                  boxShadow: "0 16px 46px rgba(249, 115, 22, 0.55)",
                  transform: `scale(${ctaPulse})`,
                }}
              >
                Ketuk Keranjang Kuning (Kiri Bawah)
              </div>
            </div>
          </AbsoluteFill>
        </Sequence>
      ) : null}

      {cutFlash > 0.01 ? (
        <AbsoluteFill
          style={{
            background: `radial-gradient(circle, ${accentA}, transparent 75%)`,
            opacity: cutFlash,
            pointerEvents: "none",
          }}
        />
      ) : null}

      {/* ALWAYS-ON VOICE-SYNCED KARAOKE CAPTION PILL (y safe above caption & Keranjang Kuning!) */}
      {activeCaption ? (
        <div
          style={{
            position: "absolute",
            bottom: 492,
            left: 56,
            right: 168,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 8,
            pointerEvents: "none",
          }}
        >
          <div
            style={{
              padding: "5px 15px",
              borderRadius: 999,
              background: activeSpeaker === "PADUKA" ? "#facc15" : accentA,
              color: "#070d19",
              fontSize: 16,
              fontWeight: 900,
              letterSpacing: "0.06em",
              display: "inline-flex",
              alignItems: "center",
              gap: 6,
            }}
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#070d19" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round">
              <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3z" />
              <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
            </svg>
            <span>{activeSpeaker}</span>
          </div>
          <div
            style={{
              padding: "13px 26px",
              borderRadius: 22,
              background: "rgba(7, 12, 24, 0.9)",
              border: `2.5px solid ${activeSpeaker === "PADUKA" ? "#facc15" : accentA}`,
              boxShadow: `0 10px 30px rgba(0,0,0,0.65), 0 0 18px ${accentA}44`,
              fontSize: 31,
              fontWeight: 900,
              textAlign: "center",
              color: "#ffffff",
              transform: `scale(${interpolate(captionSpring, [0, 1], [0.88, 1])}) translateY(${interpolate(captionSpring, [0, 1], [12, 0])}px)`,
              opacity: captionSpring,
            }}
          >
            {activeCaption.text}
          </div>
        </div>
      ) : null}

      {/* BEAT-SYNCED EQUALIZER + SAFE PROGRESS BAR (bottom 452px) */}
      <div
        style={{
          position: "absolute",
          bottom: 454,
          left: 56,
          right: 168,
          display: "flex",
          justifyContent: "center",
          alignItems: "flex-end",
          gap: 9,
          height: 32,
        }}
      >
        {eqBars.map((h, i) => (
          <div
            key={i}
            style={{
              width: 8,
              height: Math.round(h * 0.65),
              borderRadius: 999,
              background: `linear-gradient(180deg, ${accentA}, ${accentB})`,
              opacity: 0.88,
            }}
          />
        ))}
      </div>

      <div
        style={{
          position: "absolute",
          bottom: 438,
          left: 56,
          right: 168,
          height: 7,
          borderRadius: 999,
          background: "rgba(148, 163, 184, 0.22)",
          overflow: "hidden",
        }}
      >
        <div
          style={{
            width: `${progressPct}%`,
            height: "100%",
            background: `linear-gradient(90deg, ${accentA}, ${accentB})`,
          }}
        />
      </div>
    </AbsoluteFill>
  );
};

export const AffiliateReel: React.FC<AffiliateReelProps> = (props) => {
  return (
    <AbsoluteFill style={{ backgroundColor: "#03050a" }}>
      <Sequence from={INTRO_OFFSET}>
        <MainAffiliateContent {...props} />
      </Sequence>
      <Sequence from={0} durationInFrames={INTRO_DURATION}>
        <PadukaIntro variant={props.introVariant ?? "CREST"} />
      </Sequence>
    </AbsoluteFill>
  );
};
