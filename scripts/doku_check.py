#!/usr/bin/env python3
"""Doku-Check: prueft, dass Doku und Code nicht auseinanderlaufen (AGENTS.md 6, governance/roadmap-workflow.md).

Prueft:
  1. Roadmaps  -- jede `<THEMA>_ROADMAP.md` im Root steht im Roadmap-Verzeichnis von `ROADMAP.md`;
                  neue (nicht Bestand) haben den Pflicht-Header mit gueltigem Status.
  2. Hosts     -- jeder externe Host im Code steht in `docs/datenfluesse.md` (oder ist dort ignoriert), und
                  jeder dort gefuehrte Host kommt im Code noch vor.
  3. Tabellen  -- dasselbe fuer Supabase-Tabellen.
  4. Speicher  -- dasselbe fuer lokale JSON/JSONL-Stores unter ROOT.
  5. Schutz    -- jeder Speicher ist vom Deploy ausgenommen (`deploy/sync-to-nas.sh`) und wird gesichert
                  (`deploy/backup-from-nas.sh`) oder steht bewusst im Block ```doku-check:ohne-backup```.
  6. Changelog -- jeder Eintrag in `projekt_changelog.md` hat das Pflichtformat (AGENTS.md 3.2: Kopf
                  `## [JJJJ-MM-TT HH:MM] — Akteur`, Was/Warum/Betroffen mit Inhalt), liegt nicht in der Zukunft
                  (BF-09: geschaetzte Uhrzeiten) und steht ab `CHANGELOG_REIHENFOLGE_AB` neueste zuerst.
  7. Anbieter  -- jeder Zugangs-Schluessel im Code (`…_API_KEY`, `…_TOKEN`, `…_SECRET` …) gehoert zu einem Anbieter
                  in `orchestrator/governance/dienste_register.py` (Seite „Anbieter & Datenquellen“), und jeder
                  dort gefuehrte Schluessel kommt im Code noch vor (VORSCHLAGSPAUSE_ANBIETER P2).
  8. Sammel    -- in `SAMMEL_*_ROADMAP.md` existiert jede genannte Quell-Roadmap; ein erledigter Punkt (✅) mit
                  Abschluss „schliesst“ verlangt, dass die Quell-Roadmap abgeschlossen ist (CEO 2026-12-07).

Zusaetzlich (nur Hinweis, kein Fehler): Roadmaps, die seit mehr als `LIEGEN_TAGE` Tagen „in Umsetzung“ oder „geplant“
stehen, ohne dass ihr `Stand` fortgeschrieben wurde -- dort wartet meist eine Abnahme oder Beobachtung, die niemand mehr
ansieht (Aufraeumen 2026-11-15). `--liegengeblieben` gibt nur diese Liste aus.

Die Soll-Listen stehen maschinenlesbar in `docs/datenfluesse.md` in Codebloecken ```doku-check:<name>```.

Aufruf:  python3 scripts/doku_check.py          -> Bericht, Exit 1 bei Abweichung
         python3 scripts/doku_check.py --liste  -> nur gefundene Ist-Mengen ausgeben (zum Nachtragen)
Rein lesend, ohne Netz, ohne Abhaengigkeiten ausser der Standardbibliothek.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOKU = ROOT / "docs" / "datenfluesse.md"

# Code, der gescannt wird (Tests, Vendor-Code und Umgebungen nicht).
SCAN_DIRS = ["orchestrator", "cutter", "deploy", "runner", "reel_freigabe", "mac", "scripts"]
SCAN_ENDUNGEN = {".py", ".sh", ".js", ".swift", ".yml", ".yaml", ".plist"}
SKIP_TEILE = {"tests", "vendor", ".venv", "node_modules", "__pycache__", ".worktrees"}

# Roadmaps, die vor dem Workflow entstanden sind (governance/roadmap-workflow.md, Abschnitt „Bestand").
ROADMAP_BESTAND = {"INVESTMENT_ROADMAP.md", "HCC_INTEGRATION_ROADMAP.md"}
ROADMAP_HEADER = ["Status", "Stand", "Arbeitsbranch", "Basiscommit", "Naechster Schritt", "Hinweis"]
ROADMAP_STATUS = {"geplant", "in Umsetzung", "abgeschlossen", "verworfen"}

RE_HOST = re.compile(r"https?://([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})")
RE_TABELLE = re.compile(
    r"""(?:\.(?:select|insert|upsert|update|delete)\(\s*|ContentStore\([^,()]+,\s*|TABELLE\s*=\s*)["']([a-z][a-z0-9_]+)["']""")
RE_SPEICHER = re.compile(r"""ROOT\s*/\s*["']([a-z_]+)["']\s*/\s*["']([^"']+\.jsonl?)["']""")
RE_BLOCK = re.compile(r"```doku-check:([a-z-]+)\n(.*?)```", re.S)

CHANGELOG = ROOT / "projekt_changelog.md"
RE_CL_KOPF = re.compile(r"^## \[(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})\] — (\S.*)$")
CL_FELDER = ("Was", "Warum", "Betroffen")
# Aeltere Eintraege haben geschaetzte Uhrzeiten (BF-09, 5 Reihenfolge-Abweichungen bis 2026-09-28) -- die Historie wird
# nicht umgeschrieben; die Reihenfolge gilt ab diesem Datum (BETRIEB_ROADMAP Etappe 2).
CHANGELOG_REIHENFOLGE_AB = "2026-09-29"
CL_TOLERANZ_MIN = 10          # so viele Minuten „in der Zukunft“ sind noch Uhr-Toleranz


def _code_dateien():
    for d in SCAN_DIRS:
        basis = ROOT / d
        if not basis.is_dir():
            continue
        for p in basis.rglob("*"):
            if p.is_file() and p.suffix in SCAN_ENDUNGEN and not (SKIP_TEILE & set(p.relative_to(ROOT).parts)):
                yield p


def ist_mengen() -> dict[str, dict[str, set[str]]]:
    """Gefundene Hosts/Tabellen/Speicher -> {name: {datei, ...}} (Fundstellen fuer den Bericht)."""
    funde: dict[str, dict[str, set[str]]] = {"hosts": {}, "tabellen": {}, "speicher": {}}
    for p in _code_dateien():
        rel = str(p.relative_to(ROOT))
        text = p.read_text(encoding="utf-8", errors="replace")
        for h in RE_HOST.findall(text):
            funde["hosts"].setdefault(h.lower(), set()).add(rel)
        if p.suffix == ".py":
            for t in RE_TABELLE.findall(text):
                funde["tabellen"].setdefault(t, set()).add(rel)
            for a, b in RE_SPEICHER.findall(text):
                funde["speicher"].setdefault(f"{a}/{b}", set()).add(rel)
    # Investment-Loop fuehrt seine Supabase-Tabellen als Tupel TABELLEN (nicht investment/store.py -- dort
    # sind TABELLEN nur Event-Typen im JSONL-Log).
    loop = ROOT / "orchestrator" / "investment" / "loop_store.py"
    if loop.exists():
        for node in ast.walk(ast.parse(loop.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "TABELLEN" for t in node.targets):
                for elt in getattr(node.value, "elts", []):
                    if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                        funde["tabellen"].setdefault(elt.value, set()).add(str(loop.relative_to(ROOT)))
    return funde


def soll_mengen(text: str) -> dict[str, set[str]]:
    bloecke: dict[str, set[str]] = {}
    for name, inhalt in RE_BLOCK.findall(text):
        eintraege = set()
        for zeile in inhalt.splitlines():
            wert = zeile.split("#", 1)[0].strip()
            if wert:
                eintraege.add(wert.lower() if name.startswith("hosts") else wert)
        bloecke[name] = eintraege
    return bloecke


def _ignoriert(host: str, muster: set[str]) -> bool:
    for m in muster:
        if m.startswith("*.") and (host.endswith(m[1:]) or host == m[2:]):
            return True
        if m.endswith(".*") and host.startswith(m[:-1]):
            return True
        if host == m:
            return True
    return False


def pruefe_roadmaps() -> list[str]:
    fehler = []
    master = (ROOT / "ROADMAP.md").read_text(encoding="utf-8")
    for p in sorted(ROOT.glob("*_ROADMAP.md")):
        if p.name not in master:
            fehler.append(f"Roadmap {p.name} fehlt im Roadmap-Verzeichnis von ROADMAP.md")
        if p.name in ROADMAP_BESTAND:
            continue
        kopf = p.read_text(encoding="utf-8").splitlines()[:25]
        felder = {}
        for i, z in enumerate(kopf):
            if i and z.startswith("## "):                     # nur der Kopf bis zur ersten Ueberschrift (Etappen-Status zaehlt nicht)
                break
            m = re.match(r"-\s*([A-Za-z ]+):\s*(.*)", z)
            if m:
                felder[m.group(1).strip()] = m.group(2).strip()
        for f in ROADMAP_HEADER:
            if not felder.get(f):
                fehler.append(f"Roadmap {p.name}: Pflicht-Header-Feld „{f}“ fehlt oder ist leer")
        if felder.get("Status") and felder["Status"] not in ROADMAP_STATUS:
            fehler.append(f"Roadmap {p.name}: Status „{felder['Status']}“ ungueltig ({' | '.join(sorted(ROADMAP_STATUS))})")
    return fehler


def pruefe_datenfluesse() -> list[str]:
    if not DOKU.exists():
        return [f"{DOKU.relative_to(ROOT)} fehlt"]
    soll = soll_mengen(DOKU.read_text(encoding="utf-8"))
    ist = ist_mengen()
    fehler = []
    for name in ("hosts", "tabellen", "speicher"):
        if name not in soll:
            fehler.append(f"docs/datenfluesse.md: Block ```doku-check:{name}``` fehlt")
            continue
        ignoriert = soll.get(f"{name}-ignoriert", set())
        for wert, dateien in sorted(ist[name].items()):
            if wert in soll[name]:
                continue
            if name == "hosts" and _ignoriert(wert, ignoriert):
                continue
            fehler.append(f"{name}: „{wert}“ im Code ({', '.join(sorted(dateien)[:3])}), aber nicht in "
                          f"docs/datenfluesse.md -> dort eintragen (oder unter {name}-ignoriert)")
        for wert in sorted(soll[name] - set(ist[name])):
            fehler.append(f"{name}: „{wert}“ steht in docs/datenfluesse.md, kommt im Code nicht mehr vor "
                          f"-> Doku bereinigen")
    return fehler


def pruefe_speicherschutz() -> list[str]:
    """Live-Speicher ohne Deploy-Schutz oder ohne Backup (seit 2026-09-25 blockierend, BF-03/BF-04)."""
    sync = (ROOT / "deploy" / "sync-to-nas.sh").read_text(encoding="utf-8")
    backup = (ROOT / "deploy" / "backup-from-nas.sh").read_text(encoding="utf-8")
    geschuetzt = set(re.findall(r"--exclude='\./([^'*]+)'", sync))
    gesichert = set(re.findall(r"^\s+([a-z_/.-]+\.jsonl?)\s*$", backup, re.M))
    ohne_backup = soll_mengen(DOKU.read_text(encoding="utf-8")).get("ohne-backup", set()) if DOKU.exists() else set()
    out = []
    for s in sorted(ist_mengen()["speicher"]):
        ordner = s.split("/")[0]
        if s not in geschuetzt and ordner not in geschuetzt:
            out.append(f"Deploy-Schutz fehlt: {s} (sync-to-nas.sh wuerde eine lokale Kopie auf die NAS schieben)")
        if s not in gesichert and s not in ohne_backup:
            out.append(f"kein Backup: {s} -> in deploy/backup-from-nas.sh aufnehmen (nur append-only!) oder "
                       f"bewusst unter ohne-backup in docs/datenfluesse.md eintragen")
    return out


def pruefe_changelog(text: str | None = None, jetzt=None) -> list[str]:
    """Changelog-Pflichtformat, keine Zukunftszeiten, neueste zuerst (ab Stichtag)."""
    from datetime import datetime, timedelta
    if text is None:
        text = CHANGELOG.read_text(encoding="utf-8") if CHANGELOG.exists() else ""
    if "## Eintraege\n" not in text:
        return ["Changelog: Abschnitt „## Eintraege“ fehlt"]
    if jetzt is None:
        try:
            from zoneinfo import ZoneInfo
            jetzt = datetime.now(ZoneInfo("Europe/Berlin")).replace(tzinfo=None)
        except Exception:
            jetzt = datetime.now()
    grenze = jetzt + timedelta(minutes=CL_TOLERANZ_MIN)
    out, vorher = [], None
    for block in re.split(r"(?m)^(?=## )", text.split("## Eintraege\n", 1)[1]):
        if not block.startswith("## "):
            continue
        kopf = block.splitlines()[0]
        m = RE_CL_KOPF.match(kopf)
        if not m:
            out.append(f"Changelog: Kopf nicht im Format „## [JJJJ-MM-TT HH:MM] — Akteur“: {kopf[:70]}")
            continue
        try:
            zeit = datetime.strptime(f"{m.group(1)} {m.group(2)}", "%Y-%m-%d %H:%M")
        except ValueError:
            out.append(f"Changelog: ungueltiges Datum/Uhrzeit: {kopf[:70]}")
            continue
        fehlend = [f for f in CL_FELDER if not re.search(rf"(?m)^- \*\*{f}:\*\*[ \t]*\S", block)]   # Inhalt in derselben Zeile
        if fehlend:
            out.append(f"Changelog {m.group(1)} {m.group(2)}: Feld(er) fehlen oder leer: {', '.join(fehlend)}")
        if zeit > grenze:
            out.append(f"Changelog {m.group(1)} {m.group(2)}: liegt in der Zukunft -- echte Uhrzeit nehmen "
                       f"(TZ=Europe/Berlin date), nicht schaetzen (BF-09)")
        if m.group(1) >= CHANGELOG_REIHENFOLGE_AB and vorher is not None and zeit > vorher[0]:
            out.append(f"Changelog {m.group(1)} {m.group(2)}: steht unter dem aelteren Eintrag {vorher[1]} -- "
                       "neue Eintraege gehoeren nach oben (direkt unter „## Eintraege“)")
        if vorher is None or zeit < vorher[0]:
            vorher = (zeit, f"{m.group(1)} {m.group(2)}")
    return out


REGISTER = ROOT / "orchestrator" / "governance" / "dienste_register.py"
RE_SCHLUESSEL = re.compile(r"[\"']([A-Z][A-Z0-9_]*_(?:API_KEY|API_SECRET|TOKEN|SECRET|KEY|PASSWORT|PASSWORD|"
                           r"CLIENT_ID|CLIENT_SECRET|USER_AGENT|ROLE_KEY|BASE_URL))[\"']")


def register_schluessel() -> set[str]:
    """Schluesselnamen aus ANBIETER/INTERN des Registers -- per AST gelesen (kein Import, keine Abhaengigkeiten)."""
    baum = ast.parse(REGISTER.read_text(encoding="utf-8"))
    out: set[str] = set()
    for knoten in baum.body:
        if isinstance(knoten, ast.Assign) and any(getattr(t, "id", "") in ("ANBIETER", "INTERN") for t in knoten.targets):
            wert = ast.literal_eval(knoten.value)
            for a in (wert if isinstance(wert, list) else [{"schluessel": list(wert)}]):
                out |= set(a.get("schluessel", [])) | set(a.get("zugehoerig", []))
    return out


def pruefe_anbieter() -> list[str]:
    if not REGISTER.exists():
        return [f"{REGISTER.relative_to(ROOT)} fehlt"]
    soll = register_schluessel()
    ist: dict[str, set[str]] = {}
    for p in _code_dateien():
        if p == REGISTER:
            continue
        for k in RE_SCHLUESSEL.findall(p.read_text(encoding="utf-8", errors="replace")):
            ist.setdefault(k, set()).add(str(p.relative_to(ROOT)))
    fehler = [f"Anbieter: Schluessel „{k}“ im Code ({', '.join(sorted(d)[:2])}), aber keinem Anbieter zugeordnet -> "
              f"in orchestrator/governance/dienste_register.py eintragen" for k, d in sorted(ist.items()) if k not in soll]
    fehler += [f"Anbieter: Schluessel „{k}“ steht im Register, kommt im Code nicht mehr vor -> Register bereinigen"
               for k in sorted(soll - set(ist))]
    return fehler


RE_SAMMEL_ZEILE = re.compile(r"^\|\s*S\d+\s*\|")


def _roadmap_status(p: Path) -> str:
    m = re.search(r"^-\s*Status:\s*(.+)$", "\n".join(p.read_text(encoding="utf-8").splitlines()[:25]), re.M)
    return m.group(1).strip() if m else ""


def pruefe_sammel() -> list[str]:
    """Sammel-Roadmaps (`SAMMEL_*_ROADMAP.md`, CEO 2026-12-07): jede Quell-Roadmap existiert; ein erledigter Punkt
    mit Abschluss „schliesst“ verlangt, dass seine Quell-Roadmap abgeschlossen ist."""
    fehler = []
    for p in sorted(ROOT.glob("SAMMEL_*_ROADMAP.md")):
        for z in p.read_text(encoding="utf-8").splitlines():
            if not RE_SAMMEL_ZEILE.match(z):
                continue
            sp = [x.strip() for x in z.strip().strip("|").split("|")]
            if len(sp) < 6:
                fehler.append(f"{p.name}: Zeile {sp[0]} hat nicht 6 Spalten (Nr|Punkt|Wer|Quelle|Abschluss|Stand)")
                continue
            nr, quelle, abschluss, stand = sp[0], sp[3], sp[4].lower(), sp[5]
            for name in re.findall(r"[A-Z0-9_]+_ROADMAP\.md", quelle):
                q = ROOT / name
                if not q.exists():
                    fehler.append(f"{p.name} {nr}: Quell-Roadmap {name} fehlt")
                elif stand.startswith("✅") and abschluss == "schliesst" and _roadmap_status(q) not in ("abgeschlossen", "verworfen"):
                    fehler.append(f"{p.name} {nr}: erledigt und „schliesst“, aber {name} ist noch „{_roadmap_status(q)}“ "
                                  "-> Quell-Roadmap abschliessen")
    return fehler


LIEGEN_TAGE = 14


def liegengeblieben(heute=None) -> list[str]:
    """Roadmaps „in Umsetzung“/„geplant“ mit `Stand` aelter als LIEGEN_TAGE -> Hinweiszeilen (aelteste zuerst)."""
    from datetime import date
    heute = heute or date.today()
    out = []
    for p in sorted(ROOT.glob("*_ROADMAP.md")):
        kopf = "\n".join(p.read_text(encoding="utf-8").splitlines()[:25])
        st = re.search(r"^-\s*Status:\s*(.+)$", kopf, re.M)
        sd = re.search(r"^-\s*Stand:\s*(\d{4}-\d{2}-\d{2})", kopf, re.M)
        nx = re.search(r"^-\s*Naechster Schritt:\s*(.+)$", kopf, re.M)
        if not st or not sd or st.group(1).strip() not in ("in Umsetzung", "geplant"):
            continue
        tage = (heute - date.fromisoformat(sd.group(1))).days
        if tage > LIEGEN_TAGE:
            out.append((sd.group(1), f"{p.name}: seit {tage} Tagen unveraendert -- {(nx.group(1) if nx else '')[:110]}"))
    return [z for _, z in sorted(out)]


def main(argv: list[str]) -> int:
    if "--liegengeblieben" in argv:
        for z in liegengeblieben():
            print(z)
        return 0
    if "--liste" in argv:
        for name, werte in ist_mengen().items():
            print(f"## {name} ({len(werte)})")
            for w, dateien in sorted(werte.items()):
                print(f"{w:45s} # {', '.join(sorted(dateien)[:3])}")
        return 0
    fehler = (pruefe_roadmaps() + pruefe_datenfluesse() + pruefe_speicherschutz() + pruefe_changelog() + pruefe_anbieter()
              + pruefe_sammel())
    if fehler:
        print(f"Doku-Check: {len(fehler)} Abweichung(en)")
        for f in fehler:
            print(f"  - {f}")
        return 1
    print("Doku-Check: ok")
    alt = liegengeblieben()
    if alt:
        print(f"Hinweis: {len(alt)} Roadmap(s) seit ueber {LIEGEN_TAGE} Tagen unveraendert (Abnahme/Beobachtung offen?) -- "
              "`python3 scripts/doku_check.py --liegengeblieben`")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
