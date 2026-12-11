import React from "react";
import {
  AbsoluteFill,
  Audio,
  Easing,
  Img,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

export type PadukaIntroVariant = "CREST" | "PADUKA" | "AFFILIATE";

export const INTRO_DURATION = 58; // ~1.93s punchy TikTok-paced luxury bumper
export const INTRO_OFFSET = 44;   // Main content fades in smoothly at frame 44

const SILK_BACK = ["#0e7490", "#be123c", "#b45309", "#1d4ed8", "#0f766e", "#9f1239"];
const SILK_MID = ["#22d3ee", "#fb7185", "#facc15", "#38bdf8", "#34d399", "#fb923c"];
const FILAMENTS = ["#67e8f9", "#fde047", "#fda4af", "#fef08a"];

export const PadukaIntro: React.FC<{ variant?: PadukaIntroVariant }> = ({
  variant = "CREST",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const slam = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 155, mass: 0.85 },
  });

  const burstProgress = interpolate(frame, [12, 50], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });

  const zoomScale =
    interpolate(slam, [0, 1], [0.74, 1.0]) *
    interpolate(frame, [14, 50], [1.0, variant === "CREST" ? 1.52 : 1.38], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.inOut(Easing.cubic),
    });

  const anamorphicScaleX = interpolate(frame, [4, 20, 42], [0.05, 1.15, 0.25], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });
  const anamorphicOpacity = interpolate(frame, [4, 14, 36, 48], [0, 0.78, 0.3, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const flareX = interpolate(frame, [8, 28], [-440, 440], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.quad),
  });
  const flareOpacity = interpolate(frame, [8, 17, 28], [0, 0.65, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const textOpacity = interpolate(frame, [0, 6, 36, 48], [0, 1, 1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const masterOpacity = interpolate(frame, [42, INTRO_DURATION], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.quad),
  });

  const backSilk = Array.from({ length: 8 }, (_, i) => {
    const norm = (i - 3.5) / 3.5;
    const spreadX = norm * 120 + norm * burstProgress * 420;
    const width = 120 + (i % 3) * 42 + burstProgress * 85;
    const height = interpolate(burstProgress, [0, 0.4, 1], [650, 1750, 2250]);
    const op = interpolate(burstProgress, [0, 0.25, 0.75, 1], [0, 0.42, 0.36, 0]);
    return { spreadX, width, height, op, color: SILK_BACK[i % SILK_BACK.length] };
  });

  const midSilk = Array.from({ length: 12 }, (_, i) => {
    const norm = (i - 5.5) / 5.5;
    const distFromCenter = Math.abs(norm);
    const localP = interpolate(frame, [12 + distFromCenter * 7, 48], [0, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.out(Easing.cubic),
    });
    const spreadX = norm * 110 + norm * localP * 440;
    const width = (24 + (i % 4) * 12) * (1 + localP * 1.1);
    const height = interpolate(localP, [0, 0.35, 1], [240, 1550, 2200]);
    const op = interpolate(localP, [0, 0.22, 0.72, 1], [0, 0.52, 0.42, 0]);
    return { spreadX, width, height, op, color: SILK_MID[i % SILK_MID.length] };
  });

  const filaments = Array.from({ length: 10 }, (_, i) => {
    const norm = (i - 4.5) / 4.5;
    const dist = Math.abs(norm);
    const localP = interpolate(frame, [14 + dist * 6, 49], [0, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.out(Easing.quad),
    });
    const spreadX = norm * 105 + norm * localP * 500;
    const width = 2.5 + (i % 2) * 2;
    const height = interpolate(localP, [0, 0.3, 1], [140, 1300, 2100]);
    const op = interpolate(localP, [0, 0.25, 0.75, 1], [0, 0.72, 0.48, 0]);
    return { spreadX, width, height, op, color: FILAMENTS[i % FILAMENTS.length] };
  });

  const bloomOpacity = interpolate(frame, [0, 12, 32, 52], [0, 0.48, 0.72, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AbsoluteFill
      style={{
        background: "radial-gradient(circle at 50% 48%, #0c172b 0%, #040812 65%, #010205 100%)",
        justifyContent: "center",
        alignItems: "center",
        opacity: masterOpacity,
        overflow: "hidden",
      }}
    >
      <Audio src={staticFile("audio/sfx-intro.wav")} volume={0.9} />

      <div
        style={{
          position: "absolute",
          width: 960,
          height: 960,
          borderRadius: "50%",
          background:
            "radial-gradient(circle, rgba(34,211,238,0.34) 0%, rgba(250,204,21,0.22) 44%, rgba(3,6,15,0) 74%)",
          opacity: bloomOpacity,
          transform: `scale(${0.8 + burstProgress * 0.85})`,
          filter: "blur(60px)",
        }}
      />

      {backSilk.map((r, idx) => (
        <div
          key={`bk-${idx}`}
          style={{
            position: "absolute",
            left: `calc(50% + ${r.spreadX}px)`,
            top: "50%",
            width: r.width,
            height: r.height,
            transform: "translate(-50%, -50%)",
            background: `linear-gradient(180deg, transparent 0%, ${r.color} 32%, ${r.color} 68%, transparent 100%)`,
            opacity: r.op,
            filter: "blur(28px)",
          }}
        />
      ))}

      {midSilk.map((r, idx) => (
        <div
          key={`md-${idx}`}
          style={{
            position: "absolute",
            left: `calc(50% + ${r.spreadX}px)`,
            top: "50%",
            width: r.width,
            height: r.height,
            transform: "translate(-50%, -50%)",
            background: `linear-gradient(180deg, transparent 0%, ${r.color}44 20%, ${r.color}dd 50%, ${r.color}44 80%, transparent 100%)`,
            opacity: r.op,
            filter: "blur(8px)",
          }}
        />
      ))}

      {filaments.map((r, idx) => (
        <div
          key={`fl-${idx}`}
          style={{
            position: "absolute",
            left: `calc(50% + ${r.spreadX}px)`,
            top: "50%",
            width: r.width,
            height: r.height,
            transform: "translate(-50%, -50%)",
            background: `linear-gradient(180deg, transparent 0%, ${r.color} 35%, #ffffff 50%, ${r.color} 65%, transparent 100%)`,
            opacity: r.op,
            filter: "blur(1px)",
          }}
        />
      ))}

      <div
        style={{
          position: "absolute",
          width: 900,
          height: 5,
          borderRadius: 999,
          background:
            "linear-gradient(90deg, transparent 0%, #22d3ee 25%, #facc15 50%, #f43f5e 75%, transparent 100%)",
          opacity: anamorphicOpacity,
          transform: `scaleX(${anamorphicScaleX})`,
          filter: "blur(2px)",
          boxShadow: "0 0 28px rgba(34, 211, 238, 0.72)",
        }}
      />

      <div
        style={{
          position: "relative",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          transform: `scale(${zoomScale})`,
          opacity: textOpacity,
        }}
      >
        {variant === "CREST" ? (
          <>
            <div
              style={{
                width: 240,
                height: 240,
                borderRadius: "50%",
                padding: 8,
                background: "linear-gradient(135deg, #22d3ee, #facc15, #f43f5e)",
                boxShadow: "0 20px 60px rgba(34,211,238,0.45)",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <Img
                src={staticFile("brand/logo.png")}
                style={{ width: "100%", height: "100%", borderRadius: "50%", objectFit: "cover" }}
              />
            </div>
            <div
              style={{
                marginTop: 28,
                fontSize: 54,
                fontWeight: 900,
                letterSpacing: "0.1em",
                color: "#ffffff",
                textShadow: "0 8px 30px rgba(34,211,238,0.5)",
              }}
            >
              <span style={{ color: "#22d3ee" }}>PADUKA</span>{" "}
              <span style={{ color: "#facc15" }}>SAMBAS</span>
            </div>
          </>
        ) : (
          <div
            style={{
              fontSize: variant === "PADUKA" ? 112 : 96,
              fontWeight: 900,
              fontFamily: "'Segoe UI', Impact, 'Arial Black', sans-serif",
              letterSpacing: "0.08em",
              textAlign: "center",
              textShadow: "0 12px 44px rgba(34,211,238,0.42), 0 4px 0 rgba(3,6,15,0.95)",
            }}
          >
            <span style={{ color: "#22d3ee" }}>
              {variant === "PADUKA" ? "PADUKA " : "PILIHAN "}
            </span>
            <span style={{ color: "#facc15" }}>
              {variant === "PADUKA" ? "SAMBAS" : "WINNING"}
            </span>
          </div>
        )}

        <div
          style={{
            position: "absolute",
            top: -80,
            bottom: -80,
            left: `calc(50% + ${flareX}px)`,
            width: 120,
            background: "linear-gradient(90deg, transparent, rgba(255,255,255,0.48), transparent)",
            transform: "skewX(-24deg)",
            opacity: flareOpacity,
            pointerEvents: "none",
          }}
        />
      </div>

      <AbsoluteFill
        style={{
          background: "radial-gradient(circle at 50% 50%, transparent 45%, rgba(1,2,6,0.78) 100%)",
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};
