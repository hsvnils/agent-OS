"""Reel-Pipeline Stufe D: freigegebenes Reel als Facebook-Reel veroeffentlichen. Gemeinsam fuer LUNA-OS (Knopf in
der Reels-App) und den Telegram-Bot (Knopf „✅ Freigeben“, CEO 2026-12-03). Nur nach CEO-Freigabe aufrufen (CEO-Tor).
Status danach `gepostet` (mit `fb_video_id`) oder `fehler`."""
from __future__ import annotations


def posten(store, rid: str, secrets: dict) -> dict:
    r = store.holen(rid)
    if not r or not r.get("video"):
        return {"ok": False, "fehler": "Reel nicht gefunden."}
    if r.get("status") not in ("freigegeben", "fehler"):
        return {"ok": False, "fehler": f"Reel ist nicht freigegeben (Status {r.get('status')})."}
    try:
        from ..governance.facebook_reels import poste_reel
        from ..governance.instagram_token import InstagramTokenManager
        mgr = InstagramTokenManager.from_env(secrets)
        page_id, token = mgr.page_info(ig_user_id=secrets.get("INSTAGRAM_IG_USER_ID", ""))
        res = poste_reel(page_id, token, r["video"], r.get("caption", ""))
    except Exception as exc:
        res = {"ok": False, "fehler": str(exc)[:200]}
    if res.get("ok"):
        store.status_setzen(rid, "gepostet", fb_video_id=res.get("video_id"))
    else:
        store.status_setzen(rid, "fehler", fehler=(res.get("fehler") or "Upload fehlgeschlagen")[:300])
    return res
