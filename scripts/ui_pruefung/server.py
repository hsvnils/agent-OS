"""UI-Pruefung (UI_FEINSCHLIFF F0): kleiner Testserver fuer LUNA-OS ohne Backend.

Liefert `index-v2.html` und die statischen Dateien aus dem Repo, beantwortet `/api/...` aus einer zuvor lesend geholten
Datendatei (`daten_holen.py`) und baut das Messskript (`audit.js`) ein. `/rahmen?...` zeigt die Seite in einem 402 px breiten
Rahmen (iPhone 17 Pro), weil der Browser ohne Fenster nicht schmaler als ~500 px wird.

Start:  python3 scripts/ui_pruefung/server.py   (Port 8898, nur 127.0.0.1; UI_PRUEFUNG_STATIC=<Ordner> fuer einen Vorher-Stand)
Parameter je Seite: ?seite=<id>[:<reiter>] &js=<Code> &theme=dark &stil=jarvis &mess=1 (Messwerte als <pre id="MESS">)
"""
import http.server
import json
import os
import pathlib
import urllib.parse

HIER = pathlib.Path(__file__).resolve().parent
STATIC = pathlib.Path(os.environ.get("UI_PRUEFUNG_STATIC", HIER.parents[1] / "orchestrator" / "channels" / "web" / "static")).resolve()   # fuer Vorher-Laeufe: Kopie von main
DATEN_ORDNER = pathlib.Path(os.environ.get("UI_PRUEFUNG_DATEN", pathlib.Path.home() / ".cache" / "luna-ui-pruefung"))
AUDIT = (HIER / "audit.js").read_text(encoding="utf-8")
INJ = ("<script>(function(){var q=new URLSearchParams(location.search);try{localStorage.setItem('luna-v2-stil',q.get('stil')||'glas');"
       "localStorage.setItem('luna-v2-theme',q.get('theme')||'light');}catch(e){}\n"
       "window.__fehler=[];window.addEventListener('error',function(e){window.__fehler.push(String(e.message));});"
       "window.addEventListener('unhandledrejection',function(e){window.__fehler.push(String(e.reason));});\n"
       "window.addEventListener('load',function(){var z=q.get('seite');if(z)setTimeout(function(){try{var t=z.split(':');go(t[0],t[1])}"
       "catch(e){window.__fehler.push('GO '+e)}},900);\n"
       "if(q.get('js'))setTimeout(function(){try{eval(q.get('js'))}catch(e){window.__fehler.push('JS '+e)}},2600);\n"
       "if(q.get('mess'))setTimeout(function(){var pre=document.createElement('pre');pre.id='MESS';"
       "try{pre.textContent=JSON.stringify(window.__audit())}catch(e){pre.textContent=JSON.stringify({ausfall:String(e)})}"
       "(window.parent!==window?parent.document.body:document.body).appendChild(pre);},6500);});})();</script>\n<script>"
       + AUDIT + "</script>")
ME = {"username": "ceo", "display_name": "Nils", "role": "owner", "apps": None, "avatar_enabled": True}
TYPEN = {"js": "text/javascript", "css": "text/css", "png": "image/png", "html": "text/html", "svg": "image/svg+xml",
         "jpg": "image/jpeg", "webmanifest": "application/json"}


def daten():
    f = DATEN_ORDNER / "daten.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


DATEN = daten()


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype):
        b = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")             # immer der aktuelle Stand, nie aus dem Browser-Zwischenspeicher
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        p = u.path
        if p == "/":
            h = (STATIC / "index-v2.html").read_text("utf-8").replace("<head>", "<head>" + INJ, 1)
            return self._send(200, h, "text/html; charset=utf-8")
        if p.startswith("/static/"):
            f = (STATIC / p[len("/static/"):]).resolve()
            if f.is_file() and STATIC in f.parents:
                return self._send(200, f.read_bytes(), TYPEN.get(f.suffix[1:], "application/octet-stream"))
            return self._send(404, "", "text/plain")
        if p == "/api/me":
            return self._send(200, json.dumps(ME), "application/json")
        if p == "/rahmen":
            q = urllib.parse.parse_qs(u.query)
            h = q.pop("h", ["874"])[0]
            src = "/?" + urllib.parse.urlencode({k: v[0] for k, v in q.items()}).replace("&", "&amp;").replace('"', "%22")
            return self._send(200, f'<html><body style="margin:0;background:#000"><iframe src="{src}" '
                                   f'style="width:402px;height:{int(h)}px;border:0;display:block"></iframe></body></html>', "text/html")
        for k in (self.path, p):
            if k in DATEN:
                return self._send(200, json.dumps(DATEN[k]), "application/json")
        if p.startswith("/api/"):
            with open(DATEN_ORDNER / "fehlt.txt", "a", encoding="utf-8") as f:
                f.write(self.path + "\n")
        return self._send(200, "{}", "application/json")

    def do_POST(self):
        return self._send(200, json.dumps({"ok": True}), "application/json")   # nichts wird gespeichert


if __name__ == "__main__":
    DATEN_ORDNER.mkdir(parents=True, exist_ok=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", 8898), H).serve_forever()
