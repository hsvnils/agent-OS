"""Website hsvinside.de -- Hochladen per FTPS (HSVINSIDE_WEBSITE_ROADMAP W4, W-E3: „hochladen … machst du!“).

CISO-Auflagen (neue feste Schnittstelle, `AGENTS.md` 5.7):
- nur verschluesselt: explizites FTPS (`ftplib.FTP_TLS`, Steuer- und Datenkanal geschuetzt, Zertifikat geprueft);
- eigener FTP-Benutzer im KAS **nur fuer den Website-Ordner**; Zugangsdaten nur in der `.env` des MACO470
  (`HSVINSIDE_FTP_HOST`, `HSVINSIDE_FTP_USER`, `HSVINSIDE_FTP_PASSWORT`, `HSVINSIDE_FTP_ORDNER`) -- werden nie ausgegeben;
- **Trockenlauf ist Standard**: zeigt neue, geaenderte und ueberfluessige Dateien (Vergleich ueber eine Pruefsummen-Liste
  `.luna-stand.json` im Webordner); hochgeladen wird nur mit `--freigegeben` (nach Freigabe der Fassung durch den CEO);
  geloescht wird nur mit zusaetzlich `--aufraeumen`; nie ausserhalb des Ordners (keine `..`, keine absoluten Pfade);
- jeder Lauf wird protokolliert (Zeit, Art, Dateinamen, Anzahl -- keine Inhalte, keine Zugangsdaten) in
  `strategie/website/hochladen.jsonl` (nicht im Git).

Aufruf: `python3 website/hochladen.py --test` (nur anmelden und zaehlen) · `python3 website/hochladen.py` (Trockenlauf)
· `python3 website/hochladen.py --freigegeben` (hochladen)
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import ssl
import sys
from datetime import datetime, timezone
from ftplib import FTP_TLS, error_perm
from pathlib import Path, PurePosixPath

HIER = Path(__file__).resolve().parent
ROOT = HIER.parent
ENV = ROOT / "orchestrator" / ".env"
PROTOKOLL = ROOT / "strategie" / "website" / "hochladen.jsonl"
STAND = ".luna-stand.json"
SCHLUESSEL = ("HSVINSIDE_FTP_HOST", "HSVINSIDE_FTP_USER", "HSVINSIDE_FTP_PASSWORT", "HSVINSIDE_FTP_ORDNER")


def zugang(env_pfad: Path = ENV) -> dict:
    """Nur die vier FTP-Werte aus der `.env` lesen (nichts ausgeben)."""
    out = {}
    for z in env_pfad.read_text(encoding="utf-8").splitlines():
        k, _, v = z.partition("=")
        if k.strip() in SCHLUESSEL:
            out[k.strip()] = v.strip().strip('"').strip("'")
    fehlt = [k for k in SCHLUESSEL[:3] if not out.get(k)]
    if fehlt:
        raise SystemExit(f"FTP-Zugang unvollstaendig in {env_pfad.name}: fehlt {', '.join(fehlt)}")
    out.setdefault("HSVINSIDE_FTP_ORDNER", "/")
    return out


def _sicher(rel: str) -> str:
    p = PurePosixPath(rel)
    if p.is_absolute() or ".." in p.parts or not rel:
        raise ValueError(f"Pfad nicht erlaubt: {rel}")
    return p.as_posix()


def lokal(dist: Path) -> dict[str, str]:
    """Relativer Pfad -> SHA-256 aller Dateien in `dist` (auch `.htaccess`)."""
    return {_sicher(f.relative_to(dist).as_posix()): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(dist.rglob("*")) if f.is_file()}


def verbinden(z: dict, *, fabrik=None):
    """Explizites FTPS mit geprueftem Zertifikat; Datenkanal geschuetzt (PROT P)."""
    ftp = (fabrik or (lambda: FTP_TLS(context=ssl.create_default_context(), timeout=30)))()
    ftp.connect(z["HSVINSIDE_FTP_HOST"], 21)
    ftp.auth()
    ftp.login(z["HSVINSIDE_FTP_USER"], z["HSVINSIDE_FTP_PASSWORT"])
    ftp.prot_p()
    ordner = z.get("HSVINSIDE_FTP_ORDNER") or "/"
    if ordner != "/":
        ftp.cwd(ordner)
    return ftp


def fern_stand(ftp) -> dict[str, str]:
    """Pruefsummen-Liste des letzten Hochladens (leer, wenn noch nichts da)."""
    puffer = io.BytesIO()
    try:
        ftp.retrbinary(f"RETR {STAND}", puffer.write)
    except error_perm:
        return {}
    try:
        d = json.loads(puffer.getvalue().decode("utf-8"))
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


def plan(lokal_: dict[str, str], fern: dict[str, str]) -> dict:
    neu = sorted(p for p in lokal_ if p not in fern)
    geaendert = sorted(p for p in lokal_ if p in fern and fern[p] != lokal_[p])
    weg = sorted(p for p in fern if p not in lokal_)
    return {"neu": neu, "geaendert": geaendert, "ueberfluessig": weg,
            "gleich": len(lokal_) - len(neu) - len(geaendert)}


def _mkdirs(ftp, rel_dir: str, da: set) -> None:
    teil = ""
    for p in PurePosixPath(rel_dir).parts:
        teil = f"{teil}/{p}" if teil else p
        if teil in da:
            continue
        try:
            ftp.mkd(teil)
        except error_perm:
            pass                                                    # existiert schon
        da.add(teil)


def hochladen(ftp, dist: Path, p: dict, lokal_: dict[str, str], *, aufraeumen: bool = False) -> dict:
    da: set = set()
    for rel in p["neu"] + p["geaendert"]:
        rel = _sicher(rel)
        eltern = PurePosixPath(rel).parent.as_posix()
        if eltern != ".":
            _mkdirs(ftp, eltern, da)
        with (dist / rel).open("rb") as f:
            ftp.storbinary(f"STOR {rel}", f)
    geloescht = 0
    if aufraeumen:
        for rel in p["ueberfluessig"]:
            try:
                ftp.delete(_sicher(rel))
                geloescht += 1
            except error_perm:
                pass
    ftp.storbinary(f"STOR {STAND}", io.BytesIO(json.dumps(lokal_, sort_keys=True).encode()))
    return {"hochgeladen": len(p["neu"]) + len(p["geaendert"]), "geloescht": geloescht}


def protokoll(eintrag: dict) -> None:
    PROTOKOLL.parent.mkdir(parents=True, exist_ok=True)
    with PROTOKOLL.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds")} | eintrag, ensure_ascii=False) + "\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Website hsvinside.de per FTPS hochladen")
    ap.add_argument("--dist", type=Path, default=HIER / "dist")
    ap.add_argument("--test", action="store_true", help="nur anmelden, Ordner zaehlen, nichts aendern")
    ap.add_argument("--freigegeben", action="store_true", help="wirklich hochladen (nach CEO-Freigabe)")
    ap.add_argument("--aufraeumen", action="store_true", help="zusaetzlich ueberfluessige Dateien loeschen")
    a = ap.parse_args(argv)
    z = zugang()
    ftp = verbinden(z)
    try:
        if a.test:
            namen = [n for n in ftp.nlst() if n not in (".", "..")]
            print(f"Verbindung ok (FTPS), Ordner enthaelt {len(namen)} Eintraege, Pruefliste {'da' if STAND in namen else 'noch nicht da'}.")
            protokoll({"art": "test", "eintraege": len(namen)})
            return 0
        lok = lokal(a.dist)
        p = plan(lok, fern_stand(ftp))
        print(f"{'HOCHLADEN' if a.freigegeben else 'Trockenlauf'}: {len(p['neu'])} neu, {len(p['geaendert'])} geaendert, "
              f"{p['gleich']} gleich, {len(p['ueberfluessig'])} ueberfluessig")
        for k in ("neu", "geaendert", "ueberfluessig"):
            for rel in p[k]:
                print(f"  {k:13} {rel}")
        if not a.freigegeben:
            protokoll({"art": "trockenlauf", **{k: len(p[k]) for k in ("neu", "geaendert", "ueberfluessig")}})
            return 0
        r = hochladen(ftp, a.dist, p, lok, aufraeumen=a.aufraeumen)
        protokoll({"art": "hochladen", **r, "dateien": p["neu"] + p["geaendert"]})
        print(f"Fertig: {r['hochgeladen']} Dateien hochgeladen, {r['geloescht']} geloescht.")
        return 0
    finally:
        try:
            ftp.quit()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
