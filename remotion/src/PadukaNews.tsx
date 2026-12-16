import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

const GOLD = "#facc15";
const PINK = "#f472b6";
const NAVY = "#0a0f1e";
const FPS = 30;

export type Cue = {
  speaker: string;
  text: string;
  start: number;
  end: number;
  words?: {text: string; start: number; end: number}[];
};

export type PadukaNewsProps = {
  headline: string;
  factTitle: string;
  sourceLabel: string;
  impactText: string;
  checklist: string[];
  choiceLeft: string;
  choiceRight: string;
  cues: Cue[];
  audioFile: string;
  imageFile: string;
  imageLabel: string;
  audioDuration: number;
};

const springIn = (frame: number, fps: number, delay = 0) =>
  spring({frame: frame - delay, fps, config: {damping: 13, stiffness: 160, mass: 0.7}});

const HeadlineWord: React.FC<{word: string; delay: number; gold?: boolean}> = ({word, delay, gold}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const s = springIn(frame, fps, delay);
  return (
    <span
      style={{
        display: "inline-block",
        marginRight: 22,
        color: gold ? GOLD : "#fff",
        transform: `translateY(${interpolate(s, [0, 1], [90, 0])}px) scale(${interpolate(s, [0, 1], [0.6, 1])})`,
        opacity: s,
        textShadow: "0 6px 24px rgba(0,0,0,.65)",
      }}
    >
      {word}
    </span>
  );
};

const Card: React.FC<{delay: number; children: React.ReactNode}> = ({delay, children}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const s = springIn(frame, fps, delay);
  return (
    <div
      style={{
        background: "rgba(5,8,16,.78)",
        backdropFilter: "blur(6px)",
        boxShadow: "0 30px 80px rgba(0,0,0,.65)",
        border: "2px solid rgba(250,204,21,.85)",
        borderRadius: 28,
        padding: "34px 40px",
        transform: `translateY(${interpolate(s, [0, 1], [120, 0])}px)`,
        opacity: s,
      }}
    >
      {children}
    </div>
  );
};

export const PadukaNews: React.FC<PadukaNewsProps> = (props) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const CUES = props.cues;
  const cueFrame = (i: number) => Math.round((CUES[Math.min(i, CUES.length - 1)]?.start ?? 0) * FPS);
  const tSec = frame / FPS;
  let cueIdx = CUES.findIndex((c) => tSec >= c.start && tSec < c.end);
  if (cueIdx < 0) cueIdx = tSec < (CUES[0]?.start ?? 0) ? 0 : CUES.length - 1;
  const cue = CUES[cueIdx];
  const words = cue.text.split(" ");
  // Karaoke eksak: pakai timing kata asli bila tersedia (zero-drift dari pipeline),
  // kalau tidak, perkiraan berbobot panjang kata di dalam giliran.
  let activeWord = words.length - 1;
  if (cue.words && cue.words.length > 0) {
    const wi = cue.words.findIndex((w) => tSec >= w.start && tSec <= w.end + 0.04);
    activeWord = wi >= 0 ? wi : tSec < cue.words[0].start ? 0 : cue.words.length - 1;
  } else {
    const cueProgress = Math.min(1, Math.max(0, (tSec - cue.start) / Math.max(cue.end - cue.start, 0.1)));
    const weights = words.map((w) => w.length + 1);
    const totalW = weights.reduce((a, b) => a + b, 0);
    let acc = 0;
    for (let i = 0; i < words.length; i++) {
      acc += weights[i] / totalW;
      if (cueProgress <= acc) { activeWord = i; break; }
    }
  }

  const sceneStarts = [0, cueFrame(1), cueFrame(2), cueFrame(4), cueFrame(6)];
  const punch = Math.max(
    ...sceneStarts.map((s) =>
      interpolate(frame, [s, s + 16], [0.09, 0], {extrapolateLeft: "clamp", extrapolateRight: "clamp"})
    )
  );
  const bgScale = interpolate(frame, [0, durationInFrames], [1.18, 1.42]) + punch;
  const shake = frame > 40 && frame < 62 ? Math.sin(frame * 2.4) * 7 * (1 - (frame - 40) / 22) : 0;
  const bgY = interpolate(frame, [0, durationInFrames], [0, -70]);
  const progress = frame / durationInFrames;
  const scene = cueIdx === 0 ? 0 : cueIdx === 1 ? 1 : cueIdx <= 3 ? 2 : cueIdx <= 5 ? 3 : 4;
  const headlineWords = props.headline.toUpperCase().split(/\s+/).filter(Boolean).slice(0, 9);
  const speakerColor = cue.speaker === "PADUKA" ? GOLD : PINK;

  const host = (img: string, name: string, color: string, active: boolean) => {
    const s = spring({frame: frame - cueFrame(cueIdx), fps, config: {damping: 11, stiffness: 200}});
    const scale = active ? interpolate(s, [0, 1], [0.92, 1.14]) : 0.92;
    const bob = active ? Math.sin(frame / 4.5) * 6 : 0;
    return (
      <div style={{textAlign: "center", transform: `translateY(${bob}px) scale(${scale})`, opacity: active ? 1 : 0.55}}>
        <Img src={staticFile(img)} style={{width: 250, height: 250, objectFit: "cover", borderRadius: "50%", border: `9px solid ${active ? color : "#475569"}`}} />
        <div style={{fontFamily: "Poppins", fontWeight: 700, fontSize: 30, color: active ? color : "#94a3b8", marginTop: 8}}>{name}</div>
      </div>
    );
  };

  return (
    <AbsoluteFill style={{background: NAVY, fontFamily: "Poppins", overflow: "hidden"}}>
      <Audio src={staticFile(props.audioFile)} />
      <style>{`@font-face{font-family:Anton;src:url(${staticFile("Anton-Regular.ttf")})}@font-face{font-family:Poppins;src:url(${staticFile("Poppins-Bold.ttf")});font-weight:700}`}</style>
      <Img
        src={staticFile(props.imageFile)}
        style={{
          position: "absolute", width: "100%", height: "100%", objectFit: "cover",
          transform: `scale(${bgScale}) translate(${shake}px, ${bgY}px)`,
          filter: "saturate(1.15) contrast(1.12) brightness(.92)",
        }}
      />
      <AbsoluteFill style={{background: "linear-gradient(180deg, rgba(6,10,20,.82) 0%, rgba(6,10,20,.05) 34%, rgba(6,10,20,.12) 55%, rgba(6,10,20,.94) 82%)"}} />
      <AbsoluteFill style={{background: "radial-gradient(ellipse at center, transparent 42%, rgba(0,0,0,.72) 100%)"}} />
      <div style={{position: "absolute", top: 0, left: 0, right: 0, height: interpolate(frame, [0, 26], [0, 86], {extrapolateRight: "clamp"}), background: "#000"}} />
      <div style={{position: "absolute", bottom: 0, left: 0, right: 0, height: interpolate(frame, [0, 26], [0, 86], {extrapolateRight: "clamp"}), background: "#000"}} />
      <AbsoluteFill style={{opacity: 0.07, backgroundImage: "repeating-conic-gradient(#fff 0 .0001%, transparent .0002% .0003%)", backgroundSize: "180px 180px", transform: `translate(${(frame * 37) % 60 - 30}px, ${(frame * 53) % 60 - 30}px) scale(1.2)`}} />
      <AbsoluteFill style={{background: "linear-gradient(115deg, transparent 30%, rgba(250,204,21,.14) 48%, transparent 62%)", transform: `translateX(${interpolate(frame, [0, durationInFrames], [-900, 900])}px)`}} />

      <div style={{position: "absolute", top: 0, left: 0, height: 12, width: `${progress * 100}%`, background: speakerColor}} />
      <div style={{position: "absolute", top: 108, left: 48, background: "#dc2626", color: "#fff", borderRadius: 999, padding: "14px 30px", fontSize: 32, fontWeight: 700, letterSpacing: 1}}>
        ● 60 DETIK PADUKA
      </div>
      <div style={{position: "absolute", top: 108, right: 48, border: `3px solid ${GOLD}`, color: GOLD, borderRadius: 999, padding: "12px 28px", fontSize: 32, fontWeight: 700}}>
        PADUKA SAMBAS
      </div>
      <div style={{position: "absolute", top: 192, right: 52, color: "rgba(255,255,255,.75)", fontSize: 24}}>{props.imageLabel}</div>

      {scene === 0 && (
        <div style={{position: "absolute", top: 250, left: 40, right: 40, fontFamily: "Anton", letterSpacing: 2, fontSize: 128, lineHeight: 1.05, textAlign: "center"}}>
          {headlineWords.map((w, i) => (
            <HeadlineWord key={i} word={w} delay={2 + i * 8} gold={i >= headlineWords.length - 2} />
          ))}
        </div>
      )}

      {scene === 1 && (
        <div style={{position: "absolute", top: 260, left: 56, right: 56}}>
          <Card delay={cueFrame(1)}>
            <div style={{color: GOLD, fontSize: 34, fontWeight: 700, letterSpacing: 2}}>📍 FAKTA INTI</div>
            <div style={{color: "#fff", fontSize: 54, fontWeight: 700, lineHeight: 1.28, marginTop: 16}}>{props.factTitle}</div>
            <div style={{color: "#cbd5e1", fontSize: 32, marginTop: 18}}>{props.sourceLabel}</div>
          </Card>
        </div>
      )}

      {scene === 2 && (
        <div style={{position: "absolute", top: 250, left: 56, right: 56}}>
          <Card delay={cueFrame(2)}>
            <div style={{color: GOLD, fontSize: 34, fontWeight: 700, letterSpacing: 2}}>KENAPA INI PENTING BUAT WARGA?</div>
            <div style={{color: "#fff", fontSize: 56, fontWeight: 700, lineHeight: 1.32, marginTop: 20}}>{props.impactText}</div>
          </Card>
        </div>
      )}

      {scene === 3 && (
        <div style={{position: "absolute", top: 250, left: 56, right: 56}}>
          <Card delay={cueFrame(4)}>
            <div style={{color: GOLD, fontSize: 34, fontWeight: 700, letterSpacing: 2}}>✅ MANFAATNYA BUAT WARGA</div>
            {props.checklist.slice(0, 4).map((item, i) => {
              const s = springIn(frame, fps, cueFrame(5) + i * 30);
              return (
                <div key={item} style={{display: "flex", gap: 20, alignItems: "center", marginTop: 30, opacity: s, transform: `translateX(${interpolate(s, [0, 1], [-70, 0])}px)`}}>
                  <div style={{width: 58, height: 58, borderRadius: "50%", background: "#16a34a", color: "#fff", fontSize: 38, display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0}}>✓</div>
                  <div style={{color: "#fff", fontSize: 44, fontWeight: 700, lineHeight: 1.25}}>{item}</div>
                </div>
              );
            })}
            <div style={{color: PINK, fontSize: 32, fontWeight: 700, marginTop: 34}}>📌 Simpan &amp; bagikan ke keluarga</div>
          </Card>
        </div>
      )}

      {scene === 4 && (
        <div style={{position: "absolute", top: 270, left: 56, right: 56, textAlign: "center"}}>
          <div style={{fontFamily: "Anton", fontSize: 92, color: "#fff", textShadow: "0 6px 24px rgba(0,0,0,.65)"}}>MENURUTMU?</div>
          <div style={{display: "flex", gap: 30, marginTop: 44}}>
            {[
              {label: props.choiceLeft, color: "#16a34a", delay: cueFrame(6) + 8, from: -420},
              {label: props.choiceRight, color: "#dc2626", delay: cueFrame(6) + 24, from: 420},
            ].map((c) => {
              const s = springIn(frame, fps, c.delay);
              return (
                <div key={c.label} style={{flex: 1, background: c.color, color: "#fff", fontFamily: "Anton", fontSize: 64, borderRadius: 30, padding: "44px 10px", transform: `translateX(${interpolate(s, [0, 1], [c.from, 0])}px)`, opacity: s, boxShadow: "0 18px 44px rgba(0,0,0,.5)"}}>
                  {c.label}
                </div>
              );
            })}
          </div>
          <div style={{color: "#fff", fontSize: 40, fontWeight: 700, marginTop: 42}}>Tulis pendapatmu di komentar!</div>
        </div>
      )}

      <div style={{position: "absolute", left: 56, right: 130, bottom: 470, background: "rgba(6,10,20,.9)", border: `4px solid ${speakerColor}`, borderRadius: 26, padding: "26px 34px"}}>
        <div style={{fontSize: 26, fontWeight: 700, letterSpacing: 2, color: speakerColor, marginBottom: 8}}>
          {cue.speaker} BICARA
        </div>
        <div style={{fontSize: 46, fontWeight: 700, lineHeight: 1.35, color: "#fff"}}>
          {words.map((w, i) => (
            <span key={i} style={i === activeWord ? {background: speakerColor, color: NAVY, borderRadius: 10, padding: "0 8px"} : undefined}>
              {w}{" "}
            </span>
          ))}
        </div>
      </div>

      <div style={{position: "absolute", left: 70, right: 150, bottom: 118, display: "flex", justifyContent: "space-between", alignItems: "flex-end"}}>
        {host("paduka.jpg", "PADUKA • ANCHOR", GOLD, cue.speaker === "PADUKA")}
        {host("lara.jpg", "LARA • CO-HOST", PINK, cue.speaker === "LARA")}
      </div>
    </AbsoluteFill>
  );
};
