#!/usr/bin/env python3
"""
Procedural Web/Studio Audio Synthesizer for Paduka Sambas TikTok Remotion Studio.
Generates copyright-free WAV assets cleanly inside remotion-tiktok/public/audio/:
  - sfx-intro.wav     (2.2s Royal Cinema chord impact)
  - sfx-pop.wav       (0.22s Crisp UI pop)
  - bgm-affiliate.wav (8.0s Seamless 122 BPM modern upbeat groove loop)
"""
import math
import struct
import wave
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent.parent / "remotion-tiktok" / "public" / "audio"
SR = 44100


def _write_wav(path: Path, samples: list[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        raw = bytearray()
        for s in samples:
            clamped = max(-0.98, min(0.98, s))
            raw.extend(struct.pack("<h", int(clamped * 32767)))
        wf.writeframes(bytes(raw))
    print(f"[+] Generated {path.name} ({len(samples)/SR:.2f}s, {path.stat().st_size // 1024} KB)")


def make_intro() -> None:
    dur = 2.2
    n = int(SR * dur)
    out = []
    # Sub drop + warm cinema fifth chord (D2, A2, D3, F#3, A3)
    freqs = [73.42, 110.0, 146.83, 185.0, 220.0, 440.0]
    for i in range(n):
        t = i / SR
        env_hit = math.exp(-t * 2.2) * (1.0 - math.exp(-t * 140))
        sub = math.sin(2 * math.pi * (95 - 52 * min(1.0, t / 0.35)) * t) * math.exp(-t * 4.5) * 0.45
        chord = sum(math.sin(2 * math.pi * f * t) * (0.22 / (idx + 1)) for idx, f in enumerate(freqs))
        shimmer = math.sin(2 * math.pi * 880 * t) * math.exp(-max(0, t - 0.18) * 3.8) * 0.08
        fade_out = 1.0 if t < 1.7 else max(0.0, (dur - t) / 0.5)
        out.append((sub + chord * env_hit + shimmer) * fade_out * 0.72)
    _write_wav(OUT_DIR / "sfx-intro.wav", out)


def make_pop() -> None:
    dur = 0.22
    n = int(SR * dur)
    out = []
    for i in range(n):
        t = i / SR
        f = 520 + 680 * min(1.0, t / 0.04)
        env = math.exp(-t * 26.0) * (1.0 - math.exp(-t * 400))
        out.append(math.sin(2 * math.pi * f * t) * env * 0.55)
    _write_wav(OUT_DIR / "sfx-pop.wav", out)


def make_bgm() -> None:
    # Seamless 16-beat (4-bar) loop at 122 BPM
    beat_sec = 60.0 / 122.0
    total_beats = 16
    dur = beat_sec * total_beats
    n = int(SR * dur)
    # Pop chord progression: Am - F - C - G
    roots = [110.0, 87.31, 130.81, 98.0]
    triads = [
        [220.0, 261.63, 329.63],
        [174.61, 220.0, 261.63],
        [261.63, 329.63, 392.0],
        [196.0, 246.94, 293.66],
    ]
    out = []
    for i in range(n):
        t = i / SR
        beat_f = t / beat_sec
        bar = int(beat_f // 4) % 4
        b_in_bar = beat_f % 1.0
        sub_t = b_in_bar * beat_sec

        # Soft kick pulse on every beat
        kick = math.sin(2 * math.pi * (105 - 60 * min(1.0, sub_t / 0.09)) * sub_t) * math.exp(-sub_t * 18.0) * 0.34
        # Crisp offbeat pluck synth
        off_t = ((beat_f + 0.5) % 1.0) * beat_sec
        pluck_env = math.exp(-off_t * 14.0)
        chord_sig = sum(math.sin(2 * math.pi * f * t) for f in triads[bar]) * 0.075 * pluck_env
        # Smooth warm bass
        bass = math.sin(2 * math.pi * roots[bar] * t) * (0.24 - 0.1 * b_in_bar)
        # Subtle offbeat hi-hat tick
        hat_phase = ((beat_f * 2.0) % 1.0) * (beat_sec / 2.0)
        hat = math.sin(2 * math.pi * 6400 * t) * math.exp(-hat_phase * 85.0) * 0.035

        # Tiny loop crossfade safety at edges
        edge = min(1.0, i / 400.0, (n - 1 - i) / 400.0)
        out.append((kick + chord_sig + bass + hat) * edge * 0.52)
    _write_wav(OUT_DIR / "bgm-affiliate.wav", out)


if __name__ == "__main__":
    make_intro()
    make_pop()
    make_bgm()
