# Paduka Sambas — Remotion Reels

Mesin render Reels sinematik (60 Detik Paduka). Dipanggil otomatis oleh
`scripts/remotion_renderer.py` dari pipeline `facebook_reels_publisher.py`.

- Visual latar: ilustrasi AI (Gemini Image) dari isi berita, fallback stock
  Pexels/Pixabay, fallback aset singa. Tanpa foto portal / frame YouTube.
- Suara + karaoke: WAV dan timing kata eksak dari `reels_podcast_engine.py`.
- Aset host/font/audio/ilustrasi disalin ke `public/` saat runtime.
- Bila render gagal, pipeline fallback ke renderer PIL V4.
