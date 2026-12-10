#!/usr/bin/env python3
"""
Shared Facebook Page Access Token resolver for Paduka Sambas.
Automatically exchanges a Meta Business System User Token (or User Token)
into the exact Page Access Token for `page_id` so Graph API photo, Reels,
Story, Feed, and comment endpoints never fail with (#200) publish_actions.
"""

import json
import ssl
import urllib.parse
import urllib.request

_SSL_CTX = ssl.create_default_context()
_SSL_CTX.check_hostname = False
_SSL_CTX.verify_mode = ssl.CERT_NONE


def resolve_page_access_token(page_id: str, raw_token: str) -> str:
    pid = str(page_id or "").strip().strip("\"'")
    tok = str(raw_token or "").strip().strip("\"'")
    if not pid or not tok:
        return tok

    # 1. Direct Page token lookup (works cleanly for System User Tokens & User Tokens)
    try:
        url = (
            f"https://graph.facebook.com/v19.0/{urllib.parse.quote(pid)}"
            f"?fields=access_token,name&access_token={urllib.parse.quote(tok)}"
        )
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=15, context=_SSL_CTX) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            ptok = (data.get("access_token") or "").strip()
            if ptok and ptok != tok:
                print(f"[+] Auto-resolved Page Access Token untuk '{data.get('name', pid)}' ({pid}).")
                return ptok
    except Exception:
        pass

    # 2. Fallback via /me/accounts
    try:
        url = (
            "https://graph.facebook.com/v19.0/me/accounts"
            f"?fields=id,name,access_token&access_token={urllib.parse.quote(tok)}"
        )
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=15, context=_SSL_CTX) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            for pg in data.get("data") or []:
                if str(pg.get("id")) == pid and pg.get("access_token"):
                    print(f"[+] Auto-resolved Page Access Token (/me/accounts) untuk '{pg.get('name')}' ({pid}).")
                    return pg["access_token"].strip()
    except Exception:
        pass

    return tok
