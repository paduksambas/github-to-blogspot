const crypto = require("crypto");

const TIKTOK_API_BASE = "https://open.tiktokapis.com";
const DEFAULT_REDIRECT_URI = "https://paduksambas.github.io/github-to-blogspot/tiktok-callback.html";
const DEFAULT_PAGES_BASE = "https://paduksambas.github.io/github-to-blogspot";

function getConfig() {
  return {
    clientKey: (process.env.TIKTOK_CLIENT_KEY || "").trim(),
    clientSecret: (process.env.TIKTOK_CLIENT_SECRET || "").trim(),
    redirectUri: (process.env.TIKTOK_REDIRECT_URI || DEFAULT_REDIRECT_URI).trim(),
  };
}

function setCors(req, res) {
  const origin = req.headers.origin || "*";
  res.setHeader("Access-Control-Allow-Origin", origin);
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type, X-TikTok-Session, X-Requested-With");
  res.setHeader("Vary", "Origin");
}

function deriveKey(secret) {
  return crypto.createHash("sha256").update(String(secret || "fallback")).digest();
}

function encryptSession(obj, secret) {
  const key = deriveKey(secret);
  const iv = crypto.randomBytes(12);
  const cipher = crypto.createCipheriv("aes-256-gcm", key, iv);
  const plain = Buffer.from(JSON.stringify(obj), "utf8");
  const enc = Buffer.concat([cipher.update(plain), cipher.final()]);
  const tag = cipher.getAuthTag();
  return `${iv.toString("base64url")}.${tag.toString("base64url")}.${enc.toString("base64url")}`;
}

function decryptSession(token, secret) {
  if (!token || !secret) return null;
  try {
    const parts = String(token).trim().split(".");
    if (parts.length !== 3) return null;
    const [ivB64, tagB64, encB64] = parts;
    const key = deriveKey(secret);
    const decipher = crypto.createDecipheriv("aes-256-gcm", key, Buffer.from(ivB64, "base64url"));
    decipher.setAuthTag(Buffer.from(tagB64, "base64url"));
    const dec = Buffer.concat([decipher.update(Buffer.from(encB64, "base64url")), decipher.final()]);
    return JSON.parse(dec.toString("utf8"));
  } catch {
    return null;
  }
}

async function readRawBody(req) {
  if (Buffer.isBuffer(req.body)) return req.body;
  if (typeof req.body === "string") return Buffer.from(req.body, "utf8");
  const chunks = [];
  for await (const chunk of req) {
    chunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk));
  }
  return Buffer.concat(chunks);
}

async function readJsonBody(req) {
  if (req.body && typeof req.body === "object" && !Buffer.isBuffer(req.body)) return req.body;
  const raw = await readRawBody(req);
  if (!raw.length) return {};
  return JSON.parse(raw.toString("utf8"));
}

async function ttExchangeCode(cfg, code, redirectUri) {
  const body = new URLSearchParams({
    client_key: cfg.clientKey,
    client_secret: cfg.clientSecret,
    code,
    grant_type: "authorization_code",
    redirect_uri: redirectUri || cfg.redirectUri,
  });
  const resp = await fetch(`${TIKTOK_API_BASE}/v2/oauth/token/`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded", "Cache-Control": "no-cache" },
    body: body.toString(),
  });
  const data = await resp.json();
  if (!resp.ok || !data.access_token) {
    throw new Error(`TikTok OAuth exchange gagal (${resp.status}): ${JSON.stringify(data).slice(0, 220)}`);
  }
  return data;
}

async function ttRefreshToken(cfg, refreshToken) {
  const body = new URLSearchParams({
    client_key: cfg.clientKey,
    client_secret: cfg.clientSecret,
    grant_type: "refresh_token",
    refresh_token: refreshToken,
  });
  const resp = await fetch(`${TIKTOK_API_BASE}/v2/oauth/token/`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded", "Cache-Control": "no-cache" },
    body: body.toString(),
  });
  const data = await resp.json();
  if (!resp.ok || !data.access_token) {
    throw new Error(`TikTok token refresh gagal (${resp.status}): ${JSON.stringify(data).slice(0, 220)}`);
  }
  return data;
}

async function ttGetUserInfo(accessToken) {
  const fields = "open_id,union_id,avatar_url,display_name";
  const resp = await fetch(`${TIKTOK_API_BASE}/v2/user/info/?fields=${encodeURIComponent(fields)}`, {
    method: "GET",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await resp.json();
  return (data && data.data && data.data.user) || {};
}

async function ttQueryCreatorInfo(accessToken) {
  const resp = await fetch(`${TIKTOK_API_BASE}/v2/post/publish/creator_info/query/`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json; charset=UTF-8",
    },
    body: "{}",
  });
  const data = await resp.json();
  return (data && data.data) || {};
}

async function ensureSession(req, cfg) {
  const rawToken = req.headers["x-tiktok-session"] || "";
  const sess = decryptSession(rawToken, cfg.clientSecret);
  if (!sess || !sess.access_token) return null;

  const now = Math.floor(Date.now() / 1000);
  if (sess.expires_at && now < sess.expires_at - 120) {
    return { sess, sessionToken: rawToken };
  }
  if (sess.refresh_token) {
    const ref = await ttRefreshToken(cfg, sess.refresh_token);
    const updated = {
      ...sess,
      access_token: ref.access_token,
      refresh_token: ref.refresh_token || sess.refresh_token,
      expires_at: now + Number(ref.expires_in || 86400),
    };
    return { sess: updated, sessionToken: encryptSession(updated, cfg.clientSecret) };
  }
  return null;
}

async function ttUploadVideo(accessToken, videoBuffer, meta) {
  const totalBytes = videoBuffer.length;
  const mode = meta.mode === "inbox" ? "inbox" : "direct";
  const endpoint =
    mode === "inbox"
      ? `${TIKTOK_API_BASE}/v2/post/publish/inbox/video/init/`
      : `${TIKTOK_API_BASE}/v2/post/publish/video/init/`;

  const initBody =
    mode === "inbox"
      ? {
          source_info: {
            source: "FILE_UPLOAD",
            video_size: totalBytes,
            chunk_size: totalBytes,
            total_chunk_count: 1,
          },
        }
      : {
          post_info: {
            title: String(meta.title || "").slice(0, 2200),
            privacy_level: meta.privacy_level || "SELF_ONLY",
            disable_comment: Boolean(meta.disable_comment),
            disable_duet: Boolean(meta.disable_duet),
            disable_stitch: Boolean(meta.disable_stitch),
            brand_content_toggle: Boolean(meta.brand_content_toggle),
            brand_organic_toggle: Boolean(meta.brand_organic_toggle),
          },
          source_info: {
            source: "FILE_UPLOAD",
            video_size: totalBytes,
            chunk_size: totalBytes,
            total_chunk_count: 1,
          },
        };

  const initResp = await fetch(endpoint, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json; charset=UTF-8",
    },
    body: JSON.stringify(initBody),
  });
  const initData = await initResp.json();
  const d = (initData && initData.data) || {};
  if (!initResp.ok || !d.upload_url || !d.publish_id) {
    throw new Error(`TikTok init upload gagal (${initResp.status}): ${JSON.stringify(initData).slice(0, 240)}`);
  }

  const putResp = await fetch(d.upload_url, {
    method: "PUT",
    headers: {
      "Content-Type": "video/mp4",
      "Content-Length": String(totalBytes),
      "Content-Range": `bytes 0-${totalBytes - 1}/${totalBytes}`,
    },
    body: videoBuffer,
  });
  if (!putResp.ok) {
    throw new Error(`TikTok upload binary gagal (${putResp.status})`);
  }

  let statusData = { status: "PROCESSING_UPLOAD" };
  for (let i = 0; i < 10; i++) {
    await new Promise((r) => setTimeout(r, 3000));
    const stResp = await fetch(`${TIKTOK_API_BASE}/v2/post/publish/status/fetch/`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json; charset=UTF-8",
      },
      body: JSON.stringify({ publish_id: d.publish_id }),
    });
    const stJson = await stResp.json();
    statusData = (stJson && stJson.data) || stJson || {};
    if (["PUBLISH_COMPLETE", "SEND_TO_USER_INBOX", "FAILED"].includes(statusData.status)) {
      break;
    }
  }

  return {
    mode,
    publish_id: d.publish_id,
    status: statusData.status || "PROCESSING_UPLOAD",
    poll: statusData,
  };
}

module.exports = async function handler(req, res) {
  setCors(req, res);
  if (req.method === "OPTIONS") {
    return res.status(204).end();
  }

  const action = String((req.query && req.query.action) || "").toLowerCase();
  const cfg = getConfig();

  try {
    if (action === "health" && req.method === "GET") {
      if (!cfg.clientKey || !cfg.clientSecret) {
        return res.status(200).json({
          ok: true,
          bridge: "cloud",
          configured: false,
          client_key: cfg.clientKey,
          has_secret: Boolean(cfg.clientSecret),
          connected: false,
          error: "TIKTOK_CLIENT_KEY atau TIKTOK_CLIENT_SECRET belum diset di Vercel Environment Variables.",
        });
      }

      const active = await ensureSession(req, cfg);
      if (!active) {
        return res.status(200).json({
          ok: true,
          bridge: "cloud",
          configured: true,
          client_key: cfg.clientKey,
          has_secret: true,
          connected: false,
          user_info: {},
          creator_info: {},
          scope: "",
        });
      }

      const [userInfo, creatorInfo] = await Promise.all([
        ttGetUserInfo(active.sess.access_token).catch(() => ({})),
        ttQueryCreatorInfo(active.sess.access_token).catch(() => ({})),
      ]);
      return res.status(200).json({
        ok: true,
        bridge: "cloud",
        configured: true,
        client_key: cfg.clientKey,
        has_secret: true,
        connected: true,
        session_token: active.sessionToken,
        user_info: userInfo,
        creator_info: creatorInfo,
        scope: active.sess.scope || "",
      });
    }

    if (action === "exchange" && req.method === "POST") {
      if (!cfg.clientKey || !cfg.clientSecret) {
        return res.status(500).json({ ok: false, error: "Server Cloud Bridge belum dikonfigurasi (TIKTOK_CLIENT_KEY/SECRET)." });
      }
      const body = await readJsonBody(req);
      const code = String(body.code || "").trim();
      const redirectUri = String(body.redirect_uri || cfg.redirectUri).trim();
      if (!code) {
        return res.status(400).json({ ok: false, error: "Parameter 'code' kosong." });
      }

      const tok = await ttExchangeCode(cfg, code, redirectUri);
      const [userInfo, creatorInfo] = await Promise.all([
        ttGetUserInfo(tok.access_token).catch(() => ({})),
        ttQueryCreatorInfo(tok.access_token).catch(() => ({})),
      ]);
      const sessObj = {
        access_token: tok.access_token,
        refresh_token: tok.refresh_token || "",
        open_id: tok.open_id || "",
        scope: tok.scope || "",
        expires_at: Math.floor(Date.now() / 1000) + Number(tok.expires_in || 86400),
      };
      const sessionToken = encryptSession(sessObj, cfg.clientSecret);
      return res.status(200).json({
        ok: true,
        bridge: "cloud",
        connected: true,
        session_token: sessionToken,
        user_info: userInfo,
        creator_info: creatorInfo,
        scope: sessObj.scope,
      });
    }

    if (action === "creator-info" && req.method === "POST") {
      const active = await ensureSession(req, cfg);
      if (!active) {
        return res.status(401).json({ ok: false, error: "Belum terhubung ke TikTok. Klik 'Connect with TikTok' terlebih dahulu." });
      }
      const [userInfo, creatorInfo] = await Promise.all([
        ttGetUserInfo(active.sess.access_token),
        ttQueryCreatorInfo(active.sess.access_token),
      ]);
      return res.status(200).json({
        ok: true,
        session_token: active.sessionToken,
        user_info: userInfo,
        creator_info: creatorInfo,
      });
    }

    if (action === "disconnect" && req.method === "POST") {
      return res.status(200).json({ ok: true, connected: false });
    }

    if (action === "publish" && req.method === "POST") {
      const active = await ensureSession(req, cfg);
      if (!active) {
        return res.status(401).json({ ok: false, error: "Belum terhubung ke TikTok. Silakan login ulang." });
      }

      const ctype = String(req.headers["content-type"] || "").toLowerCase();
      let meta = {};
      let videoBuffer = null;

      if (ctype.includes("application/json")) {
        meta = await readJsonBody(req);
        const sampleName = String(meta.sample_file || "").replace(/[^a-zA-Z0-9._-]/g, "");
        if (!sampleName) {
          return res.status(400).json({ ok: false, error: "Nama file video contoh kosong." });
        }
        const vResp = await fetch(`${DEFAULT_PAGES_BASE}/${encodeURIComponent(sampleName)}`);
        if (!vResp.ok) {
          return res.status(400).json({ ok: false, error: `Video contoh tidak dapat diambil (${vResp.status}).` });
        }
        videoBuffer = Buffer.from(await vResp.arrayBuffer());
      } else {
        const q = req.query || {};
        meta = {
          mode: String(q.mode || "direct"),
          title: String(q.title || ""),
          privacy_level: String(q.privacy_level || ""),
          disable_comment: String(q.disable_comment || "true") === "true",
          disable_duet: String(q.disable_duet || "true") === "true",
          disable_stitch: String(q.disable_stitch || "true") === "true",
          brand_content_toggle: String(q.brand_content_toggle || "false") === "true",
          brand_organic_toggle: String(q.brand_organic_toggle || "false") === "true",
        };
        videoBuffer = await readRawBody(req);
      }

      if (!videoBuffer || videoBuffer.length < 1000) {
        return res.status(400).json({ ok: false, error: "Data file video kosong atau terlalu kecil." });
      }

      const result = await ttUploadVideo(active.sess.access_token, videoBuffer, meta);
      return res.status(200).json({ ok: true, session_token: active.sessionToken, ...result });
    }

    return res.status(404).json({ ok: false, error: "Endpoint TikTok Bridge tidak ditemukan." });
  } catch (err) {
    return res.status(500).json({ ok: false, error: err && err.message ? err.message : String(err) });
  }
};

module.exports.config = {
  api: {
    bodyParser: false,
  },
};
