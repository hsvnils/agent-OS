"""OFC_NACHRICHTEN N1/N2 (CEO-Go 2026-12-09, E-N1 bis E-N8): Mails von und an Mitglieder am Mitglied speichern.
N2: gesendete Mails (Ordner „Gesendet“, `HsvInsideMail.mails_an`) mit Richtung „raus“, zugeordnet ueber die Empfaenger.

- Quellen: Postfaecher moin@hsvinside.de und nils@hsvinside.de (`HsvInsideMail.mails_von`: erst nur der Absender-Kopf,
  Inhalt nur bei Adresse aus dem LUNA-Verzeichnis -- E-Mail **und** PayPal-Adresse, alle Status: Mitglied, Anfrage, Archiv).
- Speicher `fanclub/nachrichten/log.jsonl` (NAS, nicht im Git, im Backup), je Mail: Postfach, Richtung, Datum, Absender,
  Empfaenger, Betreff, lesbarer Text, Anhaenge, Zuordnung (ein Absender kann zu mehreren Personen gehoeren, z. B. Familie).
- Anhaenge (E-N5): erlaubte Typen bis 10 MB nach `fanclub/nachrichten/anhaenge/<id>/`, sonst nur Name und Groesse.
- Nie doppelt (Message-ID, auch ueber beide Postfaecher). Keine KI, kein Telegram mit Inhalt; nur der CEO sieht die Daten.
- N4 (CEO-Go 2026-12-14): Loeschen mit den Loeschfristen (MP10) -- `vorschau_person`/`loeschen_person`, aufgerufen aus
  `ofc_loeschung` nur nach CEO-Bestaetigung. Mails nur dieser Person samt Anhaengen werden entfernt; teilt sie sich eine
  Mail mit einer anderen Person (z. B. Familie), wird nur die Zuordnung entfernt. Kennung der entfernten Mails
  (`geloescht.jsonl`, nur Pruefsumme der Message-ID) verhindert ein erneutes Einlesen aus dem Postfach.
"""
from __future__ import annotations

import email
import hashlib
import json
import os
import re
import threading
from datetime import datetime, timezone
from email import policy
from email.utils import getaddresses, parsedate_to_datetime
from pathlib import Path

MAX_ANHANG = 10 * 1024 * 1024
ENDUNGEN = {".pdf", ".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".doc", ".docx", ".xls", ".xlsx", ".odt", ".ods", ".txt"}
MAX_NEU = 100                                      # je Lauf und Postfach (der Rueckblick verteilt sich auf mehrere Laeufe)
_LOCK = threading.Lock()


def an(env=None) -> bool:
    """Schalter `OFC_NACHRICHTEN` (Standard an, E-N1); `0` haelt das Einlesen an."""
    return ((env if env is not None else os.environ).get("OFC_NACHRICHTEN") or "1").strip().lower() not in ("0", "nein", "aus", "false")


class NachrichtenStore:
    def __init__(self, fanclub: Path):
        self.dir = Path(fanclub) / "nachrichten"
        self.pfad = self.dir / "log.jsonl"

    def alle(self) -> list[dict]:
        if not self.pfad.exists():
            return []
        return [json.loads(z) for z in self.pfad.read_text(encoding="utf-8").split("\n") if z.strip()]

    def bekannt(self) -> set[str]:
        return {n["message_id"] for n in self.alle() if n.get("message_id")}

    def geloescht(self) -> set[str]:
        """N4: Kennungen (sha1 der Message-ID, 16 Zeichen) geloeschter Mails -- werden nie wieder eingelesen."""
        p = self.dir / "geloescht.jsonl"
        if not p.exists():
            return set()
        return {json.loads(z)["id"] for z in p.read_text(encoding="utf-8").split("\n") if z.strip()}

    def erfassen(self, n: dict) -> None:
        with _LOCK:
            self.dir.mkdir(parents=True, exist_ok=True)
            with self.pfad.open("a", encoding="utf-8") as f:
                f.write(json.dumps(n, ensure_ascii=False) + "\n")

    def anhang_pfad(self, nid: str, name: str) -> Path:
        sauber = re.sub(r"[^A-Za-z0-9._ -]", "_", Path(str(name or "anhang")).name).strip(" .")[:120] or "anhang"
        return self.dir / "anhaenge" / re.sub(r"[^a-f0-9]", "", nid)[:16] / sauber


def adressen_index(st: dict) -> dict[str, list[dict]]:
    """Adresse (klein) -> [{pid, nummer}] aus dem Verzeichnis (E-Mail und PayPal, alle Status)."""
    out: dict = {}
    for pid, p in (st.get("verzeichnis") or {}).items():
        for k in ("email", "paypal"):
            a = str(p.get(k) or "").strip().lower()
            if "@" in a:
                eintrag = {"pid": pid, "nummer": str(p.get("nummer") or "")}
                if eintrag not in out.setdefault(a, []):
                    out[a].append(eintrag)
    return out


def _text(m) -> str:
    from .eingangsbelege import mail_text
    try:
        return mail_text(m.as_bytes())
    except Exception:
        return ""


def zerlegen(roh: bytes) -> dict:
    """Rohmail -> {message_id, datum, von, an, betreff, text, anhaenge: [(name, daten, groesse)]}."""
    m = email.message_from_bytes(roh, policy=policy.default)
    try:
        datum = parsedate_to_datetime(str(m.get("Date") or "")).astimezone(timezone.utc).isoformat(timespec="seconds")
    except Exception:
        datum = ""
    anh = []
    for teil in m.iter_attachments():
        try:
            daten = teil.get_payload(decode=True) or b""
        except Exception:
            daten = b""
        anh.append((teil.get_filename() or "anhang", daten, len(daten)))
    return {"message_id": str(m.get("Message-ID") or "").strip(), "datum": datum,
            "antwort_auf": " ".join(str(m.get("In-Reply-To") or "").split())[:300],
            "von": [a.lower() for _, a in getaddresses([str(m.get("From") or "")]) if a],
            "an": [a.lower() for _, a in getaddresses([str(m.get("To") or ""), str(m.get("Cc") or "")]) if a],
            "betreff": str(m.get("Subject") or "").strip()[:300], "text": _text(m), "anhaenge": anh}


def speichern(ns: NachrichtenStore, roh: bytes, postfach: str, richtung: str, index: dict, *, bekannt: set | None = None) -> dict | None:
    """Eine Mail ablegen. -> gespeicherter Eintrag oder None (ohne Message-ID, schon da oder keiner Person zuzuordnen)."""
    z = zerlegen(roh)
    mid = z["message_id"]
    bekannt = ns.bekannt() if bekannt is None else bekannt
    if not mid or mid in bekannt:
        return None
    nid = hashlib.sha1(mid.encode("utf-8", "replace")).hexdigest()[:16]
    if nid in ns.geloescht():                        # N4: geloeschte Mail nie wieder einlesen
        return None
    seite = z["von"] if richtung == "rein" else z["an"]
    personen = [p for a in seite for p in index.get(a, [])]
    if not personen:
        return None
    anhaenge = []
    for name, daten, groesse in z["anhaenge"]:
        endung = Path(str(name)).suffix.lower()
        gespeichert = ""
        if daten and groesse <= MAX_ANHANG and endung in ENDUNGEN:
            ziel = ns.anhang_pfad(nid, name)
            if not ziel.exists():
                ziel.parent.mkdir(parents=True, exist_ok=True)
                ziel.write_bytes(daten)
            gespeichert = ziel.name
        anhaenge.append({"name": str(name)[:200], "groesse": groesse, "datei": gespeichert})
    n = {"id": nid, "message_id": mid, "postfach": postfach, "richtung": richtung, "datum": z["datum"],
         "von": z["von"], "an": z["an"], "betreff": z["betreff"], "text": z["text"], "anhaenge": anhaenge,
         **({"antwort_auf": z["antwort_auf"]} if z["antwort_auf"] else {}), "personen": personen, "erfasst": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    ns.erfassen(n)
    bekannt.add(mid)
    return n


def lauf(ns: NachrichtenStore, postfaecher: dict, st: dict, *, env=None, max_neu: int = MAX_NEU) -> dict:
    """Im 15-Minuten-Lauf: je Postfach neue Mails von Mitgliedern holen und ablegen. -> {postfach: anzahl}."""
    if not an(env):
        return {"aus": True}
    index = adressen_index(st)
    if not index:
        return {}
    bekannt, out = ns.bekannt(), {}
    for name, pf in postfaecher.items():
        if pf is None or not pf.verfuegbar():
            continue
        try:
            rein = pf.mails_von(set(index), max_neu=max_neu, bekannt=bekannt)
            raus = pf.mails_an(set(index), max_neu=max_neu, bekannt=bekannt | {x["message_id"] for x in rein}) \
                if hasattr(pf, "mails_an") else []                        # N2: Gesendet
        except Exception:
            out[name] = -1
            continue
        out[name] = sum(1 for x in rein if speichern(ns, x["roh"], name, "rein", index, bekannt=bekannt))
        out[name + "_raus"] = sum(1 for x in raus if speichern(ns, x["roh"], name, "raus", index, bekannt=bekannt))
    return out


def stand(ns: NachrichtenStore) -> dict:
    """Nur Zahlen (fuer die Pruefung): je Postfach und Richtung, Personen, Anhaenge, juengste Mail."""
    alle = ns.alle()
    je: dict = {}
    for n in alle:
        k = f"{n.get('postfach')}|{n.get('richtung')}"
        je[k] = je.get(k, 0) + 1
    return {"ok": True, "gesamt": len(alle), "je_postfach": je,
            "personen": len({p["pid"] for n in alle for p in n.get("personen") or []}),
            "anhaenge": sum(len(n.get("anhaenge") or []) for n in alle),
            "anhaenge_gespeichert": sum(1 for n in alle for a in n.get("anhaenge") or [] if a.get("datei")),
            "juengste": max((n.get("datum") or "" for n in alle), default="")}


# -- N3: Anzeige am Mitglied (CEO-Go 2026-12-09) ----------------------------------------------------------------------
NEU_TAGE = 30                                       # „neu“ = Mail von einem Mitglied der letzten 30 Tage, noch nicht angesehen


def _gesehen_pfad(ns: NachrichtenStore) -> Path:
    return ns.dir / "gesehen.jsonl"


def zuletzt_gesehen(ns: NachrichtenStore) -> dict[str, str]:
    p = _gesehen_pfad(ns)
    out: dict = {}
    if p.exists():
        for z in p.read_text(encoding="utf-8").split("\n"):
            if z.strip():
                e = json.loads(z)
                out[e["pid"]] = max(out.get(e["pid"], ""), e["ts"])
    return out


def _bis(bis: str, jetzt: datetime | None) -> str:
    """Zeitpunkt, bis zu dem als gelesen gilt: Stand der Anzeige, nie in der Zukunft; ungueltig/leer = jetzt."""
    nun = (jetzt or datetime.now(timezone.utc)).astimezone(timezone.utc)
    try:
        t = datetime.fromisoformat(str(bis).replace(" ", "+")) if bis else nun       # „+“ kommt aus der Adresse als Leerzeichen
        nun = min(nun, t.astimezone(timezone.utc)) if t.tzinfo else nun
    except ValueError:
        pass
    return nun.isoformat(timespec="seconds")


def gesehen(ns: NachrichtenStore, pid: str, *, bis: str = "", jetzt: datetime | None = None) -> dict:
    """Mails einer Person gelesen (Verlauf geoeffnet oder „✓ Gelesen“) -> gelten nicht mehr als neu."""
    return _gesehen_merken(ns, [str(pid)], _bis(bis, jetzt))


def alle_gesehen(ns: NachrichtenStore, *, bis: str = "", jetzt: datetime | None = None) -> dict:
    """„Alle als gelesen“: jede Person mit neuen Mails. `bis` = Stand der Anzeige, spaeter Eingetroffenes bleibt neu."""
    pids = [pid for pid, x in uebersicht(ns, jetzt=jetzt).items() if x["neu"]]
    return _gesehen_merken(ns, pids, _bis(bis, jetzt))


def _gesehen_merken(ns: NachrichtenStore, pids: list[str], ts: str) -> dict:
    if not pids:
        return {"ok": True, "ts": ts, "personen": 0}
    with _LOCK:
        ns.dir.mkdir(parents=True, exist_ok=True)
        with _gesehen_pfad(ns).open("a", encoding="utf-8") as f:
            for pid in pids:
                f.write(json.dumps({"pid": pid, "ts": ts}) + "\n")
    return {"ok": True, "ts": ts, "personen": len(pids)}


_ANTWORT = re.compile(r"(?i)^\s*(?:(?:re|aw|antw|antwort)\s*(?:\[\d+\])?\s*:\s*)+")
_VORSATZ = re.compile(r"(?i)^\s*(?:(?:re|aw|antw|antwort|fwd?|wg)\s*(?:\[\d+\])?\s*:\s*)+")


def _betreff(s: str) -> str:
    return re.sub(r"\s+", " ", _VORSATZ.sub("", str(s or ""))).strip().lower()


class Antworten:
    """CEO 2026-12-18: Mail eines Mitglieds mit gespeicherter Antwort ist nicht mehr „neu“. Antwort = gesendete Mail, die sich auf die
    Message-ID bezieht (In-Reply-To) **oder** „Re:/AW:“ mit gleichem Betreff an dieselbe Person, nicht aelter als die Mail. Automatische
    Mails (Tickets, Beitrag, Info) haben beides nicht und zaehlen deshalb nie als Antwort."""

    def __init__(self, alle: list[dict]):
        self.auf, self.betreff = set(), {}
        for n in alle:
            if n.get("richtung") != "raus":
                continue
            self.auf.update((n.get("antwort_auf") or "").split())
            if _ANTWORT.match(n.get("betreff") or "") and _betreff(n["betreff"]):
                for p in n.get("personen") or []:
                    k = (p["pid"], _betreff(n["betreff"]))
                    self.betreff[k] = max(self.betreff.get(k, ""), n.get("datum") or "")

    def hat(self, n: dict, pid: str) -> bool:
        return n.get("message_id") in self.auf or self.betreff.get((pid, _betreff(n.get("betreff"))), "") >= (n.get("datum") or "~")


def _ist_neu(n: dict, pid: str, gesehen_ts: str, grenze: str, antworten: Antworten) -> bool:
    return n.get("richtung") == "rein" and (n.get("datum") or "") >= grenze and (n.get("erfasst") or "") > gesehen_ts \
        and not antworten.hat(n, pid)


def uebersicht(ns: NachrichtenStore, *, jetzt: datetime | None = None) -> dict[str, dict]:
    """pid -> {zahl, neu, letzte} fuer die Mitgliederliste und die Glocke (keine Inhalte)."""
    from datetime import timedelta
    grenze = ((jetzt or datetime.now(timezone.utc)) - timedelta(days=NEU_TAGE)).isoformat(timespec="seconds")
    alle = ns.alle()
    ges, antw, out = zuletzt_gesehen(ns), Antworten(alle), {}
    for n in alle:
        for p in n.get("personen") or []:
            x = out.setdefault(p["pid"], {"zahl": 0, "neu": 0, "letzte": ""})
            x["zahl"] += 1
            x["letzte"] = max(x["letzte"], n.get("datum") or "")
            x["neu"] += _ist_neu(n, p["pid"], ges.get(p["pid"], ""), grenze, antw)
    return out


def person(ns: NachrichtenStore, pid: str, *, jetzt: datetime | None = None) -> dict:
    """Verlauf einer Person, aelteste zuerst; je Mail `neu` und Anhaenge mit Abruf-Adresse (nur gespeicherte)."""
    from datetime import timedelta
    grenze = ((jetzt or datetime.now(timezone.utc)) - timedelta(days=NEU_TAGE)).isoformat(timespec="seconds")
    stand_ts = _bis("", jetzt)                           # vor dem Lesen: was danach eintrifft, bleibt neu
    g, alle, liste = zuletzt_gesehen(ns).get(str(pid), ""), ns.alle(), []
    antw = Antworten(alle)
    for n in alle:
        if not any(p.get("pid") == pid for p in n.get("personen") or []):
            continue
        liste.append({k: n.get(k) for k in ("id", "postfach", "richtung", "datum", "von", "an", "betreff", "text")}
                     | {"neu": _ist_neu(n, pid, g, grenze, antw),
                        "anhaenge": [a | {"url": f"/api/ofc/nachrichten/anhang/{n['id']}/{a['datei']}" if a.get("datei") else ""}
                                     for a in n.get("anhaenge") or []]})
    liste.sort(key=lambda x: x.get("datum") or "")
    return {"ok": True, "pid": pid, "stand": stand_ts, "nachrichten": liste, "zahl": len(liste),
            "rein": sum(1 for x in liste if x["richtung"] == "rein"), "raus": sum(1 for x in liste if x["richtung"] == "raus"),
            "neu": sum(1 for x in liste if x["neu"]), "letzte": liste[-1]["datum"] if liste else ""}


def anhang(ns: NachrichtenStore, nid: str, datei: str) -> Path | None:
    """Gespeicherter Anhang -- nur innerhalb von `anhaenge/<id>/`, sonst None (kein Pfad-Ausbruch)."""
    if not re.fullmatch(r"[a-f0-9]{16}", str(nid or "")):
        return None
    p = ns.anhang_pfad(nid, datei)
    basis = (ns.dir / "anhaenge").resolve()
    try:
        r = p.resolve()
    except OSError:
        return None
    return r if r.is_file() and basis in r.parents and r.name == Path(str(datei)).name else None


def _betrifft(n: dict, pid: str) -> bool:
    return any(p.get("pid") == pid for p in n.get("personen") or [])


def vorschau_person(ns: NachrichtenStore, pid: str) -> dict:
    """N4-Trockenlauf: wie viele Mails/Anhaenge der Person wuerden entfernt, wie viele nur entkoppelt (geteilte Mails)."""
    mails = geteilt = anhaenge = 0
    for n in ns.alle():
        if not _betrifft(n, pid):
            continue
        if all(p.get("pid") == pid for p in n.get("personen") or []):
            mails += 1
            anhaenge += sum(1 for a in n.get("anhaenge") or [] if a.get("datei"))
        else:
            geteilt += 1
    return {"mails": mails, "anhaenge": anhaenge, "geteilt": geteilt}


def loeschen_person(ns: NachrichtenStore, pid: str) -> dict:
    """N4: nach CEO-Bestaetigung (MP10). Eigene Mails + Anhaenge entfernen, geteilte nur entkoppeln, „gesehen“ der Person
    entfernen; Protokoll atomar neu schreiben (unter derselben Sperre wie jedes Erfassen)."""
    import os
    import shutil
    pid = str(pid)
    weg, mails, geteilt, anhaenge = [], 0, 0, 0
    with _LOCK:
        if ns.pfad.exists():
            neu = []
            for n in [json.loads(z) for z in ns.pfad.read_text(encoding="utf-8").split("\n") if z.strip()]:
                if not _betrifft(n, pid):
                    neu.append(n)
                    continue
                rest = [p for p in n.get("personen") or [] if p.get("pid") != pid]
                if rest:
                    neu.append(n | {"personen": rest})
                    geteilt += 1
                else:
                    weg.append(n.get("id") or "")
                    mails += 1
            tmp = ns.pfad.with_name(".log.jsonl.loeschen.tmp")
            tmp.write_text("".join(json.dumps(n, ensure_ascii=False) + "\n" for n in neu), encoding="utf-8")
            os.replace(tmp, ns.pfad)
        for nid in weg:
            if re.fullmatch(r"[a-f0-9]{16}", nid):
                ordner = ns.dir / "anhaenge" / nid
                if ordner.is_dir():
                    anhaenge += sum(1 for f in ordner.iterdir() if f.is_file())
                    shutil.rmtree(ordner, ignore_errors=True)
        if weg:
            with (ns.dir / "geloescht.jsonl").open("a", encoding="utf-8") as f:
                for nid in weg:
                    f.write(json.dumps({"id": nid}) + "\n")
        g = _gesehen_pfad(ns)
        if g.exists():
            zeilen = [z for z in g.read_text(encoding="utf-8").split("\n") if z.strip() and json.loads(z).get("pid") != pid]
            tmp = g.with_name(".gesehen.jsonl.loeschen.tmp")
            tmp.write_text("".join(z + "\n" for z in zeilen), encoding="utf-8")
            os.replace(tmp, g)
    return {"mails": mails, "anhaenge": anhaenge, "geteilt": geteilt}
