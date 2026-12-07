"use strict";

const ALLOWED_ORIGINS = new Set([
  "https://tools.ddwfly.com",
  "https://www.ddwfly.com",
  "https://ddwfly.com",
]);

const YT_ANDROID_UA = "com.google.android.youtube/20.10.38 (Linux; U; Android 14)";
const YT_IOS_UA = "com.google.ios.youtube/19.29.1 (iPhone16,2; U; CPU iOS 17_5_1 like Mac OS X;)";
const WEB_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";

// Lightweight per-instance rate limiter (40 req / 60s per IP)
const rateBucket = new Map();
function isRateLimited(ip) {
  const now = Date.now();
  const win = 60000;
  let rec = rateBucket.get(ip);
  if (!rec || now - rec.t > win) {
    rec = { t: now, n: 1 };
    rateBucket.set(ip, rec);
    if (rateBucket.size > 500) {
      for (const [k, v] of rateBucket) {
        if (now - v.t > win) rateBucket.delete(k);
      }
    }
    return false;
  }
  rec.n += 1;
  return rec.n > 40;
}

function setCors(req, res) {
  const origin = (req.headers.origin || "").trim();
  const isLocal = /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/i.test(origin);
  if (ALLOWED_ORIGINS.has(origin) || isLocal) {
    res.setHeader("Access-Control-Allow-Origin", origin);
  } else if (!origin) {
    res.setHeader("Access-Control-Allow-Origin", "https://tools.ddwfly.com");
  }
  res.setHeader("Access-Control-Allow-Methods", "GET, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  res.setHeader("Vary", "Origin");
}

function decodeHtmlEntities(str) {
  if (!str) return "";
  return String(str)
    .replace(/&#(\d+);/g, (_, d) => {
      const code = parseInt(d, 10);
      return Number.isFinite(code) ? String.fromCodePoint(code) : "";
    })
    .replace(/&#x([0-9a-fA-F]+);/g, (_, h) => {
      const code = parseInt(h, 16);
      return Number.isFinite(code) ? String.fromCodePoint(code) : "";
    })
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;|&apos;/g, "'")
    .replace(/&nbsp;/g, " ");
}

function stripXmlTags(s) {
  return decodeHtmlEntities(String(s || "").replace(/<[^>]+>/g, ""))
    .replace(/\r\n/g, "\n")
    .replace(/[ \t]+\n/g, "\n")
    .trim();
}

function parseCaptionXml(xml) {
  const cues = [];
  if (!xml || typeof xml !== "string") return cues;

  // Format 1: timedtext srv3 (<p t="1230" d="2500">...</p>)
  const pRe = /<p\b([^>]*)>([\s\S]*?)<\/p>/gi;
  let m;
  while ((m = pRe.exec(xml)) !== null) {
    const attrs = m[1] || "";
    const tMatch = /\bt="(\d+)"/i.exec(attrs);
    const dMatch = /\bd="(\d+)"/i.exec(attrs);
    const text = stripXmlTags(m[2]);
    if (!text) continue;
    cues.push({
      startMs: tMatch ? parseInt(tMatch[1], 10) : 0,
      durMs: dMatch ? parseInt(dMatch[1], 10) : 2500,
      text,
    });
  }
  if (cues.length > 0) return cues;

  // Format 2: classic timedtext (<text start="1.23" dur="2.5">...</text>)
  const textRe = /<text\b([^>]*)>([\s\S]*?)<\/text>/gi;
  while ((m = textRe.exec(xml)) !== null) {
    const attrs = m[1] || "";
    const sMatch = /\bstart="([\d.]+)"/i.exec(attrs);
    const dMatch = /\bdur="([\d.]+)"/i.exec(attrs);
    const text = stripXmlTags(m[2]);
    if (!text) continue;
    cues.push({
      startMs: sMatch ? Math.round(parseFloat(sMatch[1]) * 1000) : 0,
      durMs: dMatch ? Math.round(parseFloat(dMatch[1]) * 1000) : 2500,
      text,
    });
  }
  return cues;
}

async function fetchWithTimeout(url, options, timeoutMs) {
  const ctrl = new AbortController();
  const id = setTimeout(() => ctrl.abort(), timeoutMs || 12000);
  try {
    return await fetch(url, { ...(options || {}), signal: ctrl.signal });
  } finally {
    clearTimeout(id);
  }
}

async function fetchPlayerData(videoId) {
  const clients = [
    {
      ua: YT_ANDROID_UA,
      client: { clientName: "ANDROID", clientVersion: "20.10.38", hl: "id", gl: "ID" },
    },
    {
      ua: YT_IOS_UA,
      client: { clientName: "IOS", clientVersion: "19.29.1", hl: "id", gl: "ID" },
    },
  ];

  let lastData = null;
  for (const cfg of clients) {
    try {
      const r = await fetchWithTimeout(
        "https://www.youtube.com/youtubei/v1/player?prettyPrint=false",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "User-Agent": cfg.ua,
            "Accept-Language": "id-ID,id;q=0.9,en;q=0.8",
          },
          body: JSON.stringify({
            context: { client: cfg.client },
            videoId,
          }),
        },
        12000
      );
      if (!r.ok) continue;
      const data = await r.json();
      lastData = data;
      const tracks = data?.captions?.playerCaptionsTracklistRenderer?.captionTracks;
      if (Array.isArray(tracks) && tracks.length > 0) {
        return data;
      }
    } catch (_) {
      // Try next client
    }
  }

  // Fallback: fetch watch HTML page for ytInitialPlayerResponse
  try {
    const r = await fetchWithTimeout(
      `https://www.youtube.com/watch?v=${encodeURIComponent(videoId)}&hl=id`,
      {
        headers: {
          "User-Agent": WEB_UA,
          "Accept-Language": "id-ID,id;q=0.9,en;q=0.8",
        },
      },
      12000
    );
    if (r.ok) {
      const html = await r.text();
      const marker = "ytInitialPlayerResponse = ";
      const idx = html.indexOf(marker);
      if (idx !== -1) {
        const sub = html.slice(idx + marker.length);
        const end = sub.indexOf(";\n");
        const semi = end !== -1 ? end : sub.indexOf(";</script>");
        if (semi !== -1) {
          const parsed = JSON.parse(sub.slice(0, semi));
          const tracks = parsed?.captions?.playerCaptionsTracklistRenderer?.captionTracks;
          if (Array.isArray(tracks) && tracks.length > 0) return parsed;
          if (!lastData) lastData = parsed;
        }
      }
    }
  } catch (_) {}

  return lastData;
}

async function translateCuesGtx(cues, targetLang) {
  if (!cues.length || !targetLang) return cues;
  const batchSize = 25;
  const sep = "\n[[[S]]]\n";
  const chunks = [];
  for (let i = 0; i < cues.length; i += batchSize) {
    chunks.push(cues.slice(i, i + batchSize));
  }

  // Translate batches with small concurrency (up to 4 parallel)
  const results = new Array(chunks.length);
  let cursor = 0;
  async function worker() {
    while (cursor < chunks.length) {
      const idx = cursor++;
      const chunk = chunks[idx];
      const joined = chunk.map((c) => c.text.replace(/\n/g, " ")).join(sep);
      const url =
        "https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=" +
        encodeURIComponent(targetLang) +
        "&dt=t&q=" +
        encodeURIComponent(joined);
      try {
        const r = await fetchWithTimeout(url, { headers: { "User-Agent": WEB_UA } }, 12000);
        if (!r.ok) throw new Error("GTX HTTP " + r.status);
        const data = await r.json();
        const full = (Array.isArray(data?.[0]) ? data[0] : [])
          .map((seg) => (seg && seg[0] ? seg[0] : ""))
          .join("");
        const parts = full.split(/\[\[\[\s*S\s*\]\]\]/).map((p) => p.trim());
        results[idx] = chunk.map((orig, i) => ({
          startMs: orig.startMs,
          durMs: orig.durMs,
          text: parts[i] || orig.text,
        }));
      } catch (_) {
        results[idx] = chunk;
      }
    }
  }
  await Promise.all([worker(), worker(), worker(), worker()]);
  return results.flat();
}

module.exports = async function handler(req, res) {
  setCors(req, res);
  if (req.method === "OPTIONS") {
    return res.status(204).end();
  }
  if (req.method !== "GET") {
    return res.status(405).json({ ok: false, error: "Method not allowed" });
  }

  const ip = String(req.headers["x-forwarded-for"] || req.socket?.remoteAddress || "unknown")
    .split(",")[0]
    .trim();
  if (isRateLimited(ip)) {
    return res.status(429).json({ ok: false, error: "Terlalu banyak permintaan. Coba lagi 1 menit." });
  }

  const videoId = String(req.query?.v || "").trim();
  const lang = String(req.query?.lang || "").trim();
  const kind = String(req.query?.kind || "").trim();
  const tlang = String(req.query?.tlang || "").trim();

  if (!/^[a-zA-Z0-9_-]{11}$/.test(videoId)) {
    return res.status(400).json({ ok: false, error: "ID video YouTube tidak valid." });
  }
  if (tlang && !/^[a-zA-Z0-9-]{2,10}$/.test(tlang)) {
    return res.status(400).json({ ok: false, error: "Kode bahasa terjemahan tidak valid." });
  }

  try {
    const data = await fetchPlayerData(videoId);
    const vd = data?.videoDetails || {};
    const tracksRaw = data?.captions?.playerCaptionsTracklistRenderer?.captionTracks || [];

    if (!tracksRaw.length) {
      return res.status(404).json({
        ok: false,
        error: "Video ini tidak memiliki subtitle/CC publik di YouTube.",
      });
    }

    const tracks = tracksRaw.map((t) => {
      const nameObj = t.name || {};
      const nameTxt =
        nameObj.simpleText ||
        (Array.isArray(nameObj.runs) ? nameObj.runs.map((r) => r.text || "").join("") : "") ||
        t.languageCode ||
        "";
      return {
        lang: t.languageCode || "",
        name: nameTxt,
        kind: t.kind || "",
        baseUrl: t.baseUrl || "",
      };
    });

    // Pick requested track, else prefer Indonesian/English manual, else ASR, else first
    let chosen = null;
    if (lang) {
      chosen =
        tracks.find((tr) => tr.lang === lang && (!kind || tr.kind === kind)) ||
        tracks.find((tr) => tr.lang === lang) ||
        null;
    }
    if (!chosen) {
      for (const pref of ["id", "en"]) {
        chosen = tracks.find((tr) => tr.lang.toLowerCase().startsWith(pref) && tr.kind !== "asr");
        if (chosen) break;
      }
    }
    if (!chosen) {
      for (const pref of ["id", "en"]) {
        chosen = tracks.find((tr) => tr.lang.toLowerCase().startsWith(pref));
        if (chosen) break;
      }
    }
    if (!chosen) chosen = tracks[0];

    const capUrl = chosen.baseUrl;
    let xmlRaw = "";
    let usedGtxFallback = false;

    if (tlang && tlang !== chosen.lang) {
      const tUrl = capUrl + (capUrl.includes("?") ? "&" : "?") + "tlang=" + encodeURIComponent(tlang);
      try {
        const trResp = await fetchWithTimeout(tUrl, { headers: { "User-Agent": YT_ANDROID_UA } }, 10000);
        if (trResp.ok) {
          xmlRaw = await trResp.text();
        }
      } catch (_) {}
      if (!xmlRaw || !parseCaptionXml(xmlRaw).length) {
        usedGtxFallback = true;
        const origResp = await fetchWithTimeout(capUrl, { headers: { "User-Agent": YT_ANDROID_UA } }, 10000);
        xmlRaw = origResp.ok ? await origResp.text() : "";
      }
    } else {
      const origResp = await fetchWithTimeout(capUrl, { headers: { "User-Agent": YT_ANDROID_UA } }, 10000);
      xmlRaw = origResp.ok ? await origResp.text() : "";
    }

    let cues = parseCaptionXml(xmlRaw);
    if (!cues.length) {
      return res.status(404).json({
        ok: false,
        error: "Teks subtitle tidak dapat dibaca dari YouTube saat ini.",
      });
    }

    if (usedGtxFallback && tlang) {
      cues = await translateCuesGtx(cues, tlang);
    }

    res.setHeader("Cache-Control", "public, s-maxage=300, stale-while-revalidate=600");
    return res.status(200).json({
      ok: true,
      videoId,
      title: vd.title || "",
      author: vd.author || "",
      activeLang: chosen.lang,
      activeKind: chosen.kind,
      tracks: tracks.map((tr) => ({ lang: tr.lang, name: tr.name, kind: tr.kind })),
      cues,
    });
  } catch (err) {
    return res.status(500).json({
      ok: false,
      error: "Gagal mengambil subtitle: " + (err && err.message ? err.message : "unknown error"),
    });
  }
};
