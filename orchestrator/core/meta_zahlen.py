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
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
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
MAX_TAGE = 730                                          # Rueckblick hoechstens zwei Jahre (Meta liefert ca. 2 Jahre, Test 2026-12-06)
IG_MAX_TAGE = 730                                       # Instagram: Meta „Metrics data is available for the last 2 years“
ALT_TAGE = 30                                           # Rueckblick: aelter als das -> 0 heisst „nicht geliefert“ (Meta gibt fuer zu alte Tage 0)
_SPANNE = 90                                            # Meta erlaubt je Abruf hoechstens ~93 Tage


def _tag_aus_ende(end_time: str) -> str:
    """'2026-12-04T08:00:00+0000' -> '2026-12-03' (Wert gehoert zum Tag vor dem Ende)."""
    return (date.fromisoformat(str(end_time)[:10]) - timedelta(days=1)).isoformat()


def _montag(d: date) -> date:
    return d - timedelta(days=d.weekday())


AUSLASTUNG = {"prozent": 0}                             # MZ11: Metas Auslastungsanzeige (hoechster Wert der letzten Antwort)
AUSLASTUNG_GRENZE = 50                                  # darueber holt LUNA in diesem Lauf keine weiteren Beitraege


def _auslastung_merken(kopf) -> None:
    for name in ("X-Business-Use-Case-Usage", "X-App-Usage", "X-Page-Usage"):
        roh = kopf.get(name) if kopf else None
        if not roh:
            continue
        try:
            d = json.loads(roh)
        except ValueError:
            continue
        eintraege = [x for v in d.values() for x in (v if isinstance(v, list) else [v])] if "call_count" not in d else [d]
        werte = [float(x.get(k) or 0) for x in eintraege if isinstance(x, dict)
                 for k in ("call_count", "total_cputime", "total_time")]
        if werte:
            AUSLASTUNG["prozent"] = max(werte)


def _zu_voll() -> bool:
    return AUSLASTUNG["prozent"] >= AUSLASTUNG_GRENZE


def _http_einmal(url: str) -> dict:
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            _auslastung_merken(r.headers)
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode("utf-8"))
        except Exception:
            return {"error": {"message": f"HTTP {e.code}"}}


def _voruebergehend(d) -> bool:
    """Meta meldet einen Aussetzer („unexpected error, retry later“, `is_transient`, Code 1/2) -- kein echter Fehler."""
    e = d.get("error") if isinstance(d, dict) else None
    return bool(e) and (e.get("is_transient") is True or e.get("code") in (1, 2))


WIEDERHOLUNGEN = 2                                      # Rueckblick-Test 2026-12-06: Aussetzer wechseln, zweiter Versuch klappt


def _http(pfad: str, params: dict) -> dict:
    url = f"{GRAPH}/{pfad}?{urllib.parse.urlencode(params)}"
    d = _http_einmal(url)
    for n in range(WIEDERHOLUNGEN):
        if not _voruebergehend(d):
            break
        time.sleep(1.5 * (n + 1))
        d = _http_einmal(url)
    return d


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
    ab = heute - timedelta(days=tage + 1)               # MZ9: Aufrufe von Followern / Nicht-Followern je Tag
    while ab < bis:
        ende = min(ab + timedelta(days=_SPANNE), bis)
        d = http(f"{page_id}/insights", {"metric": "page_media_view", "period": "day", "breakdown": "is_from_followers",
                                         "access_token": token, "since": ab.isoformat(), "until": ende.isoformat()})
        msg, _ = _fehler(d) if isinstance(d, dict) else ("keine Antwort", 0)
        if msg:
            out["fehler"]["page_media_view_follower"] = msg
            break
        for reihe in d.get("data") or []:
            for v in reihe.get("values") or []:
                f, wert = str(v.get("is_from_followers", "")), v.get("value")
                if f in ("0", "1") and isinstance(wert, (int, float)) and v.get("end_time"):
                    out["tage"].setdefault(_tag_aus_ende(v["end_time"]), {})[
                        "aufrufe_follower" if f == "1" else "aufrufe_nichtfollower"] = int(wert)
        ab = ende
    for metrik, key in SEITE_TAG.items():               # POSTINGS P4: weitere Tageswerte (nur period=day)
        ab = heute - timedelta(days=tage + 1)
        while ab < bis:
            ende = min(ab + timedelta(days=_SPANNE), bis)
            d = http(f"{page_id}/insights", {"metric": metrik, "period": "day", "access_token": token,
                                             "since": ab.isoformat(), "until": ende.isoformat()})
            msg, _ = _fehler(d) if isinstance(d, dict) else ("keine Antwort", 0)
            if msg:
                out["fehler"][metrik] = msg
                break
            for reihe in d.get("data") or []:
                for v in reihe.get("values") or []:
                    if not v.get("end_time"):
                        continue
                    tag_w = out["tage"].setdefault(_tag_aus_ende(v["end_time"]), {})
                    wert = v.get("value")
                    if isinstance(wert, dict):
                        tag_w.update({f"{key}_{_teil(k)}": _zahl(x) for k, x in wert.items() if isinstance(x, (int, float))})
                    elif isinstance(wert, (int, float)) and not isinstance(wert, bool):
                        tag_w[key] = _zahl(wert)
            ab = ende
    ab = heute - timedelta(days=tage + 1)               # P4: Aufrufe aus Werbung / organisch je Tag
    while ab < bis:
        ende = min(ab + timedelta(days=_SPANNE), bis)
        d = http(f"{page_id}/insights", {"metric": "page_media_view", "period": "day", "breakdown": "is_from_ads",
                                         "access_token": token, "since": ab.isoformat(), "until": ende.isoformat()})
        msg, _ = _fehler(d) if isinstance(d, dict) else ("keine Antwort", 0)
        if msg:
            out["fehler"]["page_media_view_werbung"] = msg
            break
        for reihe in d.get("data") or []:
            for v in reihe.get("values") or []:
                f, wert = str(v.get("is_from_ads", "")), v.get("value")
                if f in ("0", "1") and isinstance(wert, (int, float)) and v.get("end_time"):
                    out["tage"].setdefault(_tag_aus_ende(v["end_time"]), {})[
                        "aufrufe_werbung" if f == "1" else "aufrufe_organisch"] = int(wert)
        ab = ende
    out["stand"] = {}                                   # P4: Follower nach Land/Stadt -- juengster Tag
    for metrik, teil in SEITE_STAND.items():
        d = http(f"{page_id}/insights", {"metric": metrik, "period": "day", "access_token": token,
                                         "since": (bis - timedelta(days=2)).isoformat(), "until": bis.isoformat()})
        msg, _ = _fehler(d) if isinstance(d, dict) else ("keine Antwort", 0)
        if msg:
            out["fehler"][metrik] = msg
            continue
        werte = [v.get("value") for reihe in d.get("data") or [] for v in reihe.get("values") or [] if isinstance(v.get("value"), dict)]
        if werte:
            out["stand"][teil] = {str(k): _zahl(x) for k, x in werte[-1].items() if isinstance(x, (int, float))}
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
        x = {k: v for k, v in x.items() if k == "follower_neu" or v >= 0}    # negative Meta-Werte weglassen (Rueckblick)
        if x:
            out[m] = {k: int(v) for k, v in x.items()}
    return out


_SPERREN: dict[str, threading.Lock] = {}               # eine Sperre je Speicherordner (Stunden- und Nachtlauf teilen sie)
_SPERREN_LOCK = threading.Lock()
STAND_TYPEN = ("beitrag", "story")                      # MZ11: Staende je Inhalt in Monatsdateien


def _sperre(pfad: Path) -> threading.Lock:
    with _SPERREN_LOCK:
        return _SPERREN.setdefault(str(Path(pfad).resolve()), threading.Lock())


class MetaZahlen:
    """Meta-Zahlen auf der NAS (append-only, nie ueberschrieben):
    - `meta_zahlen/log.jsonl`: Tageswerte (`tag`), Profil-Stand, Zielgruppe, Einnahmen, Engagement je Tag;
    - `meta_zahlen/beitraege/JJJJ-MM.jsonl` (MZ11): jeder Stand eines Beitrags/Reels/Videos/einer Story -- die Historie je
      Inhalt (aeltere Staende aus der Zeit vor MZ11 stehen noch in `log.jsonl` und werden mitgelesen);
    - `meta_zahlen/beitraege_letzte.json`: neuester Stand je Inhalt (Index fuer schnelle Anzeigen; fehlt er, wird er aus
      den Monatsdateien neu aufgebaut)."""

    def __init__(self, pfad: Path | str):
        self.pfad = Path(pfad)
        self.ordner = self.pfad.parent / "beitraege"
        self.index = self.pfad.parent / "beitraege_letzte.json"
        self.texte_pfad = self.pfad.parent / "texte.jsonl"          # POSTINGS P1: Text je Inhalt (append-only)
        self.bilder = self.pfad.parent / "bilder"                   # POSTINGS P2: Vorschaubild je Inhalt
        self._lock = _sperre(self.pfad.parent)

    def texte(self) -> dict[str, dict]:
        """Neuester Text je Inhalt -> {"plattform|id": {"text", "ts", "angereichert"?}}."""
        out: dict[str, dict] = {}
        for e in self._lesen(self.texte_pfad):
            alt = out.get(f"{e.get('plattform')}|{e.get('id')}") or {}
            out[f"{e.get('plattform')}|{e.get('id')}"] = {**alt, **{k: v for k, v in e.items() if k not in ("plattform", "id")}}
        return out

    def texte_eintragen(self, eintraege: list[dict]) -> int:
        """[{plattform, id, text?, angereichert?}] append-only; nur Neues/Geaendertes."""
        alt, ts = self.texte(), datetime.now().isoformat(timespec="seconds")
        neu = [e for e in eintraege
               if any((alt.get(f"{e['plattform']}|{e['id']}") or {}).get(k) != v for k, v in e.items() if k not in ("plattform", "id"))]
        if neu:
            with self._lock:
                with self.texte_pfad.open("a", encoding="utf-8") as f:
                    for e in neu:
                        f.write(json.dumps({"ts": ts, **e}, ensure_ascii=False) + "\n")
        return len(neu)

    def bild_pfad(self, plattform: str, mid: str) -> Path:
        return self.bilder / plattform / f"{re.sub(r'[^A-Za-z0-9_-]', '_', str(mid))}.jpg"

    @staticmethod
    def _lesen(pfad: Path) -> list[dict]:
        try:
            return [json.loads(z) for z in pfad.read_text(encoding="utf-8").split("\n") if z.strip()]   # BF-130: nur \n trennt -- splitlines() zerschnitt Texte mit U+2028
        except FileNotFoundError:
            return []

    def _log(self) -> list[dict]:
        return self._lesen(self.pfad)

    def staende(self, plattform: str | None = None, mid: str | None = None) -> list[dict]:
        """Alle Staende von Beitraegen/Stories in zeitlicher Reihenfolge (Altbestand aus log.jsonl + Monatsdateien)."""
        alle = [e for e in self._log() if e.get("typ") in STAND_TYPEN]
        for f in sorted(self.ordner.glob("*.jsonl")) if self.ordner.is_dir() else []:
            alle += self._lesen(f)
        return [e for e in alle if (plattform is None or e.get("plattform") == plattform)
                and (mid is None or str(e.get("id")) == str(mid))]

    def _ereignisse(self) -> list[dict]:
        """Alles (Log + alle Staende) -- nur fuer seltene Gesamtsichten und Tests; Anzeigen nutzen die schnellen Wege."""
        return self._log() + [e for f in (sorted(self.ordner.glob("*.jsonl")) if self.ordner.is_dir() else [])
                              for e in self._lesen(f)]

    def letzte_ereignisse(self) -> dict[str, dict]:
        """Neuester Stand je Inhalt -> {"plattform|typ|id": Ereignis} aus dem Index (bei Bedarf neu aufgebaut)."""
        try:
            return json.loads(self.index.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        out = {f"{e.get('plattform')}|{e.get('typ')}|{e.get('id')}": e for e in self.staende()}
        if out:
            self._index_schreiben(out)
        return out

    def _index_schreiben(self, idx: dict) -> None:
        try:
            self.index.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.index.with_suffix(".tmp")
            tmp.write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.index)
        except OSError:
            pass

    def tage(self, plattform: str = "facebook", typ: str = "tag") -> dict[str, dict]:
        out: dict[str, dict] = {}
        for e in self._log():
            if e.get("typ") == typ and e.get("plattform") == plattform and e.get("datum"):
                out.setdefault(e["datum"], {}).update(e.get("werte") or {})
        return dict(sorted(out.items()))

    def neu_oder_geaendert(self, tageswerte: dict[str, dict], plattform: str = "facebook", typ: str = "tag") -> dict[str, dict]:
        alt = self.tage(plattform, typ)
        return {d: {k: v for k, v in w.items() if alt.get(d, {}).get(k) != v}
                for d, w in tageswerte.items() if any(alt.get(d, {}).get(k) != v for k, v in w.items())}

    def letzte(self, typ: str, plattform: str = "instagram") -> dict[str, dict]:
        """Letzter Stand je Schluessel (`id` bei Beitrag/Story, sonst '') eines Ereignistyps -> {schluessel: werte}."""
        if typ in STAND_TYPEN:
            return {str(e.get("id")): e.get("werte") or {} for e in self.letzte_ereignisse().values()
                    if e.get("typ") == typ and e.get("plattform") == plattform}
        out: dict[str, dict] = {}
        for e in self._log():
            if e.get("typ") == typ and e.get("plattform") == plattform:
                out[str(e.get("id") or "")] = e.get("werte") or {}
        return out

    def ohne_link(self, typ: str, plattform: str) -> set[str]:
        """IDs, deren letzter Stand noch keinen Link hat (MZ6: Link wird beim naechsten Lauf nachgetragen)."""
        return {str(e.get("id")) for e in self.letzte_ereignisse().values()
                if e.get("typ") == typ and e.get("plattform") == plattform and not e.get("link")}

    def eintragen(self, ereignisse: list[dict], *, von: str = "LUNA") -> int:
        """Weitere Ereignisse append-only: Staende von Beitraegen/Stories in die Monatsdatei (und den Index), alles
        andere (stand, demografie, ...) in log.jsonl."""
        if not ereignisse:
            return 0
        ts = datetime.now().isoformat(timespec="seconds")
        utc = datetime.now(timezone.utc).isoformat(timespec="seconds")
        zeilen = [{"ts": ts, **e, "quelle": "api", "von": von, **({"ts_utc": utc} if e.get("typ") in STAND_TYPEN else {})}
                  for e in ereignisse]
        staende = [z for z in zeilen if z.get("typ") in STAND_TYPEN]
        rest = [z for z in zeilen if z.get("typ") not in STAND_TYPEN]
        with self._lock:
            self.pfad.parent.mkdir(parents=True, exist_ok=True)
            if rest:
                with self.pfad.open("a", encoding="utf-8") as f:
                    for z in rest:
                        f.write(json.dumps(z, ensure_ascii=False) + "\n")
            if staende:
                idx = self.letzte_ereignisse()
                self.ordner.mkdir(parents=True, exist_ok=True)
                with (self.ordner / f"{ts[:7]}.jsonl").open("a", encoding="utf-8") as f:
                    for z in staende:
                        f.write(json.dumps(z, ensure_ascii=False) + "\n")
                        idx[f"{z.get('plattform')}|{z.get('typ')}|{z.get('id')}"] = z
                self._index_schreiben(idx)
        return len(ereignisse)

    def schreiben(self, aenderungen: dict[str, dict], plattform: str = "facebook", *, von: str = "LUNA",
                  typ: str = "tag") -> int:
        if not aenderungen:
            return 0
        ts = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            self.pfad.parent.mkdir(parents=True, exist_ok=True)
            with self.pfad.open("a", encoding="utf-8") as f:
                for d, w in sorted(aenderungen.items()):
                    f.write(json.dumps({"ts": ts, "typ": typ, "plattform": plattform, "datum": d, "werte": w,
                                        "quelle": "api", "von": von}, ensure_ascii=False) + "\n")
        return len(aenderungen)


FB_POST = ("post_media_view", "post_total_media_view_unique", "post_clicks", "post_reactions_by_type_total",
           "post_activity_by_action_type",                          # MZ2: je Beitrag (Lebenszeit)
           "post_clicks_by_type", "post_activity_by_action_type_unique")   # POSTINGS P1: Klicks nach Art, Personen
FB_REEL_FELDER = "id,created_time,post_id,description,picture,length"           # POSTINGS P1: Text, Bild, Laenge
FB_POST_FELDER = "id,created_time,status_type,permalink_url,message,full_picture"  # ueber die Liste ohne Zusatzrecht
FB_VIDEO = ("post_video_views", "post_video_avg_time_watched", "post_video_view_time",
            "post_video_complete_views_organic",                    # POSTINGS P1: Videos und Reels (Beitrag)
            # POSTINGS P4 (alle live geprueften Videowerte je Beitrag, ohne Werbeunterbrechungen = nur mit Monetarisierungsrecht)
            "post_video_views_organic", "post_video_views_paid", "post_video_views_autoplayed",
            "post_video_views_clicked_to_play", "post_video_views_15s", "post_video_views_60s_excludes_shorter",
            "post_video_views_sound_on", "post_video_length", "post_video_view_time_organic",
            "post_video_view_time_by_age_bucket_and_gender", "post_video_view_time_by_region_id",
            "post_video_view_time_by_country_id", "post_video_views_by_distribution_type",
            "post_video_view_time_by_distribution_type", "post_video_social_actions_count_unique",
            "post_video_complete_views_organic_unique", "post_video_complete_views_30s_autoplayed",
            "post_video_complete_views_30s_clicked_to_play", "post_video_complete_views_30s_organic",
            "post_video_complete_views_30s_unique", "post_video_retention_graph_clicked_to_play",
            "post_video_retention_graph_autoplayed")


def _teil(k) -> str:
    """Aufteilungs-Schluessel -> Feldname: klein, Leerzeichen/Klammern/Bindestriche zu Unterstrich (z. B. „Germany (DE)“)."""
    return re.sub(r"[^a-z0-9.]+", "_", str(k).lower()).strip("_")


def _flach(name: str, wert) -> dict:
    """Meta-Wert -> flache Felder: Zahl bleibt, dict wird zu name_schluessel, Retention-Kurve zu einer Liste."""
    if isinstance(wert, dict):
        if name.startswith("post_video_retention_graph"):
            ziel = {"post_video_retention_graph": "retention", "post_video_retention_graph_autoplayed": "retention_auto",
                    "post_video_retention_graph_clicked_to_play": "retention_klick"}.get(name, name)
            return {ziel: [round(float(wert[k]), 4) for k in sorted(wert, key=lambda x: int(x))]} if wert else {}
        return {f"{name}_{_teil(k)}": _zahl(v) for k, v in wert.items() if isinstance(v, (int, float))}
    return {name: _zahl(wert)} if isinstance(wert, (int, float)) and not isinstance(wert, bool) else {}


def _liste(http, pfad: str, felder: str, token: str, bis_tag: str, fehler: dict, schluessel: str,
           seiten_max: int = 6) -> list[dict]:
    """Seitenweise Liste (Beitraege/Reels) bis `bis_tag` zurueck, hoechstens `seiten_max` Seiten."""
    params, out, seiten = {"fields": felder, "limit": 50, "access_token": token}, [], 0
    while seiten < seiten_max:
        d = http(pfad, params)
        msg, _ = _fehler(d)
        if msg:
            fehler[schluessel] = msg
            break
        seiten += 1
        out += d.get("data") or []
        letzte = str((d.get("data") or [{}])[-1].get("created_time", ""))[:10]
        nach = ((d.get("paging") or {}).get("cursors") or {}).get("after")
        if not nach or not letzte or letzte < bis_tag:
            break
        params = {**params, "after": nach}
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Pruefplan (META_ZAHLEN MZ10, CEO 2026-12-05): jeden Beitrag so lange nachfuehren, bis die Schnittstelle nichts Neues mehr
# liefert -- mit wachsendem Abstand, damit die Nachtlaeufe klein bleiben
# ---------------------------------------------------------------------------------------------------------------------
MAX_ABRUFE = 500                                        # harte Obergrenze je Plattform und Lauf (MZ11; vorher 200)
GLEICH_BIS_FERTIG = 3                                   # so oft unveraendert (und aelter als 30 Tage) -> fertig
FEHLER_BIS_FERTIG = 3                                   # so oft keine Daten mehr -> fertig


def pruef_abstand_stunden(alter_stunden: float) -> float:
    """MZ11: Stunden zwischen zwei Pruefungen je nach Alter -- erste 24 h stuendlich, bis 48 h alle 2 h, bis 7 Tage
    alle 6 h, bis 30 Tage taeglich (SOCIAL_ZAHLEN_NETZ N2, vorher alle 3 Tage), bis 90 Tage woechentlich, danach monatlich."""
    t = alter_stunden / 24
    return (1 if alter_stunden < 24 else 2 if alter_stunden < 48 else 6 if t < 7 else 24 if t <= 30 else 168 if t <= 90
            else 720)


def _zp(x) -> datetime:
    """Zeitpunkt (UTC, ohne Zone) aus datetime, date (= 12 Uhr) oder Text ('2026-12-04', '2026-12-04T10:00:00+0000')."""
    if isinstance(x, datetime):
        return x.replace(tzinfo=None)
    if isinstance(x, date):
        return datetime(x.year, x.month, x.day, 12)
    s = str(x or "").strip()
    if len(s) >= 16:
        try:
            return datetime.fromisoformat(s[:19].replace("Z", ""))
        except ValueError:
            pass
    return datetime.combine(date.fromisoformat(s[:10]), datetime.min.time()).replace(hour=12)


class Pruefplan:
    """Stand je Beitrag in `meta_zahlen/pruefplan.json` ({plattform:id: {datum, geprueft, geaendert, gleich, fehler,
    fertig, grund}}). Verlust = alle Beitraege werden einmal neu geprueft (nichts geht verloren)."""

    def __init__(self, pfad: Path | str):
        self.pfad = Path(pfad)
        try:
            self.st = json.loads(self.pfad.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.st = {}

    def faellig(self, plattform: str, mid: str, zeit, jetzt) -> bool:
        """`zeit` = Veroeffentlichung, `jetzt` = Pruefzeitpunkt (datetime UTC oder date)."""
        x = self.st.get(f"{plattform}:{mid}")
        if not x:
            return True
        if x.get("fertig"):
            return False
        try:
            j = _zp(jetzt)
            alter_h = (j - _zp(zeit)).total_seconds() / 3600
            seit_h = (j - _zp(x["geprueft"])).total_seconds() / 3600
        except (KeyError, ValueError):
            return True
        return seit_h >= pruef_abstand_stunden(alter_h) - 0.25          # Viertelstunde Spiel fuer den Stundentakt

    def ergebnis(self, plattform: str, mid: str, zeit, jetzt, *, geaendert: bool = False,
                 fehler: bool = False) -> None:
        x = self.st.setdefault(f"{plattform}:{mid}", {"gleich": 0, "fehler": 0})
        try:
            j, v = _zp(jetzt), _zp(zeit)
        except ValueError:
            j = v = _zp(datetime.now(timezone.utc).replace(tzinfo=None))
        x["datum"], x["zeit"], x["geprueft"] = v.date().isoformat(), v.isoformat(timespec="minutes"), j.isoformat(timespec="minutes")
        alter = (j - v).days
        heute = j.date()
        if fehler:
            x["fehler"] = x.get("fehler", 0) + 1
            if x["fehler"] >= FEHLER_BIS_FERTIG:
                x["fertig"], x["grund"] = heute.isoformat(), "keine Daten mehr"
            return
        x["fehler"] = 0
        if geaendert:
            x["gleich"], x["geaendert"] = 0, heute.isoformat()
        else:
            x["gleich"] = x.get("gleich", 0) + 1
            if x["gleich"] >= GLEICH_BIS_FERTIG and alter > 30:
                x["fertig"], x["grund"] = heute.isoformat(), "keine neuen Zahlen"

    def offen(self, plattform: str) -> set[str]:
        return {k.split(":", 1)[1] for k, v in self.st.items() if k.startswith(plattform + ":") and not v.get("fertig")}

    def fertig(self, plattform: str) -> set[str]:
        return {k.split(":", 1)[1] for k, v in self.st.items() if k.startswith(plattform + ":") and v.get("fertig")}

    def zusammenfassung(self) -> dict:
        out: dict[str, dict] = {}
        for k, v in self.st.items():
            p = k.split(":", 1)[0]
            z = out.setdefault(p, {"aktiv": 0, "fertig": 0})
            z["fertig" if v.get("fertig") else "aktiv"] += 1
        return out

    def speichern(self) -> None:
        try:
            self.pfad.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.pfad.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.st, ensure_ascii=False, sort_keys=True), encoding="utf-8")
            tmp.replace(self.pfad)
        except OSError:
            pass


def _bekannte(meta: "MetaZahlen", plattform: str, plan: Pruefplan) -> list[dict]:
    """Schon gesicherte, noch nicht fertige Beitraege (auch aelter als die Medienliste) im Format der Meta-Listen."""
    letzte = {str(e.get("id")): e for e in meta.letzte_ereignisse().values()
              if e.get("typ") == "beitrag" and e.get("plattform") == plattform}
    fertig = plan.fertig(plattform)
    out = []
    for mid, e in letzte.items():
        if mid in fertig:
            continue
        if plattform == "instagram":
            out.append({"id": mid, "timestamp": e.get("zeit") or e.get("datum", ""), "media_product_type": e.get("format", ""),
                        "permalink": e.get("link", "")})
        elif e.get("format") == "REEL":
            out.append({"id": mid, "created_time": e.get("zeit") or e.get("datum", ""), "post_id": e.get("beitrag_id", ""),
                        "_reel": True})
        else:
            out.append({"id": mid, "created_time": e.get("zeit") or e.get("datum", ""), "status_type": e.get("format", ""),
                        "permalink_url": e.get("link", "")})
    return out


def fb_beitraege(page_id: str, token: str, heute: date, *, medien_tage: int = 8, http=None, auswahl=None,
                 bekannte: list | None = None, max_abrufe: int | None = None, seiten_max: int = 6) -> dict:
    """MZ2: Beitraege und Reels der Seite einzeln -- taeglich bis `medien_tage` alt, einmal mit 28-30 Tagen (Endstand).
    -> {beitraege: [{id, format, datum, werte}], fehler, abgebrochen}."""
    http = http or _http
    out = {"beitraege": [], "fehler": {}, "abgebrochen": False, "fehler_ids": [], "begrenzt": False}
    abrufe = [0]
    grenze_neu, alt_von, alt_bis = heute - timedelta(days=medien_tage), heute - timedelta(days=30), heute - timedelta(days=28)
    bis_tag = (heute - timedelta(days=31)).isoformat()

    def faellig(x) -> str:
        tag = str(x.get("created_time") or "")[:10]
        if not tag:
            return ""
        if auswahl is not None:
            ok = auswahl(str(x["id"]), str(x.get("created_time") or tag))
        else:
            td = date.fromisoformat(tag)
            ok = td >= grenze_neu or alt_von <= td <= alt_bis
        if ok and ((max_abrufe is not None and abrufe[0] >= max_abrufe) or _zu_voll()):
            out["begrenzt"] = True
            return ""
        if ok:
            abrufe[0] += 1
        return tag if ok else ""

    reels = _liste(http, f"{page_id}/video_reels", FB_REEL_FELDER, token, bis_tag, out["fehler"], "reels",
                   seiten_max)
    ids = {str(x.get("id")) for x in reels}
    reels += [x for x in (bekannte or []) if x.get("_reel") and str(x.get("id")) not in ids]   # MZ10: aeltere
    # Jedes Reel steht auf der Seite zusaetzlich als Video-Beitrag mit eigener Nummer (`post_id`) -> nur einmal zaehlen
    reel_posts = {str(x.get("post_id") or "").split("_")[-1] for x in reels if x.get("post_id")}
    for x in reels:
        tag = faellig(x)
        if not tag:
            continue
        b, fehler, code = _fb_reel(x, tag, page_id, token, http)
        out["fehler"].update(fehler)
        if code in _LIMIT_CODES:
            out["abgebrochen"] = True
            return out
        if b is None:
            out["fehler_ids"].append((str(x["id"]), tag))
            continue
        out["beitraege"].append(b)
    posts = _liste(http, f"{page_id}/posts", FB_POST_FELDER, token, bis_tag, out["fehler"],
                   "beitraege", seiten_max)
    ids = {str(x.get("id")) for x in posts}
    posts += [x for x in (bekannte or []) if not x.get("_reel") and str(x.get("id")) not in ids]
    for x in posts:
        tag = faellig(x)
        if not tag or str(x.get("id", "")).split("_")[-1] in reel_posts:     # Reel schon oben mit Video-Werten
            continue
        b, fehler, code = _fb_post(x, tag, token, http)
        out["fehler"].update(fehler)
        if code in _LIMIT_CODES:
            out["abgebrochen"] = True
            return out
        if b is None:
            out["fehler_ids"].append((str(x["id"]), tag))
            continue
        out["beitraege"].append(b)
    return out


def _fb_insights(ziel: str, metriken: tuple, token: str, http) -> tuple[dict, str, int]:
    """POSTINGS P1: Lebenszeit-Werte eines Beitrags; lehnt Meta eine einzelne Kennzahl ab (Code 100), die uebrigen einzeln."""
    def holen(ms):
        d = http(f"{ziel}/insights", {"metric": ",".join(ms), "period": "lifetime", "access_token": token})
        msg, code = _fehler(d)
        w = {}
        for reihe in d.get("data") or [] if not msg else []:
            if reihe.get("values"):
                w.update(_flach(reihe.get("name", ""), reihe["values"][0].get("value")))
        return w, msg, code
    w, msg, code = holen(metriken)
    if msg and code == 100 and len(metriken) > 1:
        einzeln = {}
        for m in metriken:
            x, m1, c1 = holen((m,))
            if m1 and c1 in _LIMIT_CODES:
                return {}, m1, c1
            einzeln.update(x if not m1 else {})
        if einzeln:
            return einzeln, "", 0
    return w, msg, code


def _fb_herkunft(ziel: str, token: str, http) -> dict:
    """POSTINGS P4: Aufrufe eines Beitrags von Followern / Nicht-Followern und aus Werbung / organisch."""
    out = {}
    for bd, namen in (("is_from_followers", ("nichtfollower", "follower")), ("is_from_ads", ("organisch", "werbung"))):
        d = http(f"{ziel}/insights", {"metric": "post_media_view", "period": "lifetime", "breakdown": bd, "access_token": token})
        if _fehler(d)[0]:
            continue
        for reihe in d.get("data") or []:
            for v in reihe.get("values") or []:
                f = str(v.get(bd, ""))
                if f in ("0", "1") and isinstance(v.get("value"), (int, float)):
                    out[f"post_media_view_{namen[int(f)]}"] = int(v["value"])
            for b in (reihe.get("total_value") or {}).get("breakdowns") or []:
                for r in b.get("results") or []:
                    f = str((r.get("dimension_values") or [""])[0])
                    if f in ("0", "1") and isinstance(r.get("value"), (int, float)):
                        out[f"post_media_view_{namen[int(f)]}"] = int(r["value"])
    return out


def _fb_reel(x: dict, tag: str, page_id: str, token: str, http) -> tuple[dict | None, dict, int]:
    """Lebenszeit-Werte eines Reels (Video + zugehoeriger Beitrag). -> (Eintrag oder None, Fehler, Fehlercode)."""
    d = http(f"{x['id']}/video_insights", {"access_token": token})
    msg, code = _fehler(d)
    if msg:
        return None, {f"reel_{x['id']}": msg}, code
    w, fehler = {}, {}
    for reihe in d.get("data") or []:
        if reihe.get("period") == "lifetime" and reihe.get("values"):
            w.update(_flach(reihe.get("name", ""), reihe["values"][0].get("value")))
    if x.get("post_id"):                                # Shares/Kommentare/Aufrufe haengen am Beitrag des Reels
        pid_voll = str(x["post_id"]) if "_" in str(x["post_id"]) else f"{page_id}_{x['post_id']}"
        bw, msg, code = _fb_insights(pid_voll, FB_POST + FB_VIDEO, token, http)
        if msg:
            fehler[f"reel_beitrag_{x['id']}"] = msg
            if code in _LIMIT_CODES:
                return None, fehler, code
        for k, v in bw.items():                         # video_insights hat Vorrang (gleiche Namen, z. B. view_time)
            w.setdefault(k, v)
        if not msg:
            w.update(_fb_herkunft(pid_voll, token, http))
    if isinstance(x.get("length"), (int, float)):
        w["laenge_sek"] = round(float(x["length"]), 1)
    return ({"id": str(x["id"]), "format": "REEL", "datum": tag, "werte": w, "zeit": str(x.get("created_time") or ""),
             "link": f"https://www.facebook.com/reel/{x['id']}/", "beitrag_id": str(x.get("post_id") or ""),
             **(_inhalt(x.get("description", ""), x.get("picture")) if "description" in x or x.get("picture") else {})},
            fehler, 0)


def _fb_post(x: dict, tag: str, token: str, http) -> tuple[dict | None, dict, int]:
    """Lebenszeit-Werte eines Beitrags. -> (Eintrag oder None, Fehler, Fehlercode)."""
    video = str(x.get("status_type") or "") == "added_video"
    w, msg, code = _fb_insights(str(x["id"]), FB_POST + (FB_VIDEO if video else ()), token, http)
    if msg:
        return None, {f"beitrag_{x['id']}": msg}, code
    w.update(_fb_herkunft(str(x["id"]), token, http))
    return ({"id": str(x["id"]), "format": str(x.get("status_type") or "post"), "datum": tag, "werte": w,
             "link": str(x.get("permalink_url") or ""), "zeit": str(x.get("created_time") or ""),
             **(_inhalt(x.get("message", ""), x.get("full_picture")) if "message" in x or x.get("full_picture") else {})},
            {}, 0)


def _parallel_holen(fn, eintraege: list, parallel: int) -> tuple[list, bool]:
    """fn(x) -> (ergebnis, grenze_erreicht) fuer viele Eintraege, bei `parallel` > 1 gleichzeitig; Grenze oder
    Auslastungsbremse -> keine weiteren Abrufe. -> ([(x, ergebnis oder None)], abgebrochen)."""
    stopp = threading.Event()

    def eins(x):
        if stopp.is_set() or _zu_voll():
            stopp.set()
            return x, None
        r, grenze = fn(x)
        if grenze:
            stopp.set()
        return x, r
    if parallel > 1:
        with ThreadPoolExecutor(max_workers=parallel) as ex:
            return list(ex.map(eins, eintraege)), stopp.is_set()
    out = []
    for x in eintraege:
        out.append(eins(x))
        if stopp.is_set():
            break
    return out, stopp.is_set()


def fb_alle_beitraege(page_id: str, token: str, *, bekannt: set, http=None, parallel: int = 1,
                      max_abrufe: int = 5000) -> dict:
    """Rueckblick (CEO 2026-12-06): ALLE Reels und Beitraege der Seite (Listen komplett) und fuer jeden noch nicht
    gesicherten die Lebenszeit-Werte einmal holen. Reels nur einmal (der Video-Beitrag mit gleicher `post_id` faellt weg).
    Werte 0 fallen weg (Meta zaehlt z. B. Aufrufe erst seit Ende 2024 und gibt fuer aeltere 0). -> {beitraege, gesamt,
    ohne_zahlen, fehler, abgebrochen, begrenzt}."""
    http = http or _http
    out = {"beitraege": [], "gesamt": 0, "ohne_zahlen": 0, "fehler": {}, "abgebrochen": False, "begrenzt": False}
    reels = _liste(http, f"{page_id}/video_reels", FB_REEL_FELDER, token, "", out["fehler"], "reels", 400)
    reel_posts = {str(x.get("post_id") or "").split("_")[-1] for x in reels if x.get("post_id")}
    posts = [x for x in _liste(http, f"{page_id}/posts", FB_POST_FELDER, token, "",
                               out["fehler"], "beitraege", 400)
             if str(x.get("id", "")).split("_")[-1] not in reel_posts]
    out["gesamt"] = len(reels) + len(posts)
    offen = [(x, True) for x in reels if str(x.get("id")) not in bekannt and x.get("created_time")]
    offen += [(x, False) for x in posts if str(x.get("id")) not in bekannt and x.get("created_time")]
    if len(offen) > max_abrufe:
        offen, out["begrenzt"] = offen[:max_abrufe], True

    def eins(paar):
        x, reel = paar
        tag = str(x["created_time"])[:10]
        b, fehler, code = (_fb_reel(x, tag, page_id, token, http) if reel else _fb_post(x, tag, token, http))
        return (b, fehler), code in _LIMIT_CODES
    ergebnisse, abgebrochen = _parallel_holen(eins, offen, parallel)
    for _, r in ergebnisse:
        if r is None:
            continue
        b, fehler = r
        if b is None:
            out["ohne_zahlen"] += 1
            continue
        b["werte"] = {k: v for k, v in b["werte"].items() if v != 0}
        out["beitraege"].append(b)
    out["abgebrochen"] = abgebrochen
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Geschaetzte Facebook-Einnahmen (META_ZAHLEN MZ4) -- Metas Schaetzung in USD, ohne Boni; KEINE Buchung, EUeR unveraendert
# ---------------------------------------------------------------------------------------------------------------------
def einnahmen_abrufen(page_id: str, token: str, heute: date, *, tage: int = 16, http=None) -> tuple[dict, dict]:
    """`monetization_approximate_earnings` je Tag und Einnahmequelle (content_monetization, stars, ...) in USD.
    -> ({datum: {quelle: usd, ..., "summe": usd}}, fehler)."""
    http = http or _http
    tage = max(1, min(int(tage), MAX_TAGE))
    out: dict[str, dict] = {}
    ab = heute - timedelta(days=tage)
    while ab < heute:
        ende = min(ab + timedelta(days=_SPANNE), heute)
        d = http(f"{page_id}/insights", {"metric": "monetization_approximate_earnings", "period": "day",
                                         "breakdown": "monetization_tool", "access_token": token,
                                         "since": ab.isoformat(), "until": ende.isoformat()})
        msg, _ = _fehler(d)
        if msg:
            return out, {"monetization_approximate_earnings": msg}
        for reihe in d.get("data") or []:
            for v in reihe.get("values") or []:
                wert = v.get("value")
                if not isinstance(wert, (int, float)) or isinstance(wert, bool) or not v.get("end_time"):
                    continue
                tag = _tag_aus_ende(v["end_time"])
                if tag >= heute.isoformat():
                    continue
                quelle = str(v.get("monetization_tool") or "gesamt")
                out.setdefault(tag, {})[quelle] = round(float(wert), 6)    # je Tag und Quelle ein Wert (Stueck-Grenzen ueberlappen)
        ab = ende
    for x in out.values():
        x["summe"] = round(sum(x.values()), 6)
    return dict(sorted(out.items())), {}


def einnahmen_monate(meta: MetaZahlen, jahr: int, kurse=None) -> list[dict]:
    """Geschaetzte Einnahmen je Monat: USD (Cent) und Euro (Cent) zum EZB-Kurs des jeweiligen Tages (`kurse` =
    core/wechselkurse.EzbKurse; ohne Kurs bleibt Euro leer und `kurs_fehlt` zaehlt die Tage)."""
    monate: dict[str, dict] = {}
    for tag, w in meta.tage("facebook", "einnahmen").items():
        if not tag.startswith(f"{jahr}-"):
            continue
        usd = float(w.get("summe") or 0)
        m = monate.setdefault(tag[:7], {"monat": tag[:7], "usd": 0.0, "eur": 0.0, "tage": 0, "kurs_fehlt": 0, "quellen": {}})
        m["usd"] += usd
        m["tage"] += 1
        for k, v in w.items():
            if k != "summe":
                m["quellen"][k] = m["quellen"].get(k, 0.0) + float(v)
        k = kurse.kurs("USD", tag) if (kurse and usd) else None
        if k:
            m["eur"] += usd / k[1]
        elif usd:
            m["kurs_fehlt"] += 1
    return [{"monat": m["monat"], "usd_cent": round(m["usd"] * 100), "eur_cent": round(m["eur"] * 100) if not m["kurs_fehlt"] else None,
             "tage": m["tage"], "kurs_fehlt": m["kurs_fehlt"],
             "quellen": {k: round(v * 100) for k, v in sorted(m["quellen"].items())}} for _, m in sorted(monate.items())]


def abgleich(erzielt: list[dict], geschaetzt: list[dict]) -> list[dict]:
    """Je Monat: tatsaechlich ausgezahlt (Erzielt-Zeitraum laut Meta-Abrechnung, Fremdwaehrung = USD) gegen Schaetzung."""
    e = {x["monat"]: x for x in erzielt}
    out = []
    for g in geschaetzt:
        x = e.get(g["monat"])
        if not x or not g["usd_cent"]:
            continue
        diff = x["fremd_cent"] - g["usd_cent"]
        out.append({"monat": g["monat"], "ausgezahlt_usd_cent": x["fremd_cent"], "geschaetzt_usd_cent": g["usd_cent"],
                    "abweichung_usd_cent": diff, "abweichung_prozent": round(diff * 100 / g["usd_cent"], 1)})
    return out


TAGESSTAND_TAGE = 30                                    # SOCIAL_ZAHLEN_NETZ N2: Beitraege so lange mit einem Stand je Tag


def _beitrag_ereignisse(meta: "MetaZahlen", plattform: str, beitraege: list, heute: date, follower) -> tuple[list, dict]:
    """Neue Staende -> (Ereignisse, bisherige Werte je ID). Geschrieben wird bei geaenderten Zahlen, nachzutragendem Link
    und -- SOCIAL_ZAHLEN_NETZ N2 -- fuer Beitraege der letzten 30 Tage einmal je Tag auch unveraendert (Tagesstand)."""
    alt_b, ohne = meta.letzte("beitrag", plattform), meta.ohne_link("beitrag", plattform)
    letzt_am = {str(e.get("id")): str(e.get("stand_am") or e.get("ts") or "")[:10] for e in meta.letzte_ereignisse().values()
                if e.get("typ") == "beitrag" and e.get("plattform") == plattform}
    grenze = (heute - timedelta(days=TAGESSTAND_TAGE)).isoformat()
    tagesstand = lambda b: str(b.get("datum") or "") >= grenze and letzt_am.get(str(b["id"])) != heute.isoformat()   # noqa: E731
    neu = [{"typ": "beitrag", "plattform": plattform, "id": b["id"], "format": b["format"], "datum": b["datum"],
            "stand_am": heute.isoformat(), "werte": b["werte"], **({"zeit": b["zeit"]} if b.get("zeit") else {}),
            **({"beitrag_id": b["beitrag_id"]} if b.get("beitrag_id") else {}), **({"link": b["link"]} if b.get("link") else {}),
            **raten(b["werte"], plattform, follower)}
           for b in beitraege if alt_b.get(b["id"]) != b["werte"] or (b.get("link") and b["id"] in ohne) or tagesstand(b)]
    return neu, alt_b


def _plan_fortschreiben(plan: "Pruefplan", plattform: str, res: dict, alt_b: dict, jetzt) -> None:
    for b in res["beitraege"]:
        plan.ergebnis(plattform, b["id"], b.get("zeit") or b["datum"], jetzt, geaendert=alt_b.get(b["id"]) != b["werte"])
    for mid, tag in res.get("fehler_ids") or []:
        plan.ergebnis(plattform, mid, tag, jetzt, fehler=True)


ANREICHERN_JE_LAUF = 120                                # POSTINGS P1: so viele bekannte Beitraege je Plattform und Nacht


def _angereicherte_staende(meta: "MetaZahlen", plattform: str, fertig: list, alt: dict, heute: date) -> list:
    """Neue Staende aus nachgeholten Werten. Engagement je Follower bleibt beim alten Wert (die heutige Followerzahl waere
    fuer alte Beitraege falsch, vgl. Rueckblick)."""
    neu, _ = _beitrag_ereignisse(meta, plattform, [b for b in fertig if "werte" in b], heute, None)
    for e in neu:
        vorher = alt.get(str(e["id"])) or {}
        if vorher.get("er_follower") is not None and e.get("er_follower") is None:
            e["er_follower"] = vorher["er_follower"]
    return neu


def anreichern(meta: "MetaZahlen", *, seite: tuple = ("", ""), instagram: tuple = ("", ""), http=None,
               je_lauf: int = ANREICHERN_JE_LAUF, heute: date | None = None, von: str = "LUNA") -> dict:
    """POSTINGS P1 Rueckblick: bekannte Beitraege ohne Vermerk `angereichert` einmal mit allen Kennzahlen, Text und
    Vorschaubild nachholen -- neueste zuerst, je Plattform und Lauf hoechstens `je_lauf`, Metas Auslastungsbremse wie MZ11.
    Nicht mehr abrufbare (geloeschte) Beitraege werden ebenfalls als erledigt vermerkt. -> {plattform: {geholt, offen, neu}}."""
    http = http or _http
    heute = heute or date.today()
    texte = meta.texte()
    letzte = {(e.get("plattform"), str(e.get("id"))): e for e in meta.letzte_ereignisse().values() if e.get("typ") == "beitrag"}
    out: dict[str, dict] = {}

    def offen_fuer(pl):
        l = [e for (p, _), e in letzte.items() if p == pl and not (texte.get(f"{pl}|{e.get('id')}") or {}).get("angereichert")]
        return sorted(l, key=lambda e: str(e.get("zeit") or e.get("datum") or ""), reverse=True)

    ig, tok = instagram
    if tok:
        offen, fertig = offen_fuer("instagram"), []
        for e in offen[:je_lauf]:
            if _zu_voll():
                break
            f = http(str(e["id"]), {"fields": "caption,thumbnail_url,media_url,media_product_type", "access_token": tok})
            msg, code = _fehler(f)
            if msg:
                if code in _LIMIT_CODES:
                    break
                fertig.append({"id": str(e["id"])})               # nicht mehr abrufbar -> erledigt
                continue
            w, msg, code = _ig_werte(str(e["id"]), IG_REELS if f.get("media_product_type") == "REELS" else IG_MEDIEN, tok, http)
            if code in _LIMIT_CODES:
                break
            fertig.append({"id": str(e["id"]), "format": e.get("format", ""), "datum": e.get("datum", ""),
                           "werte": {**(e.get("werte") or {}), **w}, "link": e.get("link", ""), "zeit": e.get("zeit", ""),
                           **_inhalt(f.get("caption", ""), f.get("thumbnail_url") or f.get("media_url"))})
        neu = _angereicherte_staende(meta, "instagram", fertig,
                                     {str(x.get("id")): x for (p, _), x in letzte.items() if p == "instagram"}, heute)
        meta.eintragen(neu, von=von)
        inhalte_sichern(meta, "instagram", fertig, angereichert=True)
        out["instagram"] = {"geholt": len(fertig), "offen": max(0, len(offen) - len(fertig)), "neu": len(neu)}
    pid, ftok = seite
    if ftok and offen_fuer("facebook"):
        offen, fertig, fehler = offen_fuer("facebook"), [], {}
        reels = {str(x["id"]): x for x in _liste(http, f"{pid}/video_reels", FB_REEL_FELDER, ftok, "", fehler, "reels", 400)}
        posts = {str(x["id"]): x for x in _liste(http, f"{pid}/posts", FB_POST_FELDER, ftok, "", fehler, "beitraege", 400)}
        if not fehler:
            for e in offen[:je_lauf]:
                if _zu_voll():
                    break
                x, reel = reels.get(str(e["id"])), str(e["id"]) in reels
                x = x or posts.get(str(e["id"]))
                if not x:
                    fertig.append({"id": str(e["id"])})            # nicht mehr in den Listen -> erledigt
                    continue
                tag = str(x.get("created_time") or e.get("datum") or "")[:10]
                b, f2, code = _fb_reel(x, tag, pid, ftok, http) if reel else _fb_post(x, tag, ftok, http)
                if code in _LIMIT_CODES:
                    break
                if b is None:
                    fertig.append({"id": str(e["id"])})
                    continue
                b["format"] = e.get("format") or b["format"]
                fertig.append(b)
            neu = _angereicherte_staende(meta, "facebook", fertig,
                                         {str(x.get("id")): x for (p, _), x in letzte.items() if p == "facebook"}, heute)
            meta.eintragen(neu, von=von)
            inhalte_sichern(meta, "facebook", fertig, angereichert=True)
            out["facebook"] = {"geholt": len(fertig), "offen": max(0, len(offen) - len(fertig)), "neu": len(neu)}
        else:
            out["facebook"] = {"geholt": 0, "offen": len(offen), "neu": 0, "fehler": fehler}
    return out


def nachfuehren(meta: MetaZahlen, plan: "Pruefplan", *, seite: tuple = ("", ""), instagram: tuple = ("", ""),
                jetzt: datetime | None = None, http=None, von: str = "LUNA", probe: bool = False) -> dict:
    """MZ11: stuendlicher Lauf ueber den Tag -- nur faellige Beitraege/Reels/Videos (Pruefplan: erste 24 h stuendlich,
    bis 48 h alle 2 h, bis 7 Tage alle 6 h ...). Keine Kontozahlen (die holt der Nachtlauf). -> {plattform: {...}}."""
    jetzt = jetzt or datetime.now(timezone.utc).replace(tzinfo=None)
    heute = date.today()
    out: dict[str, dict] = {}
    for plattform, (kennung, tok) in (("facebook", seite), ("instagram", instagram)):
        if not tok:
            continue
        kw = {"auswahl": lambda mid, z, p=plattform: plan.faellig(p, mid, z, jetzt), "max_abrufe": MAX_ABRUFE,
              "bekannte": _bekannte(meta, plattform, plan), "seiten_max": 1}
        res = (fb_beitraege(kennung, tok, heute, http=http, **kw) if plattform == "facebook"
               else ig_beitraege(kennung, tok, heute, http=http, **kw))
        neu, alt_b = _beitrag_ereignisse(meta, plattform, res["beitraege"], heute, _letzter_follower(meta, plattform))
        if not probe:
            meta.eintragen(neu, von=von)
            inhalte_sichern(meta, plattform, res["beitraege"])          # POSTINGS P1/P2: Text, Vorschaubild
            _plan_fortschreiben(plan, plattform, res, alt_b, jetzt)
        out[plattform] = {"geprueft": len(res["beitraege"]), "neu": len(neu), "fehler": res["fehler"],
                          "begrenzt": res.get("begrenzt", False), "abgebrochen": res.get("abgebrochen", False)}
    if not probe:
        plan.speichern()
    return out


def facebook_lauf(meta: MetaZahlen, rw, page_id: str, token: str, heute: date | None = None, *, tage: int = 16,
                  probe: bool = False, von: str = "LUNA", http=None, beitraege: bool = True, einnahmen: bool = True,
                  plan: "Pruefplan | None" = None, jetzt: datetime | None = None,
                  einnahmen_tage: int | None = None) -> dict:
    """Abruf -> Tageswerte + vollstaendige Wochen in die Reichweiten. `probe=True` = Trockenlauf (schreibt nichts).
    `einnahmen_tage` = eigener Rueckblick fuer die Einnahmen (Standard wie `tage`; Rueckblick CEO 2026-12-06: 365).
    -> {tage_neu, wochen: [{woche, werte, alt}], fehler, letzter_tag, probe}."""
    heute = heute or date.today()
    daten = abrufen(page_id, token, heute, tage=tage, http=http)
    for tag, w in (daten.get("d28") or {}).items():    # SOCIAL_ZAHLEN_NETZ N2: 28-Tage-Werte je Tag sichern (vorher nur Sonntag)
        if tag in daten["tage"]:
            daten["tage"][tag].update({f"{k}_28t": v for k, v in w.items() if isinstance(v, (int, float)) and v >= 0})
    tage_neu = meta.neu_oder_geaendert(daten["tage"])
    bestand = rw.wochen().get("facebook", {})
    wochen = []
    for m, werte in wochenwerte(daten).items():
        alt = (bestand.get(m) or {}).get("werte") or {}
        quellen = (bestand.get(m) or {}).get("quellen") or {}
        if any(alt.get(k) != v or quellen.get(k) != "api" for k, v in werte.items()):
            wochen.append({"woche": m, "werte": werte, "alt": {k: alt.get(k) for k in werte if k in alt}})
    neu, fb = [], {"beitraege": [], "fehler": {}, "abgebrochen": False}
    if beitraege:                                       # MZ2: Beitraege und Reels einzeln
        pj = jetzt or heute
        kw = ({"auswahl": lambda mid, z: plan.faellig("facebook", mid, z, pj), "max_abrufe": MAX_ABRUFE,
               "bekannte": _bekannte(meta, "facebook", plan)} if plan is not None else {})
        fb = fb_beitraege(page_id, token, heute, http=http, **kw)
        fb_fol = ([w["follower"] for _, w in sorted(daten["tage"].items()) if isinstance(w.get("follower"), (int, float))]
                  or [_letzter_follower(meta, "facebook")])[-1]
        neu, alt_b = _beitrag_ereignisse(meta, "facebook", fb["beitraege"], heute, fb_fol)
        daten["fehler"].update(fb["fehler"])
    if daten.get("stand") and heute.isoformat() not in meta.tage("facebook", "demografie"):   # P4: Follower nach Land/Stadt
        neu.append({"typ": "demografie", "plattform": "facebook", "datum": heute.isoformat(), "werte": daten["stand"]})
    ein_neu = {}
    if einnahmen:                                       # MZ4: geschaetzte Einnahmen je Tag und Quelle
        ein, f = einnahmen_abrufen(page_id, token, heute, tage=einnahmen_tage or tage, http=http)
        daten["fehler"].update(f)
        ein_neu = meta.neu_oder_geaendert(ein, "facebook", "einnahmen")
    if not probe:
        meta.schreiben(tage_neu, von=von)
        meta.schreiben(ein_neu, von=von, typ="einnahmen")
        meta.eintragen(neu, von=von)
        if beitraege:
            inhalte_sichern(meta, "facebook", fb["beitraege"])          # POSTINGS P1/P2: Text, Vorschaubild
        if plan is not None and beitraege:              # MZ10: Pruefplan fortschreiben
            _plan_fortschreiben(plan, "facebook", fb, alt_b, jetzt or heute)
            plan.speichern()
        for w in wochen:
            rw.erfassen("facebook", w["woche"], w["werte"], quelle="api",
                        notiz="automatisch (Meta-Schnittstelle, eigene Seite)", von=von)
    return {"probe": probe, "tage_neu": len(tage_neu), "tage_gesamt": len(daten["tage"]), "wochen": wochen,
            "fehler": daten["fehler"], "letzter_tag": max(daten["tage"]) if daten["tage"] else "",
            "beitraege_geprueft": len(fb["beitraege"]), "beitraege_neu": len(neu), "abgebrochen": fb["abgebrochen"],
            "einnahmen_neu": len(ein_neu), "begrenzt": fb.get("begrenzt", False),
            "plan": plan.zusammenfassung().get("facebook", {}) if plan is not None else {}}


# ---------------------------------------------------------------------------------------------------------------------
# Instagram (META_ZAHLEN MZ3) -- eigenes Konto, vorhandener Zugang (instagram_manage_insights), naechtlich + Stories stuendlich
# ---------------------------------------------------------------------------------------------------------------------
# POSTINGS P4 (CEO 2026-12-08 „alle Zahlen, jeden Tag“): weitere Seiten-Tageswerte, live geprueft; Aufteilungen (dict) werden
# zu Feldern `schluessel_teil`. Nur period=day -- Woche/28 Tage gibt es fuer die Kernwerte in SEITE.
SEITE_TAG = {
    "page_daily_follows": "follows_gesamt",             # neue Follower inkl. Mehrfach
    "page_fan_adds_by_paid_non_paid_unique": "follows_herkunft",   # total/paid/unpaid
    "page_total_actions": "aktionen",
    "page_lifetime_engaged_followers_unique": "aktive_follower",
    "page_actions_post_reactions_total": "reaktionen",  # like/love/wow/haha/sorry/anger
    "page_video_views_organic": "video_organisch", "page_video_views_paid": "video_bezahlt",
    "page_video_views_autoplayed": "video_autoplay", "page_video_views_click_to_play": "video_klick",
    "page_video_repeat_views": "video_wiederholt", "page_video_views_by_uploaded_hosted": "video_herkunft",
    "page_video_complete_views_30s": "video_30s", "page_video_complete_views_30s_unique": "video_30s_personen",
    "page_video_complete_views_30s_organic": "video_30s_organisch", "page_video_complete_views_30s_paid": "video_30s_bezahlt",
    "page_video_complete_views_30s_autoplayed": "video_30s_autoplay",
    "page_video_complete_views_30s_click_to_play": "video_30s_klick",
    "page_video_complete_views_30s_repeat_views": "video_30s_wiederholt",
    "page_video_view_time": "video_zeit_ms",
    "page_messages_new_conversations_unique": "neue_unterhaltungen",
}
SEITE_STAND = {"page_follows_country": "country", "page_follows_city": "city"}   # P4: Follower nach Land/Stadt (Stand)
IG_KONTO = {                                            # Graph-Metrik (total_value) -> Schluessel
    "reach": "reichweite", "views": "aufrufe", "accounts_engaged": "konten_interagiert",
    "total_interactions": "interaktionen", "likes": "likes", "comments": "kommentare", "saves": "saves",
    "shares": "shares", "replies": "antworten", "profile_links_taps": "link_klicks", "profile_views": "profilbesuche",
    "reposts": "reposts", "website_clicks": "website_klicks",              # POSTINGS P4
}
IG_KONTAKT = {"BOOK_NOW": "buchen", "CALL": "anruf", "DIRECTION": "route", "EMAIL": "mail", "INSTANT_EXPERIENCE": "sofort",
              "TEXT": "nachricht", "UNDEFINED": "sonstige"}          # P4: Profil-Klicks nach Art
IG_ZIELGRUPPE = (("engaged_audience_demographics", "interagiert"), ("reached_audience_demographics", "erreicht"))   # P4
IG_ZEITRAEUME = (("this_month", "monat"), ("this_week", "woche"))
IG_NAMEN = {"reichweite": "Erreichte Konten", "aufrufe": "Aufrufe", "konten_interagiert": "Konten mit Interaktion",
            "interaktionen": "Interaktionen", "likes": "Likes", "kommentare": "Kommentare", "saves": "Saves",
            "shares": "Shares", "antworten": "Story-Antworten", "link_klicks": "Link-Klicks", "profilbesuche": "Profilbesuche", "follows": "Neue Follower",
            "unfollows": "Entfolgt"}
IG_FORMATE = {"REEL": "reel", "POST": "beitrag", "CAROUSEL_CONTAINER": "karussell", "STORY": "story"}   # MZ9
IG_BASIS = ("views", "reach", "likes", "comments", "saved", "shares", "total_interactions")
# POSTINGS P1 (2026-12-08, live je Format geprueft): alles, was Meta je Beitragsart liefert
IG_MEDIEN = IG_BASIS + ("follows", "profile_visits", "profile_activity", "facebook_views", "reposts")   # Beitrag/Karussell
IG_REELS = IG_BASIS + ("ig_reels_avg_watch_time", "ig_reels_video_view_total_time", "reels_skip_rate", "reposts")
IG_STORY = ("views", "reach", "replies", "shares", "total_interactions", "follows", "profile_visits", "profile_activity",
            "facebook_views", "reposts", "link_clicks", "navigation")          # POSTINGS P4: Reposts, Link-Klicks
IG_DEMOGRAFIE = ("age", "gender", "city", "country")
_LIMIT_CODES = {4, 17, 32, 613, 80002}                  # Abfragegrenze erreicht -> fuer diesen Lauf aufhoeren


def _pt_grenze(d: date) -> int:
    """Mitternacht Pazifikzeit des Tages `d` als Unix-Zeit (Metas Tagesgrenze). US-Sommerzeit vom zweiten Sonntag im
    Maerz bis zum ersten Sonntag im November (ohne zoneinfo, laeuft auch mit altem Python auf der NAS)."""
    import calendar
    def sonntag(jahr, monat, n):
        erster = date(jahr, monat, 1)
        return erster + timedelta(days=(6 - erster.weekday()) % 7 + 7 * (n - 1))
    sommer = sonntag(d.year, 3, 2) < d <= sonntag(d.year, 11, 1)
    return calendar.timegm((d.year, d.month, d.day, 7 if sommer else 8, 0, 0))


def _zu_wenig_zuschauer(msg: str) -> bool:
    """Meta gibt fuer frische Inhalte mit wenigen Zuschauern noch keine Zahlen heraus -- das ist kein Fehler."""
    return "not enough viewers" in str(msg).lower()


def _fehler(d) -> tuple[str, int]:
    if not isinstance(d, dict):
        return "keine Antwort", 0
    err = d.get("error")
    if not err:
        return "", 0
    if isinstance(err, dict):
        msg = str(err.get("message") or err)
        if msg.strip().lower() == "fatal" and (err.get("error_user_title") or err.get("error_user_msg")):   # BF-136
            msg = f"Fatal: {err.get('error_user_title') or ''} {err.get('error_user_msg') or ''}".strip()
        return msg[:160], int(err.get("code") or 0)
    return str(err)[:160], 0


def _zahl(v):
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and float(v).is_integer() else v


def _ig_sammel(http, ig: str, zeit: dict, metriken: list, breakdown: str = "") -> tuple[list, dict, bool]:
    """Mehrere Metriken in EINEM Abruf (Rueckblick-Tempo, CEO 2026-12-06); schlaegt der Sammelabruf fehl (z. B. eine
    Metrik nicht verfuegbar), einzeln nachholen. -> (Datenreihen, Fehler je Schluessel, Grenze erreicht)."""
    extra = {"breakdown": breakdown} if breakdown else {}
    schl = (lambda m: f"{m}_{breakdown}") if breakdown else (lambda m: m)
    if len(metriken) > 1:
        d = http(f"{ig}/insights", {**zeit, "metric": ",".join(metriken), **extra})
        msg, code = _fehler(d)
        if not msg:
            return d.get("data") or [], {}, False
        if code in _LIMIT_CODES:
            return [], {schl(metriken[0]): msg}, True
    reihen, fehler = [], {}
    for m in metriken:
        d = http(f"{ig}/insights", {**zeit, "metric": m, **extra})
        msg, code = _fehler(d)
        if msg:
            fehler[schl(m)] = msg
            if code in _LIMIT_CODES:
                return reihen, fehler, True
            continue
        reihen += [{**r, "name": r.get("name") or m} for r in d.get("data") or []]
    return reihen, fehler, False


_IG_AUFTEILUNG = (                                      # MZ9: Follower/Nicht-Follower und Formate
    ("follow_type", {"views": "aufrufe", "reach": "reichweite"}, {"FOLLOWER": "follower", "NON_FOLLOWER": "nichtfollower"}),
    ("media_product_type", {"views": "aufrufe", "total_interactions": "interaktionen",
                            # POSTINGS P4: alle Werte, die Meta je Format aufteilt (live geprueft)
                            "reach": "reichweite", "likes": "likes", "comments": "kommentare", "saves": "saves",
                            "shares": "shares"}, IG_FORMATE),
    ("contact_button_type", {"profile_links_taps": "link_klicks"}, IG_KONTAKT))


def ig_zeitraum(ig: str, token: str, von: date, bis: date, *, http=None) -> tuple[dict, dict, bool]:
    """Kontowerte fuer [von, bis) als Metas eigene Summe/Reichweite des Zeitraums (Personen nur einmal gezaehlt).
    Seit 2026-12-06 gesammelt: 4 statt 16 Abrufe je Zeitraum. -> (werte, fehler, grenze_erreicht)."""
    http = http or _http
    werte, fehler = {}, {}
    zeit = {"since": _pt_grenze(von), "until": _pt_grenze(bis), "access_token": token, "period": "day",
            "metric_type": "total_value"}
    reihen, f, grenze = _ig_sammel(http, ig, zeit, list(IG_KONTO))
    fehler.update(f)
    if grenze:
        return werte, fehler, True
    for reihe in reihen:
        v = (reihe.get("total_value") or {}).get("value")
        if reihe.get("name") in IG_KONTO and isinstance(v, (int, float)):
            werte[IG_KONTO[reihe["name"]]] = _zahl(v)
    for bd, praefixe, namen in _IG_AUFTEILUNG:
        reihen, f, grenze = _ig_sammel(http, ig, zeit, list(praefixe), bd)
        fehler.update(f)
        if grenze:
            return werte, fehler, True
        for reihe in reihen:
            praefix = praefixe.get(reihe.get("name"))
            for b in (reihe.get("total_value") or {}).get("breakdowns") or []:
                for x in b.get("results") or []:
                    name = namen.get((x.get("dimension_values") or [""])[0])
                    if praefix and name and isinstance(x.get("value"), (int, float)):
                        werte[f"{praefix}_{name}"] = int(x["value"])
    d = http(f"{ig}/insights", {**zeit, "metric": "follows_and_unfollows", "breakdown": "follow_type"})
    msg, _ = _fehler(d)
    if msg:
        fehler["follows_and_unfollows"] = msg
    else:
        for reihe in d.get("data") or []:
            for b in (reihe.get("total_value") or {}).get("breakdowns") or []:
                for r in b.get("results") or []:
                    art = (r.get("dimension_values") or [""])[0]
                    if art in ("FOLLOWER", "NON_FOLLOWER"):
                        werte["follows" if art == "FOLLOWER" else "unfollows"] = _zahl(r.get("value") or 0)
    return werte, fehler, False


def _zeitraeume(ig: str, token: str, raeume: list, http, parallel: int) -> tuple[dict, dict, bool]:
    """ig_zeitraum fuer viele Zeitraeume, bei `parallel` > 1 gleichzeitig (Rueckblick). Grenze oder Auslastungsbremse
    -> keine weiteren Abrufe. -> ({von: werte}, fehler, abgebrochen)."""
    stopp = threading.Event()

    def eins(r):
        if stopp.is_set() or _zu_voll():
            stopp.set()
            return r, None
        w, f, grenze = ig_zeitraum(ig, token, r[0], r[1], http=http)
        if grenze:
            stopp.set()
        return r, (w, f)
    if parallel > 1:
        with ThreadPoolExecutor(max_workers=parallel) as ex:
            ergebnisse = list(ex.map(eins, raeume))
    else:
        ergebnisse = []
        for r in raeume:
            ergebnisse.append(eins(r))
            if stopp.is_set():
                break
    out, fehler = {}, {}
    for (von, _), x in ergebnisse:
        if x is None:
            continue
        w, f = x
        fehler.update(f)
        if w:
            out[von] = w
    return out, fehler, stopp.is_set()


def _ig_medien_werte(mid: str, metriken: tuple, token: str, http, breakdown: str = "") -> tuple[dict, str, int]:
    params = {"metric": ",".join(metriken), "access_token": token}
    if metriken == ("navigation",):
        params["breakdown"] = "story_navigation_action_type"
    if breakdown:
        params["breakdown"] = breakdown
    d = http(f"{mid}/insights", params)
    msg, code = _fehler(d)
    if msg:
        return {}, msg, code
    out = {}
    for reihe in d.get("data") or []:
        name = reihe.get("name")
        if reihe.get("total_value"):
            tv = reihe["total_value"]
            out[name] = _zahl(tv.get("value"))
            for b in tv.get("breakdowns") or []:
                for r in b.get("results") or []:
                    out[f"{name}_{(r.get('dimension_values') or [''])[0]}"] = _zahl(r.get("value"))
        elif reihe.get("values"):
            out[name] = _zahl(reihe["values"][0].get("value"))
    return out, "", 0


def _ig_werte(mid: str, metriken: tuple, token: str, http) -> tuple[dict, str, int]:
    """POSTINGS P1: alle Kennzahlen eines Inhalts in einem Abruf; lehnt Meta eine einzelne ab (Code 100, z. B. abgeschaltet
    oder fuer dieses Format nicht unterstuetzt), werden die uebrigen einzeln geholt -- eine fehlende Kennzahl kostet nie den
    ganzen Beitrag. Profil-Aktivitaet > 0 zusaetzlich nach Art (Link, Mail, Anruf, Route)."""
    w, msg, code = _ig_medien_werte(mid, metriken, token, http)
    if msg and code == -1 and "facebook_views" in metriken and len(metriken) > 1:
        # BF-136: nicht auf Facebook geteilter Inhalt -> Meta lehnt wegen facebook_views die ganze Abfrage ab („Fatal“)
        metriken = tuple(m for m in metriken if m != "facebook_views")
        w, msg, code = _ig_medien_werte(mid, metriken, token, http)
    if msg and code in (100, -1) and len(metriken) > 1 and not _zu_wenig_zuschauer(msg):
        einzeln = {}
        for m in metriken:
            x, m1, c1 = _ig_medien_werte(mid, (m,), token, http)
            if m1 and (c1 in _LIMIT_CODES or _zu_wenig_zuschauer(m1)):
                return {}, m1, c1
            einzeln.update(x if not m1 else {})
        if einzeln:
            w, msg, code = einzeln, "", 0
    if not msg and w.get("profile_activity"):
        x, m2, _ = _ig_medien_werte(mid, ("profile_activity",), token, http, breakdown="action_type")
        w.update({k: v for k, v in x.items() if k != "profile_activity"} if not m2 else {})
    return w, msg, code


def _inhalt(text, bild) -> dict:
    """Text (gekuerzt) und Bildadresse eines Inhalts fuer `inhalte_sichern` (Bildadresse wird nicht gespeichert)."""
    return {**({"text": str(text)[:500]} if text is not None else {}), **({"bild_url": str(bild)} if bild else {})}


BILD_HOSTS = ("cdninstagram.com", "fbcdn.net", "ytimg.com", "ggpht.com", "jtvnw.net", "tiktokcdn.com", "tiktokcdn-eu.com")   # POSTINGS P2: nur Vorschaubilder eigener Inhalte (N7 Twitch, N6e TikTok)
BILD_KANTE = 320                                         # px, laengste Seite
BILD_MAX_BYTES = 8_000_000                               # groessere Antworten werden nicht geladen


def _bild_laden(url: str) -> bytes | None:
    """Vorschaubild von Metas bzw. YouTubes Bildserver (nur dort -- feste Schnittstelle, eigene Inhalte)."""
    host = urllib.parse.urlparse(str(url)).hostname or ""
    if urllib.parse.urlparse(str(url)).scheme != "https" or not any(host == h or host.endswith("." + h) for h in BILD_HOSTS):
        return None
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            daten = r.read(BILD_MAX_BYTES + 1)
        return daten if len(daten) <= BILD_MAX_BYTES else None
    except Exception:
        return None


def _bild_verkleinern(daten: bytes) -> bytes | None:
    """-> JPEG mit hoechstens `BILD_KANTE` px (Pillow ist im Container, fpdf2). None, wenn kein Bild."""
    try:
        import io
        from PIL import Image
        im = Image.open(io.BytesIO(daten))
        im.thumbnail((BILD_KANTE, BILD_KANTE))
        aus = io.BytesIO()
        im.convert("RGB").save(aus, "JPEG", quality=78, optimize=True)
        return aus.getvalue()
    except Exception:
        return None


def inhalte_sichern(meta: "MetaZahlen", plattform: str, beitraege: list, *, laden=None, bilder: bool = True,
                    angereichert: bool = False) -> dict:
    """POSTINGS P1/P2: Text je Inhalt (nur Neues/Geaendertes, `texte.jsonl`) und einmal ein kleines Vorschaubild
    (`bilder/<plattform>/<id>.jpg`; Metas Bildadressen laufen ab, deshalb beim ersten Sichten). -> {texte, bilder}."""
    laden = laden or _bild_laden
    texte = [{"plattform": plattform, "id": str(b["id"]), **({"text": b["text"]} if "text" in b else {}),
              **({"angereichert": True} if angereichert else {})}
             for b in beitraege if "text" in b or angereichert]
    n_bild = 0
    if bilder:
        for b in beitraege:
            ziel = meta.bild_pfad(plattform, b["id"])
            if not b.get("bild_url") or ziel.exists():
                continue
            roh = laden(b["bild_url"])
            klein = _bild_verkleinern(roh) if roh else None
            if klein:
                ziel.parent.mkdir(parents=True, exist_ok=True)
                tmp = ziel.with_suffix(".tmp")
                tmp.write_bytes(klein)
                tmp.replace(ziel)
                n_bild += 1
    return {"texte": meta.texte_eintragen(texte), "bilder": n_bild}


def ig_beitraege(ig: str, token: str, heute: date, *, medien_tage: int = 8, http=None, auswahl=None,
                 bekannte: list | None = None, max_abrufe: int | None = None, seiten_max: int = 6) -> dict:
    """Beitraege/Reels des Instagram-Kontos einzeln (Lebenszeit-Werte). Ohne `auswahl`: bis `medien_tage` alt und einmal
    mit 28-30 Tagen; mit `auswahl` (Pruefplan, MZ10/MZ11) alles Faellige inkl. `bekannte` aeltere Beitraege."""
    http = http or _http
    out = {"beitraege": [], "fehler": {}, "abgebrochen": False, "fehler_ids": [], "begrenzt": False}
    # Beitraege: Liste seitenweise, bis 31 Tage zurueck
    grenze_neu, alt_von, alt_bis = heute - timedelta(days=medien_tage), heute - timedelta(days=30), heute - timedelta(days=28)
    params, seiten, medien = {"fields": "id,timestamp,media_product_type,media_type,permalink,caption,thumbnail_url,media_url",
                              "limit": 50, "access_token": token}, 0, []
    pfad = f"{ig}/media"
    while pfad and seiten < seiten_max:
        d = http(pfad, params)
        msg, _ = _fehler(d)
        if msg:
            out["fehler"]["medien"] = msg
            break
        seiten += 1
        medien += d.get("data") or []
        letzte = (d.get("data") or [{}])[-1].get("timestamp", "")[:10]
        nach = ((d.get("paging") or {}).get("cursors") or {}).get("after")
        if not nach or not letzte or letzte < (heute - timedelta(days=31)).isoformat():
            break
        params = {**params, "after": nach}
    ids = {str(x.get("id")) for x in medien}
    medien += [x for x in (bekannte or []) if str(x.get("id")) not in ids]      # MZ10: aeltere, noch nicht fertige
    abrufe = 0
    for x in medien:
        tag = str(x.get("timestamp", ""))[:10]
        if not tag:
            continue
        td = date.fromisoformat(tag)
        if auswahl is not None:
            if not auswahl(str(x["id"]), str(x.get("timestamp") or tag)):
                continue
        elif not (td >= grenze_neu or alt_von <= td <= alt_bis):
            continue
        if (max_abrufe is not None and abrufe >= max_abrufe) or _zu_voll():
            out["begrenzt"] = True
            break
        abrufe += 1
        reel = x.get("media_product_type") == "REELS"
        w, msg, code = _ig_werte(x["id"], IG_REELS if reel else IG_MEDIEN, token, http)
        if msg and _zu_wenig_zuschauer(msg):            # MZ11: Meta zeigt noch keine Zahlen -- naechster Lauf
            continue
        if msg:
            out["fehler"][f"beitrag_{x['id']}"] = msg
            if code in _LIMIT_CODES:
                out["abgebrochen"] = True
                break
            out["fehler_ids"].append((str(x["id"]), tag))
            continue
        out["beitraege"].append({"id": x["id"], "format": x.get("media_product_type") or x.get("media_type") or "",
                                 "datum": tag, "werte": w, "link": str(x.get("permalink") or ""),
                                 "zeit": str(x.get("timestamp") or ""),
                                 **(_inhalt(x.get("caption", ""), x.get("thumbnail_url") or x.get("media_url"))
                                    if "caption" in x or x.get("media_url") or x.get("thumbnail_url") else {})})
    return out


def ig_alle_beitraege(ig: str, token: str, *, bekannt: set, http=None, parallel: int = 1,
                      max_abrufe: int = 3000) -> dict:
    """Rueckblick (CEO 2026-12-06): ALLE Beitraege des Kontos (Liste komplett durchblaettern) und fuer jeden noch nicht
    gesicherten die Lebenszeit-Werte einmal holen, bei `parallel` > 1 gleichzeitig. Sehr alte Beitraege (vor dem
    Business-Konto) liefert Meta nicht -> `ohne_zahlen`, kein Fehler. -> {beitraege, gesamt, ohne_zahlen, fehler,
    abgebrochen, begrenzt}."""
    http = http or _http
    out = {"beitraege": [], "gesamt": 0, "ohne_zahlen": 0, "fehler": {}, "abgebrochen": False, "begrenzt": False}
    params = {"fields": "id,timestamp,media_product_type,media_type,permalink", "limit": 100, "access_token": token}
    medien, seiten = [], 0
    while seiten < 200:
        d = http(f"{ig}/media", params)
        msg, code = _fehler(d)
        if msg:
            out["fehler"]["medien"] = msg
            out["abgebrochen"] = code in _LIMIT_CODES
            break
        seiten += 1
        medien += d.get("data") or []
        nach = ((d.get("paging") or {}).get("cursors") or {}).get("after")
        if not nach or not d.get("data") or not (d.get("paging") or {}).get("next"):
            break
        params = {**params, "after": nach}
    out["gesamt"] = len(medien)
    offen = [x for x in medien if str(x.get("id")) not in bekannt and str(x.get("timestamp", ""))[:10]]
    if len(offen) > max_abrufe:
        offen, out["begrenzt"] = offen[:max_abrufe], True
    stopp = threading.Event()

    def eins(x):
        if stopp.is_set() or _zu_voll():
            stopp.set()
            return x, None
        reel = x.get("media_product_type") == "REELS"
        w, msg, code = _ig_medien_werte(x["id"], IG_REELS if reel else IG_MEDIEN, token, http)
        if code in _LIMIT_CODES:
            stopp.set()
        return x, (w, msg)
    if parallel > 1:
        with ThreadPoolExecutor(max_workers=parallel) as ex:
            ergebnisse = list(ex.map(eins, offen))
    else:
        ergebnisse = [eins(x) for x in offen]
    for x, r in ergebnisse:
        if r is None:
            continue
        w, msg = r
        if msg:
            out["ohne_zahlen"] += 1
            continue
        out["beitraege"].append({"id": x["id"], "format": x.get("media_product_type") or x.get("media_type") or "",
                                 "datum": str(x["timestamp"])[:10], "werte": w, "link": str(x.get("permalink") or ""),
                                 "zeit": str(x.get("timestamp") or "")})
    out["abgebrochen"] = out["abgebrochen"] or stopp.is_set()
    return out


def ig_abrufen(ig: str, token: str, heute: date, *, tage: int = 3, wochen: int = 2, medien_tage: int = 8,
               http=None, auswahl=None, bekannte: list | None = None, max_abrufe: int | None = None,
               parallel: int = 1) -> dict:
    """Ein Lauf: Tageswerte (letzte `tage` ganzen Tage), volle Wochen, Profil-Stand, Zielgruppe, Beitraege der letzten
    `medien_tage` Tage (taeglich) und einmal mit 28-30 Tagen (Endstand). -> {tage, wochen, stand, demografie, beitraege,
    fehler, abgebrochen}."""
    http = http or _http
    tage = max(1, min(int(tage), IG_MAX_TAGE))
    out = {"tage": {}, "wochen": {}, "fenster7": {}, "stand": {}, "demografie": {}, "beitraege": [], "fehler": {},
           "abgebrochen": False,
           "fehler_ids": [], "begrenzt": False}

    p = http(ig, {"fields": "followers_count,follows_count,media_count", "access_token": token})
    msg, _ = _fehler(p)
    if msg:
        out["fehler"]["profil"] = msg
    else:
        out["stand"] = {"follower": _zahl(p.get("followers_count")), "folgt": _zahl(p.get("follows_count")),
                        "beitraege": _zahl(p.get("media_count"))}
    raeume = [(heute - timedelta(days=i), heute - timedelta(days=i - 1)) for i in range(tage, 0, -1)]
    werte, f, grenze = _zeitraeume(ig, token, raeume, http, parallel)
    out["fehler"].update(f)
    alt = (heute - timedelta(days=ALT_TAGE)).isoformat()
    for von, w in werte.items():
        if von.isoformat() < alt:                       # Rueckblick: fuer zu alte Tage liefert Meta 0 statt nichts
            w = {k: v for k, v in w.items() if v != 0}
        if w:
            out["tage"][von.isoformat()] = w
    if grenze:
        out["abgebrochen"] = True
        return out
    m0 = _montag(heute) - timedelta(days=7)
    raeume = [(m0 - timedelta(days=7 * i), m0 - timedelta(days=7 * i - 7)) for i in range(wochen)]
    werte, f, grenze = _zeitraeume(ig, token, raeume, http, parallel)
    out["fehler"].update(f)
    for von, w in werte.items():
        if von.isoformat() < alt:
            w = {k: v for k, v in w.items() if v != 0}
        if w:
            out["wochen"][von.isoformat()] = w
    if grenze:
        out["abgebrochen"] = True
        return out
    gestern = heute - timedelta(days=1)                 # MZ9: Metas eigener Wert "letzte 7 Tage" (Personen einmal gezaehlt)
    w, f, grenze = ig_zeitraum(ig, token, gestern - timedelta(days=6), heute, http=http)
    out["fehler"].update({f"fenster7_{k}": v for k, v in f.items()})
    if w:
        out["fenster7"] = {gestern.isoformat(): w}
    if grenze:
        out["abgebrochen"] = True
        return out
    for teil in IG_DEMOGRAFIE:
        d = http(f"{ig}/insights", {"metric": "follower_demographics", "period": "lifetime", "metric_type": "total_value",
                                    "breakdown": teil, "timeframe": "this_month", "access_token": token})
        msg, _ = _fehler(d)
        if msg:
            out["fehler"][f"demografie_{teil}"] = msg
            continue
        for reihe in d.get("data") or []:
            for b in (reihe.get("total_value") or {}).get("breakdowns") or []:
                out["demografie"][teil] = {(r.get("dimension_values") or [""])[0]: _zahl(r.get("value"))
                                           for r in b.get("results") or []}
    for metrik, kurz in IG_ZIELGRUPPE:                   # POSTINGS P4: Zielgruppe der Interagierenden / Erreichten
        for tf, tfk in IG_ZEITRAEUME:
            for teil in IG_DEMOGRAFIE:
                d = http(f"{ig}/insights", {"metric": metrik, "period": "lifetime", "metric_type": "total_value",
                                            "breakdown": teil, "timeframe": tf, "access_token": token})
                msg, _ = _fehler(d)
                if msg:
                    out["fehler"][f"{kurz}_{tfk}_{teil}"] = msg
                    continue
                for reihe in d.get("data") or []:
                    for b in (reihe.get("total_value") or {}).get("breakdowns") or []:
                        out["demografie"][f"{kurz}_{tfk}_{teil}"] = {(r.get("dimension_values") or [""])[0]: _zahl(r.get("value"))
                                                                     for r in b.get("results") or []}
    d = http(f"{ig}/insights", {"metric": "follower_count", "period": "day", "access_token": token,   # P4: neue Follower lt. Meta
                                "since": _pt_grenze(heute - timedelta(days=min(tage, 29))), "until": _pt_grenze(heute)})
    msg, _ = _fehler(d)
    if msg:
        out["fehler"]["follower_count"] = msg
    for reihe in d.get("data") or [] if not msg else []:
        for v in reihe.get("values") or []:
            if isinstance(v.get("value"), (int, float)) and v.get("end_time") and _tag_aus_ende(v["end_time"]) in out["tage"]:
                out["tage"][_tag_aus_ende(v["end_time"])]["neue_follower_meta"] = _zahl(v["value"])
    b = ig_beitraege(ig, token, heute, medien_tage=medien_tage, http=http, auswahl=auswahl, bekannte=bekannte,
                     max_abrufe=max_abrufe)
    out["beitraege"], out["fehler_ids"], out["begrenzt"] = b["beitraege"], b["fehler_ids"], b["begrenzt"]
    out["fehler"].update(b["fehler"])
    out["abgebrochen"] = out["abgebrochen"] or b["abgebrochen"]
    return out


def ig_wochenwerte(daten: dict) -> dict[str, dict]:
    """Instagram-Wochen -> Metriken des Reichweiten-Speichers (Follower-Stand traegt weiter der Montagslauf ein)."""
    out = {}
    for m, w in daten.get("wochen", {}).items():
        x = {}
        if "follows" in w and "unfollows" in w:
            x["follower_neu"] = w["follows"] - w["unfollows"]
        for quelle, ziel in (("reichweite", "reichweite"), ("aufrufe", "aufrufe"), ("interaktionen", "interaktionen"),
                             ("shares", "shares"), ("saves", "saves"), ("link_klicks", "link_klicks"),
                             ("profilbesuche", "profilbesuche")):
            if quelle in w and w[quelle] >= 0:         # Meta liefert fuer manche alte Wochen negative Werte -> weglassen
                x[ziel] = int(w[quelle])
        f = (daten.get("stand_je_tag") or {}).get((date.fromisoformat(m) + timedelta(days=7)).isoformat()) or {}
        if f.get("follower"):                           # BF-115: Follower-Stand der Woche aus dem naechtlichen Profil-Stand
            x["follower"] = int(f["follower"])
        if x:
            out[m] = x
    return out


def instagram_lauf(meta: MetaZahlen, rw, ig: str, token: str, heute: date | None = None, *, tage: int = 3,
                   probe: bool = False, von: str = "LUNA", http=None, plan: "Pruefplan | None" = None,
                   jetzt: datetime | None = None, wochen: int = 2, parallel: int = 1) -> dict:
    """Naechtlicher Instagram-Lauf: alles Neue/Geaenderte append-only sichern; volle Wochen in die Reichweiten.
    `probe=True` = Trockenlauf (schreibt nichts)."""
    heute = heute or date.today()
    pj = jetzt or heute
    kw = ({"auswahl": lambda mid, z: plan.faellig("instagram", mid, z, pj), "max_abrufe": MAX_ABRUFE,
           "bekannte": _bekannte(meta, "instagram", plan)} if plan is not None else {})
    d = ig_abrufen(ig, token, heute, tage=tage, http=http, wochen=wochen, parallel=parallel, **kw)
    d["stand_je_tag"] = {**meta.tage("instagram", "stand"), **({heute.isoformat(): d["stand"]} if d["stand"] else {})}
    tage_neu = meta.neu_oder_geaendert(d["tage"], "instagram")
    fenster_neu = meta.neu_oder_geaendert(d.get("fenster7") or {}, "instagram", "fenster7")
    neu: list[dict] = []
    # SOCIAL_ZAHLEN_NETZ N2: Profil-Stand und Zielgruppe jeden Tag sichern (auch unveraendert) -- sonst ist ein Tag ohne
    # Eintrag spaeter nicht von „nicht gelaufen“ zu unterscheiden, und beides kann Meta nicht nachliefern
    if d["stand"] and (meta.letzte("stand").get("") != d["stand"] or heute.isoformat() not in meta.tage("instagram", "stand")):
        neu.append({"typ": "stand", "plattform": "instagram", "datum": heute.isoformat(), "werte": d["stand"]})
    if d["demografie"] and (meta.letzte("demografie").get("") != d["demografie"]
                            or heute.isoformat() not in meta.tage("instagram", "demografie")):
        neu.append({"typ": "demografie", "plattform": "instagram", "datum": heute.isoformat(), "werte": d["demografie"]})
    b_neu, alt_b = _beitrag_ereignisse(meta, "instagram", d["beitraege"], heute,
                                       (d["stand"] or {}).get("follower") or _letzter_follower(meta, "instagram"))
    neu += b_neu
    bestand = rw.wochen().get("instagram", {})
    wochen = []
    for m, werte in ig_wochenwerte(d).items():
        alt = (bestand.get(m) or {}).get("werte") or {}
        quellen = (bestand.get(m) or {}).get("quellen") or {}
        if any(alt.get(k) != v or quellen.get(k) != "api" for k, v in werte.items()):
            wochen.append({"woche": m, "werte": werte, "alt": {k: alt.get(k) for k in werte if k in alt}})
    if not probe:
        meta.schreiben(tage_neu, "instagram", von=von)
        meta.schreiben(fenster_neu, "instagram", von=von, typ="fenster7")
        meta.eintragen(neu, von=von)
        inhalte_sichern(meta, "instagram", d["beitraege"])              # POSTINGS P1/P2: Text, Vorschaubild
        for w in wochen:
            rw.erfassen("instagram", w["woche"], w["werte"], quelle="api",
                        notiz="automatisch (Meta-Schnittstelle, eigenes Konto)", von=von)
        if plan is not None:                            # MZ10: Pruefplan fortschreiben
            _plan_fortschreiben(plan, "instagram", d, alt_b, jetzt or heute)
            plan.speichern()
    return {"probe": probe, "tage_neu": len(tage_neu), "neu": {t: sum(1 for e in neu if e["typ"] == t)
                                                               for t in ("stand", "demografie", "beitrag")},
            "beitraege_geprueft": len(d["beitraege"]), "wochen": wochen, "fehler": d["fehler"],
            "abgebrochen": d["abgebrochen"], "letzter_tag": max(d["tage"]) if d["tage"] else "",
            "begrenzt": d.get("begrenzt", False),
            "plan": plan.zusammenfassung().get("instagram", {}) if plan is not None else {}}


def stories_lauf(meta: MetaZahlen, ig: str, token: str, *, probe: bool = False, von: str = "LUNA", http=None) -> dict:
    """Stories leben 24 Stunden -- stuendlich aufgerufen, damit der letzte Stand vor dem Ablauf gesichert ist."""
    http = http or _http
    d = http(f"{ig}/stories", {"fields": "id,timestamp,media_type,permalink,media_url,thumbnail_url", "access_token": token})
    msg, _ = _fehler(d)
    if msg:
        return {"probe": probe, "stories": 0, "neu": 0, "fehler": {"stories": msg}}
    alt, neu, fehler, ohne = meta.letzte("story"), [], {}, meta.ohne_link("story", "instagram")
    ig_fol = _letzter_follower(meta, "instagram")
    inhalte = []
    for s in d.get("data") or []:
        w, msg, code = _ig_werte(s["id"], tuple(m for m in IG_STORY if m != "navigation"), token, http)
        if not msg:
            nav, msg, code = _ig_medien_werte(s["id"], ("navigation",), token, http)
            w.update(nav)
        if msg and _zu_wenig_zuschauer(msg):            # MZ11: frische Story mit wenigen Zuschauern -- kein Fehler
            continue
        if msg:
            fehler[f"story_{s['id']}"] = msg
            if code in _LIMIT_CODES:
                break
            continue
        if alt.get(s["id"]) != w or (s.get("permalink") and s["id"] in ohne):
            neu.append({"typ": "story", "plattform": "instagram", "id": s["id"], "format": s.get("media_type") or "",
                        "datum": str(s.get("timestamp") or "")[:10], "zeit": str(s.get("timestamp") or ""), "werte": w,
                        "stand_am": datetime.now().date().isoformat(), **({"link": s["permalink"]} if s.get("permalink") else {}),
                        **raten(w, "instagram", ig_fol)})
        if s.get("thumbnail_url") or s.get("media_url"):                     # POSTINGS P2: Vorschaubild sichern
            inhalte.append({"id": s["id"], **_inhalt(None, s.get("thumbnail_url") or s.get("media_url"))})
    if not probe:
        meta.eintragen(neu, von=von)
        inhalte_sichern(meta, "instagram", inhalte)
    return {"probe": probe, "stories": len(d.get("data") or []), "neu": len(neu), "fehler": fehler}


STORIES_VERLAUF = 168                                   # SOCIAL_ZAHLEN_NETZ N4: eine Woche stuendlicher Vermerke


def stories_vermerk(pfad: Path | str, r: dict | None, *, jetzt: float | None = None, grund: str = "") -> dict:
    """SOCIAL_ZAHLEN_NETZ N4: Lebenszeichen des stuendlichen Story-Laufs -- „geprueft, n Stories sichtbar“ -- nach
    `meta_zahlen/stories_lauf.json` ({ts, zeit, stories, neu, fehler, ok, grund, verlauf: [...]}, eine Woche). `r` =
    Ergebnis von `stories_lauf` (None = nicht gelaufen, z. B. kein Zugang -> `grund`). Der Waechter auf dem MACO470 liest
    das Alter ueber `/api/betrieb/status` und meldet ab 3 Stunden ohne Lauf."""
    import time as _time
    from zoneinfo import ZoneInfo
    ts = jetzt if jetzt is not None else _time.time()
    p = Path(pfad)
    try:
        alt = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        alt = {}
    zeit = datetime.fromtimestamp(ts, ZoneInfo("Europe/Berlin")).replace(tzinfo=None).isoformat(timespec="minutes")
    eintrag = {"zeit": zeit, "stories": int((r or {}).get("stories") or 0), "neu": int((r or {}).get("neu") or 0),
               "fehler": len((r or {}).get("fehler") or {}), "ok": bool(r) and "stories" not in (r.get("fehler") or {})}
    if not r:
        eintrag["grund"] = grund or "nicht gelaufen"
    neu = {"ts": round(ts, 1), **eintrag, "verlauf": ((alt.get("verlauf") or []) + [eintrag])[-STORIES_VERLAUF:]}
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(neu, ensure_ascii=False), encoding="utf-8")
        tmp.replace(p)
    except OSError:
        pass
    return neu


def instagram_aus_env(env: dict) -> tuple[str, str]:
    """(ig_user_id, Seiten-Token) aus dem vorhandenen Meta-Zugang."""
    ig = str(env.get("INSTAGRAM_IG_USER_ID") or "").strip()
    if not ig:
        return "", ""
    _, tok = seite_aus_env(env)
    return (ig, tok) if tok else ("", "")


# ---------------------------------------------------------------------------------------------------------------------
# Waechter (META_ZAHLEN MZ5): liefert eine Metrik zweimal hintereinander einen Fehler, genau eine Meldung -- kein Dauerfeuer
# ---------------------------------------------------------------------------------------------------------------------
def _fehler_art(schluessel: str) -> str:
    """'beitrag_1789…' -> 'beitraege' usw.: einzelne Beitraege/Stories/Reels zaehlen als eine Art."""
    for vor, art in (("reel_beitrag_", "reels"), ("reel_", "reels"), ("beitrag_", "beitraege"), ("story_", "stories"),
                     ("demografie_", "zielgruppe")):
        if schluessel.startswith(vor):
            return art
    return schluessel


class Waechter:
    """Zustand in `meta_zahlen/waechter.json` (fluechtig, kein Backup noetig): {quelle:art: {n, gemeldet, text}}."""

    def __init__(self, pfad: Path | str):
        self.pfad = Path(pfad)

    def _laden(self) -> dict:
        try:
            return json.loads(self.pfad.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def pruefen(self, quelle: str, fehler: dict, notify=None) -> list[str]:
        """Nach jedem Lauf aufrufen (`fehler` = Ergebnis des Laufs, {} = alles gut). -> gesendete Meldungen."""
        st, meldungen = self._laden(), []
        jetzt: dict[str, str] = {}
        for k, msg in (fehler or {}).items():
            jetzt.setdefault(_fehler_art(k), str(msg))
        for key in [k for k in st if k.startswith(quelle + ":")]:
            art = key.split(":", 1)[1]
            if art not in jetzt:
                if st[key].get("gemeldet"):
                    meldungen.append(f"✅ Meta-Zahlen {quelle}: „{art}“ wird wieder geliefert.")
                del st[key]
        for art, msg in jetzt.items():
            x = st.setdefault(f"{quelle}:{art}", {"n": 0, "gemeldet": False})
            x["n"], x["text"] = x["n"] + 1, msg[:160]
            if x["n"] >= 2 and not x["gemeldet"]:
                x["gemeldet"] = True
                meldungen.append(f"📉 Meta-Zahlen {quelle}: „{art}“ liefert seit {x['n']} Läufen nichts – {msg[:120]}. "
                                 "Meta hat die Metrik vielleicht geändert oder abgeschafft; die übrigen Zahlen laufen weiter.")
        try:
            self.pfad.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.pfad.with_suffix(".tmp")
            tmp.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.pfad)
        except OSError:
            pass
        if notify:
            for m in meldungen:
                notify(m, abteilung="CDO", kategorie="system", quelle="meta_zahlen",
                       detail="META_ZAHLEN_ROADMAP MZ5 -- Fehler zweimal hintereinander; Log [meta_zahlen] im Bot")
        return meldungen

    def stand(self) -> dict:
        return self._laden()


# ---------------------------------------------------------------------------------------------------------------------
# Anzeige (META_ZAHLEN MZ5): verdichtete Sicht fuer LUNA-OS Social-Media -> Reichweiten
# ---------------------------------------------------------------------------------------------------------------------
def _aufrufe(b: dict) -> int:
    w = b.get("werte") or {}
    for k in ("views", "fb_reels_total_plays", "post_media_view"):
        if isinstance(w.get(k), (int, float)):
            return int(w[k])
    return 0


def raten(werte: dict, plattform: str, follower) -> dict:
    """MZ8: Engagement eines Inhalts -- `er_follower` = Interaktionen / Follower (zum Zeitpunkt der Sicherung),
    `er_reichweite` = Interaktionen / erreichte Konten bzw. Zuschauer, jeweils in Prozent."""
    i = _interaktionen({"werte": werte})
    if i is None:
        return {}
    r = werte.get("reach") if plattform == "instagram" else werte.get("post_total_media_view_unique")
    out = {"interaktionen": i}
    if follower:
        out["er_follower"] = round(i / follower * 100, 3)
    if isinstance(r, (int, float)) and r > 0:
        out["er_reichweite"] = round(i / r * 100, 2)
    return out


def _letzter_follower(meta: "MetaZahlen", plattform: str):
    if plattform == "instagram":
        st = meta.tage("instagram", "stand")
        return (list(st.values()) or [{}])[-1].get("follower")
    f = [w["follower"] for _, w in sorted(meta.tage("facebook").items()) if isinstance(w.get("follower"), (int, float))]
    return f[-1] if f else None


def engagement_sichern(meta: "MetaZahlen", heute: date | None = None, *, probe: bool = False, von: str = "LUNA") -> dict:
    """MZ8: Engagement-Rate des Tages (wie auf der Startseite) in die Historie -- Ereignis `engagement` (Plattform
    `alle`), je Tag hoechstens ein neuer Eintrag, wenn sich der Wert geaendert hat."""
    heute = heute or date.today()
    e = dashboard(meta, heute).get("engagement") or {}
    if not e:
        return {}
    werte = {"gesamt": e.get("gesamt")}
    for p in ("instagram", "facebook", "youtube"):
        if p in e:
            werte[p], werte[p + "_beitraege"] = e[p]["rate"], e[p]["beitraege"]
    werte = {k: v for k, v in werte.items() if v is not None}
    neu = meta.neu_oder_geaendert({heute.isoformat(): werte}, "alle", "engagement")
    if neu and not probe:
        meta.schreiben({heute.isoformat(): werte}, "alle", von=von, typ="engagement")
    return werte


def _interaktionen(b: dict):
    """Interaktionen eines Beitrags: Instagram total_interactions, Facebook Likes + Kommentare + Shares."""
    w = b.get("werte") or {}
    if isinstance(w.get("total_interactions"), (int, float)):
        return int(w["total_interactions"])
    teile = [w.get(f"post_activity_by_action_type_{k}") for k in ("like", "comment", "share")]
    teile = [x for x in teile if isinstance(x, (int, float))]
    return int(sum(teile)) if teile else None


def uebersicht(meta: MetaZahlen, heute: date | None = None, *, waechter: Waechter | None = None) -> dict:
    heute = heute or date.today()
    ab28, ab30, ab7 = ((heute - timedelta(days=n)).isoformat() for n in (28, 30, 7))
    letzte: dict[tuple, dict] = {(e["plattform"], e["typ"], str(e.get("id"))): e for e in meta.letzte_ereignisse().values()}

    def top(plattform: str) -> list[dict]:
        bs = [e for (p, t, _), e in letzte.items() if p == plattform and t == "beitrag" and str(e.get("datum", "")) >= ab30]
        bs.sort(key=_aufrufe, reverse=True)
        return [{"id": b["id"], "format": b.get("format", ""), "datum": b.get("datum", ""), "aufrufe": _aufrufe(b),
                 "werte": b.get("werte") or {}, "stand_am": b.get("stand_am", ""), "link": b.get("link", ""),
                 **{k: b[k] for k in ("er_follower", "er_reichweite") if k in b}} for b in bs[:5]]

    def reihe(plattform: str, felder: tuple) -> list[dict]:
        return [{"datum": d, **{f: w.get(f) for f in felder}} for d, w in meta.tage(plattform).items() if d >= ab28]

    ein = {d: w for d, w in meta.tage("facebook", "einnahmen").items() if d >= ab30}
    stories = [e for (p, t, _), e in letzte.items() if p == "instagram" and t == "story" and str(e.get("datum", "")) >= ab7]
    stand = meta.tage("instagram", "stand")
    demo = (list(meta.tage("instagram", "demografie").values()) or [{}])[-1]

    def anteile(d: dict, n: int = 0) -> list[dict]:
        summe = sum(v for v in d.values() if isinstance(v, (int, float))) or 1
        liste = sorted(((k, v) for k, v in d.items() if isinstance(v, (int, float))), key=lambda x: -x[1])
        if not n:                                       # Alter: in natuerlicher Reihenfolge
            liste = sorted(liste, key=lambda x: x[0])
        return [{"name": k, "anzahl": v, "prozent": round(v * 100 / summe, 1)} for k, v in (liste[:n] if n else liste)]

    ab90 = (heute - timedelta(days=90)).isoformat()
    er_verlauf = [{"datum": d, **w} for d, w in meta.tage("alle", "engagement").items() if d >= ab90]
    st_er = [s["er_reichweite"] for s in stories if isinstance(s.get("er_reichweite"), (int, float))]
    fehler = [{"quelle": k.split(":")[0], "art": k.split(":", 1)[1], **v}
              for k, v in (waechter.stand() if waechter else {}).items() if v.get("gemeldet")]
    return {
        "heute": heute.isoformat(),
        "facebook": {"tage": reihe("facebook", ("aufrufe", "zuschauer", "interaktionen", "follows", "unfollows", "follower")),
                     "top": top("facebook"),
                     "einnahmen_30t_usd_cent": round(sum(float(w.get("summe") or 0) for w in ein.values()) * 100),
                     "einnahmen_tage": len(ein)},
        "instagram": {"tage": reihe("instagram", ("reichweite", "aufrufe", "interaktionen", "follows", "unfollows",
                                                  "profilbesuche")),
                      "top": top("instagram"), "stand": (list(stand.values()) or [{}])[-1],
                      "stand_am": max(stand) if stand else "",
                      "zielgruppe": {"geschlecht": anteile(demo.get("gender") or {}, 9), "alter": anteile(demo.get("age") or {}),
                                     "staedte": anteile(demo.get("city") or {}, 5), "laender": anteile(demo.get("country") or {}, 5)},
                      "stories_7t": {"anzahl": len(stories), "aufrufe": sum(_aufrufe(s) for s in stories),
                                     "reichweite": sum(int((s.get("werte") or {}).get("reach") or 0) for s in stories)}},
        "fehler": fehler,
        "engagement_verlauf": er_verlauf,
        "stories_er_reichweite": round(sum(st_er) / len(st_er), 2) if st_er else None,
    }


# ---------------------------------------------------------------------------------------------------------------------
# Kunden-Postings (META_ZAHLEN MZ6): Zahlen eines Beitrags auf der EIGENEN Seite/dem EIGENEN Konto als Vorschlag fuer die
# Kennzahlen (PROJEKTBERICHT) -- gespeichert wird nur nach Bestaetigung; Screenshot-Weg bleibt
# ---------------------------------------------------------------------------------------------------------------------
def link_schluessel(url: str) -> tuple[str, str] | None:
    """Link -> eindeutiger Schluessel: Instagram-Kurzcode, Instagram-Story-Nummer, Facebook-Video/Reel, Facebook-Beitrag."""
    import re
    u = str(url or "").strip()
    for muster, art in ((r"instagram\.com/stories/[^/]+/(\d+)", "igs"),
                        (r"instagram\.com/(?:[^/?#]+/)?(?:p|reel|reels|tv)/([A-Za-z0-9_-]+)", "ig"),
                        (r"facebook\.com/(?:reel|reels)/(\d+)", "fbv"), (r"facebook\.com/watch/?\?(?:.*&)?v=(\d+)", "fbv"),
                        (r"facebook\.com/[^/?#]+/videos/(?:[^/?#]+/)?(\d+)", "fbv"),
                        (r"facebook\.com/[^/?#]+/posts/([A-Za-z0-9]+)", "fbp"),
                        (r"facebook\.com/permalink\.php\?(?:.*&)?story_fbid=(\d+)", "fbp")):
        m = re.search(muster, u)
        if m:
            return art, m.group(1)
    return None


def _schluessel_von(e: dict) -> set:
    out = set()
    k = link_schluessel(e.get("link") or "")
    if k:
        out.add(k)
    if e.get("plattform") == "facebook":
        if e.get("format") == "REEL":
            out.add(("fbv", str(e.get("id"))))
            if e.get("beitrag_id"):
                out.add(("fbp", str(e["beitrag_id"]).split("_")[-1]))
        else:
            out.add(("fbp", str(e.get("id")).split("_")[-1]))
    return out


def _w(werte: dict, *namen):
    for n in namen:
        v = werte.get(n)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return int(round(v))
    return None


def posting_werte(e: dict, fmt: str) -> dict:
    """Meta-Werte eines Beitrags -> Felder der Posting-Kennzahlen (core/postings.FELDER) fuer das Format."""
    w = e.get("werte") or {}
    if e.get("plattform") == "instagram":
        if e.get("typ") == "story":
            out = {"aufrufe": _w(w, "views"), "reichweite": _w(w, "reach"), "antworten": _w(w, "replies"),
                   "weiter": _w(w, "navigation_tap_forward"), "zurueck": _w(w, "navigation_tap_back")}
        else:
            out = {"aufrufe" if fmt == "reel" else "impressionen": _w(w, "views"), "reichweite": _w(w, "reach"),
                   "likes": _w(w, "likes"), "kommentare": _w(w, "comments"), "geteilt": _w(w, "shares"),
                   "gespeichert": _w(w, "saved")}
            if fmt == "reel" and _w(w, "ig_reels_avg_watch_time") is not None:
                out["wiedergabe_s"] = round(w["ig_reels_avg_watch_time"] / 1000)
    else:
        kontakt = _w(w, "fb_reels_total_plays", "post_media_view") if fmt == "reel" else _w(w, "post_media_view", "fb_reels_total_plays")
        out = {"aufrufe" if fmt == "reel" else "impressionen": kontakt, "reichweite": _w(w, "post_total_media_view_unique"),
               "likes": _w(w, "post_activity_by_action_type_like", "post_reactions_by_type_total_like",
                           "post_video_likes_by_reaction_type_reaction_like"),
               "kommentare": _w(w, "post_activity_by_action_type_comment"), "geteilt": _w(w, "post_activity_by_action_type_share")}
        if fmt == "reel" and _w(w, "post_video_avg_time_watched") is not None:
            out["wiedergabe_s"] = round(w["post_video_avg_time_watched"] / 1000)
    return {k: v for k, v in out.items() if v is not None}


def posting_vorschlag(meta: MetaZahlen, link: str, fmt: str, datum: str, messpunkt: int = 7) -> dict | None:
    """Vorschlag fuer ein Kunden-Posting: der gesicherte Stand des Beitrags zum Messpunkt (7 Tage: letzter Stand bis
    Tag 7, sonst der erste danach; 30 Tage: Endstand mit 28-30 Tagen; Story: letzter Stand). None ohne passenden Beitrag."""
    k = link_schluessel(link)
    if not k or not datum:
        return None
    treffer = [e for e in meta.staende() if k in _schluessel_von(e)]
    if not treffer:
        return None
    ziel = (date.fromisoformat(str(datum)[:10]) + timedelta(days=int(messpunkt))).isoformat()
    stand = lambda e: str(e.get("stand_am") or e.get("ts") or "")[:10]
    if treffer[-1].get("typ") == "story":
        e = treffer[-1]
    elif messpunkt == 30:
        lang = [e for e in treffer if (date.fromisoformat(str(datum)[:10]) + timedelta(days=28)).isoformat() <= stand(e) <= ziel]
        if not lang:
            return None
        e = lang[-1]
    else:
        vorher = [e for e in treffer if stand(e) <= ziel]
        e = vorher[-1] if vorher else treffer[0]
    werte = posting_werte(e, fmt)
    if not werte:
        return None
    return {"werte": werte, "stand_am": stand(e), "plattform": e.get("plattform"), "beitrag": str(e.get("id")),
            "messpunkt": messpunkt, "hinweis": f"Zahlen von Meta (Stand {stand(e)}) -- bitte pruefen und bestaetigen."}


def engagement_rate(letzte: dict, follower: dict, heute: date) -> dict:
    """Engagement-Rate wie ueblich: Interaktionen je Beitrag / Follower, Mittel ueber die Beitraege der letzten 30 Tage
    (ohne Stories, ohne Beitraege von heute/gestern -- deren Anfangsstand wuerde die Rate druecken).
    `letzte` = {(plattform, id): neuester Beitrags-Stand}, `follower` = {plattform: Follower}."""
    ab30, bis2 = (heute - timedelta(days=30)).isoformat(), (heute - timedelta(days=2)).isoformat()
    engagement, summe_i, summe_n = {}, 0, 0.0
    for p in ("instagram", "facebook", "youtube"):      # YouTube seit 2026-12-08 (CEO: ER je Kanal + gesamt)
        fol = follower.get(p)
        bs = [e for (pl, _), e in letzte.items() if pl == p and ab30 <= str(e.get("datum", "")) <= bis2]
        inter = [_interaktionen(e) for e in bs]
        inter = [i for i in inter if i is not None]
        if fol and inter:
            engagement[p] = {"rate": round(sum(inter) / len(inter) / fol * 100, 2), "beitraege": len(inter)}
            summe_i += sum(inter)
            summe_n += len(inter) * fol
    if summe_n:
        engagement["gesamt"] = round(summe_i / summe_n * 100, 2)
    return engagement


def engagement_am(meta: "MetaZahlen", tag: date) -> dict:
    """SOCIAL_ZAHLEN_NETZ N3: Engagement-Rate eines vergangenen Tages aus den gesicherten Rohdaten nachrechnen -- so, wie
    sie an jenem Tag auf der Startseite stand: Beitrags-Staende bis Ende des Tages, Follower-Stand dieses Tages (Instagram:
    letzter Profil-Stand bis zum Tag, Facebook: letzter Tageswert vor dem Tag). -> Werte wie `engagement_sichern` oder {}."""
    t = tag.isoformat()
    letzte: dict[tuple, dict] = {}
    for e in meta.staende():
        if e.get("typ") == "beitrag" and str(e.get("stand_am") or e.get("ts") or "")[:10] <= t:
            letzte[(e.get("plattform"), str(e.get("id")))] = e
    ig = [w.get("follower") for d, w in meta.tage("instagram", "stand").items() if d <= t and w.get("follower")]
    fb = [w["follower"] for d, w in meta.tage("facebook").items() if d < t and isinstance(w.get("follower"), (int, float))]
    yt = youtube_follower_verlauf(meta, "").get(t)     # Abonnenten des Tages (vom Stand zurueckgerechnet)
    e = engagement_rate(letzte, {"instagram": ig[-1] if ig else None, "facebook": fb[-1] if fb else None, "youtube": yt}, tag)
    if not e:
        return {}
    werte = {"gesamt": e.get("gesamt")}
    for p in ("instagram", "facebook", "youtube"):
        if p in e:
            werte[p], werte[p + "_beitraege"] = e[p]["rate"], e[p]["beitraege"]
    return {k: v for k, v in werte.items() if v is not None}


def dashboard(meta: MetaZahlen, heute: date | None = None) -> dict:
    """META_ZAHLEN MZ7: Social-Media-Dashboard auf der Bereichs-Startseite -- letzte 7 ganze Tage gegen die 7 davor,
    Aufrufe je Tag (28 Tage) je Plattform, Follower-Stand, bester Beitrag der Woche, Einnahmen-Schaetzung im Monat."""
    heute = heute or date.today()
    tage = {p: meta.tage(p) for p in ("facebook", "instagram", "youtube")}      # SOCIAL_ZAHLEN_NETZ: YouTube (CEO 2026-12-08)
    for w in tage["youtube"].values():                  # YouTube-Interaktionen wie bei Meta: Likes + Kommentare + Shares
        teile = [w.get(k) for k in ("likes", "kommentare", "shares") if isinstance(w.get(k), (int, float))]
        if teile and "interaktionen" not in w:
            w["interaktionen"] = int(sum(teile))
    gestern = heute - timedelta(days=1)
    fenster = lambda ab, n: {(ab - timedelta(days=i)).isoformat() for i in range(n)}
    # YouTube liefert mit 2-3 Tagen Verzug -> eigenes 7-Tage-Fenster bis zum letzten gelieferten Tag (sonst fehlen Tage)
    ende = {p: gestern for p in tage}
    if tage["youtube"]:
        ende["youtube"] = min(gestern, date.fromisoformat(max(tage["youtube"])))

    def summe(p: str, tage_menge: set, k: str):
        werte = [w.get(k) for d, w in tage[p].items() if d in tage_menge and isinstance(w.get(k), (int, float))]
        return int(sum(werte)) if werte else None

    woche = {}
    for p in tage:
        jetzt7, vor7 = fenster(ende[p], 7), fenster(ende[p] - timedelta(days=7), 7)
        x = {"bis": ende[p].isoformat()}
        for k in ("aufrufe", "interaktionen"):
            x[k], x[k + "_vorher"] = summe(p, jetzt7, k), summe(p, vor7, k)
        f, u = summe(p, jetzt7, "follows"), summe(p, jetzt7, "unfollows")
        x["follower_netto"] = f - u if f is not None and u is not None else None
        x["tage"] = len([d for d in tage[p] if d in jetzt7])
        woche[p] = x
    reihe = []
    for i in range(27, -1, -1):
        d = (gestern - timedelta(days=i)).isoformat()
        reihe.append({"datum": d, **{p: (tage[p].get(d) or {}).get("aufrufe") for p in tage}})
    fb_f = [w["follower"] for _, w in sorted(tage["facebook"].items()) if isinstance(w.get("follower"), (int, float))]
    ig_stand = meta.tage("instagram", "stand")
    yt_stand = meta.tage("youtube", "stand")
    follower = {"facebook": int(fb_f[-1]) if fb_f else None,
                "instagram": int((list(ig_stand.values()) or [{}])[-1].get("follower") or 0) or None,
                "youtube": int((list(yt_stand.values()) or [{}])[-1].get("follower") or 0) or None}   # Abonnenten
    ab7 = (heute - timedelta(days=7)).isoformat()
    letzte: dict[tuple, dict] = {(e["plattform"], str(e.get("id"))): e for e in meta.letzte_ereignisse().values()
                                 if e.get("typ") == "beitrag"}
    kandidaten = [e for e in letzte.values() if str(e.get("datum", "")) >= ab7]
    beste = max(kandidaten, key=_aufrufe) if kandidaten else None
    engagement = engagement_rate(letzte, follower, heute)
    monat, vormonat = heute.strftime("%Y-%m"), (heute.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    ein = meta.tage("facebook", "einnahmen")
    usd = lambda m: round(sum(float(w.get("summe") or 0) for d, w in ein.items() if d.startswith(m)) * 100)
    return {"stand": max([d for p in tage for d in tage[p]] or [""]), "woche": woche, "reihe": reihe, "follower": follower,
            "engagement": engagement,
            "bester": ({"plattform": beste["plattform"], "id": str(beste.get("id", "")), "format": beste.get("format", ""),
                        "datum": beste.get("datum", ""),
                        "aufrufe": _aufrufe(beste), "link": beste.get("link", "")} if beste else None),
            "einnahmen": {"monat": monat, "usd_cent": usd(monat), "tage": len([d for d in ein if d.startswith(monat)]),
                          "vormonat": vormonat, "vormonat_usd_cent": usd(vormonat)}}


def beitrag_verlauf(meta: "MetaZahlen", plattform: str, mid: str) -> dict:
    """Alle gesicherten Staende eines Beitrags/Reels/einer Story in zeitlicher Reihenfolge (nichts wird ueberschrieben;
    gleiche Zahlen werden nicht doppelt gespeichert -> zwischen zwei Staenden gilt der fruehere) -- Grundlage fuer
    Diagramme je Posting."""
    staende = meta.staende(plattform, mid)
    if not staende:
        return {}
    k = staende[-1]
    return {"plattform": plattform, "id": str(mid), "format": k.get("format", ""), "datum": k.get("datum", ""),
            "link": next((e["link"] for e in reversed(staende) if e.get("link")), ""),
            "zeit": next((e["zeit"] for e in reversed(staende) if e.get("zeit")), ""),
            "staende": [{"stand_am": e.get("stand_am") or str(e.get("ts", ""))[:10], "ts": e.get("ts", ""),
                         "alter_stunden": _alter_stunden(e), "werte": e.get("werte") or {},
                         **{x: e[x] for x in ("interaktionen", "er_follower", "er_reichweite") if x in e}} for e in staende]}


def _alter_stunden(e: dict):
    """Alter des Inhalts zum Zeitpunkt des Stands in Stunden (Sicherung UTC minus Veroeffentlichung UTC)."""
    try:
        if not e.get("zeit"):
            return None
        stand = _zp(e.get("ts_utc") or e.get("ts"))
        return round((stand - _zp(e["zeit"])).total_seconds() / 3600, 1)
    except (ValueError, TypeError):
        return None


def dashboard_ausbau(meta: "MetaZahlen", heute: date | None = None, *, rw=None) -> dict:
    """META_ZAHLEN MZ9: Bausteine 1, 2, 3, 5, 6 fuer die Startseite Social-Media.
    1 Neue Leute: Anteil Nicht-Follower an Aufrufen (Instagram, Facebook) und Reichweite (Instagram) je Woche (8 Wochen).
    2 Format-Mix: Aufrufe und Interaktionen je Format, letzte 7 Tage (Instagram aus den Konto-Werten, Facebook aus den
      Beitraegen der letzten 28 Tage).
    3 Qualitaet: Likes, Shares, Saves, Interaktionen je 1.000 erreichte Konten (Instagram) bzw. Interaktionen je 1.000
      Zuschauer (Facebook), letzte 7 Tage gegen den Schnitt der 4 Wochen davor (Tagessummen, gleiche Methode).
    5 Geld je 1.000 Aufrufe (Facebook, Meta-Schaetzung USD) je Monat, 6 Monate.
    6 Wachstum: Follower je Tag (90 Tage) und Netto-Zuwachs je Woche (12 Wochen)."""
    heute = heute or date.today()
    gestern = heute - timedelta(days=1)
    tage = {p: meta.tage(p) for p in ("facebook", "instagram")}

    def summe(p, ab: date, bis: date, k: str):
        werte = [w.get(k) for d, w in tage[p].items() if ab.isoformat() <= d <= bis.isoformat()
                 and isinstance(w.get(k), (int, float))]
        return sum(werte) if werte else None

    def anteil(p, ab, bis, k):
        n, f = summe(p, ab, bis, f"{k}_nichtfollower"), summe(p, ab, bis, f"{k}_follower")
        return round(n * 100 / (n + f), 1) if n is not None and f is not None and (n + f) else None

    fenster = meta.tage("instagram", "fenster7")       # Metas eigene 7-Tage-Werte (je Nacht), sonst Tagessummen

    def f7(bis: date):
        return fenster.get(bis.isoformat()) or fenster.get((bis - timedelta(days=1)).isoformat())

    def f7_anteil(bis, k):
        w = f7(bis) or {}
        n, f = w.get(f"{k}_nichtfollower"), w.get(f"{k}_follower")
        return round(n * 100 / (n + f), 1) if isinstance(n, (int, float)) and isinstance(f, (int, float)) and (n + f) else None

    # 1 Neue Leute
    neue = {"wochen": [], "quelle_instagram": "meta_7_tage" if fenster else "tagessummen"}
    for i in range(7, -1, -1):
        bis = gestern - timedelta(days=7 * i)
        ab = bis - timedelta(days=6)
        neue["wochen"].append({"bis": bis.isoformat(),
                               "instagram_aufrufe": f7_anteil(bis, "aufrufe") if fenster else anteil("instagram", ab, bis, "aufrufe"),
                               "instagram_reichweite": f7_anteil(bis, "reichweite") if fenster else anteil("instagram", ab, bis, "reichweite"),
                               "facebook_aufrufe": anteil("facebook", ab, bis, "aufrufe")})
    neue["aktuell"], neue["vorwoche"] = neue["wochen"][-1], neue["wochen"][-2]
    # 2 Format-Mix
    ab7 = gestern - timedelta(days=6)
    ig_mix = {f: {"aufrufe": summe("instagram", ab7, gestern, f"aufrufe_{f}"),
                  "interaktionen": summe("instagram", ab7, gestern, f"interaktionen_{f}")} for f in IG_FORMATE.values()}
    fb_mix: dict[str, dict] = {}
    gruppen = {"REEL": "reel", "added_photos": "foto", "added_video": "video", "shared_story": "geteilt", "mobile_status_update": "text"}
    for e in meta.letzte_ereignisse().values():
        if e.get("plattform") == "facebook" and e.get("typ") == "beitrag" and str(e.get("datum", "")) >= (heute - timedelta(days=28)).isoformat():
            g = gruppen.get(e.get("format"), "sonstige")
            x = fb_mix.setdefault(g, {"aufrufe": 0, "interaktionen": 0, "beitraege": 0})
            x["aufrufe"] += _aufrufe(e)
            x["interaktionen"] += _interaktionen(e) or 0
            x["beitraege"] += 1
    # 3 Qualitaet je 1.000 Erreichte
    def je1000(p, ab, bis, oben, unten):
        o, u = summe(p, ab, bis, oben), summe(p, ab, bis, unten)
        return round(o * 1000 / u, 1) if o is not None and u else None
    vor_ab, vor_bis = gestern - timedelta(days=34), gestern - timedelta(days=7)
    qualitaet = {}
    for p, nenner, zaehler in (("instagram", "reichweite", ("likes", "shares", "saves", "interaktionen")),
                               ("facebook", "zuschauer", ("interaktionen",))):
        qualitaet[p] = {k: {"jetzt": je1000(p, ab7, gestern, k, nenner),
                            "schnitt": je1000(p, vor_ab, vor_bis, k, nenner)} for k in zaehler}
    if fenster and f7(gestern):                         # Instagram je 1.000 verschiedene erreichte Konten (wie die App)
        def q7(bis, k):
            w = f7(bis) or {}
            return round(w[k] * 1000 / w["reichweite"], 1) if isinstance(w.get(k), (int, float)) and w.get("reichweite") else None
        for k in ("likes", "shares", "saves", "interaktionen"):
            alt = [x for x in (q7(gestern - timedelta(days=7 * i), k) for i in range(1, 5)) if x is not None]
            qualitaet["instagram"][k] = {"jetzt": q7(gestern, k), "schnitt": round(sum(alt) / len(alt), 1) if alt else None}
        qualitaet["quelle_instagram"] = "meta_7_tage"
    # 5 Geld je 1.000 Aufrufe
    ein = meta.tage("facebook", "einnahmen")
    rpm = []
    for i in range(5, -1, -1):
        m = (heute.replace(day=1) - timedelta(days=1)).replace(day=1) if i else heute.replace(day=1)
        for _ in range(i - 1 if i else 0):
            m = (m - timedelta(days=1)).replace(day=1)
        mon = m.strftime("%Y-%m")
        usd = sum(float(w.get("summe") or 0) for d, w in ein.items() if d.startswith(mon))
        aufr = sum(w.get("aufrufe") or 0 for d, w in tage["facebook"].items() if d.startswith(mon) and d in ein)
        rpm.append({"monat": mon, "usd_cent": round(usd * 100), "aufrufe": aufr,
                    "je_1000_usd_cent": round(usd * 100 * 1000 / aufr, 1) if aufr and usd else None})
    # 6 Wachstum
    ab90 = (heute - timedelta(days=90)).isoformat()
    fb_f = {d: w["follower"] for d, w in tage["facebook"].items() if d >= ab90 and isinstance(w.get("follower"), (int, float))}
    ig_f = {d: w["follower"] for d, w in meta.tage("instagram", "stand").items() if d >= ab90 and w.get("follower")}
    yt_f = youtube_follower_verlauf(meta, ab90)
    netto = []
    wochen = rw.wochen() if rw is not None else {}
    for i in range(12, 0, -1):
        m = (heute - timedelta(days=heute.weekday() + 7 * i)).isoformat()
        netto.append({"woche": m, **{p: ((wochen.get(p) or {}).get(m) or {}).get("werte", {}).get("follower_neu")
                                     for p in ("facebook", "instagram", "youtube")}})
    return {"neue_leute": neue, "format_mix": {"instagram": ig_mix, "facebook": fb_mix}, "qualitaet": qualitaet,
            "geld_je_1000": rpm, "wachstum": {"facebook": fb_f, "instagram": ig_f, "youtube": yt_f, "netto_je_woche": netto}}


def youtube_follower_verlauf(meta: "MetaZahlen", ab: str) -> dict[str, int]:
    """Abonnenten je Tag fuer YouTube: vom letzten gesicherten Stand aus mit den exakten Tageswerten (gewonnen - verloren)
    zurueckgerechnet -- der Stand selbst wird erst seit 2026-12-08 gesichert. Tage im YouTube-Verzug zaehlen als 0."""
    st = meta.tage("youtube", "stand")
    if not st:
        return {}
    anker_tag = max(st)
    laufend = st[anker_tag].get("follower")
    if not isinstance(laufend, (int, float)):
        return {}
    out = {anker_tag: int(laufend)}
    for d, w in sorted(meta.tage("youtube").items(), reverse=True):
        if d >= anker_tag:
            continue
        if d < ab:
            break
        out[d] = int(laufend)                           # Stand am Ende von d
        laufend -= int(w.get("follows") or 0) - int(w.get("unfollows") or 0)
    return dict(sorted(out.items()))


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
