"""Facebook-Seite automatisch (META_ZAHLEN_ROADMAP, Etappe MZ1).

Liest die Statistik der **eigenen** Facebook-Seite ueber die Meta-Schnittstelle (Recht `read_insights`, CISO-Freigabe
2026-12-05) -- nur lesend, regelbasiert, an kein Sprachmodell.

- **Tageswerte** je Metrik (`period=day`) -> `meta_zahlen/log.jsonl` (NAS, append-only, Backup). Meta korrigiert die
  letzten Tage oft nach; geschrieben wird nur, was neu oder geaendert ist (spaeterer Eintrag gilt).
- **Wochenwerte** fuer `reichweite/log.jsonl` (Plattform `facebook`, Quelle `api`) aus Metas **eigenen** Wochenwerten
  (`period=week`), nie aus Tageswerten addiert: Zuschauer (Viewers) sind verschiedene Personen und lassen sich nicht
  summieren (Regel aus MONETARISIERUNG M3). Nur vollstaendige Wochen (Montag bis Sonntag).
- **Datum:** Meta stempelt jeden Wert mit dem **Ende** des Zeitraums (`end_time`, Mitternacht Pazifikzeit). Ein Tageswert
  mit `end_time` 2026-12-04 gehoert zum 03.12.; der Wochenwert der Woche ab Montag M hat `end_time` M + 7 Tage.
- **Metriken sind konfigurierbar** (`SEITE`), weil Meta sie umbenennt; ein Fehler bei einer Metrik stoppt die anderen nicht
  und wird gemeldet (`fehler`), statt still 0 zu liefern.

Schalter `META_ZAHLEN=0` (NAS-.env) schaltet den taeglichen Abruf ab. CLI-Trockenlauf (schreibt nichts):
`python3 -m orchestrator.core.meta_zahlen --dry-run [--tage 120]`.
"""
from __future__ import annotations

import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

GRAPH = "https://graph.facebook.com/v25.0"
# Graph-Metrik -> Schluessel im Tageslog. Reihenfolge = Anzeige.
SEITE = {
    "page_follows": "follower",                         # Stand (Follower der Seite)
    "page_daily_follows_unique": "follows",             # neue Follower
    "page_daily_unfollows_unique": "unfollows",         # entfolgt
    "page_media_view": "aufrufe",                       # Views (Nachfolger von Impressionen)
    "page_total_media_view_unique": "zuschauer",        # Viewers (verschiedene Personen, Nachfolger der Reichweite)
    "page_post_engagements": "interaktionen",
    "page_views_total": "seitenaufrufe",                # Besuche der Seite selbst
    "page_video_views": "videoaufrufe",
}
NAMEN = {"follower": "Follower", "follows": "Neue Follower", "unfollows": "Entfolgt", "aufrufe": "Aufrufe",
         "zuschauer": "Zuschauer", "interaktionen": "Interaktionen", "seitenaufrufe": "Seitenaufrufe",
         "videoaufrufe": "Videoaufrufe"}
MAX_TAGE = 365                                          # Rueckblick hoechstens ein Jahr
_SPANNE = 90                                            # Meta erlaubt je Abruf hoechstens ~93 Tage


def _tag_aus_ende(end_time: str) -> str:
    """'2026-12-04T08:00:00+0000' -> '2026-12-03' (Wert gehoert zum Tag vor dem Ende)."""
    return (date.fromisoformat(str(end_time)[:10]) - timedelta(days=1)).isoformat()


def _montag(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _http(pfad: str, params: dict) -> dict:
    url = f"{GRAPH}/{pfad}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode("utf-8"))
        except Exception:
            return {"error": {"message": f"HTTP {e.code}"}}


def abrufen(page_id: str, token: str, heute: date, *, tage: int = 16, http=None) -> dict:
    """-> {tage: {datum: {schluessel: wert}}, wochen: {montag: {schluessel: wert}}, d28: {datum: {...}}, fehler: {metrik: text}}.
    `wochen` enthaelt nur Wochen, deren Wochenwert schon vorliegt (end_time = Montag + 7)."""
    http = http or _http
    tage = max(1, min(int(tage), MAX_TAGE))
    bis = heute                                         # Ende heute 0 Uhr = letzter ganzer Tag gestern (heute ist unvollstaendig)
    out = {"tage": {}, "wochen": {}, "d28": {}, "fehler": {}}
    for metrik, key in SEITE.items():
        for periode, ziel in (("day", "tage"), ("week", "wochen"), ("days_28", "d28")):
            if key == "follower" and periode == "days_28":
                continue                                # Stand hat keinen 28-Tage-Wert
            ab = heute - timedelta(days=tage + 8)       # +8: Wochenwert braucht das Ende der Woche
            while ab < bis:
                ende = min(ab + timedelta(days=_SPANNE), bis)
                d = http(f"{page_id}/insights", {"metric": metrik, "period": periode, "access_token": token,
                                                 "since": ab.isoformat(), "until": ende.isoformat()})
                if not isinstance(d, dict) or d.get("error"):
                    err = (d or {}).get("error") if isinstance(d, dict) else None
                    out["fehler"][metrik] = (str(err.get("message")) if isinstance(err, dict) else str(err or "keine Antwort"))[:160]
                    break
                for reihe in d.get("data") or []:
                    for v in reihe.get("values") or []:
                        wert = v.get("value")
                        if not isinstance(wert, (int, float)) or isinstance(wert, bool) or not v.get("end_time"):
                            continue
                        tag = _tag_aus_ende(v["end_time"])
                        if ziel == "wochen":
                            ende_tag = date.fromisoformat(str(v["end_time"])[:10])
                            if ende_tag.weekday() != 0:          # nur Wochen Montag..Sonntag
                                continue
                            tag = (ende_tag - timedelta(days=7)).isoformat()
                        out[ziel].setdefault(tag, {})[key] = int(wert) if float(wert).is_integer() else wert
                ab = ende
            if metrik in out["fehler"]:
                break
    grenze, gestern = (heute - timedelta(days=tage)).isoformat(), (heute - timedelta(days=1)).isoformat()
    out["tage"] = {k: v for k, v in sorted(out["tage"].items()) if grenze <= k <= gestern}
    out["wochen"] = {k: v for k, v in sorted(out["wochen"].items()) if k >= _montag(heute - timedelta(days=tage)).isoformat()}
    out["d28"] = {k: v for k, v in sorted(out["d28"].items()) if k >= grenze}
    return out


def wochenwerte(daten: dict) -> dict[str, dict]:
    """Metas Wochenwerte -> Metriken des Reichweiten-Speichers (`core/reichweite.METRIKEN`)."""
    out = {}
    for m, w in daten.get("wochen", {}).items():
        sonntag = (date.fromisoformat(m) + timedelta(days=6)).isoformat()
        x = {}
        if "follower" in w:
            x["follower"] = w["follower"]
        if "follows" in w and "unfollows" in w:
            x["follower_neu"] = w["follows"] - w["unfollows"]
        for quelle, ziel in (("zuschauer", "reichweite"), ("aufrufe", "aufrufe"), ("interaktionen", "interaktionen"),
                             ("seitenaufrufe", "profilbesuche")):
            if quelle in w:
                x[ziel] = w[quelle]
        z28 = (daten.get("d28", {}).get(sonntag) or {}).get("zuschauer")
        if z28 is not None:
            x["reichweite_28t"] = z28
        if x:
            out[m] = {k: int(v) for k, v in x.items()}
    return out


class MetaZahlen:
    """Tageswerte je Plattform (`meta_zahlen/log.jsonl`): Ereignisse `tag` {plattform, datum, werte, quelle}."""

    def __init__(self, pfad: Path | str):
        self.pfad = Path(pfad)
        self._lock = threading.Lock()

    def _ereignisse(self) -> list[dict]:
        try:
            return [json.loads(z) for z in self.pfad.read_text(encoding="utf-8").splitlines() if z.strip()]
        except FileNotFoundError:
            return []

    def tage(self, plattform: str = "facebook") -> dict[str, dict]:
        out: dict[str, dict] = {}
        for e in self._ereignisse():
            if e.get("typ") == "tag" and e.get("plattform") == plattform and e.get("datum"):
                out.setdefault(e["datum"], {}).update(e.get("werte") or {})
        return dict(sorted(out.items()))

    def neu_oder_geaendert(self, tageswerte: dict[str, dict], plattform: str = "facebook") -> dict[str, dict]:
        alt = self.tage(plattform)
        return {d: {k: v for k, v in w.items() if alt.get(d, {}).get(k) != v}
                for d, w in tageswerte.items() if any(alt.get(d, {}).get(k) != v for k, v in w.items())}

    def schreiben(self, aenderungen: dict[str, dict], plattform: str = "facebook", *, von: str = "LUNA") -> int:
        if not aenderungen:
            return 0
        ts = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            self.pfad.parent.mkdir(parents=True, exist_ok=True)
            with self.pfad.open("a", encoding="utf-8") as f:
                for d, w in sorted(aenderungen.items()):
                    f.write(json.dumps({"ts": ts, "typ": "tag", "plattform": plattform, "datum": d, "werte": w,
                                        "quelle": "api", "von": von}, ensure_ascii=False) + "\n")
        return len(aenderungen)


def facebook_lauf(meta: MetaZahlen, rw, page_id: str, token: str, heute: date | None = None, *, tage: int = 16,
                  probe: bool = False, von: str = "LUNA", http=None) -> dict:
    """Abruf -> Tageswerte + vollstaendige Wochen in die Reichweiten. `probe=True` = Trockenlauf (schreibt nichts).
    -> {tage_neu, wochen: [{woche, werte, alt}], fehler, letzter_tag, probe}."""
    heute = heute or date.today()
    daten = abrufen(page_id, token, heute, tage=tage, http=http)
    tage_neu = meta.neu_oder_geaendert(daten["tage"])
    bestand = rw.wochen().get("facebook", {})
    wochen = []
    for m, werte in wochenwerte(daten).items():
        alt = (bestand.get(m) or {}).get("werte") or {}
        quellen = (bestand.get(m) or {}).get("quellen") or {}
        if any(alt.get(k) != v or quellen.get(k) != "api" for k, v in werte.items()):
            wochen.append({"woche": m, "werte": werte, "alt": {k: alt.get(k) for k in werte if k in alt}})
    if not probe:
        meta.schreiben(tage_neu, von=von)
        for w in wochen:
            rw.erfassen("facebook", w["woche"], w["werte"], quelle="api",
                        notiz="automatisch (Meta-Schnittstelle, eigene Seite)", von=von)
    return {"probe": probe, "tage_neu": len(tage_neu), "tage_gesamt": len(daten["tage"]), "wochen": wochen,
            "fehler": daten["fehler"], "letzter_tag": max(daten["tage"]) if daten["tage"] else ""}


def seite_aus_env(env: dict) -> tuple[str, str]:
    """(page_id, page_token) der eigenen Seite aus dem vorhandenen Meta-Zugang (governance/instagram_token)."""
    from ..governance.instagram_token import InstagramTokenManager
    m = InstagramTokenManager.from_env(env)
    if not m.verfuegbar():
        return "", ""
    return m.page_info(ig_user_id=str(env.get("INSTAGRAM_IG_USER_ID") or ""))


def aktiv(env: dict) -> bool:
    return str(env.get("META_ZAHLEN", "1")).strip() != "0"


def _main() -> None:                                    # Trockenlauf auf der NAS (liest .env, schreibt nichts)
    import argparse
    import os
    import sys
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", required=True)
    ap.add_argument("--tage", type=int, default=16)
    a = ap.parse_args()
    root = Path(__file__).resolve().parents[2]
    env = dict(os.environ)
    try:
        for z in (root / "orchestrator" / ".env").read_text(encoding="utf-8").splitlines():
            if "=" in z and not z.lstrip().startswith("#"):
                k, v = z.split("=", 1)
                env.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    except FileNotFoundError:
        pass
    pid, tok = seite_aus_env(env)
    if not tok:
        sys.exit("Kein Seiten-Zugang (Token/Rechte pruefen).")
    from .reichweite import Reichweite
    r = facebook_lauf(MetaZahlen(root / "meta_zahlen" / "log.jsonl"), Reichweite(root / "reichweite" / "log.jsonl"),
                      pid, tok, tage=a.tage, probe=True)
    print(json.dumps(r, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    _main()
