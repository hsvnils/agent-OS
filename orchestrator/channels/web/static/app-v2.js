// LUNA-OS UI-V2 -- helles, dashboard-/sektionsbasiertes UI (opt-in, siehe UI.md Abschnitt 11).
// Einziges Design von LUNA-OS (V1 am 2026-09-29 entfernt, CEO). Deutsch mit echten Umlauten.
"use strict";

/* =========================== Helfer =========================== */
// Abgelaufene/fehlende Anmeldung (401) -> zur Login-Seite, danach zurueck hierher (LUNA_OS_UI_ROADMAP Etappe 2)
let LOGIN_UMLEITUNG = false;
{ const _fetch = window.fetch.bind(window);
  window.fetch = async (...a) => { const r = await _fetch(...a);
    if (r && r.status === 401 && !LOGIN_UMLEITUNG) { LOGIN_UMLEITUNG = true; location.href = "/login?weiter=" + encodeURIComponent(location.pathname || "/"); }
    return r; }; }
const $ = (sel, el = document) => el.querySelector(sel);
const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, c =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const jget = async (u) => { try { const r = await fetch(u); return r.ok ? await r.json() : null; } catch { return null; } };
// Sofort sichtbar (CEO 2026-10-06): jede erfolgreiche Aenderung an /api laedt Glocke und aktuelle Seite neu --
// sofort, wenn kein Fenster offen ist, sonst beim Schliessen. Reine Lese-/Vorschau-Aufrufe zaehlen nicht.
const NUR_LESEN = /\/api\/(nutzung|prefs|chat|tts|sehen|login|logout|passkey)|\/(vorschlag|versandvorschau|vorschau)(\?|$)|konzept-videograf|konzept-ideen|mailentwurf|impressum-suche|\/pruefen$|\/eml$/;
let AENDERUNG_NR = 0, SEITE_NR = 0, AENDERUNG_TIMER = null;   // Zaehler statt Zeit: gleiche Millisekunde waere mehrdeutig
const _fetchOriginal = window.fetch.bind(window);
window.fetch = async (u, opt) => {
  const r = await _fetchOriginal(u, opt);
  try {
    const pfad = typeof u === "string" ? u : (u && u.url) || "", meth = ((opt && opt.method) || "GET").toUpperCase();
    if (meth !== "GET" && pfad.includes("/api/") && !NUR_LESEN.test(pfad) && r.ok) aenderungGemerkt();
  } catch { }
  return r;
};
function aenderungGemerkt() {
  AENDERUNG_NR++;
  clearTimeout(AENDERUNG_TIMER);
  AENDERUNG_TIMER = setTimeout(() => {
    if (typeof glockeAktualisieren === "function") glockeAktualisieren();
    const m = document.getElementById("v2-modal");
    if (!m || m.hidden) seiteAktualisieren();
  }, 450);
}
(function () {                                                    // wann wurde die Seite zuletzt neu gezeichnet?
  const a = document.getElementById("v2-app");
  if (a) new MutationObserver(() => { SEITE_NR = AENDERUNG_NR; }).observe(a, { childList: true });
})();
async function seiteAktualisieren() {
  if (SEITE_NR >= AENDERUNG_NR || !RENDER[AKTIV]) return;        // Seite wurde seit der letzten Aenderung schon neu gezeichnet
  const y = window.scrollY;
  await RENDER[AKTIV]();
  window.scrollTo(0, y);
}
const jpost = async (u, body) => { try { const r = await fetch(u, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) }); return r.ok ? await r.json() : null; } catch { return null; } };
const num = (v, d = 1) => { const n = Number(v); return isFinite(n) ? n.toFixed(d) : "–"; };
const pct = (v) => isFinite(Number(v)) ? Math.round(Number(v) * 100) + " %" : "–";
const geld = (v, cur = "USD") => { const n = Number(v); if (!isFinite(n)) return "–"; try { return n.toLocaleString("de-DE", { style: "currency", currency: (cur || "USD").toUpperCase(), maximumFractionDigits: 2 }); } catch { return num(n, 2) + " " + (cur || "USD").toUpperCase(); } };
const firstOf = (o, keys, dflt = "") => { for (const k of keys) if (o && o[k] != null && o[k] !== "") return o[k]; return dflt; };
const zeit = (ts) => { try { return new Date(ts).toLocaleString("de-DE", { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit" }); } catch { return ""; } };
function zeitKurz(t) {
  if (!t) return ""; const d = new Date(t); if (isNaN(d)) return String(t).slice(0, 16).replace("T", " ");
  const s = Math.floor((Date.now() - d.getTime()) / 1000);
  if (s < 60) return "gerade eben"; if (s < 3600) return Math.floor(s / 60) + " Min";
  if (s < 86400) return Math.floor(s / 3600) + " Std"; return Math.floor(s / 86400) + " T";
}

/* Status-/Label-Karten (1:1 aus V1 uebernommen -> gleiche Begriffe) */
const trendLbl = { new: "Neu", reviewing: "In Prüfung", draft_created: "Entwurf erstellt", approved: "Freigegeben", published: "Veröffentlicht", ignored: "Ignoriert" };
const ideaLbl = { inbox: "Eingang", sorted: "Einsortiert", planned: "Geplant", in_progress: "In Arbeit", done: "Erledigt", archived: "Archiviert" };
const draftLbl = { idea: "Idee", in_progress: "In Arbeit", review: "Review", approved: "Freigegeben", scheduled: "Geplant", published: "Veröffentlicht", archived: "Archiviert" };
const recLbl = { use: "Nutzen", investigate: "Prüfen", later: "Später", ignore: "Ignorieren" };
const rolleLbl = { owner: "Owner (Voll)", admin: "Admin (Voll)", team: "Team (Content+CRM)", content: "Content", viewer: "Viewer" };
const cutLbl = { done: "Fertig", running: "Läuft", queued: "In Warteschlange", failed: "Fehler" };
const cutBadge = { done: "ok", running: "wartet", queued: "wartet", failed: "err" };
const evLbl = { eingereicht: "eingereicht", freigegeben: "freigegeben", abgelehnt: "abgelehnt", in_umsetzung: "in Umsetzung", erledigt: "erledigt", fehlgeschlagen: "fehlgeschlagen", geloescht: "gelöscht" };
const kanal = { instagram: "📸 Instagram", mail: "✉️ Mail", telegram: "💬 Telegram", manuell: "✎ Manuell" };
const badgeCls = (st) => ({ eingereicht: "wartet", freigegeben: "ok", abgelehnt: "err", in_umsetzung: "wartet", erledigt: "ok", aktiv: "aktiv", inaktiv: "neutral" }[st] || "neutral");

/* =========================== Zustand =========================== */
let ME = { apps: null, role: "owner", display_name: "CEO", username: "" };
let PREFS = {};
let STATE = {}, OVERVIEW = {}, LOOP = {}, INVEST = {};
let AKTIV = "dash", SUBTAB = {};

/* Dashboard-Bearbeiten (wie V1): Widget-Reihenfolge + ausgeblendete, pro Nutzer in PREFS.v2_dashboard. */
const DASH2_DEFAULT = ["todos", "freigaben", "loop", "budget", "trefferquote", "provider", "compliance", "live", "schritte", "meldungen", "research"];
const DASH2_TITEL = { todos: "⚡ Handlungsbedarf", budget: "Monatsbudget", trefferquote: "Prognose-Trefferquote", freigaben: "Offene Freigaben", provider: "Provider verbunden", loop: "Investment · Lern-Loop", compliance: "Compliance-Puls", live: "Live-Aktivität", schritte: "Erste Schritte", meldungen: "Meldungen", research: "Research-Tickets" };
let DASH2 = { order: [...DASH2_DEFAULT], hidden: [] };
let EDIT2 = false, DRAG2 = null;
let _VERLAUF = [], _trendRO = null;

function normDash2(l) {
  l = l || {}; const hidden = (Array.isArray(l.hidden) ? l.hidden : []).filter(id => DASH2_DEFAULT.includes(id));
  const order = (Array.isArray(l.order) ? l.order : []).filter(id => DASH2_DEFAULT.includes(id));
  if (!order.includes("todos")) order.unshift("todos");             // neu (2026-09-28): ganz nach oben
  DASH2_DEFAULT.forEach(id => { if (!order.includes(id)) order.push(id); });
  return { order, hidden };
}
function saveDash2() {
  PREFS = { ...PREFS, v2_dashboard: DASH2 };
  try { localStorage.setItem("luna-v2-dash", JSON.stringify(DASH2)); } catch { }
  jpost("/api/prefs", { prefs: PREFS });
}
function hideW2(id) { if (!DASH2.hidden.includes(id)) DASH2.hidden.push(id); saveDash2(); renderDash(); }
function showW2(id) { DASH2.hidden = DASH2.hidden.filter(x => x !== id); saveDash2(); renderDash(); }
function reorder2(from, to) { const o = DASH2.order.filter(x => x !== from); o.splice(Math.max(0, o.indexOf(to)), 0, from); DASH2.order = o; saveDash2(); renderDash(); }

/* Sektionen (Icon-Nav). app = Gate ueber /api/me.apps (null = immer sichtbar). Deckt ALLE V1-Bereiche ab. */
const SECTIONS = [
  { id: "dash", icon: "▦", label: "Dashboard", app: "home" },
  { id: "aufgaben", icon: "✅", label: "To-dos", app: "aufgaben" },
  { id: "freigaben", icon: "✔", label: "Freigaben", app: "auftraege" },
  { id: "devroadmap", icon: "🗺", label: "Roadmap", app: null },
  { id: "investment", icon: "📈", label: "Investment", app: "investment" },
  { id: "crm", icon: "🤝", label: "CRM", app: "crm" },
  { id: "kunden", icon: "🏢", label: "Kunden", app: "kunden" },
  { id: "angebote", icon: "📄", label: "Angebote", app: "angebote" },
  { id: "auftraege", icon: "📋", label: "Aufträge", app: "angebote" },
  { id: "finanzen", icon: "💶", label: "Finanzen", app: "finanzen" },
  { id: "rechnungen", icon: "🧾", label: "Rechnungen", app: "rechnungen" },
  { id: "belege", icon: "📥", label: "Belege", app: "belege" },
  { id: "vertraege", icon: "📜", label: "Vertragswerk", app: "angebote" },
  { id: "radar", icon: "🎯", label: "Radar", app: "crm" },
  { id: "content", icon: "✎", label: "Content", app: "trends" },
  { id: "contentplan", icon: "🗓", label: "Content-Plan", app: "trends" },
  { id: "reichweite", icon: "📊", label: "Reichweiten", app: "trends" },
  { id: "cutter", icon: "🎬", label: "Cutter", app: "cutter" },
  { id: "reel", icon: "📤", label: "Reels", app: "cutter" },
  { id: "wissen", icon: "🧠", label: "Wissen", app: "wissen" },
  { id: "agenten", icon: "🛰", label: "Agenten", app: "home" },
  { id: "system", icon: "📡", label: "System", app: null },
  { id: "anbieter", icon: "🔌", label: "Anbieter", app: null },
  { id: "netzwerk", icon: "🛡", label: "Netzwerk", app: null },
  { id: "modellradar", icon: "🧭", label: "Modell-Radar", app: null },
  { id: "skillwerkstatt", icon: "🛠", label: "Skill-Werkstatt", app: null },
  { id: "team", icon: "👥", label: "Team", app: "team" },
  { id: "einstellungen", icon: "⚙", label: "Einstellungen", app: null },
  { id: "ofc", icon: "⚽", label: "OFC", app: "ofc" },              // OFC_ROADMAP O1: Fanclub, nur CEO
  { id: "appkennzahlen", icon: "📱", label: "App", app: "app_kennzahlen" },   // APP_KENNZAHLEN AK2: nur CEO
];
const darf = (app) => app == null || app === "home" || !ME.apps || ME.apps.includes(app);
// LUNA_OS_UI_ROADMAP Etappe 1: 4 Bereiche statt 19 Symbolen (CEO 2026-09-30, Skizze abgenommen). Reihenfolge nach Nutzung.
const BEREICHE = [
  { id: "todos", icon: "✅", label: "To-dos", teile: ["aufgaben"] },        // TODOS_ROADMAP T1 (CEO 2026-10-27)
  { id: "geschaeft", icon: "💼", label: "Geschäft", teile: ["kunden", "angebote", "auftraege", "rechnungen", "belege", "finanzen", "vertraege"] },
  { id: "content", icon: "🎬", label: "Social-Media", teile: ["contentplan", "reichweite", "crm", "radar", "content", "cutter", "reel"] },
  { id: "app", icon: "📱", label: "App", teile: ["appkennzahlen"] },          // APP_KENNZAHLEN AK2 (CEO 2026-11-26)
  { id: "investment", icon: "📈", label: "Investment", teile: ["investment"] },
  { id: "ofc", icon: "⚽", label: "OFC", teile: ["ofc"] },
  { id: "luna", icon: "🌙", label: "LUNA & System", teile: ["freigaben", "agenten", "wissen", "skillwerkstatt", "modellradar", "devroadmap", "system", "netzwerk", "anbieter", "team", "einstellungen"] },
];
const TEIL_INFO = {
  aufgaben: "Eigene Aufgaben mit Erinnerung", kunden: "Firmen, Ansprechpartner, Akte", vertraege: "AGB und Vertragsvorlagen", angebote: "Angebote, Katalog, Preisliste", auftraege: "Laufende und gelieferte Aufträge", rechnungen: "Rechnungen, Zahlungen, Mahnungen",
  belege: "Eingangsbelege prüfen und buchen", finanzen: "Übersicht, Journal, EÜR, Abschluss", crm: "Collab-Anfragen und Verlauf",
  radar: "Neue Collab-Chancen", contentplan: "Kalender: eigene Posts, Kunden, Drehs", reichweite: "Follower und Reichweite je Plattform", content: "Trends, Ideen, Entwürfe", cutter: "Schnitt-Aufträge", reel: "Reels freigeben",
  investment: "Depot, Paper-Handel, Prognosen", freigaben: "Anträge von LUNA", agenten: "Agenten und ihr Status",
  wissen: "LUNAs Gedächtnis", devroadmap: "Geplante Entwicklung", system: "Betrieb und Sicherheit", netzwerk: "Fritz!Box, NAS, Zertifikat", modellradar: "KI-Modelle und Hersteller-News", skillwerkstatt: "Eigene Skills bauen, prüfen, verbessern", anbieter: "Dienste, Datenquellen, Kosten", team: "Team-Zugänge",
  einstellungen: "Depot, Briefings, Anmeldung", ofc: "Fanclub: Spiele, Tickets, Zahlungen", appkennzahlen: "Kennzahlen der Hanserautisch-App",
};
const teilErlaubt = (b) => b.teile.filter(t => { const x = SECTIONS.find(s => s.id === t); return x && darf(x.app); });
const bereichVon = (id) => BEREICHE.find(b => "b-" + b.id === id || b.teile.includes(id));
const bereichZiel = (b) => teilErlaubt(b).length > 1 ? "b-" + b.id : teilErlaubt(b)[0];
const seitenName = (id) => id === "dash" ? "Start" : id === "handlung" ? "Handlungsbedarf" : id.startsWith("b-") ? (bereichVon(id) || {}).label || "" : (SECTIONS.find(s => s.id === id) || {}).label || "";

/* =========================== Theme / Shell =========================== */
function applyTheme() {
  const m = localStorage.getItem("luna-v2-theme") || "light";
  const dark = m === "dark" || (m === "auto" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.classList.toggle("v2-dark", dark);
  document.documentElement.classList.toggle("v2-light", !dark);
}
function toggleTheme() { const m = localStorage.getItem("luna-v2-theme") || "light"; localStorage.setItem("luna-v2-theme", m === "dark" ? "light" : "dark"); applyTheme(); }
function themeSetzen(m) { try { localStorage.setItem("luna-v2-theme", m); } catch { } applyTheme(); }   // KOPFZEILE K4: Einstellungen
try { matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { if ((localStorage.getItem("luna-v2-theme") || "light") === "auto") applyTheme(); }); } catch { }
function buildShell() {
  $("#v2-nav").innerHTML = BEREICHE.filter(b => teilErlaubt(b).length).map(b =>
    `<button data-go="${bereichZiel(b)}" data-bereich="${b.id}" title="${esc(b.label)}"><span class="i">${b.icon}</span><span class="t">${esc(b.label)}</span></button>`).join("");
  $("#v2-pills").innerHTML = `<button class="v2-pill" data-toggle-chat>💬 LUNA fragen</button>`;
  const nm = (ME.display_name || ME.username || "L").trim();
  $("#v2-avatar").textContent = nm.slice(0, 1).toUpperCase(); $("#v2-avatar").title = nm + (ME.role === "owner" ? " · Voll-Zugriff" : " · " + (ME.role || ""));
}

/* =========================== Router =========================== */
const RENDER = {};
function go(id, sub) {
  if (!SECTIONS.find(s => s.id === id) && !(id.startsWith("b-") && bereichVon(id)) && id !== "handlung") id = "dash";
  if (id === "angebote" && sub === "auftraege") id = "auftraege";        // Reiter „Aufträge“ = eigener Punkt in Geschäft
  if (id === "angebote" && !sub && SUBTAB.angebote === "auftraege") SUBTAB.angebote = "offen";
  AKTIV = id; if (sub) SUBTAB[id] = sub;
  navAktualisieren(); ladeZu(); nmZu(); ksZu();
  $("#v2-app").innerHTML = `<div class="v2-empty">Lade …</div>`;
  jpost("/api/nutzung", { app: id });   // Feature-Friedhof: App-Oeffnung zaehlen (fire-and-forget)
  (RENDER[id] || renderDash)();
}

// Kopfzeile, Unterreihe und Seitenmenue passend zur aktuellen Seite
function navAktualisieren() {
  const b = AKTIV === "dash" || AKTIV === "handlung" ? null : bereichVon(AKTIV);
  document.querySelectorAll("#v2-nav button").forEach(x => { const an = !!b && x.dataset.bereich === b.id; x.classList.toggle("active", an); x.setAttribute("aria-current", an ? "page" : "false"); });
  const u = $("#v2-unter"), teile = b ? teilErlaubt(b) : [];
  if (b && teile.length > 1) {
    u.innerHTML = `<span class="v2-unter-b">${b.icon} ${esc(b.label)}</span>`
      + [["b-" + b.id, "Übersicht"], ...teile.map(t => [t, seitenName(t)])].map(([id, n]) => `<button data-go="${id}" class="${id === AKTIV ? "active" : ""}" ${id === AKTIV ? 'aria-current="page"' : ""}>${esc(n)}</button>`).join("");
    u.hidden = false;
  } else { u.hidden = true; u.innerHTML = ""; }
  $("#v2-titel-mobil").textContent = seitenName(AKTIV);
  document.title = "LUNA · " + seitenName(AKTIV);
}
function ladeAuf() {
  const zeile = (id, n, extra = "") => `<button class="v2-lade-e ${id === AKTIV ? "active" : ""}" data-go="${id}">${n}${extra}</button>`;
  const n = GLOCKE_N ? ` <span class="v2-zaehler an">${GLOCKE_N}</span>` : "";
  $("#v2-lade").innerHTML = `<div class="v2-lade-kopf"><button class="v2-brand" data-go="dash"><span class="v2-logo"><span></span></span><b>LUNA</b></button><button class="v2-icon" id="v2-lade-zu" aria-label="Menü schließen">✕</button></div>`
    + zeile("dash", "🏠 Start") + zeile("handlung", "⚡ Handlungsbedarf", n)
    + (darf("finanzen") ? `<button class="v2-lade-e" data-act="zt-fenster">⏱ Zeit${ZEIT.laufend ? ` <span class="v2-zeit-mini" data-zeit-uhr>${zeitDauer(ZEIT.laufend)}</span>` : ""}</button>` : "")
    + BEREICHE.filter(b => teilErlaubt(b).length).map(b => `<div class="v2-lade-g">${esc(b.label)}</div>`
      + (teilErlaubt(b).length > 1 ? zeile("b-" + b.id, b.icon + " Übersicht") : "")
      + teilErlaubt(b).map(t => zeile(t, esc(seitenName(t)))).join("")).join("")
    + `<button class="v2-lade-luna" data-toggle-chat>💬 LUNA fragen</button>`;
  $("#v2-lade").hidden = false; $("#v2-schleier").hidden = false; document.body.classList.add("v2-lade-offen");
}
function ladeZu() { const l = $("#v2-lade"); if (!l || l.hidden) return; l.hidden = true; $("#v2-schleier").hidden = true; document.body.classList.remove("v2-lade-offen"); }
/* KOPFZEILE K1/K2: Suchleiste mit Vorschlaegen beim Tippen (nutzt die globale Suche /api/suche) */
const SUCH_ICON = { kunden: "🏢", angebote: "📄", auftraege: "📋", rechnungen: "🧾", mahnungen: "⚠️", ausgaben: "📥", eigenbelege: "🧾", contentplan: "🗓", konzepte: "🎬", akte: "📎", unterlagen: "📑" };
const KS = { timer: null, nr: 0, treffer: [], aktiv: -1 };
function ksMarkiere(text, q) {
  const t = String(text || ""), w = q.trim().split(/\s+/).filter(x => x.length > 1).map(x => x.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  if (!w.length) return esc(t);
  const re = new RegExp("(" + w.join("|") + ")", "gi"); let out = "", last = 0;
  t.replace(re, (m, _g, i) => { out += esc(t.slice(last, i)) + "<mark>" + esc(m) + "</mark>"; last = i + m.length; return m; });
  return out + esc(t.slice(last));
}
function ksZu() { const v = $("#v2-vorschlaege"); if (v) v.hidden = true; const i = $("#v2-q"); if (i) i.setAttribute("aria-expanded", "false"); KS.aktiv = -1; }
function ksZeichnen(q, d) {
  const v = $("#v2-vorschlaege"); if (!v) return;
  KS.treffer = [];
  for (const g of (d && d.gruppen) || []) for (const t of g.treffer) KS.treffer.push({ ...t, gruppe: g.id, gtitel: g.titel });
  KS.treffer = KS.treffer.slice(0, 8); KS.aktiv = -1;
  v.innerHTML = (KS.treffer.length ? KS.treffer.map((t, i) => `<button class="v2-vs-zeile" role="option" data-i="${i}"><span class="sym">${SUCH_ICON[t.gruppe] || "🔎"}</span>
      <span class="grow"><b>${ksMarkiere(t.titel, q)}</b><small>${esc(t.gtitel)}${t.info ? " · " + esc(t.info) : ""}</small></span></button>`).join("")
    : `<div class="v2-vs-leer">Nichts gefunden für „${esc(q)}“.</div>`)
    + `<button class="v2-vs-alle" data-i="alle">Alle Ergebnisse${d && d.gesamt ? ` (${d.gesamt})` : ""} ›</button>`;
  v.hidden = false; $("#v2-q").setAttribute("aria-expanded", "true");
}
async function ksLaden() {
  const i = $("#v2-q"); if (!i) return; const q = i.value.trim(), nr = ++KS.nr;
  if (q.length < 2) return ksZu();
  const d = await jget("/api/suche?q=" + encodeURIComponent(q));
  if (nr !== KS.nr || i.value.trim() !== q) return;               // inzwischen weitergetippt
  ksZeichnen(q, d);
}
function ksWaehlen(idx) {
  const i = $("#v2-q"), q = i ? i.value.trim() : "";
  if (idx === "alle" || idx < 0 || !KS.treffer[idx]) { ksZu(); SUCHE.q = q; return sucheOeffnen(); }
  const t = KS.treffer[idx]; ksZu(); if (i) i.blur();
  return sucheTreffer(t.act, t.act_id);
}
function ksMarkierung(neu) {
  const z = [...document.querySelectorAll("#v2-vorschlaege .v2-vs-zeile")]; if (!z.length) return;
  KS.aktiv = (neu + z.length) % z.length;
  z.forEach((x, k) => x.classList.toggle("an", k === KS.aktiv)); z[KS.aktiv].scrollIntoView({ block: "nearest" });
}
function kopfsucheVerdrahten() {
  const i = $("#v2-q"), v = $("#v2-vorschlaege"); if (!i || !v || i.dataset.ok) return; i.dataset.ok = "1";
  i.addEventListener("input", () => { clearTimeout(KS.timer); KS.timer = setTimeout(ksLaden, 180); });
  i.addEventListener("focus", () => { if (i.value.trim().length > 1) ksLaden(); });
  i.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); if (v.hidden) ksLaden(); else ksMarkierung(KS.aktiv + 1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); ksMarkierung(KS.aktiv - 1); }
    else if (e.key === "Enter") { e.preventDefault(); ksWaehlen(KS.aktiv); }
    else if (e.key === "Escape") { e.stopPropagation(); ksZu(); i.blur(); }
  });
  v.addEventListener("mousedown", (e) => e.preventDefault());       // Fokus bleibt im Feld
  v.addEventListener("click", (e) => { const b = e.target.closest("[data-i]"); if (b) ksWaehlen(b.dataset.i === "alle" ? "alle" : Number(b.dataset.i)); });
  document.addEventListener("click", (e) => { if (!e.target.closest("#v2-kopfsuche")) ksZu(); });
}
/* KOPFZEILE K3: Aufklapp-Menue der Bereiche bei Maus-Over (nur Maus; nicht im aktuellen Bereich) */
const NM = { auf: null, zu: null, b: null };
function nmZeigen(btn) {
  const b = BEREICHE.find(x => x.id === btn.dataset.bereich), m = $("#v2-navmenue"); if (!b || !m) return;
  const teile = teilErlaubt(b); if (btn.classList.contains("active") || teile.length < 2) return nmZu();
  m.innerHTML = [["b-" + b.id, "Übersicht"], ...teile.map(t => [t, seitenName(t)])].map(([id, n]) => {
    const s = SECTIONS.find(x => x.id === id); return `<button data-go="${id}"><span class="i">${id.startsWith("b-") ? b.icon : (s ? s.icon : "")}</span>${esc(n)}</button>`; }).join("");
  const r = btn.getBoundingClientRect(), k = $("#v2-top").getBoundingClientRect();
  m.style.left = Math.max(8, r.left - k.left) + "px"; m.style.top = (r.bottom - k.top + 6) + "px";
  m.hidden = false; NM.b = b.id;
}
function nmZu() { const m = $("#v2-navmenue"); if (m) m.hidden = true; NM.b = null; }
function navmenueVerdrahten() {
  const nav = $("#v2-nav"), m = $("#v2-navmenue"); if (!nav || !m || nav.dataset.nm) return; nav.dataset.nm = "1";
  if (!matchMedia("(hover: hover) and (pointer: fine)").matches) return;       // Touch: unveraendert
  nav.addEventListener("mouseover", (e) => { const btn = e.target.closest("button[data-bereich]"); if (!btn) return;
    clearTimeout(NM.zu); clearTimeout(NM.auf); NM.auf = setTimeout(() => nmZeigen(btn), NM.b ? 0 : 160); });
  const weg = () => { clearTimeout(NM.auf); clearTimeout(NM.zu); NM.zu = setTimeout(nmZu, 220); };
  nav.addEventListener("mouseleave", weg); m.addEventListener("mouseleave", weg);
  m.addEventListener("mouseenter", () => clearTimeout(NM.zu));
  m.addEventListener("click", () => nmZu());
}
// Glocke: Anzahl dringender Punkte aus dem Handlungsbedarf (Etappe 3)
let GLOCKE_N = 0, GLOCKE_T = null;
async function glockeAktualisieren() {
  const d = await jget("/api/handlungsbedarf");
  if (!d || !d.zaehler) return;
  GLOCKE_N = d.zaehler.dringend || 0; glockeZeigen();
}
function glockeZeigen() {
  const el = $("#v2-glocke-n"); if (!el) return;
  el.textContent = GLOCKE_N > 99 ? "99+" : String(GLOCKE_N); el.hidden = !GLOCKE_N;
  $("#v2-glocke").setAttribute("aria-label", GLOCKE_N ? `${GLOCKE_N} dringende Punkte` : "Handlungsbedarf");
}
// KUNDEN_FINANZEN Etappe 29: Zeit-Tracker -- Kachel auf der Startseite, Fenster, Timer in der Kopfzeile
let ZEIT = { laufend: null, auftraege: [], alle: [], ergebnis: null };
const zeitStartMs = (l) => l.start_ms || new Date(l.start).getTime();          // start_ms: eindeutig, jede Zeitzone
const zeitDauer = (l) => { const s = Math.max(0, Math.floor((Date.now() - zeitStartMs(l)) / 1000));
  return `${Math.floor(s / 3600)}:${String(Math.floor(s % 3600 / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`; };
async function zeitLaden() {
  if (!darf("finanzen")) return;
  const d = await jget("/api/finanzen/zeit"); if (d) ZEIT.laufend = d.laufend || null;
  zeitZeigen();
}
function zeitZeigen() {
  const chip = $("#v2-zeit-chip"); if (chip) chip.hidden = !ZEIT.laufend;
  document.querySelectorAll("[data-zeit-uhr]").forEach(e => { e.textContent = ZEIT.laufend ? zeitDauer(ZEIT.laufend) : "0:00:00"; });
  const k = $("#v2-zeit-kachel"); if (k) k.innerHTML = zeitKachelInhalt();
}
setInterval(() => { if (ZEIT.laufend) document.querySelectorAll("[data-zeit-uhr]").forEach(e => { e.textContent = zeitDauer(ZEIT.laufend); }); }, 1000);
const zeitAuftragName = (nr) => { const a = ZEIT.alle.find(x => x.nummer === nr); return a ? `${a.nummer} · ${a.firma_name || a.firma}${a.titel ? " · " + a.titel : ""}` : (nr || "ohne Auftrag"); };
function zeitKachelInhalt() {
  if (ZEIT.laufend) return `<div class="v2-zeit-gross" data-zeit-uhr>${zeitDauer(ZEIT.laufend)}</div><div class="v2-sub">läuft · ${esc(zeitAuftragName(ZEIT.laufend.auftrag))}</div>
    <button class="v2-btn danger v2-zeit-knopf" data-act="zt-stopp">■ Zeit stoppen</button>`;
  return `<div class="v2-sub">Keine Zeit läuft.</div><button class="v2-btn pri v2-zeit-knopf" data-act="zt-fenster">▶ Zeit starten …</button>`;
}
/* ZEITERFASSUNG_GRUND Z1: feste Gruende (Pflicht beim Nachtragen), bei „Sonstiges“ kurzer Text */
const ZT_ARBEITEN = { dreh: "🎬 Dreharbeiten", post: "✂️ Postproduktion & Schnitt", konzept: "💬 Konzept & Abstimmung", sonstiges: "✏️ Sonstiges" };
function ztGrundFelder(p, arbeit = "", text = "") {
  return `<label class="v2-feld"><small>Grund *</small><select id="${p}-arbeit" class="v2-inp" data-zt-grund="${p}"><option value="">– bitte wählen –</option>${Object.entries(ZT_ARBEITEN).map(([k, l]) => `<option value="${k}" ${k === arbeit ? "selected" : ""}>${l}</option>`).join("")}</select></label>
    <label class="v2-feld"><small id="${p}-text-l">${arbeit === "sonstiges" ? "Was genau? *" : "Zusatz (optional)"}</small><input id="${p}-text" class="v2-inp" value="${esc(text)}" placeholder="${arbeit === "sonstiges" ? "z. B. Messe" : "z. B. Stadion"}"></label>`;
}
const ztGrund = (p) => ({ arbeit: ($("#" + p + "-arbeit") || {}).value || "", taetigkeit: (($("#" + p + "-text") || {}).value || "").trim() });
document.addEventListener("change", (e) => { const s = e.target.closest && e.target.closest("[data-zt-grund]"); if (!s) return;
  const p = s.dataset.ztGrund, l = $("#" + p + "-text-l"), i = $("#" + p + "-text"), so = s.value === "sonstiges";
  if (l) l.textContent = so ? "Was genau? *" : "Zusatz (optional)"; if (i) i.placeholder = so ? "z. B. Messe" : "z. B. Stadion"; });
/* Dauer „2:30“, „2,5“ oder „2“ (Stunden) -> Minuten; leer -> "" */
function ztMinuten(s) { s = String(s || "").trim().replace(/\s*(h|std\.?|stunden?)$/i, ""); if (!s) return "";
  const m = s.match(/^(\d{1,2}):(\d{2})$/); if (m) return String(+m[1] * 60 + +m[2]);
  const h = parseFloat(s.replace(",", ".")); return isNaN(h) ? s : String(Math.round(h * 60)); }
function ztNachtragenForm(nr) {
  const liste = (ZEIT.alle || []).filter(a => !["storniert", "abgelehnt"].includes(a.status));
  let letzter = nr || ""; if (!letzter) { try { letzter = localStorage.getItem("luna-zeit-auftrag") || ""; } catch { } }
  const heute = new Date(), iso = `${heute.getFullYear()}-${String(heute.getMonth() + 1).padStart(2, "0")}-${String(heute.getDate()).padStart(2, "0")}`;
  return `<div class="v2-form v2-zt-nach"><h3>➕ Zeit nachtragen</h3>
    <label class="v2-feld"><small>Auftrag *</small><select id="ztn-auftrag" class="v2-inp">${liste.map(a => `<option value="${esc(a.nummer)}" ${a.nummer === letzter ? "selected" : ""}>${esc(a.nummer)} · ${esc(a.firma_name || a.firma)}${a.titel ? " · " + esc(a.titel) : ""}</option>`).join("")}</select></label>
    <div class="v2-an-zeile"><label class="v2-feld"><small>Datum *</small><input id="ztn-datum" class="v2-inp" type="date" max="${iso}" value="${iso}"></label><label class="v2-feld"><small>von</small><input id="ztn-von" class="v2-inp" type="time"></label><label class="v2-feld"><small>bis</small><input id="ztn-bis" class="v2-inp" type="time"></label></div>
    <div class="v2-an-zeile"><label class="v2-feld"><small>oder Dauer (Std., z. B. 2:30)</small><input id="ztn-dauer" class="v2-inp" inputmode="decimal"></label><label class="v2-feld"><small>Pause (Min.)</small><input id="ztn-pause" class="v2-inp" inputmode="numeric"></label><label class="v2-feld"><small>km Hin + Rück</small><input id="ztn-km" class="v2-inp" inputmode="numeric"></label></div>
    <div class="v2-an-zeile">${ztGrundFelder("ztn")}</div>
    <div style="display:flex;gap:8px;flex-wrap:wrap"><button class="v2-btn pri" data-act="zt-nachtragen">✔ Eintragen</button><button class="v2-btn" data-act="zt-fenster">Abbrechen</button></div></div>`;
}
async function ztNachtragen() {
  const g = ztGrund("ztn"), nr = $("#ztn-auftrag").value;
  const r = await jpost("/api/finanzen/zeit/eintrag", { auftrag: nr, datum: $("#ztn-datum").value, von: $("#ztn-von").value, bis: $("#ztn-bis").value,
    minuten: ztMinuten($("#ztn-dauer").value), pause_min: $("#ztn-pause").value.trim(), km: $("#ztn-km").value.trim(), ...g });
  if (!r || r.ok === false) return kundenMsg("zt-msg-n", (r && r.hinweis) || "Keine Verbindung.", false);
  try { localStorage.setItem("luna-zeit-auftrag", nr); } catch { }
  return zeitNeuZeichnen(`Nachgetragen: ${dauerTxt(r.minuten || 0)} für ${zeitAuftragName(nr)}.`);
}
function zeitInhalt(meldung, fehler) {
  const msg = meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}" style="margin-bottom:10px">${esc(meldung)}</div>` : "";
  if (ZEIT.laufend) return msg + `<div class="v2-zeit-fenster"><div class="v2-zeit-gross" data-zeit-uhr>${zeitDauer(ZEIT.laufend)}</div>
    <div class="v2-sub">läuft seit ${esc(String(ZEIT.laufend.start).slice(11, 16))} Uhr · ${esc(zeitAuftragName(ZEIT.laufend.auftrag))}</div>
    <button class="v2-btn danger v2-zeit-knopf" data-act="zt-stopp">■ Zeit stoppen</button></div>`;
  if (ZEIT.ergebnis) { const e = ZEIT.ergebnis;
    return msg + `<div class="v2-zeit-fenster"><b>${esc(dauerTxt(e.minuten || 0))} erfasst</b><div class="v2-sub">${esc(zeitAuftragName(e.auftrag))} · intern ${esc(cent2eur(e.kosten_cent || 0))}</div>
      <div class="v2-an-zeile">${ztGrundFelder("zt-e")}</div>
      <div class="v2-an-zeile"><label class="v2-feld"><small>Pause (Min.)</small><input id="zt-e-pause" class="v2-inp" inputmode="numeric"></label><label class="v2-feld"><small>km Hin + Rück</small><input id="zt-km" class="v2-inp" inputmode="numeric" placeholder="z. B. 42"></label></div>
      <div style="display:flex;gap:8px;flex-wrap:wrap"><button class="v2-btn pri" data-act="zt-km" data-id="${esc(e.id)}">Speichern</button><button class="v2-btn" data-act="zt-neu">Fertig</button></div><div id="zt-msg-e" class="v2-msg"></div></div>`; }
  let letzter = ""; try { letzter = localStorage.getItem("luna-zeit-auftrag") || ""; } catch { }
  if (!ZEIT.auftraege.length) return msg + emptyRow("Kein laufender Auftrag (Status „beauftragt“) – Zeit gibt es nur für laufende Aufträge.")
    + (ZEIT.alle.length ? `<div class="v2-card-actions"><button class="v2-btn" data-act="zt-nachtragen-form">➕ Zeit nachtragen</button></div>` : "");
  return msg + `<div class="v2-zeit-fenster"><label class="v2-feld"><small>Laufender Auftrag</small><select id="zt-auftrag" class="v2-inp">${ZEIT.auftraege.map(a =>
      `<option value="${esc(a.nummer)}" ${a.nummer === letzter ? "selected" : ""}>${esc(a.nummer)} · ${esc(a.firma_name || a.firma)}${a.titel ? " · " + esc(a.titel) : ""}</option>`).join("")}</select></label>
    <button class="v2-btn pri v2-zeit-knopf" data-act="zt-start">▶ Zeit starten</button>
    <button class="v2-btn" data-act="zt-nachtragen-form">➕ Zeit nachtragen</button>
    <button class="v2-btn" data-act="zt-auswertung" data-val="monat">📊 Auswertung</button></div>`;
}
// PROJEKTZEITEN Z3: Zeiten auswerten (Woche/Monat/Jahr) je Kunde, Taetigkeit, Woche/Monat; CSV-Export
async function ztAuswertung(art, vonX, bisX) {
  const h = new Date(), iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const mo = new Date(h); mo.setDate(h.getDate() - ((h.getDay() + 6) % 7));
  const B = { woche: [mo, h], vorwoche: [new Date(mo.getFullYear(), mo.getMonth(), mo.getDate() - 7), new Date(mo.getFullYear(), mo.getMonth(), mo.getDate() - 1)],
    monat: [new Date(h.getFullYear(), h.getMonth(), 1), h], vormonat: [new Date(h.getFullYear(), h.getMonth() - 1, 1), new Date(h.getFullYear(), h.getMonth(), 0)],
    jahr: [new Date(h.getFullYear(), 0, 1), h] };
  const [v, b] = vonX ? [vonX, bisX] : (B[art] || B.monat).map(iso);
  const d = await jget(`/api/finanzen/zeit/auswertung?von=${v}&bis=${b}`);
  const chip = (k, t) => `<button class="v2-btn sm ${k === art ? "pri" : ""}" data-act="zt-auswertung" data-val="${k}">${t}</button>`;
  const tab = (titel, rows) => rows.length ? `<h3>${titel}</h3><div class="v2-tab-scroll"><table class="v2-table v2-zt-aw"><thead><tr><th></th><th class="num">Stunden</th><th class="num">km</th><th class="num">intern</th></tr></thead><tbody>${rows.map(r => `<tr><td>${esc(r.name)}</td><td class="num"><b>${esc(dauerTxt(r.minuten))}</b></td><td class="num">${r.km ? esc(String(r.km)) : ""}</td><td class="num">${cent2eur(r.kosten_cent)}</td></tr>`).join("")}</tbody></table></div>` : "";
  const s = (d && d.summe) || {};
  const lang = d && Object.keys(d).length && (d.je_woche || []).length > 1;
  openModal("📊 Zeiten auswerten", `<div class="v2-zt-chips">${chip("woche", "Diese Woche")}${chip("vorwoche", "Letzte Woche")}${chip("monat", "Dieser Monat")}${chip("vormonat", "Letzter Monat")}${chip("jahr", "Dieses Jahr")}</div>
    <div class="v2-an-zeile" style="margin-top:8px"><label class="v2-feld"><small>von</small><input id="aw-von" class="v2-inp" type="date" value="${esc(v)}"></label><label class="v2-feld"><small>bis</small><input id="aw-bis" class="v2-inp" type="date" value="${esc(b)}"></label><button class="v2-btn" data-act="zt-auswertung" data-val="frei">Anzeigen</button></div>
    ${!d ? emptyRow("Auswertung nicht verfügbar.") : `<div class="v2-aw-kpis"><div class="v2-aw-kpi"><small>Stunden</small><b>${esc(dauerTxt(s.minuten || 0))}</b></div><div class="v2-aw-kpi"><small>Einträge</small><b>${s.eintraege || 0}</b></div><div class="v2-aw-kpi"><small>km</small><b>${s.km || 0}</b></div><div class="v2-aw-kpi"><small>intern (kalkulatorisch)</small><b>${cent2eur(s.kosten_cent || 0)}</b></div></div>
    ${s.eintraege ? "" : emptyRow("Keine Zeiten in diesem Zeitraum.")}
    ${tab("Je Kunde", d.je_kunde || [])}${tab("Je Grund", d.je_taetigkeit || [])}${tab("Je Auftrag", (d.je_auftrag || []))}${lang ? tab((d.je_monat || []).length > 1 ? "Je Monat" : "Je Woche", ((d.je_monat || []).length > 1 ? d.je_monat : d.je_woche)) : ""}
    <div class="v2-card-actions" style="margin-top:10px"><a class="v2-btn" href="/api/finanzen/zeit/auswertung?von=${esc(v)}&bis=${esc(b)}&format=csv">⬇️ CSV herunterladen</a></div>
    <small class="v2-sub">🔒 Nur intern – Stunden und Kosten sind kalkulatorisch, keine Buchung.</small>`}`, true);
}
async function zeitFenster(meldung, fehler) {
  const [z, a] = await Promise.all([jget("/api/finanzen/zeit"), jget("/api/crm/auftraege")]);
  if (z) { ZEIT.laufend = z.laufend || null; ZEIT.taetigkeiten = z.taetigkeiten || []; }
  ZEIT.alle = (a && a.auftraege) || []; ZEIT.auftraege = ZEIT.alle.filter(x => x.status === "beauftragt");
  openModal("⏱ Zeiterfassung", `<div id="zt-box">${zeitInhalt(meldung, fehler)}</div>`);
  zeitZeigen();
}
const zeitNeuZeichnen = (m, f) => { const b = $("#zt-box"); if (b) b.innerHTML = zeitInhalt(m, f); zeitZeigen(); };
async function zeitStart() {
  const nr = ($("#zt-auftrag") || {}).value; if (!nr) return;
  try { localStorage.setItem("luna-zeit-auftrag", nr); } catch { }
  ZEIT.ergebnis = null; ZEIT.laufend = { start: new Date().toISOString(), start_ms: Date.now(), auftrag: nr, vorlaeufig: true };   // sofort umschalten
  zeitNeuZeichnen();
  const r = await jpost("/api/finanzen/zeit/start", { auftrag: nr });
  if (!r || r.ok === false) { ZEIT.laufend = null; return zeitNeuZeichnen((r && r.hinweis) || "Start hat nicht geklappt.", true); }
  ZEIT.laufend = { id: r.id, start: r.start, start_ms: r.start_ms, auftrag: r.auftrag, firma: r.firma };
  zeitNeuZeichnen();
}
async function zeitStopp() {
  const vorher = ZEIT.laufend; ZEIT.laufend = null; zeitNeuZeichnen();           // sofort umschalten
  const r = await jpost("/api/finanzen/zeit/stopp", {});
  if (!r || r.ok === false) { ZEIT.laufend = vorher; return zeitNeuZeichnen((r && r.hinweis) || "Stoppen hat nicht geklappt.", true); }
  ZEIT.ergebnis = r;
  if (!$("#zt-box")) return zeitFenster();
  zeitNeuZeichnen();
}

// Kennzahlen je Bereich (Etappe 4) -- nur aus bestehenden Endpunkten; ein Kontext teilt die Abrufe einer Seite
function bereichKontext(vorhanden = {}) {
  const c = { ...vorhanden }, einmal = (k, f) => (c[k] = c[k] || f());
  return {
    hb: () => einmal("hb", () => Promise.resolve(vorhanden.hbDaten || jget("/api/handlungsbedarf"))),
    fin: () => einmal("fin", () => darf("finanzen") ? jget("/api/finanzen/uebersicht") : Promise.resolve(null)),
    reels: () => einmal("reels", () => darf("cutter") ? jget("/api/reel") : Promise.resolve(null)),
    loop: () => einmal("loop", () => Promise.resolve(vorhanden.loopDaten || (darf("investment") ? jget("/api/investment/loop") : null))),
    betrieb: () => einmal("betrieb", () => jget("/api/betrieb/status")),
  };
}
async function bereichDaten(b, k) {
  const hb = await k.hb() || { punkte: [], bereiche: {} };
  const offen = (hb.bereiche || {})[b.id] || 0, dringend = (hb.punkte || []).filter(p => p.bereich_id === b.id && p.stufe === "dringend").length;
  const punkte = ["Offene Punkte", String(offen), dringend ? `${dringend} dringend` : "nichts dringend"];
  if (b.id === "geschaeft") {
    const u = await k.fin(); if (!u) return { kpis: [punkte], zeilen: [["Offene Punkte", String(offen)]] };
    const pl = u.pipeline || {}, fo = u.forderungen || {};
    return { kpis: [punkte, ["Gewinn " + u.jahr, cent2eur(u.kennzahlen.gewinn_cent), "echte Zahlen, ohne kalkulatorische Kosten"],
        ["Offen: bekommen wir", cent2eur(fo.summe_cent || 0), `${fo.anzahl || 0} Rechnung(en)${fo.ueberfaellig ? ` · ${fo.ueberfaellig} überfällig` : ""}`],
        ["Angebote offen", String(pl.angebote_anzahl || 0), cent2eur(pl.angebote_cent || 0)]],
      zeilen: [["Angebote offen", `${pl.angebote_anzahl || 0} · ${cent2eur(pl.angebote_cent || 0)}`], ["Offen: bekommen wir", cent2eur(fo.summe_cent || 0)], ["Gewinn " + u.jahr, cent2eur(u.kennzahlen.gewinn_cent)]] };
  }
  if (b.id === "content") {
    const r = await k.reels(), wartet = r ? (r.reels || []).filter(x => x.status === "wartet").length : null;
    const crm = (hb.punkte || []).filter(p => p.bereich === "CRM").length;
    return { kpis: [punkte, ["Reels zur Freigabe", wartet == null ? "–" : String(wartet), "warten auf dich"], ["CRM-Aufgaben", String(crm), "fällige Collab-To-dos"]],
      zeilen: [["Offene Punkte", String(offen)], ["Reels zur Freigabe", wartet == null ? "–" : String(wartet)], ["CRM-Aufgaben", String(crm)]] };
  }
  if (b.id === "investment") {
    const l = await k.loop() || {}, g = (l.kennzahlen && l.kennzahlen.gesamt) || {};
    return { kpis: [punkte, ["Trefferquote", g.n ? pct(g.richtungsquote) : "–", g.n ? `Richtung, n=${g.n}` : "noch keine Auswertung"]],
      zeilen: [["Offene Entscheidungen", String(offen)], ["Trefferquote", g.n ? pct(g.richtungsquote) : "–"]] };
  }
  const be = await k.betrieb();
  const antr = ((hb.punkte || []).find(p => p.id === "freigaben") || {}).anzahl || 0;     // dieselbe Quelle wie die Glocke
  const bot = be && be.bot_alter_min != null ? (be.bot_alter_min <= 45 ? "läuft" : `seit ${Math.round(be.bot_alter_min)} min stumm`) : "–";
  return { kpis: [punkte, ["Freigaben offen", String(antr), "Anträge von LUNA"], ["Telegram-Bot", bot, be && be.bot_alter_min != null ? `Herzschlag vor ${Math.round(be.bot_alter_min)} min` : "kein Herzschlag gemeldet"]],
    zeilen: [["Freigaben offen", String(antr)], ["Telegram-Bot", bot]] };
}
// META_ZAHLEN MZ9: Dashboard-Ausbau (Neue Leute, Format-Mix, Qualitaet, Geld je 1.000 Aufrufe, Wachstum) + Detail je Posting
const MZ_FARBE = { facebook: "var(--v2-ak-0)", instagram: "var(--v2-ak-2)" };
const MZ_FMT = { reel: "Reels", beitrag: "Bildbeiträge", karussell: "Karussells", story: "Stories", foto: "Fotos", video: "Videos", text: "Text", geteilt: "Geteilt", sonstige: "Sonstige" };
const mzPz = (x) => x == null ? "–" : Number(x).toLocaleString("de-DE", { maximumFractionDigits: 1 }) + " %";
const mzZ1 = (x) => x == null ? "–" : Number(x).toLocaleString("de-DE", { maximumFractionDigits: 1 });
function mzMini(werte, farbe, titel) {   // kleine Linie fuer eine Reihe (null = Luecke)
  const p = werte.map((v, i) => [i, v]).filter(([, v]) => v != null);
  if (p.length < 2) return `<small class="v2-sub">Verlauf ab der zweiten Woche.</small>`;
  const B = 300, H = 46, mn = Math.min(...p.map(x => x[1])), mx = Math.max(...p.map(x => x[1])), sp = Math.max(1, mx - mn);
  const x = (i) => 4 + i * (B - 8) / (werte.length - 1), y = (v) => H - 4 - (v - mn) / sp * (H - 10);
  return `<svg class="v2-rw-kurve v2-mz-linie" style="height:46px" viewBox="0 0 ${B} ${H}" preserveAspectRatio="none" role="img" aria-label="${esc(titel)}">
    <polyline points="${p.map(([i, v]) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ")}" fill="none" stroke="${farbe}" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>`;
}
function mzStapel(teile, titel) {   // gestapelter Balken mit Legende: teile = [[name, wert, farbe]]
  const s = teile.reduce((a, [, v]) => a + (v || 0), 0); if (!s) return `<small class="v2-sub">${esc(titel)}: noch keine Werte.</small>`;
  return `<div class="v2-sub" style="margin:6px 0 3px">${esc(titel)}</div><div class="v2-mz-stapel" role="img" aria-label="${esc(titel)}">${teile.filter(([, v]) => v).map(([n, v, f]) => `<i style="width:${(v * 100 / s).toFixed(2)}%;background:${f}" title="${esc(n)}: ${rwZahl(v)} (${mzPz(v * 100 / s)})"></i>`).join("")}</div>
    <div class="v2-legend" style="flex-wrap:wrap;row-gap:4px">${teile.filter(([, v]) => v).map(([n, v, f]) => `<span style="white-space:nowrap"><i style="background:${f}"></i>${esc(n)} ${mzPz(v * 100 / s)}</span>`).join("")}</div>`;
}
function mzAusbau(a) {
  if (!a) return "";
  const n = a.neue_leute || {}, akt = n.aktuell || {}, vw = n.vorwoche || {};
  const pp = (j, v) => j == null || v == null ? "" : ` <span class="v2-sub">(${j - v >= 0 ? "+" : ""}${mzZ1(j - v)} Pkt.)</span>`;
  const neue = tile("Neue Leute erreicht", `<div class="v2-kpi">${mzPz(akt.instagram_reichweite)}</div><div class="v2-sub">der erreichten Konten auf Instagram folgen euch nicht${pp(akt.instagram_reichweite, vw.instagram_reichweite)}</div>
    ${mzMini((n.wochen || []).map(w => w.instagram_reichweite), MZ_FARBE.instagram, "Anteil Nicht-Follower je Woche")}
    <div class="v2-kv"><span>Instagram-Aufrufe von Nicht-Followern</span><b>${mzPz(akt.instagram_aufrufe)}${pp(akt.instagram_aufrufe, vw.instagram_aufrufe)}</b></div>
    <div class="v2-kv"><span>Facebook-Aufrufe von Nicht-Followern</span><b>${mzPz(akt.facebook_aufrufe)}${pp(akt.facebook_aufrufe, vw.facebook_aufrufe)}</b></div>
    <small class="v2-sub">Letzte 7 Tage, in Klammern gegenüber der Vorwoche${n.quelle_instagram === "meta_7_tage" ? "; Instagram wie in der App (jede Person einmal gezählt)" : "; Instagram vorerst aus Tagessummen (unterschätzt den Anteil, ab der nächsten Nacht Metas 7-Tage-Wert)"}. Hoch = ihr wachst über die eigene Fanbase hinaus.</small>`, "w4");
  const FF = ["var(--v2-ak-2)", "var(--v2-ak-0)", "var(--v2-ak-1)", "var(--v2-muted)", "var(--v2-green)", "var(--v2-amber)"];
  const ig = (a.format_mix || {}).instagram || {}, fb = (a.format_mix || {}).facebook || {};
  const igT = (k) => Object.keys(MZ_FMT).filter(f => ig[f]).map((f, i) => [MZ_FMT[f], ig[f][k], FF[i % FF.length]]);
  const fbT = (k) => Object.keys(fb).map((f, i) => [MZ_FMT[f] || f, fb[f][k], FF[i % FF.length]]);
  const mix = tile("Format-Mix", `<h3 class="v2-h3">Instagram · 7 Tage</h3>${mzStapel(igT("aufrufe"), "Aufrufe")}${mzStapel(igT("interaktionen"), "Interaktionen")}
    <h3 class="v2-h3">Facebook · Beiträge der letzten 28 Tage</h3>${mzStapel(fbT("aufrufe"), "Aufrufe")}${mzStapel(fbT("interaktionen"), "Interaktionen")}
    <small class="v2-sub">${Object.keys(fb).map(f => `${MZ_FMT[f] || f}: ${fb[f].beitraege}`).join(" · ") || ""}${Object.keys(fb).length ? " Beiträge" : ""}</small>`, "w8");
  const q = a.qualitaet || {}, NAME = { likes: "Likes", shares: "Shares", saves: "Saves", interaktionen: "Interaktionen" };
  const zeile = (pl, k, v) => { const pfeil = v.jetzt == null || v.schnitt == null ? "" : v.jetzt >= v.schnitt ? `<span class="v2-badge ok">↗</span>` : `<span class="v2-badge wartet">↘</span>`;
    return `<tr><td>${pl} · ${NAME[k]}</td><td style="text-align:right">${mzZ1(v.jetzt)}</td><td style="text-align:right">${mzZ1(v.schnitt)}</td><td style="text-align:right;padding-left:4px">${pfeil}</td></tr>`; };
  const qual = tile("Qualität je 1.000 Erreichte", `<div class="v2-tab-scroll"><table class="v2-table"><thead><tr><th>Wert</th><th style="text-align:right">7 Tage</th><th style="text-align:right">Ø davor</th><th></th></tr></thead><tbody>
    ${Object.entries(q.instagram || {}).filter(([k]) => NAME[k]).map(([k, v]) => zeile("IG", k, v)).join("")}${Object.entries(q.facebook || {}).map(([k, v]) => zeile("FB", k, v)).join("")}</tbody></table></div>
    <small class="v2-sub">IG = Instagram je 1.000 erreichte Konten${q.quelle_instagram === "meta_7_tage" ? " (Metas 7-Tage-Wert, jede Person einmal)" : " (Tagessummen)"}, FB = Facebook je 1.000 Zuschauer (Tagessummen); „Ø davor“ = Schnitt der 4 Wochen davor. Zeigt, ob der Inhalt ankommt – unabhängig davon, wie viele ihn gesehen haben.</small>`, "w6");
  const r = a.geld_je_1000, rmx = r ? Math.max(1, ...r.map(x => x.je_1000_usd_cent || 0)) : 1;
  const geld = r ? tile("Geld je 1.000 Aufrufe", `<div class="v2-mz-saeulen">${r.map(x => `<div title="${esc(x.monat)}: ${x.je_1000_usd_cent == null ? "keine Daten" : fremdTxt(Math.round(x.je_1000_usd_cent), "USD")} je 1.000 Aufrufe"><b>${x.je_1000_usd_cent == null ? "–" : (x.je_1000_usd_cent / 100).toLocaleString("de-DE", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " $"}</b><span><i style="height:${x.je_1000_usd_cent ? Math.max(4, x.je_1000_usd_cent * 100 / rmx) : 0}%"></i></span><small>${esc((FIN_MONATE[Number(x.monat.slice(5)) - 1] || "").slice(0, 3))}</small></div>`).join("")}</div>
    <small class="v2-sub">Facebook: geschätzte Einnahmen (Meta, ohne Boni) geteilt durch die Aufrufe der Seite im selben Monat. Keine Buchung.</small>`, "w6") : "";
  const w = a.wachstum || {};
  const reihe = (o) => Object.keys(o || {}).sort().map(d => o[d]);
  const folKurve = (pl, name) => { const v = reihe(w[pl]); return `<div><div class="v2-kv"><span>${name}</span><b>${v.length ? rwZahl(v[v.length - 1]) : "–"}</b></div>${v.length > 1 ? `<small class="v2-sub">${v[v.length - 1] - v[0] >= 0 ? "+" : ""}${rwZahl(v[v.length - 1] - v[0])} in ${v.length} Tagen</small>` : ""}${mzMini(v, MZ_FARBE[pl], name + " Follower")}</div>`; };
  const nw = w.netto_je_woche || [], nmx = Math.max(1, ...nw.flatMap(x => [Math.abs(x.facebook || 0), Math.abs(x.instagram || 0)]));
  const balken = `<div class="v2-mz-netto">${nw.map(x => `<div title="Woche ab ${esc(datumDe(x.woche))}: Facebook ${x.facebook == null ? "–" : rwZahl(x.facebook)} · Instagram ${x.instagram == null ? "–" : rwZahl(x.instagram)}">${["facebook", "instagram"].map(pl => `<i style="height:${x[pl] ? Math.max(3, Math.abs(x[pl]) * 100 / nmx) : 0}%;background:${MZ_FARBE[pl]};opacity:${x[pl] < 0 ? .45 : 1}"></i>`).join("")}</div>`).join("")}</div>
    <div class="v2-legend" style="flex-wrap:wrap;row-gap:4px"><span style="white-space:nowrap"><i style="background:${MZ_FARBE.facebook}"></i>Facebook</span><span style="white-space:nowrap"><i style="background:${MZ_FARBE.instagram}"></i>Instagram</span><span style="white-space:nowrap">blass = mehr entfolgt als neu</span></div>`;
  const wachs = tile("Follower-Wachstum", `<div class="v2-mz-zwei">${folKurve("facebook", "Facebook")}${folKurve("instagram", "Instagram")}</div>
    <h3 class="v2-h3">Netto neue Follower je Woche (12 Wochen)</h3>${nw.some(x => x.facebook != null || x.instagram != null) ? balken : `<small class="v2-sub">Noch keine Wochenwerte.</small>`}
    <small class="v2-sub">Follower je Tag seit Beginn der Sicherung (bis 90 Tage).</small>`, "w12");
  return neue + mix + qual + geld + wachs;
}
async function mzBeitragDetail(pl, id) {   // MZ9: Detail eines Postings mit Kurven aus allen gesicherten Staenden
  const v = await jget(`/api/reichweite/beitrag/${encodeURIComponent(pl)}/${encodeURIComponent(id)}`);
  if (!v || !v.staende) { openModal("Beitrag", emptyRow("Zu diesem Beitrag sind keine Stände gespeichert."), true); return; }
  const s = v.staende, letzt = s[s.length - 1], w = letzt.werte || {};
  const aufr = (x) => x.werte.views ?? x.werte.fb_reels_total_plays ?? x.werte.post_media_view ?? null;
  const reich = (x) => x.werte.reach ?? x.werte.post_total_media_view_unique ?? null;
  const FMT = { REEL: "Reel", REELS: "Reel", FEED: "Bildbeitrag", CAROUSEL_ALBUM: "Karussell", added_photos: "Foto", added_video: "Video", VIDEO: "Story", IMAGE: "Story" };
  const kz = [["Aufrufe", aufr(letzt)], ["Reichweite", reich(letzt)], ["Interaktionen", letzt.interaktionen], ["Engagement (Follower)", letzt.er_follower, "%"], ["je Erreichte", letzt.er_reichweite, "%"],
    ["Ø Wiedergabe", w.ig_reels_avg_watch_time ?? w.post_video_avg_time_watched, "s"]].filter(([, x]) => x != null);
  const kpis = `<div class="v2-grid">${tile("Letzter Stand · " + String(letzt.ts || letzt.stand_am).replace("T", " ").slice(0, 16), `<div class="v2-mz-kpis">${kz.map(([n, x, e]) => `<div><small class="v2-sub">${esc(n)}</small><div class="v2-kpi" style="font-size:24px">${e === "%" ? mzPz(x) : e === "s" ? (x / 1000).toLocaleString("de-DE", { maximumFractionDigits: 1 }) + " s" : rwZahl(x)}</div></div>`).join("")}</div>`, "w12")}</div>`;
  const kurve = (titel, f) => { const pkt = s.map(x => ({ h: x.alter_stunden, v: f(x) })).filter(q => q.h != null && q.v != null);
    if (pkt.length < 2) return tile(titel, `<small class="v2-sub">Kurve ab dem zweiten gesicherten Stand.</small>`, "w6");
    const B = 600, H = 150, hx = Math.max(1, ...pkt.map(q => q.h)), vx = Math.max(1, ...pkt.map(q => q.v));
    const x = (h) => 4 + h / hx * (B - 8), y = (v) => H - 6 - v / vx * (H - 16);
    return tile(titel, `<svg class="v2-sm-kurve" viewBox="0 0 ${B} ${H}" preserveAspectRatio="none" role="img" aria-label="${esc(titel)}">
      <polyline points="${pkt.map(q => `${x(q.h).toFixed(1)},${y(q.v).toFixed(1)}`).join(" ")}" fill="none" stroke="${MZ_FARBE[pl] || "var(--v2-accent)"}" stroke-width="2" vector-effect="non-scaling-stroke"/>
      ${pkt.map(q => `<circle cx="${x(q.h).toFixed(1)}" cy="${y(q.v).toFixed(1)}" r="6" fill="transparent"><title>nach ${mzZ1(q.h)} Std.: ${rwZahl(q.v)}</title></circle>`).join("")}</svg>
      <small class="v2-sub">x: Stunden seit Veröffentlichung (bis ${mzZ1(hx)} Std.) · ${pkt.length} Stände · höchster Wert ${rwZahl(vx)}</small>`, "w6"); };
  const ret = w.retention && w.retention.length > 1 ? tile("Zuschauer-Kurve (je Sekunde)", (() => { const r = w.retention, B = 600, H = 150;
      return `<svg class="v2-sm-kurve" viewBox="0 0 ${B} ${H}" preserveAspectRatio="none" role="img" aria-label="Anteil Zuschauer je Sekunde"><polyline points="${r.map((v, i) => `${(4 + i * (B - 8) / (r.length - 1)).toFixed(1)},${(H - 6 - v * (H - 16)).toFixed(1)}`).join(" ")}" fill="none" stroke="${MZ_FARBE.facebook}" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>
      <small class="v2-sub">Anteil der Zuschauer, die nach x Sekunden noch dabei sind · Sekunde 3: ${mzPz((r[3] || 0) * 100)} · Ende (${r.length - 1} s): ${mzPz(r[r.length - 1] * 100)}</small>`; })(), "w12") : "";
  const tab = `<div class="v2-tab-scroll"><table class="v2-table"><thead><tr><th>Stand</th><th style="text-align:right">Alter</th><th style="text-align:right">Aufrufe</th><th style="text-align:right">Reichweite</th><th style="text-align:right">Interaktionen</th><th style="text-align:right">Engagement</th></tr></thead><tbody>
    ${s.slice().reverse().map(x => `<tr><td>${esc(String(x.ts || x.stand_am).replace("T", " ").slice(0, 16))}</td><td style="text-align:right">${x.alter_stunden == null ? "–" : mzZ1(x.alter_stunden) + " Std."}</td><td style="text-align:right">${rwZahl(aufr(x))}</td><td style="text-align:right">${rwZahl(reich(x))}</td><td style="text-align:right">${rwZahl(x.interaktionen)}</td><td style="text-align:right">${mzPz(x.er_follower)}</td></tr>`).join("")}</tbody></table></div>`;
  openModal(`${pl === "facebook" ? "Facebook" : "Instagram"} · ${FMT[v.format] || "Beitrag"} vom ${datumDe(v.datum)}`,
    `${v.link ? `<p><a href="${esc(v.link)}" target="_blank" rel="noopener noreferrer">🔗 Beitrag ansehen</a></p>` : ""}${kpis}
     <div class="v2-grid">${kurve("Aufrufe seit Veröffentlichung", aufr)}${kurve("Interaktionen seit Veröffentlichung", x => x.interaktionen ?? null)}${ret}${tile("Alle gesicherten Stände", tab, "w12")}</div>`, true);
}
// META_ZAHLEN MZ7: Social-Media-Dashboard auf der Bereichs-Startseite (Facebook + Instagram aus den gesicherten Meta-Zahlen)
function smDelta(jetzt, vorher) {
  if (jetzt == null || !vorher) return null;
  const p = Math.round((jetzt - vorher) * 1000 / vorher) / 10;
  return { up: p >= 0, text: `${p >= 0 ? "+" : ""}${String(p).replace(".", ",")} %` };
}
function smKurve(reihe) {   // zwei Reihen (Facebook, Instagram), gemeinsame Skala: beide sind Aufrufe
  const S = [["facebook", "Facebook", "var(--v2-ak-0)"], ["instagram", "Instagram", "var(--v2-ak-2)"]].filter(([k]) => reihe.some(r => r[k] != null));
  if (!S.length || reihe.filter(r => S.some(([k]) => r[k] != null)).length < 2) return `<small class="v2-sub">Die Kurve füllt sich ab der zweiten Nacht.</small>`;
  const B = 600, H = 150, L = 4, max = Math.max(1, ...reihe.flatMap(r => S.map(([k]) => r[k] || 0)));
  const x = (i) => L + i * (B - 2 * L) / (reihe.length - 1), y = (v) => H - 6 - v / max * (H - 16);
  const linien = S.map(([k, , farbe]) => { const pkt = reihe.map((r, i) => r[k] == null ? null : `${x(i).toFixed(1)},${y(r[k]).toFixed(1)}`).filter(Boolean);
    return `<polyline points="${pkt.join(" ")}" fill="none" stroke="${farbe}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>`; }).join("");
  const treffer = reihe.map((r, i) => `<rect x="${(x(i) - (B / reihe.length) / 2).toFixed(1)}" y="0" width="${(B / reihe.length).toFixed(1)}" height="${H}" fill="transparent"><title>${datumDe(r.datum)}: ${S.map(([k, n]) => `${n} ${rwZahl(r[k])}`).join(" · ")}</title></rect>`).join("");
  const legende = `<div class="v2-legend">${S.map(([k, n, f]) => `<span><i style="background:${f}"></i>${n}</span>`).join("")}</div>`;
  return `${legende}<svg class="v2-sm-kurve" viewBox="0 0 ${B} ${H}" preserveAspectRatio="none" role="img" aria-label="Aufrufe je Tag, letzte 28 Tage">
    <line x1="0" x2="${B}" y1="${H - 6}" y2="${H - 6}" stroke="var(--v2-line)" vector-effect="non-scaling-stroke"/>${linien}${treffer}</svg>
    <small class="v2-sub">Höchster Tag ${rwZahl(max)} Aufrufe · ${datumDe(reihe[0].datum)} – ${datumDe(reihe[reihe.length - 1].datum)}</small>`;
}
function smDashboard(m, rw) {
  const d = m && m.dashboard; if (!d) return "";
  const w = d.woche || {}, fb = w.facebook || {}, ig = w.instagram || {};
  const plus = (a, b) => a == null && b == null ? null : (a || 0) + (b || 0);
  const andere = ((rw && rw.plattformen) || []).filter(p => !["facebook", "instagram"].includes(p.id) && p.follower != null);
  const fol = plus(plus(d.follower.facebook, d.follower.instagram), andere.reduce((a, p) => a + p.follower, 0) || null);
  const aufr = plus(fb.aufrufe, ig.aufrufe), aufrV = plus(fb.aufrufe_vorher, ig.aufrufe_vorher);
  const inter = plus(fb.interaktionen, ig.interaktionen), interV = plus(fb.interaktionen_vorher, ig.interaktionen_vorher);
  const netto = plus(fb.follower_netto, ig.follower_netto);
  const je = (a, b) => `Facebook ${rwZahl(a)} · Instagram ${rwZahl(b)}`;
  const leer = !fb.tage && !ig.tage;
  const FMT = { REEL: "Reel", REELS: "Reel", FEED: "Beitrag", added_photos: "Foto", added_video: "Video", CAROUSEL_ALBUM: "Karussell" };
  const b = d.bester, e = d.einnahmen;
  const rechts = `${b ? `<div class="v2-kv"><span>Bester Beitrag (7 Tage)</span><b>${rwZahl(b.aufrufe)} Aufrufe</b></div>
      <small class="v2-sub">${b.plattform === "facebook" ? "Facebook" : "Instagram"} · ${esc(FMT[b.format] || "Beitrag")} vom ${esc(datumDe(b.datum))}${b.id ? ` · <button class="v2-btn sm" data-act="mz-beitrag" data-pl="${esc(b.plattform)}" data-id="${esc(b.id)}">📈 Verlauf</button>` : ""}${b.link ? ` · <a href="${esc(b.link)}" target="_blank" rel="noopener noreferrer">🔗 ansehen</a>` : ""}</small>` : `<small class="v2-sub">Noch kein Beitrag aus den letzten 7 Tagen gesichert.</small>`}
    ${e ? `<div class="v2-kv" style="margin-top:10px"><span>Facebook-Einnahmen ${esc(FIN_MONATE[Number(e.monat.slice(5)) - 1] || e.monat)}</span><b>${e.tage ? fremdTxt(e.usd_cent, "USD") : "–"}</b></div>
      <small class="v2-sub">Meta-Schätzung, ${e.tage} Tag(e) · Vormonat ${fremdTxt(e.vormonat_usd_cent, "USD")} · keine Buchung</small>` : ""}
    <div class="v2-card-actions" style="margin-top:12px"><button class="v2-btn" data-go="reichweite">📊 Alle Zahlen</button></div>`;
  const er = d.engagement || {}, pz = (x) => x == null ? "–" : String(x).replace(".", ",") + " %";
  const vorher = (m.engagement_verlauf || []).filter(x => x.datum < heuteIso()), vortag = vorher.length ? vorher[vorher.length - 1].gesamt : null;
  const folTile = tile("Follower & Engagement", `<div class="v2-sm-zwei"><div><div class="v2-kpi">${rwZahl(fol)}</div><div class="v2-sub">Follower gesamt</div></div>
      <div><div class="v2-kpi">${pz(er.gesamt)}</div><div class="v2-sub">Engagement-Rate${vortag != null ? ` · Vortag ${pz(vortag)}` : ""}</div></div></div>
    <div class="v2-sub">${je(d.follower.facebook, d.follower.instagram)}${andere.length ? " · " + andere.map(p => `${p.name} ${rwZahl(p.follower)}`).join(" · ") : ""}</div>
    <div class="v2-sub" title="Interaktionen je Beitrag geteilt durch Follower, Mittel über die Beiträge der letzten 30 Tage (ohne Stories, ohne Beiträge von heute und gestern)">Engagement: Instagram ${pz((er.instagram || {}).rate)} · Facebook ${pz((er.facebook || {}).rate)} · je Beitrag ÷ Follower, 30 Tage</div>`, "w3");
  return `${folTile}
    ${kpiTile("Aufrufe 7 Tage", rwZahl(aufr), smDelta(aufr, aufrV), `${aufrV ? `Vorwoche ${rwZahl(aufrV)} · ` : ""}${je(fb.aufrufe, ig.aufrufe)}`).replace('class="v2-tile ', 'class="v2-tile w3 ')}
    ${kpiTile("Interaktionen 7 Tage", rwZahl(inter), smDelta(inter, interV), `${interV ? `Vorwoche ${rwZahl(interV)} · ` : ""}${je(fb.interaktionen, ig.interaktionen)}`).replace('class="v2-tile ', 'class="v2-tile w3 ')}
    ${kpiTile("Neue Follower 7 Tage", netto == null ? "–" : (netto >= 0 ? "+" : "") + rwZahl(netto), null, `netto (neu minus entfolgt) · ${je(fb.follower_netto, ig.follower_netto)}`).replace('class="v2-tile ', 'class="v2-tile w3 ')}
    ${tile("Aufrufe je Tag · 28 Tage", leer ? emptyRow("Noch keine Tageswerte – LUNA holt sie jede Nacht.") : smKurve(d.reihe || []), "w8")}
    ${tile("Diese Woche", rechts, "w4")}
    ${mzAusbau(m.ausbau)}
    <small class="v2-sub w12" style="grid-column:1/-1">Letzte 7 ganze Tage gegen die 7 davor · Stand ${esc(datumDe(d.stand || ""))} · Facebook und Instagram jede Nacht von Meta.</small>`;
}
async function bereichKopf(b) {
  const k = bereichKontext(), d = await bereichDaten(b, k), hb = await k.hb() || { punkte: [] };
  const naechstes = (hb.punkte || []).filter(p => p.bereich_id === b.id).slice(0, 6);
  let sm = "";                                                         // MZ7: Social-Media-Dashboard
  if (b.id === "content" && darf("trends")) { const [m, rw] = await Promise.all([jget("/api/reichweite/meta"), jget("/api/reichweite")]); sm = smDashboard(m, rw); }
  return `<div class="v2-grid">${sm}${d.kpis.map(([t, z, sub]) => tile(t, `<div class="v2-kpi">${esc(z)}</div><div class="v2-sub">${esc(sub)}</div>`, { 1: "w12", 2: "w6", 3: "w4" }[d.kpis.length] || "")).join("")}
    ${tile("Als Nächstes in diesem Bereich", naechstes.length ? naechstes.map(t => hbZeile(t, false)).join("") : `<div class="v2-check done" style="border:none"><span class="mark">✓</span>Hier wartet nichts auf dich.</div>`, "w12")}</div>`;
}
async function startBereiche(k) {
  const karten = await Promise.all(BEREICHE.filter(b => teilErlaubt(b).length).map(async b => {
    const d = await bereichDaten(b, k);
    return `<button class="v2-bereich-k" data-go="${bereichZiel(b)}"><span class="kopf"><span class="sym">${b.icon}</span>${esc(b.label)}</span>
      <span class="v2-sub">${esc(teilErlaubt(b).map(seitenName).join(", "))}</span>
      <span>${d.zeilen.map(([n, v]) => `<span class="v2-kv"><span>${esc(n)}</span><b>${esc(v)}</b></span>`).join("")}</span></button>`;
  }));
  return `<div class="v2-bereiche-start">${karten.join("")}</div>`;
}
// Bereichs-Startseite (Etappe 1: Spruenge; Etappe 4 ergaenzt Kennzahlen)
async function renderBereich() {
  const b = bereichVon(AKTIV); if (!b) return renderDash();
  const spruenge = `<div class="v2-sprung">${teilErlaubt(b).map(t => { const x = SECTIONS.find(s => s.id === t);
    return `<button class="v2-sprung-k" data-go="${t}"><span class="i">${x.icon}</span><b>${esc(x.label)}</b><small>${esc(TEIL_INFO[t] || "")}</small></button>`; }).join("")}</div>`;
  const oben = typeof bereichKopf === "function" ? await bereichKopf(b) : "";
  if (bereichVon(AKTIV) !== b) return;
  $("#v2-app").innerHTML = secHead(b.icon + " " + b.label) + oben + `<h3 class="v2-h3">Direkt zu</h3>` + spruenge;
}
BEREICHE.forEach(b => { RENDER["b-" + b.id] = renderBereich; });

/* =========================== Bausteine =========================== */
function secHead(title, actions = "", cls = "") { return `<div class="v2-sec-head${cls ? " " + cls : ""}"><h1>${esc(title)}</h1><div class="actions">${actions}</div></div>`; }
// Info-Symbol mit Mouseover-Erklaerung (erscheint neben den drei Punkten an jedem erklaerten Container).
function infoTip(text) { return `<span class="v2-info" tabindex="0">i<span class="v2-info-pop">${esc(text)}</span></span>`; }
// Titel -> Klartext-Erklaerung: welcher Container ist das und was passiert da? (laienverstaendlich)
const TILE_INFO = {
  "Modus": `In welchem Modus LUNA arbeitet: advisory = nur Vorschläge, paper = Übungshandel mit Spielgeld, live = echtes Geld (ist aus).`,
  "Track-Record": `Die Erfolgsbilanz: wie gut LUNAs bisherige Prognosen im Schnitt lagen.`,
  "Richtungsquote": `Wie oft LUNA die Richtung (rauf oder runter) richtig vorhergesagt hat. 50 % = Zufall, höher ist besser.`,
  "Watchlist": `Anzahl der Werte, die LUNA für dich beobachtet (nur ansehen, nicht kaufen).`,
  "💼 Paper-Depot (Alpaca-Sim)": `Übungsdepot mit Spielgeld und echten Kursen. Hier kannst du gefahrlos Kaufen/Verkaufen testen — kein echtes Geld im Spiel.`,
  "🏦 Echtes Depot (manuell)": `Deine echten Bestände, die du selbst einträgst. LUNA bewertet sie live und berät dich — kauft aber nie selbst.`,
  "Watchlist verwalten": `Werte zum Beobachten hinzufügen oder entfernen. Beobachten heißt nur ansehen, nicht kaufen.`,
  "Provider": `Die externen Datenquellen, aus denen LUNA Kurse und Infos zieht. Grün = verbunden.`,
  "Lern-Loop · Fehler-Verlauf": `Zwei FEHLER-Kurven (keine echten Kurse!). „LUNA" = die Vorhersagen von LUNA. „Baseline" = ein Dummy, der stur sagt „der Kurs bleibt gleich" — die Messlatte. Gezeigt wird, wie weit beide im Schnitt danebenlagen: je tiefer, desto besser. LUNA ist nur dann wirklich gut, wenn die LUNA-Linie UNTER der Baseline liegt.`,
  "Je Anlageklasse": `Wie treffsicher LUNAs Prognosen je Anlage-Art sind (Aktie/ETF/Krypto). „Treffer" = Richtung stimmte.`,
  "Signal-Attribution": `Welche Signale (z. B. Momentum, Trend) wie oft richtig lagen — zeigt, worauf LUNAs Ideen beruhen.`,
  "Je Modell-Version": `Vergleich von LUNAs verschiedenen Prognose-Modellen: welche Version besser abschneidet.`,
  "Marktdrift-Kontrolle (Insider vs. Markt)": `Prüft, ob Aktienkäufe von Firmen-Insidern (z. B. Vorständen) tatsächlich besser laufen als der Gesamtmarkt.`,
  "Offene Prognosen": `Vorhersagen, deren Ergebnis noch aussteht — sie werden später automatisch überprüft.`,
  "Abweichungs-Register": `Ehrlicher Rückblick: LUNAs Prognose gegen das, was wirklich passierte. Macht Fehler transparent.`,
  "Shortlist (letzter Screen)": `Werte, die LUNAs letzter Marktdurchlauf („Screen") als interessant markiert hat.`,
  "Vorschläge (Risk-geprüft)": `Konkrete Kauf- oder Beobachten-Ideen, die zusätzlich einen Risiko-Check durchlaufen haben. Kein Gewinnversprechen.`,
  "Insider-Signale (SEC Form 4)": `Wenn Firmen-Chefs eigene Aktien kaufen (offizielle US-Meldung „Form 4") — oft ein Vertrauenssignal.`,
  "Autonomie-Leitplanken": `Die Sicherheits-Grenzen, in denen LUNA (nur im Paper-Modus) selbst handeln dürfte: max. Einsatz, Stop-Loss usw.`,
};
function tile(title, inner, cls = "", extraHead = "") {
  const info = TILE_INFO[title] ? infoTip(TILE_INFO[title]) : "";
  const tools = extraHead || `<span class="dots">···</span>`;
  return `<div class="v2-tile ${cls}"><div class="v2-tile-h"><span class="t">${esc(title)}</span><span class="v2-tile-tools">${info}${tools}</span></div>${inner}</div>`;
}
function kpiTile(title, big, delta, sub, spark) {
  const d = delta ? `<span class="delta ${delta.up ? "up" : "down"}">${delta.up ? "↗" : "↘"} ${esc(delta.text)}</span>` : "";
  return tile(title, `<div class="v2-kpi">${esc(big)} ${d}</div>${sub ? `<div class="v2-sub">${esc(sub)}</div>` : ""}${spark || ""}`);
}
const emptyRow = (t) => `<div class="v2-empty">${esc(t)}</div>`;

/* Antrags-Beschreibung sauber strukturieren: Sektionen (IDEE (..)/MACHBARKEIT (CTO)/KOSTEN (CFO)/QUELLEN,
   getrennt durch Leerzeilen) mit Label-Kopf + Absatz rendern, statt allem als Textwust. */
function fmtBeschreibung(text) {
  const t = String(text == null ? "" : text).trim();
  if (!t) return "<i>keine Beschreibung</i>";
  const H = 'style="font-weight:700;font-size:.72rem;letter-spacing:.05em;text-transform:uppercase;opacity:.55;margin-top:.75rem"';
  const B = 'style="white-space:pre-wrap;margin-top:.15rem;line-height:1.5"';
  return t.split(/\n\s*\n/).map(b => b.trim()).filter(Boolean).map(b => {
    const i = b.indexOf("\n");
    const head = (i === -1 ? b : b.slice(0, i)).trim();
    const body = (i === -1 ? "" : b.slice(i + 1)).trim();
    if (/^(IDEE|MACHBARKEIT|KOSTEN|QUELLEN|BEFUND)\b/i.test(head) && body)
      return `<div ${H}>${esc(head)}</div><div ${B}>${esc(body)}</div>`;
    return `<div style="white-space:pre-wrap;margin-top:.6rem;font-weight:600">${esc(b)}</div>`;  // Einzeiler (💶/↻)
  }).join("");
}
/* Kurzer, sauberer Karten-Teaser: die IDEE-Kernaussage (fallback: ganzer Text). */
function antragPreview(text) {
  const t = String(text == null ? "" : text);
  const m = t.match(/^IDEE\b[^\n]*\n([\s\S]*?)(?:\n\s*\n|$)/mi);
  return esc((m ? m[1] : t).trim()) || "<i>keine Beschreibung</i>";
}
function tabs(sec, list) {
  const cur = SUBTAB[sec] || list[0][0];
  return `<div class="v2-tabs">${list.map(([id, lbl]) => `<button class="${id === cur ? "active" : ""}" data-tab="${sec}:${id}">${esc(lbl)}</button>`).join("")}</div>`;
}
/* Detail-Overlay (ersetzt WinBox-Fenster) */
function openModal(title, html, breit = false) {   // breit = ganze Seite (z. B. Angebots-Editor)
  FORM_GEAENDERT = false;
  let m = $("#v2-modal"); if (!m) { m = document.createElement("div"); m.id = "v2-modal"; document.body.appendChild(m); }
  m.innerHTML = `<div class="v2-modal-back" data-modal-close></div><div class="v2-modal-card${breit ? " breit" : ""}"><header><b>${esc(title)}</b><button class="v2-icon" data-modal-close>✕</button></header><div class="v2-modal-body">${html}</div></div>`;
  m.hidden = false;
}
const formUngespeichert = () => FORM_GEAENDERT && !!document.querySelector("#v2-modal .v2-an-editor:not(.gesperrt)");
function closeModal() { const m = $("#v2-modal"); if (m && !m.hidden) {
  if (formUngespeichert() && !confirm("Im Formular gibt es ungespeicherte Änderungen. Wirklich schließen?")) return;
  FORM_GEAENDERT = false; m.hidden = true; seiteAktualisieren(); } }   // Aenderungen im Fenster -> Seite sofort aktuell

/* Fehler-Verlauf-Chart (LUNA vs. Baseline): breiten-bewusst gerendert -> KEINE Streckung.
   viewBox-Breite = Container-Pixelbreite -> 1:1-Abbildung (Achsen/Text unverzerrt). ResizeObserver wie V1. */
function chartMount() {
  return `<div class="v2-trend"></div><div class="v2-legend"><span><i style="background:var(--v2-accent)"></i>LUNA</span><span><i style="background:var(--v2-faint)"></i>Baseline</span></div>`;
}
function mountTrends() {
  const els = document.querySelectorAll(".v2-trend"); if (!els.length) return;
  els.forEach(drawTrend);
  if (!_trendRO) _trendRO = new ResizeObserver(es => es.forEach(e => drawTrend(e.target)));
  try { _trendRO.disconnect(); els.forEach(el => _trendRO.observe(el)); } catch { }
}
function drawTrend(el) {
  const v = _VERLAUF || [];
  if (!v.length) { el.innerHTML = `<div class="v2-sub" style="padding:16px 0">Noch kein Fehler-Verlauf — braucht ausgewertete Prognosen.</div>`; return; }
  const W = Math.max(280, Math.round(el.clientWidth || 600)), H = 168, padL = 34, padR = 12, padT = 12, padB = 24;
  const max = Math.max(1, ...v.flatMap(p => [p.mae_pct || 0, p.baseline_mae_pct || 0])) * 1.1;
  const x = i => padL + (v.length <= 1 ? (W - padL - padR) / 2 : i * (W - padL - padR) / (v.length - 1));
  const y = val => H - padB - ((val || 0) / max) * (H - padT - padB);
  const line = k => v.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(p[k]).toFixed(1)}`).join(" ");
  const grid = [0, .5, 1].map(f => { const t = max * f, yy = y(t).toFixed(1); return `<line x1="${padL}" y1="${yy}" x2="${W - padR}" y2="${yy}" class="v2-cgrid"/><text x="${padL - 6}" y="${+yy + 3}" class="v2-cax" text-anchor="end">${t.toFixed(1)}</text>`; }).join("");
  const xi = v.length > 2 ? [0, Math.floor((v.length - 1) / 2), v.length - 1] : v.map((_, i) => i);
  const xl = xi.map(i => `<text x="${x(i).toFixed(1)}" y="${H - 7}" class="v2-cax" text-anchor="middle">${esc((v[i].woche || "").replace("2026-", ""))}</text>`).join("");
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" class="v2-chart" role="img">${grid}<path d="${line("baseline_mae_pct")}" class="v2-line base"/><path d="${line("mae_pct")}" class="v2-line strat"/>${xl}</svg><div class="v2-ctip" style="display:none"></div>`;
  const svg = el.querySelector("svg"), tip = el.querySelector(".v2-ctip");
  svg.addEventListener("mousemove", ev => { const r = svg.getBoundingClientRect(); let i = Math.round(((ev.clientX - r.left) / r.width * W - padL) / ((W - padL - padR) / Math.max(1, v.length - 1))); i = Math.max(0, Math.min(v.length - 1, i)); const p = v[i]; tip.innerHTML = `<b>${esc((p.woche || "").replace("2026-", ""))}</b> · LUNA ${(p.mae_pct || 0).toFixed(1)}% · Baseline ${(p.baseline_mae_pct || 0).toFixed(1)}%`; tip.style.display = "block"; tip.style.left = Math.max(0, Math.min(r.width - 200, ev.clientX - r.left - 60)) + "px"; });
  svg.addEventListener("mouseleave", () => { tip.style.display = "none"; });
}
function balken(obj, suffix = "Treffer") {
  return Object.entries(obj || {}).map(([k, a]) =>
    `<div class="v2-bar-row"><span class="lbl">${esc(k)}</span><div class="v2-bar"><i style="width:${Math.round((a.richtungsquote || 0) * 100)}%"></i></div>
      <span class="val">${pct(a.richtungsquote)} ${suffix} · n=${a.n}</span></div>`).join("") || emptyRow("–");
}

/* =========================== Dashboard (bearbeitbar) =========================== */
RENDER.dash = renderDash;
function kpiInner(big, delta, sub, spark) {
  const d = delta ? `<span class="delta ${delta.up ? "up" : "down"}">${delta.up ? "↗" : "↘"} ${esc(delta.text)}</span>` : "";
  return `<div class="v2-kpi">${esc(big)} ${d}</div>${sub ? `<div class="v2-sub">${esc(sub)}</div>` : ""}${spark || ""}`;
}
function dashTile(id, w) {
  const clickable = !EDIT2 && w.link;
  const linkAttr = clickable ? (w.link.startsWith("go:") ? `data-go="${w.link.slice(3)}"` : `data-tab="${w.link.slice(4)}"`) : "";
  const a11y = clickable ? `role="button" tabindex="0" aria-label="${esc(w.aria || DASH2_TITEL[id])}"` : `role="region" aria-label="${esc(w.aria || DASH2_TITEL[id])}"`;
  const cls = "v2-tile " + (w.span || "") + (clickable ? " klick" : "") + (EDIT2 ? " editing" : "");
  const rightHead = EDIT2 ? `<button class="v2-wx" data-whide2="${id}" title="Ausblenden" aria-label="Widget ausblenden">✕</button>`
    : (w.link ? `<span class="dots go" aria-hidden="true">›</span>` : `<span class="dots" aria-hidden="true">···</span>`);
  const grip = EDIT2 ? `<span class="v2-grip" title="Ziehen zum Anordnen">⠿</span>` : "";
  return `<div class="${cls}" data-wid="${id}" ${EDIT2 ? 'draggable="true"' : linkAttr + " " + a11y}>
    <div class="v2-tile-h"><span class="t">${grip}${esc(DASH2_TITEL[id])}</span>${rightHead}</div>${w.html}</div>`;
}
function dash2Tray(W) {
  const hid = DASH2.order.filter(id => W[id] && DASH2.hidden.includes(id));
  return `<div class="v2-tray"><b>Ausgeblendet:</b> ${hid.length ? hid.map(id => `<button class="v2-btn" data-wadd2="${id}">＋ ${esc(DASH2_TITEL[id])}</button>`).join("") : `<span class="v2-sub">nichts ausgeblendet</span>`}</div>`;
}
async function renderDash() {
  let TODOS;
  [STATE, OVERVIEW, LOOP, TODOS] = await Promise.all([jget("/api/state"), jget("/api/overview"), jget("/api/investment/loop"), jget("/api/handlungsbedarf")]);
  TODOS = TODOS || { punkte: [], zaehler: { gesamt: 0, dringend: 0, woche: 0, spaeter: 0 }, bereiche: {} };
  GLOCKE_N = TODOS.zaehler.dringend || 0; glockeZeigen();
  STATE = STATE || {}; OVERVIEW = OVERVIEW || {}; LOOP = LOOP || {}; _VERLAUF = LOOP.verlauf || [];
  const g = (LOOP.kennzahlen && LOOP.kennzahlen.gesamt) || {};
  const antraege = STATE.antraege || [], provs = OVERVIEW.providers || [];
  const connected = Number(OVERVIEW.providers_connected) || provs.filter(p => p.konfiguriert || p.connected).length;
  const provFrac = provs.length ? connected / provs.length : 0;
  const budget = OVERVIEW.monatsbudget || firstOf(STATE.finance || {}, ["monatsbudget", "budget"], "–");
  const aktiv = STATE.aktivitaet || [], meld = STATE.meldungen || [], research = STATE.research || [];
  const schritte = [
    { t: "Datenquellen verbunden", done: connected > 0 }, { t: "Investment-Loop aktiv", done: !!(LOOP.panel && LOOP.panel.symbole) },
    { t: "Team eingerichtet", done: (OVERVIEW.counts && OVERVIEW.counts.wissen != null) }, { t: "Budget gesetzt", done: budget && budget !== "–" }];
  const doneN = schritte.filter(s => s.done).length;
  const policy = [{ t: "Datenquellen verbunden", ok: provFrac >= .5 }, { t: "Freigabe-Tore aktiv", ok: true }, { t: "Security-Audit täglich", ok: true }];
  const live = aktiv.slice(0, 8).map(a => `<tr><td><b>${esc(String(firstOf(a, ["akteur", "titel", "name"], "Ereignis")))}</b> ${esc(String(firstOf(a, ["aktion", "text"], "")).slice(0, 70))}</td><td>${esc(zeitKurz(firstOf(a, ["ts", "zeit", "erstellt_am"], "")))}</td><td><span class="v2-badge live">Live</span></td></tr>`).join("") || `<tr><td colspan="3" class="v2-empty">Noch keine Aktivität.</td></tr>`;

  // Freigaben-HERO: Zahl + Top-3 offene Antraege mit Inline-Aktion (Progressive Disclosure statt nur Zaehler).
  const topFreig = antraege.slice(0, 3).map(x => `<div class="v2-list-row">
      <span class="v2-badge ${badgeCls(x.status || "eingereicht")}">${esc(x.status || "eingereicht")}</span>
      <div class="grow"><b>${esc(x.titel || "Antrag")}</b><small>${esc(x.von || "")}${x.kategorie ? " · " + esc(x.kategorie) : ""}</small></div>
      ${(x.status === "eingereicht") ? `<button class="v2-btn ok sm" data-act="antrag-freigeben" data-id="${esc(x.id)}" title="Freigeben">✓</button>` : ""}
      <button class="v2-btn sm" data-act="antrag-detail" data-id="${esc(x.id)}" title="Details">›</button></div>`).join("")
    || `<div class="v2-check done" style="border:none"><span class="mark">✓</span>alles freigegeben — nichts offen</div>`;
  const freigInner = `<div class="v2-kpi">${antraege.length} <span class="delta ${antraege.length ? "down" : "up"}">${antraege.length ? "wartet" : "frei"}</span></div>
    <div class="v2-hero-list">${topFreig}</div>
    ${antraege.length > 3 ? `<button class="v2-linkbtn" data-go="freigaben">Alle ${antraege.length} ansehen ›</button>` : ""}`;
  const miniList = (arr, keys, sub) => arr.slice(0, 2).map(x => `<div class="v2-mini"><b>${esc(String(firstOf(x, keys, "—")).slice(0, 54))}</b>${sub ? `<small>${esc(String(firstOf(x, sub, "")).slice(0, 40))}</small>` : ""}</div>`).join("") || `<div class="v2-sub">nichts offen</div>`;

  const W = {
    todos: { span: "w12", link: null, aria: `Handlungsbedarf: ${TODOS.zaehler.gesamt}`, html: handlungKompakt(TODOS) },
    freigaben: { span: "w4 tall", link: null, aria: `Offene Freigaben: ${antraege.length}`, html: freigInner },
    loop: { span: "w8 tall", link: "go:investment", aria: `Investment Lern-Loop, Richtungsquote ${g.n ? pct(g.richtungsquote) : "keine Daten"}`, html: `<div class="v2-kpi">${g.n ? pct(g.richtungsquote) : "–"} <span class="delta ${(g.anteil_besser_baseline || 0) >= .5 ? "up" : "down"}">${g.n ? pct(g.anteil_besser_baseline) + " schlägt Baseline" : ""}</span></div><div class="v2-sub">Richtungsquote · MAE ${num(g.mae_pct)} vs Baseline ${num(g.baseline_mae_pct)} · n=${g.n || 0}</div>${chartMount()}` },
    budget: { span: "", link: null, aria: `Monatsbudget ${budget}`, html: kpiInner(String(budget), null, "aus finance/budget.md") },
    trefferquote: { span: "", link: "go:investment", aria: `Prognose-Trefferquote ${g.n ? pct(g.richtungsquote) : "keine Daten"}`, html: kpiInner(g.n ? pct(g.richtungsquote) : "–", g.n ? { up: (g.anteil_besser_baseline || 0) >= .5, text: pct(g.anteil_besser_baseline) + " > Baseline" } : null, g.n ? `n=${g.n} · MAE ${num(g.mae_pct)} vs ${num(g.baseline_mae_pct)}` : "noch keine Auswertung", sparkFromVerlauf(LOOP.verlauf)) },
    provider: { span: "", link: "go:investment", aria: `Provider verbunden ${connected} von ${provs.length}`, html: kpiInner(`${connected}/${provs.length || "–"}`, { up: provFrac >= .5, text: pct(provFrac) }, "externe Datenquellen") },
    compliance: { span: "", link: null, aria: `Compliance-Puls ${pct(provFrac)}`, html: `<div class="v2-gauge">${gaugeSvg(provFrac)}<div class="val">${pct(provFrac)}</div><div class="cap">Anbindungs-Abdeckung</div></div><div class="v2-policy">${policy.map(p => `<div class="row"><span>${esc(p.t)}</span><span class="v2-badge ${p.ok ? "aktiv" : "wartet"}">${p.ok ? "Aktiv" : "Offen"}</span></div>`).join("")}</div>` },
    live: { span: "w12", link: "tab:system:aktivitaet", aria: "Live-Aktivität", html: `<table class="v2-table"><thead><tr><th>Ereignis</th><th>Zeit</th><th>Status</th></tr></thead><tbody>${live}</tbody></table>` },
    schritte: { span: "w4", link: null, aria: `Erste Schritte, ${doneN} von ${schritte.length} erledigt`, html: `<div class="v2-sub">System-Bereitschaft</div><div class="v2-progress"><i style="width:${Math.round(doneN / schritte.length * 100)}%"></i></div>${schritte.map(s => `<div class="v2-check ${s.done ? "done" : ""}"><span class="mark">${s.done ? "✓" : ""}</span>${esc(s.t)}</div>`).join("")}` },
    meldungen: { span: "w4", link: "tab:system:meldungen", aria: `Meldungen: ${meld.length}`, html: `<div class="v2-kpi">${meld.length} <span class="v2-sub" style="font-size:12px">ungelesen</span></div><div class="v2-hero-list">${miniList(meld, ["text"], ["abteilung"])}</div>` },
    research: { span: "w4", link: "tab:system:research", aria: `Research-Tickets: ${research.length}`, html: `<div class="v2-kpi">${research.length} <span class="v2-sub" style="font-size:12px">offen</span></div><div class="v2-hero-list">${miniList(research, ["frage", "titel"], ["abteilung", "status"])}</div>` },
  };
  const hbKachel = darf("finanzen") ? tile("⚡ Handlungsbedarf", handlungKompakt(TODOS), "w8")
      + tile("⏱ Zeit", `<div id="v2-zeit-kachel" class="v2-zeit-kachel">${zeitKachelInhalt()}</div>`, "w4")
    : tile("⚡ Handlungsbedarf", handlungKompakt(TODOS), "w12");
  delete W.todos;                                            // Handlungsbedarf steht fest oben (Etappe 4)
  const order = DASH2.order.filter(id => W[id] && !DASH2.hidden.includes(id));
  const bereiche = await startBereiche(bereichKontext({ hbDaten: TODOS, loopDaten: LOOP }));
  if (AKTIV !== "dash") return;
  const stunde = new Date().getHours(), gruss = stunde < 11 ? "Guten Morgen" : stunde < 18 ? "Hallo" : "Guten Abend";
  const editBtn = `<button class="v2-btn ${EDIT2 ? "pri" : ""}" data-editdash>${EDIT2 ? "✓ Fertig" : "✎ Anpassen"}</button>`;
  $("#v2-app").innerHTML = `
    <div class="v2-welcome"><div class="v2-welcome-row"><div><h1>${gruss}, ${esc(ME.display_name || "CEO")}</h1>
      <p>Was ansteht und wo du hinwillst.</p></div></div></div>
    <div class="v2-grid">${hbKachel}</div>
    ${bereiche}
    <div class="v2-sec-head v2-dash-kopf"><h2>Dein Dashboard</h2><div class="actions">${editBtn}</div></div>
    <div class="v2-grid ${EDIT2 ? "editing" : ""}">${order.map(id => dashTile(id, W[id])).join("")}</div>
    ${EDIT2 ? dash2Tray(W) : ""}`;
  mountTrends();
}
/* To-dos des Tagesbetriebs (Belege, Rechnungen, Angebote, Aufträge, CRM, Reels) -- zusammengefasst je Bereich.
   Erledigt wird durch die eigentliche Arbeit („Öffnen“) oder direkt („✓ …“); LUNA löscht dazugehörige Kalendertermine. */
// Handlungsbedarf (LUNA_OS_UI_ROADMAP Etappe 3): alle Punkte aus allen Bereichen, nach Stufe
const STUFEN = [["dringend", "Dringend", "überfällig, heute oder Störung"], ["woche", "Diese Woche", "fällig in 7 Tagen oder wartet auf dich"], ["spaeter", "Wenn Zeit ist", "ohne Termin"]];
let HB_FILTER = "";
function hbZeile(t, mitBereich) {
  const b = BEREICHE.find(x => x.id === t.bereich_id);
  const termin = t.faellig ? `<span class="v2-badge ${t.stufe === "dringend" ? "err" : "neutral"}">${t.stufe === "dringend" ? (t.faellig < heuteIso() ? "überfällig" : "heute") : esc(datumDe(t.faellig))}</span>` : "";
  return `<div class="v2-list-row v2-hb-zeile"><span>${t.icon}</span><div class="grow"><b class="v2-todo-titel" role="button" tabindex="0" title="Öffnen" data-act="todo-oeffnen" data-val="${esc(t.act)}" data-id="${esc(t.act_id || "")}">${esc(t.titel)}</b><small>${esc(t.detail || "")}${mitBereich && b ? ` · ${b.icon} ${esc(b.label)}` : ""}</small></div>
    ${termin}${t.erledigen ? `<button class="v2-btn ok sm" data-act="todo-erledigen" data-val="${esc(t.erledigen.pfad)}" data-schluessel="${esc(t.erledigen.schluessel || "")}">${esc(t.erledigen.label)}</button>` : ""}
    <button class="v2-btn sm" data-act="todo-oeffnen" data-val="${esc(t.act)}" data-id="${esc(t.act_id || "")}">Öffnen ›</button></div>`;
}
function hbChips(z) {
  return `<span class="v2-hb-chips">${STUFEN.map(([k, n]) => `<span class="v2-badge ${k === "dringend" && z[k] ? "err" : k === "woche" && z[k] ? "warn" : "neutral"}">${z[k] || 0} ${n}</span>`).join("")}</span>`;
}
function handlungKompakt(d) {
  const z = d.zaehler || {}, dr = (d.punkte || []).filter(p => p.stufe === "dringend");
  if (!z.gesamt) return `<div class="v2-check done" style="border:none"><span class="mark">✓</span>Alles erledigt — nichts wartet auf dich.</div>`;
  const naechste = dr.length ? dr : (d.punkte || []).slice(0, 3);
  return `<div class="v2-hb-kopf"><div class="v2-kpi">${z.gesamt}</div>${hbChips(z)}</div>
    <div class="v2-sub">${dr.length ? "Dringend:" : "Nichts dringend. Als Nächstes:"}</div>
    <div class="v2-todo-liste">${naechste.slice(0, 6).map(t => hbZeile(t, true)).join("")}</div>
    <button class="v2-btn" data-go="handlung">Alle ${z.gesamt} Punkte anzeigen ›</button>`;
}
async function renderHandlung() {
  const d = await jget("/api/handlungsbedarf");
  if (AKTIV !== "handlung") return;
  if (!d) { $("#v2-app").innerHTML = secHead("⚡ Handlungsbedarf") + emptyRow("Nicht erreichbar."); return; }
  const liste = (d.punkte || []).filter(p => !HB_FILTER || p.bereich_id === HB_FILTER);
  const filter = `<div class="v2-tabs" role="group" aria-label="Nach Bereich filtern"><button class="${!HB_FILTER ? "active" : ""}" data-act="hb-filter" data-val="">Alle · ${d.zaehler.gesamt}</button>`
    + BEREICHE.filter(b => d.bereiche[b.id]).map(b => `<button class="${HB_FILTER === b.id ? "active" : ""}" data-act="hb-filter" data-val="${b.id}">${b.icon} ${esc(b.label)} · ${d.bereiche[b.id]}</button>`).join("") + `</div>`;
  const teile = STUFEN.map(([k, n, info]) => { const l = liste.filter(p => p.stufe === k); if (!l.length) return "";
    return tile(`${n} · ${l.length}`, `<div class="v2-sub" style="margin-bottom:6px">${esc(info)}</div>${l.map(t => hbZeile(t, !HB_FILTER)).join("")}`, "w12"); }).join("");
  $("#v2-app").innerHTML = secHead("⚡ Handlungsbedarf") + `<div class="v2-sub" style="margin:-8px 0 14px">Alles, was du tun musst, aus allen Bereichen von LUNA. Erledigtes verschwindet von selbst, sobald LUNA es in der Fachseite sieht.</div>`
    + filter + (teile ? `<div class="v2-grid">${teile}</div>` : emptyRow(HB_FILTER ? "In diesem Bereich ist nichts offen." : "Alles erledigt — nichts wartet auf dich."));
  GLOCKE_N = d.zaehler.dringend || 0; glockeZeigen();
}
RENDER.handlung = renderHandlung;
function sparkFromVerlauf(verlauf) {
  const v = (verlauf || []).slice(-28); if (!v.length) return "";
  const mx = Math.max(...v.map(x => Number(x.mae_pct) || 0), 1);
  return `<div class="v2-spark">${v.map(x => { const h = Math.round((Number(x.mae_pct) || 0) / mx * 100); const gut = (Number(x.mae_pct) || 0) <= (Number(x.baseline_mae_pct) || 0); return `<i class="${gut ? "g" : "a"}" style="height:${Math.max(6, h)}%"></i>`; }).join("")}</div>`;
}
function gaugeSvg(frac) {
  const p = Math.max(0, Math.min(1, frac || 0)), ang = Math.PI * (1 - p), r = 62, cx = 80, cy = 78;
  const x = cx + r * Math.cos(ang), y = cy - r * Math.sin(ang), big = p > 0.5 ? 1 : 0;
  return `<svg viewBox="0 0 160 96" width="180" height="108" aria-hidden="true">
    <path d="M18 78 A62 62 0 0 1 142 78" fill="none" stroke="var(--v2-line-soft)" stroke-width="13" stroke-linecap="round"/>
    <path d="M18 78 A62 62 0 ${big} 1 ${x.toFixed(1)} ${y.toFixed(1)}" fill="none" stroke="url(#gg)" stroke-width="13" stroke-linecap="round"/>
    <defs><linearGradient id="gg" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="var(--v2-orange)"/><stop offset=".6" stop-color="var(--v2-green)"/><stop offset="1" stop-color="var(--v2-blue)"/></linearGradient></defs></svg>`;
}

/* =========================== Freigaben =========================== */
RENDER.freigaben = renderFreigaben;
async function renderFreigaben() {
  STATE = await jget("/api/state") || STATE;
  const a = STATE.antraege || [];
  const cards = a.map(x => {
    const id = x.id, st = x.status || "eingereicht";
    const btns = [
      st === "eingereicht" ? `<button class="v2-btn ok" data-act="antrag-freigeben" data-id="${esc(id)}">✓ Freigeben</button>` : "",
      (st === "eingereicht" || st === "freigegeben") ? `<button class="v2-btn danger" data-act="antrag-ablehnen" data-id="${esc(id)}">✕ Ablehnen</button>` : "",
      (st === "eingereicht" || st === "freigegeben") ? `<button class="v2-btn" data-act="antrag-revidieren" data-id="${esc(id)}">✏️ Revidieren</button>` : "",
      `<button class="v2-btn" data-act="antrag-detail" data-id="${esc(id)}">📄 Details</button>`,
      `<button class="v2-btn" data-act="antrag-mehr" data-id="${esc(id)}">🔍 Mehr Info</button>`,
      `<button class="v2-btn" data-act="antrag-loeschen" data-id="${esc(id)}">🗑 Löschen</button>`,
    ].filter(Boolean).join("");
    return `<div class="v2-card"><div class="v2-card-h"><span class="v2-badge ${badgeCls(st)}">${esc(st)}</span><b>${esc(x.titel)}</b></div>
      <div class="v2-sub">von ${esc(x.von)}${x.kategorie ? " · " + esc(x.kategorie) : ""} · ${esc(id)}</div>
      <div class="v2-desc clamp">${antragPreview(x.beschreibung)}</div><div class="v2-card-actions">${btns}</div></div>`;
  }).join("") || emptyRow("Keine offenen Freigaben — alles erledigt. 🎉");
  const bar = a.length ? `<button class="v2-btn" data-act="antrag-reformat">🔄 Alle neu formatieren</button>` : "";
  $("#v2-app").innerHTML = secHead("Freigaben", bar) + `<div class="v2-cards">${cards}</div>`;
}

/* =========================== Investment (FULL) =========================== */
/* --- Depot-Ansichten: Paper (Alpaca-Sim) + echtes Depot (manuell). Beide read-only. --- */
const KLASSE_LABEL = { aktie: "Aktien", etf: "ETF", krypto: "Krypto" };
function gruppenChips(gruppen, cur) {
  const eintr = Object.entries(gruppen || {});
  if (!eintr.length) return "";
  return `<div class="v2-chips" style="margin:6px 0 10px">` + eintr.map(([k, g]) => {
    const up = (g.gv_abs || 0) >= 0;
    return `<span class="v2-chip"><b>${esc(KLASSE_LABEL[k] || k)}</b> ${geld(g.wert, cur)} <small style="color:${up ? "var(--v2-green)" : "var(--v2-red)"}">${up ? "+" : ""}${geld(g.gv_abs, cur)}</small></span>`;
  }).join("") + `</div>`;
}
function depotTable(positionen, cur, extraCell) {
  const rows = (positionen || []).map(p => {
    const gv = p.gv_abs, col = gv == null ? "var(--v2-muted)" : (gv >= 0 ? "var(--v2-green)" : "var(--v2-red)");
    const perStk = (v) => `<br><small style="color:var(--v2-muted)">à ${geld(v, cur)}</small>`;
    const einstand = geld(p.einstand_wert, cur) + perStk(p.einstand_preis);
    const wert = p.wert == null ? "<i title='Kurs nicht abrufbar'>Kurs fehlt</i>" : geld(p.wert, cur) + (p.kurs ? perStk(p.kurs) : "");
    const gvBetrag = gv == null ? "–" : `${gv >= 0 ? "+" : ""}${geld(gv, cur)}`;
    const gvProzent = gv == null ? "–" : `${p.gv_pct >= 0 ? "+" : ""}${num(p.gv_pct, 1)} %`;
    const x = extraCell ? `<td>${extraCell(p)}</td>` : "";
    return `<tr><td><span class="v2-chip">${esc(KLASSE_LABEL[p.klasse] || p.klasse)}</span></td><td><b>${esc(p.symbol)}</b></td><td>${num(p.stueck, 4)}</td><td>${einstand}</td><td>${wert}</td><td style="color:${col}">${gvBetrag}</td><td style="color:${col}">${gvProzent}</td>${x}</tr>`;
  }).join("") || `<tr><td colspan="${extraCell ? 8 : 7}" class="v2-empty">Keine Positionen.</td></tr>`;
  return `<table class="v2-table"><thead><tr><th>Klasse</th><th>Symbol</th><th>Stück</th><th title="Gesamter Einstandswert (Stück × Ø-Kaufpreis)">Einstand</th><th title="Aktueller Gesamtwert (Stück × aktueller Kurs)">Wert</th><th>G/V</th><th>G/V %</th>${extraCell ? "<th></th>" : ""}</tr></thead><tbody>${rows}</tbody></table>`;
}
function depotPaperTile(pf) {
  if (!pf || !pf.verfuegbar)
    return tile("💼 Paper-Depot (Alpaca-Sim)", emptyRow((pf && pf.grund) || "Paper-Konto nicht verbunden."), "w6");
  const k = pf.konto || {}, cur = k.waehrung || "USD", up = (k.tag_abs || 0) >= 0;
  const head = `<div class="v2-kpi">${geld(k.gesamtwert, cur)} <span class="delta ${up ? "up" : "down"}">${up ? "↗" : "↘"} ${geld(k.tag_abs, cur)} (${num(k.tag_pct, 2)}%)</span></div><div class="v2-sub">Cash ${geld(k.cash, cur)} · Kaufkraft ${geld(k.kaufkraft, cur)} · Positionen ${geld(k.positionswert, cur)}</div>`;
  const order = `<div class="v2-depot-form" style="display:flex;flex-wrap:wrap;gap:6px;margin:10px 0">
      <select id="po-side" class="v2-inp"><option value="buy">Kaufen</option><option value="sell">Verkaufen</option></select>
      <select id="po-klasse" class="v2-inp"><option value="aktie">Aktie/ETF</option><option value="krypto">Krypto</option></select>
      <input id="po-sym" class="v2-inp" placeholder="Symbol (AAPL / bitcoin)" style="width:150px">
      <input id="po-qty" class="v2-inp" type="number" step="any" placeholder="Stück" style="width:90px">
      <button class="v2-btn pri" data-act="paper-order">Order (Paper)</button>
    </div>`;
  const sell = (p) => `<button class="v2-btn sm" data-act="paper-sell" data-id="${esc(p.symbol)}" data-asset="${esc(p.klasse)}" data-val="${esc(p.stueck)}">Verkaufen</button>`;
  return tile("💼 Paper-Depot (Alpaca-Sim)", head + order + gruppenChips(pf.gruppen, cur) + depotTable(pf.positionen, cur, sell), "w6");
}
function txListe(tx, cur) {
  if (!tx || !tx.length) return "";
  const rows = tx.map(t => {
    const sell = t.side === "verkauf";
    return `<div class="v2-list-row"><span class="v2-badge ${sell ? "wartet" : "ok"}">${sell ? "Verkauf" : "Kauf"}</span><div class="grow"><b>${esc(t.symbol)}</b> <small>${num(t.stueck, 4)} × ${geld(t.preis, cur)}${t.gebuehr ? " · Geb. " + geld(t.gebuehr, cur) : ""}${t.datum ? " · " + esc(t.datum) : ""}</small></div><button class="chip-x" data-act="depot-storno" data-id="${esc(t.id)}" title="Buchung stornieren">✕</button></div>`;
  }).join("");
  return `<div class="v2-sub" style="margin:12px 0 4px">Buchungen (neueste zuerst)</div>${rows}`;
}
function depotEchtTile(dp) {
  const s = (dp && dp.summe) || {}, cur = s.waehrung || "USD", up = (s.gv_abs || 0) >= 0;
  const rz = s.realisiert || 0;
  const rzHtml = rz ? ` · realisiert <b style="color:${rz >= 0 ? "var(--v2-green)" : "var(--v2-red)"}">${rz >= 0 ? "+" : ""}${geld(rz, cur)}</b>` : "";
  const head = `<div class="v2-kpi">${geld(s.gesamtwert, cur)} <span class="delta ${up ? "up" : "down"}">${up ? "↗" : "↘"} ${geld(s.gv_abs, cur)} (${num(s.gv_pct, 2)}%)</span></div><div class="v2-sub">Einstand ${geld(s.einstand, cur)}${rzHtml}${s.unbewertet ? " · " + s.unbewertet + " ohne Kurs" : ""} · offene G/V (unrealisiert)</div>`;
  const hinweise = (dp && dp.hinweise) || [];
  const hinweiseHtml = hinweise.length ? `<div style="margin:10px 0">${hinweise.map(h => `<div class="v2-list-row"><span class="v2-badge ${h.signal === "stop" ? "wartet" : "ok"}">${h.signal === "stop" ? "🛑 Stop-Loss" : "🎯 Take-Profit"}</span><div class="grow"><small>${esc(h.text)}</small></div></div>`).join("")}<div class="v2-sub" style="margin-top:4px">LUNA berät — Ausführung machst du selbst in deinem Broker.</div></div>` : "";
  const form = `<div class="v2-depot-form" style="display:flex;flex-wrap:wrap;gap:6px;margin:10px 0">
      <select id="dep-side" class="v2-inp"><option value="kauf">Kauf</option><option value="verkauf">Verkauf</option></select>
      <select id="dep-klasse" class="v2-inp"><option value="aktie">Aktie</option><option value="etf">ETF</option><option value="krypto">Krypto</option></select>
      <input id="dep-sym" class="v2-inp" placeholder="Symbol (AAPL)" style="width:110px">
      <input id="dep-id" class="v2-inp" placeholder="Kurs-Id (Krypto: bitcoin)" style="width:150px">
      <input id="dep-stueck" class="v2-inp" type="number" step="any" placeholder="Stück" style="width:80px">
      <input id="dep-preis" class="v2-inp" type="number" step="any" placeholder="Preis/Stück" style="width:110px">
      <input id="dep-gebuehr" class="v2-inp" type="number" step="any" placeholder="Gebühr" style="width:80px">
      <button class="v2-btn" data-act="depot-trade">Buchen</button>
    </div>`;
  return tile("🏦 Echtes Depot (manuell)", head + hinweiseHtml + form + depotTable((dp && dp.positionen) || [], cur, null) + txListe(dp && dp.transaktionen, cur), "w6");
}
RENDER.investment = renderInvestment;
async function renderInvestment() {
  let PF = null, DP = null;
  [INVEST, LOOP, PF, DP] = await Promise.all([jget("/api/investment"), jget("/api/investment/loop"), jget("/api/investment/portfolio"), jget("/api/investment/depot")]);
  INVEST = INVEST || {}; LOOP = LOOP || {}; _VERLAUF = LOOP.verlauf || [];
  const i = INVEST, g = (LOOP.kennzahlen && LOOP.kennzahlen.gesamt) || {}, mk = LOOP.insider_kontrolle;
  const sc = i.scorecard || {}, h = i.historie || {}, jt = h.je_tabelle || {};
  const scText = sc.ausgewertet ? `${pct(sc.trefferquote)} (${sc.treffer}/${sc.ausgewertet})` : "noch keine Auswertung";
  const histText = h.eintraege_gesamt ? `${h.eintraege_gesamt} Einträge · ${jt.forecasts || 0} Prognosen · ${jt.actuals || 0} ausgewertet · ${jt.screening || 0} Screens` : "noch leer";
  const prov = (i.provider || []).map(p => `<span class="v2-chip ${p.konfiguriert ? "on" : "off"}">${esc(p.name)}</span>`).join(" ");
  const wl = (i.watchlist || []).map(w => `<span class="v2-chip"><b>${esc(w.symbol)}</b> <small>${esc(w.asset)}</small><button class="chip-x" data-act="inv-remove" data-id="${esc(w.symbol)}" title="Entfernen">✕</button></span>`).join("") || "<i>leer</i>";
  const sl = (i.shortlist || []).map(s => { const c = s.veraenderung_pct, v = (c > 0 ? "+" : "") + (c == null ? "?" : Number(c).toFixed(1)) + "%";
    return `<div class="v2-list-row klick" data-act="inv-detail" data-id="${esc(s.symbol)}" data-asset="${esc(s.asset || "aktie")}"><span style="color:${c >= 0 ? "var(--v2-green)" : "var(--v2-red)"};font-weight:700;width:64px">${v}</span><div class="grow"><b>${esc(s.symbol)}</b> <small>${esc(s.asset)} · ${esc(s.quelle)}</small></div><span>›</span></div>`; }).join("") || emptyRow("Noch kein Screen — klick auf Screen jetzt.");
  const sug = (i.vorschlaege || []).map(s => `<div class="v2-list-row klick" data-act="inv-detail" data-id="${esc(s.symbol)}" data-asset="${/^[a-z]/.test(s.symbol || "") && (s.symbol || "").length > 4 ? "krypto" : "aktie"}">
    <span class="v2-badge ${s.risiko_label === "spekulativ" ? "wartet" : "ok"}">${esc(s.risiko_label || "")}</span>
    <div class="grow"><b>${esc((s.aktion || "").toUpperCase())} ${esc(s.symbol)}</b><small>${esc(s.grund || "")} · Konfidenz ${pct(s.konfidenz)}${(s.quellen || []).length ? " · Quelle: " + esc(s.quellen.map(q => /^https?:/.test(q) ? "SEC Form 4" : q).join(", ")) : ""}</small></div><span>›</span></div>`).join("") || emptyRow(i.pause && i.pause.pausiert ? "⏸ Pausiert – Vorschläge werden nur protokolliert." : "Noch keine Vorschläge.");
  const ins = (i.insider || []).map(s => `<div class="v2-list-row"><span class="v2-badge wartet">Insider</span><div class="grow"><b>${esc(s.symbol)}</b> <small>${s.cluster || 1} Insider · ~${s.betrag != null ? esc(s.betrag) : "?"} USD · ${esc(s.rolle || "k.A.")} · Konf. ${pct(s.konfidenz)}${s.datum ? " · " + esc(s.datum) : ""}</small></div>${s.filing_url ? `<a href="${esc(s.filing_url)}" target="_blank" rel="noopener">Form 4 ↗</a>` : ""}</div>`).join("") || emptyRow("Noch keine Insider-Signale — klick auf Insider-Scan.");
  const vers = Object.entries((LOOP.kennzahlen && LOOP.kennzahlen.je_version) || {}).map(([k, a]) =>
    `<div class="v2-list-row"><div class="grow"><b>${esc(k)}</b><small>MAE ${num(a.mae_pct)} vs ${num(a.baseline_mae_pct)} · Richtung ${pct(a.richtungsquote)} · n=${a.n}</small></div><span class="v2-badge ${(a.anteil_besser_baseline || 0) >= .5 ? "ok" : "wartet"}">${pct(a.anteil_besser_baseline)} schlägt Baseline</span></div>`).join("") || emptyRow("Noch keine Versions-Daten.");
  const offen = (LOOP.offene_prognosen || []).slice(0, 12).map(f => { const up = f.richtung === "steigt", dn = f.richtung === "faellt";
    return `<tr><td style="color:${up ? "var(--v2-green)" : dn ? "var(--v2-red)" : "var(--v2-muted)"}">${up ? "▲" : dn ? "▼" : "▬"} ${(f.ziel_return_pct > 0 ? "+" : "") + num(f.ziel_return_pct)}%</td><td><b>${esc(f.symbol)}</b></td><td>${esc(f.asset || "")}</td><td>${pct(f.konfidenz)}</td><td>${esc(f.faellig_am || "")}</td></tr>`; }).join("") || `<tr><td colspan="5" class="v2-empty">Keine offenen Prognosen.</td></tr>`;
  const reg = (LOOP.register || []).slice(0, 10).map(d => `<tr><td style="color:${d.besser_als_baseline ? "var(--v2-green)" : "var(--v2-amber)"}">Δ ${num(d.fehler_abs_pct)}%</td><td><b>${esc(d.symbol)}</b> ${esc(d.asset || "")}</td><td>${num(d.prognose_return_pct)}% → ${num(d.real_return_pct)}%${d.richtungstreffer ? " ✓" : ""}${d.backtest ? " · BT" : ""}</td><td><span class="v2-badge ${d.besser_als_baseline ? "ok" : "wartet"}">${d.besser_als_baseline ? "schlägt Baseline" : "unter Baseline"}</span></td></tr>`).join("") || `<tr><td colspan="4" class="v2-empty">Register noch leer.</td></tr>`;
  const lp = LOOP.leitplanken, lpHtml = lp ? `<div class="v2-lp-status ${lp.autonom_aktiv ? "on" : "off"}"><span class="dot"></span>${lp.autonom_aktiv ? "Autonomes Handeln AKTIV (Modus " + esc(lp.modus) + ")" : "Autonomes Handeln inaktiv — Modus " + esc(lp.modus || "advisory")}</div>${(lp.konfiguration || []).map(c => `<div class="v2-list-row"><div class="grow"><b>${esc(c.label)}</b></div><span>${esc(c.wert)}</span></div>`).join("")}` : emptyRow("–");
  const mkHtml = mk && mk.insider && mk.insider.n ? `
    <div class="v2-list-row"><div class="grow"><b>Insider-Wochen</b><small>n=${mk.insider.n}</small></div><span>Richtung ${pct(mk.insider.richtung_pct)} · schlägt Markt ${pct(mk.insider.schlaegt_markt_pct)} · Ø Alpha ${num(mk.insider.alpha_schnitt_pct)}%</span></div>
    <div class="v2-list-row"><div class="grow"><b>Basisrate (alle Wochen)</b><small>n=${mk.basisrate.n}</small></div><span>Richtung ${pct(mk.basisrate.richtung_pct)} · schlägt Markt ${pct(mk.basisrate.schlaegt_markt_pct)}</span></div>
    <div class="v2-sub">Vorsprung: ${mk.edge_richtung_pp > 0 ? "+" : ""}${mk.edge_richtung_pp} pp Richtung · ${mk.edge_markt_pp > 0 ? "+" : ""}${mk.edge_markt_pp} pp schlägt-Markt</div>` : emptyRow("Noch keine Marktdrift-Kontrolle.");
  const actions = `<button class="v2-btn" data-act="inv-sammeln">📥 Jetzt sammeln</button><button class="v2-btn" data-act="inv-backfill">📚 Historie laden</button><button class="v2-btn" data-act="inv-screen">📡 Screen jetzt</button><button class="v2-btn" data-act="inv-insider">🔍 Insider-Scan</button>`;
  $("#v2-app").innerHTML = secHead("Investment", actions) + `
    <div class="v2-grid">
      ${i.pause && i.pause.pausiert ? tile("📈 Investment-Vorschläge", invPauseHtml(i.pause), "w12") : ""}
      ${kpiTile("Modus", esc(i.modus || "–"), null, "Handels-Modus")}
      ${kpiTile("Track-Record", scText.split(" ")[0] || "–", null, scText)}
      ${kpiTile("Richtungsquote", g.n ? pct(g.richtungsquote) : "–", g.n ? { up: (g.anteil_besser_baseline || 0) >= .5, text: pct(g.anteil_besser_baseline) } : null, `n=${g.n || 0} · MAE ${num(g.mae_pct)} vs ${num(g.baseline_mae_pct)}`, sparkFromVerlauf(LOOP.verlauf))}
      ${kpiTile("Watchlist", String((i.watchlist || []).length), null, "beobachtete Werte")}
      ${depotPaperTile(PF)}
      ${depotEchtTile(DP)}
      ${tile("Watchlist verwalten", `<div style="margin-bottom:10px" class="v2-inv-search"><input id="inv-sym" placeholder="Aktie/Krypto suchen & hinzufügen…" autocomplete="off"><div id="inv-suggest" class="v2-suggest"></div></div><div class="v2-chips">${wl}</div>`, "w6")}
      ${tile("Datenquellen", `<div id="inv-quellen"><div class="v2-chips">${prov || "–"}</div></div><div class="v2-sub" style="margin-top:10px">Historie: ${esc(histText)}</div>`, "w6")}
      ${tile("Lern-Loop · Fehler-Verlauf", `<div class="v2-sub">${(LOOP.panel || {}).symbole || 0} Werte · ${(LOOP.panel || {}).snapshots || 0} Snapshots · Modell ${esc(LOOP.modell_version || "")}</div>${chartMount()}`, "w8")}
      ${tile("Je Anlageklasse", balken((LOOP.kennzahlen || {}).je_asset), "w4")}
      ${tile("Signal-Attribution", balken((LOOP.kennzahlen || {}).je_signal), "w6")}
      ${tile("Je Modell-Version", vers, "w6")}
      ${tile("Marktdrift-Kontrolle (Insider vs. Markt)", mkHtml, "w12")}
      ${tile("Offene Prognosen", `<table class="v2-table"><thead><tr><th>Ziel</th><th>Symbol</th><th>Klasse</th><th>Konf.</th><th>fällig</th></tr></thead><tbody>${offen}</tbody></table>`, "w6")}
      ${tile("Abweichungs-Register", `<table class="v2-table"><thead><tr><th>Fehler</th><th>Symbol</th><th>Prognose→real</th><th>Bewertung</th></tr></thead><tbody>${reg}</tbody></table>`, "w6")}
      ${tile("Shortlist (letzter Screen)", sl, "w4")}
      ${tile("Vorschläge (Risk-geprüft)", sug, "w4")}
      ${tile("Insider-Signale (SEC Form 4)", ins, "w4")}
      ${tile("Autonomie-Leitplanken", lpHtml, "w12")}
    </div>`;
  const inp = $("#inv-sym"); if (inp) inp.addEventListener("input", () => invSuche(inp.value));
  mountTrends(); invQuellen();
}
async function invQuellen() {                                     // P2: Investment-Datenquellen mit Stand + Kostenhinweis
  const box = $("#inv-quellen"); if (!box) return;
  const d = await jget("/api/anbieter?bereich=Investment"); if (!d) return;            // ohne Recht: alte Chips bleiben
  box.innerHTML = d.anbieter.map(a => anbieterZeile(a)).join("") + `<small class="v2-sub">Alle Anbieter: LUNA &amp; System → 🔌 Anbieter.</small>`;
}
let _sucheTimer = null;
function invSuche(q) {
  clearTimeout(_sucheTimer); const box = $("#inv-suggest"); if (!box) return; q = (q || "").trim();
  if (q.length < 2) { box.innerHTML = ""; box.classList.remove("open"); return; }
  _sucheTimer = setTimeout(async () => {
    const d = await jget("/api/investment/suche?q=" + encodeURIComponent(q)) || {}; const t = d.treffer || [];
    box.innerHTML = t.length ? t.map(x => `<div data-act="inv-add" data-id="${esc(x.symbol)}" data-asset="${esc(x.asset)}"><b>${esc(x.ticker || x.symbol)}</b> <small>${esc(x.name || "")} · ${esc(x.asset)}</small></div>`).join("") : `<div class="v2-empty">keine Treffer</div>`;
    box.classList.add("open");
  }, 300);
}
async function invDetail(symbol, asset) {
  openModal(symbol, `<div class="v2-empty">Lade Infos zu ${esc(symbol)}…</div>`);
  const d = await jget(`/api/investment/detail?symbol=${encodeURIComponent(symbol)}&asset=${encodeURIComponent(asset || "aktie")}`);
  if (!d) { openModal(symbol, emptyRow("Konnte Infos nicht laden.")); return; }
  const kv = (k, v) => v != null && v !== "" ? `<div class="v2-kv"><span>${esc(k)}</span><b>${esc(v)}</b></div>` : "";
  const kurs = kursChart(d.kurs_historie);
  let body;
  if (asset === "krypto") {
    const i = d.info || {};
    body = i.ok ? `<h3>${esc(i.name)} (${esc(i.symbol)})</h3>${kurs}${kv("Rang", i.rang ? "#" + i.rang : "")}${kv("Preis (EUR)", i.preis_eur)}${kv("Veränderung 24h", (i.veraenderung_pct > 0 ? "+" : "") + num(i.veraenderung_pct, 2) + "%")}${kv("Marktkap. (EUR)", i.marktkap_eur)}${kv("24h-Volumen", i.volumen_eur)}${kv("ATH", i.ath_eur)}${kv("ATL", i.atl_eur)}${i.beschreibung ? `<h3>Über</h3><p>${esc(i.beschreibung)}</p>` : ""}` : emptyRow("Keine Krypto-Infos verfügbar.");
  } else {
    const p = d.profil, q = d.quote, r = d.rsi;
    const news = (d.news || []).map(n => `<div class="v2-list-row"><div class="grow"><b>${esc(n.titel)}</b><small>${esc(n.quelle || "")}</small></div></div>`).join("");
    body = `<h3>${esc((p && p.name) || d.symbol)}</h3>${p ? `<div class="v2-sub">${esc(p.branche || "")}${p.boerse ? " · " + esc(p.boerse) : ""}${p.land ? " · " + esc(p.land) : ""}</div>` : ""}${kurs}
      ${q ? kv("Preis", q.preis) + kv("Veränderung", (q.veraenderung_pct > 0 ? "+" : "") + q.veraenderung_pct + "%") + kv("Tageshoch", q.hoch) + kv("Tagestief", q.tief) : ""}
      ${r ? kv("RSI (14)", r.wert + " · " + r.label) : ""}${p ? kv("Marktkap. (Mio)", p.marktkap_mio) + kv("IPO", p.ipo) : ""}
      ${news ? `<h3>News</h3>${news}` : ""}${(d.hinweise || []).length ? emptyRow(d.hinweise[0]) : ""}`;
  }
  openModal(symbol, body);
}
function kursChart(h) {
  if (!h || h.length < 2) return `<div class="v2-sub">Noch zu wenig Kurs-Historie.</div>`;
  const W = 460, H = 130, pad = 22, closes = h.map(p => p.close), smas = h.map(p => p.sma20).filter(v => v != null);
  const lo = Math.min(...closes, ...(smas.length ? smas : [Infinity])), hi = Math.max(...closes, ...(smas.length ? smas : [-Infinity])), span = (hi - lo) || 1;
  const x = i => pad + (h.length <= 1 ? 0 : i * (W - 2 * pad) / (h.length - 1));
  const y = v => H - pad - ((v - lo) / span) * (H - 2 * pad);
  const path = h.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(p.close).toFixed(1)}`).join(" ");
  const smaPts = h.map((p, i) => p.sma20 != null ? `${x(i).toFixed(1)} ${y(p.sma20).toFixed(1)}` : null).filter(Boolean);
  const smaPath = smaPts.length > 1 ? "M" + smaPts.join(" L") : "";
  return `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" preserveAspectRatio="none" class="v2-chart">${smaPath ? `<path d="${smaPath}" class="v2-line base"/>` : ""}<path d="${path}" class="v2-line strat"/></svg>
    <div class="v2-legend"><span><i style="background:var(--v2-accent)"></i>Kurs ${closes[closes.length - 1]}</span>${smaPts.length ? `<span><i style="background:var(--v2-faint)"></i>SMA-20</span>` : ""}<span class="v2-sub">${esc(h[0].datum)} → ${esc(h[h.length - 1].datum)} · ${h.length} Tage</span></div>`;
}

/* =========================== CRM =========================== */
RENDER.crm = renderCrm;
async function renderCrm() {
  const sub = SUBTAB.crm || "pipeline";
  const [crm, tl] = await Promise.all([jget("/api/crm"), sub === "timeline" ? jget("/api/crm/timeline") : Promise.resolve(null)]);
  const c = crm || {}, u = c.uebersicht || {}, pipe = u.pipeline || {};
  let body;
  if (sub === "timeline") {
    body = tile("Timeline — alle Kanäle", (tl && tl.nachrichten || []).map(m => crmMsg(m, true)).join("") || emptyRow("Noch keine Nachrichten."), "w12");
  } else {
    const pipeHtml = ["neu", "in_gespraech", "angebot", "vereinbart", "abgelehnt"].map(s => `<div class="v2-kv"><span>${esc(s)}</span><b>${pipe[s] || 0}</b></div>`).join("");
    const todos = (c.todos || []).map(t => `<div class="v2-list-row"><span class="v2-badge wartet">To-do</span><div class="grow"><b>${esc(t.firma)}</b><small>${esc(t.vorschlag || "")}${t.begruendung ? " · " + esc(t.begruendung) : ""}</small></div><button class="v2-btn ok" data-act="crm-todo" data-id="${esc(t.id)}">✓ Erledigt</button></div>`).join("") || emptyRow("Keine offenen To-dos.");
    const firmen = (c.firmen || []).map(f => `<div class="v2-list-row klick" data-act="crm-firma" data-id="${esc(f.firma)}"><span class="v2-badge neutral">${esc(f.status)}</span><div class="grow"><b>${esc(f.firma)}</b><small>${esc(f.quelle || "")} · ${f.nachrichten || 0} Nachr.</small></div><span>›</span></div>`).join("") || emptyRow("Noch keine Anfragen — kommt automatisch per Instagram-Webhook.");
    body = `${kpiTile("Firmen gesamt", String(u.firmen_gesamt || 0), null, "im CRM")}${kpiTile("Offene To-dos", String(u.offene_todos || 0), null, "zu erledigen")}
      ${tile("Pipeline", pipeHtml, "w6")}${tile("Offene To-dos", todos, "w6")}${tile("Firmen (nach letztem Kontakt)", firmen, "w12")}`;
  }
  $("#v2-app").innerHTML = secHead("Collab-CRM", `<button class="v2-btn" data-act="crm-sync">🔄 DMs synchronisieren</button>`) + tabs("crm", [["pipeline", "Pipeline & Firmen"], ["timeline", "Timeline"]]) + `<div class="v2-grid">${body}</div>`;
}
function crmMsg(m, mitFirma) {
  return `<div class="v2-list-row"><span title="${esc(m.richtung === "ein" ? "eingehend" : "ausgehend")}">${esc(kanal[m.quelle] || "•").split(" ")[0]}${m.richtung === "ein" ? "⬅︎" : "➡︎"}</span><div class="grow">${mitFirma && m.firma ? `<b>${esc(m.firma)}</b> ` : ""}<b>${esc(m.text)}</b><small>${esc(kanal[m.quelle] || m.quelle || "")}${m.ts ? " · " + esc(m.ts) : ""}</small></div></div>`;
}
async function crmFirma(firma) {
  openModal(firma, `<div class="v2-empty">Lade Verlauf…</div>`);
  const d = await jget("/api/crm/konversation?firma=" + encodeURIComponent(firma));
  openModal(firma, (d && d.nachrichten || []).map(m => crmMsg(m, false)).join("") || emptyRow("Kein Verlauf."));
}

/* =========================== Kunden (Stammdaten, KUNDEN_FINANZEN Etappe 2) =========================== */
// Firmen mit Firmenkundennummer K-…, Ansprechpartner mit AP-…; jede Änderung landet als Eintrag im Verlauf.
const KUNDE_TYP = { kunde: "Kunde", interessent: "Interessent", lieferant: "Lieferant", partner: "Partner" };
const FIRMA_FORM = [["name", "Firmenname *"], ["typ", "Typ", "typ"], ["strasse", "Straße und Hausnummer"], ["plz", "PLZ"], ["ort", "Ort"], ["land", "Land"],
  ["rechnungsmail", "Rechnungs-Mail", "email"], ["telefon", "Telefon"], ["website", "Website"], ["ustid", "USt-IdNr."], ["handelsregister", "Handelsregister (z. B. Amtsgericht Hamburg HRB 12345)"], ["steuernummer", "Steuernummer"],
  ["zahlungsziel_tage", "Zahlungsziel (Tage)", "number"], ["verbraucher", "Privatperson (Verbraucher)?", "janein"],
  ["kundennummer_bei", "Unsere Kundennummer dort"], ["zahlungsweg", "Zahlungsweg (z. B. PayPal, Mastercard •••• 1364, Lastschrift)"],
  ["rechnungs_absender", "Rechnungs-Absender (Mail oder Domain, mit Komma getrennt)"], ["vertraege", "Verträge / Abos / Policen", "vertraege"], ["notiz", "Notiz", "textarea"]];
// Etappe 14: Lieferanten L-, Partner P-, Kunden K- — die Rollennummer steht vorne, frühere Nummern bleiben gültig
const firmaNr = (x) => x.anzeige || x.nummer;
const firmaOption = (x) => `${firmaNr(x)} · ${x.name}`;
const firmaAusText = (t) => { const m = /^\s*([KLP]-\d{5})\s*·\s*(.*)$/.exec(t || ""); return m ? { firma: m[1], name: m[2].trim() } : { firma: "", name: (t || "").trim() }; };
function vertragZeile(v = {}) {
  return `<div class="v2-an-zeile v2-vertrag"><input class="v2-inp vt-bez" placeholder="Bezeichnung (z. B. AppleCare iPhone)" value="${esc(v.bezeichnung || "")}"><input class="v2-inp vt-nr" placeholder="Vertrags-/Policen-Nr." value="${esc(v.nummer || "")}"><input class="v2-inp vt-notiz" placeholder="Notiz (Laufzeit, Kündigung …)" value="${esc(v.notiz || "")}"></div>`;
}
const AP_FORM = [["vorname", "Vorname"], ["nachname", "Nachname"], ["rolle", "Rolle / Position"], ["mail", "Mail", "email"], ["telefon", "Telefon"], ["geburtstag", "Geburtstag (TT.MM., optional)"], ["notiz", "Notiz", "textarea"]];
const FELD_LBL = Object.fromEntries([...FIRMA_FORM, ...AP_FORM].map(([k, l]) => [k, l.replace(" *", "")]).concat([["aktiv", "Aktiv"], ["collab", "Collab zugeordnet"], ["collab_entfernt", "Collab gelöst"], ["firma", "Firma"]]));
let KUNDEN = { firmen: [], collab_ohne_nummer: [] }, KUNDEN_SUCHE = "", _kundenTimer = null;

function formFelder(prefix, spec, werte = {}) {
  return spec.map(([k, lbl, art]) => {
    const v = werte[k] == null ? "" : String(werte[k]);
    let inp;
    if (art === "typ") inp = `<select id="${prefix}-${k}">${Object.entries(KUNDE_TYP).map(([id, l]) => `<option value="${id}" ${(v || "kunde") === id ? "selected" : ""}>${l}</option>`).join("")}</select>`;
    else if (art === "textarea") inp = `<textarea id="${prefix}-${k}" rows="3" class="v2-inp">${esc(v)}</textarea>`;
    else if (art === "vertraege") inp = `<div id="${prefix}-${k}">${(Array.isArray(werte[k]) && werte[k].length ? werte[k] : [{}]).map(vertragZeile).join("")}</div><button class="v2-btn sm" type="button" data-act="vertrag-neu" data-id="${prefix}-${k}">+ Vertrag</button>`;
    else if (art === "janein") inp = `<select id="${prefix}-${k}"><option value="nein">nein — Firma / Unternehmer</option><option value="ja" ${v === "true" || v === "ja" ? "selected" : ""}>ja — Privatperson</option></select>`;
    else inp = `<input id="${prefix}-${k}" type="${art || "text"}" value="${esc(v)}" ${art === "number" ? 'min="0" max="365"' : ""}>`;
    return `<label class="v2-feld"><small>${esc(lbl)}</small>${inp}</label>`;
  }).join("");
}
function formWerte(prefix, spec) {
  const o = {};
  spec.forEach(([k, , art]) => {
    const e = $(`#${prefix}-${k}`); if (!e) return;
    if (art === "vertraege") o[k] = [...e.querySelectorAll(".v2-vertrag")].map(z => ({ bezeichnung: z.querySelector(".vt-bez").value.trim(), nummer: z.querySelector(".vt-nr").value.trim(), notiz: z.querySelector(".vt-notiz").value.trim() })).filter(v => v.bezeichnung || v.nummer);
    else o[k] = e.value.trim();
  });
  return o;
}
function kundenMsg(id, text, ok) { const m = $("#" + id); if (m) { m.textContent = text; m.className = "v2-msg " + (ok ? "ok" : "err"); } }

RENDER.kunden = renderKunden;
async function renderKunden() {
  const sub = SUBTAB.kunden || "firmen";
  const ROLLE = { kunden: "kunde", interessenten: "interessent", lieferanten: "lieferant", partner: "partner" };
  KUNDEN = await jget("/api/crm/kunden" + (KUNDEN_SUCHE ? "?suche=" + encodeURIComponent(KUNDEN_SUCHE) : "")) || { firmen: [], collab_ohne_nummer: [] };
  const alle = KUNDEN.firmen || [], c = KUNDEN.collab_ohne_nummer || [];
  const f = ROLLE[sub] ? alle.filter(x => (x.typ || "kunde") === ROLLE[sub]) : alle;
  let body;
  if (sub === "vorstellungen") body = await vsListe();
  else if (sub === "ideen") body = await ideenListe();
  else if (sub === "collab") {
    body = tile("Collab-Firmen ohne Kundennummer", c.map(x => `<div class="v2-list-row"><span class="v2-badge neutral">${esc(x.status || "")}</span><div class="grow"><b>${esc(x.firma)}</b><small>${esc(kanal[x.quelle] || x.quelle || "")} · ${x.nachrichten || 0} Nachr.${x.letzter_kontakt ? " · " + esc(zeitKurz(x.letzter_kontakt)) : ""}</small></div>
      <button class="v2-btn" data-act="kunde-neu" data-id="${esc(x.firma)}">+ Als Firma anlegen</button><button class="v2-btn" data-act="kunde-collab-zu" data-id="${esc(x.firma)}">Zuordnen…</button></div>`).join("") || emptyRow("Alle Collab-Firmen haben eine Kundennummer."), "w12");
  } else {
    const rows = f.map(x => `<tr class="klick" data-act="kunde-detail" data-id="${esc(x.nummer)}"><td><b>${esc(firmaNr(x))}</b>${firmaNr(x) !== x.nummer ? `<br><small class="v2-sub">früher ${esc(x.nummer)}</small>` : ""}</td><td>${esc(x.name)}${x.aktiv ? "" : ` <span class="v2-badge neutral">inaktiv</span>`}${(x.luecken || []).length && x.typ !== "kunde" ? ` <span class="v2-badge wartet" title="fehlt: ${esc(x.luecken.join(", "))}">⚠️ ${esc(x.luecken.join(", "))} fehlt</span>` : ""}</td><td>${esc(KUNDE_TYP[x.typ] || x.typ || "")}</td><td>${esc([x.plz, x.ort].filter(Boolean).join(" "))}</td><td>${x.ansprechpartner || 0}</td><td>${(x.collab || []).length ? "🤝" : ""}</td></tr>`).join("");
    body = `${kpiTile("Firmen", String(f.filter(x => x.aktiv).length), null, "aktiv")}${kpiTile("Collab ohne Nummer", String(c.length), null, "noch zuzuordnen")}
      ${tile(KUNDEN_SUCHE ? `Treffer für „${KUNDEN_SUCHE}"` : "Firmen", rows ? `<table class="v2-table"><thead><tr><th>Nr.</th><th>Firma</th><th>Typ</th><th>Ort</th><th>Ansprechp.</th><th></th></tr></thead><tbody>${rows}</tbody></table>` : emptyRow(KUNDEN_SUCHE ? "Keine Treffer." : "Noch keine Firma angelegt — oben rechts „+ Neue Firma“."), "w12")}`;
  }
  const actions = `<input id="kunden-suche" class="v2-inp" placeholder="Suchen (Name, Nr., Ort, Ansprechpartner)…" value="${esc(KUNDEN_SUCHE)}" style="width:260px"><button class="v2-btn" data-act="vs-neu">✉️ Neue Mail</button><button class="v2-btn pri" data-act="kunde-neu">+ Neue Firma</button>`;
  const n = (t) => alle.filter(x => (x.typ || "kunde") === t).length;
  $("#v2-app").innerHTML = secHead("Kunden & Lieferanten", actions) + tabs("kunden", [["firmen", `Alle (${alle.length})`], ["kunden", `Kunden (${n("kunde")})`], ["interessenten", `Interessenten (${n("interessent")})`], ["ideen", "💡 Ideen"], ["vorstellungen", "✉️ Vorstellungen"], ["lieferanten", `Lieferanten (${n("lieferant")})`], ["partner", `Partner (${n("partner")})`], ["collab", `Collab ohne Nummer (${c.length})`]]) + `<div class="v2-grid">${body}</div>`;
  const s = $("#kunden-suche");
  if (s) {
    s.addEventListener("input", () => { clearTimeout(_kundenTimer); _kundenTimer = setTimeout(() => { KUNDEN_SUCHE = s.value.trim(); renderKunden().then(() => { const n = $("#kunden-suche"); if (n) { n.focus(); n.setSelectionRange(n.value.length, n.value.length); } }); }, 300); });
  }
}
/* SERIEN_UND_VORSTELLUNG V1/V2: Vorstellungs-Mail an Firmen (Firma beim Senden als Interessent), Ueberblick + Nachfassen */
let VS = { firma: "", nachfassen: false, v: null, textGeaendert: false, idee: null };
async function vsDialog(firma, nachfassen, idee) {
  if (!AN_FIRMEN.length) await belegFormDaten().catch(() => { });
  VS = { firma: firma || "", nachfassen: !!nachfassen, v: null, textGeaendert: false, idee: idee || null };
  const firmen = (AN_FIRMEN || []).filter(f => f.typ !== "lieferant");
  openModal(nachfassen ? "✉️ Nachfassen" : "✉️ Neue Mail an eine Firma", `<div class="v2-form" id="vs-form">
    <label class="v2-feld"><small>Empfänger</small><select class="v2-inp" id="vs-firma"><option value="">Neue Firma (wird beim Senden als Interessent angelegt)</option>${firmen.map(f => `<option value="${esc(f.nummer)}" ${f.nummer === VS.firma ? "selected" : ""}>${esc(f.name)} (${esc(f.nummer)})</option>`).join("")}</select></label>
    <div id="vs-neu" class="v2-form" ${VS.firma ? "hidden" : ""}>
      <label class="v2-feld"><small>Firmenname *</small><input class="v2-inp" id="vs-name" maxlength="200" placeholder="z. B. Kiez Alm Gastro GmbH"></label>
      <div class="v2-an-zeile"><label class="v2-feld"><small>Vorname</small><input class="v2-inp" id="vs-vorname"></label><label class="v2-feld"><small>Nachname</small><input class="v2-inp" id="vs-nachname"></label></div>
      <label class="v2-feld"><small>Website (optional)</small><input class="v2-inp" id="vs-web" inputmode="url" placeholder="https://…"></label></div>
    ${empfBaustein("vs", { an: "" })}
    <div class="v2-an-zeile"><label class="v2-feld"><small>Vorlage</small><select class="v2-inp" id="vs-vorlage"></select></label>
      <label class="v2-modlbl" id="vs-nf-l" hidden><input type="checkbox" id="vs-nf" ${nachfassen ? "checked" : ""}> Nachfassen</label></div>
    <label class="v2-feld"><small>Betreff *</small><input class="v2-inp" id="vs-betreff"></label>
    <label class="v2-feld"><small>Text * (mit deiner Signatur)</small><textarea class="v2-inp" id="vs-text" rows="12"></textarea></label>
    <div class="v2-msg v2-vs-uwg" id="vs-uwg"></div>
    <div class="v2-an-zeile"><label class="v2-feld"><small>Anlass (optional, als Nachweis)</small><select class="v2-inp" id="vs-anlass"><option value="">— keiner —</option></select></label>
      <label class="v2-feld"><small>Notiz zum Anlass</small><input class="v2-inp" id="vs-anlass-notiz" maxlength="300" placeholder="z. B. Gespräch beim Derby, 03.10."></label></div>
    <div class="v2-kv"><span>Absender</span><b id="vs-absender">…</b></div>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="vs-senden" id="vs-senden-knopf">✉️ Jetzt senden</button></div><div class="v2-msg" id="vs-msg"></div></div>`);
  const f = $("#vs-form");
  f.addEventListener("input", (e) => { if (e.target.id === "vs-text" || e.target.id === "vs-betreff") VS.textGeaendert = true; });
  let timer;
  const neuLaden = () => { clearTimeout(timer); timer = setTimeout(() => vsVorschau(), 350); };
  ["vs-name", "vs-vorname", "vs-nachname"].forEach(id => $("#" + id).addEventListener("input", neuLaden));
  if (VS.idee && !VS.firma) { const i = VS.idee, ap = String(i.ansprechpartner || "").trim().split(/\s+/);   // PARTNERLISTE P3
    $("#vs-name").value = i.name; $("#vs-web").value = i.web && !i.web.includes("instagram.com") ? i.web : "";
    if (ap[0]) { $("#vs-vorname").value = ap.length > 1 ? ap.slice(0, -1).join(" ") : ""; $("#vs-nachname").value = ap[ap.length - 1]; }
    if (i.mail) empfSetzen("vs", { an: i.mail, adressen: [] }); }
  $("#vs-firma").addEventListener("change", () => { VS.firma = $("#vs-firma").value; $("#vs-neu").hidden = !!VS.firma; VS.textGeaendert = false; vsVorschau(true); });
  $("#vs-vorlage").addEventListener("change", () => { VS.textGeaendert = false; vsVorschau(); });
  $("#vs-nf").addEventListener("change", () => { VS.nachfassen = $("#vs-nf").checked; VS.textGeaendert = false; vsVorschau(); });
  await vsVorschau(true);
  ($(VS.firma ? "#vs-text" : "#vs-name") || {}).focus?.();
}
async function vsVorschau(empfaenger) {
  const q = new URLSearchParams({ firma: VS.firma, name: ($("#vs-name") || {}).value || "", vorname: ($("#vs-vorname") || {}).value || "",
    nachname: ($("#vs-nachname") || {}).value || "", vorlage: ($("#vs-vorlage") || {}).value || "", nachfassen: VS.nachfassen ? "1" : "0",
    partner: VS.idee && VS.idee.art === "partner" ? "1" : "0" });
  const v = await jget("/api/crm/vorstellung/vorschau?" + q); if (!v || !$("#vs-form")) return;
  VS.v = v;
  if (v.bisher && !VS.nachfassen && empfaenger && VS.firma) { VS.nachfassen = true; $("#vs-nf").checked = true; return vsVorschau(empfaenger); }
  $("#vs-nf-l").hidden = !v.bisher;
  $("#vs-vorlage").innerHTML = (v.vorlagen || []).map(x => `<option value="${esc(x.id)}" ${x.id === v.vorlage ? "selected" : ""}>${esc(x.name)}${x.standard && x.name !== "Standard" ? " (Standard)" : ""}</option>`).join("");
  if (!VS.textGeaendert) { $("#vs-betreff").value = v.betreff; $("#vs-text").value = v.text; }
  if (empfaenger && !(VS.idee && $("#vs-an").value)) empfSetzen("vs", v);
  if ($("#vs-anlass").options.length <= 1) $("#vs-anlass").insertAdjacentHTML("beforeend", Object.entries(v.anlaesse || {}).map(([k, l]) => `<option value="${esc(k)}">${esc(l)}</option>`).join(""));
  $("#vs-uwg").textContent = "⚖️ " + v.hinweis_uwg + (v.bisher ? ` · Diese Firma hast du am ${datumDe(v.bisher)} schon angeschrieben.` : "");
  $("#vs-absender").textContent = v.absender;
  const k = $("#vs-senden-knopf"); k.disabled = !v.bereit; k.title = v.bereit ? "" : "Versand nicht eingerichtet";
}
async function vsSenden(el, trotz) {
  const body = { an: $("#vs-an").value.trim(), betreff: $("#vs-betreff").value.trim(), text: $("#vs-text").value.trim(), anlass: $("#vs-anlass").value,
    anlass_notiz: $("#vs-anlass-notiz").value.trim(), nachfassen: VS.nachfassen, bestaetigt: true, trotz_dublette: !!trotz,
    ...(VS.idee ? { idee: VS.idee.id } : {}) };
  if (VS.firma) body.firma = VS.firma;
  else body.neu = { name: $("#vs-name").value.trim(), vorname: $("#vs-vorname").value.trim(), nachname: $("#vs-nachname").value.trim(), website: $("#vs-web").value.trim() };
  const m = $("#vs-msg");
  if (!confirm(`Mail jetzt an ${body.an} senden?`)) return;
  el.disabled = true; m.className = "v2-msg"; m.textContent = "Sende …";
  const r = await jpost("/api/crm/vorstellung/senden", body); el.disabled = false;
  if (r && r.ok === false && r.dublette) {
    m.className = "v2-msg err";
    m.innerHTML = `${esc(r.hinweis)}<div class="v2-card-actions" style="margin-top:8px">${r.dublette.map(n => `<button class="v2-btn sm" data-act="vs-dublette-nehmen" data-id="${esc(n)}">${esc(((AN_FIRMEN || []).find(f => f.nummer === n) || {}).name || n)} nehmen</button>`).join("")}<button class="v2-btn sm" data-act="vs-trotzdem">Trotzdem neu anlegen</button></div>`;
    return;
  }
  if (!r || r.ok === false) { m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Keine Verbindung."; return; }
  AN_FIRMEN = []; if (AKTIV === "kunden") renderKunden();
  return kundeDetail(r.firma, `✉️ Mail an ${r.an} gesendet${r.neu_angelegt ? " – Firma als Interessent angelegt" : ""}. Antworten meldet LUNA per Telegram.`);
}
/* KONTAKTE K4: freie Mail an Ansprechpartner/Firma (Absender luna@, nils@ ab K5), Senden nur per Klick, Antwort -> Akte (K3) */
let KM = { firma: "", v: null };
async function kmDialog(firma, ap) {
  const d = await jget("/api/crm/kunden/" + encodeURIComponent(firma)); const f = d && d.firma; if (!f) return;
  const aps = (f.ansprechpartner_liste || []).filter(a => a.aktiv || a.nummer === ap);
  KM = { firma: f.nummer, v: null };
  openModal(`✉️ Mail an ${f.name}`, `<div class="v2-form" id="km-form">
    <label class="v2-feld"><small>Ansprechpartner</small><select class="v2-inp" id="km-ap"><option value="">— an die Firma (ohne Ansprechpartner) —</option>${aps.map(a => `<option value="${esc(a.nummer)}" ${a.nummer === ap ? "selected" : ""}>${esc([a.vorname, a.nachname].filter(Boolean).join(" ") || a.nummer)}${a.rolle ? " · " + esc(a.rolle) : ""}${a.mail ? "" : " (keine Mail)"}</option>`).join("")}</select></label>
    ${empfBaustein("km", { an: "" })}
    <label class="v2-feld"><small>Absender</small><select class="v2-inp" id="km-absender"></select></label>
    <label class="v2-feld"><small>Betreff *</small><input class="v2-inp" id="km-betreff" maxlength="200"></label>
    <details class="v2-empf-kopie" id="km-ki"><summary><small>🪄 LUNA formuliert einen Entwurf</small></summary>
      <label class="v2-feld"><small>Stichworte – worum geht es? (nur diese Stichworte gehen an das Modell, keine Namen aus den Stammdaten)</small><textarea class="v2-inp" id="km-stichworte" rows="3" placeholder="z. B. Danke fürs Gespräch beim Derby, Angebot kommt nächste Woche, Termin für Dreh vorschlagen"></textarea></label>
      <div class="v2-card-actions"><button class="v2-btn" data-act="km-entwurf">🪄 Entwurf einsetzen</button></div></details>
    <label class="v2-feld"><small>Text * (mit deiner Signatur)</small><textarea class="v2-inp" id="km-text" rows="12"></textarea></label>
    <div class="v2-feld"><small>Anhänge aus der Akte (optional)</small><div class="v2-empf-liste" id="km-anhaenge"></div></div>
    <div class="v2-tile" id="km-vorschau"></div>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="km-senden" id="km-senden-knopf">✉️ Jetzt senden</button></div><div class="v2-msg" id="km-msg"></div></div>`);
  $("#km-ap").addEventListener("change", () => kmLaden(true));
  $("#km-form").addEventListener("input", kmVorschau); $("#km-form").addEventListener("change", kmVorschau);
  await kmLaden(false);
  ($("#km-betreff") || {}).focus?.();
}
async function kmLaden(nurEmpfaenger) {
  const v = await jget(`/api/crm/kontakt/mail/vorschau?firma=${encodeURIComponent(KM.firma)}&ap=${encodeURIComponent($("#km-ap").value)}`);
  if (!v || !$("#km-form")) return;
  const alt = KM.v; KM.v = v;
  empfSetzen("km", v);
  const t = $("#km-text");
  if (!nurEmpfaenger || !t.value.trim() || (alt && t.value === alt.text)) t.value = v.text;
  else if (alt && t.value.startsWith(alt.anrede)) t.value = v.anrede + t.value.slice(alt.anrede.length);   // Anrede mitziehen
  if (!nurEmpfaenger) {
    $("#km-absender").innerHTML = v.absender.map(a => `<option value="${esc(a.id)}" ${a.frei ? "" : "disabled"} title="${esc(a.hinweis)}">${esc(a.adresse)}${a.frei ? "" : " – nicht eingerichtet"}</option>`).join("");
    $("#km-anhaenge").innerHTML = v.akte.length ? v.akte.map(x => `<label class="v2-modlbl"><input type="checkbox" class="km-anhang" value="${esc(x.id)}"> <span><b>${esc(x.titel)}</b> <small class="v2-sub">${esc(datumDe(x.datum))} · ${esc(x.art)}</small></span></label>`).join("") : `<small class="v2-sub">Die Akte ist leer.</small>`;
  }
  kmVorschau();
}
function kmVorschau() {
  const box = $("#km-vorschau"), v = KM.v; if (!box || !v) return;
  const gew = (v.absender.find(x => x.id === (($("#km-absender") || {}).value || "luna")) || {}), k = $("#km-senden-knopf");
  if (k) { k.disabled = !gew.frei || !v.aktiv; k.title = !v.aktiv ? "Ausgeschaltet (KONTAKT_MAIL=0)" : gew.frei ? "" : (gew.hinweis || "Versand nicht eingerichtet"); }
  const anh = [...document.querySelectorAll(".km-anhang:checked")].map(x => x.closest("label").querySelector("b").textContent);
  const abs = ($("#km-absender") || {}).value || "luna", a = (v.absender.find(x => x.id === abs) || {}).adresse || "";
  box.innerHTML = `<div class="v2-tile-h"><span class="t">Vorschau vor dem Senden</span></div>
    <div class="v2-kv"><span>Von</span><b class="v2-umbruch">${esc(abs === "luna" ? v.absender_anzeige : (v.nils_name ? `${v.nils_name} <${a}>` : a))}</b></div>
    <div class="v2-kv"><span>An</span><b class="v2-umbruch">${esc($("#km-an").value || "—")}</b></div>
    <div class="v2-kv"><span>Betreff</span><b class="v2-umbruch">${esc($("#km-betreff").value.trim() || "—")}</b></div>
    <div class="v2-kv"><span>Anhänge</span><b class="v2-umbruch">${anh.length ? esc(anh.join(", ")) : "keine"}</b></div>
    ${abs === "nils" ? `<div class="v2-msg">Absender nils@: Kopie landet in deinem Ordner „Gesendet“; LUNA liest in deinem Postfach nur die Antworten auf diese Mail.</div>` : ""}
    ${v.bereit || abs === "nils" ? "" : `<div class="v2-msg err">Versand über luna@ ist nicht eingerichtet (Kundenversand steht nicht auf All-Inkl).</div>`}`;
}
async function kmEntwurf(el) {
  const m = $("#km-msg"), t = $("#km-text"), v = KM.v || {};
  el.disabled = true; m.className = "v2-msg"; m.textContent = "🪄 LUNA formuliert …";
  const r = await jpost("/api/crm/kontakt/mail/entwurf", { stichworte: $("#km-stichworte").value.trim() }); el.disabled = false;
  if (!r || r.ok === false) { m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Keine Verbindung."; return; }
  t.value = `${v.anrede || ""}\n\n${r.text}\n\n${v.gruss || ""}`.trim();
  m.className = "v2-msg ok"; m.textContent = "Entwurf eingesetzt – bitte lesen und anpassen. Gesendet wird erst mit „Jetzt senden“.";
}
async function kmSenden(el) {
  const body = { firma: KM.firma, ansprechpartner: $("#km-ap").value, an: $("#km-an").value.trim(), absender: $("#km-absender").value,
    betreff: $("#km-betreff").value.trim(), text: $("#km-text").value.trim(), bestaetigt: true,
    anhaenge: [...document.querySelectorAll(".km-anhang:checked")].map(x => x.value) };
  const m = $("#km-msg");
  if (!body.an || !body.betreff || !body.text) { m.className = "v2-msg err"; m.textContent = "Empfänger, Betreff und Text sind Pflicht."; return; }
  if (!confirm(`Mail „${body.betreff}“ jetzt an ${body.an} senden?`)) return;
  el.disabled = true; m.className = "v2-msg"; m.textContent = "Sende …";
  const r = await jpost("/api/crm/kontakt/mail/senden", body); el.disabled = false;
  if (!r || r.ok === false) { m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Keine Verbindung."; return; }
  return kundeDetail(r.firma, `✉️ Mail an ${r.an} gesendet${r.anhaenge.length ? ` (${r.anhaenge.length} Anhang/Anhänge)` : ""} – Kopie in der Akte. Antworten meldet LUNA per Telegram.`);
}
async function kmVerlauf(firma, ap, name) {
  const r = await jget(`/api/crm/kontakt/verlauf?firma=${encodeURIComponent(firma)}&ap=${encodeURIComponent(ap)}`);
  const l = (r && r.verlauf) || [];
  openModal(`✉️ Verlauf · ${name || ap}`, `${l.map(x => `<div class="v2-list-row klick" data-act="km-datei" data-id="${esc(x.id)}"><span>${x.quelle === "mail" ? "✉️" : "📄"}</span><div class="grow"><b class="v2-umbruch">${esc(x.titel)}</b><small>${esc(datumDe(x.datum))}${x.mail_von ? " · von " + esc(x.mail_von) : ""}</small></div><span>›</span></div>`).join("") || emptyRow("Noch keine Mails mit diesem Ansprechpartner.")}
    <div class="v2-card-actions"><button class="v2-btn" data-act="kunde-detail-zurueck" data-id="${esc(firma)}">← Zur Firma</button><button class="v2-btn pri" data-act="km-neu" data-id="${esc(firma)}" data-val="${esc(ap)}">✉️ Mail schreiben</button></div>`);
}
/* PARTNERLISTE P1-P3: Merkzettel fuer Firmen, die wir als Kunde oder Partner ansprechen koennten (nicht in der Kette) */
let IDEEN = { ideen: [], arten: {}, status: {} };
const IDEE_BADGE = { idee: "neutral", angeschrieben: "wartet", antwort: "ok", interessent: "wartet", kunde: "ok", kein_interesse: "neutral" };
async function ideenListe() {
  IDEEN = await jget("/api/crm/ideen") || IDEEN;
  const l = IDEEN.ideen || [], ordnung = ["idee", "antwort", "angeschrieben", "interessent", "kunde", "kein_interesse"];
  const sortiert = [...l].sort((a, b) => ordnung.indexOf(a.status) - ordnung.indexOf(b.status));
  const rows = sortiert.map(x => `<div class="v2-list-row v2-idee-zeile"><span>${x.art === "kunde" ? "🛒" : "🤝"}</span>
    <div class="grow"><b class="klick" data-act="idee-form" data-id="${esc(x.id)}">${esc(x.name)}</b>
      <small>${esc(IDEEN.arten[x.art] || x.art)}${x.branche ? " · " + esc(x.branche) : ""}${x.ort ? " · " + esc(x.ort) : ""} · ${esc(datumDe(x.erstellt))}${x.quelle === "Telegram" ? " · per Telegram" : x.quelle === "Chat" ? " · per Chat" : ""}</small>
      ${x.notiz ? `<small class="v2-idee-notiz">${esc(x.notiz)}</small>` : ""}</div>
    <span class="v2-badge ${IDEE_BADGE[x.status] || "neutral"}">${esc(IDEEN.status[x.status] || x.status)}${x.nachfassen_faellig ? " · nachfassen" : ""}</span>
    <div class="v2-idee-akt">${x.status === "idee" ? `<button class="v2-btn sm pri" data-act="idee-anschreiben" data-id="${esc(x.id)}">✉️ Anschreiben …</button>` : ""}
      ${x.firma ? `<button class="v2-btn sm" data-act="kunde-detail" data-id="${esc(x.firma)}">Firma</button>` : ""}
      <button class="v2-btn sm" data-act="idee-form" data-id="${esc(x.id)}" title="Bearbeiten">✎</button></div></div>`).join("");
  const offen = l.filter(x => x.status === "idee").length;
  return tile(`💡 Ideen (${offen} offen · ${l.length} gesamt)`, rows || emptyRow("Noch keine Idee. Per Telegram z. B. „Partner-Idee: Kiez Burger – passt für Food-Reels“ oder hier „+ Neue Idee“."), "w12",
    `<button class="v2-btn sm pri" data-act="idee-form">+ Neue Idee</button>`);
}
function ideeForm(iid) {
  const x = (IDEEN.ideen || []).find(i => i.id === iid) || { art: "partner", status: "idee" };
  const feld = (k, l, extra = "") => `<label class="v2-feld"><small>${l}</small><input class="v2-inp" id="idee-${k}" value="${esc(x[k] || "")}" ${extra}></label>`;
  openModal(iid ? `💡 ${x.name}` : "💡 Neue Idee", `<div class="v2-form" id="idee-form">
    ${feld("name", "Firma *", 'maxlength="200" autocomplete="off"')}
    <div class="v2-an-zeile"><label class="v2-feld"><small>Art</small><select class="v2-inp" id="idee-art">${Object.entries(IDEEN.arten || { kunde: "potenzieller Kunde", partner: "potenzieller Partner" }).map(([k, l]) => `<option value="${k}" ${k === x.art ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></label>
      ${feld("branche", "Branche", 'placeholder="z. B. Gastro"')}${feld("ort", "Ort")}</div>
    <div class="v2-an-zeile">${feld("web", "Website / Instagram", 'inputmode="url" placeholder="https://…"')}${feld("mail", "E-Mail", 'type="email" inputmode="email"')}${feld("ansprechpartner", "Ansprechpartner")}</div>
    <label class="v2-feld"><small>Warum? (Idee, Anlass)</small><textarea class="v2-inp" id="idee-notiz" rows="4" maxlength="1000">${esc(x.notiz || "")}</textarea></label>
    ${iid ? `<label class="v2-feld"><small>Status</small><select class="v2-inp" id="idee-status" ${x.firma ? "disabled" : ""}>${["idee", "angeschrieben", "kein_interesse"].map(k => `<option value="${k}" ${k === x.status ? "selected" : ""}>${esc(IDEEN.status[k] || k)}</option>`).join("")}${!["idee", "angeschrieben", "kein_interesse"].includes(x.status) ? `<option selected>${esc(IDEEN.status[x.status] || x.status)}</option>` : ""}</select></label>
      ${(x.verlauf || []).length ? `<small class="v2-sub">${x.verlauf.map(v => `${esc(datumDe(v.ts))}: ${esc(v.text)}`).join(" · ")}</small>` : ""}` : ""}
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="idee-speichern" data-id="${esc(iid || "")}">Speichern</button>
      ${iid ? `<button class="v2-btn" data-act="idee-suchen" data-id="${esc(iid)}" title="Website und Impressum suchen (Brave) – nur Vorschlag">🔎 Daten suchen</button>
      ${x.status === "idee" ? `<button class="v2-btn" data-act="idee-anschreiben" data-id="${esc(iid)}">✉️ Anschreiben …</button>` : ""}
      <button class="v2-btn danger" data-act="idee-loeschen" data-id="${esc(iid)}">🗑 Löschen</button>` : ""}</div>
    <div class="v2-msg" id="idee-msg"></div></div>`);
  $("#idee-name").focus();
}
async function ideeSpeichern(iid, trotz) {
  const v = (k) => (($("#idee-" + k) || {}).value || "").trim();
  const idee = { name: v("name"), art: v("art"), branche: v("branche"), ort: v("ort"), web: v("web"), mail: v("mail"), ansprechpartner: v("ansprechpartner"), notiz: v("notiz") };
  if (iid && $("#idee-status") && !$("#idee-status").disabled) idee.status = v("status");
  const r = await jpost(iid ? `/api/crm/ideen/${encodeURIComponent(iid)}` : "/api/crm/ideen", { idee, trotz_dublette: !!trotz });
  if (r && r.ok === false && r.dublette) { const m = $("#idee-msg"); m.className = "v2-msg err";
    m.innerHTML = `${esc(r.hinweis)}<div class="v2-card-actions" style="margin-top:8px"><button class="v2-btn sm" data-act="idee-trotzdem">Trotzdem anlegen</button></div>`; return; }
  if (!r || r.ok === false) return kundenMsg("idee-msg", (r && r.hinweis) || "Keine Verbindung.", false);
  closeModal(); if (AKTIV === "kunden") renderKunden();
}
async function ideeSuchen(iid) {
  kundenMsg("idee-msg", "🔎 Suche Website und Impressum …", true);
  const r = await jpost(`/api/crm/ideen/${encodeURIComponent(iid)}/suchen`, {});
  if (!r || r.ok === false) return kundenMsg("idee-msg", (r && r.hinweis) || "Keine Verbindung.", false);
  const v = r.vorschlaege || {}, neu = [];
  for (const k of ["web", "ort", "mail"]) { const f = $("#idee-" + k); if (f && v[k] && !f.value.trim()) { f.value = v[k]; neu.push(k === "web" ? "Website" : k === "ort" ? "Ort" : "E-Mail"); } }
  if (v.telefon) { const n = $("#idee-notiz"); if (n && !n.value.includes(v.telefon)) { n.value = (n.value ? n.value + "\n" : "") + "Tel. " + v.telefon; neu.push("Telefon"); } }
  kundenMsg("idee-msg", neu.length ? `Gefunden: ${neu.join(", ")} – bitte prüfen und speichern.${r.quelle ? " Quelle: " + r.quelle : ""}` : (r.hinweis || "Nichts Neues gefunden."), !!neu.length);
}
async function vsListe() {
  const d = await jget("/api/crm/vorstellungen") || {}, l = d.vorstellungen || [];
  const st = (x) => x.antwort ? `<span class="v2-badge ok">💬 Antwort ${esc(datumDe(x.antwort))}</span>` : x.erledigt ? `<span class="v2-badge neutral">✓ ${esc(x.erledigt)}</span>`
    : x.typ !== "interessent" ? `<span class="v2-badge ok">${esc(KUNDE_TYP[x.typ] || x.typ)}</span>`
    : x.nachfassen_faellig ? `<span class="v2-badge warn">Nachfassen fällig</span>` : `<span class="v2-badge wartet">wartet bis ${esc(datumDe(x.faellig_am))}</span>`;
  const rows = l.map(x => `<div class="v2-list-row v2-vs-zeile"><span>✉️</span><div class="grow"><b class="klick" data-act="kunde-detail" data-id="${esc(x.firma)}">${esc(x.name)}</b>
      <small>${esc(datumDe(x.erste))}${x.anzahl > 1 ? ` · ${x.anzahl} Mails (${x.nachgefasst} × nachgefasst)` : ""} · an ${esc(x.an)}</small></div>${st(x)}
      ${x.faellig_am ? `<button class="v2-btn sm" data-act="vs-neu" data-id="${esc(x.firma)}" data-val="nachfassen">Nachfassen …</button><button class="v2-btn sm" data-act="vs-erledigt" data-id="${esc(x.firma)}">Kein Interesse</button>` : ""}</div>`).join("");
  return tile(`Vorstellungen (${l.length})`, rows || emptyRow("Noch keine Vorstellungs-Mail – „✉️ Neue Mail“ oben rechts."), "w12",
    `<small class="v2-sub">ohne Antwort nach ${d.nachfassen_tage || 7} Tagen: Erinnerung zum Nachfassen</small>`);
}
// IMPRESSUM_SUCHE I1: Website/Impressum-Link eintragen -> leere Felder aus dem Impressum vorausfuellen (nur Vorschlag)
function impressumSuche(prefix) {
  return `<div class="v2-impressum"><label class="v2-feld"><small>Website oder Link zum Impressum</small><input class="v2-inp" id="${prefix}-impressum-url" inputmode="url" autocomplete="off" placeholder="Website oder Impressum-Seite der Firma"></label>
    <button class="v2-btn" data-act="impressum-suchen" data-val="${prefix}">🔎 Kundendaten suchen</button></div><div class="v2-msg" id="${prefix}-impressum-msg"></div>`;
}
async function impressumSuchen(prefix, el) {
  const m = $(`#${prefix}-impressum-msg`), url = ($(`#${prefix}-impressum-url`).value || ($(`#${prefix}-website`) || {}).value || "").trim();
  if (!url) { m.className = "v2-msg err"; m.textContent = "Bitte die Website oder den Link zum Impressum eintragen."; return; }
  el.disabled = true; m.className = "v2-msg"; m.textContent = "🔎 Lese das Impressum …";
  const r = await jpost("/api/crm/impressum-suche", { url }); el.disabled = false;
  if (!r || r.ok === false) { m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Keine Verbindung."; return; }
  const v = r.vorschlaege || {}, gefuellt = [], anders = [];
  for (const [k, wert] of Object.entries(v)) {
    const e = $(`#${prefix}-${k}`); if (!e) continue;
    if (!e.value.trim()) { e.value = wert; e.classList.add("v2-erkannt"); gefuellt.push(k); }
    else if (e.value.trim() !== String(wert)) anders.push(`${(FIRMA_FORM.find(f => f[0] === k) || [k, k])[1].replace(" *", "")}: ${wert}`);
  }
  if (!Object.keys(v).length) { m.className = "v2-msg err"; m.textContent = r.hinweis || "Nichts gefunden."; return; }
  m.className = "v2-msg ok";
  m.innerHTML = `✅ ${gefuellt.length} Feld${gefuellt.length === 1 ? "" : "er"} aus dem Impressum vorausgefüllt – bitte prüfen, gespeichert wird erst mit dem Knopf unten.`
    + (r.quelle ? ` <a href="${esc(r.quelle)}" target="_blank" rel="noopener">Quelle ↗</a>` : "")
    + (anders.length ? `<br><small>Nicht überschrieben (schon ausgefüllt): ${esc(anders.join(" · "))}</small>` : "");
}
/* GLOBALE_SUCHE G1: eine Suche ueber alles Geschaeftliche, Ergebnisse nach Kategorien */
let SUCHE = { q: "", timer: null, nr: 0, erster: null };
function sucheOeffnen() {
  openModal("🔎 Suchen", `<div class="v2-suche"><input id="suche-q" class="v2-inp" type="search" autocomplete="off" enterkeyhint="search"
      placeholder="Firma, Nummer, Titel, Betrag (1.600), Datum (03.10.) …" value="${esc(SUCHE.q)}">
    <small class="v2-sub">Durchsucht Kunden, Angebote, Aufträge, Rechnungen, Mahnungen, Ausgaben, Eigenbelege, Content-Plan, Konzepte und die Akte.</small>
    <div id="suche-erg"></div></div>`);
  const i = $("#suche-q");
  i.addEventListener("input", () => { clearTimeout(SUCHE.timer); SUCHE.timer = setTimeout(sucheLaden, 200); });
  i.addEventListener("keydown", (e) => { if (e.key === "Enter" && SUCHE.erster) { e.preventDefault(); SUCHE.erster.click(); } });
  i.focus(); i.select();
  if (SUCHE.q) sucheLaden();
}
async function sucheLaden() {
  const i = $("#suche-q"), box = $("#suche-erg"); if (!i || !box) return;
  const q = i.value.trim(); SUCHE.q = q; const nr = ++SUCHE.nr;
  if (q.length < 2) { box.innerHTML = ""; SUCHE.erster = null; return; }
  box.innerHTML = `<div class="v2-empty">Suche …</div>`;
  const d = await jget("/api/suche?q=" + encodeURIComponent(q));
  if (nr !== SUCHE.nr || !$("#suche-erg")) return;                 // inzwischen weitergetippt
  if (!d || !d.gruppen || !d.gruppen.length) { box.innerHTML = emptyRow(`Nichts gefunden für „${q}“.`); SUCHE.erster = null; return; }
  box.innerHTML = `<div class="v2-sub v2-suche-anzahl">${d.gesamt} Treffer</div>` + d.gruppen.map(g => `<section class="v2-suche-gruppe"><h4>${esc(g.titel)} <span class="v2-badge neutral">${g.anzahl}</span></h4>
    ${g.treffer.map(t => `<button class="v2-list-row v2-suche-treffer" data-act="suche-treffer" data-val="${esc(t.act)}" data-id="${esc(t.act_id)}">
      <div class="grow"><b>${esc(t.titel)}</b><small>${esc(t.info || "")}${t.datum ? (t.info ? " · " : "") + esc(datumDe(t.datum)) : ""}</small></div><span>›</span></button>`).join("")}
    ${g.anzahl > g.treffer.length ? `<small class="v2-sub">… und ${g.anzahl - g.treffer.length} weitere – Suche genauer eingrenzen</small>` : ""}</section>`).join("");
  SUCHE.erster = box.querySelector(".v2-suche-treffer");
}
async function sucheTreffer(act, id) {
  if (act === "cp-suche") { CP.tag = id || heuteIso(); closeModal(); return go("contentplan"); }
  if (act === "konzept") return konzeptFenster(id);
  if (act === "akte-datei") { window.open(`/api/crm/akte/${encodeURIComponent(id)}/datei`, "_blank", "noopener"); return; }   // Mail ohne Firma
  const el = document.createElement("button"); el.dataset.id = id || "";
  return handleAct(act, el);
}
function kundeNeu(collab) {
  openModal("Neue Firma", `<div class="v2-form">${collab ? `<div class="v2-sub">Wird mit der Collab-Firma <b>${esc(collab)}</b> verknüpft.</div>` : ""}${impressumSuche("kf")}${formFelder("kf", FIRMA_FORM, collab ? { name: collab, typ: "partner" } : {})}
    <button class="v2-btn pri" data-act="kunde-anlegen" data-id="${esc(collab || "")}">Anlegen (Nummer wird vergeben)</button><div id="kf-msg" class="v2-msg"></div></div>`);
}
async function kundeAnlegen(collab, trotz) {
  const firma = formWerte("kf", FIRMA_FORM);
  const r = await jpost("/api/crm/kunden", { firma, collab: collab || "", trotz_dublette: !!trotz });
  if (!r) return kundenMsg("kf-msg", "Keine Verbindung zum Server.", false);
  if (!r.ok && r.dublette && confirm(r.hinweis + "\n\nTrotzdem als eigene Firma anlegen?")) return kundeAnlegen(collab, true);
  if (!r.ok) return kundenMsg("kf-msg", r.hinweis || "Fehler.", false);
  await renderKunden(); return kundeDetail(r.nummer, `${r.nummer} angelegt.`);
}
async function kundeDetail(nr, meldung, reiter) {   // reiter: FIRMENSEITE F2 (uebersicht|projekte|dokumente|mails|kontakt|verlauf)
  openModal(nr, `<div class="v2-empty">Lade…</div>`, true);   // ganze Seite am Rechner (CEO 2026-12-04)
  const d = await jget("/api/crm/kunden/" + encodeURIComponent(nr));
  const f = d && d.firma; if (!f) return openModal(nr, emptyRow("Firma nicht gefunden."), true);
  const todos = (d && d.todos) || [], apTodos = (nrAp) => todos.filter(t => t.ansprechpartner === nrAp).length;   // KONTAKTE K2
  const aps = (f.ansprechpartner_liste || []).map(a => `<div class="v2-list-row"><span class="v2-badge ${a.aktiv ? "aktiv" : "neutral"}">${esc(a.nummer)}</span><div class="grow"><b>${esc([a.vorname, a.nachname].filter(Boolean).join(" "))}</b><small>${esc([a.rolle, a.mail, a.telefon, apTodos(a.nummer) ? `📝 ${apTodos(a.nummer)} offene(s) To-do(s)` : ""].filter(Boolean).join(" · "))}</small></div><div class="v2-ap-knoepfe">${d.kontakt_mail && a.aktiv && a.mail && f.typ !== "lieferant" ? `<button class="v2-btn sm" data-act="km-neu" data-id="${esc(f.nummer)}" data-val="${esc(a.nummer)}" title="Mail an ${esc(a.mail)}">✉️ Mail</button>` : ""}${(d.ap_mails || {})[a.nummer] ? `<button class="v2-btn sm" data-act="km-verlauf" data-id="${esc(f.nummer)}" data-val="${esc(a.nummer)}" data-name="${esc([a.vorname, a.nachname].filter(Boolean).join(" "))}">Verlauf (${d.ap_mails[a.nummer]})</button>` : ""}<button class="v2-btn sm" data-act="kunde-ap-edit" data-id="${esc(a.nummer)}" data-val="${esc(f.nummer)}">Bearbeiten</button></div></div>`).join("") || emptyRow("Noch kein Ansprechpartner.");
  const collab = (f.collab || []).map(c => `<div class="v2-list-row"><span>🤝</span><div class="grow"><b>${esc(c)}</b></div><button class="v2-btn" data-act="kunde-collab-los" data-id="${esc(f.nummer)}" data-val="${esc(c)}">Lösen</button></div>`).join("") || emptyRow("Keine Collab-Firma verknüpft.");
  const verlauf = (f.verlauf || []).slice().reverse().map(v => `<div class="v2-list-row"><div class="grow"><b>${esc({ firma_angelegt: "Angelegt", firma_geaendert: "Geändert", firma_nummer_ergaenzt: "Nummer ergänzt", collab_zugeordnet: "Collab verknüpft", collab_geloest: "Collab gelöst" }[v.typ] || v.typ)}</b><small>${esc(zeit(v.ts))} · ${esc(v.von || "")} · ${esc(Object.entries(v.felder || {}).filter(([k, w]) => w !== "" && w != null).map(([k, w]) => `${FELD_LBL[k] || (k === "nummer_ergaenzt" ? "Nummer" : k)}: ${typeof w === "boolean" ? (w ? "ja" : "nein") : Array.isArray(w) ? w.map(v => [v.bezeichnung, v.nummer].filter(Boolean).join(" ")).join(", ") : w}`).join(" · "))}</small></div></div>`).join("");
  const bu = (d && d.buchungen) || { belege: [], je_jahr: {}, abo: {} };
  const buHtml = `${bu.abo && bu.abo.monatlich_cent ? `<div class="v2-msg">🔁 Abo erkannt: ca. <b>${esc(cent2eur(bu.abo.monatlich_cent))}</b> im Monat (${esc(bu.abo.monate.map(m => m.slice(5) + "/" + m.slice(0, 4)).join(", "))}) <button class="v2-btn sm" data-act="abo-aus-firma" data-id="${esc(f.nummer)}">Als Abo anlegen</button></div>` : ""}
    ${Object.entries(bu.je_jahr || {}).map(([j, x]) => `<div class="v2-kv"><span>${esc(j)}</span><b>${x.ausgaben_cent ? `bezahlt ${esc(cent2eur(x.ausgaben_cent))}` : ""}${x.ausgaben_cent && x.einnahmen_cent ? " · " : ""}${x.einnahmen_cent ? `erhalten ${esc(cent2eur(x.einnahmen_cent))}` : ""}</b></div>`).join("")}
    ${(bu.belege || []).map(b => `<div class="v2-list-row klick" data-act="${b.quelle === "eigenbeleg" ? "eb-detail" : "bl-detail"}" data-id="${esc(b.nummer)}"><span class="v2-badge ${b.status === "bezahlt" || b.status === "gebucht" ? "ok" : "neutral"}">${esc(b.status)}</span><div class="grow"><b>${esc(b.nummer)} · ${esc(cent2eur(b.betrag_cent))}</b><small>${esc(datumDe(b.datum))} · ${esc(b.text || "")}</small></div></div>`).join("") || emptyRow("Noch keine Belege unter dieser Nummer.")}`;
  const nummern = (f.nummern || [f.nummer]).filter(x => x !== firmaNr(f));
  const lief = f.typ === "lieferant";
  if (reiter) FK.reiter = reiter; else if (FK.nr !== f.nummer) FK.reiter = fkReiterGemerkt();
  Object.assign(FK, { nr: f.nummer, typ: f.typ, todos, naechstes: null, zl: null });
  const R = [["uebersicht", "Übersicht"], ["projekte", lief ? "Belege & Zahlungen" : "Projekte"], ["dokumente", "Dokumente"], ["mails", "Mails"],
    ["kontakt", "Kontakt & Stammdaten"], ["verlauf", "Verlauf"]];
  const tab = (id, html) => `<section class="v2-fk-tab" data-tab="${id}"${FK.reiter === id ? "" : " hidden"}>${html}</section>`;
  const apsKurz = (f.ansprechpartner_liste || []).filter(a => a.aktiv).slice(0, 3).map(a => `<div class="v2-list-row"><span class="v2-fk-ini">${esc(((a.vorname || " ")[0] + (a.nachname || " ")[0]).trim().toUpperCase() || "?")}</span><div class="grow"><b>${esc([a.vorname, a.nachname].filter(Boolean).join(" "))}</b><small>${esc([a.rolle, a.mail].filter(Boolean).join(" · "))}</small></div>${d.kontakt_mail && a.mail && !lief ? `<button class="v2-btn sm" data-act="km-neu" data-id="${esc(f.nummer)}" data-val="${esc(a.nummer)}">✉️ Mail</button>` : ""}</div>`).join("")
    || `<div class="v2-sub">Noch kein Ansprechpartner. <button class="v2-btn sm" data-act="fk-reiter" data-val="kontakt">+ anlegen</button></div>`;
  openModal(`${firmaNr(f)} · ${f.name}`, `${meldung ? `<div class="v2-msg ok">${esc(meldung)}</div>` : ""}
    ${nummern.length ? `<div class="v2-sub">Auch gültig: ${esc(nummern.join(", "))}</div>` : ""}
    ${fkKopf(f, d)}
    <div id="kz-box" class="v2-fk-kpis"></div>
    ${(f.luecken || []).length && f.typ !== "kunde" ? `<div class="v2-msg err">Es fehlt noch: ${esc(f.luecken.join(", "))} – steht meist auf der Rechnung.</div>` : ""}
    <div class="v2-fk-reiter" role="tablist" aria-label="Bereiche der Firma">${R.map(([id, l]) => `<button role="tab" data-act="fk-reiter" data-val="${id}" aria-selected="${FK.reiter === id}" class="${FK.reiter === id ? "an" : ""}">${l}<em id="fk-n-${id}"></em></button>`).join("")}</div>
    ${tab("uebersicht", `<div class="v2-kd"><div class="v2-kd-haupt">
      ${lief ? `<h3>🧾 Letzte Belege</h3>${(bu.belege || []).slice(0, 5).map(b => `<div class="v2-list-row klick" data-act="${b.quelle === "eigenbeleg" ? "eb-detail" : "bl-detail"}" data-id="${esc(b.nummer)}"><span class="v2-badge ${b.status === "bezahlt" || b.status === "gebucht" ? "ok" : "neutral"}">${esc(b.status)}</span><div class="grow"><b>${esc(b.nummer)} · ${esc(cent2eur(b.betrag_cent))}</b><small>${esc(datumDe(b.datum))} · ${esc(b.text || "")}</small></div></div>`).join("") || emptyRow("Noch keine Belege.")}${(bu.belege || []).length > 5 ? `<button class="v2-link" data-act="fk-reiter" data-val="projekte">Alle ${(bu.belege || []).length} Belege →</button>` : ""}`
        : `<h3>🧩 Laufende Projekte</h3><div id="ov-pj"><div class="v2-empty">Lade…</div></div>`}
      <h3>📑 Neueste Dokumente</h3><div id="ov-dok"><div class="v2-empty">Lade…</div></div>
    </div><div class="v2-kd-seite">
      <h3>⏭️ Als Nächstes</h3><div id="ov-next"><div class="v2-empty">Lade…</div></div>
      <h3>👤 Ansprechpartner</h3>${apsKurz}
      <h3>🏢 Stammdaten</h3>${fkStammKurz(f)}<button class="v2-link" data-act="fk-reiter" data-val="kontakt">Alle Stammdaten / Bearbeiten →</button>
    </div></div>`)}
    ${tab("projekte", `${lief || (bu.belege || []).length ? `${lief ? "" : "<h3>🧾 Belege & Zahlungen</h3>"}${buHtml}` : ""}
      ${lief ? `<div id="pj-box" hidden></div>` : `<h3>🧩 Projekte <small class="v2-sub">Angebot → Auftrag → Rechnung</small></h3><div id="pj-box"><div class="v2-empty">Lade…</div></div>`}
      <div id="pj-extra"></div>
      ${lief ? "" : `<h3>📋 Gesprächsleitfaden <small class="v2-sub">im Telefonat/Meeting ausfüllen, danach Konzept</small></h3><div id="gl-box"><div class="v2-empty">Lade…</div></div>`}`)}
    ${tab("dokumente", `<h3>📑 Unterlagen <small class="v2-sub">jede Datei einzeln, nach Art sortiert</small></h3><div id="ul-box"><div class="v2-empty">Lade…</div></div>
      <div id="ak-upload"></div>
      ${lief ? "" : `<h3>🗂️ Kundenordner <small class="v2-sub">Dateien für den Kunden, auf der NAS</small></h3><div id="ko-box"><div class="v2-empty">Lade…</div></div>`}`)}
    ${tab("mails", `<div id="akte-box"><div class="v2-empty">Lade…</div></div>`)}
    ${tab("kontakt", `<div class="v2-kd"><div class="v2-kd-haupt">
      <h3>🏢 Stammdaten</h3>${kundeRecherche(f, d)}
      <div id="fk-stamm-lesen">${fkStammLesen(f)}<button class="v2-btn" data-act="fk-bearbeiten" data-val="auf" style="margin-top:10px">✏️ Bearbeiten</button></div>
      <div id="fk-stamm-form" class="v2-form v2-an-editor gesperrt" hidden>${f.verbraucher ? "" : impressumSuche("ke")}${formFelder("ke", FIRMA_FORM, f)}
        <label class="v2-modlbl"><input type="checkbox" id="ke-aktiv" ${f.aktiv ? "checked" : ""}> Aktiv (inaktive Firmen bleiben erhalten, nur ausgeblendet)</label>
        <div class="v2-card-actions"><button class="v2-btn pri" data-act="kunde-speichern" data-id="${esc(f.nummer)}">Änderungen speichern</button><button class="v2-btn" data-act="fk-bearbeiten" data-val="zu">Abbrechen</button></div><div id="ke-msg" class="v2-msg"></div></div>
    </div><div class="v2-kd-seite">
      <h3>👤 Ansprechpartner</h3>${aps}<button class="v2-btn" data-act="kunde-ap-neu" data-id="${esc(f.nummer)}" style="margin-top:8px">+ Ansprechpartner</button><div id="kap-box"></div>
      ${(f.collab || []).length ? `<h3>🤝 Collab-CRM</h3>${collab}` : ""}
    </div></div>`)}
    ${tab("verlauf", `<div id="zl-box"><div class="v2-empty">Lade…</div></div>`)}`, true);
  fkAnzahl("verlauf", "");
  kzLaden(f.nummer); pjLaden(f.nummer); akteLaden(f.nummer); ulLaden(f.nummer); koLaden(f.nummer); glListe(f.nummer);
  if (FK.reiter === "verlauf") zlLaden(f.nummer);
}
// Etappe 22: oeffentliche Firmendaten (Impressum) vorschlagen -- uebernommen wird nur per Klick
function kundeRecherche(f, d) {
  const v = d.vorschlaege || {}, namen = d.feldnamen || {}, offen = Object.keys(v);
  if (f.verbraucher) return "";
  const knopf = (d.luecken || []).length ? `<button class="v2-btn" data-act="kunde-recherche" data-id="${esc(f.nummer)}">🔎 Fehlende Daten im Netz suchen</button>` : "";
  if (!offen.length) return knopf ? `<div class="v2-card-actions" style="margin:4px 0 10px">${knopf}<small class="v2-sub">Fehlt: ${esc(d.luecken.map(k => namen[k] || k).join(", "))}</small></div>` : "";
  return `<div class="v2-msg" style="margin:6px 0 12px"><b>🔎 Vorschläge aus dem Netz</b>${d.vorschlag_quelle ? ` · Quelle: <a href="${esc(d.vorschlag_quelle)}" target="_blank" rel="noopener">${esc(d.vorschlag_quelle.replace(/^https?:\/\//, ""))}</a>` : ""}
    ${offen.map(k => `<div class="v2-kv"><span>${esc(namen[k] || k)}</span><b>${esc(v[k])} <button class="v2-btn sm" data-act="kunde-vorschlag" data-id="${esc(f.nummer)}" data-val="${esc(k)}">Übernehmen</button></b></div>`).join("")}
    <div class="v2-card-actions" style="margin-top:6px"><button class="v2-btn ok sm" data-act="kunde-vorschlag" data-id="${esc(f.nummer)}" data-val="">Alle übernehmen</button><button class="v2-btn sm" data-act="kunde-vorschlag-weg" data-id="${esc(f.nummer)}">Verwerfen</button>${knopf}</div></div>`;
}
// UNTERLAGEN U1: jede Datei der Akte einzeln -- erhalten/gesendet, gruppiert nach Art (Angebot, Info, Entwurf ...)
let UL = { nr: "", daten: null, reiter: "erhalten" };
const UL_ICON = { angebot: "🏷️", info: "ℹ️", entwurf: "🎨", zertifikat: "🏅", vertrag: "📜", praesentation: "📊", rechnung: "🧾", mahnung: "⏰", schreiben: "✉️", bericht: "📝", bild: "🖼️", sonstiges: "📎", offen: "⏳" };
// FIRMENSEITE F2-F5: Reiter-Zustand der Firmenseite (Reiter je Browser gemerkt -- nur Komfort, localStorage mit try/catch)
let FK = { nr: "", typ: "", reiter: "uebersicht", todos: [], naechstes: null, zl: null };
const FK_REITER = ["uebersicht", "projekte", "dokumente", "mails", "kontakt", "verlauf"];
function fkReiterGemerkt() { try { const r = localStorage.getItem("luna-fk-reiter"); return FK_REITER.includes(r) ? r : "uebersicht"; } catch (e) { return "uebersicht"; } }
function fkAnzahl(id, n) { const el = $("#fk-n-" + id); if (el) el.textContent = n === "" || n == null ? "" : String(n); }
function fkReiter(val) {
  if (!FK_REITER.includes(val)) return;
  FK.reiter = val; try { localStorage.setItem("luna-fk-reiter", val); } catch (e) { /* privat/gesperrt: egal */ }
  document.querySelectorAll(".v2-fk-tab").forEach(t => { t.hidden = t.dataset.tab !== val; });
  document.querySelectorAll('.v2-fk-reiter [data-act="fk-reiter"]').forEach(b => { const an = b.dataset.val === val; b.classList.toggle("an", an); b.setAttribute("aria-selected", an); });
  const m = document.querySelector("details.v2-fk-mehr[open]"); if (m) m.open = false;
  if (val === "verlauf" && !FK.zl) zlLaden(FK.nr);
  const leiste = $(".v2-fk-reiter"); if (leiste && leiste.getBoundingClientRect().top < 0) leiste.scrollIntoView({ block: "start" });
}
// Stammdaten nur lesend (F4): kompakt fuer die Uebersicht, vollstaendig im Reiter; Bearbeiten oeffnet das bisherige Formular
function fkStammWert(f, k) {
  const v = f[k];
  if (k === "verbraucher") return v ? "ja — Privatperson" : "";
  if (k === "vertraege") return (Array.isArray(v) ? v : []).map(x => [x.bezeichnung, x.nummer, x.notiz].filter(Boolean).join(" · ")).filter(Boolean).join("; ");
  if (k === "zahlungsziel_tage") return v ? `${v} Tage` : "";
  if (k === "typ") return KUNDE_TYP[v] || v || "";
  return v == null ? "" : String(v);
}
function fkStammKurz(f) {
  const adr = [f.strasse, [f.plz, f.ort].filter(Boolean).join(" ")].filter(Boolean).join(", ");
  const z = [["Adresse", adr], ["Rechnungs-Mail", f.rechnungsmail], ["Telefon", f.telefon], ["Website", f.website], ["Zahlungsziel", fkStammWert(f, "zahlungsziel_tage")]].filter(([, w]) => w);
  return z.length ? z.map(([k, w]) => `<div class="v2-kv"><span>${esc(k)}</span><b class="v2-umbruch">${esc(w)}</b></div>`).join("") : `<div class="v2-sub">Noch keine Stammdaten eingetragen.</div>`;
}
function fkStammLesen(f) {
  const felder = FIRMA_FORM.filter(([k]) => k !== "name");
  const voll = felder.filter(([k]) => fkStammWert(f, k)), leer = felder.filter(([k]) => !fkStammWert(f, k) && !["verbraucher", "vertraege", "notiz", "kundennummer_bei", "rechnungs_absender", "zahlungsweg"].includes(k));
  return voll.map(([k, lbl]) => `<div class="v2-kv"><span>${esc(lbl.replace(/\s*\(.*\)\s*$/, "").replace(/\s*\*$/, ""))}</span><b class="v2-umbruch">${esc(fkStammWert(f, k))}</b></div>`).join("")
    + (leer.length ? `<div class="v2-sub" style="margin-top:6px">Leer: ${esc(leer.map(([, l]) => l.replace(/\s*\(.*\)\s*$/, "")).join(", "))}</div>` : "")
    + (f.aktiv === false ? `<div class="v2-msg err" style="margin-top:6px">Firma ist inaktiv (ausgeblendet).</div>` : "");
}
// FIRMENSEITE F1: Kopf mit Name, Typ, Hauptkontakt und Knoepfen; darunter vier Kennzahlen (Kunde bzw. Lieferant)
const FK_TYP = { kunde: "Kunde", interessent: "Interessent", lieferant: "Lieferant", partner: "Partner" };
function fkKopf(f, d) {
  const ap = (f.ansprechpartner_liste || []).find(a => a.aktiv) || null;
  const apText = ap ? [[ap.vorname, ap.nachname].filter(Boolean).join(" "), ap.rolle ? `(${ap.rolle})` : ""].filter(Boolean).join(" ") : "";
  const lief = f.typ === "lieferant", nr = esc(f.nummer);
  const knopf = (act, text, extra = "", cls = "v2-btn") => `<button class="${cls}" data-act="${act}" data-id="${nr}"${extra}>${text}</button>`;
  const haupt = lief ? "" : (d.kontakt_mail ? knopf("km-neu", "✉️ Mail schreiben", "", "v2-btn pri") : "") + knopf("an-neu", "+ Angebot")
    + knopf("vs-neu", "📣 Vorstellung") + knopf("fk-springe", "📋 Leitfaden", ` data-val="gl-box"`);
  const mehr = `<details class="v2-fk-mehr"><summary class="v2-btn" aria-label="Weitere Aktionen">…</summary><div class="v2-fk-menue">
    ${knopf("fk-springe", "📎 Dokument hochladen", ` data-val="akte-box"`)}${lief ? "" : knopf("fk-springe", "🗂️ Kundenordner", ` data-val="ko-box"`)}
    ${(d.luecken || []).length && !f.verbraucher ? knopf("kunde-recherche", "🔎 Fehlende Daten suchen") : ""}${knopf("fk-reiter", "✏️ Stammdaten bearbeiten", ` data-val="kontakt"`)}</div></details>`;
  return `<div class="v2-fk-kopf"><div class="v2-fk-name"><h2>${esc(f.name)}</h2>
    <div class="v2-sub"><span class="v2-badge ${lief ? "neutral" : "aktiv"}">${esc(FK_TYP[f.typ] || "Firma")}</span> ${esc([firmaNr(f), f.ort, apText].filter(Boolean).join(" · "))}</div></div>
    <div class="v2-fk-knoepfe">${haupt}${mehr}</div></div>`;
}
async function kzLaden(nr) {
  const box = $("#kz-box"); if (!box) return;
  const k = await jget(`/api/crm/kunden/${encodeURIComponent(nr)}/kennzahlen`);
  if (!k || !k.typ) { box.innerHTML = ""; return; }
  const heute = new Date().toISOString().slice(0, 10);
  const tage = (d) => Math.round((new Date(heute) - new Date(d)) / 86400000);
  const kachel = (titel, wert, unter, cls = "") => `<div class="v2-fk-kpi"><small>${esc(titel)}</small><b class="${cls}">${esc(wert)}</b><span>${esc(unter)}</span></div>`;
  const kontakt = k.letzter_kontakt ? kachel("Letzter Kontakt", datumDe(k.letzter_kontakt.datum), k.letzter_kontakt.text) : kachel("Letzter Kontakt", "–", "noch nichts in der Akte");
  const teile = [];
  if (k.typ === "lieferant") {
    if (k.ausgaben_cent != null) teile.push(kachel(`Ausgaben ${k.jahr}`, cent2eur(k.ausgaben_cent), "bezahlt laut Journal"));
    if (k.zu_zahlen_cent != null) teile.push(kachel("Zu zahlen", cent2eur(k.zu_zahlen_cent), k.zu_zahlen_anzahl ? `${k.zu_zahlen_anzahl} offene(r) Beleg(e)` : "alles bezahlt", k.zu_zahlen_cent ? "rot" : ""));
    if (k.belege_jahr != null) teile.push(kachel(`Belege ${k.jahr}`, String(k.belege_jahr), "Eingangsbelege"));
  } else {
    if (k.umsatz_cent != null) teile.push(kachel(`Umsatz ${k.jahr}`, cent2eur(k.umsatz_cent), "eingegangen laut Journal"));
    if (k.offen_cent != null) teile.push(kachel("Offen", cent2eur(k.offen_cent), !k.offen_cent ? "nichts offen"
      : `${k.offen_anzahl} Rechnung(en)` + (!k.aeltest_faellig ? "" : k.aeltest_faellig < heute ? ` · seit ${tage(k.aeltest_faellig)} Tagen fällig` : ` · fällig ${datumDe(k.aeltest_faellig)}`), k.offen_cent ? "rot" : ""));
    const w = k.warten || {}, WT = { zahlung: ["wartet", "warten"], rechnung: ["geliefert, ohne Rechnung", "geliefert, ohne Rechnung"], arbeit: ["in Arbeit", "in Arbeit"], auftrag: ["Angebot offen", "Angebote offen"] };
    const wtxt = (x, n) => x === "zahlung" ? `${n} ${WT.zahlung[n === 1 ? 0 : 1]} auf Zahlung` : `${n} ${WT[x][n === 1 ? 0 : 1]}`;
    teile.push(kachel("Laufende Projekte", String(k.projekte_laufend || 0), Object.entries(w).map(([x, n]) => wtxt(x, n)).join(" · ") || "keine"));
  }
  box.innerHTML = teile.join("") + kontakt;
  FK.naechstes = k.naechstes || []; fkNaechstes();
}
// FIRMENSEITE F2: „Als Naechstes“ -- offene To-dos der Firma + was LUNA aus den Belegen ableitet (ueberfaellig, nachfassen ...)
function fkNaechstes() {
  const box = $("#ov-next"); if (!box) return;
  const heute = new Date().toISOString().slice(0, 10);
  const todos = (FK.todos || []).map(t => ({ dringend: !!t.faellig && t.faellig <= heute, datum: t.faellig || "", html: `<div class="v2-list-row klick" data-act="auf-bearbeiten" data-id="${esc(t.id)}"><span class="v2-badge ${t.faellig && t.faellig <= heute ? "err" : "neutral"}">${t.faellig ? esc(datumDe(t.faellig)) : "To-do"}</span><div class="grow"><b>${esc(t.titel)}</b><small>${esc(["To-do", t.ansprechpartner_name ? "👤 " + t.ansprechpartner_name : ""].filter(Boolean).join(" · "))}</small></div></div>` }));
  const auto = (FK.naechstes || []).map(x => ({ dringend: x.dringend, datum: x.datum || "", html: `<div class="v2-list-row klick" data-act="${esc(x.act)}" data-id="${esc(x.nummer)}"><span class="v2-badge ${x.dringend ? "err" : "neutral"}">${x.dringend ? "fällig" : esc(datumDe(x.datum) || "offen")}</span><div class="grow"><b>${esc(x.titel)}${x.betrag_cent != null ? " · " + esc(cent2eur(x.betrag_cent)) : ""}</b><small>${esc(x.text || "")}</small></div></div>` }));
  const alle = [...auto, ...todos].sort((a, b) => (b.dringend - a.dringend) || (a.datum || "9").localeCompare(b.datum || "9"));
  box.innerHTML = alle.length ? alle.map(x => x.html).join("") : `<div class="v2-sub">Nichts offen bei dieser Firma.</div>`;
}
// UNTERLAGEN U6: Projekte der Firma -- je Vorgang Angebot -> Auftrag -> Rechnung(en) -> Mahnung(en), jede Nummer anklickbar
const PJ_ICON = { angebot: "📄", auftrag: "📋", rechnung: "🧾", erinnerung: "⏰", mahnung: "⚠️" };
async function pjLaden(nr) {
  const box = $("#pj-box"); if (!box) return;
  const d = await jget(`/api/crm/kunden/${encodeURIComponent(nr)}/projekte`);
  if (!d || !d.projekte) { box.innerHTML = `<div class="v2-sub">Projekte konnten nicht geladen werden.</div>`; return; }
  box.innerHTML = d.projekte.length ? `<div class="v2-spalten v2-spalten-breit">` + d.projekte.map(p => `<div class="v2-list-row v2-pj v2-block"><div class="grow"><b class="v2-umbruch">${esc(p.titel)}</b>
    <div class="v2-pj-kette">${p.teile.map(t => `<button class="v2-btn sm ${pjFarbe(t)}" data-act="${esc(t.act)}" data-id="${esc(t.nummer)}" title="${esc(datumDe(t.datum))}">${PJ_ICON[t.art] || "📄"} ${esc(t.nummer)}${t.status ? ` · ${esc(t.status)}` : ""}${t.summe_cent != null && t.art !== "erinnerung" && t.art !== "mahnung" ? ` · ${esc(cent2eur(t.summe_cent))}` : ""}</button>`).join(`<span class="v2-pj-pfeil" aria-hidden="true">→</span>`)}</div>
    <small>${esc(datumDe(p.datum))}</small></div></div>`).join("") + `</div>`
    : `<div class="v2-sub">Noch kein Angebot, Auftrag oder Rechnung für diese Firma.</div>`;
  if (FK.typ !== "lieferant") fkAnzahl("projekte", d.projekte.length || "");
  const ov = $("#ov-pj"); if (!ov) return;
  const lauf = d.projekte.filter(pjLaufend);
  ov.innerHTML = (lauf.length ? lauf.slice(0, 3).map(p => `<div class="v2-list-row v2-pj"><div class="grow"><b class="v2-umbruch">${esc(p.titel)}</b>
    <div class="v2-pj-kette">${p.teile.map(t => `<button class="v2-btn sm ${pjFarbe(t)}" data-act="${esc(t.act)}" data-id="${esc(t.nummer)}">${PJ_ICON[t.art] || "📄"} ${esc(t.nummer)}${t.status ? ` · ${esc(t.status)}` : ""}${t.summe_cent != null && t.art !== "erinnerung" && t.art !== "mahnung" ? ` · ${esc(cent2eur(t.summe_cent))}` : ""}</button>`).join(`<span class="v2-pj-pfeil" aria-hidden="true">→</span>`)}</div></div></div>`).join("")
    : `<div class="v2-sub">Keine laufenden Projekte.</div>`)
    + (d.projekte.length ? `<button class="v2-link" data-act="fk-reiter" data-val="projekte">Alle ${d.projekte.length} Projekte →</button>` : `<button class="v2-link" data-act="an-neu" data-id="${esc(nr)}">+ Erstes Angebot anlegen</button>`);
}
// FIRMENSEITE F5: Verlauf als Zeitachse -- nach Monaten, Filter je Gruppe, 50 je Seite; jeder Eintrag oeffnet sein Ziel
const ZL_ICON = { mail_rein: "📥", mail_raus: "📤", dokument: "📎", angebot: "📄", auftrag: "📋", rechnung: "🧾", mahnung: "⚠️", beleg: "🧾",
  zahlung_rein: "💶", zahlung_raus: "💸", stammdaten: "🏢" };
async function zlLaden(nr, gruppe, mehr) {
  const box = $("#zl-box"); if (!box) return;
  gruppe = gruppe === undefined ? ((FK.zl && FK.zl.gruppe) || "") : gruppe;
  const ab = mehr && FK.zl ? FK.zl.eintraege.length : 0;
  const d = await jget(`/api/crm/kunden/${encodeURIComponent(nr)}/zeitachse?gruppe=${encodeURIComponent(gruppe)}&ab=${ab}`);
  if (!d || !d.eintraege) { box.innerHTML = `<div class="v2-sub">Verlauf konnte nicht geladen werden.</div>`; return; }
  FK.zl = { gruppe, eintraege: (mehr && FK.zl ? FK.zl.eintraege : []).concat(d.eintraege), weiter: d.weiter, anzahl: d.anzahl, gruppen: d.gruppen };
  fkAnzahl("verlauf", Object.values(d.anzahl || {}).reduce((a, b) => a + b, 0) || "");
  const chip = (g, l, n) => `<button class="${gruppe === g ? "an" : ""}" data-act="zl-filter" data-val="${g}" aria-pressed="${gruppe === g}">${esc(l)}${n != null ? ` <em>${n}</em>` : ""}</button>`;
  const filter = `<div class="v2-zl-filter" role="group" aria-label="Filter">${chip("", "Alles")}${Object.entries(d.gruppen || {}).filter(([g]) => (d.anzahl || {})[g]).map(([g, l]) => chip(g, l, d.anzahl[g])).join("")}</div>`;
  let monat = "", html = "";
  for (const x of FK.zl.eintraege) {
    const m = x.datum ? new Date(x.datum + "T12:00:00").toLocaleDateString("de-DE", { month: "long", year: "numeric" }) : "ohne Datum";
    if (m !== monat) { monat = m; html += `<div class="v2-zl-monat">${esc(m)}</div>`; }
    const tag = x.datum ? `${+x.datum.slice(8, 10)}.${+x.datum.slice(5, 7)}.` : "";
    const titel = x.url ? `<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.titel)}</a>` : esc(x.titel);
    html += `<div class="v2-zl-zeile${x.act ? " klick" : ""}"${x.act ? ` data-act="${esc(x.act)}" data-id="${esc(x.id)}"` : ""}><div class="v2-zl-tag">${esc(tag)}</div><span class="v2-zl-icon" aria-hidden="true">${ZL_ICON[x.art] || "•"}</span><div class="grow"><b class="v2-umbruch">${titel}</b>${x.text ? `<small>${esc(x.text)}</small>` : ""}</div></div>`;
  }
  box.innerHTML = filter + (html ? `<div class="v2-spalten v2-spalten-breit v2-zl-liste">${html}</div>` : `<div class="v2-sub">Noch nichts passiert.</div>`)
    + (FK.zl.weiter ? `<button class="v2-btn" data-act="zl-mehr" style="margin-top:10px">Ältere laden</button>` : "");
}
// gleiche Regel wie `firma_kennzahlen._laufend`: offen ist, wer auf Zahlung, Rechnung, Arbeit oder Auftrag wartet
function pjLaufend(p) {
  const t = p.teile || [], re = t.filter(x => x.art === "rechnung"), ab = t.filter(x => x.art === "auftrag"), an = t.filter(x => x.art === "angebot");
  if (re.length) return re.some(x => x.status === "Offen");
  if (ab.length) return ab[ab.length - 1].status !== "Storniert";
  return !!an.length && ["Entwurf", "Versendet"].includes(an[0].status);
}
const pjFarbe = (t) => ["Bezahlt", "Angenommen", "Geliefert"].includes(t.status) ? "pj-ok" : t.status === "Offen" ? "pj-offen" : "";
async function ulLaden(nr) {
  if (!$("#ul-box")) return;
  const d = await jget(`/api/crm/kunden/${encodeURIComponent(nr)}/unterlagen`);
  UL = { nr, daten: d, reiter: UL.nr === nr ? UL.reiter : "erhalten" };
  ulZeigen();
  if (!d || !d.erhalten) return;
  const alle = [...d.erhalten.map(x => ({ ...x, r: "erhalten" })), ...d.gesendet.map(x => ({ ...x, r: "gesendet" }))].sort((a, b) => (b.datum || "").localeCompare(a.datum || ""));
  fkAnzahl("dokumente", alle.length || "");
  const ov = $("#ov-dok"); if (!ov) return;
  ov.innerHTML = (alle.length ? alle.slice(0, 5).map(x => `<div class="v2-list-row"><span class="v2-badge neutral v2-fk-art">${esc((d.arten || {})[x.art] || x.art)}</span><div class="grow"><b class="v2-ul-name"><a href="${x.url ? esc(x.url) : `/api/crm/akte/${encodeURIComponent(x.id)}/datei?i=${x.i}`}" target="_blank" rel="noopener">${esc(x.name)}</a></b><small>${x.r === "erhalten" ? "📥 erhalten" : "📤 gesendet"} ${esc(datumDe(x.datum))}</small></div></div>`).join("")
    : `<div class="v2-sub">Noch keine Dokumente.</div>`) + (alle.length > 5 ? `<button class="v2-link" data-act="fk-reiter" data-val="dokumente">Alle ${alle.length} Dokumente →</button>` : "");
}
function ulZeigen() {
  const box = $("#ul-box"), d = UL.daten; if (!box) return;
  if (!d || !d.erhalten) { box.innerHTML = `<div class="v2-sub">Unterlagen konnten nicht geladen werden.</div>`; return; }
  const arten = d.arten || {}, liste = d[UL.reiter] || [];
  const knopf = r => `<button class="${UL.reiter === r ? "active" : ""}" data-act="ul-reiter" data-val="${r}" aria-pressed="${UL.reiter === r}">${r === "erhalten" ? "📥 Erhalten" : "📤 Gesendet"} · ${(d[r] || []).length}</button>`;
  const gruppen = Object.keys(arten).map(a => [a, liste.filter(x => x.art === a)]).filter(([, l]) => l.length);
  box.innerHTML = `<div class="v2-tabs" role="group" aria-label="Richtung">${knopf("erhalten")}${knopf("gesendet")}</div>`
    + (gruppen.length ? `<div class="v2-ul-raster">` + gruppen.map(([a, l]) => `<section class="v2-ul-gruppe${l.length >= 3 ? " breit" : ""}"><div class="v2-ul-art">${UL_ICON[a] || "📎"} ${esc(arten[a])} <small class="v2-sub">${l.length}</small></div>`
      + (a === "offen" ? `<div class="v2-sub">Wird im Hintergrund gelesen – beim nächsten Öffnen einsortiert.</div>` : "")
      + `<div class="v2-ul-kacheln">` + l.map(x => `<div class="v2-ul-kachel" title="${esc([x.name, x.titel ? "aus „" + x.titel + "“" : "", x.an ? "an " + x.an : ""].filter(Boolean).join(" · "))}"><div class="v2-list-row"><div class="grow"><b class="v2-ul-name"><a href="${x.url ? esc(x.url) : `/api/crm/akte/${encodeURIComponent(x.id)}/datei?i=${x.i}`}" target="_blank" rel="noopener">${esc(x.name)}</a></b>
        <small>${esc(datumDe(x.datum))}${x.url ? `${x.titel ? " · " + esc(x.titel) : ""}${x.an ? " · an " + esc(x.an) : ""}` : x.quelle === "mail" && x.titel ? ` · aus Mail <a href="/api/crm/akte/${encodeURIComponent(x.id)}/datei" target="_blank" rel="noopener">„${esc(x.titel)}“</a>` : x.titel && x.titel !== x.name ? " · " + esc(x.titel) : ""}${x.korrigiert ? " · ✎ korrigiert" : ""}</small></div>${x.url ? "" : `<button class="v2-btn sm" data-act="ul-korr" data-id="${esc(x.id)}" data-val="${x.i}" title="Art oder Richtung ändern, ausblenden" aria-label="Korrigieren">✎</button>`}</div>
        ${x.url ? "" : `<div class="v2-ul-korr" id="ulk-${esc(x.id)}-${x.i}"></div>`}</div>`).join("") + `</div></section>`).join("") + `</div>`
    : `<div class="v2-sub">${UL.reiter === "erhalten" ? "Noch keine Unterlagen von dieser Firma. Anhänge aus Mails, die du an LUNA weiterleitest oder in denen LUNA in CC steht, landen hier einzeln." : "Noch keine Dateien an diese Firma gesendet."}</div>`)
    + ((d.ausgeblendet || []).length ? `<details class="v2-ul-aus"><summary><small>${d.ausgeblendet.length} ausgeblendet</small></summary>${d.ausgeblendet.map(x => `<div class="v2-list-row"><div class="grow"><b class="v2-ul-name">${esc(x.name)}</b><small>${esc(datumDe(x.datum))} · ${esc(arten[x.art] || x.art)}</small></div><button class="v2-btn sm" data-act="ul-einblenden" data-id="${esc(x.id)}" data-val="${x.i}">Einblenden</button></div>`).join("")}</details>` : "");
}
// Etappe 24: Firmenakte -- Dokumente hochladen, Mails (weitergeleitet / LUNA in CC) chronologisch
async function akteLaden(nr) {   // FIRMENSEITE F3: Mails im Reiter „Mails“, Lieferungen/Kampagnen bei den Projekten, Hochladen bei den Dokumenten
  const box = $("#akte-box"); if (!box) return;
  const d = await jget(`/api/crm/kunden/${encodeURIComponent(nr)}/akte`);
  const docs = (d && d.dokumente) || [], arten = (d && d.arten) || {}, lief = (d && d.lieferungen) || [];
  const mails = docs.filter(x => x.art === "mail");
  fkAnzahl("mails", mails.length || "");
  box.innerHTML = mails.length ? `<div class="v2-spalten v2-spalten-breit">` + mails.map(x => {
      const anh = Math.max(0, (x.dateien || []).length - 2);
      return `<div class="v2-list-row"><span>✉️</span><div class="grow"><b class="v2-umbruch"><a href="/api/crm/akte/${encodeURIComponent(x.id)}/datei" target="_blank" rel="noopener">${esc(x.titel)}</a></b>
      <small>${esc(datumDe(x.datum))}${x.mail_von ? " · von " + esc(x.mail_von) : ""}${x.bezug ? " · zu " + esc(x.bezug) : ""}${x.notiz ? " · " + esc(x.notiz) : ""}${anh ? ` · <button class="v2-link inline" data-act="fk-reiter" data-val="dokumente">📎 ${anh} ${anh === 1 ? "Anhang" : "Anhänge"}</button>` : ""}${(x.dateien || []).length > 1 ? ` · <a href="/api/crm/akte/${encodeURIComponent(x.id)}/datei?i=${(x.dateien || []).length - 1}">Original (.eml)</a>` : ""}</small></div></div>`; }).join("") + `</div>`
    : `<div class="v2-sub">Noch keine Mails. Sie landen hier automatisch, wenn du sie an LUNA weiterleitest oder LUNA in CC/BCC nimmst.</div>`;
  const ex = $("#pj-extra"); if (ex) ex.innerHTML = (lief.length ? `<h3 class="v2-h3">📦 Geliefert</h3>${lief.map(x => lfAnzeige(x, false)).join("")}` : "")
    + ((d && d.kampagnen || []).length ? `<h3 class="v2-h3">📣 Kampagnen</h3>${d.kampagnen.map(k => `<div class="v2-list-row klick" data-act="ab-detail" data-id="${esc(k.nummer)}"><span>${k.abgeschlossen ? "✅" : "📣"}</span><div class="grow"><b>${esc(k.nummer)}${k.titel ? " · " + esc(k.titel) : ""}</b>
      <small class="v2-kampagne"><span>${esc(datumDe(k.datum))}</span>${k.postings ? `<span>${k.gemessen}/${k.postings} Postings gemessen</span>` : "<span>ohne Postings</span>"}${k.kontakte_ist ? `<span>${esc(Number(k.kontakte_ist).toLocaleString("de-DE"))} Kontakte</span>` : ""}${k.mehrleistung_cent != null ? `<span>${k.mehrleistung_cent >= 0 ? "+" : "−"}${cent2eur(Math.abs(k.mehrleistung_cent))} Mehrleistung</span>` : ""}${k.bericht ? "<span>📝 Bericht gesendet</span>" : ""}</small></div></div>`).join("")}` : "");
  const up = $("#ak-upload"); if (up) up.innerHTML = `<details id="ak-hoch" style="margin-top:12px"><summary><small>+ Dokument hochladen</small></summary><div class="v2-form">
      <div class="v2-an-zeile"><label class="v2-feld"><small>Datei *</small><input id="ak-datei" type="file"></label><label class="v2-feld"><small>Art</small><select id="ak-art">${Object.entries(arten).filter(([k]) => k !== "mail").map(([k, n]) => `<option value="${esc(k)}">${esc(n)}</option>`).join("")}</select></label></div>
      <div class="v2-an-zeile"><label class="v2-feld"><small>Titel</small><input id="ak-titel" placeholder="z. B. Schreiben der Anwältin"></label><label class="v2-feld"><small>Datum</small><input id="ak-datum" type="date"></label><label class="v2-feld"><small>Bezug (optional)</small><input id="ak-bezug" placeholder="z. B. RG-11052026"></label></div>
      <label class="v2-feld"><small>Notiz</small><input id="ak-notiz"></label>
      <button class="v2-btn" data-act="akte-hochladen" data-id="${esc(nr)}">Ablegen</button><div id="ak-msg" class="v2-msg"></div></div></details>`;
}
// KUNDEN_CHECKLISTE C2: Gespraechsleitfaden am Kunden -- im Gespraech ausfuellen (speichert laufend), Abschluss = PDF in
// der Firmenakte, Antworten per Klick ins Briefing der Konzept-Mappe
async function glListe(nr) {
  const box = $("#gl-box"); if (!box) return;
  const d = await jget(`/api/crm/kunden/${encodeURIComponent(nr)}/leitfaeden`);
  const l = (d && d.leitfaeden) || [];
  box.innerHTML = (l.length ? l.map(x => `<div class="v2-list-row klick" data-act="gl-oeffnen" data-id="${esc(x.id)}"><span>📋</span><div class="grow"><b>${esc(x.titel)}</b>
      <small>${esc(datumDe(x.datum))}${x.gespraechspartner ? " · " + esc(x.gespraechspartner) : ""} · ${x.fortschritt.fertig}/${x.fortschritt.bloecke} Blöcke${x.offen_pflicht.length ? " · Pflicht offen: " + esc(x.offen_pflicht.map(p => p[0]).join(", ")) : " · Pflicht ✓"}${x.fassungen.length ? ` · 📄 Fassung ${x.fassungen.length} in der Akte` : ""}</small></div></div>`).join("")
    : `<div class="v2-sub">Noch kein Leitfaden. Starte einen vor oder während des Gesprächs – alles wird sofort gespeichert.</div>`)
    + `<div class="v2-an-zeile" style="margin-top:8px"><label class="v2-feld"><small>Titel</small><input id="gl-titel" class="v2-inp" maxlength="120" placeholder="z. B. Erstgespräch oder Herbstkampagne"></label></div>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="gl-neu" data-id="${esc(nr)}">📋 Leitfaden starten</button>
      <a class="v2-btn" href="/api/crm/leitfaden/vorlage.pdf" target="_blank" rel="noopener">📄 Leere Checkliste (PDF)</a><a class="v2-btn" href="/api/crm/leitfaden/vorlage.docx">📝 Word</a></div><div id="gl-msg" class="v2-msg"></div>`;
}
let GL = { id: "", timer: {}, fragen: null };
async function glOeffnen(id, meldung, fehler) {
  openModal("📋 Gesprächsleitfaden", `<div class="v2-empty">Lade…</div>`, true);
  const [d, fr] = await Promise.all([jget(`/api/crm/leitfaden/${encodeURIComponent(id)}`), GL.fragen ? GL.fragen : jget("/api/crm/leitfaden/fragen")]);
  const lf = d && d.leitfaden; if (!lf || !fr) return openModal("📋 Gesprächsleitfaden", emptyRow("Leitfaden nicht gefunden."), true);
  GL = { id, timer: {}, fragen: fr, firma: d.firma.nummer };
  const ant = lf.antworten || {};
  const bloecke = fr.bloecke.map(b => `<section class="v2-gl-block"><h3 class="v2-h3">${esc(b.buchstabe)}. ${esc(b.titel)}${b.pflicht ? ` <span class="v2-badge neutral">★ Pflicht</span>` : ""}</h3>
    ${b.fragen.map(q => { const a = ant[q.id] || {}; return `<div class="v2-gl-frage"><label class="v2-modlbl"><input type="checkbox" data-gl-erledigt="${esc(q.id)}" ${a.erledigt ? "checked" : ""}> ${esc(q.frage)}</label>
      <textarea class="v2-inp" rows="2" data-gl-frage="${esc(q.id)}" placeholder="Antwort / Stichworte">${esc(a.text || "")}</textarea></div>`; }).join("")}</section>`).join("");
  const vorg = (d.vorgaenge || []);
  const fassungen = (lf.fassungen || []).map(x => `<div class="v2-kv"><span>Fassung ${x.fassung}</span><b><a href="/api/crm/akte/${encodeURIComponent(x.akte_id)}/datei" target="_blank" rel="noopener">📄 PDF</a> · ${esc(zeit(x.ts))}</b></div>`).join("");
  openModal(`📋 ${d.firma.name || lf.firma} · Gesprächsleitfaden`, `${meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}">${esc(meldung)}</div>` : ""}
    <div class="v2-gl">
      <div class="v2-form">
        <div class="v2-an-zeile"><label class="v2-feld"><small>Titel</small><input class="v2-inp" data-gl-kopf="titel" maxlength="120" value="${esc(lf.titel)}"></label>
          <label class="v2-feld"><small>Gesprächspartner</small><input class="v2-inp" data-gl-kopf="gespraechspartner" maxlength="200" value="${esc(lf.gespraechspartner || "")}" placeholder="Name, Rolle"></label>
          <label class="v2-feld"><small>Datum</small><input type="date" data-gl-kopf="datum" value="${esc(lf.datum || "")}"></label></div>
        <div class="v2-sub" id="gl-stand">${glStandText(lf)}</div>
      </div>
      ${bloecke}
      <section class="v2-gl-block"><h3 class="v2-h3">Notizen</h3><textarea class="v2-inp" rows="6" data-gl-kopf="notizen" placeholder="Alles, was sonst wichtig ist">${esc(lf.notizen || "")}</textarea></section>
      <section class="v2-gl-block"><h3 class="v2-h3">Abschließen</h3>
        <div class="v2-sub">Erzeugt ein PDF mit allen Antworten und legt es in der Akte des Kunden ab. Du kannst danach weiter ergänzen und erneut abschließen (neue Fassung).</div>
        <div class="v2-card-actions"><button class="v2-btn pri" data-act="gl-abschliessen" data-id="${esc(id)}">✅ Abschließen – PDF in die Akte</button><button class="v2-btn" data-act="kunde-detail" data-id="${esc(lf.firma)}">↩ zum Kunden</button></div>
        ${fassungen}<div id="gla-msg" class="v2-msg"></div></section>
      <section class="v2-gl-block"><h3 class="v2-h3">🎬 Ins Briefing übernehmen</h3>
        ${vorg.length ? `<div class="v2-an-zeile"><label class="v2-feld"><small>Angebot / Auftrag</small><select id="gl-vorgang">${vorg.map(v => `<option value="${esc(v.nummer)}">${esc(v.nummer)} · ${esc(v.art)}${v.titel ? " · " + esc(v.titel) : ""}</option>`).join("")}</select></label></div>
        <div class="v2-card-actions"><button class="v2-btn" data-act="gl-vorschau" data-id="${esc(id)}">Vorschau</button></div><div id="glu-box"></div>`
        : `<div class="v2-sub">Sobald es für diesen Kunden ein Angebot oder einen Auftrag gibt, übernimmst du die Antworten hier ins Briefing der Konzept-Mappe.</div>`}
      </section>
    </div>`, true);
  const body = document.querySelector("#v2-modal .v2-gl");
  body.addEventListener("input", e => { const t = e.target;
    if (t.dataset.glFrage) glSpeichernSpaeter("f:" + t.dataset.glFrage, { frage: t.dataset.glFrage, text: t.value });
    else if (t.dataset.glKopf) glSpeichernSpaeter("k:" + t.dataset.glKopf, { kopf: { [t.dataset.glKopf]: t.value } }); });
  body.addEventListener("change", e => { const t = e.target;      // change = Feld verlassen -> sofort speichern
    if (t.dataset.glErledigt) return glSpeichern({ frage: t.dataset.glErledigt, erledigt: t.checked });
    const k = t.dataset.glFrage ? "f:" + t.dataset.glFrage : t.dataset.glKopf ? "k:" + t.dataset.glKopf : "";
    if (!k) return;
    clearTimeout(GL.timer[k]); delete GL.timer[k];
    glSpeichern(t.dataset.glFrage ? { frage: t.dataset.glFrage, text: t.value } : { kopf: { [t.dataset.glKopf]: t.value } }); });
}
function glStandText(lf) {
  const f = lf.fortschritt || { fertig: 0, bloecke: 10 };
  return `${f.fertig} von ${f.bloecke} Blöcken · ${(lf.offen_pflicht || []).length ? "Pflicht noch offen: " + esc(lf.offen_pflicht.join(", ")) : "alle Pflichtblöcke beantwortet ✓"} · <span id="gl-gespeichert">gespeichert</span>`;
}
function glSpeichernSpaeter(schluessel, daten) {
  const s = $("#gl-gespeichert"); if (s) s.textContent = "speichert …";
  clearTimeout(GL.timer[schluessel]);
  GL.timer[schluessel] = setTimeout(() => { delete GL.timer[schluessel]; glSpeichern(daten); }, 700);
}
async function glSpeichern(daten) {
  const s = $("#gl-gespeichert");
  const r = await jpost(`/api/crm/leitfaden/${encodeURIComponent(GL.id)}`, daten);
  if (!r || !r.ok) { if (s) { s.textContent = "⚠️ nicht gespeichert: " + ((r && r.hinweis) || "keine Verbindung"); s.className = "v2-neg"; } return; }
  if (!Object.keys(GL.timer).length) {
    const d = await jget(`/api/crm/leitfaden/${encodeURIComponent(GL.id)}`);
    const st = $("#gl-stand"); if (st && d && d.leitfaden) st.innerHTML = glStandText(d.leitfaden);
  }
}
async function glAlleSpeichern() {             // offene Eingaben sofort schreiben (vor Abschluss/Uebernahme)
  const offen = Object.keys(GL.timer); offen.forEach(k => clearTimeout(GL.timer[k])); GL.timer = {};
  for (const k of offen) {
    const [art, feld] = [k.slice(0, 1), k.slice(2)];
    const el = document.querySelector(art === "f" ? `[data-gl-frage="${feld}"]` : `[data-gl-kopf="${feld}"]`);
    if (el) await glSpeichern(art === "f" ? { frage: feld, text: el.value } : { kopf: { [feld]: el.value } });
  }
}
async function glVorschau(id) {
  await glAlleSpeichern();
  const box = $("#glu-box"); const vg = ($("#gl-vorgang") || {}).value || "";
  const v = await jget(`/api/crm/leitfaden/${encodeURIComponent(id)}/uebernahme?vorgang=${encodeURIComponent(vg)}`);
  if (!v || !v.ok) { box.innerHTML = `<div class="v2-msg err">${esc((v && v.hinweis) || "Keine Vorschau möglich.")}</div>`; return; }
  if (!v.felder.length) { box.innerHTML = `<div class="v2-msg">Nichts Neues – das Briefing von ${esc(v.vorgang)} enthält diese Antworten schon (oder die passenden Fragen sind noch leer).</div>`; return; }
  box.innerHTML = `<div class="v2-sub">Angehakte Felder werden im Briefing von ${esc(v.vorgang)} ersetzt:</div>${v.felder.map(f => `<div class="v2-gl-ueb"><label class="v2-modlbl"><input type="checkbox" data-gl-ueb="${esc(f.feld)}" checked> <b>${esc(f.label)}</b></label>
    ${f.alt ? `<small class="v2-sub">bisher: ${esc(f.alt)}</small>` : ""}<div class="v2-gl-neu">${esc(f.neu).replace(/\n/g, "<br>")}</div></div>`).join("")}
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="gl-uebernehmen" data-id="${esc(id)}" data-val="${esc(v.vorgang)}">Ins Briefing übernehmen</button></div><div id="glu-msg" class="v2-msg"></div>`;
}

// KUNDENORDNER F1: Ordner je Firma + Projekt (NAS), Dateien in 8-MB-Stuecken, Lieferungen uebernehmen
const groesseTxt = (b) => b > 1048576 ? (b / 1048576).toFixed(1).replace(".", ",") + " MB" : Math.max(1, Math.round((b || 0) / 1024)) + " KB";
let KO_NR = "";
async function koLaden(nr, offen) {
  const box = $("#ko-box"); if (!box) return;
  KO_NR = nr;
  const d = await jget(`/api/crm/kunden/${encodeURIComponent(nr)}/ordner`);
  const l = (d && d.ordner) || [];
  const fg = await Promise.all(l.map(o => jget(`/api/crm/kundenordner/${encodeURIComponent(o.id)}/freigaben`)));
  box.innerHTML = (l.length ? l.map((o, oi) => { const n = (o.dateien || []).length;
    const fl = ((fg[oi] && fg[oi].freigaben) || []), aktiv = fl.filter(f => f.aktiv);
    const dateien = (o.dateien || []).map((f, i) => `<div class="v2-list-row"><span>${String(f.mime || "").startsWith("video/") ? "🎬" : String(f.mime || "").startsWith("image/") ? "🖼️" : "📄"}</span><div class="grow"><b><a href="/api/crm/kundenordner/${encodeURIComponent(o.id)}/datei/${i}" target="_blank" rel="noopener">${esc(f.name)}</a></b>
      <small>${groesseTxt(f.groesse)} · ${esc(zeit(f.ts))}${f.quelle ? " · aus Lieferung" : ""}</small></div><button class="v2-btn sm" data-act="ko-datei-weg" data-id="${esc(o.id)}" data-val="${i}" title="Datei aus dem Ordner löschen">✕</button></div>`).join("");
    return `<details class="v2-lf v2-ko" ${offen === o.id ? "open" : ""}><summary><b>🗂️ ${esc(o.name)}</b> <small class="v2-sub">${n} Datei${n === 1 ? "" : "en"}${o.auftrag ? " · " + esc(o.auftrag) : ""}${aktiv.length ? " · 🔗 freigegeben" : ""}</small></summary>
      ${dateien || `<div class="v2-sub">Noch leer.</div>`}
      ${koFreigabenHtml(o, fl)}
      <div class="v2-form"><label class="v2-feld"><small>Dateien hinzufügen (Videos, Bilder, Audio, PDF, Office, ZIP – bis 4 GB je Datei)</small><input id="ko-dateien-${esc(o.id)}" type="file" multiple></label>
      <div id="ko-fort-${esc(o.id)}" class="v2-sub"></div><button class="v2-btn" data-act="ko-hochladen" data-id="${esc(o.id)}" data-val="${esc(nr)}">Hochladen</button></div></details>`; }).join("")
    : `<div class="v2-sub">Noch kein Ordner. Lege je Projekt einen an – darüber gibst du dem Kunden später Dateien frei.</div>`)
    + `<details style="margin-top:8px"><summary><small>+ Ordner anlegen</small></summary><div class="v2-form"><label class="v2-feld"><small>Name *</small><input id="ko-name" class="v2-inp" maxlength="120" placeholder="z. B. Herbstkampagne 2026"></label>
      <button class="v2-btn" data-act="ko-anlegen" data-id="${esc(nr)}">Ordner anlegen</button></div></details><div id="ko-msg" class="v2-msg"></div>`;
}
// KUNDENORDNER F2: Freigabe-Link (Ablauf, optional Passwort, widerrufbar, Abrufe sichtbar)
function koFreigabenHtml(o, fl) {
  const zeile = (f) => { const url = f.link ? location.origin + f.link : "";
    const st = f.widerrufen ? `<span class="v2-badge err">zurückgezogen</span>` : f.aktiv ? `<span class="v2-badge ok">aktiv bis ${esc(datumDe(f.ablauf))}</span>` : `<span class="v2-badge neutral">abgelaufen ${esc(datumDe(f.ablauf))}</span>`;
    const abrufe = (f.abrufe || []).map(a => `${esc(zeit(a.ts))} · ${esc({ seite: "angesehen", datei: "geladen: " + (a.datei || ""), zip: "ZIP geladen" }[a.art] || a.art)}`).join("<br>");
    return `<div class="v2-ko-fg"><div class="v2-ko-status">${st}${f.mit_passwort ? ` <span class="v2-badge neutral">🔒 Passwort</span>` : ""}</div>
      ${f.aktiv && url ? `<div class="v2-ko-link"><input class="v2-inp" readonly value="${esc(url)}" aria-label="Freigabe-Link"><button class="v2-btn sm" data-act="ko-link-kopieren" data-val="${esc(url)}">Kopieren</button></div>` : ""}
      <small class="v2-sub">${f.abrufe_anzahl ? `${f.abrufe_anzahl} Abruf${f.abrufe_anzahl === 1 ? "" : "e"}` : "noch nicht abgerufen"}${(f.versendet || []).length ? ` · ✉️ gesendet an ${esc(f.versendet[f.versendet.length - 1].an)} am ${esc(zeit(f.versendet[f.versendet.length - 1].ts))}` : ""}</small>
      ${abrufe ? `<details><summary><small>Abrufe</small></summary><small class="v2-sub">${abrufe}</small></details>` : ""}
      ${f.aktiv ? `<div class="v2-card-actions">${f.link ? `<button class="v2-btn sm pri" data-act="ko-fg-senden" data-id="${esc(f.fid)}">✉️ Link senden …</button>` : ""}<button class="v2-btn sm" data-act="ko-fg-widerrufen" data-id="${esc(f.fid)}" data-val="${esc(o.id)}">Link zurückziehen</button></div>` : ""}</div>`; };
  return `<div class="v2-ko-freigabe"><b>🔗 Freigabe-Link</b> <small class="v2-sub">Nur ansehen und herunterladen, ohne Anmeldung</small>
    ${fl.filter(f => f.aktiv).map(zeile).join("")}
    <details ${fl.some(f => f.aktiv) ? "" : "open"}><summary><small>+ Neuen Link erstellen</small></summary><div class="v2-an-zeile">
      <label class="v2-feld"><small>Gültig</small><select id="ko-fg-tage-${esc(o.id)}"><option value="7">7 Tage</option><option value="30" selected>30 Tage</option><option value="90">90 Tage</option></select></label>
      <label class="v2-feld"><small>Passwort (optional, mind. 6 Zeichen)</small><input id="ko-fg-pw-${esc(o.id)}" class="v2-inp" type="text" autocomplete="off" placeholder="leer = ohne"></label></div>
      <button class="v2-btn pri" data-act="ko-fg-anlegen" data-id="${esc(o.id)}">🔗 Link erstellen</button></details>
    ${fl.some(f => !f.aktiv) ? `<details><summary><small>Frühere Links (${fl.filter(f => !f.aktiv).length})</small></summary>${fl.filter(f => !f.aktiv).map(zeile).join("")}</details>` : ""}</div>`;
}
async function koFreigabeAnlegen(oid) {
  const r = await jpost(`/api/crm/kundenordner/${encodeURIComponent(oid)}/freigaben`, { tage: Number(($("#ko-fg-tage-" + oid) || {}).value || 30), passwort: (($("#ko-fg-pw-" + oid) || {}).value || "").trim() });
  if (!r || !r.ok) return kundenMsg("ko-msg", (r && r.hinweis) || "Keine Verbindung.", false);
  await koLaden(KO_NR, oid);
  try { await navigator.clipboard.writeText(location.origin + r.link); kundenMsg("ko-msg", `Link erstellt und kopiert – gültig bis ${datumDe(r.ablauf)}${r.mit_passwort ? ". Das Passwort schickst du getrennt (z. B. per Telefon oder SMS)." : "."}`, true); }
  catch (e) { kundenMsg("ko-msg", `Link erstellt – gültig bis ${datumDe(r.ablauf)}.`, true); }
}
// KUNDENORDNER F3: Link per Mail (Vorlage „Dateifreigabe“, mehrere Empfaenger, CC/BCC) -- Senden nur per Klick (CEO-Tor)
let KFS = { fid: "", geaendert: false };
async function koLinkDialog(fid) {
  KFS = { fid, geaendert: false };
  openModal("✉️ Freigabe-Link senden", `<div class="v2-form" id="kfs-form"><div class="v2-empty">Lade…</div></div>`);
  await koLinkVorschau(true);
}
async function koLinkVorschau(erst) {
  const q = new URLSearchParams({ vorlage: ($("#kfs-vorlage") || {}).value || "" });
  const v = await jget(`/api/crm/freigaben/${encodeURIComponent(KFS.fid)}/versandvorschau?${q}`);
  const f = $("#kfs-form"); if (!f) return;
  if (!v || v.ok === false) { f.innerHTML = `<div class="v2-msg err">${esc((v && v.hinweis) || "Keine Verbindung.")}</div>`; return; }
  if (erst) {
    f.innerHTML = `${empfBaustein("kfs", v)}
      ${(v.vorlagen || []).length > 1 ? `<label class="v2-feld"><small>Vorlage</small><select class="v2-inp" id="kfs-vorlage">${v.vorlagen.map(x => `<option value="${esc(x.id)}" ${x.id === v.vorlage ? "selected" : ""}>${esc(x.name)}</option>`).join("")}</select></label>` : ""}
      <label class="v2-feld"><small>Betreff *</small><input class="v2-inp" id="kfs-betreff"></label>
      <label class="v2-feld"><small>Text * (der Link muss drinbleiben)</small><textarea class="v2-inp" id="kfs-text" rows="11"></textarea></label>
      ${v.mit_passwort ? `<div class="v2-msg">🔒 Der Ordner hat ein Passwort – es steht <b>nicht</b> in der Mail. Teile es getrennt mit (Telefon, SMS, Messenger).</div>` : ""}
      <div class="v2-kv"><span>Link gültig bis</span><b>${esc(datumDe(v.ablauf))}</b></div>
      <div class="v2-kv"><span>Absender</span><b>${esc(v.absender || "")}</b></div>
      <div class="v2-card-actions"><button class="v2-btn pri" data-act="kfs-senden" id="kfs-knopf" ${v.bereit ? "" : "disabled title=\"Versand nicht eingerichtet\""}>✉️ Jetzt senden</button></div><div class="v2-msg" id="kfs-msg"></div>`;
    f.addEventListener("input", (e) => { if (e.target.id === "kfs-text" || e.target.id === "kfs-betreff") KFS.geaendert = true; });
    const sel = $("#kfs-vorlage"); if (sel) sel.addEventListener("change", () => { KFS.geaendert = false; koLinkVorschau(false); });
  }
  if (!KFS.geaendert) { $("#kfs-betreff").value = v.betreff; $("#kfs-text").value = v.text; }
}
async function koLinkSenden(el) {
  const body = { an: $("#kfs-an").value.trim(), betreff: $("#kfs-betreff").value.trim(), text: $("#kfs-text").value.trim(),
    vorlage: ($("#kfs-vorlage") || {}).value || "", bestaetigt: true };
  const m = $("#kfs-msg");
  if (!body.an) { m.className = "v2-msg err"; m.textContent = "Bitte mindestens einen Empfänger wählen."; return; }
  if (!confirm(`Freigabe-Link jetzt an ${body.an} senden?`)) return;
  el.disabled = true; m.className = "v2-msg"; m.textContent = "Sende …";
  const r = await jpost(`/api/crm/freigaben/${encodeURIComponent(KFS.fid)}/senden`, body); el.disabled = false;
  if (!r || r.ok === false) { m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Keine Verbindung."; return; }
  return KO_NR ? kundeDetail(KO_NR, `✉️ Freigabe-Link an ${r.an} gesendet – die Mail liegt in der Akte.`) : closeModal();
}
async function koAnlegen(nr) {
  const name = (($("#ko-name") || {}).value || "").trim(); if (!name) return kundenMsg("ko-msg", "Bitte einen Namen angeben.", false);
  const r = await jpost(`/api/crm/kunden/${encodeURIComponent(nr)}/ordner`, { name });
  if (!r || !r.ok) return kundenMsg("ko-msg", (r && r.hinweis) || "Keine Verbindung.", false);
  await koLaden(nr, r.id); kundenMsg("ko-msg", `Ordner „${r.name}“ angelegt.`, true);
}
async function koHochladen(oid, nr, el) {
  const files = [...((($("#ko-dateien-" + oid) || {}).files) || [])]; if (!files.length) return kundenMsg("ko-msg", "Bitte Dateien wählen.", false);
  const fort = $("#ko-fort-" + oid); el.disabled = true;
  try { for (const f of files) await lfHochladen(oid, f, (t) => { if (fort) fort.textContent = t; }, "kundenordner"); }
  catch (e) { el.disabled = false; return kundenMsg("ko-msg", e.message, false); }
  await koLaden(nr, oid); kundenMsg("ko-msg", `${files.length} Datei(en) hochgeladen.`, true);
}
async function koLieferungForm(lid, auftrag) {
  const d = await jget(`/api/crm/auftraege/${encodeURIComponent(auftrag)}/ordner`);
  const l = (d && d.ordner) || [];
  openModal("In Kundenordner übernehmen", `<div class="v2-form"><div class="v2-sub">Die Dateien dieser Lieferung werden in den Ordner kopiert (die Lieferung bleibt unverändert).</div>
    ${l.length ? `<label class="v2-feld"><small>Ordner</small><select id="kol-ordner">${l.map(o => `<option value="${esc(o.id)}">${esc(o.name)}</option>`).join("")}<option value="">+ Neuer Ordner …</option></select></label>` : ""}
    <label class="v2-feld" id="kol-neu" ${l.length ? "hidden" : ""}><small>Name des neuen Ordners</small><input id="kol-name" class="v2-inp" value="${esc(auftrag)}"></label>
    <button class="v2-btn pri" data-act="ko-lief-ok" data-id="${esc(lid)}" data-val="${esc(auftrag)}">Übernehmen</button><div id="kol-msg" class="v2-msg"></div></div>`);
  const sel = $("#kol-ordner"); if (sel) sel.onchange = () => { $("#kol-neu").hidden = !!sel.value; };
}
async function koLieferungOk(lid, auftrag) {
  let oid = ($("#kol-ordner") || {}).value || "";
  if (!oid) { const d = await jget(`/api/crm/auftraege/${encodeURIComponent(auftrag)}/ordner`);
    const r = await jpost(`/api/crm/kunden/${encodeURIComponent((d && d.firma) || "")}/ordner`, { name: ($("#kol-name") || {}).value || auftrag, auftrag });
    if (!r || !r.ok) return kundenMsg("kol-msg", (r && r.hinweis) || "Keine Verbindung.", false); oid = r.id; }
  const r = await jpost(`/api/crm/kundenordner/${encodeURIComponent(oid)}/lieferung`, { lieferung: lid });
  if (!r || !r.ok) return kundenMsg("kol-msg", (r && r.hinweis) || "Keine Verbindung.", false);
  kundenMsg("kol-msg", `${r.uebernommen} Datei(en) übernommen${r.schon_da ? `, ${r.schon_da} lagen schon im Ordner` : ""}.`, true);
}
async function akteHochladen(nr) {
  const f = ($("#ak-datei") || {}).files; if (!f || !f.length) return kundenMsg("ak-msg", "Bitte eine Datei wählen.", false);
  const datei = await blLesen(f[0]);
  const r = await jpost(`/api/crm/kunden/${encodeURIComponent(nr)}/akte`, { datei, art: $("#ak-art").value, titel: $("#ak-titel").value.trim(), datum: $("#ak-datum").value, bezug: $("#ak-bezug").value.trim(), notiz: $("#ak-notiz").value.trim() });
  if (!r || !r.ok) return kundenMsg("ak-msg", (r && r.hinweis) || "Keine Verbindung.", false);
  FK.zl = null; akteLaden(nr); return ulLaden(nr);                 // F3: Upload steht unter Dokumente
}
async function akteZuordnenForm(did) {
  const [o, k] = await Promise.all([jget("/api/crm/akte/offen"), jget("/api/crm/kunden")]);
  const m = ((o && o.mails) || []).find(x => x.id === did); if (!m) return openModal("Mail zuordnen", emptyRow("Diese Mail ist schon zugeordnet."));
  const firmen = ((k && k.firmen) || []).filter(f => f.aktiv !== false);
  openModal("Mail zuordnen", `<div class="v2-form"><div class="v2-kv"><span>Betreff</span><b><a href="/api/crm/akte/${encodeURIComponent(did)}/datei" target="_blank" rel="noopener">${esc(m.titel)}</a></b></div>
    <div class="v2-kv"><span>Von</span><b>${esc(m.mail_von || "?")}</b></div>${m.notiz ? `<div class="v2-kv"><span>Deine Notiz</span><b>${esc(m.notiz)}</b></div>` : ""}
    <label class="v2-feld"><small>Firma</small><select id="az-firma">${firmen.map(f => `<option value="${esc(f.nummer)}" ${(m.kandidaten || [])[0] === f.nummer ? "selected" : ""}>${esc(f.name)} (${esc(firmaNr(f))})</option>`).join("")}</select></label>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="akte-zuordnen-ok" data-id="${esc(did)}">Zuordnen</button><button class="v2-btn" data-act="akte-zuordnen-keine" data-id="${esc(did)}">Gehört zu keiner Firma</button></div></div>`);
}
async function kundeSpeichern(nr) {
  const firma = { ...formWerte("ke", FIRMA_FORM), aktiv: !!($("#ke-aktiv") || {}).checked };
  const r = await jpost("/api/crm/kunden/" + encodeURIComponent(nr), { firma });
  if (!r || !r.ok) return kundenMsg("ke-msg", (r && r.hinweis) || "Fehler.", false);
  const n = Object.keys(r.geaendert || {}).length;
  renderKunden(); return kundeDetail(nr, (n ? `${n} Feld(er) geändert.` : "Keine Änderung.") + (r.rollennummer ? ` Nummer für die neue Rolle: ${r.rollennummer}.` : ""));
}
function kundeApForm(firmaNr, ap) {
  const box = $("#kap-box"); if (!box) return;
  box.innerHTML = `<div class="v2-form" style="margin-top:10px"><b>${ap ? esc(ap.nummer) + " bearbeiten" : "Neuer Ansprechpartner"}</b>${formFelder("kap", AP_FORM, ap || {})}
    ${ap ? `<label class="v2-modlbl"><input type="checkbox" id="kap-aktiv" ${ap.aktiv ? "checked" : ""}> Aktiv</label>` : ""}
    <button class="v2-btn pri" data-act="kunde-ap-speichern" data-id="${esc(ap ? ap.nummer : "")}" data-val="${esc(firmaNr)}">${ap ? "Speichern" : "Anlegen (Nummer wird vergeben)"}</button><div id="kap-msg" class="v2-msg"></div></div>`;
  box.scrollIntoView({ behavior: "smooth", block: "nearest" });
}
async function kundeApSpeichern(apNr, firmaNr) {
  const ansprechpartner = formWerte("kap", AP_FORM);
  if (apNr) ansprechpartner.aktiv = !!($("#kap-aktiv") || {}).checked;
  const r = apNr ? await jpost("/api/crm/ansprechpartner/" + encodeURIComponent(apNr), { ansprechpartner })
    : await jpost(`/api/crm/kunden/${encodeURIComponent(firmaNr)}/ansprechpartner`, { ansprechpartner });
  if (!r || !r.ok) return kundenMsg("kap-msg", (r && r.hinweis) || "Fehler.", false);
  renderKunden(); return kundeDetail(firmaNr, apNr ? "Ansprechpartner gespeichert." : `${r.nummer} angelegt.`);
}
async function kundeCollabZu(collab) {
  const f = (KUNDEN.firmen || []).filter(x => x.aktiv);
  if (!f.length) return alert("Noch keine Firma angelegt — nutze „+ Als Firma anlegen“.");
  openModal("Collab zuordnen", `<div class="v2-form"><div class="v2-sub">Collab-Firma <b>${esc(collab)}</b> einer bestehenden Firmenkundennummer zuordnen:</div>
    <select id="kcz-nr">${f.map(x => `<option value="${esc(x.nummer)}">${esc(x.nummer)} · ${esc(x.name)}</option>`).join("")}</select>
    <button class="v2-btn pri" data-act="kunde-collab-ok" data-id="${esc(collab)}">Zuordnen</button><div id="kcz-msg" class="v2-msg"></div></div>`);
}

/* =========================== Angebote (KUNDEN_FINANZEN Etappe 3 + 3b) =========================== */
// Angebot AN-JJJJ-NNNN zu Firma + Ansprechpartner; Positionen aus dem Leistungskatalog, Zuschläge + Paketrabatt,
// PDF im Hanserautisch-Look, Gmail-Entwurf mit Anhang (Senden = CEO), Kalender-Erinnerungen; Katalog + Preisliste.
const AN_STATUS = { entwurf: ["Entwurf", "neutral"], versendet: ["Versendet", "wartet"], angenommen: ["Angenommen", "ok"], abgelehnt: ["Abgelehnt", "err"], abgelaufen: ["Abgelaufen", "err"] };
const anBadge = (st) => { const [l, c] = AN_STATUS[st] || [st, "neutral"]; return `<span class="v2-badge ${c}">${esc(l)}</span>`; };
const cent2eur = (c) => (Number(c || 0) / 100).toLocaleString("de-DE", { style: "currency", currency: "EUR" });
const cent2feld = (c) => (Number(c || 0) / 100).toLocaleString("de-DE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const heuteIso = (plus = 0) => { const d = new Date(); d.setDate(d.getDate() + plus); return d.toLocaleDateString("sv-SE"); };
const zahl = (t) => { t = String(t || "").replace(/[€\s]/g, ""); if (t.includes(",")) t = t.replace(/\./g, "").replace(",", "."); else if (/^-?\d{1,3}(\.\d{3})+$/.test(t)) t = t.replace(/\./g, ""); const n = Number(t); return isFinite(n) ? n : NaN; };
const pz = (p) => String(p).replace(".", ",");
let AN_FIRMEN = [], KATALOG = null, KAT_DARF = false;
let IST_KONTAKTE = {};
async function katalogLaden(neu) { if (!KATALOG || neu) { const d = await jget("/api/crm/katalog"); KATALOG = d && d.katalog; KAT_DARF = !!(d && d.darf_aendern); OMR = (d && d.omr) || OMR; IST_KONTAKTE = (d && d.ist_kontakte) || {}; } return KATALOG; }
// Etappe 16: Reichweiten-Formate = Kontakte × TKP / 1.000 + Produktion (auf 10 € gerundet); OMR-Werte als Vergleich
let OMR = { werte: {} };
const tkpPreis = (kontakte, tkpCent, prodCent) => Math.round((kontakte * tkpCent / 1000 + prodCent) / 1000) * 1000;
// Alte Katalog-Positionen ohne gespeicherte TKP-Werte (vor dem 2026-10-02): beim Bearbeiten TKP-Zeile aus dem Katalog
// ergaenzen -- nur wenn der heutige Preis genau aus einem TKP folgt; der Preis bleibt, gespeichert wird erst beim Speichern
function katalogTkp(p) {
  if (!p || p.kontakte || !p.katalog_id || !KATALOG || p.einzelpreis_cent == null) return p;
  const it = KATALOG.gruppen.flatMap(g => g.items).find(i => i.id === p.katalog_id);
  if (!it || !it.kontakte) return p;
  const prod = it.produktion_cent || 0, roh = (p.einzelpreis_cent - prod) * 1000 / it.kontakte;
  const tkp = [Math.round(roh / 100) * 100, Math.round(roh)].find(t => t > 0 && tkpPreis(it.kontakte, t, prod) === p.einzelpreis_cent);
  return tkp ? { ...p, kontakte: it.kontakte, produktion_cent: prod, tkp_min_cent: it.tkp_min_cent, tkp_max_cent: it.tkp_max_cent, omr: it.omr || p.omr, tkp_cent: tkp } : p;
}
const omrText = (key) => { const w = (OMR.werte || {})[key]; return w ? `OMR ${w.min}–${w.max} € (${w.name})` : ""; };
const katItem = (id) => { for (const g of (KATALOG && KATALOG.gruppen) || []) for (const it of g.items) if (it.id === id) return [it, g]; return [null, null]; };

RENDER.angebote = renderAngebote;
async function renderAngebote() {
  const sub = SUBTAB.angebote || "offen";
  if (sub === "katalog") return renderKatalog();
  if (sub === "auftraege") return renderAuftraege();
  if (sub === "preisliste") return renderPreisliste();
  const d = await jget("/api/crm/angebote") || {};
  const alle = d.angebote || [];
  const offen = alle.filter(a => ["entwurf", "versendet"].includes(a.anzeige_status));
  const liste = sub === "offen" ? offen : alle;
  const jahr = String(new Date().getFullYear());
  const summe = (l) => l.reduce((s, a) => s + (a.summe_cent || 0), 0);
  const angen = alle.filter(a => a.status === "angenommen" && a.datum.startsWith(jahr));
  const rows = liste.map(a => `<tr class="klick" data-act="an-detail" data-id="${esc(a.nummer)}"><td><b>${esc(a.nummer)}</b></td><td>${esc(a.firma_name || a.firma)}</td><td>${esc(a.titel || "")}</td><td>${esc(new Date(a.datum).toLocaleDateString("de-DE"))}</td><td style="text-align:right">${cent2eur(a.summe_cent)}</td><td>${anBadge(a.anzeige_status)}</td></tr>`).join("");
  const body = `${kpiTile("Offene Angebote", String(offen.length), null, cent2eur(summe(offen)))}${kpiTile("Versendet", String(alle.filter(a => a.anzeige_status === "versendet").length), null, "warten auf Antwort")}
    ${kpiTile("Angenommen " + jahr, String(angen.length), null, cent2eur(summe(angen)))}
    ${tile(sub === "offen" ? "Offene Angebote" : "Alle Angebote", rows ? `<table class="v2-table"><thead><tr><th>Nr.</th><th>Firma</th><th>Titel</th><th>Datum</th><th style="text-align:right">Summe</th><th>Status</th></tr></thead><tbody>${rows}</tbody></table>` : emptyRow(sub === "offen" ? "Keine offenen Angebote — oben rechts „+ Neues Angebot“." : "Noch kein Angebot."), "w12")}`;
  $("#v2-app").innerHTML = anKopf() + `<div class="v2-grid">${body}</div>`;
}
const anKopf = (auftraege = false) => secHead("Angebote & Aufträge", auftraege   // im Reiter Aufträge: neuer Auftrag (ohne Angebot)
    ? `<button class="v2-btn pri" data-act="ab-manuell">+ Neuer Auftrag</button>` : `<button class="v2-btn pri" data-act="an-neu">+ Neues Angebot</button>`) + tabs("angebote", [["offen", "Offen"], ["alle", "Alle"], ["auftraege", "Aufträge"], ["katalog", "Katalog"], ["preisliste", "Preisliste"]]);

/* ---------- Editor ---------- */
function provText(pr) {      // wie core/angebote.provision_text
  if (!pr) return "";
  if (pr.art === "stueck") return `${cent2eur(pr.satz_cent)} je verkauftem Artikel` + (pr.stueck != null ? ` · abgerechnet: ${pr.stueck} × ${cent2eur(pr.satz_cent)}` : "");
  return `${pz(pr.prozent)} % vom vermittelten Umsatz` + (pr.basis_cent != null ? ` · abgerechnet: ${pz(pr.prozent)} % von ${cent2eur(pr.basis_cent)}` : "");
}
const posBetrag = (p) => p.spaeter_am ? "folgt " + datumDe(p.spaeter_am) : p.provision && p.provision.stueck == null && p.provision.basis_cent == null ? "nach Abrechnung" : cent2eur(p.gesamt_cent);
function anProvBetrag(z) {   // Cent der Provision oder null (noch nicht abgerechnet)
  const art = $(".an-p-prov-art", z).value, w = zahl($(".an-p-prov-wert", z).value), abF = $(".an-p-prov-ab", z);
  if (!abF || abF.value.trim() === "") return null;
  const ab = zahl(abF.value);
  return art === "stueck" ? Math.round(ab * w * 100) : Math.round(ab * 100 * w / 100);
}
let AN_KONTEXT = "angebot";   // "rechnung": Provision abrechnen (Etappe 23)
function anProvFelder(pr) {
  const st = pr.art === "stueck";
  const wert = st ? cent2feld(pr.satz_cent ?? pr.wert_cent ?? 0) : pz(pr.prozent ?? 0);
  const ab = st ? (pr.stueck ?? "") : (pr.basis_cent != null ? cent2feld(pr.basis_cent) : "");
  return `<div class="an-p-prov"><small>Provision</small><select class="v2-inp an-p-prov-art"><option value="stueck" ${st ? "selected" : ""}>€ je verkauftem Artikel</option><option value="prozent" ${st ? "" : "selected"}>% vom Umsatz</option></select>
    <input class="v2-inp an-p-prov-wert" value="${esc(wert)}" inputmode="decimal" aria-label="Provisionssatz">
    ${AN_KONTEXT === "rechnung" ? `<small>Abrechnung:</small><input class="v2-inp an-p-prov-ab" value="${esc(String(ab))}" inputmode="decimal" placeholder="${st ? "verkaufte Stück" : "vermittelter Umsatz €"}" aria-label="Abrechnung">` : `<small class="v2-sub">wird nach der Kooperation abgerechnet</small>`}</div>`;
}
let RE_AUS_AUFTRAG = false, RE_FOLGE = false;   // RE_FOLGE: Entwurf einer Folgerechnung (kein „später abrechnen“)
function anPosOrig(p) {                                         // Rechnung: Bezugspreis, dessen Aenderung einen Grund braucht
  if (AN_KONTEXT !== "rechnung" || p.provision || p.einzelpreis_cent == null) return "";
  if (p.preis_vorher_cent != null) return String(p.preis_vorher_cent);
  return p.katalog_id || p.kontakte || RE_AUS_AUFTRAG ? String(p.einzelpreis_cent) : "";
}
const anGrundText = (orig, grund) => grund ? `<small class="an-p-grund">✎ Preis geändert${orig !== "" ? " (vorher " + cent2eur(Number(orig)) + ")" : ""} · Grund: ${esc(grund)}</small>` : "";
function anRwFelder(rw) {   // TKP_ABRECHNUNG T2: erzielte Kontakte je Leistung (Rechnung); Abweichung von der Messung nur mit Grund
  return `<div class="an-p-rw">${rw.zeilen.map((z, i) => `<div class="an-p-rw-z" data-i="${i}"><small>${esc(z.titel)} · geplant ${esc(Number(z.plan).toLocaleString("de-DE"))} · gemessen ${z.gemessen == null ? "–" : esc(Number(z.gemessen).toLocaleString("de-DE"))} · ${esc(cent2eur(z.tkp_cent))} TKP</small>
    <input class="v2-inp an-p-rw-ist" inputmode="numeric" value="${z.ist == null ? "" : esc(String(z.ist))}" placeholder="erzielte ${esc(z.kontakt || "Kontakte")}" aria-label="Erzielte Kontakte">
    <input class="v2-inp an-p-rw-grund" value="${esc(z.grund || "")}" placeholder="Grund, falls abweichend von der Messung" aria-label="Grund"></div>`).join("")}
    <small class="v2-sub">${rw.offen ? "⏳ Noch nicht alles gemessen – Kennzahlen der Postings erfassen, dann „🧾 Rechnung erstellen“ im Auftrag zieht sie nach." : "Betrag rechnet LUNA beim Speichern neu."}</small></div>`;
}
function anPosZeile(p = {}) {
  const orig = anPosOrig(p), tkpFest = (p.kontakte && AN_KONTEXT !== "rechnung") || p.reichweite;   // Rechnung: Preis immer direkt aenderbar
  const tkp = p.kontakte ? `<div class="an-p-tkp"><small>TKP</small><input class="v2-inp an-p-tkpwert" type="number" min="${(p.tkp_min_cent || 100) / 100}" max="${(p.tkp_max_cent || 50000) / 100}" step="1" value="${esc(String((p.tkp_cent || p.tkp_min_cent) / 100))}" aria-label="TKP in Euro"><small>€ · Spanne ${esc(String((p.tkp_min_cent || p.tkp_cent) / 100))}–${esc(String((p.tkp_max_cent || p.tkp_cent) / 100))} €${p.omr ? " · " + esc(omrText(p.omr)) : ""} · ${esc(Number(p.kontakte).toLocaleString("de-DE"))} Kontakte + ${esc(cent2eur(p.produktion_cent || 0))} Produktion</small></div>` : "";
  const prov = p.provision ? anProvFelder(p.provision) : p.reichweite ? anRwFelder(p.reichweite) : "";
  return `<div class="v2-an-pos${p.provision ? " v2-an-prov" : ""}" data-prov="${p.provision ? "1" : ""}" data-rw="${p.reichweite ? esc(JSON.stringify(p.reichweite)) : ""}" data-orig="${esc(p.reichweite ? "" : orig)}" data-grund="${esc(p.preis_grund || "")}" data-katalog="${esc(p.katalog_id || "")}" data-gruppe="${esc(p.gruppe || "")}" data-farbe="${esc(p.gruppe_farbe || "")}" data-kontakte="${esc(String(p.kontakte || ""))}" data-prod="${esc(String(p.produktion_cent || 0))}" data-tmin="${esc(String(p.tkp_min_cent || ""))}" data-tmax="${esc(String(p.tkp_max_cent || ""))}" data-omr="${esc(p.omr || "")}">
    <div class="v2-an-text"><input class="v2-inp an-p-beschreibung" value="${esc(p.beschreibung || "")}" placeholder="Leistung">
      <input class="v2-inp an-p-detail" value="${esc(p.detail || "")}" placeholder="Detail (Reichweite, Hinweis) – optional">${tkp}${prov}${AN_KONTEXT === "rechnung" && !RE_FOLGE ? `<label class="an-p-spaeter-box"><small>⏭ Später abrechnen am</small><input type="date" class="v2-inp an-p-spaeter" value="${esc(p.spaeter_am || "")}" aria-label="Später abrechnen am"><small class="v2-sub">leer = jetzt abrechnen · mit Datum = Teilrechnung, Position folgt</small></label>` : ""}<span class="an-p-grund-box">${anGrundText(orig, p.preis_grund)}</span></div>
    <input class="v2-inp an-p-menge" value="${esc(p.menge != null ? String(p.menge).replace(".", ",") : "1")}" placeholder="Menge" inputmode="decimal" aria-label="Menge">
    <input class="v2-inp an-p-einheit" value="${esc(p.einheit || "")}" placeholder="Einheit" aria-label="Einheit">
    <input class="v2-inp an-p-preis" value="${p.einzelpreis_cent != null ? cent2feld(p.einzelpreis_cent) : ""}" placeholder="Einzelpreis €" inputmode="decimal" aria-label="Einzelpreis" ${tkpFest ? 'readonly title="folgt aus dem TKP"' : ""}>
    <span class="an-p-gesamt">–</span>
    <button class="v2-btn v2-an-weg" data-act="an-pos-weg" title="Position löschen" aria-label="Position löschen">🗑</button></div>`;
}
document.addEventListener("change", (e) => {                // Rechnung: Preisaenderung gegen den Bezugspreis -> Grund abfragen
  const pr = e.target; if (!(pr instanceof HTMLInputElement) || !pr.classList.contains("an-p-preis") || AN_KONTEXT !== "rechnung") return;
  const z = pr.closest(".v2-an-pos"); if (!z || !z.dataset.orig) return;
  const neu = Math.round(zahl(pr.value) * 100), orig = Number(z.dataset.orig);
  if (neu === orig) { z.dataset.grund = ""; $(".an-p-grund-box", z).innerHTML = ""; return; }
  if (z.dataset.grund) { $(".an-p-grund-box", z).innerHTML = anGrundText(z.dataset.orig, z.dataset.grund); return; }
  const grund = (prompt(`Preis von ${cent2eur(orig)} auf ${cent2eur(neu)} ändern – Grund? (wird an der Position vermerkt, nicht auf der Rechnung gedruckt)`, "") || "").trim();
  if (!grund) { pr.value = cent2feld(orig); anSumme(); return; }
  z.dataset.grund = grund; $(".an-p-grund-box", z).innerHTML = anGrundText(z.dataset.orig, grund);
  if (z.dataset.kontakte) { delete z.dataset.kontakte; const t = $(".an-p-tkp", z); if (t) t.remove(); }   // eigener Preis statt TKP
  anSumme();
});
/* Firmen-Suche mit Vorschlägen (statt Dropdown) */
function firmaSucheVerdrahten() {   // genutzt von Angebots- und Rechnungs-Editor
  const such = $("#an-firma-suche"); if (!such) return;
  such.addEventListener("input", () => { $("#an-firma").value = ""; $("#an-ap").innerHTML = `<option value="">— erst Firma wählen —</option>`; firmaListe(); });
  such.addEventListener("focus", () => { if (!$("#an-firma").value) firmaListe(); });
  such.addEventListener("keydown", (e) => {
    const box = $("#an-firma-treffer"); const z = [...box.querySelectorAll(".v2-auto-z")]; const i = z.findIndex(x => x.classList.contains("aktiv"));
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); if (box.hidden) return firmaListe(); if (!z.length) return; z[i]?.classList.remove("aktiv"); z[(i + (e.key === "ArrowDown" ? 1 : -1) + z.length) % z.length].classList.add("aktiv"); }
    else if (e.key === "Enter") { e.preventDefault(); const t = z[Math.max(i, 0)]; if (t) firmaWaehlen(t.dataset.id); }
    else if (e.key === "Escape") { e.stopPropagation(); box.hidden = true; }
  });
}
function firmaTreffer(q) {
  q = (q || "").trim().toLowerCase();
  return AN_FIRMEN.filter(f => !q || [f.nummer, f.name, f.ort, f.plz].filter(Boolean).join(" ").toLowerCase().includes(q)).slice(0, 8);
}
function firmaListe() {
  const box = $("#an-firma-treffer"); if (!box) return;
  const t = firmaTreffer($("#an-firma-suche").value);
  box.innerHTML = t.length ? t.map((f, i) => `<button type="button" class="v2-auto-z${i === 0 ? " aktiv" : ""}" data-act="an-firma-wahl" data-id="${esc(f.nummer)}"><b>${esc(f.name)}</b><small>${esc(f.nummer)}${f.ort ? " · " + esc(f.ort) : ""}</small></button>`).join("")
    : `<div class="v2-auto-leer">Keine Firma gefunden — unter „🏢 Kunden“ anlegen.</div>`;
  box.hidden = false;
}
async function firmaWaehlen(nr) {
  const f = AN_FIRMEN.find(x => x.nummer === nr); if (!f) return;
  $("#an-firma").value = f.nummer; $("#an-firma-suche").value = `${f.name} (${f.nummer})`;
  const box = $("#an-firma-treffer"); if (box) box.hidden = true;
  await anApListe("");
}
// BELEG_EINE_EBENE: Formular als Baustein -- im Fenster (Neu anlegen) und in der Detailansicht (Entwurf / nur lesen)
async function belegFormDaten() {
  const [k] = await Promise.all([jget("/api/crm/kunden"), katalogLaden()]);
  AN_FIRMEN = ((k && k.firmen) || []).filter(f => f.aktiv);
}
let FORM_GEAENDERT = false;                                       // ungespeicherte Eingaben im Beleg-Formular
const belegAnsichtWahl = () => { try { return localStorage.getItem("luna-beleg-ansicht") === "vorschau" ? "vorschau" : "formular"; } catch { return "formular"; } };
function belegZweiAnsichten(formular, vorschau) {                 // Umschalter Formular | Vorschau (Belegblatt)
  const v = belegAnsichtWahl();
  return `<div class="v2-ansicht" data-ansicht="${v}"><div class="v2-ansicht-wahl" role="group" aria-label="Ansicht">
    <button class="${v === "formular" ? "on" : ""}" data-act="bl-ansicht" data-val="formular">✎ Formular</button><button class="${v === "vorschau" ? "on" : ""}" data-act="bl-ansicht" data-val="vorschau">📄 Vorschau</button></div>
    <div class="v2-ansicht-formular">${formular}</div><div class="v2-ansicht-vorschau">${vorschau}</div></div>`;
}
// Formular verdrahten. `sperre` = Grund -> nur lesen (keine Eingabe, keine Knoepfe); `summen` = Summen-Zeilen vom Server
async function belegFormularFertig(sperre, ap, summen) {
  const root = document.querySelector("#v2-modal .v2-an-editor"); if (!root) return;
  await anApListe(ap || "");
  if (sperre) {
    root.classList.add("gesperrt");
    root.querySelectorAll("input, select, textarea").forEach(e => { e.disabled = true; });
    root.querySelectorAll("button, .v2-an-kat, .v2-an-neu, #an-pos-leer").forEach(e => { e.hidden = true; });
    root.querySelectorAll("input:not([type=checkbox]):not([type=hidden]), textarea").forEach(e => {   // leere Felder ruhig darstellen
      if (e.value) return;
      if (e.classList.contains("an-p-detail")) e.hidden = true;
      else if (e.type === "date") { e.type = "text"; e.value = "–"; }
      else e.placeholder = "–"; });
    root.querySelectorAll(".v2-mods").forEach(m => {               // nur gewaehlte Zuschlaege zeigen
      m.querySelectorAll(".v2-modlbl").forEach(l => { const c = l.querySelector("input"); if (c && !c.checked) l.hidden = true; });
      if (![...m.querySelectorAll(".v2-modlbl")].some(l => !l.hidden)) { m.hidden = true; const t = m.previousElementSibling; if (t && t.tagName === "SMALL") t.hidden = true; } });
    root.insertAdjacentHTML("afterbegin", `<div class="v2-msg v2-gesperrt-hinweis">🔒 ${esc(sperre)}</div>`);
  } else {
    firmaSucheVerdrahten();
    root.addEventListener("input", () => { FORM_GEAENDERT = true; });
    root.addEventListener("input", anSumme); root.addEventListener("change", anSumme);
  }
  anSumme();
  const box = $("#an-summe-box");
  if (summen && box) box.innerHTML = `<table class="v2-table v2-summen-fest"><tbody>${summen}</tbody></table>`;
  if (sperre) { const l = $("#an-pos-leer"); if (l) l.hidden = true; }
  FORM_GEAENDERT = false;
}
function anFormHtml(a, { nummer = "", tkpErgaenzen = false } = {}) {
  const b = a.bloecke || {};
  const fa = AN_FIRMEN.find(f => f.nummer === a.firma);
  const gewaehlt = new Set((a.zuschlaege || []).map(z => z.id));
  const zuListe = [...((KATALOG && KATALOG.zuschlaege) || []), ...(a.zuschlaege || []).filter(z => !((KATALOG && KATALOG.zuschlaege) || []).some(k => k.id === z.id))];
  const zuHtml = zuListe.map(z => { const alt = (a.zuschlaege || []).find(x => x.id === z.id); const pr = alt ? alt.prozent : z.prozent;
    return `<label class="v2-modlbl"><input type="checkbox" class="an-zu" value="${esc(z.id)}" data-name="${esc(z.name)}" data-prozent="${esc(String(pr))}" ${gewaehlt.has(z.id) ? "checked" : ""}> +${esc(pz(pr))} % ${esc(z.name)}</label>`; }).join("");
  const rmax = esc(String((KATALOG && KATALOG.rabatt_max) || 30));
  return `<div class="v2-form v2-an-editor">
    <div class="v2-an-kopf">
      <div class="v2-form">
        <div class="v2-feld v2-auto-feld"><small>Firma * (Name, Kundennummer oder Ort tippen)</small>
          <input id="an-firma-suche" class="v2-inp" autocomplete="off" placeholder="Firma suchen …" value="${fa ? esc(`${fa.name} (${fa.nummer})`) : ""}">
          <input type="hidden" id="an-firma" value="${esc(fa ? fa.nummer : "")}"><div id="an-firma-treffer" class="v2-auto" hidden></div></div>
        <label class="v2-feld"><small>Ansprechpartner</small><select id="an-ap"></select></label>
        <label class="v2-feld"><small>Titel / Untertitel (leer = „${esc(b.untertitel || (KATALOG && KATALOG.texte.untertitel) || "")}“)</small><input id="an-titel" value="${esc(a.titel || "")}" placeholder="z. B. Kampagne Herbst"></label>
      </div>
      <div class="v2-form">
        <div class="v2-an-zeile"><label class="v2-feld"><small>Datum</small><input id="an-datum" type="date" value="${esc(a.datum)}"></label>
          <label class="v2-feld"><small>Gültig bis</small><input id="an-gueltig" type="date" value="${esc(a.gueltig_bis)}"></label>
          <label class="v2-feld"><small>Nachfassen nach (Tagen)</small><input id="an-nachfassen" type="number" min="1" max="90" value="${esc(String(a.nachfassen_tage || 7))}"></label></div>
        <div class="v2-an-zeile"><label class="v2-feld"><small>Präsentation (Canva-Link)</small><select id="an-praes">${[["de", "Deutsch"], ["en", "Englisch"], ["", "keine"]].map(([v, l]) => `<option value="${v}" ${(a.nummer ? ((a.praesentation || {}).sprache || "") : "de") === v ? "selected" : ""}>${l}</option>`).join("")}</select></label></div>
        <div class="v2-an-zeile"><label class="v2-feld"><small>Layout</small><select id="an-layout"><option value="hanserautisch" ${a.layout !== "standard" ? "selected" : ""}>Hanserautisch</option><option value="standard" ${a.layout === "standard" ? "selected" : ""}>Schlicht (DIN)</option></select></label>
          <label class="v2-modlbl"><input type="checkbox" id="an-zeige-kalk" ${b.zeige_kalkulation !== false ? "checked" : ""}> „So kalkulieren wir“</label>
          <label class="v2-modlbl"><input type="checkbox" id="an-zeige-kz" ${b.zeige_kennzahlen !== false ? "checked" : ""}> Kennzahlen</label>
          <label class="v2-modlbl"><input type="checkbox" id="an-tkp-zeigen" ${b.tkp_zeigen !== false ? "checked" : ""}> Rechnung Kontakte × TKP zeigen</label>
          <label class="v2-modlbl"><input type="checkbox" id="an-omr-zeigen" ${b.omr_zeigen ? "checked" : ""}> OMR-Vergleich mit Link zeigen</label></div>
      </div>
    </div>
    <h3>Positionen <small class="v2-sub">Preise ohne Umsatzsteuer (Kleinunternehmer § 19 UStG)</small></h3>
    <div class="v2-an-kat"><button class="v2-btn pri" data-act="an-pos-neu">+ Neue Position</button>
      <label class="v2-feld" style="margin-left:auto"><small>Community-Fit (TKP innerhalb der Spanne)</small><select id="an-fit" class="v2-inp"><option value="0">Standard – unterer TKP</option><option value="0.5">Gute Passung – Mitte</option><option value="1">Sehr gute Passung – oberer TKP</option></select></label></div>
    <div class="v2-an-pos v2-an-pos-kopf"><span>Leistung / Detail</span><span>Menge</span><span>Einheit</span><span>Einzelpreis</span><span>Gesamt</span><span></span></div>
    <div id="an-pos">${(a.positionen || []).map(p => anPosZeile(tkpErgaenzen ? katalogTkp(p) : p)).join("")}</div>
    <div id="an-pos-leer" class="v2-empty">Noch keine Position — „+ Neue Position“ antippen und das Produkt wählen.</div>
    <div class="v2-an-fuss">
      <div class="v2-form">
        ${zuHtml ? `<small class="v2-sub">Zuschläge (Prozent auf die Summe aller Formate)</small><div class="v2-mods" id="an-zu-box">${zuHtml}</div>` : ""}
        <label class="v2-feld"><small>Paketrabatt in % (0–${rmax}, nur gegen Laufzeit oder Volumen)</small><input id="an-rabatt" type="number" min="0" max="${rmax}" step="0.5" value="${esc(String(a.rabatt_prozent || 0))}"></label>
        ${anWareFelder(a.ware)}
        ${anZahlungFelder(a.zahlung)}
        ${anAbrechnungFelder(a.abrechnung)}
      </div>
      <div id="an-summe-box" class="v2-an-summen"></div>
    </div>
    <div class="v2-an-kopf">
      <label class="v2-feld"><small>Einleitung (leer = Standardtext)</small><textarea id="an-einleitung" rows="3" class="v2-inp">${esc(a.einleitung || "")}</textarea></label>
      <label class="v2-feld"><small>Schluss (nur schlichtes Layout; leer = Standardtext mit Gruß)</small><textarea id="an-schluss" rows="3" class="v2-inp">${esc(a.schluss || "")}</textarea></label>
    </div>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="an-speichern" data-id="${esc(nummer || "")}">${nummer ? "Änderungen speichern" : "Anlegen (Nummer wird vergeben)"}</button><div id="an-msg" class="v2-msg"></div></div></div>`;
}
async function anEditor(nummer, firmaVorwahl, modus) {
  if (nummer) return anDetail(nummer);                            // Bearbeiten passiert im Beleg selbst
  AN_KONTEXT = "angebot";
  const alsAuftrag = modus === "auftrag";                         // Etappe 31: Auftrag ohne Angebot, gleicher Editor
  openModal(alsAuftrag ? "Neuer Auftrag" : "Neues Angebot", `<div class="v2-empty">Lade…</div>`, true);
  await belegFormDaten();
  if (!AN_FIRMEN.length) return openModal("Neues Angebot", emptyRow("Zuerst unter „🏢 Kunden“ eine Firma anlegen."), true);
  const a = { firma: firmaVorwahl || AN_FIRMEN[0].nummer, datum: heuteIso(), gueltig_bis: heuteIso(14), nachfassen_tage: 7, positionen: [], zuschlaege: [], rabatt_prozent: 0, layout: "hanserautisch" };
  openModal(alsAuftrag ? "Neuer Auftrag" : "Neues Angebot", anFormHtml(a), true);
  await belegFormularFertig("", "");
  if (alsAuftrag) abEditorUmbauen();
}
async function anApListe(vorwahl) {
  const nr = ($("#an-firma") || {}).value; const sel = $("#an-ap"); if (!sel) return;
  if (!nr) { sel.innerHTML = `<option value="">— erst Firma wählen —</option>`; return; }
  const d = await jget("/api/crm/kunden/" + encodeURIComponent(nr));
  const aps = ((d && d.firma && d.firma.ansprechpartner_liste) || []).filter(x => x.aktiv || x.nummer === vorwahl);
  sel.innerHTML = `<option value="">— keiner —</option>` + aps.map(x => `<option value="${esc(x.nummer)}" ${x.nummer === vorwahl ? "selected" : ""}>${esc(x.nummer)} · ${esc([x.vorname, x.nachname].filter(Boolean).join(" "))}${x.mail ? " · " + esc(x.mail) : ""}</option>`).join("");
}
function katPosDaten(id) {                                    // Katalog-Artikel -> Positionsdaten (TKP nach Community-Fit)
  const [it, g] = katItem(id); if (!it) return null;
  const fit = ($("#an-fit") || {}).value || "0", tk = it.kontakte ? Math.round((it.tkp_min_cent + Number(fit) * (it.tkp_max_cent - it.tkp_min_cent)) / 100) * 100 : null;
  return ({ beschreibung: it.name, detail: [it.basis, it.hinweis].filter(Boolean).join(" · "), menge: 1, einheit: it.einheit, einzelpreis_cent: it.kontakte ? tkpPreis(it.kontakte, tk, it.produktion_cent || 0) : it.preis_cent, katalog_id: it.id, gruppe: g.name, gruppe_farbe: g.farbe,
    kontakte: it.kontakte, tkp_cent: tk, tkp_min_cent: it.tkp_min_cent, tkp_max_cent: it.tkp_max_cent, produktion_cent: it.produktion_cent, omr: it.omr,
    ...(it.provision_art ? { provision: it.provision_art === "stueck" ? { art: "stueck", satz_cent: it.provision_wert } : { art: "prozent", prozent: it.provision_wert }, einzelpreis_cent: 0 } : {}) });
}
function anProduktZeile() {                                   // neue Position: erst Produkt waehlen (Katalog oder frei)
  const opt = ((KATALOG && KATALOG.gruppen) || []).map(g => `<optgroup label="${esc(g.name)}">${g.items.filter(it => it.aktiv).map(it => `<option value="${esc(it.id)}">${esc(it.name)} — ${cent2eur(it.preis_cent)}${it.einheit ? " / " + esc(it.einheit) : ""}</option>`).join("")}</optgroup>`).join("");
  return `<div class="v2-an-pos v2-an-neu"><div class="v2-an-text"><select class="v2-inp an-p-produkt" aria-label="Produkt wählen"><option value="">Produkt wählen …</option>${opt}<option value="__frei">Freie Position (ohne Katalog)</option></select></div>
    <button class="v2-btn v2-an-weg" data-act="an-pos-weg" title="Position löschen" aria-label="Position löschen">🗑</button></div>`;
}
document.addEventListener("change", (e) => {
  const sel = e.target; if (!(sel instanceof HTMLSelectElement) || !sel.classList.contains("an-p-produkt") || !sel.value) return;
  const z = sel.closest(".v2-an-pos"), daten = sel.value === "__frei" ? {} : katPosDaten(sel.value); if (!z || !daten) return;
  z.insertAdjacentHTML("afterend", anPosZeile(daten)); const neu = z.nextElementSibling; z.remove();
  anSumme(); const f = neu && $(sel.value === "__frei" ? ".an-p-beschreibung" : ".an-p-menge", neu); if (f) f.focus();
});
function anPositionen() {
  return [...document.querySelectorAll("#an-pos .v2-an-pos:not(.v2-an-neu)")].map(z => ({ beschreibung: $(".an-p-beschreibung", z).value.trim(), detail: $(".an-p-detail", z).value.trim(), menge: $(".an-p-menge", z).value.trim(), einheit: $(".an-p-einheit", z).value.trim(), einzelpreis: $(".an-p-preis", z).value.trim(),
    katalog_id: z.dataset.katalog || "", gruppe: z.dataset.gruppe || "", gruppe_farbe: z.dataset.farbe || "",
    ...(z.dataset.kontakte ? { kontakte: Number(z.dataset.kontakte), tkp_cent: Math.round(zahl($(".an-p-tkpwert", z).value) * 100), produktion_cent: Number(z.dataset.prod || 0),
      tkp_min_cent: z.dataset.tmin, tkp_max_cent: z.dataset.tmax, omr: z.dataset.omr } : {}),
    ...(z.dataset.orig && !z.dataset.kontakte ? { preis_vorher_cent: Number(z.dataset.orig), ...(z.dataset.grund ? { preis_grund: z.dataset.grund } : {}) } : {}),
    ...(z.dataset.rw ? { menge: "1", reichweite: anRwDaten(z) } : {}),
    ...(z.dataset.prov ? { menge: "1", einzelpreis: "0", provision: { art: $(".an-p-prov-art", z).value, wert: $(".an-p-prov-wert", z).value.trim(), ...($(".an-p-prov-ab", z) && $(".an-p-prov-ab", z).value.trim() !== "" ? { abrechnung: $(".an-p-prov-ab", z).value.trim() } : {}) } } : {}),
    ...($(".an-p-spaeter", z) && /^\d{4}-\d{2}-\d{2}$/.test($(".an-p-spaeter", z).value) ? { spaeter_am: $(".an-p-spaeter", z).value } : {}) })).filter(p => p.beschreibung || p.einzelpreis);
}
function anRwDaten(z) {
  const rw = JSON.parse(z.dataset.rw);
  rw.zeilen = rw.zeilen.map((x, i) => { const f = z.querySelector(`.an-p-rw-z[data-i="${i}"]`); if (!f) return x;
    const ist = $(".an-p-rw-ist", f).value.replace(/[.\s]/g, ""), grund = $(".an-p-rw-grund", f).value.trim();
    const { abgerechnet, ...rest } = x; return { ...rest, ist: ist === "" ? null : Number(ist), grund }; });
  return rw;
}
function anFitSetzen() {   // „Community-Fit“: TKP aller Reichweiten-Positionen innerhalb ihrer Spanne setzen
  const fit = Number(($("#an-fit") || {}).value || 0);
  document.querySelectorAll("#an-pos .v2-an-pos").forEach(z => { const i = $(".an-p-tkpwert", z); if (!i || !z.dataset.tmin) return; const lo = Number(z.dataset.tmin), hi = Number(z.dataset.tmax || z.dataset.tmin); i.value = String(Math.round((lo + fit * (hi - lo)) / 100)); });
  anSumme();
}
const anZuschlaege = () => [...document.querySelectorAll(".an-zu:checked")].map(e => ({ id: e.value, name: e.dataset.name, prozent: Number(e.dataset.prozent) }));
// Etappe 12: Barter -- Gegenleistung ganz oder teilweise in Ware (Angebot, Auftrag, Rechnung)
function anWareFelder(w) {
  const an = !!(w && w.wert_cent);
  return `<label class="v2-modlbl"><input type="checkbox" id="an-ware-an" ${an ? "checked" : ""}> 🎁 Gegenleistung (ganz oder teilweise) in Ware – Barter</label>
    <div id="an-ware-box" ${an ? "" : "hidden"}><label class="v2-feld"><small>Welche Ware? *</small><input id="an-ware-text" value="${esc((w && w.text) || "")}" placeholder="z. B. 2x Kamera-Rig XY"></label>
    <label class="v2-feld"><small>Warenwert in € (Preis laut Marke)</small><input id="an-ware-wert" inputmode="decimal" value="${an ? esc(cent2feld(w.wert_cent)) : ""}"></label>
    <button class="v2-btn sm" data-act="an-ware-alles">Ganzer Betrag in Ware</button></div>`;
}
// Etappe 18: Zahlungsbedingungen je Angebot -- Zahlungsziel, optional Vorkasse (Prozent oder Euro) mit Frist
function anZahlungFelder(z) {
  z = z || {}; const v = z.vorkasse || {};
  const wert = v.art === "prozent" ? pz(v.prozent) : v.art === "euro" ? cent2feld(v.cent) : "";
  return `<h4 style="margin:10px 0 2px">💶 Zahlungsbedingungen</h4>
    <div class="v2-an-zeile"><label class="v2-feld"><small>Zahlungsziel (Tage)</small><input id="an-ziel" type="number" min="0" max="120" value="${esc(z.ziel_tage ?? "")}" placeholder="leer = aus Kundendaten, sonst 14" title="Zahlungsziel der Rechnung in Tagen – leer = aus den Kundendaten, sonst 14"></label>
      <label class="v2-feld"><small>Vorkasse</small><select id="an-vk-art"><option value="">keine</option><option value="prozent" ${v.art === "prozent" ? "selected" : ""}>in % des Auftrags</option><option value="euro" ${v.art === "euro" ? "selected" : ""}>fester Betrag in €</option></select></label></div>
    <div id="an-vk-box" ${v.art ? "" : "hidden"}><div class="v2-an-zeile"><label class="v2-feld"><small id="an-vk-lbl">${v.art === "euro" ? "Betrag in €" : "Prozent"}</small><input id="an-vk-wert" inputmode="decimal" value="${esc(wert)}" placeholder="${v.art === "euro" ? "z. B. 500" : "z. B. 50"}"></label>
      <label class="v2-feld"><small>fällig … Tage nach Auftragsbestätigung</small><input id="an-vk-tage" type="number" min="0" max="90" value="${esc(v.frist_datum ? "" : (v.frist_tage ?? 7))}"></label>
      <label class="v2-feld"><small>oder festes Datum</small><input id="an-vk-datum" type="date" value="${esc(v.frist_datum || "")}"></label></div>
      <small class="v2-sub">LUNA erinnert an die Vorkasse-Rechnung und legt einen Payment-Check in ihren Kalender.</small></div>
    <label class="v2-feld"><small>Zusatz zu den Zahlungsbedingungen (optional)</small><input id="an-zb-text" value="${esc(z.text || "")}" placeholder="z. B. Bitte Rechnungsnummer als Verwendungszweck angeben."></label>`;
}
// TKP_ABRECHNUNG T1: Abrechnungsart je Angebot -- Festpreis / nach Reichweite / Festpreis mit Ausgleich
function anAbrechnungFelder(ab) {
  ab = ab || {}; const art = ab.art || "fest";
  const deckel = ab.deckel_prozent ?? "", tage = ab.messtage || 10;
  return `<h4 style="margin:10px 0 2px">📊 Abrechnung der Reichweite</h4>
    <div class="v2-an-zeile"><label class="v2-feld"><small>Abrechnung (TKP-Positionen)</small><select id="an-abr-art">${[["fest", "Festpreis"], ["reichweite", "Nach Reichweite (erzielte Kontakte × TKP)"], ["ausgleich", "Festpreis mit Ausgleich (Mehr-/Minderleistung)"]].map(([v, l]) => `<option value="${v}" ${art === v ? "selected" : ""}>${l}</option>`).join("")}</select></label></div>
    <div id="an-abr-box" ${art === "fest" ? "hidden" : ""}><div class="v2-an-zeile">
      <label class="v2-feld"><small>Messzeitraum</small><select id="an-abr-tage">${[7, 10, 14, 30].map(t => `<option value="${t}" ${tage === t ? "selected" : ""}>${t} Tage nach Veröffentlichung</option>`).join("")}</select></label>
      <label class="v2-feld an-abr-aus" ${art === "ausgleich" ? "" : "hidden"}><small>Toleranz ± %</small><input id="an-abr-tol" type="number" min="0" max="50" value="${esc(String(ab.toleranz_prozent ?? 10))}" title="Abweichung bis zu dieser Grenze wird nicht ausgeglichen"></label>
      <label class="v2-feld an-abr-aus" ${art === "ausgleich" ? "" : "hidden"}><small>Ausgleichs-TKP €</small><input id="an-abr-tkp" inputmode="decimal" value="${ab.ausgleich_tkp_cent ? esc(cent2feld(ab.ausgleich_tkp_cent)) : ""}" placeholder="leer = vereinbarter TKP"></label>
      <label class="v2-feld"><small>Obergrenze + % Kontakte (optional)</small><input id="an-abr-deckel" type="number" min="0" max="500" value="${esc(String(deckel))}" placeholder="leer = keine – viral zahlt mit"></label></div>
      <small class="v2-sub">Kontakt = Aufrufe (Reel/Story) bzw. Impressionen (Bild-Post), Stand am Ende des Messzeitraums – LUNA erinnert an dem Tag an die Zahlen. Die Rechnung übernimmt die gemessenen Kontakte; die Produktion bleibt fest. Obergrenze nur, wenn der Kunde ein festes Budget braucht.</small></div>`;
}
function anAbrechnung() {
  const art = ($("#an-abr-art") || {}).value || "fest"; if (art === "fest") return {};
  const d = ($("#an-abr-deckel") || {}).value.trim();
  return { art, deckel_prozent: d, messtage: Number(($("#an-abr-tage") || {}).value || 10), ...(art === "ausgleich" ? { toleranz_prozent: ($("#an-abr-tol") || {}).value || 10, ausgleich_tkp: ($("#an-abr-tkp") || {}).value.trim() } : {}) };
}
function anHoechst(zuschlaege, rabatt) {   // wie core/tkp_abrechnung.hoechstbetrag -- Cent oder null
  const ab = anAbrechnung(); if (!ab.art || ab.deckel_prozent === "") return null;
  const d = Number(ab.deckel_prozent); let formate = 0, plan = 0, tkp = false;
  document.querySelectorAll("#an-pos .v2-an-pos:not(.v2-an-neu)").forEach(z => {
    const m = zahl($(".an-p-menge", z).value), i = $(".an-p-tkpwert", z);
    if (z.dataset.kontakte && i && !z.dataset.prov) { tkp = true; const k = Number(z.dataset.kontakte), t = Math.round(zahl(i.value) * 100), pr = Number(z.dataset.prod || 0);
      plan += Math.round(k * m * t / 1000);
      formate += Math.round(m * (ab.art === "reichweite" ? Math.round(Math.ceil(k * (100 + d) / 100) * t / 1000) + pr : zahl($(".an-p-preis", z).value) * 100)); }
    else if (!z.dataset.prov && !z.dataset.rw) formate += Math.round(m * zahl($(".an-p-preis", z).value) * 100); });
  if (!tkp) return null;
  if (ab.art === "ausgleich") formate += Math.round(plan * d / 100);
  const zw = formate + zuschlaege.reduce((s, z) => s + Math.round(formate * z.prozent / 100), 0);
  return zw - Math.round(zw * rabatt / 100);
}
function anZahlung() {
  const art = ($("#an-vk-art") || {}).value || "", datum = ($("#an-vk-datum") || {}).value || "";
  const vk = art ? { art, wert: ($("#an-vk-wert") || {}).value.trim(), ...(datum ? { frist_datum: datum } : { frist_tage: ($("#an-vk-tage") || {}).value }) } : null;
  return { ziel_tage: ($("#an-ziel") || {}).value, vorkasse: vk, text: ($("#an-zb-text") || {}).value.trim() };
}
function anVorkasseZeile(geldCent) {   // Vorschau „Vorkasse … · Rest …“ im Summenkasten
  const art = ($("#an-vk-art") || {}).value; const box = $("#an-vk-box"); if (box) box.hidden = !art;
  const lbl = $("#an-vk-lbl"); if (lbl) lbl.textContent = art === "euro" ? "Betrag in €" : "Prozent";
  if (!art || !(geldCent > 0)) return "";
  const w = zahl(($("#an-vk-wert") || {}).value);
  if (!isFinite(w) || w <= 0) return `<div class="v2-kv"><span>Vorkasse</span><b>Wert eingeben</b></div>`;
  const vk = Math.min(geldCent, art === "prozent" ? Math.round(geldCent * w / 100) : Math.round(w * 100));
  return `<div class="v2-kv"><span>Vorkasse${art === "prozent" ? " (" + esc(pz(w)) + " %)" : ""}</span><b>${cent2eur(vk)}</b></div><div class="v2-kv"><span>Rest mit der Rechnung</span><b>${cent2eur(geldCent - vk)}</b></div>`;
}
function zbKurz(z) {
  if (!z) return "—"; const v = z.vorkasse;
  return (v ? (v.art === "prozent" ? pz(v.prozent) + " %" : cent2eur(v.cent)) + " Vorkasse · " : "") + `Zahlungsziel ${z.ziel_tage ?? 14} Tage` + (z.text ? " · " + z.text : "");
}
const anWare = () => ($("#an-ware-an") || {}).checked ? { text: ($("#an-ware-text") || {}).value.trim(), wert: ($("#an-ware-wert") || {}).value.trim() } : {};
function anSumme(ev) {
  if (ev && ev.target && ev.target.id === "an-fit") return anFitSetzen();
  const box = $("#an-summe-box"); if (!box) return;
  document.querySelectorAll("#an-pos .v2-an-pos").forEach(z => { const i = $(".an-p-tkpwert", z); if (!i || !z.dataset.kontakte) return;
    if (ev && ev.target === $(".an-p-preis", z)) return;      // Rechnung: Preis wird gerade von Hand geaendert
    $(".an-p-preis", z).value = cent2feld(tkpPreis(Number(z.dataset.kontakte), Math.round(zahl(i.value) * 100), Number(z.dataset.prod || 0))); });
  const spaeterZ = (z) => { const f = $(".an-p-spaeter", z); return f && /^\d{4}-\d{2}-\d{2}$/.test(f.value) ? f.value : ""; };   // TEILRECHNUNG
  document.querySelectorAll("#an-pos .v2-an-pos:not(.v2-an-neu)").forEach(z => { if (spaeterZ(z)) { $(".an-p-gesamt", z).textContent = "folgt " + datumDe(spaeterZ(z)); return; } const pv = z.dataset.prov ? anProvBetrag(z) : undefined; const c = pv !== undefined ? pv : Math.round(zahl($(".an-p-menge", z).value) * zahl($(".an-p-preis", z).value) * 100); $(".an-p-gesamt", z).textContent = pv === null ? "nach Abrechnung" : isFinite(c) ? cent2eur(c) : "–"; });
  const leer = $("#an-pos-leer"); if (leer) leer.hidden = !!document.querySelector("#an-pos .v2-an-pos");
  const formate = anPositionen().filter(p => !p.provision && !p.spaeter_am).reduce((acc, p) => acc + Math.round(zahl(p.menge) * zahl(p.einzelpreis) * 100), 0);
  const provZ = [...document.querySelectorAll("#an-pos .v2-an-pos[data-prov='1']")].filter(z => !spaeterZ(z)).map(anProvBetrag);
  const prov = provZ.reduce((s, c) => s + (c || 0), 0), provOffen = provZ.some(c => c === null);
  if (!isFinite(formate)) { box.innerHTML = `<div class="v2-kv"><span>Summe</span><b>Eingabe prüfen</b></div>`; return; }
  const zu = anZuschlaege().map(z => [z.name, z.prozent, Math.round(formate * z.prozent / 100)]);
  const zwischen = formate + zu.reduce((s, z) => s + z[2], 0);
  const r = Number(($("#an-rabatt") || {}).value || 0), rb = Math.round(zwischen * r / 100);
  const abArt = (anAbrechnung() || {}).art || "", hoechst = abArt ? anHoechst(anZuschlaege(), r) : null;
  const abBox = $("#an-abr-box"); if (abBox) { abBox.hidden = !abArt; document.querySelectorAll(".an-abr-aus").forEach(l => { l.hidden = abArt !== "ausgleich"; }); }
  box.innerHTML = `<div class="v2-kv"><span>Summe Formate</span><b>${cent2eur(formate)}</b></div>` + zu.map(z => `<div class="v2-kv"><span>${esc(z[0])} (+${esc(pz(z[1]))} %)</span><b>${cent2eur(z[2])}</b></div>`).join("")
    + (r ? `<div class="v2-kv"><span>Paketrabatt (${esc(pz(r))} %)</span><b>−${cent2eur(rb)}</b></div>` : "")
    + (provZ.length ? `<div class="v2-kv"><span>Provision</span><b>${provOffen && !prov ? "nach Abrechnung" : cent2eur(prov)}</b></div>` : "")
    + `<div class="v2-kv"><span><b>${abArt === "reichweite" && hoechst != null ? "Gesamt (voraussichtlich)" : "Gesamtbetrag"}</b></span><b>${cent2eur(zwischen - rb + prov)}${provOffen ? " + Provision" : ""}</b></div>`
    + (hoechst != null ? `<div class="v2-kv"><span>höchstens (${abArt === "reichweite" ? "Kontakte gedeckelt" : "mit Ausgleich"})</span><b>${cent2eur(hoechst)}</b></div>` : "");
  const wb = $("#an-ware-box"); if (wb) wb.hidden = !($("#an-ware-an") || {}).checked;
  const wc = ($("#an-ware-an") || {}).checked ? feld2cent(($("#an-ware-wert") || {}).value) : 0;
  if (wc) box.innerHTML += `<div class="v2-kv"><span>davon in Ware 🎁</span><b>${cent2eur(wc)}</b></div><div class="v2-kv"><span>in Geld zu zahlen</span><b style="${wc > zwischen - rb ? "color:var(--v2-red)" : ""}">${cent2eur(zwischen - rb - wc)}</b></div>`;
  if ($("#an-vk-art")) box.innerHTML += anVorkasseZeile(zwischen - rb - wc);
  box.innerHTML += anInternKalk(zwischen - rb);
}
function anInternKalk(netto) {   // Etappe 21: nur intern (nie im PDF) -- Kosten laut Katalog x Menge
  if (!KATALOG) return "";
  const items = Object.fromEntries(KATALOG.gruppen.flatMap(g => g.items).map(i => [i.id, i]));
  let kosten = 0, ohne = 0;
  anPositionen().filter(p => !p.provision).forEach(p => { const it = items[p.katalog_id]; const k = it ? Object.values(it.kosten || {}).reduce((s, c) => s + c, 0) : 0; if (k) kosten += Math.round(k * zahl(p.menge)); else ohne++; });
  if (!kosten) return "";
  const db = netto - kosten, marge = netto ? Math.round(db * 1000 / netto) / 10 : 0, unter = marge < (KATALOG.mindestmarge_prozent ?? 30);
  return `<div class="v2-an-intern"><small>🔒 Intern (nicht im PDF)</small><div class="v2-kv"><span>Kosten laut Katalog${ohne ? ` (${ohne} Pos. ohne Kosten)` : ""}</span><b>${cent2eur(kosten)}</b></div><div class="v2-kv"><span>Deckungsbeitrag</span><b>${cent2eur(db)}</b></div><div class="v2-kv"><span>Marge</span><b style="${unter ? "color:var(--v2-red)" : ""}">${esc(pz(marge))} %${unter ? " ⚠️ unter Mindestmarge" : ""}</b></div></div>`;
}
// Etappe 31: im Auftragsmodus Gueltigkeit/Nachfassen weg, Leistungszeitraum + Notiz dazu, Speichern legt den Auftrag an
function abEditorUmbauen() {
  ["#an-gueltig", "#an-nachfassen", "#an-datum"].forEach(sel => { const f = $(sel); const l = f && f.closest("label"); if (l) l.hidden = true; });
  const knopf = document.querySelector('[data-act="an-speichern"]'); if (!knopf) return;
  knopf.dataset.act = "ab-manuell-speichern"; knopf.textContent = "Auftrag anlegen (Nummer wird vergeben)";
  knopf.closest(".v2-card-actions").insertAdjacentHTML("beforebegin", `<h3>Auftrag</h3><div class="v2-form">
    <div class="v2-an-zeile"><label class="v2-feld"><small>Leistung von</small><input id="abm-von" type="date"></label><label class="v2-feld"><small>Leistung bis</small><input id="abm-bis" type="date"></label></div>
    <label class="v2-feld"><small>Notiz (intern)</small><textarea id="abm-notiz" rows="2" class="v2-inp"></textarea></label></div>`);
}
function anDaten() {
  return { firma: $("#an-firma").value, ansprechpartner: $("#an-ap").value, titel: $("#an-titel").value.trim(), datum: $("#an-datum").value, gueltig_bis: $("#an-gueltig").value,
    nachfassen_tage: $("#an-nachfassen").value, einleitung: $("#an-einleitung").value.trim(), schluss: $("#an-schluss").value.trim(), positionen: anPositionen(),
    zuschlaege: anZuschlaege(), rabatt_prozent: ($("#an-rabatt") || {}).value || 0, layout: $("#an-layout").value,
    zeige_kalkulation: $("#an-zeige-kalk").checked, zeige_kennzahlen: $("#an-zeige-kz").checked, ware: anWare(), zahlung: anZahlung(), praesentation: ($("#an-praes") || {}).value || "",
    tkp_zeigen: ($("#an-tkp-zeigen") || {}).checked !== false, omr_zeigen: !!($("#an-omr-zeigen") || {}).checked,
    ...($("#an-abr-art") ? { abrechnung: anAbrechnung() } : {}) };
}
async function abManuellSpeichern() {
  if (!$("#an-firma").value) { $("#an-firma-suche").focus(); return kundenMsg("an-msg", "Bitte eine Firma aus den Vorschlägen auswählen.", false); }
  const r = await jpost("/api/crm/auftraege", { auftrag: anDaten(), leistung_von: $("#abm-von").value, leistung_bis: $("#abm-bis").value, notiz: $("#abm-notiz").value.trim() });
  if (!r || !r.ok) return kundenMsg("an-msg", (r && r.hinweis) || "Keine Verbindung zum Server.", false);
  if (AKTIV === "angebote" || AKTIV === "auftraege") renderAngebote();
  return abDetail(r.nummer, `${r.nummer} angelegt — ohne Angebot. Auftragsbestätigung, Rechnung und Zeiterfassung wie gewohnt.`);
}
async function anSpeichern(nummer) {
  if (!$("#an-firma").value) { $("#an-firma-suche").focus(); return kundenMsg("an-msg", "Bitte eine Firma aus den Vorschlägen auswählen.", false); }
  const angebot = anDaten();
  const r = nummer ? await jpost("/api/crm/angebote/" + encodeURIComponent(nummer), { angebot }) : await jpost("/api/crm/angebote", { angebot });
  if (!r || !r.ok) return kundenMsg("an-msg", (r && r.hinweis) || "Keine Verbindung zum Server.", false);
  const nr = nummer || r.nummer; if ((AKTIV === "angebote" || AKTIV === "auftraege")) renderAngebote();
  return anDetail(nr, nummer ? (r.geaendert && r.geaendert.length ? "Gespeichert." : "Keine Änderung.") : `${nr} angelegt.`);
}

/* ---------- Detail ---------- */
async function anDetail(nr, meldung, fehler) {
  openModal(nr, `<div class="v2-empty">Lade…</div>`, true);
  const [d] = await Promise.all([jget("/api/crm/angebote/" + encodeURIComponent(nr)), belegFormDaten()]);
  const a = d && d.angebot; if (!a) return openModal(nr, emptyRow("Angebot nicht gefunden."), true);
  AN_KONTEXT = "angebot";
  if (!AN_FIRMEN.some(f => f.nummer === a.firma)) AN_FIRMEN.push({ nummer: a.firma, name: (d.firma || {}).name || a.firma });
  const ap = d.ansprechpartner, sm = a.summen || { formate_cent: a.summe_cent, zuschlaege: [], rabatt: null, gesamt_cent: a.summe_cent };
  const pos = a.positionen.map((p, i) => `<tr><td>${i + 1}</td><td><b>${esc(p.beschreibung)}</b>${p.detail ? `<br><small>${esc(p.detail)}</small>` : ""}${p.provision ? `<br><small>💶 ${esc(provText(p.provision))}</small>` : ""}</td><td style="text-align:right">${esc(String(p.menge).replace(".", ","))} ${esc(p.einheit || "")}</td><td style="text-align:right">${posBetrag(p)}</td></tr>`).join("");
  const fuss = (sm.zuschlaege.length || sm.rabatt ? `<tr><td></td><td>Summe Formate</td><td></td><td style="text-align:right">${cent2eur(sm.formate_cent)}</td></tr>` : "")
    + sm.zuschlaege.map(([n, p, c]) => `<tr><td></td><td>${esc(n)} (+${esc(pz(p))} %)</td><td></td><td style="text-align:right">${cent2eur(c)}</td></tr>`).join("")
    + (sm.rabatt ? `<tr><td></td><td>Paketrabatt (${esc(pz(sm.rabatt[0]))} %)</td><td></td><td style="text-align:right">−${cent2eur(sm.rabatt[1])}</td></tr>` : "")
    + `<tr><td></td><td><b>Gesamtbetrag</b></td><td></td><td style="text-align:right"><b>${cent2eur(sm.gesamt_cent)}</b></td></tr>`;
  const termine = (a.versendet_termine || []).map(t => `<div class="v2-list-row"><span>📅</span><div class="grow"><b>${esc(t.titel)}</b><small>${esc(new Date(t.datum).toLocaleDateString("de-DE"))}, 09:00</small></div></div>`).join("");
  const pdfs = (a.pdfs || []).map(p => `<div class="v2-list-row"><span>📎</span><div class="grow"><b>${esc(p.pfad.split("/").pop())}</b><small>${esc(zeit(p.ts))}${p.an ? " · Mail-Entwurf an " + esc(p.an) : ""}${p.inhalt === a.inhalt ? "" : " · älterer Stand"}</small></div></div>`).join("");
  let aktionen = `<a class="v2-btn" href="/api/crm/angebote/${encodeURIComponent(nr)}/pdf" target="_blank" rel="noopener">📄 PDF ansehen</a><button class="v2-btn" data-act="bv-oeffnen" data-id="${esc(nr)}">🔗 Belegverfolgung</button>`;
  if (a.status === "entwurf") aktionen += `<button class="v2-btn pri" data-act="an-senden" data-id="${esc(nr)}">✉️ Senden …</button>
    <button class="v2-btn" data-act="an-versendet" data-id="${esc(nr)}" title="Nur wenn du das Angebot auf anderem Weg verschickt hast">✔ Anderweitig versendet</button>`;
  else aktionen += `<button class="v2-btn" data-act="an-senden" data-id="${esc(nr)}" data-val="erneut" title="Gleiches PDF erneut schicken, z. B. mit der Vorlage zum Nachfassen">✉️ Erneut senden / nachfassen …</button>`;
  if (a.auftrag) aktionen += `<button class="v2-btn ok" data-act="ab-detail" data-id="${esc(a.auftrag)}">📋 Auftrag ${esc(a.auftrag)}</button>`;
  else if (a.status === "angenommen") aktionen += `<button class="v2-btn pri" data-act="ab-neu" data-id="${esc(nr)}">📋 Auftrag anlegen</button>`;
  else if (a.status === "versendet") aktionen += `<button class="v2-btn pri" data-act="ab-neu" data-id="${esc(nr)}" data-val="annehmen">📋 Angenommen + Auftrag anlegen</button>`;
  if (a.status === "versendet") aktionen += `<button class="v2-btn" data-act="an-entsperren" data-id="${esc(nr)}" title="Versendetes Angebot ändern – mit Begründung, danach neue Fassung senden">✎ Bearbeiten …</button>`;
  if (a.status === "versendet") aktionen += `<button class="v2-btn ok" data-act="an-status" data-id="${esc(nr)}" data-val="angenommen">Angenommen</button><button class="v2-btn" data-act="an-status" data-id="${esc(nr)}" data-val="abgelehnt">Abgelehnt</button>`
    + ((a.versendet_termine || []).length < 2 ? `<button class="v2-btn" data-act="an-erinnerungen" data-id="${esc(nr)}" title="Fehlende Kalender-Erinnerungen anlegen">📅 Erinnerungen nachholen</button>` : "");
  if ((a.pdfs || []).length) aktionen += `<a class="v2-btn" href="/api/crm/angebote/${encodeURIComponent(nr)}/pdf?archiv=1" target="_blank" rel="noopener">📎 Abgelegtes PDF</a>`;
  const verlaufLbl = { angebot_entsperrt: "✎ Zum Bearbeiten geöffnet", auftrag_angelegt: "Auftrag angelegt", angebot_angelegt: "Angelegt", angebot_geaendert: "Geändert", angebot_pdf_abgelegt: "PDF abgelegt", angebot_status: "Status", angebot_erinnerungen: "Erinnerungen nachgeholt", angebot_antwort: "Antwort vom Kunden", angebot_erneut_gesendet: "Erneut gesendet" };
  const anzAntworten = (a.antworten || []).length;
  const verlauf = (a.verlauf || []).slice().reverse().map(v => {
    const kopf = `<b>${esc(verlaufLbl[v.typ] || v.typ)}${v.status ? ": " + esc((AN_STATUS[v.status] || [v.status])[0]) : ""}${v.auftrag ? " " + esc(v.auftrag) : ""}</b><small>${esc(zeit(v.ts))} · ${esc(v.von || "")}${v.felder ? " · " + esc(v.felder.join(", ")) : ""}${v.an ? " · an " + esc(v.an) : ""}${v.grund ? " · " + esc(v.grund) : ""}</small>`;
    if (!v.mail_id) return `<div class="v2-list-row"><div class="grow">${kopf}</div></div>`;
    const titel = v.richtung === "ein" ? `💬 Antwort von ${esc(v.mail_von || "")}` : `✉️ Gesendet an ${esc(v.mail_an || "")}${v.betreff ? " · „" + esc(v.betreff) + "“" : ""}`;
    return `<details class="v2-mail" data-nr="${esc(nr)}" data-mid="${esc(v.mail_id)}"><summary><div class="grow"><b>${titel}</b><small>${esc(zeit(v.ts))}${v.vorschau ? " · " + esc(v.vorschau.slice(0, 90)) : ""}${v.status ? " · Status: " + esc((AN_STATUS[v.status] || [v.status])[0]) : ""}</small></div></summary><div class="v2-mail-inhalt">Lade Mail…</div></details>`;
  }).join("");
  const altTab = `<h3>Positionen</h3><table class="v2-table"><thead><tr><th>#</th><th>Leistung</th><th style="text-align:right">Menge</th><th style="text-align:right">Gesamt</th></tr></thead><tbody>${pos}</tbody><tfoot>${fuss}</tfoot></table>`;
  const status = `<div class="v2-kv"><span>Status</span>${anBadge(a.anzeige_status)}</div>
    <div class="v2-kv"><span>Mail an</span><b>${esc(d.mail_an || "— keine Adresse —")}</b></div>
    <div class="v2-kv"><span>Layout</span><b>${a.layout === "standard" ? "Schlicht (DIN)" : "Hanserautisch"}</b></div>
    ${a.ware_cent ? `<div class="v2-kv"><span>Gegenleistung 🎁</span><b>${cent2eur(a.ware_cent)} in Ware${a.geld_cent ? " + " + cent2eur(a.geld_cent) + " Geld" : " – Barter"}</b></div>` : ""}
    ${anzAntworten ? `<div class="v2-kv"><span>Antworten vom Kunden</span><b>💬 ${anzAntworten} (im Verlauf)</b></div>` : ""}
    ${d.firmendaten ? "" : `<div class="v2-msg err">Firmendaten fehlen auf der NAS — PDF nicht möglich.</div>`}`;
  const seite = blBox("Status", status) + `<section class="v2-bl-box" id="bv-mini"></section>` + blBox("Erinnerungen", termine)
    + blBox("Abgelegte PDFs", pdfs) + blBox(`Verlauf <small class="v2-sub">Mails zum Aufklappen</small>`, verlauf);
  openModal(`${nr} · ${d.firma.name || a.firma}`, `${meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}" style="white-space:pre-wrap">${esc(meldung)}</div>` : ""}
    ${belegAnsicht({ aktionen, haupt: `<div id="an-senden-box"></div>${belegZweiAnsichten(anFormHtml(a, { nummer: nr, tkpErgaenzen: a.status === "entwurf" }), d.blatt ? belegBlatt(d.blatt) : altTab)}`, seite, unten: `<section class="v2-kz" data-tabteil="konzept"><h3 class="v2-kz-titel">🎬 Konzept</h3><div id="kz-box"><div class="v2-empty">Lade…</div></div></section>`,
      reiter: [["beleg", "📄 Beleg"], ["konzept", "🎬 Konzept"]] })}`, true);
  const stand = a.status === "versendet" ? `Versendet${a.versendet_am ? " am " + datumDe(a.versendet_am) : ""}`
    : `${(AN_STATUS[a.status] || [a.status])[0]}${a.versendet_am ? " (versendet am " + datumDe(a.versendet_am) + ")" : ""}`;
  await belegFormularFertig(a.status === "entwurf" ? "" : a.status === "versendet"
      ? `${stand} – ändern nur über „✎ Bearbeiten …“ mit Begründung (neue Fassung). Nachfassen über „Erneut senden“.`
      : `${stand} – nur lesen${a.auftrag ? "; Änderungen im Auftrag " + a.auftrag : ""}.`,
    a.ansprechpartner, a.status === "entwurf" ? null : fuss);
  if (a.status === "entwurf" && a.entsperrt) { const ed = document.querySelector("#v2-modal .v2-an-editor");   // B2
    if (ed) ed.insertAdjacentHTML("afterbegin", `<div class="v2-msg v2-gesperrt-hinweis">✎ Version ${esc(String(a.fassung))} in Bearbeitung – Grund: ${esc(a.entsperrt.grund)}. Nach dem Speichern erneut senden.</div>`); }
  bvMini(nr); KZ.tab = "briefing"; konzeptLaden(nr);
}

/* ---------- Auftraege (Beauftragung, KUNDEN_FINANZEN Etappe 4) ---------- */
const AB_STATUS = { beauftragt: ["Beauftragt", "wartet"], erledigt: ["Geliefert", "ok"], storniert: ["Storniert", "err"], abgeschlossen: ["✓ Abgeschlossen", "ok"] };   // Etappe 30: erledigt = „Geliefert“
const abBadge = (st) => { const [l, c] = AB_STATUS[st] || [st, "neutral"]; return `<span class="v2-badge ${c}">${esc(l)}</span>`; };
const datumDe = (d) => d ? new Date(d).toLocaleDateString("de-DE") : "";
async function renderAuftraege() {
  const d = await jget("/api/crm/auftraege") || {};
  const l = d.auftraege || [];
  const offen = l.filter(a => a.status === "beauftragt");
  const rows = l.map(a => `<tr class="klick" data-act="ab-detail" data-id="${esc(a.nummer)}"><td><b>${esc(a.nummer)}</b></td><td>${esc(a.firma_name || a.firma)}</td><td>${esc(a.titel || "")}</td><td>${a.angebot ? esc(a.angebot) : `<span class="v2-sub">direkt</span>`}</td><td>${esc([datumDe(a.leistung_von), datumDe(a.leistung_bis)].filter(Boolean).join(" – "))}</td><td style="text-align:right">${cent2eur(a.summe_cent)}</td><td>${abBadge(a.abgeschlossen ? "abgeschlossen" : a.status)}</td></tr>`).join("");
  const body = `${kpiTile("Offene Aufträge", String(offen.length), null, cent2eur(offen.reduce((x, a) => x + (a.summe_cent || 0), 0)))}${kpiTile("Geliefert", String(l.filter(a => a.status === "erledigt").length), null, "bereit für die Rechnung")}
    ${tile("Aufträge", rows ? `<table class="v2-table"><thead><tr><th>Nr.</th><th>Firma</th><th>Titel</th><th>Angebot</th><th>Leistung</th><th style="text-align:right">Summe</th><th>Status</th></tr></thead><tbody>${rows}</tbody></table>` : emptyRow("Noch kein Auftrag — entsteht aus einem angenommenen Angebot („📋 Auftrag anlegen“)."), "w12")}`;
  $("#v2-app").innerHTML = anKopf(true) + `<div class="v2-grid">${body}</div>`;
}
function abNeu(angebotNr, annehmen) {
  openModal(`Auftrag aus ${angebotNr}`, `<div class="v2-form" style="max-width:640px">
    ${annehmen ? `<div class="v2-msg">Das Angebot wird dabei als <b>angenommen</b> markiert.</div>` : ""}
    <div class="v2-an-zeile"><label class="v2-feld"><small>Leistung von</small><input id="ab-von" type="date"></label>
      <label class="v2-feld"><small>Leistung bis</small><input id="ab-bis" type="date"></label></div>
    <label class="v2-feld"><small>Notiz (erscheint auf der Auftragsbestätigung)</small><textarea id="ab-notiz" rows="3" class="v2-inp"></textarea></label>
    <button class="v2-btn pri" data-act="ab-anlegen" data-id="${esc(angebotNr)}" data-val="${annehmen ? "annehmen" : ""}">📋 Auftrag anlegen (Nummer wird vergeben)</button><div id="ab-msg" class="v2-msg"></div></div>`, true);
}
async function abAnlegen(angebotNr, annehmen) {
  const r = await jpost(`/api/crm/angebote/${encodeURIComponent(angebotNr)}/auftrag`, { annehmen: !!annehmen, leistung_von: $("#ab-von").value, leistung_bis: $("#ab-bis").value, notiz: $("#ab-notiz").value.trim() });
  if (!r || !r.ok) return kundenMsg("ab-msg", (r && r.hinweis) || "Fehler.", false);
  if ((AKTIV === "angebote" || AKTIV === "auftraege")) renderAngebote();
  return abDetail(r.nummer, [`${r.nummer} angelegt.`, ...(r.hinweise || [])].join("\n"));
}
async function abDetail(nr, meldung, fehler) {
  openModal(nr, `<div class="v2-empty">Lade…</div>`, true);
  const [d] = await Promise.all([jget("/api/crm/auftraege/" + encodeURIComponent(nr)), belegFormDaten()]);
  const a = d && d.auftrag; if (!a) return openModal(nr, emptyRow("Auftrag nicht gefunden."), true);
  AN_KONTEXT = "angebot";
  if (!AN_FIRMEN.some(f => f.nummer === a.firma)) AN_FIRMEN.push({ nummer: a.firma, name: (d.firma || {}).name || a.firma });
  const ap = d.ansprechpartner, sm = a.summen;
  const pos = a.positionen.map((p, i) => `<tr><td>${i + 1}</td><td><b>${esc(p.beschreibung)}</b>${p.detail ? `<br><small>${esc(p.detail)}</small>` : ""}${p.provision ? `<br><small>💶 ${esc(provText(p.provision))}</small>` : ""}</td><td style="text-align:right">${esc(String(p.menge).replace(".", ","))} ${esc(p.einheit || "")}</td><td style="text-align:right">${posBetrag(p)}</td></tr>`).join("");
  const fuss = (sm.zuschlaege.length || sm.rabatt ? `<tr><td></td><td>Summe Formate</td><td></td><td style="text-align:right">${cent2eur(sm.formate_cent)}</td></tr>` : "")
    + sm.zuschlaege.map(([n, p, c]) => `<tr><td></td><td>${esc(n)} (+${esc(pz(p))} %)</td><td></td><td style="text-align:right">${cent2eur(c)}</td></tr>`).join("")
    + (sm.rabatt ? `<tr><td></td><td>Paketrabatt (${esc(pz(sm.rabatt[0]))} %)</td><td></td><td style="text-align:right">−${cent2eur(sm.rabatt[1])}</td></tr>` : "")
    + `<tr><td></td><td><b>Gesamtbetrag</b></td><td></td><td style="text-align:right"><b>${cent2eur(sm.gesamt_cent)}</b></td></tr>`;
  let aktionen = `<a class="v2-btn" href="/api/crm/auftraege/${encodeURIComponent(nr)}/pdf" target="_blank" rel="noopener">📄 Auftragsbestätigung (PDF)</a><button class="v2-btn" data-act="bv-oeffnen" data-id="${esc(nr)}">🔗 Belegverfolgung</button>
    ${a.angebot ? `<button class="v2-btn" data-act="an-detail" data-id="${esc(a.angebot)}">↩ Angebot ${esc(a.angebot)}</button>` : ""}`;
  const sp = a.sperre || {}, fassung = a.fassung || 1;                // BELEG_BEARBEITBAR B1/B2
  if (a.status !== "storniert") aktionen += `<button class="v2-btn pri" data-act="ab-senden" data-id="${esc(nr)}">✉️ ${fassung > 1 && a.entsperrt ? "Version " + fassung + " senden" : a.gesendet_am ? "Erneut senden" : "Senden"} …</button>`;
  if (sp.art === "versendet") aktionen += `<button class="v2-btn" data-act="ab-entsperren" data-id="${esc(nr)}" title="Versendeten Auftrag ändern – mit Begründung, danach neue Fassung senden">✎ Bearbeiten …</button>`;
  const reListe = d.rechnungen || [], vkDa = reListe.some(r => r.art === "anzahlung" && r.status !== "storniert");
  const schlussDa = reListe.some(r => (r.art || "rechnung") === "rechnung" && r.status !== "storniert");
  if (a.status !== "storniert" && darf("rechnungen") && a.vorkasse_cent && !vkDa && !schlussDa) aktionen += `<button class="v2-btn pri" data-act="ab-vorkasse" data-id="${esc(nr)}">💶 Vorkasse-Rechnung erstellen</button>`;
  if (a.status !== "storniert" && darf("rechnungen")) aktionen += `<button class="v2-btn ${a.vorkasse_cent && !vkDa ? "" : "pri"}" data-act="ab-rechnung" data-id="${esc(nr)}">🧾 ${vkDa ? "Schlussrechnung" : "Rechnung"} erstellen</button>`;
  if (a.status !== "storniert") aktionen += `<button class="v2-btn" data-act="ew-neu" data-id="${esc(nr)}" title="Einwilligung einer Person zu Video-/Bildaufnahmen – am iPad mit dem Apple Pencil unterschreiben">✍️ Einwilligung aufnehmen</button>`;
  if (a.status === "beauftragt") aktionen += `<button class="v2-btn ok" data-act="ab-geliefert-form" data-id="${esc(nr)}">📦 Als geliefert markieren …</button><button class="v2-btn" data-act="ab-status" data-id="${esc(nr)}" data-val="storniert">Stornieren</button>`;
  if (a.status === "erledigt") aktionen += `<button class="v2-btn" data-act="ab-wieder-offen" data-id="${esc(nr)}" title="Für eine Nachlieferung – danach ist wieder Zeit buchbar">↺ Wieder öffnen …</button>`;
  if ((a.pdfs || []).length) aktionen += `<a class="v2-btn" href="/api/crm/auftraege/${encodeURIComponent(nr)}/pdf?archiv=1" target="_blank" rel="noopener">📎 Abgelegtes PDF</a>`;
  const lbl = { auftrag_angelegt: "Angelegt", auftrag_geaendert: "Geändert", auftrag_pdf_abgelegt: "PDF abgelegt", auftrag_status: "Status", auftrag_entsperrt: "✎ Zum Bearbeiten geöffnet" };
  const verlauf = (a.verlauf || []).slice().reverse().map(v => `<div class="v2-list-row"><div class="grow"><b>${esc(lbl[v.typ] || v.typ)}${v.status ? ": " + esc(v.status === "gesendet" ? "Gesendet an " + (v.mail_an || "") : (AB_STATUS[v.status] || [v.status])[0]) : ""}</b><small>${esc(zeit(v.ts))} · ${esc(v.von || "")}${v.felder ? " · " + esc(v.felder.join(", ")) : ""}${v.grund ? " · " + esc(v.grund) : ""}</small></div></div>`).join("");
  const bearbeitbar = a.status === "beauftragt";
  const altTab = `<h3>Positionen</h3><table class="v2-table"><thead><tr><th>#</th><th>Leistung</th><th style="text-align:right">Menge</th><th style="text-align:right">Gesamt</th></tr></thead><tbody>${pos}</tbody><tfoot>${fuss}</tfoot></table>`;
  const status = `<div class="v2-kv"><span>Status</span>${abBadge(a.abgeschlossen ? "abgeschlossen" : a.status)}</div>
    ${fassung > 1 ? `<div class="v2-kv"><span>Fassung</span><b>Version ${fassung}${a.entsperrt ? " · in Bearbeitung" : ""}</b></div>` : ""}
    ${a.status === "erledigt" && a.geliefert_am ? `<div class="v2-kv"><span>Geliefert am</span><b>📦 ${esc(datumDe(a.geliefert_am))}</b></div>` : ""}
    ${a.ware_cent ? `<div class="v2-kv"><span>Gegenleistung 🎁</span><b>${cent2eur(a.ware_cent)} in Ware${a.geld_cent ? " + " + cent2eur(a.geld_cent) + " Geld" : " – Barter"}</b></div>` : ""}
    ${a.vorkasse_cent ? `<div class="v2-kv"><span>Vorkasse</span><b>${cent2eur(a.vorkasse_cent)} bis ${esc(datumDe(a.vorkasse_faellig))}</b></div>` : ""}
    ${reListe.length ? `<div class="v2-kv"><span>Rechnungen</span><b>${reListe.map(r => `<a href="#" data-act="re-detail" data-id="${esc(r.nummer)}">${esc(r.status === "entwurf" ? "Entwurf" : r.nummer)}</a> ${esc(RE_ART[r.art] || "")} · ${esc((RE_STATUS[r.status] || [r.status])[0])}`).join("<br>")}</b></div>` : ""}
    ${a.gesendet_mail ? `<div class="v2-kv"><span>Bestätigung gesendet</span><b>✉️ ${esc(a.gesendet_mail.an)} · ${esc(zeit(a.gesendet_am))}</b></div>` : ""}`;
  const leistung = `<div class="v2-form">
      <div class="v2-an-zeile"><label class="v2-feld"><small>von</small><input id="abe-von" type="date" value="${esc(a.leistung_von || "")}" ${bearbeitbar ? "" : "disabled"}></label>
        <label class="v2-feld"><small>bis</small><input id="abe-bis" type="date" value="${esc(a.leistung_bis || "")}" ${bearbeitbar ? "" : "disabled"}></label></div>
      <label class="v2-feld"><small>Notiz (steht als Anmerkung auf der Bestätigung)</small><textarea id="abe-notiz" rows="2" class="v2-inp" ${bearbeitbar ? "" : "disabled"}>${esc(a.notiz || "")}</textarea></label>
      ${bearbeitbar ? `<button class="v2-btn" data-act="ab-speichern" data-id="${esc(nr)}">Speichern</button><div id="abe-msg" class="v2-msg"></div>` : ""}</div>`;
  const seite = blBox("Status", status) + `<section class="v2-bl-box" id="bv-mini"></section>` + blBox("Leistung &amp; Anmerkung", leistung)
    + (a.status !== "storniert" ? blBox("Lieferungen", `<div id="ab-lief-box"><div class="v2-empty">Lade…</div></div>`) : "")
    + blBox("✍️ Einwilligungen", `<div id="ew-box"><div class="v2-empty">Lade…</div></div>`) + blBox("Verlauf", verlauf);
  const intern = `<div class="v2-beleg-intern"><div class="v2-intern-kopf">🔒 Intern – nie auf dem Beleg</div>
    <div class="v2-intern-raster"><div data-tabteil="postings"><div id="ew-warn"></div><div id="ab-post-box"></div><div id="ab-kond-box"></div></div>
    ${darf("rechnungen") ? `<div data-tabteil="zeiten"><div id="ab-zeit-box"></div></div>` : ""}
    ${a.status !== "storniert" ? `<div data-tabteil="bericht"><div id="ab-bericht-box"></div></div>` : ""}</div></div>`;
  openModal(`${nr} · ${d.firma.name || a.firma}`, `${meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}" style="white-space:pre-wrap">${esc(meldung)}</div>` : ""}
    ${belegAnsicht({ aktionen, haupt: `<div id="ab-senden-box"></div>${belegZweiAnsichten(anFormHtml(a, { nummer: nr, tkpErgaenzen: !sp.grund }), d.blatt ? belegBlatt(d.blatt) : altTab)}`, seite, unten: `<section class="v2-kz" data-tabteil="konzept"><h3 class="v2-kz-titel">🎬 Konzept</h3><div id="kz-box"><div class="v2-empty">Lade…</div></div></section>` + intern,
      reiter: [["beleg", "📄 Beleg"], ["konzept", "🎬 Konzept"], ["postings", "📣 Postings"], ...(darf("rechnungen") ? [["zeiten", "⏱ Zeiten"]] : []), ["bericht", "📝 Bericht"]] })}`, true);
  await belegFormularFertig(sp.grund || "", a.ansprechpartner, sp.grund ? fuss : null);
  abFormUmbauen(nr, a);
  ["#an-gueltig", "#an-nachfassen", "#an-praes", "#an-zeige-kalk", "#an-zeige-kz", "#an-tkp-zeigen", "#an-omr-zeigen", "#an-schluss"].forEach(sel => {   // nur Angebot
    const f = document.querySelector("#v2-modal .v2-an-editor " + sel); const l = f && f.closest("label"); if (l) l.hidden = true; });
  bvMini(nr); KZ.tab = "briefing"; konzeptLaden(nr);
  abZeitLaden(nr); abLieferungen(nr); abPostings(nr, a.status); abBericht(nr); ewLaden(nr);
}
/* EINWILLIGUNG_AUFNAHMEN E2/E3: Einwilligung je Person am iPad (Apple Pencil), PDF am Auftrag, Kopie + Widerruf */
let EW = null;
async function ewLaden(nr) {
  const box = $("#ew-box"); if (!box) return;
  const d = await jget(`/api/crm/auftraege/${encodeURIComponent(nr)}/einwilligungen`);
  if (!d) { box.innerHTML = emptyRow("Nicht verfügbar."); return; }
  EW = { nr, d };
  const zeilen = d.einwilligungen.slice().reverse().map(x => {
    const n = `${x.person.vorname} ${x.person.nachname}`, w = x.widerruf;
    return `<div class="v2-ew-zeile${w ? " widerrufen" : ""}"><div class="grow"><b>${esc(n)}</b>
      <small>${esc(datumDe(x.datum))}${x.minderjaehrig ? ` · minderjährig (${esc(String(x.alter))}) – ${esc(x.eltern_name)}` : ""}${(x.versendet || []).length ? " · ✉️ Kopie gesendet" : ""}${w ? ` · ⛔ widerrufen am ${esc(datumDe(w.datum))} (${esc(w.weg)})` : ""}</small></div>
      <div class="v2-ew-akt"><a class="v2-btn sm" href="/api/crm/einwilligungen/${encodeURIComponent(x.id)}/pdf" target="_blank" rel="noopener">📄 PDF</a>
      ${!w && d.darf_senden ? `<button class="v2-btn sm" data-act="ew-senden" data-id="${esc(x.id)}">✉️ Kopie …</button>` : ""}
      ${!w ? `<button class="v2-btn sm" data-act="ew-widerruf" data-id="${esc(x.id)}">Widerruf …</button>` : ""}</div></div>`; }).join("");
  box.innerHTML = (zeilen || `<small class="v2-sub">Noch keine Einwilligung. Vor dem Dreh je Person „✍️ Einwilligung aufnehmen“.</small>`)
    + (d.vorlage.status !== "geprueft" ? `<small class="v2-sub v2-ew-hinweis">Vorlage Version ${esc(String(d.vorlage.version || "Entwurf"))} – Entwurf, anwaltliche Prüfung vor dem ersten Einsatz.</small>` : "");
  const wid = d.einwilligungen.filter(x => x.widerruf), warn = $("#ew-warn");
  if (warn) warn.innerHTML = wid.length ? `<div class="v2-msg err">⛔ Widerrufen: ${wid.map(x => esc(x.person.vorname + " " + x.person.nachname)).join(", ")} – keine neuen Inhalte mit dieser Person veröffentlichen, vorhandene prüfen.</div>` : "";
}
function ewAlter(geb) { if (!geb) return null; const g = new Date(geb + "T12:00"), h = new Date(); let a = h.getFullYear() - g.getFullYear(); if (h.getMonth() < g.getMonth() || (h.getMonth() === g.getMonth() && h.getDate() < g.getDate())) a--; return a; }
function ewFuellen(t, w) { return String(t || "").replace(/\{([A-Za-zÄÖÜäöüß_]+)\}/g, (m, k) => w[k] != null ? w[k] : m); }
async function ewNeu(nr) {
  if (!EW || EW.nr !== nr) await ewLaden(nr);
  const d = EW && EW.d; if (!d) return alert("Einwilligung gerade nicht verfügbar.");
  const heute = new Date(d.heute + "T12:00").toLocaleDateString("de-DE");
  const w = { ...(d.werte || {}), Datum: heute };
  const text = d.vorlage.paragraphen.map(p => `<h4>${esc(p.titel)}</h4><p>${esc(ewFuellen(p.text, w))}</p>`).join("");
  const feld = (id, l, typ = "text", extra = "") => `<label class="v2-feld"><small>${l}</small><input id="ew-${id}" class="v2-inp" type="${typ}" enterkeyhint="next" ${extra}></label>`;
  const aps = d.ansprechpartner || [];
  openModal(`✍️ Einwilligung · ${nr}`, `<div class="v2-ew-form">
    <div class="v2-ew-kopf"><b>${esc(d.vorlage.titel)}</b><small>Projekt „${esc(d.projekt)}“ · Auftraggeber ${esc(d.kunde || "–")} · ${esc(heute)}</small></div>
    <details class="v2-ew-text" open><summary>Text der Einwilligung lesen</summary><div>${text}</div></details>
    <h3>Ich willige ein in folgende Zwecke</h3><div class="v2-ew-zwecke">${Object.entries(d.zwecke).map(([k, l]) => `<label class="v2-modlbl"><input type="checkbox" class="ew-zweck" value="${esc(k)}" ${d.standard_zwecke.includes(k) ? "checked" : ""}> ${esc(l)}</label>`).join("")}</div>
    <h3>Person</h3>
    ${aps.length ? `<label class="v2-feld"><small>Ansprechpartner des Kunden laden</small><select id="ew-ap" class="v2-inp"><option value="">– neue Person eingeben –</option>${aps.map(x => `<option value="${esc(x.nummer)}">${esc([x.vorname, x.nachname].filter(Boolean).join(" "))}${x.rolle ? ` · ${esc(x.rolle)}` : ""}</option>`).join("")}</select></label>` : ""}
    <div class="v2-an-zeile">${feld("vorname", "Vorname *", "text", 'autocomplete="off" autocapitalize="words"')}${feld("nachname", "Nachname *", "text", 'autocomplete="off" autocapitalize="words"')}${feld("geb", "Geburtsdatum", "text", 'inputmode="numeric" placeholder="TT.MM.JJJJ" maxlength="10" autocomplete="off"')}</div>
    <div class="v2-an-zeile">${feld("strasse", "Straße und Nr. *", "text", 'autocomplete="off"')}${feld("plz", "PLZ *", "text", 'inputmode="numeric" autocomplete="off"')}${feld("ort", "Ort *", "text", 'autocomplete="off"')}</div>
    <div class="v2-an-zeile">${feld("mail", "E-Mail (für die Kopie)", "email", 'autocomplete="off" autocapitalize="off"')}${feld("tel", "Telefon", "tel", 'autocomplete="off"')}${feld("verg", "Vergütung (leer = unentgeltlich)", "text")}</div>
    <small id="ew-vorschlag" class="v2-sub" hidden></small>
    <label class="v2-modlbl" id="ew-kontakt-l"><input type="checkbox" id="ew-kontakt"> 👥 Als Kontakt beim Kunden speichern (Name, Mail, Telefon – Geburtsdatum und Anschrift bleiben nur hier)</label>
    <small id="ew-kontakt-info" class="v2-sub" hidden>Fehlende Mail oder Telefonnummer wird beim Speichern am Kontakt ergänzt.</small>
    ${d.darf_senden ? `<label class="v2-modlbl" id="ew-kopie-l" hidden><input type="checkbox" id="ew-kopie"> ✉️ Kopie an die Person senden (beim Speichern, aus luna@)</label>` : ""}
    <div class="v2-an-zeile">${feld("drehort", "Ort der Aufnahmen", "text", `value="${esc(d.ort || "")}"`)}<label class="v2-feld"><small>Datum</small><input class="v2-inp" value="${esc(heute)}" disabled></label></div>
    <div id="ew-person-sig"><h3>Unterschrift der Person</h3>${ewPad("ew-sig-person")}</div>
    <div id="ew-eltern" hidden><h3>Erziehungsberechtigte(r) <small class="v2-sub">Person ist unter 16 Jahre</small></h3>
      ${feld("eltern", "Name der/des Erziehungsberechtigten *", "text", 'autocomplete="off" autocapitalize="words"')}${ewPad("ew-sig-eltern")}</div>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ew-speichern" data-id="${esc(nr)}">✔ Unterschrieben – speichern</button><button class="v2-btn" data-modal-close>Abbrechen</button></div>
    <div id="ew-msg" class="v2-msg"></div></div>`, true);
  ewPadAktiv("ew-sig-person"); ewPadAktiv("ew-sig-eltern");
  const mail = $("#ew-mail"), kopie = $("#ew-kopie");                 // Haken folgt der Mailadresse, bis man ihn selbst setzt
  if (mail && kopie) { mail.addEventListener("input", () => { const ok = /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(mail.value.trim());
      $("#ew-kopie-l").hidden = !mail.value.trim(); if (!kopie.dataset.selbst) kopie.checked = ok; });
    kopie.addEventListener("change", () => { kopie.dataset.selbst = "1"; }); }
  ewFormVerdrahten(aps);
  $("#ew-geb").addEventListener("input", () => { const a = ewAlter(ewGebIso($("#ew-geb").value));
    $("#ew-eltern").hidden = !(a != null && a < 16); $("#ew-person-sig").hidden = a != null && a < 14;
    if (!$("#ew-eltern").hidden) ewPadAktiv("ew-sig-eltern", true); });
}
/* Geburtsdatum als Textfeld TT.MM.JJJJ (iPad: Datumsauswahl liess sich nicht per Tabulator ansteuern, CEO 2026-10-08) */
function ewGebIso(t) { const m = String(t || "").trim().match(/^(\d{1,2})\.(\d{1,2})\.(\d{4})$/); return m ? `${m[3]}-${m[2].padStart(2, "0")}-${m[1].padStart(2, "0")}` : ""; }
function ewGebDe(iso) { const m = String(iso || "").match(/^(\d{4})-(\d{2})-(\d{2})$/); return m ? `${m[3]}.${m[2]}.${m[1]}` : ""; }
function ewFormVerdrahten(aps) {
  const form = $(".v2-ew-form"), geb = $("#ew-geb"), sel = $("#ew-ap");
  geb.addEventListener("input", (e) => {                               // Punkte setzt das Feld selbst
    if (e.inputType && e.inputType.startsWith("delete")) return;
    const z = geb.value.replace(/\D/g, "").slice(0, 8);
    geb.value = z.length > 4 ? `${z.slice(0, 2)}.${z.slice(2, 4)}.${z.slice(4)}` : z.length > 2 ? `${z.slice(0, 2)}.${z.slice(2)}` : z;
  });
  form.addEventListener("keydown", (e) => {                            // Return springt ins naechste Feld
    if (e.key !== "Enter" || e.isComposing || !e.target.matches("input.v2-inp:not([type=checkbox])")) return;
    e.preventDefault();
    const felder = [...form.querySelectorAll("input.v2-inp:not([disabled]):not([type=checkbox]), select.v2-inp")].filter(x => x.offsetParent !== null);
    const n = felder[felder.indexOf(e.target) + 1]; if (n) n.focus(); else e.target.blur();
  });
  const setz = (id, wert, nurLeer) => { const el = $("#ew-" + id); if (el && wert && !(nurLeer && el.value.trim())) { el.value = wert; el.dispatchEvent(new Event("input")); } };
  const vorschlag = async (nurLeer) => {                               // Angaben aus der letzten Einwilligung derselben Person
    const q = new URLSearchParams({ vorname: $("#ew-vorname").value.trim(), nachname: $("#ew-nachname").value.trim(), mail: $("#ew-mail").value.trim() });
    if (!(q.get("vorname") && q.get("nachname")) && !q.get("mail")) return;
    const r = await jget(`/api/crm/einwilligungen/person?${q}`), p = r && r.person, info = $("#ew-vorschlag");
    if (!p) { info.hidden = true; return; }
    setz("strasse", p.strasse, nurLeer); setz("plz", p.plz, nurLeer); setz("ort", p.ort, nurLeer);
    setz("geb", ewGebDe(p.geburtsdatum), nurLeer); setz("mail", p.mail, true); setz("tel", p.telefon, true);
    info.textContent = `Angaben aus der Einwilligung vom ${datumKurz(p.datum)} übernommen – bitte kurz prüfen.`; info.hidden = false;
  };
  $("#ew-nachname").addEventListener("change", () => vorschlag(true));
  $("#ew-mail").addEventListener("change", () => vorschlag(true));
  if (sel) sel.addEventListener("change", () => {
    const x = aps.find(a => a.nummer === sel.value);
    $("#ew-kontakt-l").hidden = !!x; $("#ew-kontakt-info").hidden = !x;
    if (!x) return;
    for (const [id, w] of [["vorname", x.vorname], ["nachname", x.nachname], ["mail", x.mail], ["tel", x.telefon]]) { const el = $("#ew-" + id); el.value = w || ""; el.dispatchEvent(new Event("input")); }
    vorschlag(true);
  });
}
function ewPad(id) { return `<div class="v2-sig"><canvas id="${id}" aria-label="Unterschriftsfeld"></canvas><div class="v2-sig-fuss"><small>Mit dem Apple Pencil oder dem Finger unterschreiben</small><button class="v2-btn sm" data-act="ew-sig-neu" data-id="${id}">↺ Neu unterschreiben</button></div></div>`; }
const EW_PAD = {};
function ewPadAktiv(id, neu) {
  const c = document.getElementById(id); if (!c) return;
  const r = c.getBoundingClientRect(); if (!r.width) return;
  const dpr = Math.max(1, Math.min(3, window.devicePixelRatio || 1));
  c.width = Math.round(r.width * dpr); c.height = Math.round(r.height * dpr);
  const x = c.getContext("2d"); x.scale(dpr, dpr); x.lineCap = "round"; x.lineJoin = "round"; x.strokeStyle = "#0b1b3a";
  EW_PAD[id] = { punkte: 0 };
  if (c.dataset.ok) return; c.dataset.ok = "1";
  let zieht = false, last = null;
  const pos = (e) => { const b = c.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; };
  c.addEventListener("pointerdown", (e) => { e.preventDefault(); c.setPointerCapture(e.pointerId); zieht = true; last = pos(e); });
  c.addEventListener("pointermove", (e) => { if (!zieht) return; e.preventDefault();
    const ctx = c.getContext("2d"), p = pos(e), druck = e.pressure && e.pointerType === "pen" ? e.pressure : 0.5;
    ctx.lineWidth = 1.4 + druck * 2.2; ctx.beginPath(); ctx.moveTo(last[0], last[1]); ctx.lineTo(p[0], p[1]); ctx.stroke();
    last = p; EW_PAD[id].punkte++; });
  const ende = () => { zieht = false; last = null; };
  c.addEventListener("pointerup", ende); c.addEventListener("pointercancel", ende); c.addEventListener("pointerleave", ende);
}
function ewPadLeeren(id) { const c = document.getElementById(id); if (!c) return; const x = c.getContext("2d"); x.save(); x.setTransform(1, 0, 0, 1, 0, 0); x.clearRect(0, 0, c.width, c.height); x.restore(); EW_PAD[id] = { punkte: 0 }; }
function ewPadBild(id) { const c = document.getElementById(id); return c && (EW_PAD[id] || {}).punkte > 15 ? c.toDataURL("image/png") : ""; }
async function ewSpeichern(nr) {
  const v = (k) => ($("#ew-" + k) || {}).value || "";
  const a = ewAlter(ewGebIso(v("geb")));
  const body = { person: { vorname: v("vorname").trim(), nachname: v("nachname").trim(), strasse: v("strasse").trim(), plz: v("plz").trim(), ort: v("ort").trim(),
      geburtsdatum: ewGebIso(v("geb")) || v("geb").trim(), mail: v("mail").trim(), telefon: v("tel").trim() },
    ansprechpartner: v("ap"), als_kontakt: !v("ap") && !!($("#ew-kontakt") || {}).checked,
    zwecke: [...document.querySelectorAll(".ew-zweck:checked")].map(x => x.value), verguetung: v("verg").trim(), ort: v("drehort").trim(),
    unterschrift_person: a != null && a < 14 ? "" : ewPadBild("ew-sig-person"),
    unterschrift_eltern: a != null && a < 16 ? ewPadBild("ew-sig-eltern") : "", eltern_name: v("eltern").trim(),
    kopie_senden: !!($("#ew-kopie") || {}).checked };
  if (!(a != null && a < 14) && !body.unterschrift_person) return kundenMsg("ew-msg", "Bitte im Feld unterschreiben.", false);
  if (a != null && a < 16 && !body.unterschrift_eltern) return kundenMsg("ew-msg", "Bitte die/den Erziehungsberechtigte(n) unterschreiben lassen.", false);
  const b = $('[data-act="ew-speichern"]'); if (b) { b.disabled = true; b.textContent = "⏳ speichert …"; }
  const r = await jpost(`/api/crm/auftraege/${encodeURIComponent(nr)}/einwilligungen`, body);
  if (!r || !r.ok) { if (b) { b.disabled = false; b.textContent = "✔ Unterschrieben – speichern"; } return kundenMsg("ew-msg", (r && r.hinweis) || "Keine Verbindung zum Server.", false); }
  FORM_GEAENDERT = false;
  const k = r.kopie, kt = r.kontakt;
  const ktText = !kt ? "" : !kt.ok ? `\n⚠️ Kontakt nicht gespeichert: ${kt.hinweis}`
    : kt.angelegt ? `\nAls Kontakt ${kt.nummer} beim Kunden angelegt.`
    : kt.ergaenzt.length ? `\nAm Kontakt ${kt.nummer} ergänzt: ${kt.ergaenzt.map(x => x === "mail" ? "E-Mail" : "Telefon").join(", ")}.` : "";
  return abDetail(nr, `Einwilligung von ${body.person.vorname} ${body.person.nachname} gespeichert – die PDF liegt am Auftrag.` + ktText
    + (k ? (k.ok ? `\nKopie an ${k.an} gesendet.` : `\n⚠️ Kopie an ${k.an} nicht gesendet: ${k.hinweis} – in der Liste über „✉️ Kopie …“ erneut senden.`) : ""), (k && !k.ok) || (kt && !kt.ok));
}
async function ewSenden(eid) {
  const v = await jget(`/api/crm/einwilligungen/${encodeURIComponent(eid)}/versandvorschau`); if (!v) return alert("Vorschau nicht verfügbar.");
  openModal("✉️ Kopie der Einwilligung senden", `<div class="v2-form"><div class="v2-kv"><span>Absender</span><b>${esc(v.absender)}</b></div>
    ${empfBaustein("ews", v)}
    <label class="v2-feld"><small>Betreff *</small><input id="ews-betreff" class="v2-inp" value="${esc(v.betreff)}"></label>
    <label class="v2-feld"><small>Text *</small><textarea id="ews-text" class="v2-inp" rows="9">${esc(v.text)}</textarea></label>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ew-senden-jetzt" data-id="${esc(eid)}">✉️ Jetzt senden</button><button class="v2-btn" data-modal-close>Abbrechen</button></div><div id="ews-msg" class="v2-msg"></div></div>`);
}
async function ewSendenJetzt(eid) {
  const an = $("#ews-an").value.trim(); if (!an.includes("@")) return kundenMsg("ews-msg", "Bitte eine gültige Adresse eintragen.", false);
  if (!confirm(`Kopie der Einwilligung an ${an} senden?`)) return;
  const r = await jpost(`/api/crm/einwilligungen/${encodeURIComponent(eid)}/senden`, { an, betreff: $("#ews-betreff").value.trim(), text: $("#ews-text").value.trim(), bestaetigt: true });
  if (!r || !r.ok) return kundenMsg("ews-msg", (r && r.hinweis) || "Senden fehlgeschlagen.", false);
  return EW ? abDetail(EW.nr, `Kopie an ${r.an} gesendet.`) : closeModal();
}
async function ewWiderruf(eid) {
  const weg = (prompt("Widerruf vermerken – wie kam der Widerruf? (z. B. Mail, Anruf, persönlich)", "Mail") || "").trim(); if (!weg) return;
  const datum = (prompt("Datum des Widerrufs (JJJJ-MM-TT)", heuteIso()) || "").trim(); if (!datum) return;
  const notiz = (prompt("Notiz (optional, z. B. welche Inhalte betroffen sind)", "") || "").trim();
  const r = await jpost(`/api/crm/einwilligungen/${encodeURIComponent(eid)}/widerruf`, { weg, datum, notiz });
  if (!r || !r.ok) return alert((r && r.hinweis) || "Fehler.");
  return EW ? abDetail(EW.nr, "Widerruf vermerkt – keine neuen Inhalte mit dieser Person veröffentlichen.") : null;
}
// BELEG_BEARBEITBAR B1/B2: Auftrag bis zum Versand im Formular aenderbar; danach „✎ Bearbeiten …“ mit Begruendung
function abFormUmbauen(nr, a) {
  const root = document.querySelector("#v2-modal .v2-an-editor"); if (!root) return;
  const knopf = root.querySelector('[data-act="an-speichern"]');
  if (knopf) { knopf.dataset.act = "ab-form-speichern"; knopf.dataset.id = nr; knopf.textContent = "Änderungen speichern"; }
  if (!a.sperre || !a.sperre.grund) root.insertAdjacentHTML("afterbegin", a.entsperrt
    ? `<div class="v2-msg v2-gesperrt-hinweis">✎ Version ${esc(String(a.fassung))} in Bearbeitung – Grund: ${esc(a.entsperrt.grund)}. Nach dem Speichern erneut senden.</div>`
    : `<div class="v2-msg">✎ Noch nicht versendet – alles änderbar. Mit dem Versand wird die Auftragsbestätigung festgeschrieben.</div>`);
}
async function abFormSpeichern(nr) {
  if (!$("#an-firma").value) { $("#an-firma-suche").focus(); return kundenMsg("an-msg", "Bitte eine Firma aus den Vorschlägen auswählen.", false); }
  const d = anDaten(); ["gueltig_bis", "nachfassen_tage", "praesentation", "schluss"].forEach(k => delete d[k]);   // nur Angebot
  const r = await jpost("/api/crm/auftraege/" + encodeURIComponent(nr), { auftrag: d });
  if (!r || !r.ok) return kundenMsg("an-msg", (r && r.hinweis) || "Keine Verbindung zum Server.", false);
  FORM_GEAENDERT = false;
  if (AKTIV === "angebote" || AKTIV === "auftraege") renderAngebote();
  return abDetail(nr, r.geaendert && r.geaendert.length ? "Gespeichert." : "Keine Änderung.");
}
async function abEntsperren(nr) {
  const grund = (prompt("Der Auftrag ist schon versendet. Warum wird er geändert? (steht im Verlauf, danach neue Fassung senden)", "") || "").trim();
  if (!grund) return;
  const r = await jpost(`/api/crm/auftraege/${encodeURIComponent(nr)}/entsperren`, { grund });
  if (!r || !r.ok) return alert((r && r.hinweis) || "Keine Verbindung zum Server.");
  return abDetail(nr, `Version ${r.fassung} – jetzt im Formular ändern, speichern und erneut senden.`);
}
// PROJEKTBERICHT P1: Postings je Position (Menge) mit Veroeffentlichung, Kennzahlen als Zahlen und TKP-Vergleich;
// dazu die beim Anlegen festgeschriebenen Konditionen (Katalog-Aenderungen wirken nie zurueck)
const tsd = (n) => n == null ? "–" : Number(n).toLocaleString("de-DE");
const pzt = (v) => v == null ? "" : `${String(v).replace(".", ",")} %`;
let POST = null;
async function abPostings(nr, status) {
  const box = $("#ab-post-box"), kbox = $("#ab-kond-box"); if (!box) return;
  const d = await jget(`/api/crm/auftraege/${encodeURIComponent(nr)}/postings`); POST = d;
  if (!d) { box.innerHTML = ""; return; }
  const k = d.konditionen || { positionen: [] }, mitTkp = k.positionen.some(p => p.tkp_cent);
  if (kbox) kbox.innerHTML = `<div class="v2-kond"><h3>Vereinbarte Konditionen <small class="v2-sub">festgeschrieben am ${esc(datumDe(k.festgeschrieben_am))}${k.angebot ? " · aus " + esc(k.angebot) : ""}</small></h3>
    <div class="v2-tab-scroll"><table class="v2-table v2-kond-t"><thead><tr><th>#</th><th>Leistung</th>${mitTkp ? `<th class="num">Kontakte</th><th class="num">TKP</th><th class="num">Produktion</th>` : ""}<th class="num">Preis je Stück</th></tr></thead><tbody>
    ${k.positionen.map(p => `<tr><td data-l="#">${p.position}</td><td data-l="Leistung">${esc(p.beschreibung)}</td>${mitTkp ? (p.tkp_cent ? `<td class="num" data-l="Kontakte">${tsd(p.kontakte)}</td><td class="num" data-l="TKP">${cent2eur(p.tkp_cent)}</td><td class="num" data-l="Produktion">${cent2eur(p.produktion_cent)}</td>` : `<td class="num leer">–</td><td class="num leer">–</td><td class="num leer">–</td>`) : ""}<td class="num" data-l="Preis je Stück">${cent2eur(p.einzelpreis_cent)}</td></tr>`).join("")}
    </tbody></table></div><small class="v2-sub">Diese Werte gelten für diesen Auftrag, seine Rechnungen und den Bericht – spätere Änderungen im Katalog ändern hier nichts.</small></div>`;
  const ps = d.postings || [];
  if (!ps.length) { box.innerHTML = ""; return; }
  const vz = Object.fromEntries(((d.vergleich || {}).zeilen || []).map(z => [z.id, z])), s = (d.vergleich || {}).summe || {};
  const offen = status !== "storniert";
  const karten = ps.map(p => { const z = vz[p.id] || {}, kz = p.kennzahlen || {}, kf = p.kontakt_feld, lbl = Object.fromEntries((d.felder[p.format] || []));
    const stand = p.kennzahlen ? `<span class="v2-badge ok">📊 Kennzahlen da</span>` : p.kennzahl_faellig ? `<span class="v2-badge warn">📊 Kennzahlen fällig</span>` : p.datum ? `<span class="v2-badge neutral">📣 veröffentlicht</span>` : `<span class="v2-badge neutral">${p.geplant ? "🗓 geplant " + esc(datumDe(p.geplant)) : "noch nicht geplant"}</span>`;
    const zahlen = p.kennzahlen ? `<div class="v2-po-zahlen">${(d.felder[p.format] || []).filter(([f]) => kz[f] != null).map(([f, l]) => `<span${f === kf ? ' class="kf"' : ""}><small>${esc(l)}</small><b>${tsd(kz[f])}</b></span>`).join("")}</div>
      <div class="v2-po-vgl"><span><small>${esc(lbl[kf] || kf)} Plan → Ist</small><b>${tsd(p.plan.kontakte || null)} → ${tsd(kz[kf])}${z.erfuellung_pct != null ? ` (${pzt(z.erfuellung_pct)})` : ""}</b></span>
      ${z.gegenwert_cent != null ? `<span><small>Gegenwert Ist</small><b>${cent2eur(z.gegenwert_cent)}</b></span><span><small>Mehrleistung</small><b class="${z.mehrleistung_cent >= 0 ? "pos" : "neg"}">${z.mehrleistung_cent >= 0 ? "+" : "−"}${cent2eur(Math.abs(z.mehrleistung_cent))}</b></span>${z.tkp_eff_cent != null ? `<span><small>TKP effektiv</small><b>${cent2eur(z.tkp_eff_cent)} <small>statt ${cent2eur(p.plan.tkp_cent)}</small></b></span>` : ""}` : ""}</div>` : "";
    return `<div class="v2-po" id="po-${esc(p.id)}"><div class="v2-po-kopf"><b>${esc(p.titel)}</b><small>${esc(p.plattform)} · Pos. ${p.position}${p.plan.kontakte ? " · Plan " + tsd(p.plan.kontakte) + " " + esc(lbl[kf] || kf) : ""}</small>${stand}</div>
      ${p.datum ? `<div class="v2-sub">Veröffentlicht am ${esc(datumDe(p.datum))}${p.link ? ` · <a href="${esc(p.link)}" target="_blank" rel="noopener noreferrer">🔗 ansehen</a>` : ""}</div>` : ""}
      ${!p.datum && offen ? `<label class="v2-feld v2-po-plan"><small>🗓 Geplant für (Content-Plan)</small><input class="v2-inp" type="date" data-po-geplant="${esc(p.id)}" data-nr="${esc(nr)}" value="${esc(p.geplant || "")}"></label>` : ""}
      ${zahlen}
      ${p.kennzahlen_30 ? `<div class="v2-sub">📈 Nach 30 Tagen: ${esc(lbl[kf] || kf)} <b>${tsd(p.kennzahlen_30[kf])}</b>${kz[kf] ? ` (+${tsd(Math.max(0, p.kennzahlen_30[kf] - kz[kf]))} seit Tag 7)` : ""}</div>` : ""}
      ${(p.bilder || []).length ? `<div class="v2-po-bilder">${p.bilder.map((b, i) => `<a href="/api/crm/postings/${encodeURIComponent(p.id)}/bild/${i}" target="_blank" rel="noopener"><img src="/api/crm/postings/${encodeURIComponent(p.id)}/bild/${i}" alt="Screenshot ${i + 1}" loading="lazy"></a>`).join("")}</div>` : ""}
      ${offen ? `<div class="v2-po-akt"><button class="v2-btn sm" data-act="po-form-v" data-id="${esc(p.id)}" data-val="${esc(nr)}">📣 ${p.datum ? "Veröffentlichung ändern" : "Veröffentlicht …"}</button>${p.datum ? `<button class="v2-btn sm ${p.kennzahl_faellig ? "pri" : ""}" data-act="po-form-k" data-id="${esc(p.id)}" data-val="${esc(nr)}">📊 Kennzahlen ${p.kennzahlen ? "korrigieren" : "eintragen"} …</button>` : ""}${p.kennzahlen && p.format === "reel" ? `<button class="v2-btn sm" data-act="po-form-l" data-id="${esc(p.id)}" data-val="${esc(nr)}" title="Optional: zweiter Messpunkt nach 30 Tagen">📈 30 Tage …</button>` : ""}</div>` : ""}
      <div class="po-form"></div></div>`; }).join("");
  const summe = s.gemessen && s.preis_cent ? `<div class="v2-po-summe"><b>Summe (${s.gemessen} von ${s.anzahl} gemessen)</b>
    <span><small>Kontakte Plan → Ist</small><b>${tsd(s.kontakte_plan)} → ${tsd(s.kontakte_ist)}${s.erfuellung_pct != null ? ` (${pzt(s.erfuellung_pct)})` : ""}</b></span>
    <span><small>Preis</small><b>${cent2eur(s.preis_cent)}</b></span><span><small>Gegenwert Ist</small><b>${cent2eur(s.gegenwert_cent)}</b></span>
    <span><small>Mehrleistung</small><b class="${s.mehrleistung_cent >= 0 ? "pos" : "neg"}">${s.mehrleistung_cent >= 0 ? "+" : "−"}${cent2eur(Math.abs(s.mehrleistung_cent))}${s.mehrleistung_pct != null ? ` (${pzt(Math.abs(s.mehrleistung_pct))})` : ""}</b></span></div>` : "";
  box.innerHTML = `<h3>📣 Postings &amp; Kennzahlen</h3>${karten}${summe}`;
}
function poForm(pid, nr, art) {
  const p = ((POST && POST.postings) || []).find(x => x.id === pid), karte = $("#po-" + CSS.escape(pid)); if (!p || !karte) return;
  const f = karte.querySelector(".po-form");
  if (art === "v") f.innerHTML = `<div class="v2-form"><div class="v2-an-zeile"><label class="v2-feld"><small>Veröffentlicht am *</small><input class="po-datum" type="date" max="${heuteIso()}" value="${esc(p.datum || heuteIso())}"></label>
    <label class="v2-feld"><small>Plattform</small><select class="po-pl v2-inp">${POST.plattformen.map(x => `<option${x === p.plattform ? " selected" : ""}>${esc(x)}</option>`).join("")}</select></label></div>
    <label class="v2-feld"><small>Link zum Posting</small><input class="po-link v2-inp" inputmode="url" placeholder="https://…" value="${esc(p.link || "")}"></label>
    <button class="v2-btn pri" data-act="po-speichern-v" data-id="${esc(pid)}" data-val="${esc(nr)}">Speichern</button><div class="v2-msg po-msg"></div></div>`;
  else { const lang = art === "l", kz = (lang ? p.kennzahlen_30 : p.kennzahlen) || {};
    f.innerHTML = `<div class="v2-form">${lang ? `<div class="v2-sub">📈 Zweiter Messpunkt 30 Tage nach der Veröffentlichung (optional) – der Bericht rechnet mit den 7-Tage-Zahlen.</div>` : `<label class="v2-feld"><small>📷 Screenshot(s) der Statistik – LUNA liest die Zahlen aus, du prüfst und speicherst</small><input class="po-bild" type="file" accept="image/*" multiple></label><div class="v2-sub po-bild-msg"></div>`}<div class="v2-po-felder">${(POST.felder[p.format] || []).map(([k, l]) => `<label class="v2-feld"><small>${esc(l)}${k === p.kontakt_feld ? " *" : ""}</small><input class="v2-inp" data-feld="${esc(k)}" inputmode="numeric" value="${kz[k] != null ? esc(String(kz[k])) : ""}"></label>`).join("")}</div>
    <small class="v2-sub">${esc((POST.felder[p.format].find(([k]) => k === p.kontakt_feld) || [])[1] || "")} zählt als Kontakt (Grundlage für den TKP-Vergleich).${p.kennzahlen ? " Eine Korrektur bleibt im Verlauf sichtbar." : ""}</small>
    <button class="v2-btn pri" data-act="${lang ? "po-speichern-l" : "po-speichern-k"}" data-id="${esc(pid)}" data-val="${esc(nr)}">${lang ? "30-Tage-Zahlen speichern" : "Kennzahlen speichern"}</button><div class="v2-msg po-msg"></div></div>`; }
  const pb = f.querySelector(".po-bild"); if (pb) pb.addEventListener("change", () => poBilder(pb, pid));
  f.querySelector("[data-feld], .po-datum")?.focus();
  karte.dataset.quelle = "";
  if (art !== "v" && p.link) poMeta(pid, art === "l" ? 30 : 7);
}
// META_ZAHLEN MZ6: Zahlen von Meta vorschlagen (eigene Seite/eigenes Konto, ueber den Link) -- speichern bleibt beim Menschen
async function poMeta(pid, messpunkt) {
  const karte = $("#po-" + CSS.escape(pid)); if (!karte) return;
  const r = await jget(`/api/crm/postings/${encodeURIComponent(pid)}/meta-vorschlag?messpunkt=${messpunkt}`);
  const v = r && r.vorschlag; if (!v || !karte.querySelector("[data-feld]")) return;
  for (const [k, n] of Object.entries(v.werte)) { const inp = karte.querySelector(`[data-feld="${k}"]`); if (inp && !inp.value) { inp.value = String(n); inp.classList.add("v2-erkannt"); } }
  karte.dataset.quelle = "meta";
  const ziel = karte.querySelector(".po-form .v2-form"); if (!ziel) return;
  ziel.insertAdjacentHTML("afterbegin", `<div class="v2-msg ok">📊 Zahlen von ${v.plattform === "facebook" ? "Facebook" : "Instagram"} übernommen (Stand ${esc(datumDe(v.stand_am))}) – bitte prüfen und speichern.</div>`);
}
async function poBilder(el, pid) {
  const karte = $("#po-" + CSS.escape(pid)), msg = karte && karte.querySelector(".po-bild-msg"); if (!karte) return;
  const files = [...(el.files || [])]; if (!files.length) return;
  let vorschlag = {}, hinweis = "";
  for (const [i, f] of files.entries()) {
    if (msg) msg.textContent = `Lade ${i + 1}/${files.length} hoch und lese aus …`;
    try { const r = await fetch(`/api/crm/postings/${encodeURIComponent(pid)}/bild`, { method: "POST", body: f, headers: { "X-Dateiname": encodeURIComponent(f.name || "screenshot.jpg") } });
      const j = await r.json(); if (!r.ok || j.ok === false) { hinweis = j.hinweis || "Upload fehlgeschlagen."; break; }
      vorschlag = j.vorschlag || {}; hinweis = j.hinweis || ""; } catch (e) { hinweis = "Keine Verbindung."; break; }
  }
  if (Object.keys(vorschlag).length) karte.dataset.quelle = "screenshot";
  for (const [k, v] of Object.entries(vorschlag)) { const inp = karte.querySelector(`[data-feld="${k}"]`); if (inp) { inp.value = String(v); inp.classList.add("v2-erkannt"); } }
  if (msg) msg.textContent = Object.keys(vorschlag).length ? `✅ ${Object.keys(vorschlag).length} Werte erkannt – bitte prüfen und speichern.` : hinweis;
}
async function poSpeichern(pid, nr, art) {
  const karte = $("#po-" + CSS.escape(pid)); if (!karte) return;
  const r = art === "v" ? await jpost(`/api/crm/postings/${encodeURIComponent(pid)}/veroeffentlicht`, { datum: karte.querySelector(".po-datum").value, link: karte.querySelector(".po-link").value.trim(), plattform: karte.querySelector(".po-pl").value })
    : await jpost(`/api/crm/postings/${encodeURIComponent(pid)}/kennzahlen`, { werte: Object.fromEntries([...karte.querySelectorAll("[data-feld]")].map(i => [i.dataset.feld, i.value.trim()])), messpunkt: art === "l" ? 30 : 7, quelle: karte.dataset.quelle || "formular" });
  if (!r || r.ok === false) { const m = karte.querySelector(".po-msg"); m.className = "v2-msg err po-msg"; m.textContent = (r && r.hinweis) || "Keine Verbindung."; return; }
  const a = (await jget("/api/crm/auftraege/" + encodeURIComponent(nr)) || {}).auftrag || {};
  return abPostings(nr, a.status);
}
document.addEventListener("change", async (e) => {             // CONTENT_PLAN C2: geplantes Datum eines Kunden-Postings
  const inp = e.target.closest && e.target.closest("[data-po-geplant]"); if (!inp) return;
  inp.disabled = true; const r = await jpost(`/api/crm/postings/${encodeURIComponent(inp.dataset.poGeplant)}/geplant`, { datum: inp.value }); inp.disabled = false;
  if (!r || r.ok === false) { alert((r && r.hinweis) || "Keine Verbindung."); return; }
  const a = (await jget("/api/crm/auftraege/" + encodeURIComponent(inp.dataset.nr)) || {}).auftrag || {};
  abPostings(inp.dataset.nr, a.status);
});
// KONZEPT_MAPPE K1-K3: eine Mappe je Vorgang (Briefing, Ideen, Skripte, Shotlist & Dreh, Freigabe)
let KZ = { tab: "briefing", d: null, beleg: "" };
const KZ_TABS = [["briefing", "📋 Briefing"], ["ideen", "💡 Ideen"], ["skripte", "✍️ Skripte"], ["dreh", "🎬 Dreh"], ["freigabe", "✅ Freigabe"]];
const KZ_ST = { idee: ["Idee", "neutral"], ausgewaehlt: ["ausgewählt", "ok"], verworfen: ["verworfen", "err"], entwurf: ["Entwurf", "wartet"], fertig: ["fertig", "neutral"], freigegeben: ["freigegeben", "ok"], beim_kunden: ["beim Kunden", "wartet"], aenderung: ["Änderungswunsch", "err"] };
const kzBadge = (st) => { const [l, c] = KZ_ST[st] || [st, "neutral"]; return `<span class="v2-badge ${c}">${esc(l)}</span>`; };
async function konzeptLaden(beleg, tab) {
  const box = $("#kz-box"); if (!box) return;
  if (beleg !== KZ.beleg) { KZ.vid = null; KZ.iv = null; }  // Vorschlaege gehoeren zum Vorgang
  if (tab) KZ.tab = tab;
  const d = await jget(`/api/crm/konzept/${encodeURIComponent(beleg)}`);
  if (!d) { box.innerHTML = emptyRow("Konzept nicht verfügbar."); return; }
  KZ.d = d; KZ.beleg = beleg; konzeptZeichnen();
}
function konzeptZeichnen() {
  const box = $("#kz-box"); if (!box || !KZ.d) return;
  const { mappe: m, kontext: k, felder: F } = KZ.d, v = k.vorgang, ta = (id, wert, rows = 2, ph = "") => `<textarea id="${id}" class="v2-inp" rows="${rows}" placeholder="${esc(ph)}">${esc(wert || "")}</textarea>`;
  const kopf = `<div class="v2-kz-kopf"><span class="v2-sub">Vorgang <b>${esc(v)}</b>${k.auftrag && k.auftrag !== v ? " · Auftrag " + esc(k.auftrag) : ""} · Freigabe ${kzBadge(m.freigabe.status)}</span>
    <div class="v2-card-actions"><a class="v2-btn sm" href="/api/crm/konzept-pdf/${encodeURIComponent(v)}?art=kunde" target="_blank" rel="noopener">📄 Konzept-PDF</a><a class="v2-btn sm" href="/api/crm/konzept-pdf/${encodeURIComponent(v)}?art=dreh" target="_blank" rel="noopener">📄 Drehliste</a></div></div>
    <div class="v2-kz-tabs">${KZ_TABS.map(([t, n]) => `<button class="${t === KZ.tab ? "on" : ""}" data-act="kz-tab" data-val="${t}">${n}</button>`).join("")}</div>`;
  let inhalt = "";
  if (KZ.tab === "briefing") {
    const b = m.briefing || {};
    inhalt = `<div class="v2-form"><div class="v2-kz-raster">${F.briefing.map(([key, label]) => `<label class="v2-feld"><small>${esc(label)}</small>${ta("kzb-" + key, b[key], key === "notizen" ? 3 : 2, key === "pflicht" ? "z. B. „Werbung“, @marke, Rabattcode, Link in Bio" : "")}</label>`).join("")}</div>
      <button class="v2-btn pri" data-act="kz-briefing" data-id="${esc(v)}">Briefing speichern</button><div id="kz-msg" class="v2-msg"></div></div>`;
  } else if (KZ.tab === "ideen") {
    const bilder = (m.bilder || []).map((x, i) => ({ ...x, i }));
    const karte = (i) => `<div class="v2-kz-idee${i.status === "verworfen" ? " weg" : ""}"><div class="v2-kz-zeile"><b>${esc(i.titel || "")}</b>${kzBadge(i.status)}</div>
      ${i.beschreibung ? `<div class="v2-sub">${esc(i.beschreibung)}</div>` : ""}${i.format || i.ziel ? `<small class="v2-sub">${esc([i.format, i.ziel].filter(Boolean).join(" · "))}</small>` : ""}
      ${bilder.filter(x => x.idee === i.id).length ? `<div class="v2-kz-mood">${bilder.filter(x => x.idee === i.id).map(x => `<a href="/api/crm/konzept-bild/${encodeURIComponent(v)}/${x.i}" target="_blank" rel="noopener"><img src="/api/crm/konzept-bild/${encodeURIComponent(v)}/${x.i}" alt="" loading="lazy"></a>`).join("")}</div>` : ""}
      <div class="v2-card-actions">${["ausgewaehlt", "idee", "verworfen"].filter(st => st !== i.status).map(st => `<button class="v2-btn sm" data-act="kz-idee-status" data-id="${esc(i.id)}" data-val="${st}">${st === "ausgewaehlt" ? "✓ auswählen" : st === "verworfen" ? "✕ verwerfen" : "↺ zurück"}</button>`).join("")}
        <label class="v2-btn sm v2-kz-upload">🖼 Bild<input type="file" accept="image/*" multiple hidden data-kz-bild="${esc(i.id)}"></label>
        ${i.status !== "verworfen" ? `<button class="v2-btn sm" data-act="kz-vid" data-id="${esc(i.id)}" data-val="idee">🎥 Videograf</button>` : ""}</div></div>`;
    const ideen = Object.values(m.ideen || {}).sort((a, b) => (a.status === "verworfen") - (b.status === "verworfen") || String(a.angelegt).localeCompare(String(b.angelegt)));
    inhalt = `${kzIvPanel()}<div class="v2-card-actions" style="margin-bottom:8px"><button class="v2-btn" data-act="kz-iv" data-id="${esc(v)}" ${KZ.iv && KZ.iv.laden ? "disabled" : ""} title="3 Ideen mit Skript-Gerüst aus dem Briefing – nur Vorschlag">💡 Ideen vorschlagen</button></div>
      ${ideen.length ? `<div class="v2-kz-liste">${ideen.map(karte).join("")}</div>` : `<div class="v2-sub">Noch keine Ideen.</div>`}
      ${bilder.filter(x => !x.idee).length ? `<h4>Moodboard</h4><div class="v2-kz-mood">${bilder.filter(x => !x.idee).map(x => `<a href="/api/crm/konzept-bild/${encodeURIComponent(v)}/${x.i}" target="_blank" rel="noopener"><img src="/api/crm/konzept-bild/${encodeURIComponent(v)}/${x.i}" alt="" loading="lazy"></a>`).join("")}</div>` : ""}
      <details class="v2-pz" ${ideen.length ? "" : "open"}><summary><b>+ Idee hinzufügen</b></summary><div class="v2-form">
        <label class="v2-feld"><small>Titel *</small><input id="kzi-titel" class="v2-inp" maxlength="160"></label>
        <label class="v2-feld"><small>Beschreibung</small>${ta("kzi-beschr", "", 3)}</label>
        <div class="v2-an-zeile"><label class="v2-feld"><small>Format</small><input id="kzi-format" class="v2-inp" placeholder="z. B. Reel"></label><label class="v2-feld"><small>Für</small><input id="kzi-ziel" class="v2-inp" placeholder="z. B. Reel 1"></label></div>
        <button class="v2-btn pri" data-act="kz-idee" data-id="${esc(v)}">Idee speichern</button>
        <label class="v2-btn v2-kz-upload">🖼 Moodboard-Bilder hochladen<input type="file" accept="image/*" multiple hidden data-kz-bild=""></label><div id="kz-msg" class="v2-msg"></div></div></details>`;
  } else if (KZ.tab === "skripte") {
    const sk = m.skripte || {};
    inhalt = (k.slots || []).length ? k.slots.map(sl => { const x = sk[`S-${sl.position}-${sl.nr}`] || {}, id = `${sl.position}-${sl.nr}`;
      return `<details class="v2-kz-skript" ${x.hook || x.text ? "" : ""}><summary><b>${esc(sl.titel)}</b> ${x.status ? kzBadge(x.status) : `<span class="v2-sub">noch leer</span>`}${x.hook ? `<small class="v2-sub"> · ${esc(x.hook.slice(0, 60))}</small>` : ""}</summary>
        <div class="v2-form">${F.skript.map(([key, label]) => `<label class="v2-feld"><small>${esc(label)}</small>${key === "laenge" || key === "musik" ? `<input class="v2-inp" data-sk="${key}" value="${esc(x[key] || "")}">` : `<textarea class="v2-inp" rows="${key === "text" ? 5 : 2}" data-sk="${key}">${esc(x[key] || "")}</textarea>`}</label>`).join("")}
          <div class="v2-an-zeile"><label class="v2-feld"><small>Status</small><select class="v2-inp" data-sk="status">${["entwurf", "fertig", "freigegeben"].map(st => `<option value="${st}" ${(x.status || "entwurf") === st ? "selected" : ""}>${KZ_ST[st][0]}</option>`).join("")}</select></label></div>
          <div class="v2-card-actions"><button class="v2-btn pri" data-act="kz-skript" data-id="${esc(v)}" data-val="${id}">Skript speichern</button>
          ${x.hook || x.text ? `<button class="v2-btn" data-act="kz-vid" data-id="S-${id}" data-val="skript">🎥 Videograf-Vorschläge</button>` : ""}</div><div class="v2-msg" data-sk-msg="${id}"></div></div></details>`; }).join("")
      : `<div class="v2-sub">Keine Leistungen im Vorgang.</div>`;
  } else if (KZ.tab === "dreh") {
    const d = m.dreh || {}, sz = m.szenen_liste || [], fertig = sz.filter(x => x.erledigt).length;
    inhalt = kzVidPanel() + `<div class="v2-kz-zeile"><b>Shotlist</b><span class="v2-sub">${fertig}/${sz.length} erledigt</span>${sz.length ? `<button class="v2-btn pri sm" data-act="kz-drehmodus" data-id="${esc(v)}">🎬 Drehmodus</button>` : ""}</div>
      ${sz.map((x, i) => `<div class="v2-kz-szene${x.erledigt ? " ok" : ""}"><button class="v2-kz-haken" data-act="kz-erledigt" data-id="${esc(x.id)}" data-val="${x.erledigt ? "" : "1"}" aria-label="erledigt">${x.erledigt ? "✓" : ""}</button>
        <div class="grow"><b>${i + 1} · ${esc(x.titel || "")}${x.quelle ? ` <span title="${esc(x.quelle)}">🎥</span>` : ""}</b><small class="v2-sub">${esc([x.einstellung, x.ort, x.requisite, x.dauer].filter(Boolean).join(" · "))}${x.notiz ? " · " + esc(x.notiz) : ""}</small></div>
        <button class="v2-btn sm" data-act="kz-szene-weg" data-id="${esc(x.id)}" title="Szene entfernen">✕</button></div>`).join("") || `<div class="v2-sub">Noch keine Szenen.</div>`}
      <details class="v2-pz"><summary><b>+ Szene hinzufügen</b></summary><div class="v2-form"><div class="v2-kz-raster">${F.szene.map(([key, label]) => `<label class="v2-feld"><small>${esc(label)}${key === "titel" ? " *" : ""}</small><input class="v2-inp" data-sz="${key}"></label>`).join("")}</div>
        <button class="v2-btn pri" data-act="kz-szene" data-id="${esc(v)}">Szene speichern</button><div id="kz-msg" class="v2-msg"></div></div></details>
      <h4>Drehplan</h4><div class="v2-form"><div class="v2-kz-raster">${F.dreh.map(([key, label]) => `<label class="v2-feld"><small>${esc(label)}</small>${key === "mitbringen" ? ta("kzd-" + key, d[key], 2) : `<input id="kzd-${key}" class="v2-inp" type="${key === "datum" ? "date" : key === "zeit" ? "time" : "text"}" value="${esc(d[key] || "")}">`}</label>`).join("")}</div>
        <button class="v2-btn" data-act="kz-dreh" data-id="${esc(v)}">Drehplan speichern</button><div id="kz-msg2" class="v2-msg"></div></div>`;
  } else {
    const f = m.freigabe || { status: "entwurf", versionen: [] };
    inhalt = `<div class="v2-kv"><span>Status</span>${kzBadge(f.status)}${f[f.status + "_am"] ? ` <small class="v2-sub">seit ${esc(datumDe(f[f.status + "_am"]))}</small>` : ""}</div>
      ${f.notiz ? `<div class="v2-kv"><span>Notiz</span><b>${esc(f.notiz)}</b></div>` : ""}
      ${(f.versionen || []).map((x, i) => `<div class="v2-list-row"><span>📎</span><div class="grow"><b><a href="/api/crm/konzept-pdf/${encodeURIComponent(v)}?archiv=${i + 1}" target="_blank" rel="noopener">Konzept Version ${x.version}</a></b><small>gesendet an ${esc(x.an || "")} · ${esc(zeit(x.ts))} · in der Firmenakte</small></div></div>`).join("")}
      <div class="v2-card-actions" style="margin-top:8px"><button class="v2-btn pri" data-act="kz-senden-form" data-id="${esc(v)}">✉️ Zur Freigabe senden …</button>
        ${f.status !== "freigegeben" ? `<button class="v2-btn ok" data-act="kz-freigabe" data-id="${esc(v)}" data-val="freigegeben">✓ Kunde hat freigegeben</button>` : ""}
        <button class="v2-btn" data-act="kz-freigabe" data-id="${esc(v)}" data-val="aenderung">✎ Änderungswunsch …</button>
        ${f.status !== "entwurf" ? `<button class="v2-btn" data-act="kz-freigabe" data-id="${esc(v)}" data-val="entwurf">↺ wieder Entwurf</button>` : ""}</div>
      <div id="kz-msg" class="v2-msg"></div><div id="kz-senden-box"></div>`;
  }
  box.innerHTML = kopf + `<div class="v2-kz-inhalt">${inhalt}</div>`;
  box.querySelectorAll("[data-kz-bild]").forEach(inp => inp.addEventListener("change", () => kzBilder(inp)));
}
// VIDEOGRAF V3: Vorschlag des Videograf-Agenten (17) -- nur Anzeige, Szenen per Klick uebernehmen
function kzVidPanel() {
  const x = KZ.vid; if (!x) return "";
  if (x.laden) return `<div class="v2-kz-vid"><b>🎥 Videograf denkt nach …</b><small class="v2-sub">Vorschlag zu „${esc(x.titel || x.id)}“ – dauert meist 10–30 Sekunden.</small></div>`;
  if (x.fehler) return `<div class="v2-kz-vid err"><b>🎥 Kein Vorschlag</b><small class="v2-sub">${esc(x.fehler)}</small><div class="v2-card-actions"><button class="v2-btn sm" data-act="kz-vid-weg">Schließen</button></div></div>`;
  const rest = x.szenen.filter(z => !z.ok).length;
  return `<div class="v2-kz-vid"><div class="v2-kz-zeile"><b>🎥 Vorschlag des Videografen</b><span class="v2-sub">zu „${esc(x.titel || x.bezug)}“ · Vorschlag – nichts ist gespeichert</span></div>
    ${x.szenen.map((z, i) => `<div class="v2-kz-szene${z.ok ? " ok" : ""}"><div class="grow"><b>${i + 1} · ${esc(z.titel)}</b><small class="v2-sub">${esc([z.einstellung, z.ort, z.requisite, z.dauer].filter(Boolean).join(" · "))}${z.notiz ? " · " + esc(z.notiz) : ""}</small></div>
      ${z.ok ? `<span class="v2-badge ok">übernommen</span>` : `<button class="v2-btn sm" data-act="kz-vid-ueb" data-val="${i}">＋ übernehmen</button>`}</div>`).join("")}
    ${x.licht_ton ? `<div class="v2-kz-vid-txt"><b>Licht & Ton</b><p>${esc(x.licht_ton)}</p></div>` : ""}
    ${(x.equipment || []).length ? `<div class="v2-kz-vid-txt"><b>Equipment</b><p>${x.equipment.map(esc).join(" · ")}</p></div>` : ""}
    ${x.ablauf ? `<div class="v2-kz-vid-txt"><b>Ablauf</b><p>${esc(x.ablauf)}</p></div>` : ""}
    ${x.hinweise ? `<div class="v2-kz-vid-txt"><b>Hinweise</b><p>${esc(x.hinweise)}</p></div>` : ""}
    <div class="v2-card-actions">${rest ? `<button class="v2-btn pri sm" data-act="kz-vid-ueb" data-val="alle">＋ Alle ${rest} übernehmen</button>` : ""}<button class="v2-btn sm" data-act="kz-vid-weg">Vorschlag schließen</button></div>
    <div id="kz-vid-msg" class="v2-msg"></div></div>`;
}
async function kzVid(act, id, val) {
  const v = KZ.d && KZ.d.kontext.vorgang; if (!v) return;
  if (act === "kz-vid-weg") { KZ.vid = null; return konzeptZeichnen(); }
  if (act === "kz-vid") {
    const m = KZ.d.mappe, titel = val === "idee" ? ((m.ideen || {})[id] || {}).titel : ((KZ.d.kontext.slots || []).find(s => `S-${s.position}-${s.nr}` === id) || {}).titel;
    KZ.vid = { laden: true, id, titel }; KZ.tab = "dreh"; konzeptZeichnen();
    const r = await jpost(`/api/crm/konzept-videograf/${encodeURIComponent(v)}`, { art: val, id });
    if (!KZ.vid || KZ.vid.id !== id) return;
    KZ.vid = r && r.ok !== false ? { ...r, titel } : { fehler: (r && r.hinweis) || "Keine Verbindung." };
    return konzeptZeichnen();
  }
  if (act === "kz-vid-ueb" && KZ.vid && KZ.vid.szenen) {
    const idx = val === "alle" ? KZ.vid.szenen.map((z, i) => z.ok ? -1 : i).filter(i => i >= 0) : [Number(val)];
    for (const i of idx) { const z = KZ.vid.szenen[i]; if (!z || z.ok) continue;
      const { ok, ...felder } = z; const r = await jpost(`/api/crm/konzept/${encodeURIComponent(v)}/szene`, { ...felder, quelle: KZ.vid.quelle || "Videograf-Agent (Vorschlag)" });
      if (!r || r.ok === false) { kundenMsg("kz-vid-msg", (r && r.hinweis) || "Keine Verbindung.", false); break; }
      z.ok = true; }
    return konzeptLaden(KZ.beleg);
  }
}
// KUNDEN_CHECKLISTE C3: Ideen-Vorschlaege des Content-Agenten aus dem Briefing -- per Klick als Idee uebernehmen
function kzIvPanel() {
  const x = KZ.iv; if (!x) return "";
  if (x.laden) return `<div class="v2-kz-vid"><b>💡 Content-Agent denkt nach …</b><small class="v2-sub">3 Ideen aus dem Briefing – dauert meist 15–40 Sekunden.</small></div>`;
  if (x.fehler) return `<div class="v2-kz-vid err"><b>💡 Kein Vorschlag</b><small class="v2-sub">${esc(x.fehler)}</small><div class="v2-card-actions"><button class="v2-btn sm" data-act="kz-iv-weg">Schließen</button></div></div>`;
  return `<div class="v2-kz-vid"><div class="v2-kz-zeile"><b>💡 Vorschlag des Content-Agenten</b><span class="v2-sub">Vorschlag – nichts ist gespeichert</span></div>
    ${x.ideen.map((i, n) => `<div class="v2-kz-szene${i.ok ? " ok" : ""}"><div class="grow"><b>${n + 1} · ${esc(i.titel)}</b><small class="v2-sub">${esc([i.format, i.laenge, i.ziel].filter(Boolean).join(" · "))}</small>
      ${i.beschreibung ? `<p>${esc(i.beschreibung)}</p>` : ""}${i.hook ? `<small class="v2-sub"><b>Hook:</b> ${esc(i.hook)}</small><br>` : ""}${i.text ? `<small class="v2-sub"><b>Ablauf:</b> ${esc(i.text)}</small><br>` : ""}${i.cta ? `<small class="v2-sub"><b>CTA:</b> ${esc(i.cta)}</small>` : ""}</div>
      ${i.ok ? `<span class="v2-badge ok">übernommen</span>` : `<button class="v2-btn sm" data-act="kz-iv-ueb" data-val="${n}">＋ als Idee</button>`}</div>`).join("")}
    <div class="v2-card-actions"><button class="v2-btn sm" data-act="kz-iv-weg">Vorschlag schließen</button></div><div id="kz-iv-msg" class="v2-msg"></div></div>`;
}
async function kzIv(act, val) {
  const v = KZ.d && KZ.d.kontext.vorgang; if (!v) return;
  if (act === "kz-iv-weg") { KZ.iv = null; return konzeptZeichnen(); }
  if (act === "kz-iv") {
    KZ.iv = { laden: true, v }; konzeptZeichnen();
    const r = await jpost(`/api/crm/konzept-ideen/${encodeURIComponent(v)}`, {});
    if (!KZ.iv || KZ.iv.v !== v) return;
    KZ.iv = r && r.ok !== false ? { ...r, v } : { fehler: (r && r.hinweis) || "Keine Verbindung.", v };
    return konzeptZeichnen();
  }
  if (act === "kz-iv-ueb" && KZ.iv && KZ.iv.ideen) {
    const i = KZ.iv.ideen[Number(val)]; if (!i || i.ok) return;
    const r = await jpost(`/api/crm/konzept/${encodeURIComponent(v)}/idee`, i.idee_felder);
    if (!r || r.ok === false) return kundenMsg("kz-iv-msg", (r && r.hinweis) || "Keine Verbindung.", false);
    i.ok = true;
    return konzeptLaden(KZ.beleg);
  }
}
async function kzBilder(inp) {
  const v = KZ.d.kontext.vorgang, files = [...(inp.files || [])];
  for (const f of files) {
    const r = await fetch(`/api/crm/konzept-bild/${encodeURIComponent(v)}?idee=${encodeURIComponent(inp.dataset.kzBild || "")}`, { method: "POST", body: f, headers: { "X-Dateiname": encodeURIComponent(f.name || "bild.jpg") } });
    const j = await r.json().catch(() => ({})); if (!r.ok || j.ok === false) { alert(j.hinweis || "Upload fehlgeschlagen."); break; }
  }
  return konzeptLaden(KZ.beleg);
}
async function kzAktion(act, id, val, el) {
  const v = KZ.d && KZ.d.kontext.vorgang, post = (teil, body) => jpost(`/api/crm/konzept/${encodeURIComponent(v)}/${teil}`, body);
  let r;
  if (act === "kz-tab") { KZ.tab = val; return konzeptZeichnen(); }
  if (act === "kz-briefing") r = await post("briefing", { felder: Object.fromEntries(KZ.d.felder.briefing.map(([k]) => [k, ($("#kzb-" + k) || {}).value || ""])) });
  else if (act === "kz-idee") r = await post("idee", { titel: $("#kzi-titel").value.trim(), beschreibung: $("#kzi-beschr").value.trim(), format: $("#kzi-format").value.trim(), ziel: $("#kzi-ziel").value.trim() });
  else if (act === "kz-idee-status") r = await post("idee", { id, status: val });
  else if (act === "kz-skript") { const [pos, nr] = val.split("-"); const box = el.closest(".v2-form");
    r = await post("skript", { position: Number(pos), nr: Number(nr), ...Object.fromEntries([...box.querySelectorAll("[data-sk]")].map(i => [i.dataset.sk, i.value])) });
    if (!r || r.ok === false) { const m = box.querySelector("[data-sk-msg]"); if (m) { m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Fehler."; } return; } }
  else if (act === "kz-szene") r = await post("szene", Object.fromEntries([...document.querySelectorAll("#kz-box [data-sz]")].map(i => [i.dataset.sz, i.value.trim()])));
  else if (act === "kz-erledigt") r = await post("erledigt", { id, erledigt: !!val });
  else if (act === "kz-szene-weg") { if (!confirm("Szene entfernen?")) return; r = await post("entfernen", { id }); }
  else if (act === "kz-dreh") r = await post("dreh", { felder: Object.fromEntries(KZ.d.felder.dreh.map(([k]) => [k, ($("#kzd-" + k) || {}).value || ""])) });
  else if (act === "kz-freigabe") { let notiz = "";
    if (val === "aenderung") { notiz = prompt("Was möchte der Kunde geändert haben?", "") || ""; if (!notiz) return; }
    r = await post("freigabe", { status: val, notiz }); }
  else if (act === "kz-senden-form") return kzSendenForm(v);
  else if (act === "kz-senden") return kzSenden(v);
  else if (act === "kz-drehmodus") return drehModus(KZ.beleg);
  if (!r || r.ok === false) return kundenMsg(act === "kz-dreh" ? "kz-msg2" : "kz-msg", (r && r.hinweis) || "Keine Verbindung.", false);
  const offen = act === "kz-skript" ? [...document.querySelectorAll("#kz-box details[open]")].map(x => x.querySelector("summary b").innerText) : [];
  await konzeptLaden(KZ.beleg);
  if (offen.length) document.querySelectorAll("#kz-box details").forEach(x => { if (offen.includes(x.querySelector("summary b").innerText)) x.open = true; });
}
async function kzSendenForm(v) {
  const box = $("#kz-senden-box"), d = await jget(`/api/crm/konzept-versand/${encodeURIComponent(v)}`); if (!box || !d) return;
  box.innerHTML = `<h4>Konzept zur Freigabe senden</h4><div class="v2-form"><div class="v2-kv"><span>Absender</span><b>${esc(d.absender)}</b></div>
    ${empfBaustein("kzs", d)}
    <label class="v2-feld"><small>Betreff *</small><input id="kzs-betreff" class="v2-inp" value="${esc(d.betreff)}"></label>
    <label class="v2-feld"><small>Text *</small><textarea id="kzs-text" class="v2-inp" rows="7">${esc(d.text)}</textarea></label>
    <div class="v2-kv"><span>Anhang</span><a href="/api/crm/konzept-pdf/${encodeURIComponent(v)}?art=kunde" target="_blank" rel="noopener">📎 ${esc(d.pdf)}</a></div>${mailBlock("konzept", v, d)}
    <button class="v2-btn pri" data-act="kz-senden" data-id="${esc(v)}" ${d.google ? "" : "disabled"}>✉️ Jetzt senden</button><div id="kzs-msg" class="v2-msg"></div></div>`;
  box.scrollIntoView({ behavior: "smooth", block: "start" });
}
async function kzSenden(v) {
  const an = $("#kzs-an").value.trim(); if (!an.includes("@")) return kundenMsg("kzs-msg", "Bitte eine gültige Adresse.", false);
  if (!confirm(`Konzept jetzt an ${an} senden?`)) return;
  const r = await jpost(`/api/crm/konzept-versand/${encodeURIComponent(v)}`, { an, betreff: $("#kzs-betreff").value.trim(), text: $("#kzs-text").value.trim(), bestaetigt: true });
  if (!r || !r.ok) return kundenMsg("kzs-msg", (r && r.hinweis) || "Senden fehlgeschlagen.", false);
  await konzeptLaden(KZ.beleg); kundenMsg("kz-msg", `Konzept Version ${r.version} an ${r.an} gesendet und in der Firmenakte abgelegt.`, true);
}
async function konzeptFenster(beleg, tab) {
  openModal("🎬 Konzept · " + beleg, `<div id="kz-box"><div class="v2-empty">Lade…</div></div>`, true);
  KZ.tab = tab || "briefing"; return konzeptLaden(beleg);
}
// Drehmodus: grosse Haken, Skript-Hook darunter -- fuer den Dreh auf dem iPhone
async function drehModus(beleg) {
  const d = await jget(`/api/crm/konzept/${encodeURIComponent(beleg)}`); if (!d) return;
  const m = d.mappe, v = d.kontext.vorgang, sz = m.szenen_liste || [], dr = m.dreh || {};
  openModal(`🎬 Dreh${dr.datum ? " " + datumDe(dr.datum) : ""} · ${v}`, `<div class="v2-dreh">
    <div class="v2-sub">${sz.filter(x => x.erledigt).length}/${sz.length} erledigt</div>
    ${sz.map((x, i) => `<button class="v2-dreh-zeile${x.erledigt ? " ok" : ""}" data-act="dreh-haken" data-id="${esc(x.id)}" data-val="${esc(beleg)}" data-ok="${x.erledigt ? "1" : ""}">
      <span class="v2-dreh-haken">${x.erledigt ? "✓" : ""}</span><span class="grow"><b>${i + 1} · ${esc(x.titel || "")}</b><small>${esc([x.einstellung, x.dauer, x.ort].filter(Boolean).join(" · "))}</small></span>${x.erledigt ? `<small>${esc(String(x.erledigt).slice(11, 16))}</small>` : ""}</button>`).join("")}
    ${dr.ort || dr.ansprechpartner || dr.mitbringen ? `<div class="v2-sub" style="margin-top:12px">${dr.ort ? "📍 " + esc(dr.ort) : ""}${dr.ansprechpartner ? " · " + esc(dr.ansprechpartner) : ""}${dr.telefon ? ` · <a href="tel:${esc(dr.telefon)}">${esc(dr.telefon)}</a>` : ""}${dr.mitbringen ? "<br>🎒 " + esc(dr.mitbringen) : ""}</div>` : ""}
    <div class="v2-card-actions" style="margin-top:12px"><button class="v2-btn" data-act="konzept" data-id="${esc(beleg)}" data-val="dreh">↩ zur Konzept-Mappe</button></div></div>`, true);
}
// VERTRAGSWERK V1/V2: Vorlagen-Bibliothek
const VT_ST = { entwurf: ["Entwurf – anwaltliche Prüfung erforderlich", "wartet"], geprueft: ["geprüft", "ok"], ausser_kraft: ["außer Kraft", "neutral"] };
const vtBadge = (st) => { const [l, c] = VT_ST[st] || [st || "—", "neutral"]; return `<span class="v2-badge ${c}">${esc(l)}</span>`; };
const vtText = (t) => esc(t).replace(/\{([A-Za-zÄÖÜäöüß_]+)\}/g, '<span class="v2-ph">{$1}</span>');
RENDER.vertraege = async function () {
  const d = await jget("/api/crm/vertraege"); const l = (d && d.vorlagen) || [];
  const leer = l.every(x => !x.versionen);
  const pr = await jget("/api/crm/vertraege-pruefung") || {};
  $("#v2-app").innerHTML = secHead("📜 Vertragswerk", leer && darf("finanzen") ? `<button class="v2-btn pri" data-act="vt-entwuerfe">Erste Entwürfe laden</button>` : "")
    + `<div class="v2-msg warn" style="margin-bottom:12px">Die ersten Texte hat Claude Code entworfen – ungeprüft, keine Rechtsberatung; der CLO-Agent wird erst noch ausgebaut. An Kunden geht nur eine Version mit Status „geprüft“ – nach anwaltlicher Prüfung.</div>`
    + (pr.vorhanden ? `<div class="v2-bl-box" style="max-width:900px;margin-bottom:12px"><h4>⚖️ CLO-Prüfung vom ${esc(datumDe(pr.datum))}</h4><div class="v2-sub">Der CLO-Agent hat alle Vorlagen mit seinen Skills und Rechtsquellen geprüft (${esc(pr.modell || "")}). Je Paragraph Ampel, Fundstelle, Risiko und Fragen an die Anwältin – Details in der jeweiligen Vorlage.</div>
      <div class="v2-card-actions" style="margin-top:8px"><a class="v2-btn" href="/api/crm/vertraege-pruefung.pdf" target="_blank" rel="noopener">📄 Prüfbericht für die Anwältin (PDF)</a></div></div>` : "")
    + `<div class="v2-vt-liste">${l.map(x => `<button class="v2-vt-zeile" data-act="vt-detail" data-id="${esc(x.art)}"><span class="grow"><b>${esc(x.name)}</b><small class="v2-sub">${x.versionen ? `Version ${x.aktuell}${x.in_kraft ? ` · in Kraft: v${x.in_kraft}` : " · noch keine geprüfte Version"}` : "noch keine Version"}</small></span>${x.versionen ? vtBadge(x.status) : ""}</button>`).join("")}</div>`;
};
async function vtDetail(art, version, meldung) {
  const d = await jget(`/api/crm/vertraege/${encodeURIComponent(art)}`); const x = d && d.vorlage; if (!x) return;
  if (!x.versionen.length) return openModal(x.name, emptyRow("Noch keine Version – „Erste Entwürfe laden“ auf der Vertragswerk-Seite."), true);
  const pr = await jget("/api/crm/vertraege-pruefung") || {}, prv = (pr.vorlagen || []).find(v => v.art === art);
  const cloSchon = x.versionen.some(v => /CLO-Agent/.test(v.quelle || ""));
  const ver = x.versionen.find(v => v.version === Number(version)) || x.versionen[x.versionen.length - 1];
  const ceo = darf("finanzen");
  const kopf = `<div class="v2-card-actions" style="flex-wrap:wrap">${x.versionen.length > 1 ? `<select class="v2-inp" data-act-change="vt-version" data-id="${esc(art)}" style="width:auto">${x.versionen.map(v => `<option value="${v.version}" ${v.version === ver.version ? "selected" : ""}>Version ${v.version} · ${esc(VT_ST[v.status] ? VT_ST[v.status][0].split(" –")[0] : v.status)}</option>`).join("")}</select>` : ""}
    ${ceo ? `<button class="v2-btn" data-act="vt-neu" data-id="${esc(art)}" data-val="${ver.version}">✎ Neue Version</button>` : ""}
    ${ceo && ver.status !== "geprueft" ? `<button class="v2-btn ok" data-act="vt-pruef-form" data-id="${esc(art)}" data-val="${ver.version}">✓ Als geprüft markieren …</button>` : ""}
    ${ceo && ver.status === "geprueft" ? `<button class="v2-btn" data-act="vt-status" data-id="${esc(art)}" data-val="${ver.version}:ausser_kraft">Außer Kraft setzen</button>` : ""}
    ${x.versionen.length > 1 && ver.version > 1 ? `<button class="v2-btn" data-act="vt-vergleich" data-id="${esc(art)}" data-val="${ver.version - 1}:${ver.version}">⇄ Mit v${ver.version - 1} vergleichen</button>` : ""}</div>`;
  const seite = `<section class="v2-bl-box"><h4>Status</h4><div class="v2-kv"><span>Version ${ver.version}</span>${vtBadge(ver.status)}</div>
      ${ver.pruefer ? `<div class="v2-kv"><span>Geprüft</span><b>${esc(ver.pruefer)} · ${esc(datumDe(ver.datum))}</b></div>` : ""}
      <div class="v2-kv"><span>Quelle</span><b>${esc(ver.quelle || "")}</b></div><div class="v2-kv"><span>In Kraft</span><b>${x.in_kraft ? "Version " + x.in_kraft : "keine"}</b></div></section>
    ${prv ? `<section class="v2-bl-box"><h4>⚖️ CLO-Prüfung</h4><div class="v2-sub">${esc(prv.gesamt)}</div>
      <div class="v2-vt-ampeln">${["rot", "gelb", "gruen"].map(a => `<span class="v2-badge ${a === "rot" ? "err" : a === "gelb" ? "wartet" : "ok"}">${prv.paragraphen.filter(p => p.ampel === a).length} ${a === "gruen" ? "grün" : a}</span>`).join("")}${prv.fehlend.length ? `<span class="v2-badge neutral">${prv.fehlend.length} neu vorgeschlagen</span>` : ""}</div>
      ${prv.paragraphen.filter(p => p.ampel !== "gruen").map(p => `<details class="v2-vt-befund ${p.ampel}"><summary><b>${esc(p.titel)}</b></summary><small><b>Fundstelle:</b> ${esc(p.fundstelle)}<br><b>Risiko:</b> ${esc(p.risiko)}<br><b>Vorschlag:</b> ${esc(p.vorschlag)}${p.frage_anwaeltin ? `<br><b>Frage an die Anwältin:</b> ${esc(p.frage_anwaeltin)}` : ""}</small></details>`).join("")}
      ${prv.fehlend.map(f => `<details class="v2-vt-befund neu"><summary><b>Neu: ${esc(f.titel)}</b></summary><small>${esc(f.begruendung)}</small></details>`).join("")}
      <div class="v2-card-actions" style="margin-top:8px"><a class="v2-btn sm" href="/api/crm/vertraege-pruefung.pdf" target="_blank" rel="noopener">📄 Prüfbericht (PDF)</a>
        ${ceo && !cloSchon ? `<button class="v2-btn sm pri" data-act="vt-clo-version" data-id="${esc(art)}">Überarbeitung als neue Version übernehmen</button>` : cloSchon ? `<small class="v2-sub">Überarbeitung ist als Version angelegt.</small>` : ""}</div></section>` : ""}
    <section class="v2-bl-box"><h4>Platzhalter</h4><div class="v2-sub">${(ver.platzhalter || []).map(p => `<span class="v2-ph">{${esc(p)}}</span>`).join(" ") || "keine"}</div><div class="v2-sub" style="margin-top:6px">Werden beim Vertrag je Auftrag aus den Auftragsdaten gefüllt.</div></section>
    <section class="v2-bl-box"><h4>Verlauf</h4>${(ver.verlauf || []).slice().reverse().map(h => `<div class="v2-kv"><span>${esc(zeit(h.ts))}</span><b>${esc((VT_ST[h.status] || [h.status])[0].split(" –")[0])}${h.notiz ? " · " + esc(h.notiz) : ""}</b></div>`).join("")}</section>`;
  const blatt = `<article class="v2-blatt"><div class="bl-balken"><i></i><i></i></div>${ver.status === "entwurf" ? `<div class="bl-stempel ent">ENTWURF<small>anwaltl. Prüfung erforderlich</small></div>` : ""}
    <div class="bl-art" style="margin-bottom:10px">${esc(ver.titel)}</div>${ver.paragraphen.map(p => `<div class="v2-vt-par"><b>${vtText(p.titel)}</b><p>${vtText(p.text)}</p></div>`).join("")}</article>`;
  openModal(`📜 ${x.name}`, `${meldung ? `<div class="v2-msg ok">${esc(meldung)}</div>` : ""}${kopf}<div id="vt-box"></div>
    <div class="v2-beleg-layout" style="margin-top:10px"><div class="v2-beleg-haupt">${blatt}</div><aside class="v2-beleg-seite">${seite}</aside></div>`, true);
  const sel = document.querySelector("[data-act-change=vt-version]"); if (sel) sel.addEventListener("change", () => vtDetail(art, sel.value));
}
async function vtAktion(act, id, val) {
  if (act === "vt-entwuerfe") { const r = await jpost("/api/crm/vertraege/alle/entwuerfe", {}); if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler."); return RENDER.vertraege(); }
  if (act === "vt-detail") return vtDetail(id);
  if (act === "vt-clo-version") { if (!confirm("Die Überarbeitung des CLO als neue Version (Entwurf) anlegen? Version 1 bleibt erhalten.")) return;
    const r = await jpost(`/api/crm/vertraege/${encodeURIComponent(id)}/clo-version`, {});
    if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler."); return vtDetail(id, r.version, `Version ${r.version} (CLO-Überarbeitung) als Entwurf angelegt.`); }
  if (act === "vt-status") { const [v, st] = val.split(":"); if (!confirm("Version " + v + " außer Kraft setzen?")) return;
    const r = await jpost(`/api/crm/vertraege/${encodeURIComponent(id)}/status`, { version: Number(v), status: st }); return vtDetail(id, v, r && r.ok ? "Gespeichert." : (r && r.hinweis) || "Fehler."); }
  if (act === "vt-pruef-form") { $("#vt-box").innerHTML = `<section class="v2-bl-box" style="margin-top:10px"><h4>Anwaltliche Prüfung eintragen (Version ${esc(val)})</h4><div class="v2-form">
      <div class="v2-an-zeile"><label class="v2-feld"><small>Geprüft von *</small><input id="vtp-pruefer" class="v2-inp" placeholder="Kanzlei / Anwältin"></label><label class="v2-feld"><small>Datum *</small><input id="vtp-datum" class="v2-inp" type="date" value="${heuteIso()}"></label></div>
      <label class="v2-feld"><small>Notiz</small><input id="vtp-notiz" class="v2-inp" placeholder="z. B. Prüfschreiben liegt in der Firmenakte"></label>
      <button class="v2-btn ok" data-act="vt-pruefen" data-id="${esc(id)}" data-val="${esc(val)}">✓ Als geprüft speichern</button><div id="vtp-msg" class="v2-msg"></div></div></section>`; return; }
  if (act === "vt-pruefen") { const r = await jpost(`/api/crm/vertraege/${encodeURIComponent(id)}/status`, { version: Number(val), status: "geprueft", pruefer: $("#vtp-pruefer").value.trim(), datum: $("#vtp-datum").value, notiz: $("#vtp-notiz").value.trim() });
    if (!r || r.ok === false) return kundenMsg("vtp-msg", (r && r.hinweis) || "Fehler.", false); return vtDetail(id, val, "Als geprüft gespeichert – diese Version darf jetzt an Kunden."); }
  if (act === "vt-vergleich") { const [a, b] = val.split(":"); const d = await jget(`/api/crm/vertraege/${encodeURIComponent(id)}?a=${a}&b=${b}`);
    $("#vt-box").innerHTML = `<section class="v2-bl-box" style="margin-top:10px"><h4>Vergleich v${esc(a)} → v${esc(b)}</h4>${((d && d.vergleich) || []).filter(x => x.art !== "gleich").map(x => `<div class="v2-vt-diff ${x.art}"><b>${esc(x.titel)}</b> <span class="v2-badge ${x.art === "neu" ? "ok" : x.art === "entfernt" ? "err" : "wartet"}">${esc(x.art)}</span>${x.alt ? `<p class="alt">${esc(x.alt)}</p>` : ""}${x.neu ? `<p class="neu">${esc(x.neu)}</p>` : ""}</div>`).join("") || `<div class="v2-sub">Keine Unterschiede.</div>`}</section>`; return; }
  if (act === "vt-neu") { const d = await jget(`/api/crm/vertraege/${encodeURIComponent(id)}`); const ver = d.vorlage.versionen.find(v => v.version === Number(val));
    $("#vt-box").innerHTML = `<section class="v2-bl-box" style="margin-top:10px"><h4>Neue Version (auf Basis von v${esc(val)})</h4><div class="v2-form" id="vt-edit">
      <label class="v2-feld"><small>Titel</small><input id="vte-titel" class="v2-inp" value="${esc(ver.titel)}"></label>
      ${ver.paragraphen.map(p => vtParFeld(p)).join("")}
      <div class="v2-card-actions"><button class="v2-btn" data-act="vt-par-neu">+ Paragraph</button><button class="v2-btn pri" data-act="vt-speichern" data-id="${esc(id)}">Als neue Version speichern (Entwurf)</button></div><div id="vte-msg" class="v2-msg"></div></div></section>`;
    $("#vt-box").scrollIntoView({ behavior: "smooth" }); return; }
  if (act === "vt-par-neu") { $("#vt-edit .v2-card-actions").insertAdjacentHTML("beforebegin", vtParFeld({ titel: "", text: "" })); return; }
  if (act === "vt-par-weg") { const z = document.activeElement && document.activeElement.closest(".v2-vt-feld"); if (z) z.remove(); return; }
  if (act === "vt-speichern") { const par = [...document.querySelectorAll("#vt-edit .v2-vt-feld")].map(z => ({ titel: z.querySelector("input").value.trim(), text: z.querySelector("textarea").value.trim() }));
    const r = await jpost(`/api/crm/vertraege/${encodeURIComponent(id)}/version`, { titel: $("#vte-titel").value.trim(), paragraphen: par });
    if (!r || r.ok === false) return kundenMsg("vte-msg", (r && r.hinweis) || "Fehler.", false); return vtDetail(id, r.version, `Version ${r.version} als Entwurf gespeichert.`); }
}
const vtParFeld = (p) => `<div class="v2-vt-feld"><div class="v2-an-zeile"><input class="v2-inp" value="${esc(p.titel)}" placeholder="§ … Titel"><button class="v2-btn sm" data-act="vt-par-weg" title="Paragraph entfernen">✕</button></div><textarea class="v2-inp" rows="4">${esc(p.text)}</textarea></div>`;
// DIGITALER_BELEG D3: Mahnung als eigenes Belegblatt (Forderungsaufstellung wie im PDF)
async function maDetail(nr, meldung, fehler) {
  openModal(nr, `<div class="v2-empty">Lade…</div>`, true);
  const d = await jget(`/api/finanzen/mahnungen/${encodeURIComponent(nr)}`);
  const m = d && d.mahnung; if (!m) return openModal(nr, emptyRow("Mahnung nicht gefunden."), true);
  const r = d.rechnung || {};
  let aktionen = (m.pdf ? `<a class="v2-btn" href="/api/finanzen/mahnungen/${encodeURIComponent(nr)}/pdf" target="_blank" rel="noopener">📄 ${m.alt ? "Original-PDF" : "PDF"}</a>` : "")
    + `<button class="v2-btn" data-act="bv-oeffnen" data-id="${esc(nr)}">🔗 Belegverfolgung</button><button class="v2-btn" data-act="re-detail" data-id="${esc(m.rechnung)}">↩ Rechnung ${esc(m.rechnung)}</button>`;
  if (!m.versendet_am) aktionen += `<button class="v2-btn pri" data-act="ma-senden" data-id="${esc(nr)}">✉️ Senden …</button>`;
  else if (!m.alt) aktionen += `<button class="v2-btn" data-act="ma-senden" data-id="${esc(nr)}" data-val="erneut" title="Gleiche Mahnung noch einmal schicken">✉️ Erneut senden …</button>`;
  const status = `<div class="v2-kv"><span>${m.stufe === 0 ? "Zahlungserinnerung" : "Mahnung"}</span><b>${m.versendet_am ? (m.alt ? "vor LUNA verschickt" : "✉️ gesendet " + esc(zeit(m.versendet_am)) + ((m.mail || {}).an ? " an " + esc(m.mail.an) : "")) : "noch nicht gesendet"}</b></div>
    ${(m.erneut || []).map(x => `<div class="v2-kv"><span>Erneut gesendet</span><b>${esc(zeit(x.ts))}${x.an ? " an " + esc(x.an) : ""}${x.kanal === "mail-programm" ? " (Mail-Programm)" : ""}</b></div>`).join("")}
    <div class="v2-kv"><span>Frist</span><b>${esc(datumDe(m.frist))}</b></div>
    <div class="v2-kv"><span>Rechnung</span><b><a href="#" data-act="re-detail" data-id="${esc(m.rechnung)}">${esc(m.rechnung)}</a> · ${esc((RE_STATUS[r.status] || [r.status || ""])[0])}</b></div>
    ${r.summe_cent != null ? `<div class="v2-kv"><span>Bezahlt / Rechnung</span><b>${cent2eur(r.bezahlt_cent || 0)} / ${cent2eur(r.summe_cent)}</b></div>` : ""}`;
  openModal(`${nr} · ${d.firma.name || ""}`, `${meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}" style="white-space:pre-wrap">${esc(meldung)}</div>` : ""}
    ${belegAnsicht({ aktionen, haupt: `<div id="re-aktion-box"></div>${d.blatt ? belegBlatt(d.blatt, { original: m.alt && m.pdf ? `/api/finanzen/mahnungen/${encodeURIComponent(nr)}/pdf` : "" }) : emptyRow("Ansicht nicht verfügbar.")}`,
      seite: blBox("Status", status) + `<section class="v2-bl-box" id="bv-mini"></section>` })}`, true);
  bvMini(nr);
}
// DIGITALER_BELEG D1-D3 (Variante A): jeder Beleg als Belegblatt -- Inhalte kommen vom Server (`blatt`, wie im PDF)
const BL_STEMPEL = { gelb: "offen", gruen: "bez", rot: "sto", grau: "ent", blau: "ges" };
function belegBlatt(b, extra = {}) {
  if (!b) return "";
  const eur = (c) => c == null ? "" : cent2eur(c);
  const posten = (b.gruppen || []).map(g => (g.name ? `<tr class="bl-gruppe"><td colspan="5">${esc(g.name)}</td></tr>` : "")
    + g.posten.map(p => `<tr><td class="bl-nr">${p.nr}</td><td class="bl-leistung"><b>${esc(p.beschreibung)}</b>${p.detail ? `<small>${esc(p.detail)}</small>` : ""}</td>
      <td class="bl-r bl-menge">${esc([p.menge ? String(p.menge).replace(".", ",") : "", p.einheit].filter(Boolean).join(" "))}<span class="bl-mal">${p.menge ? " × " : ""}${esc(p.einzel_text) || eur(p.einzel_cent)}</span></td>
      <td class="bl-r bl-einzel">${esc(p.einzel_text) || eur(p.einzel_cent)}</td><td class="bl-r bl-gesamt">${esc(p.gesamt_text) || eur(p.gesamt_cent)}</td></tr>`).join("")).join("");
  const st = b.stempel ? `<div class="bl-stempel ${BL_STEMPEL[b.stempel.art] || "ent"}">${esc(b.stempel.text)}${b.stempel.unter ? `<small>${esc(b.stempel.unter)}</small>` : ""}</div>` : "";
  const k = b.kalkulation;
  return `<article class="v2-blatt">
    <div class="bl-balken"><i></i><i></i></div>${st}
    <div class="bl-kopf"><div class="bl-anschrift"><div class="bl-absender">${esc(b.absender)}</div>${(b.empfaenger || []).map((z, i) => i ? `<div>${esc(z)}</div>` : `<div><b>${esc(z)}</b></div>`).join("")}</div>
      <div class="bl-meta"><div class="bl-art">${esc(b.art)}</div>${b.titel ? `<div class="bl-titel">${esc(b.titel)}</div>` : ""}
        <dl>${(b.infos || []).map(([l, w]) => `<dt>${esc(l)}</dt><dd>${esc(w)}</dd>`).join("")}</dl></div></div>
    ${b.anrede || b.einleitung ? `<div class="bl-text">${b.anrede ? `<b>${esc(b.anrede)}</b><br>` : ""}${esc(b.einleitung).replace(/\n/g, "<br>")}</div>` : ""}
    ${k ? `<div class="bl-kalk"><b>${esc(k.titel)}</b>${(k.absaetze || []).map(x => `<p>${esc(x)}</p>`).join("")}${k.beispiel ? `<p><i>${esc(k.beispiel)}</i></p>` : ""}</div>` : ""}
    <table class="bl-pos"><thead><tr><th class="bl-nr">#</th><th>Leistung</th><th class="bl-r">Menge</th><th class="bl-r">Einzelpreis</th><th class="bl-r">Gesamt</th></tr></thead><tbody>${posten}</tbody></table>
    <div class="bl-summen">${(b.summen || []).map(([n, c]) => `<div><span>${esc(n)}</span><span>${c < 0 ? "−" + eur(-c) : eur(c)}</span></div>`).join("")}
      <div class="bl-ges"><span>${esc(b.gesamt.text)}</span><span>${eur(b.gesamt.cent)}</span></div></div>
    ${(b.hinweise || []).length ? `<div class="bl-hinweis">${b.hinweise.map(h => `<div>${esc(h)}</div>`).join("")}</div>` : ""}
    ${(b.praesentation || {}).url ? `<a class="bl-praes" href="${esc(b.praesentation.url)}" target="_blank" rel="noopener">▶ ${esc(b.praesentation.text || "Präsentation")}<small>${esc(b.praesentation.url)}</small></a>` : ""}
    ${b.schluss ? `<div class="bl-text">${esc(b.schluss).replace(/\n/g, "<br>")}</div>` : ""}
    <div class="bl-fuss">${esc((b.fuss || []).join(" · "))}${b.anlage ? ` · 📎 Anlage: ${esc(b.anlage)}` : ""}${extra.original ? ` · <a href="${esc(extra.original)}" target="_blank" rel="noopener">📄 Original-PDF</a>` : ""}</div>
  </article>`;
}
// Variante A: Rechner Blatt links + Seitenleiste rechts; iPhone/iPad Blatt volle Breite, Aktionsleiste unten, Reiter beim Auftrag
function belegAnsicht({ aktionen, haupt, seite, unten = "", reiter = null }) {
  return `<div class="v2-beleg" data-tab="beleg">
    ${reiter ? `<div class="v2-beleg-reiter">${reiter.map(([k, t]) => `<button class="${k === "beleg" ? "on" : ""}" data-act="bl-reiter" data-val="${k}">${t}</button>`).join("")}</div>` : ""}
    <div class="v2-card-actions v2-beleg-aktionen">${aktionen}</div>
    <div class="v2-beleg-layout"><div class="v2-beleg-haupt" data-tabteil="beleg">${haupt}</div><aside class="v2-beleg-seite" data-tabteil="beleg">${seite}</aside></div>
    ${unten}</div>`;
}
const blBox = (titel, inhalt, id = "") => inhalt || id ? `<section class="v2-bl-box"${id ? ` id="${id}"` : ""}>${titel ? `<h4>${titel}</h4>` : ""}${inhalt || ""}</section>` : "";
async function bvMini(nr) {
  const box = $("#bv-mini"); if (!box) return;
  const d = await jget(`/api/crm/belege/${encodeURIComponent(nr)}/verfolgung`);
  const k = ((d && d.knoten) || []).filter(x => x.gross);
  if (k.length < 2) { box.remove(); return; }
  box.innerHTML = `<h4>🔗 Belegverfolgung</h4><div class="bl-mini">${k.map(x => x.id === d.start
      ? `<span class="akt">${esc(x.nummer || x.art_text)} · dieser Beleg</span>`
      : `<a href="#" data-act="${esc((x.oeffnen || {}).act || "bv-oeffnen")}" data-id="${esc((x.oeffnen || {}).id || x.id)}">${esc(x.nummer === "Entwurf" ? "Entwurf" : x.nummer)} · ${esc(x.art_text)}${x.status && ["storniert", "bezahlt", "storno"].includes(x.status) ? " · " + esc(x.status) : ""}</a>`).join("")}</div>
    <button class="v2-btn sm" data-act="bv-oeffnen" data-id="${esc(nr)}">Zeitstrahl öffnen</button>`;
}
// BELEGVERFOLGUNG B2: verbundene Belege als Zeitstrahl (Rechner waagerecht, iPad/iPhone senkrecht), Klick oeffnet
const BV_ICON = { angebot: "📝", auftrag: "📋", entwurf: "✎", vorkasse: "💶", rechnung: "🧾", schlussrechnung: "🧾", teilrechnung: "🧾", storno: "↩️", zahlung: "💰", mahnung: "⚠️", mahnverfahren: "⚖️", lieferung: "📦", bericht: "📊", dokument: "📎" };
const BV_EIN = { "beauftragt": "aus", "Vorkasse": "zu", "berechnet": "zu", "storniert durch": "storniert", "ersetzt durch": "ersetzt", "abgezogen in": "zieht ab:", "bezahlt": "für", "gemahnt": "zu", "Mahnverfahren": "zu", "geliefert": "zu", "Bericht gesendet": "zu", "Dokument": "zu" };
const BV_AUS = { "storniert durch": "storniert durch", "ersetzt durch": "ersetzt durch", "abgezogen in": "abgezogen in" };
async function belegVerfolgung(kennung) {
  openModal("🔗 Belegverfolgung · " + kennung, `<div class="v2-empty">Lade…</div>`, true);
  const d = await jget(`/api/crm/belege/${encodeURIComponent(kennung)}/verfolgung`);
  if (!d || !d.knoten) return openModal("🔗 Belegverfolgung · " + kennung, emptyRow("Belegverfolgung nicht verfügbar."), true);
  const nr = Object.fromEntries(d.knoten.map(k => [k.id, k.nummer]));
  const karte = (k, i) => {
    const ein = d.kanten.filter(e => e.nach === k.id).map(e => `${BV_EIN[e.text] || e.text} ${esc(nr[e.von] || e.von)}`);
    const aus = d.kanten.filter(e => e.von === k.id && BV_AUS[e.text]).map(e => `${BV_AUS[e.text]} ${esc(nr[e.nach] || e.nach)}`);
    const o = k.oeffnen || {}, akt = i === d.position;
    const inhalt = `<span class="bv-art">${BV_ICON[k.art] || "•"} ${esc(k.art_text)}</span><b>${esc(k.nummer)}</b>
      <small>${esc(datumDe(k.datum))}${k.betrag_cent != null ? " · " + cent2eur(k.betrag_cent) : ""}</small>
      ${k.titel ? `<small class="bv-titel">${esc(k.titel)}</small>` : ""}${k.status ? `<small class="bv-status">${esc({ storniert: "storniert", bezahlt: "bezahlt", offen: "offen", storno: "Storno", entwurf: "Entwurf", erledigt: "geliefert", beauftragt: "beauftragt", abgeschlossen: "✓ abgeschlossen", angenommen: "angenommen", versendet: "versendet", abgelehnt: "abgelehnt", gesendet: "gesendet" }[k.status] || k.status)}</small>` : ""}
      ${[...ein, ...aus].map(t => `<small class="bv-bez">${t}</small>`).join("")}`;
    const kl = `bv-knoten${k.gross ? "" : " klein"}${akt ? " aktuell" : ""}`;
    return akt ? `<div class="${kl}" id="bv-aktuell">${inhalt}<small class="bv-hier">● dieser Beleg</small></div>`
      : o.act ? `<button class="${kl}" data-act="${esc(o.act)}" data-id="${esc(o.id)}">${inhalt}</button>`
      : `<a class="${kl}" href="${esc(o.url || "#")}" target="_blank" rel="noopener">${inhalt}</a>`;
  };
  openModal("🔗 Belegverfolgung · " + kennung, `<div class="v2-sub" style="margin-bottom:8px">${d.vorher} früher · ${d.nachher} später – Klick öffnet den Beleg.</div>
    <div class="v2-bv"><div class="bv-spur">${d.knoten.map(karte).join("")}</div></div>`, true);
  const spur = $(".v2-bv .bv-spur"); if (spur) { bvLinie(spur); try { new ResizeObserver(() => bvLinie(spur)).observe(spur); } catch { } }
  requestAnimationFrame(() => { const a = $("#bv-aktuell"); if (a) a.scrollIntoView({ block: "center", inline: "center" }); });
}
// Spur am Rechner: Linie je Zeile, am Zeilenende ein Bogen nach rechts unten und zurueck zum Anfang der naechsten Zeile
function bvLinie(spur) {
  let svg = spur.querySelector(":scope > svg.bv-linie");
  if (innerWidth < 900) { if (svg) svg.remove(); return; }
  const karten = [...spur.querySelectorAll(":scope > .bv-knoten")]; if (!karten.length) return;
  const zeilen = [];
  karten.forEach(k => { const t = k.offsetTop, z = zeilen.find(r => Math.abs(r.top - t) < 4);
    z ? z.k.push(k) : zeilen.push({ top: t, k: [k] }); });
  const W = spur.clientWidth, R = 14, xl = 8, xr = W - 8, mitte = k => k.offsetLeft + k.offsetWidth / 2;
  let d = "";
  zeilen.forEach((z, i) => {
    const y = z.top - 13, x1 = mitte(z.k[0]), x2 = mitte(z.k[z.k.length - 1]);
    d += i ? ` L ${x1} ${y}` : `M ${x1} ${y}`;
    d += ` L ${x2} ${y}`;
    const n = zeilen[i + 1]; if (!n) return;
    const unten = Math.max(...z.k.map(k => k.offsetTop + k.offsetHeight)), yn = n.top - 13, ym = (unten + yn) / 2;
    d += ` L ${xr - R} ${y} Q ${xr} ${y} ${xr} ${y + R} L ${xr} ${ym - R} Q ${xr} ${ym} ${xr - R} ${ym}`
      + ` L ${xl + R} ${ym} Q ${xl} ${ym} ${xl} ${ym + R} L ${xl} ${yn - R} Q ${xl} ${yn} ${xl + R} ${yn}`;
  });
  if (!svg) { svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"); svg.setAttribute("class", "bv-linie"); svg.setAttribute("aria-hidden", "true"); spur.prepend(svg); }
  svg.setAttribute("width", W); svg.setAttribute("height", spur.scrollHeight); svg.innerHTML = `<path d="${d}"/>`;
}
// PROJEKTBERICHT P3: Bericht je Auftrag (Fazit-Vorschlag, Stunden/km per Haken, Versand nach Klick, Akte)
async function abBericht(nr) {
  const box = $("#ab-bericht-box"); if (!box) return;
  const d = await jget(`/api/crm/auftraege/${encodeURIComponent(nr)}/bericht`); if (!d) { box.innerHTML = ""; return; }
  const ab = d.abschluss || {}, e = d.entwurf || {}, b = d.berichte || [];
  const schritt = (ok, t) => `<span class="v2-ab-schritt${ok ? " ok" : ""}">${ok ? "✓" : "○"} ${esc(t)}</span>`;
  const gesendet = b.map((x, i) => `<div class="v2-list-row"><span>📎</span><div class="grow"><b><a href="/api/crm/auftraege/${encodeURIComponent(nr)}/bericht/pdf?archiv=${i + 1}" target="_blank" rel="noopener">Projektbericht${x.version > 1 ? " (Version " + x.version + ")" : ""}</a></b><small>gesendet an ${esc(x.an || "")} · ${esc(zeit(x.ts))} · liegt in der Firmenakte</small></div></div>`).join("");
  const offen = !d.abgeschlossen;
  box.innerHTML = `<h3>📝 Projektbericht &amp; Abschluss</h3>
    <div class="v2-ab-schritte">${schritt(ab.geliefert, "Geliefert")}${schritt(ab.bericht, ab.bericht === "entfaellt" ? "Kein Bericht nötig" : "Bericht versendet")}${schritt(ab.bezahlt, "Rechnung bezahlt")}${d.abgeschlossen ? `<span class="v2-badge ok">✓ Abgeschlossen</span>` : ""}</div>
    ${d.entfaellt ? `<div class="v2-sub">Kein Bericht nötig: ${esc(d.entfaellt)}</div>` : ""}${gesendet}
    ${(d.daten.fehlen || []).length ? `<div class="v2-msg warn">Noch ohne Zahlen: ${esc(d.daten.fehlen.join(", "))}</div>` : ""}
    <details class="v2-pz" ${b.length || !offen ? "" : "open"}><summary><b>${b.length ? "Neue Version erstellen" : "Bericht erstellen"}</b> <small class="v2-sub">Vorschau prüfen, dann senden</small></summary>
    <div class="v2-form">
      ${d.fazit_veraltet ? `<div class="v2-msg warn">Das gespeicherte Fazit ist ein älterer Vorschlag und passt nicht mehr zu den aktuellen Zahlen. <button class="v2-btn" data-act="ber-vorschlag" data-id="${esc(nr)}">Aktuellen Vorschlag übernehmen</button></div>` : ""}
      <label class="v2-feld"><small>Fazit (LUNA schlägt es aus den Zahlen vor – anpassen)</small><textarea id="ber-fazit" class="v2-inp" rows="6" maxlength="3000">${esc(e.fazit != null && e.fazit !== "" ? e.fazit : d.fazit_vorschlag)}</textarea></label>
      ${d.zeiten ? `<div class="v2-ab-haken"><label><input type="checkbox" id="ber-std" ${e.stunden ? "checked" : ""}> Stunden im Bericht zeigen</label><label><input type="checkbox" id="ber-km" ${e.km ? "checked" : ""}> km zeigen</label></div>` : ""}
      <div class="v2-card-actions"><button class="v2-btn" data-act="ber-vorschau" data-id="${esc(nr)}">💾 Speichern &amp; 📄 Vorschau</button><button class="v2-btn pri" data-act="ber-senden-form" data-id="${esc(nr)}">✉️ Senden …</button>${!b.length && !d.entfaellt ? `<button class="v2-btn" data-act="ber-entfaellt" data-id="${esc(nr)}" title="z. B. reiner Dreh ohne Postings">Kein Bericht nötig …</button>` : ""}</div>
      <div id="ber-msg" class="v2-msg"></div><div id="ber-senden-box"></div></div></details>
    ${b.length ? `<div class="v2-card-actions" style="margin-top:8px"><button class="v2-btn" data-act="ber-stimme" data-id="${esc(nr)}" title="Nur ein Entwurf in Gmail – du sendest selbst">💬 Kundenstimme erbitten (Entwurf) …</button></div><div id="ber-msg2" class="v2-msg"></div>` : ""}`;
}
async function berSpeichern(nr) {
  const r = await jpost(`/api/crm/auftraege/${encodeURIComponent(nr)}/bericht`, { fazit: $("#ber-fazit").value, stunden: !!($("#ber-std") || {}).checked, km: !!($("#ber-km") || {}).checked });
  if (!r || r.ok === false) { kundenMsg("ber-msg", (r && r.hinweis) || "Keine Verbindung.", false); return false; }
  return true;
}
async function berSendenForm(nr) {
  if (!(await berSpeichern(nr))) return;
  const box = $("#ber-senden-box"), v = await jget(`/api/crm/auftraege/${encodeURIComponent(nr)}/bericht/versandvorschau`);
  if (!box || !v) return;
  box.innerHTML = `<h3>Bericht senden</h3>${(v.fehlen || []).length ? `<div class="v2-msg warn">Ohne Zahlen: ${esc(v.fehlen.join(", "))} – trotzdem senden?</div>` : ""}
    <div class="v2-kv"><span>Absender</span><b>${esc(v.absender)}</b></div>
    ${empfBaustein("ber", v)}
    <label class="v2-feld"><small>Betreff *</small><input id="ber-betreff" value="${esc(v.betreff)}"></label>
    <label class="v2-feld"><small>Text *</small><textarea id="ber-text" class="v2-inp" rows="8">${esc(v.text)}</textarea></label>
    <div class="v2-kv"><span>Anhang</span><a href="/api/crm/auftraege/${encodeURIComponent(nr)}/bericht/pdf" target="_blank" rel="noopener">📎 ${esc(v.pdf)}</a></div>${mailBlock("bericht", nr, v)}
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ber-senden" data-id="${esc(nr)}" ${sendSperre(v)}>✉️ Jetzt senden</button></div><div id="bers-msg" class="v2-msg"></div>`;
  box.scrollIntoView({ behavior: "smooth", block: "start" });
}
async function berSenden(nr) {
  const an = $("#ber-an").value.trim();
  if (!an || !an.includes("@")) return kundenMsg("bers-msg", "Bitte eine gültige Empfänger-Adresse eintragen.", false);
  if (!confirm(`Projektbericht ${nr} jetzt an ${an} senden?`)) return;
  const r = await jpost(`/api/crm/auftraege/${encodeURIComponent(nr)}/bericht/senden`, { an, betreff: $("#ber-betreff").value.trim(), text: $("#ber-text").value.trim(), bestaetigt: true });
  if (!r || !r.ok) return kundenMsg("bers-msg", (r && r.hinweis) || "Senden fehlgeschlagen.", false);
  glockeAktualisieren();
  return abDetail(nr, `Projektbericht an ${r.an} gesendet und in der Firmenakte abgelegt.`);
}
// Etappe 30: Lieferungen -- Dateien (in 8-MB-Stuecken, auch grosse Videos vom iPhone) und Links je Auftrag
function lfAnzeige(x, mitEntfernen) {
  const dateien = (x.dateien || []).map((f, i) => { const src = `/api/crm/lieferungen/${encodeURIComponent(x.id)}/datei/${i}`;
    const gr = f.groesse > 1048576 ? (f.groesse / 1048576).toFixed(1).replace(".", ",") + " MB" : Math.max(1, Math.round((f.groesse || 0) / 1024)) + " KB";
    return String(f.mime || "").startsWith("video/") ? `<div class="v2-lf-datei"><video src="${src}" controls playsinline preload="metadata"></video><small><a href="${src}" target="_blank" rel="noopener">${esc(f.name)}</a> · ${gr}</small></div>`
      : String(f.mime || "").startsWith("image/") ? `<div class="v2-lf-datei"><a href="${src}" target="_blank" rel="noopener"><img src="${src}" alt="${esc(f.name)}" loading="lazy"></a><small>${esc(f.name)} · ${gr}</small></div>`
      : `<div class="v2-lf-datei"><a href="${src}" target="_blank" rel="noopener">📄 ${esc(f.name)}</a><small>${gr}</small></div>`; }).join("");
  const links = (x.links || []).map(u => `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">🔗 ${esc(u.replace(/^https?:\/\//, "").slice(0, 60))}</a>`).join("<br>");
  return `<div class="v2-lf"><div class="v2-lf-kopf"><b>📦 ${esc(x.titel)}</b><small>${esc(datumDe(x.datum))}${x.auftrag ? " · " + esc(x.auftrag) : ""}${x.notiz ? " · " + esc(x.notiz) : ""}</small>
    ${mitEntfernen && (x.dateien || []).length ? `<button class="v2-btn sm" data-act="lf-ordner" data-id="${esc(x.id)}" data-val="${esc(x.auftrag)}" title="Dateien in einen Kundenordner übernehmen (zum Freigeben)">🗂️ In Kundenordner</button>` : ""}
    ${mitEntfernen ? `<button class="v2-btn sm" data-act="lf-entfernen" data-id="${esc(x.id)}" data-val="${esc(x.auftrag)}" title="Falsch angelegt? Entfernt die Lieferung samt Dateien">✕</button>` : ""}</div>
    ${links ? `<div class="v2-lf-links">${links}</div>` : ""}${dateien ? `<div class="v2-lf-dateien">${dateien}</div>` : ""}</div>`;
}
function lfFormular(nr, geliefert) {
  return `<div class="v2-form v2-lf-form">
    ${geliefert ? `<label class="v2-feld"><small>Geliefert am *</small><input id="lf-datum-st" type="date" value="${heuteIso()}"></label><small class="v2-sub">Optional gleich die Lieferung dazu – oder später unter „Lieferungen“.</small>` : ""}
    <label class="v2-feld"><small>Titel der Lieferung${geliefert ? "" : " *"}</small><input id="lf-titel" class="v2-inp" placeholder="z. B. Reel Herbstkampagne, finale Version"></label>
    <label class="v2-feld"><small>Links (je Zeile einer, z. B. Instagram-Post, Drive, WeTransfer)</small><textarea id="lf-links" rows="2" class="v2-inp" placeholder="https://… (Post, Drive, WeTransfer)"></textarea></label>
    <label class="v2-feld"><small>Dateien (Videos, Bilder, PDF, ZIP – auch mehrere, bis 4 GB je Datei)</small><input id="lf-dateien" type="file" multiple accept="video/*,image/*,.pdf,.zip"></label>
    <label class="v2-feld"><small>Notiz</small><input id="lf-notiz" class="v2-inp" maxlength="500"></label>
    <div id="lf-fortschritt" class="v2-sub"></div>
    <button class="v2-btn ${geliefert ? "ok" : "pri"}" data-act="${geliefert ? "ab-geliefert" : "lf-speichern"}" data-id="${esc(nr)}">${geliefert ? "📦 Als geliefert markieren" : "Lieferung speichern"}</button><div id="lf-msg" class="v2-msg"></div></div>`;
}
async function abLieferungen(nr) {
  const box = $("#ab-lief-box"); if (!box) return;
  const d = await jget(`/api/crm/auftraege/${encodeURIComponent(nr)}/lieferungen`);
  const l = (d && d.lieferungen) || [];
  box.innerHTML = (l.length ? l.map(x => lfAnzeige(x, true)).join("") : `<div class="v2-sub">Noch nichts geliefert. Hier legst du ab, was an den Kunden ging – Dateien und/oder Links.</div>`)
    + `<details style="margin-top:8px"><summary><small>+ Lieferung hinzufügen</small></summary>${lfFormular(nr, false)}</details>`;
}
async function lfHochladen(lid, file, melde, basis = "lieferungen") {
  const uid = (Date.now().toString(36) + Math.random().toString(36).slice(2, 12)).replace(/[^a-z0-9]/g, "");
  const ST = 8 * 1024 * 1024, teile = Math.max(1, Math.ceil(file.size / ST));
  for (let i = 0; i < teile; i++) {
    let ok = false, hinweis = "";
    for (let versuch = 0; versuch < 3 && !ok; versuch++) {
      try { const r = await fetch(`/api/crm/${basis}/upload/${uid}/${i}`, { method: "PUT", body: file.slice(i * ST, (i + 1) * ST) });
        const j = await r.json(); ok = r.ok && j.ok !== false; hinweis = j.hinweis || ""; } catch (e) { hinweis = "Netzwerk"; }
    }
    if (!ok) throw new Error(`${file.name}: Upload abgebrochen bei ${Math.round(i / teile * 100)} % (${hinweis})`);
    melde(`${file.name}: ${Math.round((i + 1) / teile * 100)} %`);
  }
  const r = await jpost(`/api/crm/${basis}/${encodeURIComponent(lid)}/fertig`, { upload_id: uid, name: file.name, groesse: file.size });
  if (!r || r.ok === false) throw new Error((r && r.hinweis) || `${file.name}: Abschluss fehlgeschlagen`);
}
// Lieferung anlegen + Dateien hochladen; `pflicht` = Titel zwingend (beim reinen „Lieferung hinzufuegen“)
async function lfSpeichern(nr, pflicht) {
  const titel = ($("#lf-titel") || {}).value.trim(), links = ($("#lf-links") || {}).value.trim(), files = [...((($("#lf-dateien") || {}).files) || [])];
  const fort = $("#lf-fortschritt"), melde = (t) => { if (fort) fort.textContent = t; };
  if (!titel && !links && !files.length) { if (pflicht) throw new Error("Bitte Titel und Dateien oder Links angeben."); return null; }
  if (!titel) throw new Error("Bitte einen Titel für die Lieferung angeben.");
  const r = await jpost(`/api/crm/auftraege/${encodeURIComponent(nr)}/lieferungen`, { titel, links, notiz: ($("#lf-notiz") || {}).value || "", datum: ($("#lf-datum-st") || {}).value || "" });
  if (!r || r.ok === false) throw new Error((r && r.hinweis) || "Lieferung konnte nicht angelegt werden.");
  for (const f of files) await lfHochladen(r.id, f, melde);
  melde(files.length ? `${files.length} Datei(en) hochgeladen.` : "");
  return r;
}
// Etappe 25: Zeiten & Nachkalkulation -- NUR INTERN (nie im PDF, nie beim Kunden); Arbeitszeit ist kalkulatorisch, keine Buchung
async function abZeitLaden(nr) {
  const box = $("#ab-zeit-box"); if (!box) return;
  const d = await jget(`/api/finanzen/zeit?auftrag=${encodeURIComponent(nr)}`);
  if (!d) { box.innerHTML = ""; return; }
  const nk = d.nachkalkulation || {}, e = d.einstellungen || {}, lauf = d.laufend;
  const sz = d.stundenzettel || { eintraege: [], tage: [], summe: {} };   // PROJEKTZEITEN Z1: Stundenzettel wie Positionen
  const tagSumme = Object.fromEntries((sz.tage || []).map(t => [t.datum, t]));
  let zeilen = "", letzterTag = "";
  (sz.eintraege || []).forEach((x, i, alle) => {
    zeilen += `<tr><td class="zt-datum" data-tag="${esc(datumDe(x.datum))}">${x.datum !== letzterTag ? `<b>${esc(datumDe(x.datum))}</b>` : ""}</td><td class="zt-ein">${esc(x.von)}</td><td class="zt-aus">${esc(x.bis)}</td><td class="num zt-pause">${x.pause_min ? esc(String(x.pause_min)) + " min" : ""}</td>
      <td class="num zt-dauer"><b>${esc(dauerTxt(x.minuten))}</b></td><td>${esc(x.taetigkeit || "")}${x.notiz ? `<br><small class="v2-sub">${esc(x.notiz)}</small>` : ""}${x.korrigiert ? ` <small class="v2-sub" title="korrigiert">✎</small>` : ""}${x.abgerechnet ? ` <span class="v2-badge ok">${esc(x.abgerechnet)}</span>` : ""}</td>
      <td class="num">${x.km ? esc(String(x.km)) + " km" : ""}</td>
      <td class="v2-zt-akt">${x.abgerechnet ? "" : `<button class="v2-btn sm" data-act="zt-korr-form" data-id="${esc(x.id)}" data-val="${esc(nr)}" title="Ein/Aus/Pause/Tätigkeit korrigieren">✎</button>`}<button class="v2-btn sm" data-act="zeit-km" data-id="${esc(x.id)}" data-val="${esc(nr)}" title="Kilometer Hin + Rück">🚗</button>${x.abgerechnet ? "" : `<button class="v2-btn sm" data-act="zeit-storno" data-id="${esc(x.id)}" data-val="${esc(nr)}" title="Eintrag stornieren">↶</button>`}</td></tr>`;
    letzterTag = x.datum;
    const naechster = alle[i + 1];
    if (!naechster || naechster.datum !== x.datum) { const t = tagSumme[x.datum] || {};
      if (alle.filter(y => y.datum === x.datum).length > 1) zeilen += `<tr class="v2-zt-tag"><td colspan="4"><small>Summe ${esc(datumDe(x.datum))}</small></td><td class="num"><b>${esc(dauerTxt(t.minuten || 0))}</b></td><td></td><td class="num">${t.km ? esc(String(t.km)) + " km" : ""}</td><td></td></tr>`; }
  });
  if (zeilen) zeilen = `<div class="v2-tab-scroll"><table class="v2-table v2-zt"><thead><tr><th>Datum</th><th>Ein</th><th>Aus</th><th class="num">Pause</th><th class="num">Dauer</th><th>Grund</th><th class="num">km</th><th></th></tr></thead><tbody>${zeilen}</tbody>
    <tfoot><tr><td colspan="4"><b>Gesamt</b></td><td class="num"><b>${esc(dauerTxt((sz.summe || {}).minuten || 0))}</b></td><td></td><td class="num"><b>${(sz.summe || {}).km ? esc(String(sz.summe.km)) + " km" : ""}</b></td><td></td></tr></tfoot></table></div><div id="zt-korr-box"></div>`;
  box.innerHTML = `<h3>⏱ Zeiten &amp; Nachkalkulation <small class="v2-sub">🔒 nur intern, kalkulatorisch – nie im PDF, keine Buchung, nicht in der EÜR</small></h3>
    <div class="v2-an-intern" style="border-top:none">
      <div class="v2-kv"><span>Auftragssumme (Geld)</span><b>${cent2eur(nk.umsatz_cent || 0)}</b></div>
      <div class="v2-kv"><span>Arbeitszeit ${esc(dauerTxt(nk.minuten || 0))} × ${e.stundensatz_cent ? cent2eur(e.stundensatz_cent) + "/h" : "<i>Stundensatz fehlt</i>"} (kalkulatorisch)</span><b>−${cent2eur(nk.zeit_cent || 0)}</b></div>
      <div class="v2-kv"><span>Fahrtkosten ${nk.km || 0} km × 0,30 € (kalkulatorisch)</span><b>−${cent2eur(nk.fahrt_cent || 0)}</b></div>
      <div class="v2-kv"><span><b>Deckungsbeitrag</b></span><b style="${(nk.db_cent || 0) < 0 ? "color:var(--v2-red)" : ""}">${cent2eur(nk.db_cent || 0)}</b></div>
      ${nk.stundenlohn_cent != null ? `<div class="v2-kv"><span>Effektiver Stundenlohn</span><b>${cent2eur(nk.stundenlohn_cent)}/h</b></div>` : ""}
      ${(nk.je_position || []).length ? `<div class="v2-sub" style="margin-top:6px"><b>Je Leistung</b> (Zeit einer Position zugeordnet)</div>${nk.je_position.map(p => `<div class="v2-kv"><span>${p.position}. ${esc(p.beschreibung)} · ${esc(dauerTxt(p.minuten))}</span><b>${p.stundenlohn_cent != null ? cent2eur(p.stundenlohn_cent) + "/h" : "–"} <small class="v2-sub">DB ${cent2eur(p.db_cent)}</small></b></div>`).join("")}${nk.ohne_position_min ? `<div class="v2-kv"><span class="v2-sub">ohne Position</span><b class="v2-sub">${esc(dauerTxt(nk.ohne_position_min))}</b></div>` : ""}` : ""}</div>
    <div class="v2-card-actions" style="margin:8px 0">${lauf ? (lauf.auftrag === nr ? `<button class="v2-btn danger" data-act="zeit-stopp" data-id="${esc(nr)}">⏹ Zeit stoppen (läuft seit ${esc(lauf.start.slice(11, 16))})</button>` : `<small class="v2-sub">Es läuft gerade eine Zeit für ${esc(lauf.auftrag || lauf.firma)}.</small>`) : `<button class="v2-btn" data-act="zeit-start" data-id="${esc(nr)}">▶️ Zeit starten</button>`}</div>
    ${zeilen || `<div class="v2-sub">Noch keine Zeiten. Unterwegs per Telegram: „Bin auf dem Weg zu …“ / „Bin wieder zuhause“.</div>`}
    <details class="v2-zt-hand" style="margin-top:8px"><summary class="v2-btn">➕ Zeit nachtragen</summary><div class="v2-form">
      <div class="v2-an-zeile"><label class="v2-feld"><small>Datum</small><input id="zt-datum" type="date"></label><label class="v2-feld"><small>von</small><input id="zt-von" type="time"></label><label class="v2-feld"><small>bis</small><input id="zt-bis" type="time"></label><label class="v2-feld"><small>oder Dauer (Std., z. B. 2:30)</small><input id="zt-min" inputmode="numeric"></label></div>
      <div class="v2-an-zeile"><label class="v2-feld"><small>Adresse des Drehs (leer = Firmenadresse)</small><input id="zt-adresse"></label><label class="v2-feld"><small>km Hin + Rück (leer = keine Fahrt)</small><input id="zt-km" inputmode="numeric"></label>
        <label class="v2-modlbl"><input type="checkbox" id="zt-km-auto"> km berechnen (OpenStreetMap)</label></div>
      <div class="v2-an-zeile">${ztGrundFelder("zt")}<label class="v2-feld"><small>Pause (Min.)</small><input id="zt-pause" inputmode="numeric"></label></div>
      <label class="v2-feld"><small>Notiz</small><input id="zt-notiz"></label>
      <button class="v2-btn" data-act="zeit-eintragen" data-id="${esc(nr)}">Eintragen</button><div id="zt-msg" class="v2-msg"></div></div></details>
    <details style="margin-top:6px"><summary><small>Stundensatz ${e.stundensatz_cent ? cent2eur(e.stundensatz_cent) + "/h" : "festlegen"}</small></summary><div class="v2-form"><small class="v2-sub">Brutto-Monatslohn × 12 ÷ (Wochenstunden × 52) – kalkulatorisch, bleibt nur auf der NAS.</small>
      <div class="v2-an-zeile"><label class="v2-feld"><small>Brutto im Monat (€)</small><input id="zs-brutto" inputmode="decimal"></label><label class="v2-feld"><small>Wochenstunden</small><input id="zs-std" inputmode="decimal" value="${esc(String(e.wochenstunden || ""))}"></label></div>
      <button class="v2-btn" data-act="zeit-satz" data-id="${esc(nr)}">Speichern</button><div id="zs-msg" class="v2-msg"></div></div></details>`;
}
const dauerTxt = (m) => `${Math.floor(m / 60)}:${String(m % 60).padStart(2, "0")} h`;
// Z1: Eintrag korrigieren (Ein/Aus/Pause/Taetigkeit, Grund Pflicht -- Verlauf bleibt in der Kette)
async function ztKorrForm(zid, nr) {
  const [d, ad] = await Promise.all([jget(`/api/finanzen/zeit?auftrag=${encodeURIComponent(nr)}`), jget("/api/crm/auftraege/" + encodeURIComponent(nr))]);
  const posListe = ((ad && ad.auftrag && ad.auftrag.positionen) || []);
  const x = ((d && d.stundenzettel && d.stundenzettel.eintraege) || []).find(e => e.id === zid); const box = $("#zt-korr-box"); if (!x || !box) return;
  box.innerHTML = `<h3>Zeit korrigieren</h3><div class="v2-form">
    <div class="v2-an-zeile"><label class="v2-feld"><small>Datum</small><input id="zk-datum" type="date" value="${esc(x.datum)}"></label><label class="v2-feld"><small>Ein</small><input id="zk-von" type="time" value="${esc(x.von)}"></label><label class="v2-feld"><small>Aus</small><input id="zk-bis" type="time" value="${esc(x.bis)}"></label><label class="v2-feld"><small>Pause (Min.)</small><input id="zk-pause" inputmode="numeric" value="${esc(String(x.pause_min || ""))}"></label></div>
    <div class="v2-an-zeile">${ztGrundFelder("zk", x.arbeit || "", x.taetigkeit_frei || "")}</div>
    <div class="v2-an-zeile"><label class="v2-feld"><small>Begründung der Korrektur *</small><input id="zk-grund" placeholder="z. B. Stoppen vergessen"></label></div>
    <button class="v2-btn pri" data-act="zt-korr-speichern" data-id="${esc(zid)}" data-val="${esc(nr)}">Korrektur speichern</button><div id="zk-msg" class="v2-msg"></div>
    ${posListe.length ? `<div class="v2-an-zeile" style="margin-top:10px"><label class="v2-feld"><small>Leistung (für die Nachkalkulation je Position)</small><select id="zk-pos" class="v2-inp"><option value="0">— keine —</option>${posListe.map((p, i) => `<option value="${i + 1}" ${Number(x.position || 0) === i + 1 ? "selected" : ""}>${i + 1}. ${esc(p.beschreibung)}</option>`).join("")}</select></label>
      <button class="v2-btn" data-act="zt-pos-speichern" data-id="${esc(zid)}" data-val="${esc(nr)}">Leistung zuordnen</button></div>` : ""}</div>`;
  box.scrollIntoView({ block: "nearest" });
}
async function zeitAktion(act, id, val) {
  let r;
  if (act === "zeit-start") r = await jpost("/api/finanzen/zeit/start", { auftrag: id });
  else if (act === "zeit-stopp") r = await jpost("/api/finanzen/zeit/stopp", {});
  else if (act === "zeit-storno") { const g = prompt("Grund für das Stornieren dieses Zeiteintrags:", ""); if (!g) return; r = await jpost(`/api/finanzen/zeit/${encodeURIComponent(id)}/stornieren`, { grund: g }); id = val; }
  else if (act === "zeit-km") {
    const v = await jget(`/api/finanzen/zeit/${encodeURIComponent(id)}/km`);
    const km = prompt(`Kilometer Hin + Rück${v && v.adresse ? " zu " + v.adresse : ""} (0,30 €/km, nur kalkulatorisch – keine Buchung):`, v && v.km ? String(v.km) : "");
    if (!km) return; r = await jpost(`/api/finanzen/zeit/${encodeURIComponent(id)}/fahrt`, { km }); id = val;
  } else if (act === "zeit-eintragen") {
    r = await jpost("/api/finanzen/zeit/eintrag", { auftrag: id, datum: $("#zt-datum").value, von: $("#zt-von").value, bis: $("#zt-bis").value, minuten: ztMinuten($("#zt-min").value), ...ztGrund("zt"),
      notiz: $("#zt-notiz").value.trim(), adresse: $("#zt-adresse").value.trim(), km: $("#zt-km").value.trim(), km_berechnen: $("#zt-km-auto").checked,
      pause_min: ($("#zt-pause") || {}).value || "" });
    if (!r || !r.ok) return kundenMsg("zt-msg", (r && r.hinweis) || "Keine Verbindung.", false);
  } else if (act === "zeit-satz") {
    r = await jpost("/api/finanzen/zeit/einstellungen", { monatsbrutto: $("#zs-brutto").value.trim(), wochenstunden: $("#zs-std").value.trim() });
    if (!r || !r.ok) return kundenMsg("zs-msg", (r && r.hinweis) || "Keine Verbindung.", false);
  }
  if (r && r.ok === false) return alert(r.hinweis || "Fehler.");
  return abZeitLaden(id);
}
async function abSendenVorschau(nr) {
  const box = $("#ab-senden-box"); if (!box) return;
  const v = await jget(`/api/crm/auftraege/${encodeURIComponent(nr)}/versandvorschau`);
  if (!v) { box.innerHTML = emptyRow("Vorschau nicht verfügbar."); return; }
  box.innerHTML = `<h3>Auftragsbestätigung senden</h3><div class="v2-form">
    <div class="v2-kv"><span>Absender</span><b>${esc(v.absender)}</b></div>
    ${empfBaustein("abs", v)}
    <label class="v2-feld"><small>Betreff *</small><input id="abs-betreff" value="${esc(v.betreff)}"></label>
    <label class="v2-feld"><small>Text *</small><textarea id="abs-text" class="v2-inp" rows="9">${esc(v.text)}</textarea></label>
    <div class="v2-kv"><span>Anhang</span><a href="/api/crm/auftraege/${encodeURIComponent(nr)}/pdf" target="_blank" rel="noopener">📎 ${esc(v.pdf)}</a></div>${mailBlock("auftrag", nr, v)}
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ab-senden-jetzt" data-id="${esc(nr)}" ${sendSperre(v)}>✉️ Jetzt senden</button><button class="v2-btn" data-act="ab-senden-abbruch">Abbrechen</button></div>
    <div id="abs-msg" class="v2-msg"></div></div>`;
  box.scrollIntoView({ behavior: "smooth", block: "start" });
}
async function abSendenJetzt(nr) {
  const an = $("#abs-an").value.trim();
  if (!an || !an.includes("@")) return kundenMsg("abs-msg", "Bitte eine gültige Empfänger-Adresse eintragen.", false);
  if (!confirm(`Auftragsbestätigung ${nr} jetzt an ${an} senden?`)) return;
  const r = await jpost(`/api/crm/auftraege/${encodeURIComponent(nr)}/senden`, { an, betreff: $("#abs-betreff").value.trim(), text: $("#abs-text").value.trim(), bestaetigt: true });
  if (!r || !r.ok) return kundenMsg("abs-msg", (r && r.hinweis) || "Senden fehlgeschlagen.", false);
  return abDetail(nr, `Auftragsbestätigung an ${r.an} gesendet.`);
}

/* ---------- Mails im Verlauf: erst beim Aufklappen laden ---------- */
document.addEventListener("toggle", async (e) => {
  const d = e.target; if (!(d instanceof HTMLElement) || !d.matches("details.v2-mail") || !d.open || d.dataset.geladen) return;
  d.dataset.geladen = "1";
  const box = d.querySelector(".v2-mail-inhalt");
  const m = await jget(`/api/crm/angebote/${encodeURIComponent(d.dataset.nr)}/mail/${encodeURIComponent(d.dataset.mid)}`);
  if (!m) { box.textContent = "Mail nicht abrufbar."; delete d.dataset.geladen; return; }
  box.innerHTML = `<div class="v2-kv"><span>Von</span><b>${esc(m.von)}</b></div><div class="v2-kv"><span>An</span><b>${esc(m.an)}</b></div>
    <div class="v2-kv"><span>Datum</span><b>${esc(m.datum)}</b></div><div class="v2-kv"><span>Betreff</span><b>${esc(m.betreff)}</b></div>
    ${(m.anhaenge || []).length ? `<div class="v2-kv"><span>Anhänge</span><b>📎 ${m.anhaenge.map(esc).join(", ")}</b></div>` : ""}
    <pre class="v2-mail-text">${esc(m.text || "(kein Text)")}</pre><small class="v2-sub">${m.archiviert ? "Original archiviert (Aufbewahrung 6 Jahre)" : "Noch nicht archiviert — wird beim nächsten Abgleich abgelegt"}</small>`;
}, true);

/* ---------- Senden aus LUNAs Konto (CEO-Klick, mit Vorschau) ---------- */
async function anSendenVorschau(nr, erneut) {
  const box = $("#an-senden-box"); if (!box) return;
  box.innerHTML = `<div class="v2-empty">Lade Vorschau…</div>`;
  const v = await jget(`/api/crm/angebote/${encodeURIComponent(nr)}/versandvorschau`);
  if (!v) { box.innerHTML = emptyRow("Vorschau nicht verfügbar."); return; }
  box.innerHTML = `<h3>${erneut ? "Angebot erneut senden / nachfassen" : "Angebot senden"}</h3>${erneut ? `<div class="v2-msg">Es geht das bereits versendete PDF noch einmal raus. Der Status bleibt, es entstehen keine neuen Erinnerungen – die Mail steht im Verlauf.</div>` : ""}<div class="v2-form v2-an-senden">
    <div class="v2-kv"><span>Absender</span><b>${esc(v.absender)}</b></div>
    ${empfBaustein("as", v)}
    <label class="v2-feld"><small>Betreff *</small><input id="as-betreff" value="${esc(v.betreff)}"></label>
    <label class="v2-feld"><small>Text * (Signatur anpassbar)</small><textarea id="as-text" class="v2-inp" rows="10">${esc(v.text)}</textarea></label>
    <div class="v2-kv"><span>Anhang</span><a href="/api/crm/angebote/${encodeURIComponent(nr)}/pdf" target="_blank" rel="noopener">📎 ${esc(v.pdf)}</a></div>${mailBlock("angebot", nr, v, erneut)}
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="an-senden-jetzt" data-id="${esc(nr)}" ${erneut ? 'data-val="erneut"' : ""} ${sendSperre(v)}>✉️ Jetzt senden</button><button class="v2-btn" data-act="an-senden-abbruch">Abbrechen</button></div>
    <div id="as-msg" class="v2-msg"></div>
    <small class="v2-sub">${erneut ? "„Jetzt senden“ geht aus LUNAs Google-Konto raus; Status und Erinnerungen bleiben unverändert, die Mail steht im Verlauf." : "Geht aus LUNAs Google-Konto raus. Danach ist das Angebot „versendet“ (nicht mehr änderbar), die Erinnerungen werden angelegt, Antworten des Kunden erscheinen hier und kommen per Telegram."}</small></div>`;
  box.scrollIntoView({ behavior: "smooth", block: "start" });
}
async function anSendenJetzt(nr, erneut) {
  const an = $("#as-an").value.trim(), betreff = $("#as-betreff").value.trim(), text = $("#as-text").value.trim();
  if (!an || !an.includes("@")) return kundenMsg("as-msg", "Bitte eine gültige Empfänger-Adresse eintragen.", false);
  if (!confirm(`Angebot ${nr} jetzt ${erneut ? "erneut " : ""}an ${an} senden?\n\nDas lässt sich nicht zurückholen.`)) return;
  const b = $('[data-act="an-senden-jetzt"]'); if (b) { b.disabled = true; b.textContent = "⏳ sendet…"; }
  const r = await jpost(`/api/crm/angebote/${encodeURIComponent(nr)}/senden`, { an, betreff, text, bestaetigt: true, erneut: !!erneut });
  if (!r || !r.ok) { if (b) { b.disabled = false; b.textContent = "✉️ Jetzt senden"; } return kundenMsg("as-msg", (r && r.hinweis) || "Senden fehlgeschlagen.", false); }
  if ((AKTIV === "angebote" || AKTIV === "auftraege")) renderAngebote();
  return anDetail(nr, [`${r.erneut ? "Erneut gesendet" : "Gesendet"} an ${r.an}.`, ...(r.termine || []).map(t => `📅 ${t.titel} (${new Date(t.datum).toLocaleDateString("de-DE")})`), ...(r.hinweise || [])].join("\n"));
}

/* ---------- TEXTBAUSTEINE T2/T3: Vorlage waehlen + Versand ueber das eigene Mail-Programm ---------- */
const E_ = encodeURIComponent;
const MP = {
  angebot: { px: "as", msg: "as-msg", vorschau: n => `/api/crm/angebote/${E_(n)}/versandvorschau`, senden: n => `/api/crm/angebote/${E_(n)}/senden`, fertig: (n, m) => { if (AKTIV === "angebote" || AKTIV === "auftraege") renderAngebote(); return anDetail(n, m); } },
  auftrag: { px: "abs", msg: "abs-msg", vorschau: n => `/api/crm/auftraege/${E_(n)}/versandvorschau`, senden: n => `/api/crm/auftraege/${E_(n)}/senden`, fertig: (n, m) => abDetail(n, m) },
  rechnung: { px: "res", msg: "res-msg", vorschau: n => `/api/finanzen/rechnungen/${E_(n)}/versandvorschau`, senden: n => `/api/finanzen/rechnungen/${E_(n)}/senden`, fertig: (n, m) => { if (AKTIV === "rechnungen") renderRechnungen(); return reDetail(n, m); } },
  mahnung: { px: "mas", msg: "mas-msg", vorschau: n => `/api/finanzen/mahnungen/${E_(n)}/versandvorschau`, senden: n => `/api/finanzen/mahnungen/${E_(n)}/senden`, fertig: (n, m) => reDetail(RE_DETAIL && RE_DETAIL.rechnung ? RE_DETAIL.rechnung.nummer : n, m) },
  bericht: { px: "ber", msg: "bers-msg", vorschau: n => `/api/crm/auftraege/${E_(n)}/bericht/versandvorschau`, senden: n => `/api/crm/auftraege/${E_(n)}/bericht/senden`, fertig: (n, m) => abDetail(n, m) },
  konzept: { px: "kzs", msg: "kzs-msg", vorschau: n => `/api/crm/konzept-versand/${E_(n)}`, senden: n => `/api/crm/konzept-versand/${E_(n)}`, fertig: async (n, m) => { await konzeptLaden(KZ.beleg); kundenMsg("kz-msg", m, true); } },
};
/* EMPFAENGER_MEHRERE M1/M2: An (Adressen der Firma anhaken + weitere von Hand), CC, BCC. Das versteckte Feld
   `<px>-an` haelt den zusammengesetzten Text „a, b · CC: c · BCC: d“ -- so bleibt jeder Senden-Ablauf unveraendert. */
const EMPF_MAIL = /^[^@\s,;<>()"']+@[^@\s,;<>()"']+\.[A-Za-z]{2,}$/;
const empfListe = (t) => String(t || "").split(/[,;\n]+/).map(x => x.trim()).filter(Boolean);
function empfInnen(px, v) {
  const ad = (v && v.adressen) || [], an = empfListe(v && v.an), vor = new Set(an.map(x => x.toLowerCase()));
  const bekannt = new Set(ad.map(a => a.mail.toLowerCase()));
  const mehr = an.filter(x => !bekannt.has(x.toLowerCase())).join(", ");
  return `${ad.length ? `<div class="v2-empf-liste">${ad.map(a => `<label class="v2-modlbl"><input type="checkbox" class="v2-empf-haken" value="${esc(a.mail)}" ${vor.has(a.mail.toLowerCase()) ? "checked" : ""}> <span><b>${esc(a.mail)}</b>${a.name || a.rolle ? ` <small class="v2-sub">${esc([a.name, a.rolle].filter(Boolean).join(" · "))}</small>` : ""}</span></label>`).join("")}</div>` : ""}
    <label class="v2-feld"><small>${ad.length ? "Weitere Adressen (mit Komma trennen)" : "An * (mehrere mit Komma trennen)"}</small><input class="v2-inp v2-empf-mehr" id="${px}-an-mehr" type="text" inputmode="email" autocomplete="off" autocapitalize="off" spellcheck="false" value="${esc(mehr)}" placeholder="name@firma.de, …"></label>
    <details class="v2-empf-kopie"${(v && (v.cc || v.bcc)) ? " open" : ""}><summary><small>+ CC / BCC</small></summary>
      <div class="v2-an-zeile"><label class="v2-feld"><small>CC (Kopie, für alle sichtbar)</small><input class="v2-inp v2-empf-cc" id="${px}-cc" type="text" inputmode="email" autocomplete="off" autocapitalize="off" spellcheck="false" value="${esc((v && v.cc) || "")}"></label>
        <label class="v2-feld"><small>BCC (Blindkopie, unsichtbar)</small><input class="v2-inp v2-empf-bcc" id="${px}-bcc" type="text" inputmode="email" autocomplete="off" autocapitalize="off" spellcheck="false" value="${esc((v && v.bcc) || "")}"></label></div></details>
    <small class="v2-empf-info" id="${px}-empf-info"></small>`;
}
function empfBaustein(px, v) {
  setTimeout(() => empfSync(px), 0);
  return `<div class="v2-feld v2-empf" id="${px}-empf" data-px="${px}"><small>Empfänger *</small><input type="hidden" id="${px}-an" value="${esc((v && v.an) || "")}">
    <div class="v2-empf-innen">${empfInnen(px, v)}</div></div>`;
}
function empfSetzen(px, v) { const b = $(`#${px}-empf .v2-empf-innen`); if (!b) return; b.innerHTML = empfInnen(px, v); empfSync(px); }
function empfSync(px) {
  const box = $(`#${px}-empf`), feld = $(`#${px}-an`); if (!box || !feld) return;
  const an = [...box.querySelectorAll(".v2-empf-haken:checked")].map(x => x.value).concat(empfListe(($(`#${px}-an-mehr`) || {}).value));
  const cc = empfListe(($(`#${px}-cc`) || {}).value), bcc = empfListe(($(`#${px}-bcc`) || {}).value);
  const falsch = [...an, ...cc, ...bcc].filter(x => !EMPF_MAIL.test(x));
  feld.value = an.join(", ") + (cc.length ? " · CC: " + cc.join(", ") : "") + (bcc.length ? " · BCC: " + bcc.join(", ") : "");
  const info = $(`#${px}-empf-info`);
  if (info) { info.className = "v2-empf-info" + (falsch.length ? " err" : "");
    info.textContent = falsch.length ? `⚠️ Ungültig: ${falsch.join(", ")}` : an.length ? `Geht an ${an.length} Empfänger${an.length === 1 ? "" : "*innen"}${cc.length ? ` · ${cc.length} in Kopie` : ""}${bcc.length ? ` · ${bcc.length} als Blindkopie` : ""}` : "Noch kein Empfänger gewählt."; }
}
document.addEventListener("input", (e) => { const b = e.target.closest && e.target.closest(".v2-empf"); if (b) empfSync(b.dataset.px); });
document.addEventListener("change", (e) => { const b = e.target.closest && e.target.closest(".v2-empf"); if (b) empfSync(b.dataset.px); });
const MP_DATEI = {};
const MP_APPLE = /iPhone|iPad|Macintosh/.test(navigator.userAgent);
const MP_ERNEUT = {};
function mailBlock(art, nr, v, erneut) {
  const vl = v.vorlagen || [];
  MP_ERNEUT[art + "|" + nr] = !!erneut;
  const wahl = vl.length > 1 ? `<label class="v2-feld"><small>Textvorlage</small><select class="v2-inp v2-mp-vorlage" data-art="${esc(art)}" data-nr="${esc(nr)}">${vl.map(x => `<option value="${esc(x.id)}" ${x.id === v.vorlage ? "selected" : ""}>${esc(x.name)}${x.standard && x.name !== "Standard" ? " (Standard)" : ""}</option>`).join("")}</select></label>`
    : `<small class="v2-sub">Textvorlage „${esc((vl[0] || {}).name || "Standard")}“ – weitere Vorlagen und Signatur unter ⚙ Einstellungen.</small>`;
  setTimeout(() => mpVorbereiten(art, nr), 0);
  return `<div class="v2-mp">${wahl}
    <div class="v2-card-actions"><button class="v2-btn" data-act="mp-oeffnen" data-id="${esc(nr)}" data-val="${esc(art)}">✉️ Im Mail-Programm öffnen</button>
      <button class="v2-btn" data-act="mp-adresse" data-val="${esc(art)}">📋 Adresse kopieren</button></div>
    <div class="v2-mp-nach" data-mp-nach="${esc(art)}" hidden><small class="v2-sub">Mail aus deinem Mail-Programm verschickt? Dann hier abschließen – PDF kommt in die Firmenakte, Status und Erinnerungen wie beim Senden über LUNA.</small>
      <div class="v2-card-actions"><button class="v2-btn ok" data-act="mp-versendet" data-id="${esc(nr)}" data-val="${esc(art)}">${erneut ? "✓ Als erneut gesendet vermerken" : "✓ Als versendet markieren"}</button>
        ${MP_APPLE ? `<button class="v2-btn" data-act="mp-eml" data-id="${esc(nr)}" data-val="${esc(art)}">Als .eml-Datei</button>` : ""}</div></div></div>`;
}
async function mpVorbereiten(art, nr) {                   // PDF vorab laden: Teilen muss direkt im Tipp starten (Safari)
  if (!MP_APPLE || !navigator.canShare) return;
  try { const r = await fetch(`/api/crm/mailentwurf/${art}/${E_(nr)}/pdf`); if (!r.ok) return;
    const name = decodeURIComponent(r.headers.get("X-Dateiname") || `${nr}.pdf`);
    MP_DATEI[art + "|" + nr] = new File([await r.blob()], name, { type: "application/pdf" }); } catch { }
}
const mpFeld = (art, f) => ($(`#${MP[art].px}-${f}`) || {}).value || "";
function mpNach(art, text) { const n = document.querySelector(`[data-mp-nach="${art}"]`); if (n) n.hidden = false; if (text) kundenMsg(MP[art].msg, text, true); }
async function mpEml(art, nr) {
  const r = await fetch(`/api/crm/mailentwurf/${art}/${E_(nr)}/eml`, { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ an: mpFeld(art, "an").trim(), betreff: mpFeld(art, "betreff").trim(), text: mpFeld(art, "text").trim() }) });
  if (!r.ok) return kundenMsg(MP[art].msg, (await r.text()).slice(0, 200) || "Mail-Entwurf nicht möglich.", false);
  const url = URL.createObjectURL(await r.blob()), a = document.createElement("a");
  a.href = url; a.download = `${nr}.eml`; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 5000);
  mpNach(art, "Mail-Entwurf heruntergeladen – Datei öffnen, Outlook zeigt die Mail mit Anhang, Text und Signatur.");
}
async function mpAktion(act, nr, art) {
  if (!MP[art]) return;
  if (act === "mp-oeffnen") {
    const f = MP_DATEI[art + "|" + nr];
    if (MP_APPLE && f && navigator.canShare && navigator.canShare({ files: [f] })) {
      try { await navigator.share({ files: [f], title: mpFeld(art, "betreff").trim(), text: mpFeld(art, "text").trim() }); }
      catch (e) { if (e && e.name === "AbortError") return; return mpEml(art, nr); }
      return mpNach(art, `Im Teilen-Menü „Mail“ wählen. Empfänger: ${mpFeld(art, "an").trim() || "bitte eintragen"} (mit „📋 Adresse kopieren“ übernehmen).`);
    }
    return mpEml(art, nr);
  }
  if (act === "mp-eml") return mpEml(art, nr);
  if (act === "mp-adresse") { const voll = mpFeld(art, "an").trim(), an = voll.split(" · ")[0], rest = voll.split(" · ").slice(1).join(" · ");
    if (!an) return kundenMsg(MP[art].msg, "Keine Adresse eingetragen.", false);
    try { await navigator.clipboard.writeText(an); kundenMsg(MP[art].msg, `Adresse kopiert: ${an}${rest ? ` – bitte noch eintragen: ${rest}` : ""}`, true); } catch { kundenMsg(MP[art].msg, `Adresse: ${voll}`, true); } return; }
  if (act === "mp-versendet") {
    const an = mpFeld(art, "an").trim(); if (!an.includes("@")) return kundenMsg(MP[art].msg, "Bitte die Empfänger-Adresse eintragen (für die Ablage).", false);
    const erneut = !!MP_ERNEUT[art + "|" + nr];
    if (!confirm(erneut ? `Hast du die Mail an ${an} erneut verschickt?\n\nLUNA vermerkt sie im Verlauf.` : `Hast du die Mail an ${an} verschickt?\n\nLUNA markiert den Beleg dann als versendet und legt das PDF ab.`)) return;
    const r = await jpost(MP[art].senden(nr), { an, betreff: mpFeld(art, "betreff").trim(), text: mpFeld(art, "text").trim(), bestaetigt: true, kanal: "mail-programm", erneut });
    if (!r || !r.ok) return kundenMsg(MP[art].msg, (r && r.hinweis) || "Fehler.", false);
    return MP[art].fertig(nr, erneut ? `Erneut gesendet vermerkt (über dein Mail-Programm an ${an}).` : `Als versendet markiert (über dein Mail-Programm an ${an}).`);
  }
}
document.addEventListener("change", async (e) => {         // Vorlage gewechselt -> Betreff/Text neu aus der Vorschau
  const sel = e.target; if (!(sel instanceof HTMLSelectElement) || !sel.classList.contains("v2-mp-vorlage")) return;
  const art = sel.dataset.art, nr = sel.dataset.nr, v = await jget(MP[art].vorschau(nr) + "?vorlage=" + E_(sel.value));
  if (!v) return;
  const b = $(`#${MP[art].px}-betreff`), t = $(`#${MP[art].px}-text`); if (b) b.value = v.betreff; if (t) t.value = v.text;
});

/* ---------- Katalog (Preise pflegen, nur mit Modul Finanzen) ---------- */
async function renderKatalog(ausCache) {
  const k = ausCache ? KATALOG : await katalogLaden(true);
  if (!k) { $("#v2-app").innerHTML = anKopf() + emptyRow("Katalog nicht erreichbar."); return; }
  const ro = KAT_DARF ? "" : "disabled";
  const grp = k.gruppen.map((g, gi) => tile(g.name, `<div class="v2-kat-liste">${g.items.map(it => `<div class="v2-kat-zeile" data-gi="${gi}" data-id="${esc(it.id)}">
      <input class="v2-inp kat-name" value="${esc(it.name)}" ${ro}><input class="v2-inp kat-basis" value="${esc(it.basis)}" placeholder="Basis (Reichweite)" ${ro}>
      <input class="v2-inp kat-hinweis" value="${esc(it.hinweis)}" placeholder="Hinweis" ${ro}><input class="v2-inp kat-preis" value="${cent2feld(it.preis_cent)}" inputmode="decimal" ${ro}>
      <input class="v2-inp kat-einheit" value="${esc(it.einheit)}" placeholder="Einheit" ${ro}><label class="v2-modlbl"><input type="checkbox" class="kat-aktiv" ${it.aktiv ? "checked" : ""} ${ro}> aktiv</label>
      <div class="v2-kat-tkp"><small>Preismodell:</small><select class="v2-inp kat-prov-art" ${ro}><option value="">Festpreis</option><option value="stueck" ${it.provision_art === "stueck" ? "selected" : ""}>Provision je verkauftem Artikel (€)</option><option value="prozent" ${it.provision_art === "prozent" ? "selected" : ""}>Provision vom Umsatz (%)</option></select>
        <input class="v2-inp kat-prov-wert" value="${it.provision_art === "stueck" ? esc(cent2feld(it.provision_wert)) : it.provision_art ? esc(pz(it.provision_wert)) : ""}" placeholder="Satz (z. B. 5 oder 10)" inputmode="decimal" ${ro}></div>
      <details class="v2-kat-kalk" data-lager-start="${esc(it.lager_start || "")}"><summary><small>Kalkulation &amp; Lager (intern)${katKalkKurz(it, k)}</small></summary>
        <div class="v2-kat-tkp"><small>Kosten je Einheit:</small>${Object.entries(KOSTEN_ARTEN).map(([a, n]) => `<input class="v2-inp kat-kosten" data-art="${a}" value="${(it.kosten || {})[a] ? esc(cent2feld(it.kosten[a])) : ""}" placeholder="${esc(n)} €" inputmode="decimal" title="${esc(n)}" ${ro}>`).join("")}</div>
        <div class="v2-kat-tkp"><label class="v2-modlbl"><input type="checkbox" class="kat-physisch" ${it.physisch ? "checked" : ""} ${ro}> physische Ware (Lagerbestand führen)</label>
          <input class="v2-inp kat-mindest" value="${it.physisch ? esc(String(it.mindestbestand || 0)) : ""}" placeholder="Mindestbestand" inputmode="numeric" ${ro}></div></details>
      <div class="v2-kat-tkp"><small>TKP-Rechnung (leer = Festpreis):</small>
        <input class="v2-inp kat-kontakte" value="${it.kontakte ? esc(String(it.kontakte)) : ""}" placeholder="Kontakte (Median)" inputmode="numeric" ${ro}>
        <input class="v2-inp kat-tmin" value="${it.tkp_min_cent ? esc(String(it.tkp_min_cent / 100)) : ""}" placeholder="TKP min €" inputmode="decimal" ${ro}>
        <input class="v2-inp kat-tmax" value="${it.tkp_max_cent ? esc(String(it.tkp_max_cent / 100)) : ""}" placeholder="TKP max €" inputmode="decimal" ${ro}>
        <input class="v2-inp kat-prod" value="${it.kontakte ? esc(cent2feld(it.produktion_cent || 0)) : ""}" placeholder="Produktion €" inputmode="decimal" ${ro}>
        <select class="v2-inp kat-omr" ${ro}><option value="">OMR-Vergleich: keiner</option>${Object.entries(OMR.werte || {}).map(([k, w]) => `<option value="${esc(k)}" ${it.omr === k ? "selected" : ""}>${esc(w.name)} (${w.min}–${w.max} €)</option>`).join("")}</select>
        <small class="v2-sub">${it.kontakte ? `= ${esc(cent2eur(tkpPreis(it.kontakte, it.tkp_min_cent, it.produktion_cent || 0)))} bis ${esc(cent2eur(tkpPreis(it.kontakte, it.tkp_max_cent, it.produktion_cent || 0)))}${it.omr ? " · " + esc(omrText(it.omr)) : ""}` : ""}</small>
        ${IST_KONTAKTE[it.id] ? `<small class="v2-kat-ist">📊 Gemessen: Median ${esc(Number(IST_KONTAKTE[it.id].median).toLocaleString("de-DE"))} aus ${IST_KONTAKTE[it.id].anzahl} Posting(s) (${esc(Number(IST_KONTAKTE[it.id].min).toLocaleString("de-DE"))}–${esc(Number(IST_KONTAKTE[it.id].max).toLocaleString("de-DE"))})${KAT_DARF ? ` <button class="v2-btn sm" data-act="kat-ist" data-val="${IST_KONTAKTE[it.id].median}">übernehmen</button>` : ""}</small>` : ""}</div></div>`).join("")}</div>
      ${KAT_DARF ? `<button class="v2-btn" data-act="kat-neu" data-id="${gi}">+ Format</button>` : ""}`, "w12")).join("");
  const zu = tile("Zuschläge", `${k.zuschlaege.map(z => `<div class="v2-kat-zu" data-id="${esc(z.id)}"><input class="v2-inp zu-name" value="${esc(z.name)}" ${ro}><input class="v2-inp zu-prozent" value="${esc(pz(z.prozent))}" inputmode="decimal" ${ro}><input class="v2-inp zu-info" value="${esc(z.info)}" placeholder="Erklärung" ${ro}></div>`).join("")}`, "w12");
  const t = k.texte, ta = (id, v, rows = 3) => `<textarea id="kt-${id}" rows="${rows}" class="v2-inp" ${ro}>${esc(v || "")}</textarea>`;
  const texte = tile("Textbausteine (Angebot + Preisliste)", `<div class="v2-form">
    <label class="v2-feld"><small>Untertitel</small><input id="kt-untertitel" value="${esc(t.untertitel)}" ${ro}></label>
    <label class="v2-feld"><small>Einleitung</small>${ta("intro", t.intro)}</label>
    <label class="v2-feld"><small>Überschrift Kalkulation</small><input id="kt-kalkulation_titel" value="${esc(t.kalkulation_titel)}" ${ro}></label>
    ${[0, 1, 2].map(i => `<label class="v2-feld"><small>Kalkulation, Absatz ${i + 1} (Text vor dem ersten Doppelpunkt wird fett)${i === 1 ? " – beginnt er mit „2. TKP“, schreibt LUNA ihn aus den TKP-Werten neu" : ""}</small>${ta("kalk" + i, (t.kalkulation || [])[i])}</label>`).join("")}
    <label class="v2-feld"><small>Rechenbeispiel (bei TKP-Formaten erzeugt LUNA die Rechnung je Format selbst)</small>${ta("kalkulation_beispiel", t.kalkulation_beispiel, 2)}</label>
    <small class="v2-sub">Kennzahlen (bis Etappe 3c von Hand; danach aus deinen Meta-Exporten)</small>
    <div class="v2-an-zeile">${[0, 1, 2, 3].map(i => `<div class="v2-feld"><input id="kt-kzw${i}" value="${esc(((t.kennzahlen || [])[i] || [])[0] || "")}" placeholder="Wert" ${ro}><input id="kt-kzl${i}" value="${esc(((t.kennzahlen || [])[i] || [])[1] || "")}" placeholder="Beschriftung" ${ro}></div>`).join("")}</div>
    <label class="v2-feld"><small>Datenbasis-Hinweis</small>${ta("kennzahlen_quelle", t.kennzahlen_quelle)}</label>
    <label class="v2-feld"><small>Einleitung „Zusätzliche Leistungen“ (Preisliste)</small>${ta("zuschlaege_info", t.zuschlaege_info, 2)}</label>
    <label class="v2-feld"><small>Fußtext</small>${ta("fuss", t.fuss)}</label>
    <label class="v2-feld"><small>Kontakt (Fußzeile)</small><input id="kt-kontakt" value="${esc(t.kontakt)}" ${ro}></label>
    <small class="v2-sub">Präsentation im Angebot (Canva, je Angebot Deutsch/Englisch wählbar; leer = aus)</small>
    ${[["de", "Deutsch"], ["en", "Englisch"]].map(([s2, l]) => `<div class="v2-an-zeile"><label class="v2-feld"><small>Link ${l}</small><input id="kt-praesentation_${s2}" type="url" inputmode="url" value="${esc(t["praesentation_" + s2] || "")}" placeholder="https://…" ${ro}></label><label class="v2-feld"><small>Linktext ${l}</small><input id="kt-praesentation_text_${s2}" value="${esc(t["praesentation_text_" + s2] || "")}" ${ro}></label></div>`).join("")}</div>`, "w12");
  const aktion = KAT_DARF ? `<span id="kat-msg" class="v2-msg"></span><button class="v2-btn pri" data-act="kat-speichern">Katalog speichern</button>` : `<span class="v2-sub">Nur ansehen — Preise ändert der Owner (Modul Finanzen).</span>`;
  const lager = await jget("/api/finanzen/lager");
  const la = (lager && lager.artikel) || [];
  const lagerTile = tile("📦 Lager (physische Ware)", la.length ? `<table class="v2-table"><thead><tr><th>Artikel</th><th style="text-align:right">Bestand</th><th style="text-align:right">Mindest</th><th>seit</th></tr></thead><tbody>${la.map(x => `<tr><td>${esc(x.name)}</td><td style="text-align:right"><b style="${x.niedrig ? "color:var(--v2-red)" : ""}">${esc(String(x.bestand))}</b></td><td style="text-align:right">${esc(String(x.mindestbestand))}</td><td>${esc(datumDe(x.lager_start))}</td></tr>`).join("")}</tbody></table>
    ${KAT_DARF ? `<div class="v2-form" style="margin-top:10px"><div class="v2-an-zeile"><label class="v2-feld"><small>Artikel</small><select id="lg-artikel">${la.map(x => `<option value="${esc(x.id)}">${esc(x.name)}</option>`).join("")}</select></label>
      <label class="v2-feld"><small>Menge (+ Zugang / − Abgang)</small><input id="lg-menge" inputmode="numeric" placeholder="z. B. 50"></label><label class="v2-feld"><small>Datum</small><input id="lg-datum" type="date"></label></div>
      <div class="v2-an-zeile"><label class="v2-feld"><small>Grund</small><input id="lg-grund" placeholder="Wareneingang, Inventur, Bruch …"></label><label class="v2-feld"><small>Beleg (optional)</small><input id="lg-beleg" placeholder="ER-2026-…"></label></div>
      <button class="v2-btn" data-act="lg-buchen">Bewegung erfassen</button><div id="lg-msg" class="v2-msg"></div></div>` : ""}`
    : emptyRow("Noch keine physische Ware. Im Katalog bei einem Artikel unter „Kalkulation & Lager“ „physische Ware“ anhaken — Verkäufe laut Rechnungen zählen dann automatisch ab."), "w12");
  const marge = KAT_DARF ? `<label class="v2-feld" style="max-width:220px"><small>Mindestmarge in % (Warnung darunter)</small><input id="kat-mindestmarge" value="${esc(pz(k.mindestmarge_prozent ?? 30))}" inputmode="decimal"></label>` : "";
  $("#v2-app").innerHTML = anKopf() + `<div class="v2-card-actions" style="justify-content:space-between;margin-bottom:10px">${marge}<span>${aktion}</span></div><div class="v2-grid">${grp}${lagerTile}${zu}${texte}</div>`;
}
const KOSTEN_ARTEN = { einkauf: "Einkauf", fremdleistung: "Fremdleistung/Freelancer", material: "Material", reise: "Reise/Fahrt", sonstiges: "Sonstiges" };
function katKalk(it, mm) {   // wie core/katalog.kalkulation -- nur intern
  const kosten = Object.values(it.kosten || {}).reduce((s, c) => s + c, 0);
  if (!kosten || it.provision_art || !it.preis_cent) return null;
  const db = it.preis_cent - kosten, marge = Math.round(db * 1000 / it.preis_cent) / 10;
  return { kosten, db, marge, unter: marge < (mm ?? 30) };
}
function katKalkKurz(it, k) {
  const x = katKalk(it, k.mindestmarge_prozent);
  return (x ? ` · Kosten ${cent2eur(x.kosten)} · DB ${cent2eur(x.db)} · <b style="${x.unter ? "color:var(--v2-red)" : ""}">Marge ${pz(x.marge)} %${x.unter ? " ⚠️" : ""}</b>` : "") + (it.physisch ? " · 📦 Lager" : "");
}
async function lagerBuchen() {
  const r = await jpost(`/api/finanzen/lager/${encodeURIComponent($("#lg-artikel").value)}/bewegung`, { menge: $("#lg-menge").value.trim(), grund: $("#lg-grund").value.trim(), datum: $("#lg-datum").value, beleg: $("#lg-beleg").value.trim() });
  if (!r || !r.ok) return kundenMsg("lg-msg", (r && r.hinweis) || "Keine Verbindung.", false);
  return renderKatalog(true);
}
function katalogAusForm() {
  const k = JSON.parse(JSON.stringify(KATALOG));
  k.gruppen.forEach(g => g.items = []);
  document.querySelectorAll(".v2-kat-zeile").forEach(z => {
    const g = k.gruppen[Number(z.dataset.gi)];
    g.items.push({ id: z.dataset.id, name: $(".kat-name", z).value.trim(), basis: $(".kat-basis", z).value.trim(), hinweis: $(".kat-hinweis", z).value.trim(),
      preis_cent: Math.round(zahl($(".kat-preis", z).value) * 100), einheit: $(".kat-einheit", z).value.trim(), aktiv: $(".kat-aktiv", z).checked,
      kontakte: ($(".kat-kontakte", z) || {}).value ? Math.round(zahl($(".kat-kontakte", z).value.replace(/\./g, ""))) : null,
      tkp_min_cent: Math.round(zahl(($(".kat-tmin", z) || {}).value || "0") * 100), tkp_max_cent: Math.round(zahl(($(".kat-tmax", z) || {}).value || "0") * 100),
      produktion_cent: Math.round(zahl(($(".kat-prod", z) || {}).value || "0") * 100), omr: ($(".kat-omr", z) || {}).value || "",
      ...(($(".kat-prov-art", z) || {}).value ? { provision_art: $(".kat-prov-art", z).value, provision_wert: $(".kat-prov-art", z).value === "stueck" ? Math.round(zahl($(".kat-prov-wert", z).value) * 100) : zahl($(".kat-prov-wert", z).value) } : {}),
      kosten: Object.fromEntries([...z.querySelectorAll(".kat-kosten")].filter(i => i.value.trim()).map(i => [i.dataset.art, Math.round(zahl(i.value) * 100)])),
      ...(($(".kat-physisch", z) || {}).checked ? { physisch: true, mindestbestand: Math.round(zahl($(".kat-mindest", z).value || "0")), lager_start: ($(".v2-kat-kalk", z) || {}).dataset?.lagerStart || "" } : {}) });
  });
  if ($("#kat-mindestmarge")) k.mindestmarge_prozent = zahl($("#kat-mindestmarge").value || "30");
  k.zuschlaege = [...document.querySelectorAll(".v2-kat-zu")].map(z => ({ id: z.dataset.id, name: $(".zu-name", z).value.trim(), prozent: zahl($(".zu-prozent", z).value), info: $(".zu-info", z).value.trim() }));
  const v = (id) => ($("#kt-" + id) || {}).value || "";
  k.texte = { untertitel: v("untertitel"), intro: v("intro"), kalkulation_titel: v("kalkulation_titel"), kalkulation: [0, 1, 2].map(i => v("kalk" + i)).filter(x => x.trim()),
    kalkulation_beispiel: v("kalkulation_beispiel"), kennzahlen: [0, 1, 2, 3].map(i => [v("kzw" + i), v("kzl" + i)]).filter(x => x[0].trim()),
    kennzahlen_quelle: v("kennzahlen_quelle"), zuschlaege_info: v("zuschlaege_info"), fuss: v("fuss"), kontakt: v("kontakt"),
    praesentation_de: v("praesentation_de").trim(), praesentation_en: v("praesentation_en").trim(),
    praesentation_text_de: v("praesentation_text_de"), praesentation_text_en: v("praesentation_text_en") };
  return k;
}
async function katalogSpeichern() {
  const k = katalogAusForm();
  const bad = k.gruppen.flatMap(g => g.items).find(it => !isFinite(it.preis_cent) || it.preis_cent < 0);
  if (bad) return kundenMsg("kat-msg", `Preis bei „${bad.name}“ prüfen.`, false);
  const r = await jpost("/api/crm/katalog", { katalog: k });
  if (!r || !r.ok) return kundenMsg("kat-msg", (r && r.hinweis) || "Fehler.", false);
  const n = Object.keys(r.preise || {}).length;
  await renderKatalog(); kundenMsg("kat-msg", r.geaendert === false ? "Keine Änderung." : `Gespeichert${n ? ` · ${n} Preis(e) geändert` : ""}. Bestehende Angebote bleiben unverändert.`, true);
}
function katalogFormatNeu(gi) {
  const name = prompt("Name des neuen Formats:", ""); if (!name) return;
  KATALOG = katalogAusForm();
  const basisId = name.toLowerCase().replace(/[äÄ]/g, "ae").replace(/[öÖ]/g, "oe").replace(/[üÜ]/g, "ue").replace(/ß/g, "ss").replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 24) || "format";
  const ids = new Set(KATALOG.gruppen.flatMap(g => g.items.map(i => i.id))); let id = basisId, n = 2; while (ids.has(id)) id = `${basisId}_${n++}`;
  KATALOG.gruppen[gi].items.push({ id, name, basis: "", hinweis: "", preis_cent: 0, einheit: "", aktiv: true });
  const scroll = window.scrollY;
  renderKatalog(true).then(() => { window.scrollTo(0, scroll); kundenMsg("kat-msg", "Neues Format ergänzt — Preis eintragen und speichern.", true); });
}

/* ---------- Preisliste ---------- */
const KNEIPE_RE = /^kneipe_|spieltags-partner|kneipen-listung/i;   // M8: Kneipen-Formate nicht automatisch in der Marken-Preisliste
async function renderPreisliste() {
  const [k, kd] = await Promise.all([katalogLaden(true), jget("/api/crm/kunden")]);
  if (!k) { $("#v2-app").innerHTML = anKopf() + emptyRow("Katalog nicht erreichbar."); return; }
  const firmen = ((kd && kd.firmen) || []).filter(f => f.aktiv);
  const wahl = k.gruppen.map(g => `<div class="v2-feld"><small style="color:${g.farbe === "rot" ? "var(--v2-red)" : "var(--v2-accent)"}"><b>${esc(g.name)}</b></small>${g.items.filter(it => it.aktiv).map(it => `<label class="v2-modlbl"><input type="checkbox" class="pl-id" value="${esc(it.id)}" ${KNEIPE_RE.test(it.id + " " + it.name) ? "" : "checked"}> ${esc(it.name)} — ${cent2eur(it.preis_cent)}${it.einheit ? " / " + esc(it.einheit) : ""}</label>`).join("")}</div>`).join("");
  const form = `<div class="v2-form"><label class="v2-feld"><small>Empfänger (optional)</small><select id="pl-firma"><option value="">— ohne Empfänger —</option>${firmen.map(f => `<option value="${esc(f.nummer)}">${esc(f.nummer)} · ${esc(f.name)}</option>`).join("")}</select></label>
    <label class="v2-feld"><small>Ansprechpartner</small><select id="pl-ap"><option value="">— keiner —</option></select></label>
    <button class="v2-btn pri" data-act="pl-pdf">📄 Preisliste als PDF</button>
    <small class="v2-sub">Ohne Nummer und ohne Buchhaltungseintrag. Zuschläge erscheinen als „Zusätzliche Leistungen“.</small></div>`;
  $("#v2-app").innerHTML = anKopf() + `<div class="v2-grid">${tile("Preisliste erstellen", form, "w5")}${tile("Formate", `<div class="v2-form">${wahl}</div>`, "w7")}</div>`;
  $("#pl-firma").addEventListener("change", async () => { const nr = $("#pl-firma").value; const sel = $("#pl-ap"); sel.innerHTML = `<option value="">— keiner —</option>`; if (!nr) return;
    const d = await jget("/api/crm/kunden/" + encodeURIComponent(nr)); sel.innerHTML += ((d && d.firma && d.firma.ansprechpartner_liste) || []).filter(x => x.aktiv).map(x => `<option value="${esc(x.nummer)}">${esc(x.nummer)} · ${esc([x.vorname, x.nachname].filter(Boolean).join(" "))}</option>`).join(""); });
}
function preislistePdf() {
  const ids = [...document.querySelectorAll(".pl-id:checked")].map(e => e.value);
  if (!ids.length) return alert("Mindestens ein Format auswählen.");
  const q = new URLSearchParams({ ids: ids.join(","), firma: ($("#pl-firma") || {}).value || "", ap: ($("#pl-ap") || {}).value || "" });
  window.open("/api/crm/katalog/preisliste.pdf?" + q.toString(), "_blank", "noopener");
}

/* =========================== Rechnungen (KUNDEN_FINANZEN Etappe 5, Modul Finanzen) =========================== */
// Entwurf (ohne Nummer, frei aenderbar) -> Festschreiben (RE-Nummer + PDF, unveraenderlich) -> Senden -> Bezahlt.
// Korrektur nur per Storno (eigene Nummer). Kleinunternehmer-Waechter blockiert > 100.000 EUR Jahresumsatz.
const RE_ART = { anzahlung: "Vorkasse", rechnung: "", storno: "Storno" };
const RE_STATUS = { entwurf: ["Entwurf", "neutral"], offen: ["Offen", "wartet"], bezahlt: ["Bezahlt", "ok"], storniert: ["Storniert", "neutral"], storno: ["Stornorechnung", "neutral"] };
const reBadge = (r) => { const st = r.ueberfaellig ? "ueberfaellig" : r.status; const [l, c] = st === "ueberfaellig" ? ["Überfällig", "err"] : (RE_STATUS[st] || [st, "neutral"]); return `<span class="v2-badge ${c}">${esc(l)}</span>`; };
RENDER.rechnungen = renderRechnungen;
async function renderRechnungen() {
  const sub = SUBTAB.rechnungen || "offen";
  const d = await jget("/api/finanzen/rechnungen") || { rechnungen: [], entwuerfe: [], waechter: {} };
  const alle = d.rechnungen || [], w = d.waechter || {};
  const offen = alle.filter(r => r.status === "offen");
  const ueber = offen.filter(r => r.ueberfaellig);
  const jahr = String(w.jahr || new Date().getFullYear());
  const bezahlt = alle.filter(r => r.status === "bezahlt" && String(r.rechnungsdatum).startsWith(jahr));
  const anteil = Math.min(100, Math.round((w.anteil || 0) * 100));
  const balken = `<div class="v2-re-balken"><i style="width:${anteil}%;background:${w.ueberschritten ? "var(--v2-red)" : w.warnung ? "#e8a200" : "var(--v2-accent)"}"></i></div><small class="v2-sub">${anteil} % der Kleinunternehmer-Grenze (100.000 €)${w.vorjahr_ueberschritten ? " · ⚠️ Vorjahr über 25.000 €!" : ""}</small>`;
  let liste = sub === "entwuerfe" ? null : (sub === "offen" ? offen : alle);
  const rows = liste ? liste.map(r => `<tr class="klick" data-act="re-detail" data-id="${esc(r.nummer)}"><td><b>${esc(r.nummer)}</b>${r.art === "storno" ? " <small>Storno zu " + esc(r.bezug) + "</small>" : r.art === "anzahlung" ? " <small>Vorkasse</small>" : r.teil ? ` <small>Teilrechnung${r.rest_offen ? " · Rest am " + esc(datumDe(r.teil.abrechnung_am)) : ""}</small>` : r.folge_zu ? " <small>Rest zu " + esc(r.folge_zu) + "</small>" : ""}</td><td>${esc(r.firma_name || r.firma)}</td><td>${esc(r.titel || "")}</td><td>${esc(datumDe(r.rechnungsdatum))}</td><td>${esc(datumDe(r.faellig_am))}</td><td style="text-align:right">${cent2eur(r.summe_cent)}</td><td>${reBadge(r)}${r.versendet ? " ✉️" : ""}</td></tr>`).join("")
    : (d.entwuerfe || []).map(e => `<tr class="klick" data-act="re-detail" data-id="${esc(e.entwurf_id)}"><td><b>${e.art === "anzahlung" ? "Vorkasse-Entwurf" : e.folge_zu ? "Folgerechnung-Entwurf" : "Entwurf"}</b> <small>${esc(e.entwurf_id)}</small></td><td>${esc(e.firma_name || e.firma)}</td><td>${esc(e.titel || "")}</td><td>${esc(e.auftrag || "")}</td><td></td><td style="text-align:right">${cent2eur(e.summe_cent)}</td><td>${reBadge({ status: "entwurf" })}</td></tr>`).join("");
  const kopf = sub === "entwuerfe" ? "<th>Entwurf</th><th>Firma</th><th>Titel</th><th>Auftrag</th><th></th><th style=\"text-align:right\">Summe</th><th></th>" : "<th>Nr.</th><th>Firma</th><th>Titel</th><th>Datum</th><th>Fällig</th><th style=\"text-align:right\">Betrag</th><th>Status</th>";
  const body = `${tile("Umsatz " + jahr, `<div class="v2-kpi">${esc(cent2eur(w.umsatz_cent || 0))}</div>${balken}`, "w4")}
    ${kpiTile("Offen", String(offen.length), null, cent2eur(offen.reduce((x, r) => x + r.summe_cent - (r.bezahlt_cent || 0), 0)))}
    ${kpiTile("Überfällig", String(ueber.length), null, ueber.length ? cent2eur(ueber.reduce((x, r) => x + r.summe_cent - (r.bezahlt_cent || 0), 0)) : "alles im Zeitplan")}
    ${kpiTile("Bezahlt " + jahr, String(bezahlt.length), null, cent2eur(bezahlt.reduce((x, r) => x + r.summe_cent, 0)))}
    ${tile(sub === "entwuerfe" ? "Entwürfe (noch ohne Nummer)" : sub === "offen" ? "Offene Rechnungen" : "Alle Rechnungen", rows ? `<table class="v2-table"><thead><tr>${kopf}</tr></thead><tbody>${rows}</tbody></table>` : emptyRow(sub === "entwuerfe" ? "Keine Entwürfe." : "Keine Rechnungen — aus einem Auftrag („🧾 Rechnung erstellen“) oder oben rechts „+ Neue Rechnung“."), "w12")}`;
  $("#v2-app").innerHTML = secHead("Rechnungen", `<button class="v2-btn" data-act="re-alt-form" title="Rechnung, die du vor LUNA mit eigener Nummer geschrieben hast">+ Altrechnung erfassen</button><button class="v2-btn pri" data-act="re-neu">+ Neue Rechnung</button>`) + tabs("rechnungen", [["offen", "Offen"], ["alle", "Alle"], ["entwuerfe", `Entwürfe (${(d.entwuerfe || []).length})`]]) + `<div class="v2-grid">${body}</div>`;
}
// Etappe 19: Rechnungen von vor LUNA (eigene Nummer, eigenes PDF) und dort schon verschickte Mahnungen
async function reAltForm() {
  const k = await jget("/api/crm/kunden"); const firmen = ((k && k.firmen) || []).filter(f => f.aktiv !== false);
  openModal("Altrechnung erfassen", `<div class="v2-form">
    <div class="v2-msg">Für Rechnungen, die du <b>vor LUNA</b> mit eigener Nummer geschrieben und verschickt hast. LUNA übernimmt Nummer und Original-PDF unverändert – es entsteht <b>keine</b> neue Rechnung. Danach: Zahlung erfassen oder mahnen wie gewohnt.</div>
    <label class="v2-feld"><small>Kunde *</small><select id="ra-firma"><option value="">— wählen —</option>${firmen.map(f => `<option value="${esc(f.nummer)}">${esc(f.name)} (${esc(f.nummer)})</option>`).join("")}</select></label>
    <div class="v2-an-zeile"><label class="v2-feld"><small>Rechnungsnummer (Original) *</small><input id="ra-nr" placeholder="z. B. RG-11052026"></label>
      <label class="v2-feld"><small>Rechnungsdatum *</small><input id="ra-datum" type="date"></label>
      <label class="v2-feld"><small>Fällig am (leer = sofort)</small><input id="ra-faellig" type="date"></label></div>
    <div class="v2-an-zeile"><label class="v2-feld"><small>Betrag in € *</small><input id="ra-betrag" inputmode="decimal"></label>
      <label class="v2-feld"><small>Leistung von</small><input id="ra-von" type="date"></label><label class="v2-feld"><small>bis</small><input id="ra-bis" type="date"></label></div>
    <label class="v2-feld"><small>Leistung (wie auf der Rechnung)</small><input id="ra-leistung" placeholder="z. B. Provisionen aus Affiliate-Partnerschaft"></label>
    <label class="v2-feld"><small>Original-PDF *</small><input id="ra-pdf" type="file" accept=".pdf,application/pdf"></label>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="re-alt-speichern">Übernehmen</button><div id="ra-msg" class="v2-msg"></div></div></div>`, true);
}
async function reAltSpeichern() {
  const f = ($("#ra-pdf") || {}).files; if (!f || !f.length) return kundenMsg("ra-msg", "Bitte das Original-PDF wählen.", false);
  const datei = await blLesen(f[0]);
  const r = await jpost("/api/finanzen/rechnungen/alt", { datei, rechnung: { firma: $("#ra-firma").value, nummer: $("#ra-nr").value.trim(), rechnungsdatum: $("#ra-datum").value,
    faellig_am: $("#ra-faellig").value, betrag: $("#ra-betrag").value.trim(), leistung_von: $("#ra-von").value, leistung_bis: $("#ra-bis").value, leistung: $("#ra-leistung").value.trim() } });
  if (!r || !r.ok) return kundenMsg("ra-msg", (r && r.hinweis) || "Keine Verbindung zum Server.", false);
  return reDetail(r.nummer, `${r.nummer} übernommen.`);
}
// Etappe 28: gerichtliches Mahnverfahren eintragen (CEO 2026-10-01)
function reMvForm(nr) {
  const box = $("#re-aktion-box"); if (!box) return;
  box.innerHTML = `<h3>Mahnverfahren eintragen</h3><div class="v2-form"><small class="v2-sub">Das gerichtliche Mahnverfahren läuft (z. B. von der Anwältin digital beantragt). Die Rechnung bleibt offen; LUNA meldet sie dann nicht mehr als dringend.</small>
    <div class="v2-an-zeile"><label class="v2-feld"><small>Eingeleitet am *</small><input id="mv-datum" type="date" value="${heuteIso()}"></label><label class="v2-feld"><small>Durch</small><input id="mv-durch" class="v2-inp" placeholder="z. B. Rechtsanwältin Marquardt"></label></div>
    <label class="v2-feld"><small>Notiz</small><input id="mv-notiz" class="v2-inp" maxlength="500" placeholder="z. B. Aktenzeichen, Stand"></label>
    <button class="v2-btn pri" data-act="re-mv-speichern" data-id="${esc(nr)}">Mahnverfahren eintragen</button><div id="mv-msg" class="v2-msg"></div></div>`;
}
async function reMvSpeichern(nr) {
  const r = await jpost(`/api/finanzen/rechnungen/${encodeURIComponent(nr)}/mahnverfahren`, { datum: $("#mv-datum").value, durch: $("#mv-durch").value.trim(), notiz: $("#mv-notiz").value.trim() });
  if (!r || !r.ok) return kundenMsg("mv-msg", (r && r.hinweis) || "Keine Verbindung zum Server.", false);
  glockeAktualisieren();
  return reDetail(nr, "Mahnverfahren eingetragen.");
}
function reAltMahnForm(nr) {
  const box = $("#re-aktion-box"); if (!box) return;
  box.innerHTML = `<h3>Mahnung vor LUNA erfassen</h3><div class="v2-form"><small class="v2-sub">Für Mahnungen, die du schon selbst verschickt hast – LUNA zählt die Stufe mit und macht danach mit der nächsten weiter.</small>
    <div class="v2-an-zeile"><label class="v2-feld"><small>Mahnungsdatum *</small><input id="rm-datum" type="date"></label><label class="v2-feld"><small>Frist bis (leer = +7 Tage)</small><input id="rm-frist" type="date"></label>
    <label class="v2-feld"><small>Geforderter Betrag (leer = offener Rest)</small><input id="rm-summe" inputmode="decimal"></label></div>
    <label class="v2-feld"><small>PDF der Mahnung (optional)</small><input id="rm-pdf" type="file" accept=".pdf,application/pdf"></label>
    <button class="v2-btn pri" data-act="re-altmahn-speichern" data-id="${esc(nr)}">Mahnung erfassen</button><div id="rm-msg" class="v2-msg"></div></div>`;
}
async function reAltMahnSpeichern(nr) {
  const f = ($("#rm-pdf") || {}).files; const datei = f && f.length ? await blLesen(f[0]) : null;
  const r = await jpost(`/api/finanzen/rechnungen/${encodeURIComponent(nr)}/altmahnung`, { datum: $("#rm-datum").value, frist: $("#rm-frist").value, summe: $("#rm-summe").value.trim(), ...(datei ? { datei } : {}) });
  if (!r || !r.ok) return kundenMsg("rm-msg", (r && r.hinweis) || "Keine Verbindung zum Server.", false);
  return reDetail(nr, `${r.nummer} erfasst (Stufe ${r.stufe}).`);
}
function reFormHtml(r, eid) {
  RE_AUS_AUFTRAG = !!r.auftrag; RE_FOLGE = !!r.folge_zu;
  const fa = AN_FIRMEN.find(f => f.nummer === r.firma);
  const gewaehlt = new Set((r.zuschlaege || []).map(z => z.id));
  const zuListe = [...((KATALOG && KATALOG.zuschlaege) || []), ...(r.zuschlaege || []).filter(z => !((KATALOG && KATALOG.zuschlaege) || []).some(x => x.id === z.id))];
  const zuHtml = zuListe.map(z => { const alt = (r.zuschlaege || []).find(x => x.id === z.id); const pr = alt ? alt.prozent : z.prozent;
    return `<label class="v2-modlbl"><input type="checkbox" class="an-zu" value="${esc(z.id)}" data-name="${esc(z.name)}" data-prozent="${esc(String(pr))}" ${gewaehlt.has(z.id) ? "checked" : ""}> +${esc(pz(pr))} % ${esc(z.name)}</label>`; }).join("");
  const rmax = esc(String((KATALOG && KATALOG.rabatt_max) || 30));
  return `<div class="v2-form v2-an-editor">
    ${r.folge_zu ? `<div class="v2-msg ok">Folgerechnung zur Teilrechnung ${esc(r.folge_zu)} — nur die offenen Positionen; bei Provision die verkauften Stück bzw. den Umsatz eintragen.</div>` : r.auftrag ? `<div class="v2-msg ok">Aus Auftrag ${esc(r.auftrag)} (Angebot ${esc(r.angebot || "")}) übernommen — Positionen bei Bedarf anpassen.</div>` : ""}
    <div class="v2-an-kopf"><div class="v2-form">
        <div class="v2-feld v2-auto-feld"><small>Firma * (Name, Kundennummer oder Ort tippen)</small>
          <input id="an-firma-suche" class="v2-inp" autocomplete="off" placeholder="Firma suchen …" value="${fa ? esc(`${fa.name} (${fa.nummer})`) : ""}">
          <input type="hidden" id="an-firma" value="${esc(fa ? fa.nummer : "")}"><div id="an-firma-treffer" class="v2-auto" hidden></div></div>
        <label class="v2-feld"><small>Ansprechpartner</small><select id="an-ap"></select></label>
        <label class="v2-feld"><small>Titel</small><input id="an-titel" value="${esc(r.titel || "")}" placeholder="z. B. Kampagne Herbst"></label></div>
      <div class="v2-form">
        <div class="v2-an-zeile"><label class="v2-feld"><small>Leistung von * (Leistungsdatum)</small><input id="re-von" type="date" value="${esc(r.leistung_von || "")}"></label>
          <label class="v2-feld"><small>Leistung bis (bei Zeitraum)</small><input id="re-bis" type="date" value="${esc(r.leistung_bis || "")}"></label>
          <label class="v2-feld"><small>Zahlungsziel (Tage)</small><input id="re-ziel" type="number" min="0" max="120" value="${esc(String(r.zahlungsziel_tage ?? ""))}" placeholder="Firma / 14"></label></div>
        <label class="v2-feld"><small>Layout</small><select id="an-layout"><option value="hanserautisch" ${r.layout !== "standard" ? "selected" : ""}>Hanserautisch</option><option value="standard" ${r.layout === "standard" ? "selected" : ""}>Schlicht (DIN)</option></select></label></div></div>
    <h3>Positionen <small class="v2-sub">ohne Umsatzsteuer (Kleinunternehmer § 19 UStG)</small></h3>
    <div class="v2-an-kat"><button class="v2-btn pri" data-act="an-pos-neu">+ Neue Position</button></div>
    <div class="v2-an-pos v2-an-pos-kopf"><span>Leistung / Detail</span><span>Menge</span><span>Einheit</span><span>Einzelpreis</span><span>Gesamt</span><span></span></div>
    <div id="an-pos">${(r.positionen || []).map(p => anPosZeile(eid ? katalogTkp(p) : p)).join("")}</div>
    <div id="an-pos-leer" class="v2-empty">Noch keine Position.</div>
    <div class="v2-an-fuss"><div class="v2-form">${zuHtml ? `<small class="v2-sub">Zuschläge</small><div class="v2-mods">${zuHtml}</div>` : ""}
        <label class="v2-feld"><small>Rabatt in % (0–${rmax})</small><input id="an-rabatt" type="number" min="0" max="${rmax}" step="0.5" value="${esc(String(r.rabatt_prozent || 0))}"></label>
        ${anWareFelder(r.ware)}</div>
      <div id="an-summe-box" class="v2-an-summen"></div></div>
    <label class="v2-feld"><small>Einleitung (leer = „vielen Dank für Ihren Auftrag. Wir berechnen Ihnen folgende Leistungen:“)</small><textarea id="an-einleitung" rows="2" class="v2-inp">${esc(r.einleitung || "")}</textarea></label>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="re-speichern" data-id="${esc(eid || "")}">${eid ? "Entwurf speichern" : "Entwurf anlegen (noch ohne Nummer)"}</button><div id="an-msg" class="v2-msg"></div></div></div>`;
}
async function reEditor(eid) {
  if (eid) return reDetail(eid);                                  // Bearbeiten passiert im Beleg selbst
  AN_KONTEXT = "rechnung";
  openModal("Neue Rechnung", `<div class="v2-empty">Lade…</div>`, true);
  await belegFormDaten();
  if (!AN_FIRMEN.length) return openModal("Neue Rechnung", emptyRow("Zuerst unter „🏢 Kunden“ eine Firma anlegen."), true);
  const r = { firma: "", positionen: [], zuschlaege: [], rabatt_prozent: 0, layout: "hanserautisch", leistung_von: heuteIso(), zahlungsziel_tage: "" };
  openModal("Neue Rechnung", reFormHtml(r, ""), true);
  await belegFormularFertig("", "");
}
async function reSpeichern(eid) {
  if (!$("#an-firma").value) { $("#an-firma-suche").focus(); return kundenMsg("an-msg", "Bitte eine Firma aus den Vorschlägen auswählen.", false); }
  const rechnung = { firma: $("#an-firma").value, ansprechpartner: $("#an-ap").value, titel: $("#an-titel").value.trim(), leistung_von: $("#re-von").value, leistung_bis: $("#re-bis").value,
    layout: $("#an-layout").value, einleitung: $("#an-einleitung").value.trim(), positionen: anPositionen(), zuschlaege: anZuschlaege(), rabatt_prozent: ($("#an-rabatt") || {}).value || 0, ware: anWare() };
  if ($("#re-ziel").value !== "") rechnung.zahlungsziel_tage = $("#re-ziel").value;
  const r = eid ? await jpost("/api/finanzen/rechnungen/" + encodeURIComponent(eid), { rechnung }) : await jpost("/api/finanzen/rechnungen", { rechnung });
  if (!r || !r.ok) return kundenMsg("an-msg", (r && r.hinweis) || "Keine Verbindung zum Server.", false);
  FORM_GEAENDERT = false;
  if (AKTIV === "rechnungen") renderRechnungen();
  return reDetail(eid || r.entwurf_id, eid ? "Entwurf gespeichert." : "Entwurf angelegt — prüfen, dann senden.");
}
async function reDetail(id, meldung, fehler) {
  openModal(id, `<div class="v2-empty">Lade…</div>`, true);
  const [d] = await Promise.all([jget("/api/finanzen/rechnungen/" + encodeURIComponent(id)), belegFormDaten()]);
  const r = d && d.rechnung; if (!r) return openModal(id, emptyRow("Rechnung nicht gefunden."), true);
  AN_KONTEXT = "rechnung";
  if (!AN_FIRMEN.some(f => f.nummer === r.firma)) AN_FIRMEN.push({ nummer: r.firma, name: (d.firma || {}).name || r.firma });
  const entwurf = r.status === "entwurf", sm = r.summen, ap = d.ansprechpartner;
  const pos = r.positionen.map((p, i) => `<tr><td>${i + 1}</td><td><b>${esc(p.beschreibung)}</b>${p.detail ? `<br><small>${esc(p.detail)}</small>` : ""}${p.provision ? `<br><small>💶 ${esc(provText(p.provision))}</small>` : ""}${p.preis_grund ? `<br><small>✎ Preis geändert (vorher ${cent2eur(p.preis_vorher_cent)}) · Grund: ${esc(p.preis_grund)}</small>` : ""}</td><td style="text-align:right">${esc(String(p.menge).replace(".", ","))} ${esc(p.einheit || "")}</td><td style="text-align:right">${posBetrag(p)}</td></tr>`).join("");
  const fuss = (sm.zuschlaege.length || sm.rabatt ? `<tr><td></td><td>Summe Positionen</td><td></td><td style="text-align:right">${cent2eur(sm.formate_cent)}</td></tr>` : "")
    + sm.zuschlaege.map(([n, p, c]) => `<tr><td></td><td>${esc(n)} (+${esc(pz(p))} %)</td><td></td><td style="text-align:right">${cent2eur(c)}</td></tr>`).join("")
    + (sm.rabatt ? `<tr><td></td><td>Rabatt (${esc(pz(sm.rabatt[0]))} %)</td><td></td><td style="text-align:right">−${cent2eur(Math.abs(sm.rabatt[1]))}</td></tr>` : "")
    + (sm.abzuege ? `<tr><td></td><td>Auftragssumme</td><td></td><td style="text-align:right">${cent2eur(sm.vor_abzug_cent)}</td></tr>` + sm.abzuege.map(([n, c]) => `<tr><td></td><td>${esc(n)}</td><td></td><td style="text-align:right">−${cent2eur(c)}</td></tr>`).join("") : "")
    + `<tr><td></td><td><b>Rechnungsbetrag</b></td><td></td><td style="text-align:right"><b>${cent2eur(sm.gesamt_cent)}</b></td></tr>`;
  let aktionen = `<a class="v2-btn" href="/api/finanzen/rechnungen/${encodeURIComponent(id)}/pdf" target="_blank" rel="noopener">📄 ${entwurf ? "PDF-Vorschau" : "Rechnung (PDF)"}</a><button class="v2-btn" data-act="bv-oeffnen" data-id="${esc(id)}">🔗 Belegverfolgung</button>`;
  if (entwurf) aktionen += `<button class="v2-btn pri" data-act="re-fest-senden" data-id="${esc(id)}" ${d.steuernummer ? "" : "disabled title=\"Steuernummer fehlt\""}>✉️ Senden …</button>
    <button class="v2-btn" data-act="re-festschreiben" data-id="${esc(id)}" ${d.steuernummer ? 'title="Ohne Mail – z. B. ausgedruckt übergeben"' : "disabled title=\"Steuernummer fehlt\""}>🔒 Ohne Mail festschreiben …</button>
    <button class="v2-btn" data-act="re-verwerfen" data-id="${esc(id)}">Entwurf verwerfen</button>`;
  else {
    if (r.art !== "storno") aktionen += `<button class="v2-btn pri" data-act="re-senden" data-id="${esc(r.nummer)}">✉️ Senden …</button>`;
    else aktionen += `<button class="v2-btn" data-act="re-senden" data-id="${esc(r.nummer)}">✉️ Storno senden …</button>`;
    if (r.status === "offen" && (r.geld_cent ?? r.summe_cent) - (r.bezahlt_cent || 0) > 0) aktionen += `<button class="v2-btn ok" data-act="re-bezahlt-form" data-id="${esc(r.nummer)}">💶 Zahlung erfassen</button>`;
    if (r.art !== "storno" && r.ware_cent && !r.ware_erhalten && r.status !== "storniert") aktionen += `<button class="v2-btn ok" data-act="re-ware-form" data-id="${esc(r.nummer)}">📦 Ware erhalten …</button>`;
    if (r.ware_erhalten) aktionen += `<button class="v2-btn" data-act="re-ware-storno" data-id="${esc(r.nummer)}" title="Falsch erfassten Ware-Eingang zurücknehmen">↶ Ware-Eingang stornieren</button>`;
    if (r.status === "offen" && r.art !== "storno") aktionen += `<button class="v2-btn" data-act="re-bearbeiten" data-id="${esc(r.nummer)}" title="Ausgestellte Rechnungen werden nie verändert: LUNA storniert sie und legt einen Korrektur-Entwurf mit allen Daten an">✎ Bearbeiten …</button>`;
    if (r.status === "offen") aktionen += `<button class="v2-btn" data-act="re-storno" data-id="${esc(r.nummer)}">Stornieren …</button>`;
    if (d.naechste_erinnerung) aktionen += `<button class="v2-btn" data-act="ma-form" data-id="${esc(r.nummer)}" data-val="erinnerung" title="Freundliche Erinnerung ohne Zinsen und Gebühren – vor der 1. Mahnung">💬 Zahlungserinnerung erstellen …</button>`;
    if (d.naechste_mahnung) aktionen += `<button class="v2-btn danger" data-act="ma-form" data-id="${esc(r.nummer)}">⚠️ ${esc(d.naechste_mahnung.titel)} erstellen …</button>`;
    if (r.status === "offen" && r.art !== "storno" && !d.mahnverfahren && (d.mahnungen || []).length) aktionen += `<button class="v2-btn" data-act="re-mv-form" data-id="${esc(r.nummer)}" title="Gerichtliches Mahnverfahren ist eingeleitet (z. B. durch die Anwältin)">⚖️ Mahnverfahren eintragen …</button>`;
    if (r.status === "offen" && r.art !== "storno" && (d.mahnungen || []).length < 3) aktionen += `<button class="v2-btn" data-act="re-altmahn-form" data-id="${esc(r.nummer)}" title="Mahnung, die du schon selbst verschickt hast">📨 Mahnung vor LUNA erfassen …</button>`;
  }
  if (!entwurf && r.rest_offen) aktionen += `<button class="v2-btn pri" data-act="re-folge" data-id="${esc(r.nummer)}" title="Die später abzurechnenden Positionen als neue Rechnung">⏭ Folgerechnung erstellen</button>`;
  if (r.folge) aktionen += `<button class="v2-btn" data-act="re-detail" data-id="${esc(r.folge)}">Rest in ${esc(r.folge)}</button>`;
  if (r.folge_zu) aktionen += `<button class="v2-btn" data-act="re-detail" data-id="${esc(r.folge_zu)}">↩ Teilrechnung ${esc(r.folge_zu)}</button>`;
  if (r.auftrag) aktionen += `<button class="v2-btn" data-act="ab-detail" data-id="${esc(r.auftrag)}">↩ Auftrag ${esc(r.auftrag)}</button>`;
  if (r.bezug) aktionen += `<button class="v2-btn" data-act="re-detail" data-id="${esc(r.bezug)}">↩ Original ${esc(r.bezug)}</button>`;
  if (r.storniert_durch) aktionen += `<button class="v2-btn" data-act="re-detail" data-id="${esc(r.storniert_durch)}">Storno ${esc(r.storniert_durch)}</button>`;
  const MSTUFE = { 0: "Zahlungserinnerung", 1: "Mahnstufe 1", 2: "Mahnstufe 2", 3: "Mahnstufe 3" };   // Brief an den Kunden: „1./2./3. Mahnung“
  const mv = d.mahnverfahren;
  const dokumente = (d.dokumente || []).map(x => `<div class="v2-list-row"><span>📎</span><div class="grow"><b><a href="/api/crm/akte/${encodeURIComponent(x.id)}/datei" target="_blank" rel="noopener">${esc(x.titel)}</a></b><small>${esc(datumDe(x.datum))}${x.notiz ? " · " + esc(x.notiz) : ""}</small></div></div>`).join("");
  const mahnungen = (d.mahnungen || []).map(m => `<div class="v2-list-row"><span>${m.stufe === 0 ? "💬" : "⚠️"}</span><div class="grow"><b><a href="#" data-act="ma-detail" data-id="${esc(m.nummer)}">${esc(MSTUFE[m.stufe])} ${esc(m.nummer)}</a> · ${cent2eur(m.summe_cent)}</b><small>${esc(datumDe(m.datum))} · Frist ${esc(datumDe(m.frist))} · ${m.versendet_am ? "✉️ gesendet an " + esc((m.mail || {}).an || "") : "noch nicht gesendet"}</small></div>
    <a class="v2-btn sm" href="/api/finanzen/mahnungen/${encodeURIComponent(m.nummer)}/pdf" target="_blank" rel="noopener">📄</a><button class="v2-btn sm" data-act="bv-oeffnen" data-id="${esc(m.nummer)}" title="Belegverfolgung">🔗</button>${m.versendet_am ? "" : `<button class="v2-btn pri sm" data-act="ma-senden" data-id="${esc(m.nummer)}">✉️ Senden …</button>`}</div>`).join("");
  const zahlungen = (r.zahlungen || []).map((z, i) => `<div class="v2-list-row${z.storniert ? " v2-fin-storno" : ""}"><span>💶</span><div class="grow"><b>${cent2eur(z.betrag_cent)}${z.nebenforderung_cent ? " + " + cent2eur(z.nebenforderung_cent) + " Zinsen/Kosten" : ""}</b><small>${esc(datumDe(z.datum))}${z.zuordnung_jahr ? " · zugeordnet " + esc(z.zuordnung_jahr) : ""}${z.notiz ? " · " + esc(z.notiz) : ""}${z.storniert ? " · storniert: " + esc(z.storno_grund || "") : ""}</small></div>${!z.storniert && r.status !== "storniert" ? `<button class="v2-btn" data-act="re-zahlung-storno" data-id="${esc(r.nummer)}" data-val="${i}" title="Falsch erfasste Zahlung zurücknehmen">↶</button>` : ""}</div>`).join("");
  const lbl = { rechnung_entwurf: "Entwurf angelegt", rechnung_entwurf_geaendert: "Entwurf geändert", rechnung_festgeschrieben: "Festgeschrieben", rechnung_versendet: "Gesendet", rechnung_bezahlt: "Zahlung", rechnung_zahlung_storniert: "Zahlung storniert" };
  RE_DETAIL = d;
  const verlauf = (r.verlauf || []).slice().reverse().map(v => `<div class="v2-list-row"><div class="grow"><b>${esc(lbl[v.typ] || v.typ)}${v.mail_an ? " an " + esc(v.mail_an) : ""}${v.betrag_cent ? " " + cent2eur(v.betrag_cent) : ""}${v.storno ? " — storniert durch " + esc(v.storno) : ""}</b><small>${esc(zeit(v.ts))} · ${esc(v.von || "")}${v.felder ? " · " + esc(v.felder.join(", ")) : ""}${v.grund ? " · " + esc(v.grund) : ""}</small></div></div>`).join("");
  const artTxt = r.art === "anzahlung" ? "Vorkasse-Rechnung" : sm.abzuege ? "Schlussrechnung" : r.teil ? "Teilrechnung" : "Rechnung";
  const titel = entwurf ? `${r.art === "anzahlung" ? "Vorkasse-Entwurf" : sm.abzuege ? "Schlussrechnungs-Entwurf" : sm.spaeter ? "Teilrechnungs-Entwurf" : r.folge_zu ? "Folgerechnungs-Entwurf" : "Rechnungs-Entwurf"} · ${d.firma.name || r.firma}` : `${r.nummer} · ${artTxt} · ${d.firma.name || r.firma}`;
  const pzBox = entwurf && r.auftrag && r.art !== "anzahlung" ? `<div id="re-pz-box"></div>` : "";
  const altTab = `<h3>Positionen</h3><table class="v2-table"><thead><tr><th>#</th><th>Leistung</th><th style="text-align:right">Menge</th><th style="text-align:right">Gesamt</th></tr></thead><tbody>${pos}</tbody><tfoot>${fuss}</tfoot></table>`;
  const status = `<div class="v2-kv"><span>Status</span>${reBadge(r)}</div>
    ${!entwurf && r.art !== "storno" ? `<div class="v2-kv"><span>${r.ware_cent ? "Geld bezahlt / offen" : "Bezahlt / offen"}</span><b>${cent2eur(r.bezahlt_cent || 0)} / ${cent2eur((r.geld_cent ?? r.summe_cent) - (r.bezahlt_cent || 0))}</b></div>` : ""}
    ${(r.ware && r.ware.wert_cent) ? `<div class="v2-kv"><span>Ware 🎁</span><b>${cent2eur(r.ware.wert_cent)}${entwurf ? "" : r.ware_erhalten ? ` · ✓ erhalten ${esc(datumDe(r.ware_erhalten.datum))}` : " · noch nicht erhalten"}</b></div>` : ""}
    ${r.teil ? `<div class="v2-kv"><span>Rest</span><b>${r.folge ? "abgerechnet in " + esc(r.folge) : r.status === "storniert" ? "entfällt (storniert)" : "⏭ wird am " + esc(datumDe(r.teil.abrechnung_am)) + " abgerechnet: " + esc(r.teil.positionen.join(", "))}</b></div>` : ""}
    ${entwurf && sm.spaeter ? `<div class="v2-kv"><span>Teilrechnung</span><b>⏭ ${esc(sm.spaeter.map(x => x.beschreibung + " am " + datumDe(x.am)).join(", "))} folgt</b></div>` : ""}
    ${r.versendet_mail ? `<div class="v2-kv"><span>Gesendet</span><b>✉️ ${esc(r.versendet_mail.an)} · ${esc(zeit(r.versendet_am))}</b></div>` : ""}
    ${!entwurf || r.leistung_von || r.leistung_bis ? "" : `<div class="v2-kv"><span>Leistung</span><b class="v2-neg">— fehlt —</b></div>`}`;
  const seite = blBox("Status", status) + (entwurf ? "" : `<section class="v2-bl-box" id="bv-mini"></section>`)
    + (r.auftrag || r.angebot ? blBox("🎬 Konzept", `<button class="v2-btn sm" data-act="konzept" data-id="${esc(r.auftrag || r.angebot)}">Konzept-Mappe öffnen</button>`) : "")
    + blBox("Zahlungen", zahlungen) + blBox("Mahnungen", mahnungen)
    + (mv ? blBox("Mahnverfahren", `<div class="v2-list-row"><span>⚖️</span><div class="grow"><b>seit ${esc(datumDe(mv.datum))}${mv.durch ? " · " + esc(mv.durch) : ""}</b><small>${esc(mv.notiz || "")}${mv.notiz ? " · " : ""}Die Rechnung bleibt offen, bis gezahlt ist.</small></div></div>`) : "")
    + blBox("Dokumente", dokumente) + blBox("Verlauf", verlauf);
  openModal(titel, `${meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}" style="white-space:pre-wrap">${esc(meldung)}</div>` : ""}
    ${entwurf && !d.steuernummer ? `<div class="v2-msg err">Steuernummer fehlt in den Firmendaten — Festschreiben nicht möglich.</div>` : ""}
    ${belegAnsicht({ aktionen, haupt: `<div id="re-aktion-box"></div>${belegZweiAnsichten(reFormHtml(r, entwurf ? id : ""), d.blatt ? belegBlatt(d.blatt, { original: d.blatt.original_pdf ? `/api/finanzen/rechnungen/${encodeURIComponent(id)}/pdf` : "" }) : altTab)}${pzBox}`, seite })}`, true);
  const sperre = entwurf ? "" : r.art === "storno" ? "Stornorechnung – nur lesen." : r.status === "storniert" ? `Storniert${r.storniert_durch ? " durch " + r.storniert_durch : ""} – nur lesen.`
    : `${r.versendet_mail || r.versendet ? "Versendet" : "Festgeschrieben"} – nur lesen. Ändern über „✎ Bearbeiten …“ mit Begründung (Storno + Korrektur-Entwurf).`;
  await belegFormularFertig(sperre, r.ansprechpartner, entwurf && !sm.abzuege ? null : fuss);
  if (!entwurf) bvMini(r.nummer);
  if (entwurf && r.auftrag && r.art !== "anzahlung") rePzLaden(id);
}
// PROJEKTZEITEN Z2: Projektzeiten optional in der Rechnung (Standard aus; zusammengefasst + Stundenzettel-Anlage)
async function rePzLaden(eid) {
  const box = $("#re-pz-box"); if (!box) return;
  const d = await jget(`/api/finanzen/rechnungen/${encodeURIComponent(eid)}/projektzeiten`); if (!d) { box.innerHTML = ""; return; }
  const ez = (d.stundenzettel || {}).eintraege || [], akt = d.aktuell || {}, an = !!(akt.zeiten || []).length || !!(akt.km || []).length;
  if (!ez.length) { box.innerHTML = ""; return; }
  const gew = new Set(an ? akt.zeiten : ez.filter(x => !x.abgerechnet).map(x => x.id)), gewKm = new Set(an ? akt.km : []);
  const satz = (c) => c ? (c / 100).toLocaleString("de-DE", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : "";
  const zeilen = ez.map(x => `<div class="v2-pz-zeile${x.abgerechnet ? " ab" : ""}"><label><input type="checkbox" class="pz-z" value="${esc(x.id)}" ${gew.has(x.id) && !x.abgerechnet ? "checked" : ""} ${x.abgerechnet ? "disabled" : ""}>
      <b>${esc(datumDe(x.datum))}</b> ${esc(x.von)}–${esc(x.bis)} · ${esc(dauerTxt(x.minuten))}${x.taetigkeit ? " · " + esc(x.taetigkeit) : ""}</label>
      ${x.km ? `<label class="pz-km-l"><input type="checkbox" class="pz-km" value="${esc(x.id)}" ${gewKm.has(x.id) && !x.km_abgerechnet ? "checked" : ""} ${x.km_abgerechnet ? "disabled" : ""}> 🚗 ${esc(String(x.km))} km</label>` : ""}
      ${x.abgerechnet ? `<span class="v2-badge ok">${esc(x.abgerechnet)}</span>` : ""}</div>`).join("");
  box.innerHTML = `<details class="v2-pz" ${an ? "open" : ""}><summary><b>⏱ Projektzeiten abrechnen</b> <small class="v2-sub">${an ? "auf dieser Rechnung" : "aus – Stunden sind sonst intern"}</small></summary>
    <div class="v2-form">${zeilen}
    <div class="v2-an-zeile"><label class="v2-feld"><small>Darstellung</small><select id="pz-darst" class="v2-inp"><option value="zusammen" ${akt.darstellung !== "einzeln" ? "selected" : ""}>Zusammengefasst + Stundenzettel als Anlage</option><option value="einzeln" ${akt.darstellung === "einzeln" ? "selected" : ""}>Einzeln (je Zeit eine Position)</option></select></label></div>
    <div class="v2-an-zeile"><label class="v2-feld"><small>Verkaufs-Stundensatz (€)</small><input id="pz-satz" class="v2-inp" inputmode="decimal" value="${esc(satz(akt.satz_cent || d.saetze.satz_cent))}" placeholder="z. B. 65,00"></label>
      <label class="v2-feld"><small>Verkaufs-km-Satz (€)</small><input id="pz-kmsatz" class="v2-inp" inputmode="decimal" value="${esc(satz(akt.km_satz_cent || d.saetze.km_satz_cent))}" placeholder="z. B. 0,50"></label></div>
    <small class="v2-sub">${d.saetze.quelle === "auftrag" ? "Satz aus diesem Auftrag." : d.saetze.quelle === "katalog" ? "Satz aus dem Katalog (Projektstunde)." : "Noch kein Satz: im Katalog „Projektstunde“ anlegen oder hier eintragen – er wird am Auftrag gemerkt."} Berechnete Stunden und km sind echte Einnahmen; die kalkulatorischen Kosten bleiben getrennt.</small>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="pz-speichern" data-id="${esc(eid)}">Übernehmen</button>${an ? `<button class="v2-btn" data-act="pz-aus" data-id="${esc(eid)}">Projektzeiten entfernen</button>` : ""}</div><div id="pz-msg" class="v2-msg"></div></div></details>`;
}
async function rePzSpeichern(eid, aus) {
  const werte = (k) => [...document.querySelectorAll(`#re-pz-box .${k}:checked`)].map(i => i.value);
  const r = await jpost(`/api/finanzen/rechnungen/${encodeURIComponent(eid)}/projektzeiten`, aus ? { zeiten: [], km: [] } :
    { zeiten: werte("pz-z"), km: werte("pz-km"), darstellung: $("#pz-darst").value, satz: $("#pz-satz").value.trim(), km_satz: $("#pz-kmsatz").value.trim() });
  if (!r || r.ok === false) return kundenMsg("pz-msg", (r && r.hinweis) || "Keine Verbindung.", false);
  return reDetail(eid, aus ? "Projektzeiten entfernt." : "Projektzeiten übernommen – bitte die PDF-Vorschau prüfen.");
}
async function reSendenVorschau(nr) {
  const box = $("#re-aktion-box"); if (!box) return;
  const v = await jget(`/api/finanzen/rechnungen/${encodeURIComponent(nr)}/versandvorschau`);
  if (!v) { box.innerHTML = emptyRow("Vorschau nicht verfügbar."); return; }
  box.innerHTML = `<h3>Rechnung senden</h3><div class="v2-form">
    <div class="v2-kv"><span>Absender</span><b>${esc(v.absender)}</b></div>
    ${empfBaustein("res", v)}
    <label class="v2-feld"><small>Betreff *</small><input id="res-betreff" value="${esc(v.betreff)}"></label>
    <label class="v2-feld"><small>Text *</small><textarea id="res-text" class="v2-inp" rows="8">${esc(v.text)}</textarea></label>
    <div class="v2-kv"><span>Anhang</span><a href="/api/finanzen/rechnungen/${encodeURIComponent(nr)}/pdf" target="_blank" rel="noopener">📎 ${esc(v.pdf)}</a></div>${mailBlock("rechnung", nr, v)}
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="re-senden-jetzt" data-id="${esc(nr)}" ${sendSperre(v)}>✉️ Jetzt senden</button><button class="v2-btn" data-act="re-box-zu">Abbrechen</button></div><div id="res-msg" class="v2-msg"></div></div>`;
  box.scrollIntoView({ behavior: "smooth", block: "start" });
}
let RE_DETAIL = null;
async function reWareForm(nr) {
  const box = $("#re-aktion-box"); if (!box || !RE_DETAIL) return;
  const r = RE_DETAIL.rechnung, w = r.ware || {};
  if (!FIN_KAT) FIN_KAT = ((await jget("/api/finanzen/eigenbelege")) || {}).kategorien || { einnahme: {}, ausgabe: {} };
  const kat = Object.entries(FIN_KAT.ausgabe || {}).concat([["anlage", "Anlagegut > 800 € (Abschreibung)"]]);
  const std = w.wert_cent > 80000 ? "anlage" : "gwg";
  box.innerHTML = `<h3>📦 Ware erhalten (Barter)</h3><div class="v2-form" style="max-width:620px">
    <div class="v2-msg">Der Wert der Ware ist eine <b>Einnahme</b> (üblicher Ladenpreis, § 8 Abs. 2 EStG) und zählt zur Kleinunternehmer-Grenze. Nutzt du sie für Content, ist sie zugleich eine Anschaffung (bis 800 € sofort absetzbar). Leihgaben, die zurückgehen, sind keine Einnahme.</div>
    <div class="v2-an-zeile"><label class="v2-feld"><small>Erhalten am *</small><input id="rw-datum" type="date" value="${heuteIso()}"></label>
      <label class="v2-feld" style="grid-column: span 2"><small>Ware</small><input id="rw-text" value="${esc(w.text || "")}"></label></div>
    <div class="v2-an-zeile"><label class="v2-feld"><small>Wert laut Marke (€)</small><input id="rw-marke" inputmode="decimal" value="${esc(cent2feld(w.wert_cent || 0))}"></label>
      <label class="v2-feld"><small>Wert laut eigenem Nachweis (Shop-Preis, €)</small><input id="rw-nachweis" inputmode="decimal" placeholder="zählt, wenn angegeben"></label>
      <label class="v2-feld"><small>Verwendung</small><select id="rw-verw"><option value="content">für Content (betrieblich)</option><option value="privat">privat behalten</option><option value="leihgabe">Leihgabe – geht zurück</option></select></label></div>
    <div class="v2-an-zeile" id="rw-kat-zeile"><label class="v2-feld" style="grid-column: span 2"><small>Kategorie der Ware</small><select id="rw-kat">${kat.map(([k, l]) => `<option value="${esc(k)}" ${k === std ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></label>
      <label class="v2-feld" id="rw-nd-feld" ${std === "anlage" ? "" : "hidden"}><small>Nutzungsdauer (Jahre)</small><input id="rw-nd" type="number" min="1" max="50" placeholder="z. B. 7"></label></div>
    <label class="v2-feld"><small>Nachweise (Shop-Screenshot, Lieferschein, Mail der Marke) – optional, mehrere möglich</small><input id="rw-dateien" type="file" multiple accept=".pdf,image/*"></label>
    <div class="v2-card-actions"><button class="v2-btn ok" data-act="re-ware-speichern" data-id="${esc(nr)}">📦 Ware-Eingang buchen</button><button class="v2-btn" data-act="re-box-zu">Abbrechen</button></div><div id="rw-msg" class="v2-msg"></div></div>`;
  const sync = () => { const v = $("#rw-verw").value; $("#rw-kat-zeile").hidden = v !== "content"; $("#rw-nd-feld").hidden = $("#rw-kat").value !== "anlage"; };
  $("#rw-verw").addEventListener("change", sync); $("#rw-kat").addEventListener("change", sync); sync();
  box.scrollIntoView({ behavior: "smooth", block: "start" });
}
// Mahnung (Etappe 10): Vorschau mit Frist -> festschreiben (MA-Nummer, PDF) -> Versand mit Vorschau
// ZAHLUNGSERINNERUNG Z1: gleicher Ablauf als Stufe 0 (ZE-Nummer, ohne Zinsen/Gebuehren, Rechnung als 2. Anhang)
async function maForm(nr, frist, erinnerung) {
  const box = $("#re-aktion-box"); if (!box) return;
  frist = frist || 7;
  const v = await jget(`/api/finanzen/rechnungen/${encodeURIComponent(nr)}/mahnung-vorschau?frist_tage=${frist}${erinnerung ? "&erinnerung=true" : ""}`);
  if (!v || !v.ok) { box.innerHTML = `<div class="v2-msg err">${esc((v && v.hinweis) || "Keine Vorschau möglich.")}</div>`; return; }
  if (v.stufe === 0) {
    box.innerHTML = `<h3>Zahlungserinnerung zu ${esc(nr)}</h3><div class="v2-form" style="max-width:560px">
    <label class="v2-feld"><small>Zahlungsfrist (Tage ab heute)</small><input id="ma-frist" type="number" min="1" max="60" value="${frist}"></label>
    <table class="v2-table"><tbody><tr><td>Offener Rechnungsbetrag (fällig ${esc(datumDe(v.faellig_am))})</td><td style="text-align:right">${cent2eur(v.offen_cent)}</td></tr>
      <tr><td><b>Zahlbar bis ${esc(datumDe(v.frist))}</b></td><td style="text-align:right"><b>${cent2eur(v.summe_cent)}</b></td></tr></tbody></table>
    <small class="v2-sub">Freundlich, ohne Zinsen und Gebühren; die Rechnung geht noch einmal mit. Danach ist als Nächstes die 1. Mahnung möglich.</small>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ma-erstellen" data-id="${esc(nr)}" data-val="erinnerung">💬 Zahlungserinnerung festschreiben</button><button class="v2-btn" data-act="re-box-zu">Abbrechen</button></div><div id="ma-msg" class="v2-msg"></div></div>`;
    $("#ma-frist").addEventListener("change", e => maForm(nr, Number(e.target.value) || 7, true));
    box.scrollIntoView({ behavior: "smooth", block: "start" });
    return;
  }
  const zins = (v.zins_abschnitte || []).map(a => `<tr><td><small>Verzugszinsen ${String(a.satz).replace(".", ",")} % p. a. auf ${cent2eur(a.offen_cent)}, ${datumDe(a.von)}–${datumDe(a.bis)} (${a.tage} Tage)</small></td><td style="text-align:right">${cent2eur(a.cent)}</td></tr>`).join("");
  box.innerHTML = `<h3>${esc(v.titel)} zu ${esc(nr)}</h3><div class="v2-form" style="max-width:560px">
    <label class="v2-feld"><small>Zahlungsfrist (Tage ab heute)</small><input id="ma-frist" type="number" min="1" max="60" value="${frist}"></label>
    <table class="v2-table"><tbody><tr><td>Offener Rechnungsbetrag (fällig ${esc(datumDe(v.faellig_am))})</td><td style="text-align:right">${cent2eur(v.offen_cent)}</td></tr>${zins}
      <tr><td>${esc(v.gebuehr_text)}</td><td style="text-align:right">${cent2eur(v.gebuehr_cent)}</td></tr>
      <tr><td><b>Gesamt, zahlbar bis ${esc(datumDe(v.frist))}</b></td><td style="text-align:right"><b>${cent2eur(v.summe_cent)}</b></td></tr></tbody></table>
    <small class="v2-sub">${v.verbraucher ? "Privatkunde: 5 Prozentpunkte über dem Basiszinssatz, 2,50 € Mahnkosten je Mahnung." : "Firmenkunde: 9 Prozentpunkte über dem Basiszinssatz, einmalig 40 € Verzugspauschale."} Danach weitere ${cent2eur(v.tageszins_cent)} Zinsen pro Tag.${v.stufe < 3 ? " Läuft die Frist ohne Zahlung ab, fragt LUNA dich per Telegram nach der nächsten Stufe." : ""}</small>
    <div class="v2-card-actions"><button class="v2-btn danger" data-act="ma-erstellen" data-id="${esc(nr)}">⚠️ ${esc(v.titel)} festschreiben</button><button class="v2-btn" data-act="re-box-zu">Abbrechen</button></div><div id="ma-msg" class="v2-msg"></div></div>`;
  $("#ma-frist").addEventListener("change", e => maForm(nr, Number(e.target.value) || 7));
  box.scrollIntoView({ behavior: "smooth", block: "start" });
}
async function maSendenVorschau(ma, erneut) {
  const box = $("#re-aktion-box"); if (!box) return;
  const v = await jget(`/api/finanzen/mahnungen/${encodeURIComponent(ma)}/versandvorschau`);
  if (!v) { box.innerHTML = emptyRow("Vorschau nicht verfügbar."); return; }
  const artName = v.zusatz_pdf ? "Zahlungserinnerung" : "Mahnung";
  box.innerHTML = `<h3>${artName} ${esc(ma)} ${erneut ? "erneut " : ""}senden</h3>${erneut ? `<div class="v2-msg">Gleiche ${artName} noch einmal – Stufe und Frist bleiben, die Mail wird daran vermerkt.</div>` : ""}<div class="v2-form">
    <div class="v2-kv"><span>Absender</span><b>${esc(v.absender)}</b></div>
    ${empfBaustein("mas", v)}
    <label class="v2-feld"><small>Betreff *</small><input id="mas-betreff" value="${esc(v.betreff)}"></label>
    <label class="v2-feld"><small>Text *</small><textarea id="mas-text" class="v2-inp" rows="8">${esc(v.text)}</textarea></label>
    <div class="v2-kv"><span>Anhang</span><span><a href="/api/finanzen/mahnungen/${encodeURIComponent(ma)}/pdf" target="_blank" rel="noopener">📎 ${esc(v.pdf)}</a>${v.zusatz_pdf ? ` + 📎 ${esc(v.zusatz_pdf)}` : ""}</span></div>${mailBlock("mahnung", ma, v, erneut)}
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ma-senden-jetzt" data-id="${esc(ma)}" ${erneut ? 'data-val="erneut"' : ""} ${sendSperre(v)}>✉️ Jetzt senden</button><button class="v2-btn" data-act="re-box-zu">Abbrechen</button></div><div id="mas-msg" class="v2-msg"></div></div>`;
  box.scrollIntoView({ behavior: "smooth", block: "start" });
}
function reBezahltForm(nr) {
  const box = $("#re-aktion-box"); if (!box) return;
  box.innerHTML = `<h3>Zahlung erfassen</h3><div class="v2-form" style="max-width:420px">
    <div class="v2-an-zeile"><label class="v2-feld"><small>Zahlungsdatum</small><input id="rez-datum" type="date" value="${heuteIso()}"></label>
      <label class="v2-feld"><small>Betrag (leer = offener Rest)</small><input id="rez-betrag" inputmode="decimal" placeholder="z. B. 1.020,00"></label></div>
    <label class="v2-feld"><small>Notiz</small><input id="rez-notiz" placeholder="z. B. Überweisung comdirect"></label><div id="rez-zuord"></div>
    ${RE_DETAIL && (RE_DETAIL.mahnungen || []).length ? `<label class="v2-feld"><small>Zusätzlich gezahlte Verzugszinsen/Mahnkosten (€)</small><input id="rez-neben" inputmode="decimal" placeholder="z. B. 45,80"></label>` : ""}
    <div class="v2-card-actions"><button class="v2-btn ok" data-act="re-bezahlt" data-id="${esc(nr)}">💶 Zahlung buchen</button><button class="v2-btn" data-act="re-box-zu">Abbrechen</button></div><div id="rez-msg" class="v2-msg"></div></div>`;
  zehnTageVerdrahten("rez-datum", "rez-zuord");
}

/* =========================== Belege / Eingangsrechnungen (KUNDEN_FINANZEN Etappe 6) =========================== */
// Hochladen (Ziehen, Auswahl, Kamera) oder an LUNA weiterleiten -> lokal auslesen -> Vorschlag -> CEO bucht.
const BL_STATUS = { zu_pruefen: ["Zu prüfen", "wartet"], gebucht: ["Gebucht", "ok"], verworfen: ["Verworfen", "neutral"] };
const blBadge = (st) => { const [l, c] = BL_STATUS[st] || [st, "neutral"]; return `<span class="v2-badge ${c}">${esc(l)}</span>`; };
const TQ = { "xml": "E-Rechnung (XML)", "pdf-text": "PDF-Text", "ocr": "Texterkennung (Scan/Foto)", "mail": "Rechnung im Mailtext", "leer": "kein Text erkannt" };
let BL_KAT = {}, BL_KAT_EIN = {};
RENDER.belege = renderBelege;
async function renderBelege(meldung) {
  const sub = SUBTAB.belege || "pruefen";
  const d = await jget("/api/finanzen/belege") || { belege: [], kategorien: {} };
  BL_KAT = d.kategorien || {}; BL_KAT_EIN = d.kategorien_einnahme || {};
  const alle = d.belege || [];
  const liste = sub === "pruefen" ? alle.filter(b => b.status === "zu_pruefen") : sub === "gebucht" ? alle.filter(b => b.status === "gebucht") : alle;
  const jahr = String(new Date().getFullYear());
  const gebuchtJahr = alle.filter(b => b.status === "gebucht" && b.art !== "einnahme" && String(b.rechnungsdatum || "").startsWith(jahr));
  const rows = liste.map(b => `<tr class="klick" data-act="bl-detail" data-id="${esc(b.nummer)}"><td><b>${esc(b.nummer)}</b>${b.quelle === "mail" ? " ✉️" : ""}${b.e_rechnung ? " <small>E-Rechnung</small>" : ""}</td><td>${esc(b.lieferant || b.dateiname)}</td><td>${esc(datumDe(b.rechnungsdatum))}</td><td style="text-align:right${b.art === "einnahme" ? ";color:var(--v2-green)" : ""}">${b.betrag_cent != null ? (b.art === "einnahme" ? "+" : "") + cent2eur(b.betrag_cent) : "–"}</td><td>${b.art === "einnahme" ? "Gutschrift (Einnahme)" : b.aufgeteilt > 1 ? `aufgeteilt (${b.aufgeteilt})${b.teils_privat ? " · teils privat" : ""}` : esc(BL_KAT[b.kategorie] || "")}</td><td>${blBadge(b.status)}${b.bezahlt_am ? " 💶" : b.bezahlt_cent ? " <small>teilw. bezahlt</small>" : ""}</td></tr>`).join("");
  const upload = `<div class="v2-bl-drop" id="bl-drop"><b>Rechnungen hierher ziehen</b><small>PDF, E-Rechnung (XML), Foto, gespeicherte Mails (.eml/.mbox) · bis 15 MB · mehrere auf einmal</small>
    <div class="v2-card-actions" style="justify-content:center"><label class="v2-btn pri">📄 Dateien wählen<input id="bl-datei" type="file" multiple accept=".pdf,.xml,.eml,.mbox,message/rfc822,image/*" hidden></label>
    <label class="v2-btn">📷 Foto aufnehmen<input id="bl-kamera" type="file" accept="image/*" capture="environment" hidden></label></div>
    <small class="v2-sub">Oder Rechnungen per Mail an <b>luna.hanserautisch@gmail.com</b> weiterleiten — LUNA übernimmt sie automatisch (nur von deinen Adressen).</small>
    <div id="bl-msg" class="v2-msg" style="white-space:pre-wrap">${meldung ? esc(meldung) : ""}</div></div>`;
  const body = `${tile("Beleg hinzufügen", upload, "w12")}
    ${kpiTile("Zu prüfen", String(alle.filter(b => b.status === "zu_pruefen").length), null, "warten auf dich")}
    ${kpiTile("Ausgaben " + jahr, cent2eur(gebuchtJahr.reduce((x, b) => x + (b.betrag_cent || 0), 0)), null, `${gebuchtJahr.length} gebuchte Belege`)}
    ${kpiTile("Unbezahlt", String(alle.filter(b => b.status === "gebucht" && !b.bezahlt_am).length), null, "gebucht, noch offen")}
    ${tile(sub === "pruefen" ? "Zu prüfen" : sub === "gebucht" ? "Gebucht" : "Alle Belege", rows ? `<table class="v2-table"><thead><tr><th>Nr.</th><th>Lieferant / Datei</th><th>Datum</th><th style="text-align:right">Betrag</th><th>Kategorie</th><th>Status</th></tr></thead><tbody>${rows}</tbody></table>` : emptyRow(sub === "pruefen" ? "Nichts zu prüfen." : "Noch keine Belege."), "w12")}`;
  $("#v2-app").innerHTML = secHead("Belege & Eingangsrechnungen") + tabs("belege", [["pruefen", "Zu prüfen"], ["gebucht", "Gebucht"], ["alle", "Alle"]]) + `<div class="v2-grid">${body}</div>`;
  const drop = $("#bl-drop");
  ["dragenter", "dragover"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add("aktiv"); }));
  ["dragleave", "drop"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove("aktiv"); }));
  drop.addEventListener("drop", e => blHochladen([...e.dataTransfer.files]));
  $("#bl-datei").addEventListener("change", e => blHochladen([...e.target.files]));
  $("#bl-kamera").addEventListener("change", e => blHochladen([...e.target.files]));
}
function blLesen(datei) {                        // -> {name, daten: base64}; grosse Fotos im Browser verkleinern
  return new Promise((ok, nein) => {
    const alsB64 = (blob, name) => { const r = new FileReader(); r.onload = () => ok({ name, daten: String(r.result).split(",")[1] }); r.onerror = nein; r.readAsDataURL(blob); };
    if (/^image\/(jpeg|png|webp)$/.test(datei.type) && datei.size > 2500000) {
      const img = new Image(), url = URL.createObjectURL(datei);
      img.onload = () => { const f = Math.min(1, 2400 / Math.max(img.width, img.height)); const c = document.createElement("canvas"); c.width = Math.round(img.width * f); c.height = Math.round(img.height * f);
        c.getContext("2d").drawImage(img, 0, 0, c.width, c.height); URL.revokeObjectURL(url); c.toBlob(b => alsB64(b, datei.name.replace(/\.\w+$/, "") + ".jpg"), "image/jpeg", 0.88); };
      img.onerror = () => { URL.revokeObjectURL(url); alsB64(datei, datei.name); };
      img.src = url;
    } else alsB64(datei, datei.name);
  });
}
async function blHochladen(dateien) {
  if (!dateien.length) return;
  const msg = $("#bl-msg"); if (msg) { msg.className = "v2-msg"; msg.textContent = `⏳ ${dateien.length} Datei(en) werden ausgelesen …`; }
  const zeilen = [];
  for (let i = 0; i < dateien.length; i += 5) {                      // in kleinen Paketen senden
    const paket = await Promise.all(dateien.slice(i, i + 5).map(blLesen));
    const r = await jpost("/api/finanzen/belege/hochladen", { dateien: paket });
    if (!r) { zeilen.push("Upload fehlgeschlagen (Verbindung oder Datei zu groß)."); continue; }
    (r.ergebnisse || []).forEach(e => zeilen.push(e.ok ? (e.doppelt ? `${e.name}: schon vorhanden als ${e.nummer}` : `${e.name} → ${e.nummer} (${TQ[e.text_quelle] || e.text_quelle})`) : `${e.name}: ${e.hinweis}`));
  }
  SUBTAB.belege = "pruefen";
  return renderBelege(zeilen.join("\n"));
}
// Etappe 27: Erzielt-Zeitraeume einer Plattform-Auszahlung (Information; die EUeR zaehlt den Bankeingang)
const datumKurz = (iso) => iso ? `${iso.slice(8, 10)}.${iso.slice(5, 7)}.${iso.slice(0, 4)}` : "";
const fremdTxt = (c, w) => `${(Number(c || 0) / 100).toLocaleString("de-DE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${w === "USD" ? "$" : esc(w || "")}`;
function blPlattform(nr, b, f) {
  const a = b.plattform, eur = f && f.betrag_cent;
  const summe = a ? a.posten.reduce((s, p) => s + p.betrag_cent, 0) : 0;
  const zeilen = a ? a.posten.map(p => `<tr><td>${esc(datumKurz(p.von))} – ${esc(datumKurz(p.bis))}</td><td class="num">${fremdTxt(p.betrag_cent, a.waehrung)}</td><td class="num">${eur ? cent2eur(Math.round(eur * p.betrag_cent / (summe || 1))) : "–"}</td><td><small class="v2-sub">${esc(p.referenz || p.text || "")}</small></td></tr>`).join("") : "";
  const quelle = a ? (a.quelle === "hand" ? "von Hand erfasst" : "aus dem Meta-PDF gelesen") : "";
  const form = `<details class="v2-bl-posten-form" ${a ? "" : "open"}><summary>${a ? "Zeiträume von Hand korrigieren" : "Zeiträume eintragen"}</summary><div class="v2-form">
      <small class="v2-sub">Je Zeile ein Posten: <b>von–bis Betrag</b>, z. B. <code>01.11.2025-30.11.2025 98,87</code>. Maßgeblich ist der Zahlungsbeleg von Meta.</small>
      <textarea id="bl-posten" rows="4" class="v2-inp" placeholder="01.11.2025-30.11.2025 98,87&#10;01.12.2025-31.12.2025 47,29">${a && a.quelle === "hand" ? esc(a.posten.map(p => `${datumKurz(p.von)}-${datumKurz(p.bis)} ${(p.betrag_cent / 100).toFixed(2).replace(".", ",")}`).join("\n")) : ""}</textarea>
      <div class="v2-an-zeile"><label class="v2-feld"><small>Zahlungs-ID</small><input id="bl-posten-id" class="v2-inp" value="${esc((a && a.zahlungs_id) || (f && f.rechnungsnummer) || "")}"></label>
      <label class="v2-feld"><small>Währung</small><input id="bl-posten-wg" class="v2-inp" value="${esc((a && a.waehrung) || "USD")}" maxlength="3"></label></div>
      <button class="v2-btn sm" data-act="bl-posten" data-id="${esc(nr)}">Zeiträume speichern</button></div></details>`;
  return `<h3>Erzielt-Zeiträume</h3>${a ? `<div class="v2-tab-scroll"><table class="v2-table"><thead><tr><th>Erzielt</th><th class="num">Betrag</th><th class="num">anteilig €</th><th>Referenz</th></tr></thead><tbody>${zeilen}</tbody></table></div>
    <small class="v2-sub">${quelle} · Summe ${fremdTxt(summe, a.waehrung)}${a.betrag_cent && a.betrag_cent !== summe ? ` · <b style="color:var(--v2-red)">passt nicht zur Auszahlung ${fremdTxt(a.betrag_cent, a.waehrung)}</b>` : ""}. Nur Information — die EÜR zählt den Bankeingang am Zahlungstag.</small>` : `<small class="v2-sub">Für diese Einnahme sind keine Zeiträume bekannt.</small>`}${form}`;
}
async function blDetail(nr, meldung, fehler) {
  openModal(nr, `<div class="v2-empty">Lade…</div>`, true);
  const d = await jget("/api/finanzen/belege/" + encodeURIComponent(nr));
  const b = d && d.beleg; if (!b) return openModal(nr, emptyRow("Beleg nicht gefunden."), true);
  BL_KAT = d.kategorien || BL_KAT; BL_KAT_EIN = d.kategorien_einnahme || BL_KAT_EIN;
  const f = Object.keys(b.felder || {}).length ? b.felder : null, v = b.vorschlag || {};
  const art = (f ? f.art : v.art) || "ausgabe", ein = art === "einnahme";
  const lz = (v.zahlung || {}).status === "lastschrift" ? (v.zahlung.datum || "") : "";
  if (lz && lz <= heuteIso()) BL_ZAHL_DATUM[nr] = lz; else delete BL_ZAHL_DATUM[nr];
  const w = (k) => f ? (k === "betrag" ? cent2feld(f.betrag_cent) : f[k] || "") : (v[k] || "");
  const src = `/api/finanzen/belege/${encodeURIComponent(nr)}/datei`;
  const vorschau = (b.mime || "").startsWith("image/") ? `<img src="${src}" alt="Beleg" class="v2-bl-bild">`
    : b.mime === "application/pdf" ? `<div class="v2-bl-vorschau"><iframe src="${src}" class="v2-bl-pdf" title="Beleg"></iframe></div><a class="v2-bl-gross" href="${src}" target="_blank" rel="noopener">📄 Beleg groß öffnen</a>` : `<pre class="v2-mail-text">${esc(b.text || "")}</pre>`;
  const quelle = { "e-rechnung": "E-Rechnung (exakt)", regeln: "Schnell-Erkennung", backoffice: "LUNA-Backoffice (lokale KI)" }[v.quelle] || v.quelle || "";
  const kiLaeuft = !f && v.quelle !== "backoffice" && v.quelle !== "e-rechnung" && ["neu", "in_arbeit"].includes(d.ki_status);
  const katOpt = Object.entries(ein ? BL_KAT_EIN : BL_KAT).map(([k, l]) => `<option value="${esc(k)}" ${w("kategorie") === k ? "selected" : ""}>${esc(l)}</option>`).join("");
  const lief = (d.lieferanten || []).map(l => `<option value="${esc(firmaOption(l))}">`).join("");
  const fv = d.firma_vorschlag || {};
  const liefWert = fv.nummer ? firmaOption(fv) : w("lieferant");
  const gesperrt = b.status === "verworfen" ? "disabled" : "";
  const lbl = { eingang_angelegt: "Eingegangen", eingang_vorschlag: "Vorschlag", eingang_gebucht: "Gebucht", eingang_bezahlt: "Zahlung", eingang_zahlung_storniert: "Zahlung storniert", eingang_verworfen: "Verworfen" };
  const rest = f ? f.betrag_cent - (b.bezahlt_cent || 0) : 0;
  const zahlungen = (b.zahlungen || []).map((z, i) => `<div class="v2-list-row${z.storniert ? " v2-fin-storno" : ""}"><span>💶</span><div class="grow"><b>${cent2eur(z.betrag_cent)}</b><small>${esc(datumDe(z.datum))}${z.zuordnung_jahr ? " · zugeordnet " + esc(z.zuordnung_jahr) : ""}${z.notiz ? " · " + esc(z.notiz) : ""}${z.storniert ? " · storniert: " + esc(z.storno_grund || "") : ""}</small></div>${!z.storniert ? `<button class="v2-btn" data-act="bl-zahlung-storno" data-id="${esc(nr)}" data-val="${i}" title="Falsch erfasste Zahlung zurücknehmen">↶</button>` : ""}</div>`).join("");
  const verlauf = (b.verlauf || []).slice().reverse().map(x => `<div class="v2-list-row"><div class="grow"><b>${esc(lbl[x.typ] || x.typ)}${x.quelle ? " (" + esc(x.quelle) + ")" : ""}${x.datum ? " " + esc(datumDe(x.datum)) : ""}</b><small>${esc(zeit(x.ts))} · ${esc(x.von || "")}${x.grund ? " · " + esc(x.grund) : ""}</small></div></div>`).join("");
  openModal(`${nr} · ${b.dateiname}`, `${meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}" style="white-space:pre-wrap">${esc(meldung)}</div>` : ""}
    <div class="v2-an-detail"><div>
      ${vorschau}
      ${(b.belege || []).length > 1 ? `<h3>Weitere Dateien</h3>${b.belege.slice(1).map((x, i) => `<div class="v2-list-row"><span>${x.rolle === "zahlungsnachweis" ? "🧾" : "✉️"}</span><div class="grow"><a href="${src}?i=${i + 1}" target="_blank" rel="noopener">${esc(x.name || (x.pfad || "").split("/").pop().slice(17))}</a><small>${x.rolle === "zahlungsnachweis" ? "Zahlungsnachweis" : "Original-Mail (unverändert)"}</small></div></div>`).join("")}` : ""}
      <div class="v2-kv"><span>Eingang</span><b>${esc(zeit(b.eingegangen))} · ${b.quelle === "mail" ? "per Mail" : "Upload"} · ${esc(TQ[b.text_quelle] || b.text_quelle)}</b></div>
      ${ein ? blPlattform(nr, b, f) : ""}
      <h3>Zweck / Begründung</h3><div class="v2-form"><textarea id="bl-zweck" rows="2" class="v2-inp" maxlength="500" placeholder="Wofür wurde das gekauft? (betriebliche Veranlassung – z. B. „Schuhe für den Medizincheck-Dreh im Athleticum“)">${esc(b.zweck || "")}</textarea>
        <button class="v2-btn sm" data-act="bl-zweck" data-id="${esc(nr)}">Zweck speichern</button><small class="v2-sub">Steht mit im Export für den Steuerberater. Schreibst du beim Weiterleiten etwas über die Mail, übernimmt LUNA es automatisch.</small></div>
      <h3>Verlauf</h3>${verlauf}
    </div><div>
      <div class="v2-kv"><span>Status</span>${blBadge(b.status)}${b.bezahlt_am ? ` <span class="v2-badge ok">bezahlt ${esc(datumDe(b.bezahlt_am))}</span>` : b.bezahlt_cent ? ` <span class="v2-badge wartet">teilweise bezahlt · offen ${esc(cent2eur(rest))}</span>` : ""}</div>
      ${!f ? `<div class="v2-kv"><span>Vorschlag von</span><b>${esc(quelle)}${kiLaeuft ? " · KI liest noch …" : ""}</b></div>` : ""}
      ${kiLaeuft ? `<button class="v2-btn" data-act="bl-detail" data-id="${esc(nr)}">🔄 KI-Vorschlag abholen</button>` : ""}
      ${!f && (v.hinweise || []).length ? `<div class="v2-msg" style="margin:8px 0">${v.hinweise.map(h => "⚠️ " + esc(h)).join("<br>")}</div>` : ""}
      ${!f && v.kurs ? `<div class="v2-msg" style="margin:8px 0">💱 Euro-Betrag nach <b>EZB-Referenzkurs</b> vom ${esc(datumDe(v.kurs.tag))} vorgeschlagen: ${esc(v.betrag_fremd || "")} ${esc(v.kurs.waehrung)} ÷ ${esc(String(v.kurs.kurs).replace(".", ","))} = <b>${esc(v.betrag)} €</b>. Weicht die Abbuchung laut Kontoauszug ab, einfach den Betrag ändern.</div>` : ""}
      ${!f && v.waehrung && v.waehrung !== "EUR" && !v.kurs ? `<div class="v2-msg err" style="margin:8px 0">Betrag in ${esc(v.waehrung)}: ${esc(v.betrag_fremd || "?")}. Bitte den <b>Euro-Betrag</b> eintragen, der auf dem Konto angekommen bzw. abgebucht worden ist (Kontoauszug) — nur der zählt in der EÜR.</div>` : ""}
      <h3>${f ? "Gebucht (korrigierbar)" : "Prüfen & buchen"}</h3><div class="v2-form">
        <label class="v2-feld"><small>Art *</small><select id="bl-art" ${gesperrt}><option value="ausgabe" ${ein ? "" : "selected"}>Ausgabe — wir zahlen (Eingangsrechnung)</option><option value="einnahme" ${ein ? "selected" : ""}>Einnahme — wir bekommen Geld (Gutschrift, z. B. Facebook-Monetarisierung)</option></select></label>
        <label class="v2-feld"><small id="bl-lief-lbl">${ein ? "Von (Aussteller der Gutschrift) *" : "Lieferant *"}</small><input id="bl-lieferant" list="bl-lieferanten" value="${esc(liefWert)}" ${gesperrt}><datalist id="bl-lieferanten">${lief}</datalist>
          <small class="v2-sub">${fv.nummer ? `Stammdaten: <b>${esc(fv.anzeige)}</b>${f ? "" : " (vorgeschlagen)"} – anderen aus der Liste wählen oder Namen tippen` : "Kein Treffer in den Stammdaten – beim Buchen wird der Lieferant mit eigener Nummer angelegt"}</small></label>
        <div class="v2-an-zeile"><label class="v2-feld"><small>Rechnungsnummer</small><input id="bl-nr" value="${esc(w("rechnungsnummer"))}" ${gesperrt}></label>
          <label class="v2-feld"><small>Rechnungsdatum *</small><input id="bl-datum" type="date" value="${esc(w("rechnungsdatum"))}" ${gesperrt}></label>
          <label class="v2-feld"><small>Fällig am</small><input id="bl-faellig" type="date" value="${esc(w("faellig_am"))}" ${gesperrt}></label></div>
        <div class="v2-an-zeile"><label class="v2-feld"><small>Betrag brutto (€) *</small><input id="bl-betrag" inputmode="decimal" value="${esc(w("betrag"))}" ${gesperrt}></label>
          <label class="v2-feld" style="grid-column: span 2"><small>Kategorie (EÜR) *</small><select id="bl-kat" ${gesperrt}><option value="">— wählen —</option>${katOpt}</select></label></div>
        <label class="v2-feld" id="bl-nd-feld" ${w("kategorie") === "anlage" ? "" : "hidden"}><small>Nutzungsdauer in Jahren * (Computer/Software: 1 = sofort voll absetzbar · Foto/Video-Technik: 7)</small><input id="bl-nd" type="number" min="1" max="50" value="${esc(String((f && f.nutzungsdauer_jahre) || ""))}" ${gesperrt}></label>
        <label class="v2-feld"><small>Leistung / was wurde gekauft</small><input id="bl-leistung" value="${esc(w("leistung"))}" ${gesperrt}></label>
        <div id="bl-pos-wrap" ${ein ? "hidden" : ""}><label class="v2-modlbl"><input type="checkbox" id="bl-pos-an" ${blPosStart(f, v).length > 1 ? "checked" : ""} ${gesperrt}> In Positionen aufteilen (z. B. private Artikel herausnehmen)</label>
          <div id="bl-pos-block"><div class="v2-bl-pos v2-bl-pos-kopf"><span>Position</span><span>Betrag brutto</span><span>Kategorie</span><span>ND</span><span></span></div>
          <div id="bl-pos">${blPosStart(f, v).map(blPosZeile).join("")}</div>
          <div class="v2-card-actions"><button class="v2-btn sm" data-act="bl-pos-neu">+ Position</button><button class="v2-btn sm" data-act="bl-pos-diff">Differenz als Position</button></div>
          <div id="bl-pos-summe" class="v2-sub"></div></div></div>
        <label class="v2-feld"><small>Notiz</small><input id="bl-notiz" value="${esc(f ? f.notiz || "" : v.kurs_notiz || (v.betrag_fremd ? `${v.betrag_fremd} ${v.waehrung} laut Beleg` : ""))}" ${gesperrt}></label>
        ${!f && b.status !== "verworfen" ? blZahlungBlock(v) : ""}
        ${b.status !== "verworfen" ? `<div class="v2-card-actions"><button class="v2-btn pri" data-act="bl-buchen" data-id="${esc(nr)}">✔ ${f ? "Korrektur buchen" : "Buchen"}</button>
          ${f && rest !== 0 ? `<button class="v2-btn ok" data-act="bl-bezahlt-form" data-id="${esc(nr)}">💶 ${ein ? "Geldeingang erfassen" : "Zahlung erfassen"}</button>` : ""}
          ${!f ? `<button class="v2-btn" data-act="bl-verwerfen" data-id="${esc(nr)}">Kein Beleg / verwerfen</button><button class="v2-btn" data-act="bl-nachweis" data-id="${esc(nr)}">🧾 Ist Zahlungsnachweis zu …</button>` : ""}</div>` : `<div class="v2-msg">Verworfen: ${esc(b.grund || "")}</div><div class="v2-card-actions"><button class="v2-btn" data-act="bl-reaktivieren" data-id="${esc(nr)}">↺ Verwerfen zurücknehmen …</button></div>`}
        <div id="bl-form-msg" class="v2-msg"></div></div>
      <div id="bl-aktion-box"></div>
      ${zahlungen ? `<h3>Zahlungen</h3>${zahlungen}` : ""}
      ${ein ? `<div class="v2-msg" style="margin:8px 0">Gutschrift = Einnahme: zählt zum Umsatz und zur Kleinunternehmer-Grenze. Achtung: Weist die Gutschrift <b>Umsatzsteuer</b> aus, kannst du sie dem Finanzamt schulden (§ 14c UStG), solange du nicht widersprichst — dann dem Aussteller widersprechen und im Konto „Kleinunternehmer“ hinterlegen.</div>` : ""}
      <small class="v2-sub">Kleinunternehmer: Der Bruttobetrag ist die Ausgabe (kein Vorsteuerabzug). Über 800 € ist es kein geringwertiges Wirtschaftsgut, sondern ein Anlagegut (Abschreibung). Das Original bleibt unverändert archiviert.</small>
    </div></div>`, true);
  const kt = $("#bl-kat"); if (kt) kt.addEventListener("change", () => { const nd = $("#bl-nd-feld"); if (nd) nd.hidden = kt.value !== "anlage" || blPosAktiv(); });
  const pw = $("#bl-pos-wrap"); if (pw) { pw.addEventListener("input", blPosSync); pw.addEventListener("change", blPosSync); }
  const bb = $("#bl-betrag"); if (bb) bb.addEventListener("input", blPosSync);
  blPosSync();
  const at = $("#bl-art"); if (at && kt) at.addEventListener("change", () => {              // Kategorien je Art umschalten
    const e = at.value === "einnahme", liste = e ? BL_KAT_EIN : BL_KAT;
    const pw2 = $("#bl-pos-wrap"); if (pw2) { pw2.hidden = e; if (e) $("#bl-pos-an").checked = false; blPosSync(); }
    kt.innerHTML = (e ? "" : `<option value="">— wählen —</option>`) + Object.entries(liste).map(([k, l]) => `<option value="${esc(k)}">${esc(l)}</option>`).join("");
    $("#bl-lief-lbl").textContent = e ? "Von (Aussteller der Gutschrift) *" : "Lieferant *"; kt.dispatchEvent(new Event("change")); });
}
// Etappe 11: Positionen einer Rechnung -- einzeln kategorisieren, private Artikel herausnehmen
const blPosStart = (f, v) => f && f.aufteilung && f.aufteilung.length ? f.aufteilung.map(t => ({ text: t.text, betrag: cent2feld(t.betrag_cent), kategorie: t.kategorie, nutzungsdauer_jahre: t.nutzungsdauer_jahre }))
  : !f && (v.positionen || []).length ? v.positionen.map(p => ({ text: p.text, betrag: p.betrag, kategorie: p.kategorie || v.kategorie || "" })) : [];
function blPosZeile(p) {
  p = p || {};
  const opt = Object.entries(BL_KAT).map(([k, l]) => `<option value="${esc(k)}" ${p.kategorie === k ? "selected" : ""}>${esc(l)}</option>`).join("");
  return `<div class="v2-bl-pos"><input class="bp-text" value="${esc(p.text || "")}" placeholder="Artikel / Leistung"><input class="bp-betrag" inputmode="decimal" value="${esc(p.betrag || "")}" placeholder="0,00">
    <select class="bp-kat"><option value="">— Kategorie —</option><option value="privat" ${p.kategorie === "privat" ? "selected" : ""}>🏠 privat – nicht absetzbar</option>${opt}</select>
    <input class="bp-nd" type="number" min="1" max="50" value="${esc(String(p.nutzungsdauer_jahre || ""))}" placeholder="Jahre" title="Nutzungsdauer (nur Anlagegut)"><button class="v2-icon" data-act="bl-pos-weg" title="Position entfernen">✕</button></div>`;
}
const blPosAktiv = () => !!($("#bl-pos-an") || {}).checked && !($("#bl-pos-wrap") || {}).hidden;
const blPosWerte = () => [...document.querySelectorAll("#bl-pos .v2-bl-pos")].map(z => ({ text: $(".bp-text", z).value.trim(), betrag: $(".bp-betrag", z).value.trim(), kategorie: $(".bp-kat", z).value, nutzungsdauer_jahre: $(".bp-nd", z).value }));
const feld2cent = (s) => {                         // „1.234,56“, „241,80“ und „241.80“ (Punkt als Dezimalzeichen)
  let t = String(s || "").trim().replace(/[€\s]/g, "");
  t = /^-?\d+\.\d{1,2}$/.test(t) ? t : t.replace(/\./g, "").replace(",", ".");
  const n = Number(t); return t && isFinite(n) ? Math.round(n * 100) : 0;
};
function blPosSync() {
  const an = blPosAktiv(), blk = $("#bl-pos-block"); if (!blk) return;
  blk.hidden = !an;
  const katFeld = $("#bl-kat") && $("#bl-kat").closest("label"); if (katFeld) katFeld.hidden = an;
  const nd = $("#bl-nd-feld"); if (nd) nd.hidden = an || ($("#bl-kat") || {}).value !== "anlage";
  document.querySelectorAll("#bl-pos .v2-bl-pos").forEach(z => { $(".bp-nd", z).style.visibility = $(".bp-kat", z).value === "anlage" ? "visible" : "hidden"; });
  if (!an) return;
  const w = blPosWerte(), summe = w.reduce((x, p) => x + feld2cent(p.betrag), 0), gesamt = feld2cent(($("#bl-betrag") || {}).value);
  const privat = w.filter(p => p.kategorie === "privat").reduce((x, p) => x + feld2cent(p.betrag), 0), diff = gesamt - summe;
  $("#bl-pos-summe").innerHTML = `Summe Positionen <b>${cent2eur(summe)}</b> · Rechnungsbetrag <b>${cent2eur(gesamt)}</b>${diff ? ` · <span style="color:var(--v2-red)">Differenz ${cent2eur(diff)}</span> (z. B. Versand, Rabatt)` : " · ✓ passt"}${privat ? ` · davon privat ${cent2eur(privat)} → absetzbar ${cent2eur(summe - privat)}` : ""}`;
}
// CEO 2026-11-06: Bezahlt-Hinweis vom Beleg (PayPal, Quittung, Lastschrift) als Vorschlag – mitgebucht wird nur mit Haken
let BL_ZAHL_DATUM = {};
function blZahlungBlock(v) {
  const z = v.zahlung || {}, heute = heuteIso();
  const datum = z.datum || (z.status === "bezahlt" ? v.rechnungsdatum : "") || heute;
  const zukunft = datum > heute, an = (z.status === "bezahlt" || z.status === "lastschrift") && !zukunft;
  const weg = z.weg ? ` (${esc(z.weg)})` : "";
  const info = z.status === "bezahlt" ? `💶 Laut Beleg schon bezahlt${weg}${z.datum ? "" : " – Datum aus dem Rechnungsdatum, bitte prüfen"}.`
    : z.status === "lastschrift" ? (zukunft ? `🏦 Lastschrift angekündigt für <b>${esc(datumDe(datum))}</b> – an dem Tag <b>bucht LUNA den Beleg selbst</b> und erfasst die Zahlung. Du musst nichts tun; buchst du vorher selbst, erfasst LUNA am Tag nur die Zahlung.`
      : `🏦 Lastschrift am <b>${esc(datumDe(datum))}</b> – schon vorbei, Zahlung kann gleich mitgebucht werden.`) : "";
  return `${info ? `<div class="v2-msg" style="margin:8px 0">${info}</div>` : ""}
    <div class="v2-an-zeile"><label class="v2-modlbl" style="grid-column: span 2"><input type="checkbox" id="bl-bz-an" ${an ? "checked" : ""} ${zukunft && z.status === "lastschrift" ? "disabled" : ""}> Schon bezahlt – Zahlung gleich mitbuchen</label>
      <label class="v2-feld"><small>Bezahlt am</small><input id="bl-bz-datum" type="date" max="${esc(heute)}" value="${esc(zukunft ? heute : datum)}"></label></div>
    <input type="hidden" id="bl-bz-notiz" value="${esc(z.weg ? `laut Beleg: ${z.weg}` : "laut Beleg")}">`;
}
function blBezahltForm(nr) {
  const box = $("#bl-aktion-box"); if (!box) return;
  box.innerHTML = `<h3>Zahlung erfassen</h3><div class="v2-form" style="max-width:420px">
    <div class="v2-an-zeile"><label class="v2-feld"><small>Bezahlt am</small><input id="blz-datum" type="date" value="${esc(BL_ZAHL_DATUM[nr] || heuteIso())}"></label>
      <label class="v2-feld"><small>Betrag (leer = offener Rest)</small><input id="blz-betrag" inputmode="decimal" placeholder="Rest"></label></div>
    <label class="v2-feld"><small>Notiz</small><input id="blz-notiz" placeholder="z. B. PayPal, Kreditkarte" value="${BL_ZAHL_DATUM[nr] ? "Lastschrift laut Beleg" : ""}"></label><div id="blz-zuord"></div>
    <div class="v2-card-actions"><button class="v2-btn ok" data-act="bl-bezahlt" data-id="${esc(nr)}">💶 Zahlung buchen</button><button class="v2-btn" data-act="bl-box-zu">Abbrechen</button></div><div id="blz-msg" class="v2-msg"></div></div>`;
  zehnTageVerdrahten("blz-datum", "blz-zuord");
  box.scrollIntoView({ behavior: "smooth", block: "start" });
}
async function blBuchen(nr, trotz) {
  const lf = firmaAusText($("#bl-lieferant").value);
  const felder = { lieferant: lf.name, lieferant_firma: lf.firma, rechnungsnummer: $("#bl-nr").value.trim(), rechnungsdatum: $("#bl-datum").value, faellig_am: $("#bl-faellig").value,
    betrag: $("#bl-betrag").value.trim(), kategorie: $("#bl-kat").value, leistung: $("#bl-leistung").value.trim(), notiz: $("#bl-notiz").value.trim(), trotz_doppelt: !!trotz, art: $("#bl-art").value,
    nutzungsdauer_jahre: $("#bl-kat").value === "anlage" ? $("#bl-nd").value : "" };
  if (blPosAktiv()) felder.aufteilung = blPosWerte().filter(p => p.text || p.betrag);
  const bz = $("#bl-bz-an"), bezahlt = bz && bz.checked && !bz.disabled ? { datum: $("#bl-bz-datum").value, notiz: $("#bl-bz-notiz").value } : null;
  const r = await jpost(`/api/finanzen/belege/${encodeURIComponent(nr)}/buchen`, { felder, bezahlt });
  if (!r) return kundenMsg("bl-form-msg", "Keine Verbindung zum Server.", false);
  if (!r.ok && /schon als/.test(r.hinweis || "") && confirm(r.hinweis + "\n\nTrotzdem buchen?")) return blBuchen(nr, true);
  if (!r.ok) return kundenMsg("bl-form-msg", r.hinweis || "Fehler.", false);
  if (AKTIV === "belege") renderBelege();
  const zm = r.zahlung ? ` · Zahlung am ${datumDe(r.zahlung.bezahlt_am || bezahlt.datum)} erfasst` : r.zahlung_hinweis ? ` · ⚠️ ${r.zahlung_hinweis}` : "";
  return blDetail(nr, `Gebucht: ${r.felder.lieferant} · ${cent2eur(r.felder.betrag_cent)} · ${r.felder.art === "einnahme" ? "Einnahme (Gutschrift)" : BL_KAT[r.felder.kategorie] || r.felder.kategorie}${zm}`, !!r.zahlung_hinweis);
}

/* =========================== Finanzen (KUNDEN_FINANZEN Etappe 7) =========================== */
// Übersicht über alles (Kennzahlen, Monatsverlauf, offene Posten, Pipeline, To-dos), Journal nach Zahlungsdatum,
// EÜR, Anlageverzeichnis und Buchungen ohne Beleg (Eigenbelege, z. B. Plattform-Auszahlungen).
let FIN_JAHR = 0, FIN_KAT = null, FIN_ZEIT = "jahr";
const FIN_ACT = { rechnung: "re-detail", beleg: "bl-detail", eigenbeleg: "eb-detail", afa: "bl-detail", ware: "re-detail" };
const FIN_MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"];
const finZeitName = (z, j) => z === "jahr" ? String(j) : z[0] === "q" ? `Q${z[1]} ${j}` : `${FIN_MONATE[Number(z.slice(1)) - 1]} ${j}`;
function finDelta(jetzt, vor, weniger_ist_gut) {
  if (!vor) return null; const p = Math.round((jetzt - vor) / Math.abs(vor) * 100);
  return { up: weniger_ist_gut ? p <= 0 : p >= 0, text: (p >= 0 ? "+" : "") + p + " % zum Vorjahr" };
}
// Kennzahl-Kachel, die per Klick die Buchungen dahinter zeigt (Drill-down, Etappe 8)
function finKpi(title, big, delta, sub, drill) {
  const d = delta ? `<span class="delta ${delta.up ? "up" : "down"}">${delta.up ? "↗" : "↘"} ${esc(delta.text)}</span>` : "";
  return `<div class="v2-tile klick" data-act="fin-drill" data-val="${esc(drill)}" title="Klicken: Buchungen dahinter anzeigen"><div class="v2-tile-h"><span class="t">${esc(title)}</span><span class="v2-tile-tools"><span class="dots">›</span></span></div><div class="v2-kpi">${esc(big)} ${d}</div>${sub ? `<div class="v2-sub">${esc(sub)}</div>` : ""}</div>`;
}
RENDER.finanzen = renderFinanzen;
async function renderFinanzen(meldung) {
  const sub = SUBTAB.finanzen || "uebersicht";
  const u = await jget(`/api/finanzen/uebersicht?zeitraum=${FIN_ZEIT}` + (FIN_JAHR ? "&jahr=" + FIN_JAHR : ""));
  if (!u) { $("#v2-app").innerHTML = secHead("Finanzen") + emptyRow("Finanzen nicht erreichbar (Modul „Finanzen“ nötig)."); return; }
  FIN_JAHR = u.jahr;
  const jahrWahl = `<select id="fin-jahr" class="v2-inp" style="width:auto">${u.jahre.map(j => `<option ${j === u.jahr ? "selected" : ""}>${j}</option>`).join("")}</select>`;
  const zeitWahl = sub === "uebersicht" ? `<select id="fin-zeit" class="v2-inp" style="width:auto"><option value="jahr">Ganzes Jahr</option>${[1, 2, 3, 4].map(q => `<option value="q${q}">Q${q}</option>`).join("")}${FIN_MONATE.map((m, i) => `<option value="m${String(i + 1).padStart(2, "0")}">${m}</option>`).join("")}</select>` : "";
  const body = sub === "journal" ? await finJournal(u.jahr) : sub === "euer" ? await finEuer(u.jahr) : sub === "anlagen" ? await finAnlagen(u.jahr) : sub === "abschluss" ? await finAbschluss(u.jahr) : sub === "abos" ? await finAbos() : sub === "saeulen" ? await finSaeulen(u.jahr) : sub === "plan" ? await finPlan() : sub === "kneipen" ? await finKneipen() : await finUebersicht(u);
  $("#v2-app").innerHTML = secHead("Finanzen " + (sub === "uebersicht" ? finZeitName(u.zeitraum, u.jahr) : u.jahr), `${jahrWahl}${zeitWahl}<button class="v2-btn" data-act="eb-neu" data-val="ausgabe">− Ausgabe ohne Beleg</button><button class="v2-btn pri" data-act="eb-neu" data-val="einnahme">+ Einnahme ohne Rechnung</button>`)
    + tabs("finanzen", [["uebersicht", "Übersicht"], ["saeulen", "Säulen"], ["plan", "Plan"], ["kneipen", "Kneipen"], ["journal", "Journal"], ["euer", "EÜR"], ["anlagen", "Anlagen"], ["abos", "Abos"], ["abschluss", "Jahresabschluss"]])
    + (meldung ? `<div class="v2-msg ok" style="margin-bottom:12px">${esc(meldung)}</div>` : "") + `<div class="v2-grid">${body}</div>`;
  $("#fin-jahr").addEventListener("change", e => { FIN_JAHR = Number(e.target.value); renderFinanzen(); });
  const zw = $("#fin-zeit"); if (zw) { zw.value = u.zeitraum; zw.addEventListener("change", e => { FIN_ZEIT = e.target.value; renderFinanzen(); }); }
}
/* ---- Abos / wiederkehrende Zahlungen (KUNDEN_FINANZEN Etappe 15) ---- */
let ABOS = { abos: [], turnus: {}, kategorien: { ausgabe: {}, einnahme: {} }, firmen: [], summe: {} };
async function finKneipen() {   // MONETARISIERUNG M8: bezahlte Kneipen-Listungen (aus den Rechnungen abgeleitet)
  const d = await jget("/api/finanzen/kneipen");
  if (!d) return emptyRow("Kneipen nicht erreichbar.");
  const ST = { aktiv: ["ok", "aktiv"], laeuft_aus: ["warn", "läuft aus"], kommend: ["neutral", "beginnt bald"], abgelaufen: ["err", "abgelaufen"] };
  const paket = (x) => x.pakete.map(p => p === "saison" ? "Saisonpaket" : "Monat").join(" + ");
  const rows = d.kneipen.map(k => { const l = k.listungen[0], [c, t] = ST[k.status];
    return `<tr class="klick" data-act="re-detail" data-id="${esc(l.rechnung)}"><td><b>${esc(k.name)}</b><br><small class="v2-sub">${esc(k.firma)}${k.listungen.length > 1 ? ` · ${k.listungen.length} Listungen` : ""}</small></td>
      <td><span class="v2-badge ${c}">${t}</span></td><td>${esc(datumDe(l.von))} – ${esc(datumDe(k.bis))}${k.status === "laeuft_aus" ? `<br><small class="v2-sub">noch ${k.tage_rest} Tag(e)</small>` : ""}</td>
      <td>${esc(paket(l))}</td><td><small>${esc(l.rechnung)}</small> ${l.bezahlt ? `<span class="v2-badge ok">bezahlt</span>` : `<span class="v2-badge wartet">offen</span>`}</td></tr>`; }).join("");
  return `${kpiTile("Aktive Listungen", String(d.aktiv), null, "bezahlte Spieltags-Partner")}${kpiTile("Laufen bald aus", String(d.laeuft_aus), null, "in den nächsten 21 Tagen")}
    ${tile("🍺 Kneipen", (rows ? `<div class="v2-tab-scroll"><table class="v2-table v2-kn-tab"><thead><tr><th>Kneipe</th><th>Status</th><th>Zeitraum</th><th>Paket</th><th>Rechnung</th></tr></thead><tbody>${rows}</tbody></table></div>` : emptyRow("Noch keine bezahlte Listung. Verkauf über Angebot → Auftrag → Rechnung mit „Spieltags-Partner“ aus dem Katalog."))
      + `<small class="v2-sub">${esc(d.hinweis)} Beim Festschreiben legt LUNA zwei To-dos an: Enddatum in der App eintragen und 14 Tage vor Ablauf Verlängerung anbieten.</small>`, "w12")}`;
}
async function finAbos() {
  ABOS = await jget("/api/finanzen/abos") || ABOS;
  const a = ABOS.abos || [], aktiv = a.filter(x => x.status === "aktiv");
  const rows = a.map(x => `<tr class="klick${x.status === "aktiv" ? "" : " blass"}" data-act="abo-detail" data-id="${esc(x.nummer)}"><td><b>${esc(x.nummer)}</b></td><td>${esc(x.bezeichnung)}<br><small class="v2-sub">${esc(x.firma_nr)} · ${esc(x.firma_name)}${x.rechnung_von ? " · Rechnung über " + esc(x.rechnung_von_name || x.rechnung_von_nr) : ""}</small></td>
    <td>${esc(x.turnus_text)}${x.auto_buchen && !x.beleg_per_mail ? ` <span class="v2-badge ok" title="wird automatisch gebucht">auto</span>` : ""}${x.beleg_per_mail ? ` <span class="v2-badge neutral" title="Beleg kommt per Mail">✉️</span>` : ""}</td>
    <td style="text-align:right">${esc(cent2eur(x.betrag_cent))}</td><td style="text-align:right">${esc(cent2eur(x.monatlich_cent))}</td>
    <td>${x.status === "aktiv" ? esc(datumDe(x.naechste)) : `<span class="v2-badge neutral">beendet</span>`}${(x.offen || []).length ? ` <span class="v2-badge wartet">${x.offen.length} offen</span>` : ""}</td></tr>`).join("");
  return `${kpiTile("Aktive Abos", String(aktiv.length), null, "wiederkehrende Zahlungen")}${kpiTile("Kosten je Monat", cent2eur((ABOS.summe || {}).ausgaben_monat_cent || 0), null, "Jahresabos anteilig")}${kpiTile("Kosten je Jahr", cent2eur((ABOS.summe || {}).ausgaben_jahr_cent || 0), null, "hochgerechnet")}
    ${tile("Abos", `<div class="v2-card-actions" style="margin-bottom:8px"><button class="v2-btn pri" data-act="abo-neu">+ Abo anlegen</button></div>` + (rows ? `<div class="v2-tab-scroll"><table class="v2-table"><thead><tr><th>Nr.</th><th>Abo</th><th>Turnus</th><th style="text-align:right">Betrag</th><th style="text-align:right">je Monat</th><th>Nächste Fälligkeit</th></tr></thead><tbody>${rows}</tbody></table></div>` : emptyRow("Noch kein Abo angelegt.")), "w12")}`;
}
async function aboForm(nr, vorlage) {
  if (!(ABOS.firmen || []).length) ABOS = await jget("/api/finanzen/abos") || ABOS;
  const x = nr ? (ABOS.abos || []).find(a => a.nummer === nr) : (vorlage || {});
  const art = x.art || "ausgabe", kat = Object.entries((ABOS.kategorien || {})[art] || {});
  const firma = x.firma ? (ABOS.firmen || []).find(f => f.nummer === x.firma || f.anzeige === x.firma) : null;
  const steller = x.rechnung_von ? (ABOS.firmen || []).find(f => f.nummer === x.rechnung_von || f.anzeige === x.rechnung_von) : null;
  openModal(nr ? `${nr} bearbeiten` : "Neues Abo", `<div class="v2-form" style="max-width:680px">
    <label class="v2-feld"><small>Bezeichnung *</small><input id="abo-bez" value="${esc(x.bezeichnung || "")}" placeholder="z. B. iCloud+ 2 TB"></label>
    <label class="v2-feld"><small>Firma (Stammdaten) *</small><input id="abo-firma" list="abo-firmen" value="${esc(firma ? firmaOption(firma) : "")}" placeholder="L-… wählen"><datalist id="abo-firmen">${(ABOS.firmen || []).map(f => `<option value="${esc(firmaOption(f))}">`).join("")}</datalist></label>
    <label class="v2-feld"><small>Rechnung von (nur wenn ein anderer abrechnet, z. B. Apple App Store)</small><input id="abo-steller" list="abo-firmen" value="${esc(steller ? firmaOption(steller) : "")}" placeholder="leer = die Firma oben"></label>
    <div class="v2-an-zeile"><label class="v2-feld"><small>Art</small><select id="abo-art"><option value="ausgabe">Ausgabe</option><option value="einnahme" ${art === "einnahme" ? "selected" : ""}>Einnahme</option></select></label>
      <label class="v2-feld"><small>Betrag (€) *</small><input id="abo-betrag" inputmode="decimal" value="${x.betrag_cent ? esc(cent2feld(x.betrag_cent)) : ""}"></label>
      <label class="v2-feld"><small>Kategorie *</small><select id="abo-kat"><option value="">— wählen —</option>${kat.map(([k, l]) => `<option value="${esc(k)}" ${x.kategorie === k ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></label></div>
    <div class="v2-an-zeile"><label class="v2-feld"><small>Turnus *</small><select id="abo-turnus">${Object.entries(ABOS.turnus || {}).map(([k, l]) => `<option value="${esc(k)}" ${(x.turnus || "monatlich") === k ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></label>
      <label class="v2-feld"><small>Erste Fälligkeit *</small><input id="abo-start" type="date" value="${esc(x.start || heuteIso())}" ${nr ? "disabled" : ""}></label>
      <label class="v2-feld"><small>Ende / Vertragsende</small><input id="abo-ende" type="date" value="${esc(x.ende || "")}"></label></div>
    <div class="v2-an-zeile"><label class="v2-feld"><small>Kündigungsfrist (Tage)</small><input id="abo-frist" type="number" min="0" max="730" value="${x.kuendigungsfrist_tage == null ? "" : esc(String(x.kuendigungsfrist_tage))}"></label>
      <label class="v2-feld"><small>Zahlungsweg</small><input id="abo-weg" value="${esc(x.zahlungsweg || (firma && firma.zahlungsweg) || "")}"></label>
      <label class="v2-feld"><small>Vertrags-/Kundennummer</small><input id="abo-vnr" value="${esc(x.vertragsnummer || "")}"></label></div>
    <label class="v2-modlbl"><input type="checkbox" id="abo-mail" ${x.beleg_per_mail ? "checked" : ""}> Beleg kommt per Mail (LUNA wartet auf den Beleg und bucht nicht selbst)</label>
    <label class="v2-modlbl"><input type="checkbox" id="abo-auto" ${x.auto_buchen ? "checked" : ""}> Automatisch buchen, wenn fällig (ohne Rückfrage; nur ohne Mail-Beleg)</label>
    <label class="v2-feld"><small>Notiz</small><input id="abo-notiz" value="${esc(x.notiz || "")}"></label>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="abo-speichern" data-id="${esc(nr || "")}">✔ ${nr ? "Speichern" : "Abo anlegen"}</button><button class="v2-btn" data-modal-close>Abbrechen</button></div><div id="abo-msg" class="v2-msg"></div></div>`, false);
  $("#abo-art").addEventListener("change", e => { const k = Object.entries((ABOS.kategorien || {})[e.target.value] || {}); $("#abo-kat").innerHTML = `<option value="">— wählen —</option>` + k.map(([id, l]) => `<option value="${esc(id)}">${esc(l)}</option>`).join(""); });
}
async function aboSpeichern(nr) {
  const abo = { bezeichnung: $("#abo-bez").value.trim(), firma: firmaAusText($("#abo-firma").value).firma, art: $("#abo-art").value, betrag: $("#abo-betrag").value.trim(),
    kategorie: $("#abo-kat").value, turnus: $("#abo-turnus").value, ende: $("#abo-ende").value, kuendigungsfrist_tage: $("#abo-frist").value, zahlungsweg: $("#abo-weg").value.trim(),
    vertragsnummer: $("#abo-vnr").value.trim(), beleg_per_mail: $("#abo-mail").checked, auto_buchen: $("#abo-auto").checked, notiz: $("#abo-notiz").value.trim(),
    rechnung_von: $("#abo-steller").value.trim() ? firmaAusText($("#abo-steller").value).firma : "" };
  if (!nr) abo.start = $("#abo-start").value;
  const r = await jpost(nr ? `/api/finanzen/abos/${encodeURIComponent(nr)}` : "/api/finanzen/abos", { abo });
  if (!r || !r.ok) return kundenMsg("abo-msg", (r && r.hinweis) || "Keine Verbindung zum Server.", false);
  if (AKTIV === "finanzen") renderFinanzen();
  return aboDetail(nr || r.nummer, nr ? "Gespeichert." : `${r.nummer} angelegt.`);
}
async function aboDetail(nr, meldung, fehler) {
  ABOS = await jget("/api/finanzen/abos") || ABOS;
  const x = (ABOS.abos || []).find(a => a.nummer === nr); if (!x) return openModal(nr, emptyRow("Abo nicht gefunden."));
  const WIE = { gebucht: "gebucht", beleg: "Beleg kam", uebersprungen: "übersprungen" };
  const erl = Object.entries(x.erledigt || {}).sort((a, b) => b[0].localeCompare(a[0])).map(([d, v]) => `<div class="v2-list-row${v.beleg ? " klick" : ""}" ${v.beleg ? `data-act="${String(v.beleg).startsWith("EB-") ? "eb-detail" : "bl-detail"}" data-id="${esc(v.beleg)}"` : ""}><span class="v2-badge ${v.wie === "uebersprungen" ? "neutral" : "ok"}">${esc(WIE[v.wie] || v.wie)}</span><div class="grow"><b>${esc(datumDe(d))}</b><small>${esc(v.beleg || v.grund || "")}</small></div></div>`).join("");
  const gefunden = (x.gefunden || []).map(g => `<div class="v2-list-row klick" data-act="${String(g.beleg).startsWith("EB-") ? "eb-detail" : "bl-detail"}" data-id="${esc(g.beleg)}"><span class="v2-badge ok">Beleg da</span><div class="grow"><b>${esc(datumDe(g.faellig))}</b><small>${esc(g.beleg)} – wird heute Nacht zugeordnet, nichts buchen</small></div><span>›</span></div>`).join("");
  const offen = (x.offen || []).map(d => `<div class="v2-list-row"><span class="v2-badge wartet">offen</span><div class="grow"><b>${esc(datumDe(d))}</b><small>${esc(cent2eur(x.betrag_cent))}</small></div>
    <button class="v2-btn ok sm" data-act="abo-buchen" data-id="${esc(nr)}" data-val="${esc(d)}">✓ Buchen</button><button class="v2-btn sm" data-act="abo-skip" data-id="${esc(nr)}" data-val="${esc(d)}">Überspringen</button></div>`).join("");
  openModal(`${nr} · ${x.bezeichnung}`, `${meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}">${esc(meldung)}</div>` : ""}
    <div class="v2-kv"><span>Firma</span><b class="klick" data-act="kunde-detail" data-id="${esc(x.firma)}">${esc(x.firma_nr)} · ${esc(x.firma_name)}</b></div>
    ${x.rechnung_von ? `<div class="v2-kv"><span>Rechnung von</span><b class="klick" data-act="kunde-detail" data-id="${esc(x.rechnung_von)}">${esc(x.rechnung_von_nr)} · ${esc(x.rechnung_von_name)}</b></div>` : ""}
    <div class="v2-kv"><span>Betrag</span><b>${esc(cent2eur(x.betrag_cent))} ${esc(x.turnus_text)} · ${esc(cent2eur(x.monatlich_cent))} je Monat</b></div>
    <div class="v2-kv"><span>Buchung</span><b>${x.beleg_per_mail ? "Beleg kommt per Mail" : x.auto_buchen ? "automatisch bei Fälligkeit" : "auf Rückfrage (Hauptseite)"}</b></div>
    <div class="v2-kv"><span>Status</span><b>${x.status === "aktiv" ? `aktiv · nächste Fälligkeit ${esc(datumDe(x.naechste))}` : `beendet${x.ende ? " zum " + esc(datumDe(x.ende)) : ""}`}</b></div>
    ${x.ende && x.status === "aktiv" ? `<div class="v2-kv"><span>Vertragsende</span><b>${esc(datumDe(x.ende))}${x.kuendigungsfrist_tage != null ? ` · Kündigungsfrist ${esc(String(x.kuendigungsfrist_tage))} Tage` : ""}</b></div>` : ""}
    ${offen ? `<h3>Offene Fälligkeiten</h3>${offen}` : ""}
    ${gefunden ? `<h3>Beleg gefunden <small class="v2-sub">wird im nächtlichen Abo-Lauf zugeordnet</small></h3>${gefunden}` : ""}
    <h3>Erledigt</h3>${erl || emptyRow("Noch keine Fälligkeit erledigt.")}
    ${x.status === "aktiv" ? `<div class="v2-card-actions" style="margin-top:12px"><button class="v2-btn" data-act="abo-bearbeiten" data-id="${esc(nr)}">Bearbeiten</button><button class="v2-btn" data-act="abo-beenden" data-id="${esc(nr)}">Abo beenden</button></div>` : ""}`, false);
}

async function finUebersicht(u) {
  const k = u.kennzahlen, v = u.vorjahr, f = u.forderungen, vb = u.verbindlichkeiten, p = u.pipeline, w = u.waechter;
  const zn = finZeitName(u.zeitraum, u.jahr), dz = `zeitraum=${u.zeitraum}`;
  const [ki0, pfTile] = await Promise.all([jget("/api/finanzen/ki-kosten?jahr=" + u.jahr), finPlattformTile(u.jahr)]);
  const ki = ki0 || { monate_eur: [], gesamt_eur: 0, je_provider: {} };
  const max = Math.max(1, ...u.monate.map(m => Math.max(Math.abs(m.einnahmen_cent), Math.abs(m.ausgaben_cent), Math.abs(m.vj_einnahmen_cent), Math.abs(m.vj_ausgaben_cent))));
  const h = (c) => Math.max(0, Math.round(c / max * 100));
  const aktivM = (m) => u.zeitraum === "jahr" || (u.zeitraum[0] === "q" ? Math.ceil(m.nr / 3) === Number(u.zeitraum[1]) : Number(u.zeitraum.slice(1)) === m.nr);
  const monate = `<div class="v2-fin-monate">${u.monate.map(m => `<div class="v2-fin-monat klick${aktivM(m) ? "" : " blass"}" data-act="fin-drill" data-val="zeitraum=m${String(m.nr).padStart(2, "0")}" title="${esc(m.monat)}: Einnahmen ${esc(cent2eur(m.einnahmen_cent))} · Ausgaben ${esc(cent2eur(m.ausgaben_cent))} · Vorjahr ${esc(cent2eur(m.vj_einnahmen_cent))} / ${esc(cent2eur(m.vj_ausgaben_cent))}"><div class="v2-fin-saeulen"><i class="ve" style="height:${h(m.vj_einnahmen_cent)}%"></i><i class="e" style="height:${h(m.einnahmen_cent)}%"></i><i class="va" style="height:${h(m.vj_ausgaben_cent)}%"></i><i class="a" style="height:${h(m.ausgaben_cent)}%"></i></div><small>${esc(m.monat)}</small></div>`).join("")}</div>
    <div class="v2-legend"><span><i style="background:var(--v2-green)"></i>Einnahmen</span><span><i style="background:var(--v2-red)"></i>Ausgaben (absetzbar, inkl. Abschreibung)</span><span><i style="background:var(--v2-line)"></i>blass = Vorjahr</span></div><small class="v2-sub">Monat anklicken: Buchungen dahinter.</small>`;
  const qrow = (q) => `<tr class="klick" data-act="fin-drill" data-val="zeitraum=${q.quartal}"><td><b>${q.quartal.toUpperCase()}</b></td><td style="text-align:right">${esc(cent2eur(q.einnahmen_cent))}</td><td style="text-align:right">${esc(cent2eur(q.ausgaben_cent))}</td><td style="text-align:right"><b>${esc(cent2eur(q.gewinn_cent))}</b></td><td style="text-align:right"><small>${esc(cent2eur(q.vj_gewinn_cent))}</small></td><td style="text-align:right">${q.vj_gewinn_cent ? (d => `<span class="v2-badge ${d >= 0 ? "ok" : "err"}">${d >= 0 ? "+" : ""}${esc(cent2eur(d))}</span>`)(q.gewinn_cent - q.vj_gewinn_cent) : ""}</td></tr>`;
  const quartale = `<table class="v2-table"><thead><tr><th></th><th style="text-align:right">Einnahmen</th><th style="text-align:right">Ausgaben</th><th style="text-align:right">Gewinn</th><th style="text-align:right">Gewinn Vorjahr</th><th style="text-align:right">Veränderung</th></tr></thead><tbody>${u.quartale.map(qrow).join("")}</tbody></table>`;
  const kmax = Math.max(1, ...u.kategorien.map(x => Math.abs(x.betrag_cent)));
  const kat = u.kategorien.length ? u.kategorien.map(x => `<div class="v2-fin-hbar klick" data-act="fin-drill" data-val="${dz}&art=ausgabe&kategorie=${esc(x.kategorie)}"><span>${esc(x.name)}</span><div><i style="width:${Math.max(2, Math.round(Math.abs(x.betrag_cent) / kmax * 100))}%"></i></div><b>${esc(cent2eur(x.betrag_cent))}</b></div>`).join("") : emptyRow("Keine Ausgaben in diesem Zeitraum.");
  const kunden = u.kunden.length ? u.kunden.map((x, i) => `<div class="v2-list-row klick" data-act="fin-drill" data-val="${dz}&art=einnahme&gegenpartei=${encodeURIComponent(x.name)}"><span>${i + 1}.</span><div class="grow"><b>${esc(x.name)}</b></div><b>${esc(cent2eur(x.betrag_cent))}</b></div>`).join("") : emptyRow("Keine Einnahmen in diesem Zeitraum.");
  const anteil = Math.min(100, Math.round((w.anteil || 0) * 100));
  const hr = u.hochrechnung_cent, hrA = hr ? Math.round(hr / 10000000 * 100) : 0;
  const grenze = `<div class="v2-kpi">${esc(cent2eur(w.umsatz_cent || 0))}</div><div class="v2-re-balken"><i style="width:${anteil}%;background:${w.ueberschritten ? "var(--v2-red)" : w.warnung ? "#e8a200" : "var(--v2-accent)"}"></i></div>
    <small class="v2-sub">${anteil} % von 100.000 € · Rechnungen nach Rechnungsdatum + Einnahmen ohne Rechnung${w.vorjahr_ueberschritten ? " · ⚠️ Vorjahr über 25.000 €!" : ""}</small>
    ${hr ? `<div class="v2-kv" style="margin-top:10px"><span>Hochrechnung Jahresende</span><b class="${hrA >= 80 ? "v2-rot" : ""}">${esc(cent2eur(hr))} (${hrA} %)</b></div><small class="v2-sub">wenn es im bisherigen Tempo weitergeht</small>` : ""}`;
  const stufe = (icon, titel, anzahl, cent, ziel) => `<div class="v2-fin-stufe klick" data-tab="${ziel}"><span>${icon}</span><div><b>${esc(titel)}</b><small>${anzahl}${cent != null ? " · " + esc(cent2eur(cent)) : ""}</small></div></div>`;
  const pipeline = `<div class="v2-fin-pipeline">${stufe("📄", "Angebote offen", p.angebote_anzahl, p.angebote_cent, "angebote:offen")}${stufe("🤝", "Aufträge ohne Rechnung", p.auftraege_anzahl, p.auftraege_cent, "angebote:auftraege")}${stufe("✎", "Rechnungsentwürfe", p.rechnung_entwuerfe, null, "rechnungen:entwuerfe")}${stufe("⏳", "Offene Rechnungen", f.anzahl, f.summe_cent, "rechnungen:offen")}${(p.reste || []).length ? stufe("⏭", "Rest später abrechnen", `${p.reste.length} · nächster ${datumDe(p.reste[0].am)}`, null, "rechnungen:alle") : ""}</div>`;
  const posten = (liste, act) => liste.slice(0, 6).map(x => `<div class="v2-list-row klick" data-act="${x.act || act}" data-id="${esc(x.nummer)}"><span class="v2-badge ${x.ueberfaellig ? "err" : "neutral"}">${x.ueberfaellig ? "überfällig" : x.faellig_am ? esc(datumDe(x.faellig_am)) : "offen"}</span><div class="grow"><b>${esc(x.gegenpartei || x.nummer)}</b><small>${esc(x.nummer)}</small></div><b>${esc(cent2eur(x.offen_cent))}</b></div>`).join("");
  const mNow = new Date().getMonth(), kiMax = Math.max(0.01, ...ki.monate_eur);
  const kiHtml = `<div class="v2-kpi">${esc(geld(ki.monate_eur[mNow] || 0, "EUR"))} <span class="v2-sub" style="font-size:12px">diesen Monat · Budget ${esc(ki.budget || "–")}</span></div>
    <div class="v2-spark">${ki.monate_eur.map((x, i) => `<i class="${i === mNow ? "a" : ""}" style="height:${Math.max(4, Math.round(x / kiMax * 100))}%" title="${esc(FIN_MONATE[i])}: ${esc(geld(x, "EUR"))}"></i>`).join("")}</div>
    <div class="v2-sub">${u.jahr}: ${esc(geld(ki.gesamt_eur, "EUR"))} · ${Object.entries(ki.je_provider).map(([k2, x]) => `${esc(k2)} ${esc(geld(x, "EUR"))}`).join(" · ") || "keine Aufrufe"}</div>
    <small class="v2-sub">Verbrauch geschätzt aus den Token-Zählern — die Rechnung des Anbieters kommt als Beleg in die EÜR.</small>`;
  const zeilen = u.letzte.length ? finTabelle(u.letzte, false) : emptyRow("Noch keine Zahlungen erfasst — in Rechnungen/Belegen „💶 Zahlung erfassen“ oder oben eine Einnahme/Ausgabe ohne Beleg.");
  const vjText = u.zeitraum === "jahr" ? "Vorjahr" : "Vorjahreszeitraum";
  return `${finKpi("Einnahmen " + zn, cent2eur(k.einnahmen_cent), finDelta(k.einnahmen_cent, v.einnahmen_cent), `${vjText}: ${cent2eur(v.einnahmen_cent)}`, `${dz}&art=einnahme`)}
    ${finKpi("Ausgaben " + zn, cent2eur(k.ausgaben_cent), finDelta(k.ausgaben_cent, v.ausgaben_cent, true), `absetzbar, inkl. Abschreibung · ${vjText}: ${cent2eur(v.ausgaben_cent)}`, `${dz}&art=ausgabe`)}
    ${finKpi("Gewinn " + zn, cent2eur(k.gewinn_cent), finDelta(k.gewinn_cent, v.gewinn_cent), `${vjText}: ${cent2eur(v.gewinn_cent)}`, dz)}
    ${kpiTile("Offen: bekommen wir", cent2eur(f.summe_cent), null, `${f.anzahl} Rechnung(en)${f.ueberfaellig ? ", " + f.ueberfaellig + " überfällig" : ""} · wir zahlen noch ${cent2eur(vb.summe_cent)}`)}
    ${finKalkTile(u, zn)}
    ${pfTile}
    ${tile("Monatsverlauf " + u.jahr, monate, "w8")}
    ${tile("Kleinunternehmer-Grenze " + u.jahr, grenze, "w4")}
    ${u.verlustvortrag ? tile("Verlustvortrag aus " + u.verlustvortrag.aus_jahr, vvHtml(u.verlustvortrag), "w4") : ""}
    ${tile("Quartale " + u.jahr, quartale, "w8")}
    ${tile("KI-Kosten " + u.jahr, kiHtml, "w4")}
    ${tile("Vom Angebot zum Geld", pipeline, "w12")}
    ${tile("Wir bekommen (" + f.anzahl + ")", posten(f.liste, "re-detail") || emptyRow("Keine offenen Rechnungen."), "w6")}
    ${tile("Wir zahlen (" + vb.anzahl + ")", posten(vb.liste, "bl-detail") || emptyRow("Keine offenen Eingangsrechnungen."), "w6")}
    ${tile("Ausgaben nach Kategorie · " + zn, kat, "w6")}
    ${tile("Top-Kunden · " + zn, kunden, "w6")}
    ${tile("Letzte Zahlungen", zeilen, "w12")}`;
}
/* ---- Erlös-Säulen (MONETARISIERUNG M1): Einnahmen, Kosten und Stunden je Säule; EÜR bleibt unverändert ---- */
const SL_FARBE = { S1: "#2f7dd1", S2: "#7b5cd6", S3: "#1f9d6b", S4: "#e08a00", S5: "#d0417a", S6: "#6b7a8c", ohne: "#b9c0c9" };
let SL = null;
async function finSaeulen(jahr) {
  const d = SL = await jget(`/api/finanzen/saeulen?jahr=${jahr}`);
  if (!d || !d.gruppen) return tile("Säulen", emptyRow("Säulen nicht erreichbar."), "w12");
  const h = (m) => m ? dauerTxt(m) : "–", eh = (x) => x.euro_je_stunde_cent == null ? "–" : cent2eur(x.euro_je_stunde_cent);
  const zeile = (x, unter) => `<tr${unter ? ' class="v2-sl-unter"' : ""}><td>${unter ? "" : `<i class="v2-sl-punkt" style="background:${SL_FARBE[x.gruppe] || SL_FARBE.ohne}"></i>`}${unter ? esc(x.name) : `<b>${esc(x.name)}</b>`}</td>
    <td style="text-align:right">${esc(cent2eur(x.einnahmen_cent))}</td><td style="text-align:right">${x.ausgaben_cent ? "−" + esc(cent2eur(x.ausgaben_cent)) : "–"}</td>
    <td style="text-align:right">${unter ? esc(cent2eur(x.db_cent)) : `<b>${esc(cent2eur(x.db_cent))}</b>`}</td><td style="text-align:right" title="erfasst ${esc(h(x.minuten_erfasst))} · geschätzt ${esc(h(x.minuten_geschaetzt))}">${esc(h(x.minuten))}</td><td style="text-align:right">${esc(eh(x))}</td></tr>`;
  const leer = (x) => !x.einnahmen_cent && !x.ausgaben_cent && !x.minuten;
  const rows = d.gruppen.map(g => zeile(g, false) + (g.teile || []).filter(t => !leer(t) || !t.name.includes("gemeinsam")).map(t => zeile(t, true)).join("")).join("");
  const o = d.ohne, gem = o.ausgaben_cent;
  const tabelle = `<small class="v2-sub v2-sl-wisch">← seitlich wischen: Kosten, Deckungsbeitrag, Stunden, € je Stunde</small><div class="v2-tab-scroll"><table class="v2-table v2-sl-tab"><thead><tr><th>Säule</th><th style="text-align:right">Einnahmen</th><th style="text-align:right">Direkte Kosten</th><th style="text-align:right">Deckungsbeitrag</th><th style="text-align:right">Stunden</th><th style="text-align:right">€ je Stunde</th></tr></thead>
    <tbody>${rows}<tr class="v2-sl-ohne"><td><i class="v2-sl-punkt" style="background:${SL_FARBE.ohne}"></i>Nicht zugeordnet</td><td style="text-align:right">${esc(cent2eur(o.einnahmen_cent))}</td><td></td><td></td><td style="text-align:right">${esc(h(o.minuten))}</td><td></td></tr>
    <tr class="v2-sl-ohne"><td>Gemeinkosten (Ausgaben ohne Säule)</td><td></td><td style="text-align:right">${gem ? "−" + esc(cent2eur(gem)) : "–"}</td><td></td><td></td><td></td></tr></tbody>
    <tfoot><tr><td><b>Summe</b></td><td style="text-align:right"><b>${esc(cent2eur(d.summe.einnahmen_cent))}</b></td><td style="text-align:right"><b>−${esc(cent2eur(d.summe.ausgaben_cent))}</b></td><td style="text-align:right"><b>${esc(cent2eur(d.summe.gewinn_cent))}</b></td><td style="text-align:right"><b>${esc(h(d.summe.minuten))}</b></td><td></td></tr></tfoot></table></div>
    <small class="v2-sub">${d.stimmig ? "✓ Summe der Säulen = Einnahmen laut Finanzen." : "⚠️ Summe der Säulen weicht von den Einnahmen ab – bitte melden."} Deckungsbeitrag = Einnahmen minus Kosten, die der Säule zugeordnet sind. Gewinn = Summe der Deckungsbeiträge minus Gemeinkosten. ${esc(d.hinweis)}</small>`;
  // Monatsverlauf gestapelt je Säule
  const gr = [...d.gruppen, { code: "ohne", name: "nicht zugeordnet", monate: o.monate }];
  const mx = Math.max(1, ...d.monate.map((_, i) => gr.reduce((a, g) => a + Math.max(0, g.monate[i]), 0)));
  const verlauf = `<div class="v2-fin-monate">${d.monate.map((m, i) => `<div class="v2-fin-monat" title="${esc(m)}: ${gr.filter(g => g.monate[i]).map(g => `${esc(g.name)} ${esc(cent2eur(g.monate[i]))}`).join(" · ") || "keine Einnahmen"}"><div class="v2-sl-stapel">${gr.map(g => g.monate[i] > 0 ? `<i style="height:${Math.max(2, Math.round(g.monate[i] / mx * 100))}%;background:${SL_FARBE[g.code]}"></i>` : "").join("")}</div><small>${esc(m)}</small></div>`).join("")}</div>
    <div class="v2-legend v2-sl-legende">${gr.map(g => `<span><i style="background:${SL_FARBE[g.code]}"></i>${esc(g.name)}</span>`).join("")}</div>`;
  // Zuordnen
  const opts = (wert) => `<option value="">— keine —</option>${d.saeulen.map(x => `<option value="${esc(x.code)}" ${x.code === wert ? "selected" : ""}>${esc(x.code + " · " + x.name)}</option>`).join("")}`;
  const QUELLE = { mensch: "bestätigt", auftrag: "vom Auftrag", rechnung: "von der Rechnung" };
  const beleg = (b) => `<div class="v2-list-row v2-sl-beleg"><div class="grow"><b class="klick" data-act="${String(b.bezug).startsWith("RE-") || String(b.bezug).startsWith("RG-") ? "re-detail" : FIN_ACT[b.quelle] || "bl-detail"}" data-id="${esc(b.bezug)}">${esc(b.gegenpartei || b.bezug)}</b><small>${esc(datumDe(b.datum))} · ${esc(b.bezug)} · ${esc(cent2eur(b.betrag_cent))}${b.text ? " · " + esc(b.text) : ""}</small>
      ${b.saeule ? `<small><span class="v2-badge ok">${esc(QUELLE[b.saeule_quelle] || "zugeordnet")}</span></small>` : b.vorschlag ? `<small><span class="v2-badge wartet">Vorschlag</span> ${esc(b.grund)}</small>` : b.grund ? `<small><span class="v2-badge neutral">offen</span> ${esc(b.grund)}</small>` : ""}</div>
    <select class="v2-inp v2-sl-wahl" data-sl-bezug="${esc(b.bezug)}" aria-label="Säule für ${esc(b.bezug)}">${opts(b.saeule || b.vorschlag)}</select></div>`;
  const ein = d.belege.filter(b => b.art === "einnahme"), aus = d.belege.filter(b => b.art === "ausgabe");
  const vorschlaege = d.belege.filter(b => !b.saeule && b.vorschlag);
  const offenAus = aus.filter(b => !b.saeule).length;
  const zuordnen = `${vorschlaege.length ? `<div class="v2-card-actions" style="margin-bottom:8px"><button class="v2-btn pri" data-act="sl-uebernehmen">✓ ${vorschlaege.length} Vorschläge übernehmen</button></div>` : ""}
    <div id="sl-msg"></div>
    <h3 class="v2-h3">Einnahmen ${d.offen ? `<span class="v2-badge wartet">${d.offen} offen</span>` : `<span class="v2-badge ok">alle zugeordnet</span>`}</h3>
    ${ein.map(beleg).join("") || emptyRow("Keine Einnahmen in " + d.jahr + ".")}
    <details class="v2-sl-aus"><summary>Ausgaben einer Säule zuordnen (freiwillig, für den Deckungsbeitrag) · ${aus.length - offenAus} von ${aus.length} zugeordnet</summary>
    ${aus.map(beleg).join("") || emptyRow("Keine Ausgaben.")}</details>
    <small class="v2-sub">Ein „Vorschlag“ zählt erst, wenn ihr ihn übernehmt oder auswählt. Auswahl ändern speichert sofort; „— keine —“ nimmt die Zuordnung zurück.</small>`;
  // Stunden ohne Auftrag
  const jetztM = new Date().getFullYear() === d.jahr ? new Date().getMonth() + 1 : 12;
  const stunden = `<div class="v2-an-zeile v2-sl-stdform">
      <label class="v2-feld"><small>Monat</small><select id="sl-monat" class="v2-inp">${d.monate.map((m, i) => `<option value="${i + 1}" ${i + 1 === jetztM ? "selected" : ""}>${esc(FIN_MONATE[i])}</option>`).join("")}</select></label>
      <label class="v2-feld"><small>Person</small><select id="sl-person" class="v2-inp">${Object.entries(d.personen).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join("")}</select></label>
      <label class="v2-feld"><small>Säule</small><select id="sl-saeule" class="v2-inp">${d.saeulen.map(x => `<option value="${esc(x.code)}">${esc(x.code + " · " + x.name)}</option>`).join("")}</select></label>
      <label class="v2-feld"><small>Stunden im Monat</small><input id="sl-std" class="v2-inp" inputmode="decimal" placeholder="z. B. 20"></label></div>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="sl-stunden">Speichern</button></div><div id="sl-std-msg"></div>
    ${d.schaetzungen.length ? `<div class="v2-tab-scroll"><table class="v2-table"><thead><tr><th>Monat</th><th>Person</th><th>Säule</th><th style="text-align:right">Stunden</th><th></th></tr></thead><tbody>${d.schaetzungen.map(x => `<tr><td>${esc(FIN_MONATE[x.monat - 1])}</td><td>${esc(x.person_name)}</td><td>${esc(x.saeule + " · " + x.saeule_name)}</td><td style="text-align:right">${esc(dauerTxt(x.minuten))}</td><td style="text-align:right"><button class="v2-btn sm" data-act="sl-stunden-weg" data-val="${x.monat}|${esc(x.person)}|${esc(x.saeule)}" aria-label="Schätzung löschen">✕</button></td></tr>`).join("")}</tbody></table></div>` : emptyRow("Noch keine Schätzung.")}
    <small class="v2-sub">Für Arbeit ohne Kundenauftrag (eigene Kanäle, App, Merch). Zeiten aus der Zeiterfassung zählen automatisch über den Auftrag – die hier nicht noch einmal eintragen. Gleicher Monat, Person und Säule überschreibt den alten Wert.</small>`;
  const gs = (d.geschaetzt || {}).S2a;   // META_ZAHLEN MZ4: Schaetzung nur als Hinweis, nicht in den Summen
  const schaetzung = gs && gs.summe_usd_cent ? `<small class="v2-sub">📈 Facebook laut Meta-Schätzung ${d.jahr}: ${fremdTxt(gs.summe_usd_cent, "USD")}${gs.kurs_fehlt ? "" : ` ≈ ${esc(cent2eur(gs.summe_eur_cent))}`} – noch nicht gebucht, zählt erst mit der Auszahlung. Details unter Finanzen → Plattform-Einnahmen.</small>` : "";
  const top = [...d.gruppen].filter(g => g.einnahmen_cent).sort((a, b) => b.einnahmen_cent - a.einnahmen_cent)[0];
  return `${kpiTile("Einnahmen " + d.jahr, cent2eur(d.summe.einnahmen_cent), null, top ? `größte Säule: ${top.name} (${Math.round(top.einnahmen_cent / Math.max(1, d.summe.einnahmen_cent) * 100)} %)` : "noch keine Einnahmen")}
    ${kpiTile("Nicht zugeordnet", cent2eur(o.einnahmen_cent), null, d.offen ? `${d.offen} Einnahme(n) ohne Säule – unten zuordnen` : "alle Einnahmen haben eine Säule")}
    ${kpiTile("Stunden " + d.jahr, h(d.summe.minuten), null, "Zeiterfassung + Schätzungen")}
    ${tile("Säulen " + d.jahr, tabelle + schaetzung, "w12 v2-sl")}
    ${tile("Einnahmen je Monat und Säule", verlauf, "w12 v2-sl")}
    ${tile("Belege zuordnen", zuordnen, "w8 v2-sl")}
    ${tile("Stunden ohne Auftrag", stunden, "w4 v2-sl")}`;
}
/* ---- Plan, Meilensteine und Ampel (MONETARISIERUNG M2) ---- */
let PL = null;
const PL_AMPEL = { gruen: ["ok", "grün"], gelb: ["wartet", "gelb"], rot: ["err", "rot"] };
const plMonat = (ym) => ym ? `${FIN_MONATE[Number(ym.slice(5, 7)) - 1].slice(0, 3)} ${ym.slice(0, 4)}` : "";
function plSchwelle(r) { return r.geld ? cent2eur(r.schwelle) : String(r.schwelle); }
function plIst(r) {
  const a = r.regel.art, n = r.regel.monate;
  if (a === "in_folge") return `${r.ist} von ${n} Monaten in Folge`;
  if (a === "x_von_y") return `${r.ist} von ${n} Monaten`;
  return `Schnitt ${r.geld ? cent2eur(r.ist) : r.ist}`;
}
async function finPlan() {
  const d = PL = await jget("/api/finanzen/plan");
  if (!d) return tile("Plan", emptyRow("Plan nicht erreichbar."), "w12 v2-sl");
  const knopf = `<button class="v2-btn pri sm" data-act="plan-bearbeiten">✎ Plan bearbeiten</button>`;
  if (!d.hat_plan) return tile("Plan und Meilensteine", `<div class="v2-msg">Noch kein Plan hinterlegt. Hier tragt ihr Netto-Bedarf, Ersatzbedarf und Netto-Lücke je Person, die Annahmen und die Meilensteine (Gates) mit ihren Regeln ein. LUNA rechnet dann jeden Monat nach, wo ihr steht.</div><div class="v2-card-actions" style="margin-top:10px">${knopf}</div>`, "w12 v2-sl");
  const g0 = d.gates.find(g => g.naechstes);
  // Gate-Leiter
  const leiter = `<div class="v2-pl-leiter">${d.gates.map(g => `<div class="v2-pl-stufe ${g.erreicht ? "erreicht" : g.naechstes ? "naechstes" : ""}"><b>${esc(g.code)}</b><span>${esc(g.name)}</span><small>${g.erreicht ? "✓ erreicht" : g.naechstes ? "nächstes Ziel" : g.fruehestens ? "frühestens " + esc(plMonat(g.fruehestens)) : "offen"}</small></div>`).join("")}</div>
    <small class="v2-sub">Stand: abgeschlossene Monate bis ${esc(plMonat(d.bis_monat))}. ${esc(d.hinweis)}</small>`;
  // Nächstes Gate
  const regelZeile = (r) => `<div class="v2-list-row"><span class="v2-badge ${r.erfuellt ? "ok" : "neutral"}">${r.erfuellt ? "✓" : "offen"}</span><div class="grow"><b>${esc(r.text.replace("{s}", plSchwelle(r)))}</b><small>${esc(plIst(r))}${r.voll ? "" : " · noch nicht genug abgeschlossene Monate"}</small></div></div>`;
  const kritZeile = (g, k, i) => `<label class="v2-modlbl v2-pl-krit"><input type="checkbox" data-act="plan-krit" data-id="${esc(g.code)}" data-val="${i}" ${k.erledigt ? "checked" : ""}> ${esc(k.text)}</label>`;
  const gateDetail = (g) => `${(g.regeln_stand || []).map(regelZeile).join("") || ""}${g.kriterien.length ? `<h3 class="v2-h3">Kriterien</h3>${g.kriterien.map((k, i) => kritZeile(g, k, i)).join("")}` : ""}
    ${g.koop_noetig || g.koop_anzahl ? `<div class="v2-kv" style="margin-top:8px"><span>Kooperationen je Monat</span><b>${g.koop_anzahl || "–"} geplant${g.koop_noetig ? ` · ${g.koop_noetig} nötig für das Säulenziel` : ""}</b></div>` : ""}
    ${g.notiz ? `<small class="v2-sub">${esc(g.notiz)}</small>` : ""}`;
  const tz = (d.teilzeit || []).map(t => `<div class="v2-msg">📅 ${esc(t.gate)} ${esc(t.name)} ist ${t.stand} von ${t.von} Monaten auf Kurs – jetzt den Teilzeit-Antrag vorbereiten (3 Monate Vorlauf). LUNA legt dafür ein To-do an.</div>`).join("");
  const naechstes = g0 ? tile(`Nächstes Ziel: ${g0.code} · ${g0.name}`, tz + gateDetail(g0) + (g0.fruehestens ? `<small class="v2-sub">Frühestens ${esc(plMonat(g0.fruehestens))}. Erreicht, wenn alle Regeln und Kriterien erfüllt sind.</small>` : ""), "w8 v2-sl")
    : tile("Alle Gates erreicht", emptyRow("Glückwunsch – alle Meilensteine sind erfüllt."), "w8 v2-sl");
  // Ampel je Säule
  const amp = d.ampeln.length ? `<table class="v2-table"><thead><tr><th>Säule</th><th style="text-align:right">Ist</th><th style="text-align:right">Ziel</th><th></th></tr></thead><tbody>${d.ampeln.map(a => `<tr><td><i class="v2-sl-punkt" style="background:${SL_FARBE[a.gruppe] || SL_FARBE.ohne}"></i>${esc(a.name)}</td><td style="text-align:right" title="3-Monats-Schnitt ${esc(cent2eur(a.schnitt3_cent))}">${esc(cent2eur(a.letzter_cent))}</td><td style="text-align:right">${esc(cent2eur(a.ziel_cent))}</td><td style="text-align:right"><span class="v2-badge ${PL_AMPEL[a.ampel][0]}">${PL_AMPEL[a.ampel][1]} ${a.quote}%</span></td></tr>`).join("")}</tbody></table>
    <small class="v2-sub">Deckungsbeitrag im letzten abgeschlossenen Monat (${esc(plMonat(d.bis_monat))}) gegen das Säulenziel von ${esc(g0 ? g0.code : "–")}. Grün ab 95 %, gelb ab 80 %, rot darunter oder zwei Monate gelb in Folge.</small>` : emptyRow("Für das nächste Gate sind keine Säulenziele hinterlegt.");
  // Kooperationen Soll/Ist
  const k = d.koop, kmx = Math.max(1, k.soll_anzahl, ...k.monate.map(m => m.anzahl));
  const koop = `<div class="v2-kv"><span>Soll je Monat (${esc(g0 ? g0.code : "–")})</span><b>${k.soll_anzahl} Kooperation(en) · ${esc(cent2eur(k.soll_cent))}</b></div>
    <div class="v2-fin-monate v2-pl-koop">${k.monate.map(m => `<div class="v2-fin-monat" title="${esc(plMonat(m.monat))}: ${m.anzahl} Kooperation(en), ${esc(cent2eur(m.cent))}"><div class="v2-fin-saeulen"><i style="height:${Math.round(m.anzahl / kmx * 100)}%;background:${m.anzahl >= k.soll_anzahl && k.soll_anzahl ? "var(--v2-green)" : SL_FARBE.S1};width:60%"></i></div><small>${esc(plMonat(m.monat).slice(0, 3))}</small><small><b>${m.anzahl}</b></small></div>`).join("")}</div>
    <small class="v2-sub">Anzahl Kooperationen (Säule S1) je Monat; grün = Soll erreicht. Euro im Tooltip.</small>`;
  // Gewinn je Monat
  const gmx = Math.max(1, ...d.monate.map(m => Math.abs(m.gewinn_cent)));
  const gewinn = `<div class="v2-fin-monate">${d.monate.map(m => `<div class="v2-fin-monat" title="${esc(plMonat(m.monat))}: Gewinn ${esc(cent2eur(m.gewinn_cent))} · Einnahmen ${esc(cent2eur(m.einnahmen_cent))}"><div class="v2-fin-saeulen"><i style="height:${Math.max(1, Math.round(Math.abs(m.gewinn_cent) / gmx * 100))}%;background:${m.gewinn_cent >= 0 ? "var(--v2-green)" : "var(--v2-red)"};width:60%"></i></div><small>${esc(plMonat(m.monat).slice(0, 3))}</small></div>`).join("")}</div>
    <small class="v2-sub">Gewinn wie in den Finanzen (Einnahmen minus absetzbare Ausgaben); rot = Verlust.</small>`;
  // Weg je Säule und Gate
  const codes = d.auswahl.ziel_codes.filter(c => d.gates.some(g => g.ziele[c]));
  const weg = `<small class="v2-sub v2-sl-wisch">← seitlich wischen: weitere Gates</small><div class="v2-tab-scroll"><table class="v2-table v2-pl-weg"><thead><tr><th>Säule</th>${d.gates.map(g => `<th style="text-align:right">${esc(g.code)}</th>`).join("")}</tr></thead><tbody>
    ${codes.map(c => `<tr><td><i class="v2-sl-punkt" style="background:${SL_FARBE[c.slice(0, 2)] || SL_FARBE.ohne}"></i>${esc(c + " · " + d.auswahl.saeulen[c])}</td>${d.gates.map(g => `<td style="text-align:right">${g.ziele[c] ? esc(cent2eur(g.ziele[c])) : "–"}</td>`).join("")}</tr>`).join("")}
    <tr class="v2-sl-ohne"><td>minus Fixkosten</td>${d.gates.map(() => `<td style="text-align:right">−${esc(cent2eur(d.plan.annahmen.fixkosten_cent))}</td>`).join("")}</tr></tbody>
    <tfoot><tr><td><b>Gewinn-Ziel je Monat</b></td>${d.gates.map(g => `<td style="text-align:right"><b>${g.ziel_summe_cent ? esc(cent2eur(g.ziel_gewinn_cent)) : "–"}</b></td>`).join("")}</tr>
    <tr><td>Kooperationen je Monat</td>${d.gates.map(g => `<td style="text-align:right">${g.koop_anzahl || g.koop_noetig || "–"}${g.koop_noetig && g.koop_anzahl !== g.koop_noetig ? ` <small>(nötig ${g.koop_noetig})</small>` : ""}</td>`).join("")}</tr>
    <tr><td>Stunden für Kooperationen</td>${d.gates.map(g => `<td style="text-align:right">${g.stunden_koop ? esc(String(g.stunden_koop).replace(".", ",")) + " h" : "–"}</td>`).join("")}</tr>
    <tr><td>frühestens</td>${d.gates.map(g => `<td style="text-align:right">${esc(plMonat(g.fruehestens) || "–")}</td>`).join("")}</tr></tfoot></table></div>
    <small class="v2-sub">Ziele sind Deckungsbeitrag je Monat und Säule. „Nötig“ = Säulenziel Kooperationen geteilt durch Ø ${esc(cent2eur(d.plan.annahmen.koop_schnitt_cent))} je Kooperation.</small>`;
  const andere = d.gates.filter(g => !g.naechstes).map(g => `<details class="v2-pl-gate"><summary><b>${esc(g.code)} · ${esc(g.name)}</b> ${g.erreicht ? `<span class="v2-badge ok">erreicht</span>` : ""}</summary>${gateDetail(g)}</details>`).join("");
  const verlauf = d.verlauf.map(v => `<div class="v2-list-row"><div class="grow"><b>${esc(datumKurz(v.ts.slice(0, 10)))} ${esc(v.ts.slice(11, 16))}</b><small>${esc(v.notiz || "Plan geändert")}${v.von ? " · " + esc(v.von) : ""}</small></div></div>`).join("");
  const pers = Object.keys(d.auswahl.personen).map(p => { const w = d.plan.personen[p] || {}; return `<div class="v2-pl-person"><b>${esc(d.auswahl.personen[p])}</b><small>Netto-Bedarf ${esc(cent2eur(w.netto_cent))} · E ${esc(cent2eur(w.E_cent))} · L ${esc(cent2eur(w.L_cent))}</small></div>`; }).join("");
  return `${tile("Weg zur Selbstständigkeit", leiter, "w12 v2-sl", knopf)}
    ${naechstes}
    ${tile("Ampel je Säule", amp, "w4 v2-sl")}
    ${tile("Kooperationen Soll/Ist", koop, "w6 v2-sl")}
    ${tile("Gewinn je Monat", gewinn, "w6 v2-sl")}
    ${tile("Ziele je Säule und Gate", weg, "w12 v2-sl")}
    ${tile("Weitere Gates", andere || emptyRow("Keine weiteren Gates."), "w8 v2-sl")}
    ${tile("Personen und Annahmen", pers + `<div class="v2-kv"><span>Ø je Kooperation</span><b>${esc(cent2eur(d.plan.annahmen.koop_schnitt_cent))}</b></div><div class="v2-kv"><span>Fixkosten je Monat</span><b>${esc(cent2eur(d.plan.annahmen.fixkosten_cent))}</b></div><div class="v2-kv"><span>Stunden je Kooperation</span><b>${esc(String(d.plan.annahmen.stunden_je_koop).replace(".", ","))}</b></div><small class="v2-sub">E = Ersatzbedarf (Gewinn je Monat, der ein Vollzeit-Netto ersetzt), L = Netto-Lücke durch den Brückenjob. In Regeln als E_nils, L_celine usw. nutzbar.</small>`, "w4 v2-sl")}
    ${tile("Änderungsverlauf", verlauf || emptyRow("Noch keine Änderung."), "w12 v2-sl")}`;
}
// Plan-Formular: alles als Text/Euro, der Server prüft und rechnet in Cent
function plEditor(plan) {
  const a = PL.auswahl, eurF = (c) => c ? cent2feld(c) : "";
  const inp = (attr, wert, ph = "", mode = "decimal") => `<input class="v2-inp" ${attr} value="${esc(wert)}" placeholder="${esc(ph)}" inputmode="${mode}">`;
  const pers = Object.keys(a.personen).map(p => { const w = plan.personen[p] || {}; return `<div class="v2-an-zeile v2-pl-4"><div class="v2-feld"><small>Person</small><b>${esc(a.personen[p])}</b></div>
      <label class="v2-feld"><small>Netto-Bedarf je Monat (€)</small>${inp(`data-pp="${p}" data-k="netto_cent"`, eurF(w.netto_cent))}</label>
      <label class="v2-feld"><small>E – Ersatzbedarf Gewinn (€)</small>${inp(`data-pp="${p}" data-k="E_cent"`, eurF(w.E_cent))}</label>
      <label class="v2-feld"><small>L – Netto-Lücke Brückenjob (€)</small>${inp(`data-pp="${p}" data-k="L_cent"`, eurF(w.L_cent))}</label></div>`; }).join("");
  const an = plan.annahmen;
  const regel = (gi, r, ri) => `<div class="v2-an-zeile v2-pl-regel" data-regel="${gi}">
      <label class="v2-feld"><small>Was</small><select class="v2-inp" data-r="was">${Object.entries(a.was).map(([k, l]) => `<option value="${esc(k)}" ${k === r.was ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></label>
      <label class="v2-feld"><small>Art</small><select class="v2-inp" data-r="art">${Object.entries(a.arten).map(([k, l]) => `<option value="${esc(k)}" ${k === r.art ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></label>
      <label class="v2-feld"><small>Monate</small>${inp('data-r="monate"', r.monate || 6, "", "numeric")}</label>
      <label class="v2-feld"><small>x (bei x von y)</small>${inp('data-r="x"', r.x || "", "", "numeric")}</label>
      <label class="v2-feld"><small>Schwelle (€ oder Formel)</small>${inp('data-r="schwelle"', r.schwelle || "", "z. B. 1000 oder 2*L_nils", "text")}</label>
      <button class="v2-btn sm" data-act="plan-regel-weg" data-id="${gi}" data-val="${ri}" aria-label="Regel entfernen">✕</button></div>`;
  const gate = (g, gi) => `<details class="v2-pl-gate" data-gate="${gi}" ${gi === plan._offen ? "open" : ""}><summary><b>${esc(g.code || "neu")} · ${esc(g.name || "")}</b></summary>
      <div class="v2-an-zeile v2-pl-4"><label class="v2-feld"><small>Kürzel *</small>${inp('data-g="code"', g.code || "", "G1", "text")}</label>
        <label class="v2-feld"><small>Name *</small>${inp('data-g="name"', g.name || "", "", "text")}</label>
        <label class="v2-feld"><small>Frühestens (JJJJ-MM)</small>${inp('data-g="fruehestens"', g.fruehestens || "", "2027-06", "text")}</label>
        <label class="v2-feld"><small>Kooperationen je Monat</small>${inp('data-g="koop_anzahl"', g.koop_anzahl || "", "", "numeric")}</label></div>
      <h3 class="v2-h3">Säulenziele (Deckungsbeitrag je Monat, €)</h3>
      <div class="v2-pl-ziele">${a.ziel_codes.map(c => `<label class="v2-feld"><small>${esc(c + " · " + a.saeulen[c])}</small>${inp(`data-z="${c}"`, eurF((g.ziele || {})[c]))}</label>`).join("")}</div>
      <h3 class="v2-h3">Regeln mit Kontinuität</h3>${(g.regeln || []).map((r, ri) => regel(gi, r, ri)).join("")}
      <div class="v2-card-actions"><button class="v2-btn sm" data-act="plan-regel-neu" data-id="${gi}">+ Regel</button></div>
      <label class="v2-feld" style="margin-top:10px"><small>Kriterien zum Abhaken (eine Zeile je Kriterium)</small><textarea class="v2-inp" rows="3" data-g="kriterien">${esc((g.kriterien || []).map(k => k.text).join("\n"))}</textarea></label>
      <label class="v2-feld"><small>Notiz</small>${inp('data-g="notiz"', g.notiz || "", "", "text")}</label>
      <div class="v2-card-actions"><button class="v2-btn sm" data-act="plan-gate-weg" data-id="${gi}">Gate entfernen</button></div></details>`;
  openModal("Plan bearbeiten", `<div class="v2-form v2-pl-form" id="pl-form">
    <h3 class="v2-h3">Personen</h3>${pers}
    <h3 class="v2-h3">Annahmen</h3><div class="v2-an-zeile"><label class="v2-feld"><small>Ø je Kooperation (€)</small>${inp('data-a="koop_schnitt_cent"', eurF(an.koop_schnitt_cent))}</label>
      <label class="v2-feld"><small>Fixkosten je Monat (€)</small>${inp('data-a="fixkosten_cent"', eurF(an.fixkosten_cent))}</label>
      <label class="v2-feld"><small>Stunden je Kooperation</small>${inp('data-a="stunden_je_koop"', an.stunden_je_koop ? String(an.stunden_je_koop).replace(".", ",") : "")}</label></div>
    <h3 class="v2-h3">Gates (Meilensteine, Reihenfolge = Leiter)</h3>${(plan.gates || []).map(gate).join("")}
    <div class="v2-card-actions"><button class="v2-btn sm" data-act="plan-gate-neu">+ Gate</button></div>
    <small class="v2-sub">Formeln in Schwellen: Zahlen in €, dazu E_nils, L_nils, N_nils, E_celine, L_celine, N_celine, FIX, KOOP, verbunden mit + und *, z. B. „E_nils+2*L_celine“. Bei „Kooperationen“ ist die Schwelle eine Anzahl.</small>
    <label class="v2-feld"><small>Was wurde geändert? (für den Verlauf)</small><input class="v2-inp" id="pl-notiz" placeholder="z. B. Netto-Lücke Nils angepasst"></label>
    <div id="pl-msg"></div>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="plan-speichern">Speichern</button></div></div>`, true);
}
function plSammeln() {
  const f = $("#pl-form"), v = (el) => el ? el.value.trim() : "";
  const plan = { personen: {}, annahmen: {}, gates: [] };
  f.querySelectorAll("[data-pp]").forEach(el => { (plan.personen[el.dataset.pp] = plan.personen[el.dataset.pp] || {})[el.dataset.k] = v(el); });
  f.querySelectorAll("[data-a]").forEach(el => { plan.annahmen[el.dataset.a] = v(el); });
  const alt = (PL.plan.gates || []);
  f.querySelectorAll("[data-gate]").forEach(box => {
    const g = { ziele: {}, regeln: [] }; box.querySelectorAll("[data-g]").forEach(el => { g[el.dataset.g] = v(el); });
    box.querySelectorAll("[data-z]").forEach(el => { if (v(el)) g.ziele[el.dataset.z] = v(el); });
    box.querySelectorAll("[data-regel]").forEach(z => { const r = {}; z.querySelectorAll("[data-r]").forEach(el => { r[el.dataset.r] = v(el); }); g.regeln.push(r); });
    const vorher = alt.find(x => x.code === g.code) || { kriterien: [] };
    g.kriterien = (g.kriterien || "").split("\n").map(t => t.trim()).filter(Boolean).map(t => ({ text: t, erledigt: !!(vorher.kriterien.find(k => k.text === t) || {}).erledigt }));
    plan.gates.push(g);
  });
  return plan;
}
async function slZuordnen(liste, msg) {
  const r = await jpost("/api/finanzen/saeulen/zuordnen", { zuordnungen: liste });
  if (!r || !r.ok) { const m = $("#sl-msg"); if (m) m.innerHTML = `<div class="v2-msg err">${esc((r && r.hinweis) || "Keine Verbindung zum Server.")}</div>`; return; }
  return renderFinanzen(msg || "Säule gespeichert.");
}
document.addEventListener("change", (e) => { const s = e.target.closest && e.target.closest("[data-sl-bezug]"); if (!s) return;
  s.disabled = true; slZuordnen([{ bezug: s.dataset.slBezug, saeule: s.value }]); });
// Etappe 26: kalkulatorische Kosten (eigene Arbeitszeit, Fahrten) -- zuschaltbar, nie Teil der echten Zahlen/EÜR
function finKalkAn() { try { return localStorage.getItem("luna-fin-kalk") !== "aus"; } catch (e) { return true; } }
// Etappe 27: Plattform-Einnahmen -- erzielt je Monat neben ausgezahlt (Zufluss)
async function finPlattformTile(jahr) {
  const d = await jget(`/api/finanzen/plattform?jahr=${jahr}`);
  if (!d || (!(d.auszahlungen || []).length && !(d.geschaetzt || []).length)) return "";
  const wg = ((d.auszahlungen || [])[0] || {}).waehrung || "USD", mx = Math.max(...d.erzielt.map(m => m.fremd_cent), 1);
  const MN = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"];
  const balken = d.erzielt.map(m => `<div class="v2-pf-m" title="${esc(MN[Number(m.monat.slice(5)) - 1])} ${esc(m.monat.slice(0, 4))}: ${fremdTxt(m.fremd_cent, wg)} ≈ ${esc(cent2eur(m.eur_cent))}">
      <span class="v2-pf-b"><i style="height:${Math.max(3, Math.round(m.fremd_cent / mx * 100))}%"></i></span><small>${esc(MN[Number(m.monat.slice(5)) - 1])}${m.monat.slice(0, 4) !== String(jahr) ? " " + m.monat.slice(2, 4) : ""}</small><b>${fremdTxt(m.fremd_cent, wg).replace(",00", "")}</b></div>`).join("");
  const liste = d.auszahlungen.map(a => `<div class="v2-list-row klick" data-act="bl-detail" data-id="${esc(a.nummer)}" role="button" tabindex="0"><span>💸</span><div class="grow"><b>${esc(datumKurz(a.zufluss))} · ${fremdTxt(a.fremd_cent, a.waehrung)} → ${esc(cent2eur(a.eur_cent))}</b><small>erzielt ${esc(datumKurz(a.von))} – ${esc(datumKurz(a.bis))} · ${esc(a.nummer)}${a.quelle === "hand" ? " · von Hand" : ""}</small></div></div>`).join("");
  return tile(`Plattform-Einnahmen ${jahr} · Facebook`, `<div class="v2-kpi">${esc(cent2eur(d.ausgezahlt_eur_cent))} <span class="v2-sub" style="font-size:13px">ausgezahlt (${fremdTxt(d.ausgezahlt_fremd_cent, wg)})</span></div>
    ${balken ? `<h3 class="v2-h3" style="margin-top:10px">Erzielt je Monat</h3><div class="v2-pf">${balken}</div>` : ""}
    <h3 class="v2-h3">Auszahlungen</h3>${liste || emptyRow("Noch keine Auszahlung in " + jahr + ".")}${finSchaetzung(d, MN)}<small class="v2-sub">${esc(d.hinweis)}</small>`, "w12");
}
// META_ZAHLEN MZ4: Metas eigene Schaetzung je Monat (USD + Euro zum EZB-Kurs) und Abgleich mit der Auszahlung
function finSchaetzung(d, MN) {
  const g = d.geschaetzt || []; if (!g.length) return "";
  const ab = Object.fromEntries((d.abgleich || []).map(x => [x.monat, x]));
  const zeilen = g.map(m => { const a = ab[m.monat]; return `<tr><td>${esc(MN[Number(m.monat.slice(5)) - 1])} ${esc(m.monat.slice(0, 4))}${m.tage < 28 ? ` <small class="v2-sub">(${m.tage} Tage)</small>` : ""}</td>
      <td style="text-align:right;white-space:nowrap">${fremdTxt(m.usd_cent, "USD")}</td><td style="text-align:right;white-space:nowrap">${m.eur_cent == null ? "–" : "≈ " + esc(cent2eur(m.eur_cent))}</td>
      <td style="text-align:right;white-space:nowrap">${a ? `${fremdTxt(a.ausgezahlt_usd_cent, "USD")} <small class="v2-sub">(${a.abweichung_prozent > 0 ? "+" : ""}${esc(String(a.abweichung_prozent).replace(".", ","))} %)</small>` : "–"}</td></tr>`; }).join("");
  return `<h3 class="v2-h3">Meta-Schätzung je Monat</h3><div class="v2-tab-scroll"><table class="v2-table"><thead><tr><th>Monat</th><th style="text-align:right">geschätzt</th><th style="text-align:right">in Euro</th><th style="text-align:right">ausgezahlt</th></tr></thead><tbody>${zeilen}</tbody></table></div>
    <small class="v2-sub">${esc(d.geschaetzt_hinweis || "")} LUNA holt die Schätzung jede Nacht; „ausgezahlt“ steht, sobald die Abrechnung des Monats als Beleg da ist.</small><br>`;
}
function finKalkTile(u, zn) {
  const kk = u.kalkulatorisch; if (!kk) return "";
  const an = finKalkAn();
  const schalter = `<label class="v2-modlbl"><input type="checkbox" data-act="fin-kalk" ${an ? "checked" : ""}> Kalkulatorische Kosten zeigen</label>`;
  if (!an) return tile("Kalkulatorisch · " + zn, `${schalter}<small class="v2-sub">Ausgeblendet. Echte Zahlen und EÜR sind davon nie betroffen.</small>`, "w12");
  return tile("Kalkulatorisch (nicht steuerlich) · " + zn, `${schalter}
    <div class="v2-an-intern" style="border-top:none"><div class="v2-kv"><span>Eigene Arbeitszeit ${esc(dauerTxt(kk.minuten || 0))}</span><b>−${cent2eur(kk.zeit_cent)}</b></div>
    <div class="v2-kv"><span>Fahrten ${esc(String(kk.km || 0))} km</span><b>−${cent2eur(kk.fahrt_cent)}</b></div>
    <div class="v2-kv"><span>Gewinn (echt)</span><b>${cent2eur(u.kennzahlen.gewinn_cent)}</b></div>
    <div class="v2-kv"><span><b>Ergebnis inkl. kalkulatorischer Kosten</b></span><b style="${kk.gewinn_inkl_cent < 0 ? "color:var(--v2-red)" : ""}">${cent2eur(kk.gewinn_inkl_cent)}</b></div></div>
    <small class="v2-sub">${esc(kk.hinweis)}</small>`, "w12");
}
function vvHtml(v) {
  return `<div class="v2-kpi">${esc(cent2eur(v.verbleibend_cent))} <span class="v2-sub" style="font-size:12px">noch verrechenbar</span></div>
    <div class="v2-re-balken"><i style="width:${v.betrag_cent ? Math.round(v.verrechnet_cent / v.betrag_cent * 100) : 0}%;background:var(--v2-green)"></i></div>
    <small class="v2-sub">Verlust ${v.aus_jahr}: ${esc(cent2eur(v.betrag_cent))} · Gewinn ${v.aus_jahr + 1} bisher ${esc(cent2eur(v.gewinn_cent))} · davon verrechnet ${esc(cent2eur(v.verrechnet_cent))}. Das Finanzamt verrechnet den Verlust automatisch mit dem Gewinn (§ 10d EStG) — er gehört nicht in die Anlage EÜR.</small>`;
}
// Drill-down: die Buchungen hinter einer Zahl; die Summe muss der Kachel entsprechen (Abnahme gegen Rohdaten)
async function finDrill(query) {
  openModal("Buchungen", `<div class="v2-empty">Lade…</div>`, true);
  const d = await jget(`/api/finanzen/posten?jahr=${FIN_JAHR}&${query}`);
  if (!d || !d.kennzahlen) return openModal("Buchungen", emptyRow("Nicht verfügbar."), true);
  const q = new URLSearchParams(query), k = d.kennzahlen;
  const teile = [finZeitName(q.get("zeitraum") || "jahr", d.jahr), q.get("art") === "einnahme" ? "Einnahmen" : q.get("art") === "ausgabe" ? "Ausgaben" : "Einnahmen und Ausgaben",
    q.get("kategorie") ? (d.zeilen[0] || {}).position || q.get("kategorie") : "", q.get("gegenpartei") || ""].filter(Boolean);
  const summe = `<div class="v2-an-zeile" style="margin:6px 0 12px">${q.get("art") !== "ausgabe" ? `<div class="v2-kv"><span>Einnahmen (zählen)</span><b style="color:var(--v2-green)">${esc(cent2eur(k.einnahmen_cent))}</b></div>` : ""}
    ${q.get("art") !== "einnahme" ? `<div class="v2-kv"><span>Ausgaben (absetzbar)</span><b style="color:var(--v2-red)">${esc(cent2eur(k.ausgaben_cent))}</b></div>` : ""}
    ${!q.get("art") ? `<div class="v2-kv"><span>Gewinn</span><b>${esc(cent2eur(k.gewinn_cent))}</b></div>` : ""}</div>`;
  openModal(teile.join(" · "), summe + (d.zeilen.length ? finTabelle(d.zeilen, true) : emptyRow("Keine Buchungen in diesem Zeitraum."))
    + `<small class="v2-sub">Zeile anklicken: Rechnung/Beleg öffnen. Stornierte Zahlungen sind durchgestrichen und zählen nicht; Abschreibung erscheint monatlich.</small>`, true);
}
function finTabelle(zeilen, summe) {
  zeilen = [...zeilen].sort((a, b) => String(b.datum || "").localeCompare(String(a.datum || "")));   // neueste oben, egal wie geliefert (CEO 2026-10-06)
  const rows = zeilen.map(z => `<tr class="klick${z.storniert ? " v2-fin-storno" : ""}" data-act="${String(z.bezug).startsWith("RE-") ? "re-detail" : FIN_ACT[z.quelle]}" data-id="${esc(z.bezug)}"><td>${z.quelle === "afa" ? esc(z.datum.slice(5, 7) + "/" + z.datum.slice(0, 4)) : esc(datumDe(z.datum))}${z.zuordnung_jahr ? ` <small title="10-Tage-Regel">→ ${esc(z.zuordnung_jahr)}</small>` : ""}</td><td><b>${esc(z.bezug)}</b></td><td>${z.firma_nr ? `<small class="v2-sub">${esc(z.firma_nr)}</small> ` : ""}${esc(z.gegenpartei || "")}</td><td>${esc(z.text || "")}${z.storniert ? ` <span class="v2-badge err">storniert</span>` : ""}</td><td><small>${esc(z.position)}</small></td>
    <td style="text-align:right;color:var(--v2-green)">${z.art === "einnahme" ? esc(cent2eur(z.betrag_cent)) : ""}</td><td style="text-align:right;color:var(--v2-red)">${z.art === "ausgabe" && z.quelle !== "afa" ? esc(cent2eur(z.betrag_cent)) : ""}</td>${summe ? `<td style="text-align:right">${z.art === "ausgabe" && !z.storniert ? esc(cent2eur(z.abziehbar_cent)) : ""}</td>` : ""}</tr>`).join("");
  const gueltig = zeilen.filter(z => !z.storniert), s = (a, feld) => gueltig.filter(z => z.art === a).reduce((x, z) => x + z[feld], 0);
  const fuss = summe ? `<tfoot><tr><td></td><td></td><td></td><td><b>Summe</b></td><td></td><td style="text-align:right"><b>${esc(cent2eur(s("einnahme", "betrag_cent")))}</b></td><td style="text-align:right"><b>${esc(cent2eur(s("ausgabe", "betrag_cent")))}</b></td><td style="text-align:right"><b>${esc(cent2eur(s("ausgabe", "abziehbar_cent")))}</b></td></tr></tfoot>` : "";
  return `<div class="v2-tab-scroll"><table class="v2-table"><thead><tr><th>Bezahlt am</th><th>Beleg</th><th>Gegenpartei</th><th>Wofür</th><th>Position (EÜR)</th><th style="text-align:right">Einnahme</th><th style="text-align:right">Zahlung</th>${summe ? `<th style="text-align:right" title="Was in der EÜR zählt: Bewirtung 70 %, Anlagen über die monatliche Abschreibung">absetzbar</th>` : ""}</tr></thead><tbody>${rows}</tbody>${fuss}</table></div>`;
}
async function finJournal(jahr) {
  const d = await jget("/api/finanzen/journal?jahr=" + jahr) || { zeilen: [] };
  const inhalt = d.zeilen.length ? finTabelle(d.zeilen, true) : emptyRow("Keine Zahlungen in " + jahr + ".");
  return tile("Journal " + jahr + " — alle Zahlungen, neueste oben", inhalt + `<div class="v2-card-actions" style="margin-top:10px"><a class="v2-btn" data-kalk-link href="/api/finanzen/journal?jahr=${jahr}&format=csv">⬇ Als CSV (Excel/Numbers)</a><label class="v2-modlbl"><input type="checkbox" data-act="fin-kalk-export"> kalkulatorische Kosten beilegen</label><small class="v2-sub">Stornierte Zahlungen bleiben sichtbar, zählen aber nicht. „→ Jahr“ = 10-Tage-Regel.</small></div>`, "w12");
}
async function finEuer(jahr) {
  const e = await jget("/api/finanzen/euer?jahr=" + jahr);
  if (!e) return emptyRow("EÜR nicht verfügbar.");
  const zeile = (name, c, fett) => `<tr><td>${fett ? "<b>" + esc(name) + "</b>" : esc(name)}</td><td style="text-align:right">${fett ? "<b>" + esc(cent2eur(c)) + "</b>" : esc(cent2eur(c))}</td></tr>`;
  const tab = `<table class="v2-table v2-fin-euer"><tbody>
    <tr><th colspan="2">Betriebseinnahmen</th></tr>${e.einnahmen.map(x => zeile(x.position, x.betrag_cent)).join("")}${zeile("Summe Betriebseinnahmen", e.einnahmen_cent, true)}
    <tr><th colspan="2">Betriebsausgaben</th></tr>${e.ausgaben.length ? e.ausgaben.map(x => zeile(x.position, x.betrag_cent)).join("") : `<tr><td colspan="2"><small>keine</small></td></tr>`}${zeile("Summe Betriebsausgaben", e.ausgaben_cent, true)}
    <tr class="v2-fin-gewinn"><td><b>${e.gewinn_cent >= 0 ? "Gewinn" : "Verlust"}</b></td><td style="text-align:right"><b>${esc(cent2eur(e.gewinn_cent))}</b></td></tr></tbody></table>`;
  return tile("Einnahmen-Überschuss-Rechnung " + jahr, tab + `<small class="v2-sub">${esc(e.hinweis)}${e.bewirtung_nicht_abziehbar_cent ? ` Nicht abziehbarer Bewirtungsanteil (30 %): ${esc(cent2eur(e.bewirtung_nicht_abziehbar_cent))}.` : ""} Stand: vorläufig, bis das Jahr abgeschlossen ist.</small>`, "w8")
    + tile("So entsteht die Zahl", `<div class="v2-sub" style="line-height:1.6">Gezählt wird, wann Geld <b>geflossen</b> ist (Zahlungsdatum), nicht das Rechnungsdatum.<br>Als Kleinunternehmer ist der <b>Bruttobetrag</b> die Ausgabe.<br>Bewirtung zählt zu 70 %.<br>Geräte über 800 € werden über die Nutzungsdauer <b>abgeschrieben</b> (Reiter „Anlagen“); Computer und Software dürfen sofort voll abgesetzt werden.</div>`, "w4");
}
// Jahresabschluss (Etappe 9): Prüfung vor der Steuererklärung, EÜR je Zeile für ELSTER, Export und PDF
async function finAbschluss(jahr) {
  const d = await jget("/api/finanzen/abschluss?jahr=" + jahr);
  if (!d) return emptyRow("Jahresabschluss nicht verfügbar.");
  const pr = d.pruefung, eu = d.euer, offenPflicht = pr.filter(p => !p.ok && p.pflicht).length;
  const pruef = pr.map(p => `<div class="v2-list-row${p.ziel ? " klick" : ""}" ${p.ziel ? `data-tab="${esc(p.ziel)}"` : ""}><span class="v2-badge ${p.ok ? "ok" : p.pflicht ? "err" : "wartet"}">${p.ok ? "✓" : p.pflicht ? "offen" : "Hinweis"}</span><div class="grow"><b>${esc(p.text)}</b>${p.detail ? `<small>${esc(p.detail)}</small>` : ""}</div>${p.ziel ? "<span>›</span>" : ""}</div>`).join("");
  const zeile = (z, t, c, fett, kz) => `<tr><td style="width:70px">${z ? `<span class="v2-badge neutral">${esc(z)}</span>` : "<small>–</small>"}</td><td style="width:70px">${kz ? `<small>Kz ${esc(kz)}</small>` : ""}</td><td>${fett ? "<b>" + esc(t) + "</b>" : esc(t)}</td><td style="text-align:right">${fett ? "<b>" + esc(cent2eur(c)) + "</b>" : esc(cent2eur(c))}</td></tr>`;
  const ein = eu.zeilen.filter(z => z.art === "einnahme"), aus = eu.zeilen.filter(z => z.art !== "einnahme");   // in Formular-Reihenfolge
  const tab = `<table class="v2-table v2-fin-euer"><thead><tr><th>Zeile</th><th>Kennzahl</th><th>Position (Anlage EÜR)</th><th style="text-align:right">Eintragen</th></tr></thead><tbody>
    ${ein.map(z => zeile(z.zeile, z.amtlich || z.position, z.betrag_cent, false, z.kz)).join("")}
    ${aus.map(z => zeile(z.zeile, z.amtlich || z.position, z.betrag_cent, false, z.kz)).join("")}
    <tr class="v2-fin-gewinn"><td></td><td></td><td><b>${eu.gewinn_cent >= 0 ? "Gewinn" : "Verlust"}</b> <small>(ELSTER rechnet die Summen selbst)</small></td><td style="text-align:right"><b>${esc(cent2eur(eu.gewinn_cent))}</b></td></tr></tbody></table>`;
  return tile(`Vor der Steuererklärung ${jahr}`, (offenPflicht ? `<div class="v2-msg err" style="margin-bottom:8px">${offenPflicht} Punkt(e) noch offen — erst klären, dann Export und ELSTER.</div>` : `<div class="v2-msg ok" style="margin-bottom:8px">Alles Nötige erledigt.</div>`) + pruef, "w6")
    + tile(`Export ${jahr}`, `<div class="v2-sub" style="line-height:1.6">Ein ZIP für Finanzamt oder Steuerberater: alle Tabellen (CSV + index.xml nach dem Beschreibungsstandard), das unveränderbare Kassenbuch mit Prüfergebnis, alle Belege im Original und die EÜR als PDF.</div>
      <div class="v2-card-actions" style="margin-top:12px"><a class="v2-btn pri" data-kalk-link href="/api/finanzen/abschluss/export?jahr=${jahr}">⬇ Export ${jahr} (ZIP)</a><label class="v2-modlbl" title="Als Zusatzdatei – EÜR, Journal und index.xml bleiben unverändert"><input type="checkbox" data-act="fin-kalk-export"> kalkulatorische Kosten als Zusatz beilegen</label><a class="v2-btn" href="/api/finanzen/abschluss/euer.pdf?jahr=${jahr}" target="_blank" rel="noopener">📄 EÜR ${jahr} als PDF</a></div>
      <small class="v2-sub">Geht nur an dich (Download), nichts wird verschickt.</small>`, "w6")
    + tile(`Verlustvortrag aus ${jahr - 1}`, (d.verlustvortrag ? vvHtml(d.verlustvortrag) : `<div class="v2-sub">Kein Verlustvortrag aus ${jahr - 1} erfasst. Hattest du ${jahr - 1} einen Verlust, trag ihn hier ein (Betrag aus deiner EÜR bzw. dem Steuerbescheid).</div>`)
      + `<div class="v2-card-actions" style="margin-top:8px"><button class="v2-btn sm" data-act="fin-vv" data-val="${jahr - 1}">${d.verlustvortrag ? "Ändern" : "Verlustvortrag eintragen"}</button></div>`, "w12")
    + tile(`EÜR ${jahr} für ELSTER — Anlage EÜR`, `<div class="v2-msg" style="margin-bottom:8px">${esc(eu.zeilen_hinweis)}</div>` + tab
      + `<small class="v2-sub">Nur die Zeilen mit Betrag eintragen. Kleinunternehmer: alle Beträge brutto. Das ist eine Eingabehilfe — die Verantwortung für die Erklärung bleibt bei dir.</small>`, "w12");
}
async function finAnlagen(jahr) {
  const d = await jget("/api/finanzen/anlagen?jahr=" + jahr) || { anlagen: [] };
  const rows = d.anlagen.map(a => `<tr class="klick" data-act="bl-detail" data-id="${esc(a.beleg)}"><td><b>${esc(a.bezeichnung)}</b><br><small>${esc(a.beleg)} · ${esc(a.lieferant)}</small></td><td>${esc(datumDe(a.anschaffung))}</td><td style="text-align:right">${esc(cent2eur(a.ak_cent))}</td><td style="text-align:right">${a.nutzungsdauer_jahre} J.</td><td style="text-align:right">${esc(cent2eur(a.afa_jahr_cent))}</td><td style="text-align:right">${esc(cent2eur(a.restwert_cent))}</td></tr>`).join("");
  return tile("Anlageverzeichnis " + jahr, rows ? `<table class="v2-table"><thead><tr><th>Gegenstand</th><th>Angeschafft</th><th style="text-align:right">Kosten</th><th style="text-align:right">Nutzung</th><th style="text-align:right">Abschreibung ${jahr}</th><th style="text-align:right">Restwert 31.12.</th></tr></thead><tbody>${rows}</tbody></table>`
    : emptyRow("Keine Anlagegüter. Geräte über 800 € beim Buchen eines Belegs als „Anlagegut > 800 €“ mit Nutzungsdauer erfassen."), "w12");
}
function zehnTageVerdrahten(datumId, boxId) {   // 10-Tage-Regel: Auswahl nur zwischen 22.12. und 10.01.
  const el = $("#" + datumId), box = $("#" + boxId); if (!el || !box) return;
  const upd = () => { const [y, m, d] = String(el.value).split("-").map(Number); const fenster = (m === 12 && d >= 22) || (m === 1 && d <= 10);
    const n = m === 12 ? y + 1 : y - 1;
    box.innerHTML = fenster ? `<label class="v2-feld"><small>Gehört wirtschaftlich zum Jahr (10-Tage-Regel: nur regelmäßige Zahlungen wie Abos, Miete)</small><select id="${boxId}-jahr"><option value="">${y} (Jahr der Zahlung)</option><option value="${n}">${n}</option></select></label>` : ""; };
  el.addEventListener("change", upd); upd();
}
const zehnTageWert = (boxId) => { const s = $("#" + boxId + "-jahr"); return s ? s.value : ""; };
let EB_FIRMEN = [];
async function ebNeu(art, v) {                                     // v = Vorschlag aus einer Bestellbestaetigung (Mail)
  EB_FIRMEN = (((await jget("/api/crm/kunden")) || {}).firmen || []).filter(x => x.aktiv);
  if (!FIN_KAT) FIN_KAT = ((await jget("/api/finanzen/eigenbelege")) || {}).kategorien || { einnahme: {}, ausgabe: {} };
  const kat = Object.entries(FIN_KAT[art] || {});
  openModal(v ? "🛒 Ausgabe aus Bestellbestätigung" : art === "einnahme" ? "Einnahme ohne eigene Rechnung" : "Ausgabe ohne Beleg", `<div class="v2-form" style="max-width:620px">
    <div class="v2-msg" ${v ? "hidden" : ""}>${art === "einnahme" ? "Zum Beispiel Auszahlungen von YouTube, Instagram oder anderen Plattformen – Geld, für das du keine eigene Rechnung schreibst. Zählt zum Umsatz (Kleinunternehmer-Grenze)." : "Nur wenn es wirklich keinen Beleg gibt (z. B. Kontoführungsgebühr, Parkautomat). Rechnungen bitte unter „📥 Belege“ hochladen."} LUNA vergibt eine Eigenbeleg-Nummer (EB-…); korrigieren geht nur per Storno.</div>
    <div class="v2-an-zeile"><label class="v2-feld"><small>${art === "einnahme" ? "Eingegangen am *" : "Bezahlt am *"}</small><input id="eb-datum" type="date" value="${heuteIso()}"></label>
      <label class="v2-feld"><small>Betrag (€) *</small><input id="eb-betrag" inputmode="decimal" placeholder="z. B. 250,50"></label>
      <label class="v2-feld"><small>Kategorie *</small><select id="eb-kat">${kat.length > 1 ? `<option value="">— wählen —</option>` : ""}${kat.map(([k, l]) => `<option value="${esc(k)}">${esc(l)}</option>`).join("")}</select></label></div>
    <label class="v2-feld"><small>Wofür? *</small><input id="eb-text" placeholder="${art === "einnahme" ? "z. B. YouTube-Auszahlung September" : "z. B. Kontoführungsgebühr Oktober"}"></label>
    <div class="v2-an-zeile"><label class="v2-feld"><small>${art === "einnahme" ? "Von wem" : "An wen"}</small><input id="eb-gegen" list="eb-firmen" placeholder="Firma wählen oder Namen tippen (wird mit eigener Nummer angelegt)"><datalist id="eb-firmen">${EB_FIRMEN.map(x => `<option value="${esc(firmaOption(x))}">`).join("")}</datalist></label>
      <label class="v2-feld"><small>Referenz (Kontoauszug, Transaktions-ID)</small><input id="eb-ref"></label></div>
    <div id="eb-zuord"></div>
    ${v && v.nachweis ? `<div class="v2-msg v2-eb-nachweis">🛒 Aus der Bestellbestätigung vorausgefüllt – bitte Betrag, Datum und Kategorie prüfen.
      <br>📎 Nachweis: <a href="${esc(v.datei)}" target="_blank" rel="noopener">${esc(v.titel || "Mail")}</a> (wird mit dem Eigenbeleg verknüpft)
      <br><small>Hinweis: Als Kleinunternehmer gibt es keinen Vorsteuerabzug; für die EÜR reicht ein nachvollziehbarer Beleg mit Zahlungsnachweis. Im Zweifel entscheidet die Steuerberatung.</small></div><input type="hidden" id="eb-nachweis" value="${esc(v.nachweis)}">` : ""}
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="eb-speichern" data-val="${esc(art)}">✔ Buchen</button><button class="v2-btn" data-modal-close>Abbrechen</button></div><div id="eb-msg" class="v2-msg"></div></div>`, false);
  zehnTageVerdrahten("eb-datum", "eb-zuord");
  if (v) {
    if (v.datum) $("#eb-datum").value = v.datum;
    $("#eb-betrag").value = v.betrag || ""; $("#eb-text").value = v.text || ""; $("#eb-ref").value = v.referenz || "";
    const f = v.firma && EB_FIRMEN.find(x => x.nummer === v.firma);
    $("#eb-gegen").value = f ? `${f.nummer} · ${f.name}` : (v.gegenpartei || "");
    ["eb-datum", "eb-betrag", "eb-text", "eb-gegen", "eb-ref"].forEach(id => { const e = $("#" + id); if (e && e.value) e.classList.add("v2-erkannt"); });
    $("#eb-datum").dispatchEvent(new Event("change", { bubbles: true }));
    $("#eb-kat").focus();
  }
}
async function ebSpeichern(art) {
  const buchung = { art, datum: $("#eb-datum").value, betrag: $("#eb-betrag").value.trim(), kategorie: $("#eb-kat").value, text: $("#eb-text").value.trim(),
    gegenpartei: firmaAusText($("#eb-gegen").value).name, firma: firmaAusText($("#eb-gegen").value).firma, referenz: $("#eb-ref").value.trim(), zuordnung_jahr: zehnTageWert("eb-zuord"), nachweis: ($("#eb-nachweis") || {}).value || "" };
  const r = await jpost("/api/finanzen/eigenbelege", { buchung });
  if (!r || !r.ok) return kundenMsg("eb-msg", (r && r.hinweis) || "Keine Verbindung zum Server.", false);
  closeModal(); FIN_JAHR = Number(buchung.zuordnung_jahr || buchung.datum.slice(0, 4)) || FIN_JAHR;
  if (AKTIV === "finanzen") return renderFinanzen(`${r.nummer} gebucht: ${buchung.text} · ${buchung.betrag} €`);
  return go("finanzen");
}
async function ebDetail(nr, meldung, fehler) {
  const d = await jget("/api/finanzen/eigenbelege") || { eigenbelege: [], kategorien: {} };
  const x = (d.eigenbelege || []).find(e => e.nummer === nr); if (!x) return openModal(nr, emptyRow("Eigenbeleg nicht gefunden."));
  const kat = ((d.kategorien || {})[x.art] || {})[x.kategorie] || x.kategorie;
  openModal(`${nr} · ${x.art === "einnahme" ? "Einnahme" : "Ausgabe"} ohne Beleg`, `${meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}">${esc(meldung)}</div>` : ""}
    <div class="v2-kv"><span>Status</span>${x.status === "storniert" ? `<span class="v2-badge err">storniert</span>` : `<span class="v2-badge ok">gebucht</span>`}</div>
    <div class="v2-kv"><span>${x.art === "einnahme" ? "Eingegangen am" : "Bezahlt am"}</span><b>${esc(datumDe(x.datum))}${x.zuordnung_jahr ? " · zugeordnet " + esc(x.zuordnung_jahr) + " (10-Tage-Regel)" : ""}</b></div>
    <div class="v2-kv"><span>Betrag</span><b>${esc(cent2eur(x.betrag_cent))}</b></div>
    <div class="v2-kv"><span>Kategorie</span><b>${esc(kat)}</b></div>
    ${x.nachweis && x.nachweis.akte_id ? `<div class="v2-kv"><span>Nachweis</span><b><a href="/api/crm/akte/${encodeURIComponent(x.nachweis.akte_id)}/datei" target="_blank" rel="noopener">📎 Bestellbestätigung (Mail)</a></b></div>` : ""}
    <div class="v2-kv"><span>Wofür</span><b>${esc(x.text)}</b></div>
    ${x.gegenpartei ? `<div class="v2-kv"><span>${x.art === "einnahme" ? "Von" : "An"}</span><b>${esc(x.gegenpartei)}</b></div>` : ""}
    ${x.referenz ? `<div class="v2-kv"><span>Referenz</span><b>${esc(x.referenz)}</b></div>` : ""}
    <div class="v2-kv"><span>Erfasst</span><b>${esc(zeit(x.angelegt))} · ${esc(x.von || "")}</b></div>
    ${x.status === "storniert" ? `<div class="v2-kv"><span>Storniert</span><b>${esc(zeit(x.storniert_am))} · ${esc(x.storno_grund)}</b></div>` : `<div class="v2-card-actions"><button class="v2-btn" data-act="eb-storno" data-id="${esc(nr)}">↶ Stornieren …</button></div>`}`);
}

/* =========================== Collab-Radar =========================== */
RENDER.radar = renderCollabRadar;
async function renderCollabRadar() {
  const sub = SUBTAB.radar || "collab";
  const r = await jget("/api/collab-radar" + (sub === "collab" ? "?nur_collab=1" : "")) || {};
  const u = r.uebersicht || {}, ks = r.kontakte || [];
  const wartenBadge = (w) => w === "uns" ? `<span class="v2-badge wartet">Wir am Zug</span>`
    : w === "kontakt" ? `<span class="v2-badge neutral">Warten auf Kontakt</span>` : "";
  const rows = ks.map(k => {
    const todos = (k.offene_todos || []).length;
    const info = k.analysiert ? esc(k.zusammenfassung || k.stand || "—") : "Noch nicht analysiert";
    return `<div class="v2-list-row klick" data-act="radar-kontakt" data-id="${esc(k.contact_id)}">
      <span class="v2-badge ${k.collab ? "ok" : "neutral"}">${k.collab ? "Collab" : "—"}</span>
      <div class="grow"><b>@${esc(k.name)}</b> ${wartenBadge(k.warten_auf)}<small>${info}${todos ? " · " + todos + " To-do" : ""} · ${k.nachrichten || 0} Nachr. (ein ${k.ein}/aus ${k.aus})</small></div><span>›</span></div>`;
  }).join("") || emptyRow(sub === "collab"
    ? "Noch keine Collab-Gespräche erkannt — erst Postfach synchronisieren und analysieren lassen."
    : "Kein Kontakt im Archiv — sag LUNA „synchronisiere das Instagram-Postfach\".");
  const body = `${kpiTile("Collab-Gespräche", String(u.collab || 0), null, "erkannt")}${kpiTile("Wir am Zug", String(u.warten_auf_uns || 0), null, "warten auf uns")}
    ${kpiTile("Offene To-dos", String(u.offene_todos || 0), null, "aus Analysen")}${kpiTile("Unanalysiert", String(u.unanalysiert || 0), null, "Kontakte")}
    ${tile("Kontakte", rows, "w12")}`;
  $("#v2-app").innerHTML = secHead("Collab-Radar") + tabs("radar", [["collab", "Nur Collabs"], ["alle", "Alle Kontakte"]]) + `<div class="v2-grid">${body}</div>`;
}
async function radarKontakt(cid) {
  openModal("Gesprächs-Verlauf", `<div class="v2-empty">Lade Verlauf…</div>`);
  const d = await jget("/api/collab-radar/verlauf?contact_id=" + encodeURIComponent(cid)) || {};
  const rows = (d.nachrichten || []).map(m =>
    `<div class="v2-list-row"><span title="${m.richtung === "ein" ? "eingehend" : "ausgehend"}">${m.richtung === "ein" ? "⬅︎" : "➡︎"}</span><div class="grow"><b>${esc(m.text || "")}</b><small>${m.richtung === "ein" ? "Kontakt" : "Wir"}${m.ts ? " · " + esc(m.ts) : ""}</small></div></div>`
  ).join("") || emptyRow("Kein Verlauf.");
  openModal("Gesprächs-Verlauf", rows);
}

/* =========================== Content (Sub-Tabs) =========================== */
RENDER.content = renderContent;
async function renderContent() {
  const sub = SUBTAB.content || "trends";
  const map = { trends: "/api/trends", ideen: "/api/ideas", drafts: "/api/drafts", quellen: "/api/sources", aiinbox: "/api/ai-inbox" };
  const d = await jget(map[sub]) || {};
  let rows = "";
  if (sub === "trends") rows = (d.trends || []).map(t => card(trendLbl[t.status], t.title, `${esc(t.description || "")}<br><small>${esc(t.source_name || t.source_type || "")}${t.relevance ? " · " + esc(t.relevance) : ""}${t.score != null ? " · " + t.score : ""}</small>${t.source_url ? ` · <a href="${esc(t.source_url)}" target="_blank" rel="noopener">Quelle ↗</a>` : ""}`, ["reviewing", "approved", "ignored"].map(s => btn("trend", t.id, s, trendLbl[s])).join(""), t.status === "approved")).join("");
  if (sub === "ideen") rows = (d.ideas || []).map(x => card(ideaLbl[x.status], x.title, `${esc(x.description || "")}${x.ai_summary ? `<br><small>KI: ${esc(x.ai_summary)}</small>` : ""}${x.next_steps ? `<br><small>Nächste Schritte: ${esc(x.next_steps)}</small>` : ""}`, ["sorted", "planned", "done", "archived"].map(s => btn("idea", x.id, s, ideaLbl[s])).join(""), x.status === "done")).join("");
  if (sub === "drafts") rows = (d.drafts || []).map(x => card(draftLbl[x.status], x.title, `${x.hook ? `<b>Hook:</b> ${esc(x.hook)}<br>` : ""}${esc(x.caption || "")}${(x.hashtags && x.hashtags.length) ? `<br><small>${x.hashtags.map(h => "#" + esc(h)).join(" ")}</small>` : ""}<br><small>${esc(x.platform || "")}${x.content_format ? " · " + esc(x.content_format) : ""}</small>`, ["in_progress", "review", "approved", "scheduled", "published"].map(s => btn("draft", x.id, s, draftLbl[s])).join(""), ["approved", "published", "scheduled"].includes(x.status))).join("");
  if (sub === "quellen") rows = (d.sources || []).map(s => card(s.is_active ? "Aktiv" : "Inaktiv", s.name, `${esc(s.source_type || "")}${s.priority != null ? " · Prio " + s.priority : ""}${s.url ? ` · <a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.url)} ↗</a>` : ""}`, `<button class="v2-btn" data-act="src-toggle" data-id="${esc(s.id)}" data-val="${s.is_active ? "0" : "1"}">${s.is_active ? "Deaktivieren" : "Aktivieren"}</button>`, s.is_active)).join("");
  if (sub === "aiinbox") rows = (d.items || []).map(it => card(recLbl[it.recommendation] || it.recommendation, it.title || "(ohne Titel)", `${esc(it.summary || "")}<br><small>${esc(it.source_type || "")}${it.author ? " · " + esc(it.author) : ""} · Relevanz ${it.hcc_relevance_score ?? "?"} · Machbarkeit ${it.feasibility_score ?? "?"} · Risiko ${it.risk_score ?? "?"}</small>${it.source_url ? ` · <a href="${esc(it.source_url)}" target="_blank" rel="noopener">Quelle ↗</a>` : ""}`, ["use", "investigate", "later", "ignore"].map(rc => btn("ai", it.id, rc, recLbl[rc])).join(""), it.recommendation === "use")).join("");
  $("#v2-app").innerHTML = secHead("Content-Ops") + tabs("content", [["trends", "Trends"], ["ideen", "Ideen-Labor"], ["drafts", "Drafts"], ["quellen", "Quellen"], ["aiinbox", "AI-Inbox"]]) + `<div class="v2-cards">${rows || emptyRow("Leer.")}</div>`;
}
/* =========================== Content-Plan (CONTENT_PLAN C1-C3) =========================== */
// Eigene Eintraege + Kunden-Postings (geplant/online) + Drehtermine + Feiertage/Anlaesse in Monat, Woche oder Liste.
RENDER.contentplan = renderContentplan;
let CP = { ansicht: "", tag: "", d: null, filter: "", kanal: "", status: "" };
let CP_KANAL = {}, CP_FORMAT = {}, CP_STATUS = {};
const CP_KUERZEL = { instagram: "IG", tiktok: "TT", youtube: "YT", facebook: "FB", threads: "TH", twitch: "TW", x: "X" };                       // Beschriftungen kommen vom Server (contentplan.py)
const CP_TAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
const cpIso = (d) => d.toLocaleDateString("sv-SE");
const cpDatum = (iso) => new Date(iso + "T12:00:00");
const cpPlus = (iso, n) => { const d = cpDatum(iso); d.setDate(d.getDate() + n); return cpIso(d); };
const cpMontag = (iso) => { const d = cpDatum(iso); return cpPlus(iso, -((d.getDay() + 6) % 7)); };
function cpBereich() {
  const t = CP.tag || heuteIso();
  if (CP.ansicht === "woche") { const v = cpMontag(t); return [v, cpPlus(v, 6)]; }
  const erster = t.slice(0, 8) + "01", d = cpDatum(erster); d.setMonth(d.getMonth() + 1); d.setDate(0);
  return CP.ansicht === "monat" ? [cpMontag(erster), cpPlus(cpMontag(cpIso(d)), 6)] : [erster, cpIso(d)];
}
function cpTitel() {
  const t = cpDatum(CP.tag || heuteIso());
  if (CP.ansicht !== "woche") return t.toLocaleDateString("de-DE", { month: "long", year: "numeric" });
  const [v, b] = cpBereich(), kw = (() => { const d = cpDatum(v); d.setDate(d.getDate() + 3); const j = new Date(d.getFullYear(), 0, 4); return 1 + Math.round(((d - j) / 864e5 - 3 + (j.getDay() + 6) % 7) / 7); })();
  const kurz = (iso) => cpDatum(iso).toLocaleDateString("de-DE", { day: "numeric", month: "numeric" });
  return `KW ${kw} · ${kurz(v)} – ${datumDe(b)}`;
}
async function renderContentplan(meldung) {
  if (!CP.ansicht) { let a = ""; try { a = localStorage.getItem("luna-cp-ansicht") || ""; } catch { } CP.ansicht = a || (innerWidth < 700 ? "liste" : "monat"); }
  const [von, bis] = cpBereich();
  const d = await jget(`/api/contentplan?von=${von}&bis=${bis}`);
  if (AKTIV !== "contentplan") return;
  if (!d || !d.eintraege) { $("#v2-app").innerHTML = secHead("🗓 Content-Plan") + emptyRow("Content-Plan nicht erreichbar."); return; }
  CP.d = d; CP_KANAL = d.kanaele || {}; CP_FORMAT = d.formate || {}; CP_STATUS = d.status || {};
  const sicht = (id, l) => `<button class="${CP.ansicht === id ? "active" : ""}" data-act="cp-ansicht" data-val="${id}">${l}</button>`;
  const kopf = `<div class="v2-cp-leiste"><div class="v2-cp-nav"><button class="v2-btn sm" data-act="cp-blaettern" data-val="-1" aria-label="zurück">‹</button><button class="v2-btn sm" data-act="cp-blaettern" data-val="0">Heute</button><button class="v2-btn sm" data-act="cp-blaettern" data-val="1" aria-label="weiter">›</button><b>${esc(cpTitel())}</b></div>
    <div class="v2-tabs v2-cp-sicht">${sicht("monat", "Monat")}${sicht("woche", "Woche")}${sicht("liste", "Liste")}</div>
    <div class="v2-cp-filter"><select class="v2-inp" data-act-change="cp-filter"><option value="">Alles</option>${[["plan", "Eigene"], ["posting", "Kunden-Postings"], ["dreh", "Drehtermine"]].map(([k, l]) => `<option value="${k}"${CP.filter === k ? " selected" : ""}>${l}</option>`).join("")}</select>
    <select class="v2-inp" data-act-change="cp-kanal"><option value="">Alle Kanäle</option>${Object.keys(CP_KANAL).map(k => `<option value="${k}"${CP.kanal === k ? " selected" : ""}>${esc(CP_KANAL[k] || k)}</option>`).join("")}</select>
    <select class="v2-inp" data-act-change="cp-status"><option value="">Jeder Status</option>${Object.keys(CP_STATUS).map(k => `<option value="${k}"${CP.status === k ? " selected" : ""}>${esc(CP_STATUS[k])}</option>`).join("")}</select></div></div>`;
  const aktionen = `<button class="v2-btn pri" data-act="cp-neu">＋ Eintrag</button><button class="v2-btn" data-act="cp-anlaesse">📌 Anlässe</button><button class="v2-btn" data-act="cp-vorschlag" title="Der Content-Agent (CCO) schlägt eigene Inhalte für die angezeigte Woche vor – nur Entwurf">🪄 Wochenplan vorschlagen</button>`;
  const es = d.eintraege.filter(e => (!CP.filter || e.quelle === CP.filter || (CP.filter === "plan" && e.quelle === "serie")) && (!CP.kanal || e.kanal === CP.kanal) && (!CP.status || e.status === CP.status));
  const proTag = {}; es.forEach(e => (proTag[e.datum] = proTag[e.datum] || []).push(e));
  const body = CP.ansicht === "liste" ? cpListe(proTag, von, bis) : cpRaster(proTag, von, bis);
  const legende = `<div class="v2-cp-legende"><span class="q-plan">Eigene</span><span class="q-posting">Kunden-Posting</span><span class="q-dreh">Dreh</span><span class="ueber">überfällig</span><span class="fei">Feiertag/Anlass</span></div>`;
  $("#v2-app").innerHTML = secHead("🗓 Content-Plan", aktionen) + (meldung ? `<div class="v2-msg ok">${esc(meldung)}</div>` : "") + kopf + body + legende + `<div id="cp-vorschlag-box"></div>`;
  document.querySelectorAll("#v2-app [data-act-change^=cp-]").forEach(sel => sel.addEventListener("change", () => { CP[{ "cp-filter": "filter", "cp-kanal": "kanal", "cp-status": "status" }[sel.dataset.actChange]] = sel.value; renderContentplan(); }));
}
function cpChip(e) {
  const zeit = e.zeit ? `<small>${esc(e.zeit)}</small>` : "";
  const was = e.quelle === "dreh" ? "🎬" : e.quelle === "posting" ? (e.status === "online" ? "✅" : "📣") : e.quelle === "serie" ? "🔁" : "";
  return `<button class="v2-cp-e q-${esc(e.quelle)} s-${esc(e.status || "")}${e.ueberfaellig ? " ueber" : ""}" data-act="cp-eintrag" data-id="${esc(e.id)}" title="${esc(e.titel)}${e.kunde_name ? " · " + esc(e.kunde_name) : ""}${e.status ? " · " + esc(CP_STATUS[e.status] || e.status) : ""}${e.ueberfaellig ? " · überfällig" : ""}">${zeit}<span>${was}${e.kanal && e.quelle !== "dreh" ? `<i title="${esc(CP_KANAL[e.kanal] || e.kanal)}">${esc(CP_KUERZEL[e.kanal] || "")}</i>` : ""} ${esc(e.titel)}</span></button>`;
}
function cpMarken(tag) {
  const f = CP.d.feiertage[tag], a = CP.d.anlaesse.filter(x => x.von <= tag && tag <= x.bis);
  return (f ? `<span class="v2-cp-fei">🎌 ${esc(f)}</span>` : "") + a.map(x => `<span class="v2-cp-anl" title="${esc(x.notiz || "")}">📌 ${esc(x.titel)}</span>`).join("");
}
function cpRaster(proTag, von, bis) {
  const heute = heuteIso(), monat = (CP.tag || heute).slice(0, 7), tage = [];
  for (let t = von; t <= bis; t = cpPlus(t, 1)) tage.push(t);
  const zellen = tage.map(t => `<div class="v2-cp-tag${t === heute ? " heute" : ""}${CP.ansicht === "monat" && t.slice(0, 7) !== monat ? " fremd" : ""}${CP.d.feiertage[t] ? " feiertag" : ""}">
    <button class="v2-cp-tagkopf" data-act="cp-neu" data-val="${t}" title="Eintrag am ${esc(datumDe(t))} anlegen"><b>${cpDatum(t).getDate()}</b>${CP.ansicht === "woche" ? `<small>${CP_TAGE[(cpDatum(t).getDay() + 6) % 7]}</small>` : ""}<span class="plus">＋</span></button>
    ${cpMarken(t)}${(proTag[t] || []).map(cpChip).join("")}</div>`).join("");
  return `<div class="v2-cp-raster ${CP.ansicht}">${CP.ansicht === "monat" ? CP_TAGE.map(x => `<div class="v2-cp-wt">${x}</div>`).join("") : ""}${zellen}</div>`;
}
function cpListe(proTag, von, bis) {
  const heute = heuteIso(), zeilen = [];
  for (let t = von; t <= bis; t = cpPlus(t, 1)) {
    const marken = cpMarken(t);
    if (!(proTag[t] || []).length && !marken) continue;
    zeilen.push(`<div class="v2-cp-ltag${t === heute ? " heute" : ""}"><div class="v2-cp-ldatum"><b>${CP_TAGE[(cpDatum(t).getDay() + 6) % 7]}, ${esc(datumDe(t))}</b><button class="v2-btn sm" data-act="cp-neu" data-val="${t}" aria-label="Eintrag anlegen">＋</button></div>${marken}${(proTag[t] || []).map(cpChip).join("")}</div>`);
  }
  return `<div class="v2-cp-liste">${zeilen.join("") || emptyRow("In diesem Monat ist noch nichts geplant.")}</div>`;
}
async function cpForm(id, datum, vorlage) {
  const e = id ? (CP.d.eintraege.find(x => x.id === id) || {}) : (vorlage || { datum: datum || CP.tag || heuteIso(), kanal: "instagram", format: "reel", status: "idee" });
  const serie = e.quelle === "serie", rh = CP.d.rhythmen || {};
  if (!CP.firmen) CP.firmen = ((await jget("/api/crm/kunden")) || {}).firmen?.filter(f => f.aktiv !== false && f.typ !== "lieferant").map(f => ({ nummer: f.nummer, name: f.name })) || [];
  const opt = (liste, namen, wert) => liste.map(k => `<option value="${k}"${k === wert ? " selected" : ""}>${esc(namen[k] || k)}</option>`).join("");
  const wiederholung = id && !serie ? "" : `<div class="v2-an-zeile"><label class="v2-feld"><small>Wiederholung${serie ? " (gilt für „Diesen und folgende“)" : ""}</small><select class="v2-inp" name="rhythmus" data-cp-rh>${serie ? "" : `<option value="">Keine</option>`}${opt(Object.keys(rh), rh, e.rhythmus || "")}</select></label>
    <label class="v2-feld" data-cp-ende ${serie || e.rhythmus ? "" : "hidden"}><small>Endet am (optional)</small><input class="v2-inp" type="date" name="ende" value="${esc(e.ende || "")}"></label></div>`;
  const aktionen = serie
    ? `<button class="v2-btn pri" data-act="cp-speichern" data-id="${esc(id)}" data-val="termin">Nur diesen Termin speichern</button><button class="v2-btn" data-act="cp-speichern" data-id="${esc(id)}" data-val="ab">Diesen und folgende ändern</button>
       <button class="v2-btn" data-act="cp-serie-auslassen" data-id="${esc(id)}">Termin auslassen</button><button class="v2-btn" data-act="cp-serie-ende" data-id="${esc(id)}">Serie ab hier beenden</button>`
    : `<button class="v2-btn pri" data-act="cp-speichern" data-id="${esc(id || "")}">Speichern</button>${id ? `<button class="v2-btn" data-act="cp-entfernen" data-id="${esc(id)}">🗑 Entfernen</button>` : ""}`;
  openModal(serie ? "Termin einer Serie" : id ? "Eintrag bearbeiten" : "Neuer Eintrag", `<div class="v2-form" id="cp-form">
    ${serie ? `<div class="v2-msg v2-cp-serie-hinweis">🔁 Teil einer Serie (${esc(rh[e.rhythmus] || e.rhythmus)}, seit ${esc(datumDe(e.start))}${e.ende ? ", bis " + esc(datumDe(e.ende)) : ""})${e.geaendert_einzeln ? " · dieser Termin ist einzeln angepasst" : ""}</div>` : ""}
    <label class="v2-feld"><small>Titel *</small><input class="v2-inp" name="titel" maxlength="160" value="${esc(e.titel || "")}" placeholder="z. B. Derby-Reel: Fanmarsch"></label>
    <div class="v2-an-zeile"><label class="v2-feld"><small>${serie ? "Termin" : "Datum *"}</small><input class="v2-inp" type="date" name="datum" value="${esc(e.datum || "")}" ${serie ? "disabled" : ""}></label><label class="v2-feld"><small>Uhrzeit</small><input class="v2-inp" type="time" name="zeit" value="${esc(e.zeit || "")}"></label></div>
    ${wiederholung}
    <div class="v2-an-zeile"><label class="v2-feld"><small>Kanal</small><select class="v2-inp" name="kanal">${opt(Object.keys(CP_KANAL), CP_KANAL, e.kanal)}</select></label><label class="v2-feld"><small>Format</small><select class="v2-inp" name="format">${opt(Object.keys(CP_FORMAT), CP_FORMAT, e.format)}</select></label><label class="v2-feld"><small>Status</small><select class="v2-inp" name="status">${opt(Object.keys(CP_STATUS), CP_STATUS, e.status)}</select></label></div>
    <label class="v2-feld"><small>Für Kunde (optional)</small><select class="v2-inp" name="kunde"><option value="">— eigener Inhalt —</option>${(CP.firmen || []).map(f => `<option value="${esc(f.nummer)}"${f.nummer === e.kunde ? " selected" : ""}>${esc(f.name)}</option>`).join("")}</select></label>
    <label class="v2-feld"><small>Notiz</small><textarea class="v2-inp" name="notiz" rows="3" maxlength="2000">${esc(e.notiz || "")}</textarea></label>
    <div class="v2-card-actions">${aktionen}</div><div class="v2-msg" id="cp-msg"></div></div>`);
  $("#cp-form [name=titel]").focus();
}
document.addEventListener("change", (e) => {                     // S1: „Endet am“ nur mit Wiederholung
  if (!e.target.matches || !e.target.matches("[data-cp-rh]")) return;
  const l = document.querySelector("[data-cp-ende]"); if (l) l.hidden = !e.target.value;
});
async function cpSpeichern(id, modus) {
  const f = $("#cp-form"), daten = Object.fromEntries([...f.querySelectorAll("[name]")].map(i => [i.name, i.value.trim()]));
  const nurPlan = (d) => { const x = { ...d }; delete x.rhythmus; delete x.ende; return x; };
  let pfad, body, text;
  if (id && id.includes("@")) {                                   // Termin einer Serie
    const [sid, tag] = id.split("@");
    if (modus === "ab") { pfad = `/api/contentplan/serie/${encodeURIComponent(sid)}/ab/${tag}`; body = { ...daten, datum: tag }; text = "Serie ab diesem Termin geändert."; }
    else { pfad = `/api/contentplan/serie/${encodeURIComponent(sid)}/termin/${tag}`; body = nurPlan(daten); delete body.datum; text = "Termin gespeichert."; }
  } else if (!id && daten.rhythmus) { pfad = "/api/contentplan/serie"; body = daten; text = "Serie angelegt."; }
  else { pfad = id ? `/api/contentplan/${encodeURIComponent(id)}` : "/api/contentplan"; body = nurPlan(daten); text = id ? "Eintrag gespeichert." : "Eintrag angelegt."; }
  if (!body.ende) delete body.ende;
  const r = await jpost(pfad, body);
  if (!r || r.ok === false) { const m = $("#cp-msg"); m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Keine Verbindung."; return false; }
  CP.tag = daten.datum || CP.tag; closeModal(); renderContentplan(text); return true;
}
function cpAnlaesse() {
  const [von] = cpBereich(), liste = (CP.d.anlaesse || []).map(a => `<div class="v2-list-row"><span>📌</span><div class="grow"><b>${esc(a.titel)}</b><small>${esc(datumDe(a.von))}${a.bis !== a.von ? " – " + esc(datumDe(a.bis)) : ""}${a.notiz ? " · " + esc(a.notiz) : ""}</small></div><button class="v2-btn sm" data-act="cp-anlass-weg" data-id="${esc(a.id)}">Entfernen</button></div>`).join("");
  openModal("📌 Anlässe & Kampagnen", `<div class="v2-sub">Feiertage in Hamburg stehen automatisch im Kalender. Hier trägst du eigene Anlässe ein – z. B. Derby-Woche, Kampagne, Kiez-Event.</div>
    ${liste ? `<h3 class="v2-h3">Im angezeigten Zeitraum</h3>${liste}` : ""}
    <div class="v2-form" id="cp-anl"><h3 class="v2-h3">Neuer Anlass</h3><label class="v2-feld"><small>Titel *</small><input class="v2-inp" name="titel" maxlength="120" placeholder="z. B. Derby-Woche"></label>
    <div class="v2-an-zeile"><label class="v2-feld"><small>Von *</small><input class="v2-inp" type="date" name="von" value="${esc(CP.tag || von)}"></label><label class="v2-feld"><small>Bis</small><input class="v2-inp" type="date" name="bis"></label></div>
    <label class="v2-feld"><small>Notiz</small><input class="v2-inp" name="notiz" maxlength="500"></label>
    <button class="v2-btn pri" data-act="cp-anlass-neu">Anlass anlegen</button><div class="v2-msg" id="cp-anl-msg"></div></div>`);
}
async function cpVorschlag(el) {
  const box = $("#cp-vorschlag-box"); if (!box) return;
  const v = cpMontag(CP.ansicht === "woche" ? cpBereich()[0] : (CP.tag || heuteIso())), b = cpPlus(v, 6);
  box.innerHTML = `<div class="v2-tile w12 v2-cp-vor"><div class="v2-empty">🪄 Der Content-Agent plant die Woche ${esc(datumDe(v))} – ${esc(datumDe(b))} … (bis zu 30 Sekunden)</div></div>`;
  box.scrollIntoView({ behavior: "smooth", block: "nearest" });
  el.disabled = true; const r = await jpost("/api/contentplan/vorschlag", { von: v, bis: b }); el.disabled = false;
  if (!r || r.ok === false) { box.innerHTML = `<div class="v2-msg err">${esc((r && r.hinweis) || "Keine Verbindung.")}</div>`; return; }
  CP.vorschlaege = r.vorschlaege || [];
  box.innerHTML = `<div class="v2-tile w12 v2-cp-vor"><div class="v2-tile-h"><span class="t">🪄 Vorschlag des Content-Agenten (CCO) · ${esc(datumDe(v))} – ${esc(datumDe(b))}</span><span class="v2-tile-tools"><button class="v2-icon" data-act="cp-vorschlag-zu" aria-label="schließen">✕</button></span></div>
    <div class="v2-sub">Nur ein Entwurf – nichts ist gespeichert. Übernimm einzelne Ideen per Klick (als Status „Idee“).</div>
    ${CP.vorschlaege.map((x, i) => `<div class="v2-list-row" id="cp-v-${i}"><span>💡</span><div class="grow"><b>${esc(x.titel)}</b><small>${CP_TAGE[(cpDatum(x.datum).getDay() + 6) % 7]}, ${esc(datumDe(x.datum))} · ${esc(CP_KANAL[x.kanal] || x.kanal)} · ${esc(CP_FORMAT[x.format] || x.format)}${x.notiz ? " · " + esc(x.notiz) : ""}</small></div><button class="v2-btn sm" data-act="cp-v-uebernehmen" data-val="${i}">Übernehmen</button></div>`).join("") || emptyRow("Kein Vorschlag erhalten.")}</div>`;
}
async function cpEintragOeffnen(id) {
  const e = (CP.d.eintraege || []).find(x => x.id === id); if (!e) return;
  if (e.quelle === "plan" || e.quelle === "serie") return cpForm(id);
  if (e.quelle === "posting") return abDetail(e.auftrag);
  if (e.quelle === "dreh") return konzeptFenster(e.vorgang, "dreh");
}
// MAILVERSAND_ALLINKL M1: „Jetzt senden" gesperrt, wenn der gewaehlte Versandweg nicht bereit ist (Mail-Programm geht immer)
const sendSperre = (v) => v.google ? "" : `disabled title="${v.versand_kanal === "allinkl" ? "All-Inkl-Postfach nicht eingerichtet" : "Google nicht verbunden"} – nutze dein Mail-Programm"`;
function card(badge, titel, body, actions, good) {
  return `<div class="v2-card"><div class="v2-card-h"><span class="v2-badge ${good ? "ok" : "neutral"}">${esc(badge || "")}</span><b>${esc(titel)}</b></div><div class="v2-desc">${body}</div>${actions ? `<div class="v2-card-actions">${actions}</div>` : ""}</div>`;
}
const btn = (typ, id, val, lbl) => `<button class="v2-btn" data-act="status" data-typ="${typ}" data-id="${esc(id)}" data-val="${esc(val)}">${esc(lbl)}</button>`;

/* =========================== Cutter =========================== */
RENDER.cutter = renderCutter;
async function renderCutter() {
  const c = await jget("/api/cutter") || {};
  if (!c.verfuegbar) { $("#v2-app").innerHTML = secHead("Cutter") + `<div class="v2-tile w12">${emptyRow("Cutter-Jobs nicht verfügbar — SQL-Migration cutter_jobs in Supabase ausführen.")}</div>`; return; }
  const jobs = (c.jobs || []).map(j => { const st = j.status || "queued";
    const det = [j.clips_verwendet != null ? `${j.clips_verwendet} Clips` : "", j.dauer_sek != null ? `${j.dauer_sek}s` : "", j.groesse_mb != null ? `${j.groesse_mb} MB` : ""].filter(Boolean).join(" · ");
    return `<div class="v2-card"><div class="v2-card-h"><span class="v2-badge ${cutBadge[st] || "neutral"}">${cutLbl[st] || esc(st)}</span><b>${esc(j.projekt || "—")}</b></div>
      <div class="v2-sub">${esc(j.quelle || "")}${j.created_at ? " · " + zeit(j.created_at) : ""}${det ? " · " + esc(det) : ""}</div>
      ${j.reel_datei ? `<div class="v2-sub">🎬 ${esc(j.reel_datei)}</div>` : ""}${j.fehler ? `<div class="v2-desc" style="color:var(--v2-red)">${esc(j.fehler)}</div>` : ""}${j.note ? `<div class="v2-desc">${esc(j.note)}</div>` : ""}</div>`; }).join("") || emptyRow("Noch keine Reel-Jobs.");
  const themaOpts = ["Torjubel", "Tore & Highlights", "Beste Momente", "Fan-Stimmung", "Emotionen pur"]
    .map(t => `<option value="${esc(t)}">${esc(t)}</option>`).join("");
  const reelForm = `<div class="v2-form">
      <select id="rl-thema">${themaOpts}</select>
      <select id="rl-modus"><option value="einzel">Einzelnes Spiel</option><option value="alle">Über alle Spiele</option></select>
      <input id="rl-spiel" placeholder="Spielordner-Name (bei Einzelspiel)">
      <div class="v2-form-row"><input id="rl-min" type="number" step="1" placeholder="Min-Länge (s)" value="15"><input id="rl-max" type="number" step="1" placeholder="Max-Länge (s)" value="45"></div>
      <button class="v2-btn pri" data-act="reel-auftrag">🎬 Reel bauen lassen</button><div id="rl-msg" class="v2-msg"></div>
      <div class="v2-sub">Der Auftrag geht in die Warteschlange; der Cutter-Rechner sucht passende Clips (nur ausreichende Qualität), schneidet ein Reel (mind. 15 s) und legt es dir unter Reels zur Freigabe vor. Pyro &amp; Fangesang folgen später.</div></div>`;
  const form = `<div class="v2-form"><input id="cut-projekt" placeholder="Ordnername in der Cutter-Inbox (z. B. hsv_stadion)"><input id="cut-note" placeholder="Notiz (optional)"><button class="v2-btn pri" data-act="cutter-job">Job anstoßen</button><div id="cut-msg" class="v2-msg"></div><div class="v2-sub">Der Cutter-Rechner holt den Job ab, schneidet den Ordner und meldet den Status zurück. Posten bleibt CEO-Tor.</div></div>`;
  $("#v2-app").innerHTML = secHead("Cutter") + `<div class="v2-grid">${tile("🎬 Manueller Reel-Auftrag", reelForm, "w6")}${tile("Reel-Job aus Ordner", form, "w6")}${tile(`Jobs & Historie (${(c.jobs || []).length})`, jobs, "w12")}</div>`;
}

/* =========================== Entwicklungs-Roadmap (freigegebene Antraege) =========================== */
RENDER.devroadmap = renderDevRoadmap;
let ROADMAP_ITEMS = [];
const RM_BADGE = { offen: "wartet", in_arbeit: "neutral", umgesetzt: "ok", verworfen: "danger" };
const RM_LBL = { offen: "🔲 offen", in_arbeit: "🟡 in Arbeit", umgesetzt: "✅ umgesetzt", verworfen: "✖ verworfen" };
async function renderDevRoadmap() {
  const d = await jget("/api/entwicklungs-roadmap") || {};
  ROADMAP_ITEMS = d.items || [];
  const cards = ROADMAP_ITEMS.map(it => {
    const st = it.status || "offen";
    return `<div class="v2-card klick" data-act="roadmap-detail" data-id="${esc(it.roadmap_id)}" style="cursor:pointer"><div class="v2-card-h"><span class="v2-badge ${RM_BADGE[st] || "neutral"}">${RM_LBL[st] || esc(st)}</span><b>${esc(it.titel || "(ohne Titel)")}</b></div>
      <div class="v2-sub">von ${esc(it.von || "-")} · ${esc(it.quelle || "-")} · freigegeben ${esc((it.freigegeben_ts || "").slice(0, 10))}${it.notiz ? " · Notiz: " + esc(it.notiz) : ""}</div>
      <div class="v2-desc clamp">${antragPreview(it.beschreibung)}</div></div>`;
  }).join("") || emptyRow("Noch keine freigegebenen Anträge auf der Roadmap. Sobald du einen Vorschlag freigibst, erscheint er hier — Claude Code arbeitet die Punkte ab.");
  const offen = ROADMAP_ITEMS.filter(i => (i.status || "offen") === "offen").length;
  $("#v2-app").innerHTML = secHead("Entwicklungs-Roadmap", `<span class="v2-sub">${offen} offen · ${ROADMAP_ITEMS.length} gesamt</span>`) + `<div class="v2-cards">${cards}</div>`;
}
function roadmapDetail(rid) {
  const it = ROADMAP_ITEMS.find(x => x.roadmap_id === rid);
  if (!it) return;
  const st = it.status || "offen";
  openModal(it.titel || "Roadmap-Punkt", `<div class="v2-card-h"><span class="v2-badge ${RM_BADGE[st] || "neutral"}">${RM_LBL[st] || esc(st)}</span></div>
    <div class="v2-sub">von ${esc(it.von || "-")} · Quelle ${esc(it.quelle || "-")} · Antrag ${esc(it.antrag_id || "-")} · freigegeben ${esc((it.freigegeben_ts || "").slice(0, 10))}${it.notiz ? " · Notiz: " + esc(it.notiz) : ""}</div>
    <div class="v2-desc">${fmtBeschreibung(it.beschreibung)}</div>`);
}

/* =========================== Reels (Stufe C: 1-Tap-Freigabe) =========================== */
RENDER.reel = renderReels;
async function renderReels() {
  const d = await jget("/api/reel") || {};
  const badge = { wartet: "wartet", freigegeben: "ok", abgelehnt: "danger", gepostet: "ok", fehler: "danger", verfallen: "neutral" };
  const lbl = { wartet: "Wartet auf Freigabe", freigegeben: "Freigegeben – wird gepostet…", abgelehnt: "Abgelehnt", gepostet: "Gepostet", fehler: "Fehler", verfallen: "Verfallen – 30 Tage ohne Freigabe" };
  // REELS_ROADMAP: wartende zuerst (die bald verfallenden oben), danach der Rest neueste zuerst
  const verfaelltAm = (r) => { const t = new Date((r.eingereicht || r.ts || "").slice(0, 10)); if (isNaN(t)) return ""; t.setDate(t.getDate() + 31); return t.toISOString().slice(0, 10); };
  const reels = (d.reels || []).slice().sort((a, b) => (a.status === "wartet") !== (b.status === "wartet") ? (a.status === "wartet" ? -1 : 1)
    : a.status === "wartet" ? String(a.eingereicht || "").localeCompare(String(b.eingereicht || "")) : String(b.ts || "").localeCompare(String(a.ts || "")));
  const cards = reels.map(r => {
    const wartet = r.status === "wartet", postbar = r.status === "freigegeben" || r.status === "fehler";
    return `<div class="v2-card"><div class="v2-card-h"><span class="v2-badge ${badge[r.status] || "neutral"}">${lbl[r.status] || esc(r.status)}</span><b>${esc(r.thema || "Reel")}</b> <small>${esc(r.datum || "")}${r.dauer_sek ? " · " + r.dauer_sek + "s" : ""}</small></div>
    ${r.video_geloescht ? `<div class="v2-sub" style="margin:8px 0">🗑 Video gelöscht (${r.status === "verfallen" ? "verfallen" : "abgelehnt"}, nach 14 Tagen) – Text und Daten bleiben erhalten.</div>`
      : `<video src="/api/reel/${esc(r.id)}/video" controls playsinline preload="metadata" style="width:100%;max-height:60vh;border-radius:12px;background:#000;margin:8px 0"></video>`}
    ${wartet && verfaelltAm(r) ? `<div class="v2-sub">⏳ verfällt am ${esc(datumDe(verfaelltAm(r)))}, wenn du nicht entscheidest</div>` : ""}
    <div class="v2-sub">Text fürs Video (wird so gepostet – kurz halten):</div>
    <textarea id="cap-${esc(r.id)}" rows="2" maxlength="180" ${wartet ? "" : "readonly"} style="width:100%;resize:vertical;font:inherit">${esc(r.caption || "")}</textarea>
    ${(r.spiele && r.spiele.length) ? `<div class="v2-sub">${r.spiele.map(esc).join(" · ")}</div>` : ""}
    ${r.status === "gepostet" && r.fb_video_id ? `<div class="v2-sub">✅ Facebook · video_id ${esc(r.fb_video_id)}</div>` : ""}
    ${r.status === "fehler" && r.fehler ? `<div class="v2-desc" style="color:var(--v2-red)">${esc(r.fehler)}</div>` : ""}
    ${wartet ? `<div style="display:flex;gap:8px;margin-top:8px"><button class="v2-btn ok" data-act="reel-freigeben" data-id="${esc(r.id)}">✅ Freigeben & posten</button><button class="v2-btn danger" data-act="reel-ablehnen" data-id="${esc(r.id)}">❌ Ablehnen</button></div>` : ""}
    ${postbar ? `<div style="display:flex;gap:8px;margin-top:8px"><button class="v2-btn" data-act="reel-posten" data-id="${esc(r.id)}">🔁 Erneut posten</button></div>` : ""}</div>`;
  }).join("") || emptyRow("Noch keine Reels — der Mac-Cutter reicht sie nach dem Schnitt hier ein (Auto-Posten bleibt CEO-Tor).");
  $("#v2-app").innerHTML = secHead("Reels") + `<div class="v2-cards">${cards}</div>`;
}

/* =========================== Wissen + Lagebild =========================== */
RENDER.wissen = renderWissen;
async function renderWissen() {
  const sub = SUBTAB.wissen || "brain";
  if (sub === "lagebild") {
    const l = await jget("/api/lagebild") || {}; const d = l.daten || {};
    const sek = (t, arr) => arr && arr.length ? tile(t, arr.map(z => `<div class="v2-list-row"><div class="grow">${z}</div></div>`).join(""), "w6") : "";
    const ent = (d.entscheidungen || []).map(x => `<b>${esc(x.titel)}</b> <small>[${esc(x.id)}] ${esc(x.status)}</small>`);
    const term = (d.termine_heute || []).map(x => `<b>${esc(x.zeit)}</b> ${esc(x.titel)}`);
    const mails = d.mails && d.mails.verfuegbar ? (d.mails.liste || []).map(x => `<b>${esc(x.von)}</b>: ${esc(x.betreff)}`) : [];
    const tick = (d.tickets || []).map(x => `${esc(x.frage)} <small>[${esc(x.id)}]</small>`);
    const ag = (d.agenda || []).map(esc);
    const body = [sek("Auf dich warten", ent), sek("Heute im Kalender", term), d.mails && d.mails.verfuegbar ? sek(`Ungelesene Mails (${d.mails.anzahl})`, mails) : "", sek("Offene Research-Tickets", tick), sek("Agenda", ag)].join("") || `<div class="v2-tile w12">${emptyRow("Alles ruhig. Nichts Dringendes. 👍")}</div>`;
    $("#v2-app").innerHTML = secHead("Wissen & Lagebild") + tabs("wissen", [["brain", "Second Brain"], ["lagebild", "Lagebild"]]) + `<div class="v2-grid">${body}</div>`;
    return;
  }
  const b = await jget("/api/brain") || {};
  const liste = (b.items || []).map(e => `<div class="v2-card"><div class="v2-card-h"><b>${esc(e.titel || (e.text || "").slice(0, 50))}</b></div>${e.tags && e.tags.length ? `<div class="v2-sub">${e.tags.map(esc).join(" · ")}</div>` : ""}<div class="v2-desc">${esc(e.text)}</div></div>`).join("") || emptyRow("Noch kein Wissen gespeichert. Merk dir was. 🧠");
  const search = `<div class="v2-form-row"><input id="brain-q" placeholder="Wissen durchsuchen (intern + Gmail + Drive)…"><button class="v2-btn" data-act="brain-suchen">🔍 Suchen</button></div>`;
  const add = `<div class="v2-form-row"><input id="brain-note" placeholder="Neues Wissen merken…"><button class="v2-btn ok" data-act="brain-merken">＋ Merken</button></div>`;
  $("#v2-app").innerHTML = secHead("Wissen & Lagebild") + tabs("wissen", [["brain", "Second Brain"], ["lagebild", "Lagebild"]]) + `<div class="v2-tile w12">${search}<div id="brain-results" class="v2-cards">${liste}</div>${add}</div>`;
}

/* =========================== Agenten (Organigramm-Mindmap, aus V1 portiert) =========================== */
RENDER.agenten = renderAgents;
async function renderAgents() {
  const a = await jget("/api/agenten") || {};
  const deps = a.departments || [], ceo = a.ceo || {}, luna = a.luna || {};
  const stL = (st) => st === "active" ? "Aktiv" : st === "offline" ? "Geplant" : "Standby";
  const legend = `<div class="v2-mm-legend"><span class="lg active"><i></i>Aktiv</span><span class="lg standby"><i></i>Standby</span><span class="lg offline"><i></i>Geplant</span><span class="lg human"><i></i>CEO</span></div>`;
  let svg = emptyRow("Keine Agenten geladen.");
  if (deps.length) {
    // Top-down-Baum: CEO -> LUNA -> Abteilungen auf ZWEI Reihen (A/B) -> Unter-Agenten (identische Geometrie wie V1).
    const bw = 96, bh = 34, colStep = 106, padX = 18, padTop = 20, vGap = 66, subStep = 40, rowGap = 34;
    const half = Math.ceil((deps.length || 1) / 2), rowA = deps.slice(0, half), rowB = deps.slice(half);
    const cols = Math.max(rowA.length, rowB.length, 1);
    const W = padX * 2 + (cols - 1) * colStep + bw, centerX = W / 2;
    const rowX = (row, j) => centerX - ((row.length - 1) * colStep) / 2 + j * colStep;
    const rowMaxSub = row => Math.max(0, ...row.map(d => (d.subs || []).length));
    const maxSubA = rowMaxSub(rowA), maxSubB = rowMaxSub(rowB);
    const yCEO = padTop + bh / 2, yLUNA = yCEO + vGap, yDEPA = yLUNA + vGap, ySUBA = yDEPA + vGap;
    const subABottom = maxSubA > 0 ? ySUBA + (maxSubA - 1) * subStep : yDEPA;
    const yDEPB = subABottom + rowGap + vGap, ySUBB = yDEPB + vGap;
    const subBBottom = maxSubB > 0 ? ySUBB + (maxSubB - 1) * subStep : yDEPB;
    const H = subBBottom + bh / 2 + 12;
    const box = (cxp, y, w, titel, cls, sub, tip) => {
      const t = sub ? `<text x="${cxp}" y="${y - 3}" text-anchor="middle" class="v2-mm-bt">${esc(titel)}</text><text x="${cxp}" y="${y + 10}" text-anchor="middle" class="v2-mm-bs">${esc(sub)}</text>`
        : `<text x="${cxp}" y="${y + 4}" text-anchor="middle" class="v2-mm-bt">${esc(titel)}</text>`;
      const pk = cls === "luna" ? "hoa" : cls === "human" ? "" : (box.key || "");   // A1: Klick -> Agenten-Profil
      return `<g class="v2-mm-b ${cls}${pk ? " klick" : ""}"${pk ? ` data-act="ag-profil" data-id="${esc(pk)}"` : ""}>${tip ? `<title>${esc(tip)}</title>` : ""}<rect x="${cxp - w / 2}" y="${y - bh / 2}" width="${w}" height="${bh}" rx="9"/>${t}</g>`;
    };
    const vlink = (x1, y1, x2, y2, cls) => { const my = (y1 + y2) / 2; return `<path d="M ${x1} ${y1} C ${x1} ${my}, ${x2} ${my}, ${x2} ${y2}" class="v2-mm-link ${cls}"/>`; };
    let links = vlink(centerX, yCEO + bh / 2, centerX, yLUNA - bh / 2, "human"), nodes = "";
    const drawRow = (row, yDEP, ySUB) => row.forEach((d, i) => {
      const cx = rowX(row, i);
      links += vlink(centerX, yLUNA + bh / 2, cx, yDEP - bh / 2, d.status);
      const num = (d.name.split("·")[0] || "").trim(), kuerzel = (d.name.split("·")[1] || d.name).trim();
      box.key = d.key; nodes += box(cx, yDEP, bw, kuerzel, "dep " + d.status, num, d.rolle);
      (d.subs || []).forEach((s, j) => {
        const sy = ySUB + j * subStep, py = j === 0 ? yDEP + bh / 2 : sy - subStep + bh / 2;
        links += vlink(cx, py, cx, sy - bh / 2, s.status);
        box.key = s.key === "risk" ? "risk" : ""; nodes += box(cx, sy, bw, s.name, "sub " + s.status, "", s.name + " · " + stL(s.status));
      });
    });
    drawRow(rowA, yDEPA, ySUBA); drawRow(rowB, yDEPB, ySUBB);
    box.key = ""; nodes += box(centerX, yCEO, 126, ceo.name || "CEO", "human", ceo.rolle);
    nodes += box(centerX, yLUNA, 142, luna.name || "LUNA", "luna", luna.rolle || "Head of Agents");
    svg = `<div class="v2-mm-scroll"><svg viewBox="0 0 ${W} ${H}" class="v2-mm-svg" preserveAspectRatio="xMidYMid meet" style="min-width:${Math.min(W, 900)}px">${links}${nodes}</svg></div>`;
  }
  const u = (await jget("/api/agenten-uebersicht") || {}).agenten || [];
  const liste = u.map(x => `<div class="v2-list-row v2-ag-zeile" data-act="ag-profil" data-id="${esc(x.key)}"><span class="v2-badge ${x.status === "aktiv" ? "aktiv" : "neutral"}">${esc(x.status)}</span><div class="grow"><b>${esc(agTitel(x.titel))}</b><small>${x.skills} Skills · ${x.quellen} Quellen · ${x.watcher} Themen · ${x.funde} Funde · ${x.nutzung30} ${x.nutzung30 === 1 ? "Anfrage" : "Anfragen"}/30 T.</small></div><span class="v2-ag-pfeil">›</span></div>`).join("") || emptyRow("Keine Agenten-Daten.");
  $("#v2-app").innerHTML = secHead("Agenten-Organisation") + tile("Organigramm — Live-Status", legend + svg + `<div class="v2-sub" style="margin-top:6px">Tippe auf einen Agenten für sein Profil.</div>`, "w12")
    + tile("Agenten im Überblick — Skills, Quellen, Watcher-Themen, Nutzung", liste, "w12");
}
const agTitel = (t) => { const p = String(t || "").split(" — "); return p[p.length - 1]; };
async function agentProfil(key) {
  openModal("Agent", `<div class="v2-empty">Lade…</div>`);
  const p = await jget(`/api/agenten/${encodeURIComponent(key)}/profil`);
  if (!p || !p.charta) return openModal("Agent", emptyRow("Profil nicht gefunden."));
  const c = p.charta, n30 = p.nutzung.tage30, n90 = p.nutzung.tage90;
  const kopf = `<div class="v2-kv"><span>Status (Charta)</span><b><span class="v2-badge ${c.status === "aktiv" ? "aktiv" : "neutral"}">${esc(c.status)}</span></b></div>
    <div class="v2-ag-block"><span>Modell (Richtwert laut Charta)</span><b>${esc(c.modell || "—")}</b></div>
    ${c.rolle ? `<div class="v2-ag-rolle">${esc(c.rolle.replace(/\*\*/g, ""))}</div>` : ""}`;
  const nz = `<div class="v2-ag-zahlen"><div><b>${n30.anzahl}</b><small>Anfragen 30 Tage</small></div><div><b>${n90.anzahl}</b><small>Anfragen 90 Tage</small></div><div><b>${n30.median_s == null ? "–" : n30.median_s + " s"}</b><small>Antwortzeit (Median)</small></div><div><b>${n90.fehler}</b><small>Fehler 90 Tage</small></div></div>
    <div class="v2-sub">${n90.zuletzt ? `Zuletzt gefragt: ${esc(zeitKurz(n90.zuletzt))} · 90 Tage: ${n90.direkt || 0} direkt, ${n90.werkzeug || 0} über Werkzeuge` : "Noch nicht gefragt (gemessen wird seit dem 05.10.2026, nur Zeit/Dauer – keine Inhalte)."}</div>`;
  const sk = p.skills.map(x => `<div class="v2-list-row"><span class="v2-badge ${x.geladen ? "aktiv" : "neutral"}">${x.geladen ? "geladen" : esc(x.verdikt)}</span><div class="grow"><b>${esc(x.name)}${x.quellen ? " 📚" : ""}</b><small>${esc(x.beschreibung)}</small></div></div>`).join("") || emptyRow("Noch keine Skills.");
  const qs = p.quellen.map(q => `<div class="v2-list-row"><span>⚖️</span><div class="grow"><b><a href="${esc(q.url)}" target="_blank" rel="noopener">${esc(q.norm)}</a></b><small>${esc(q.skill)} · Stand ${esc(datumDe(q.stand))}${q.pruefen_bis ? " · nächste Prüfung " + esc(datumDe(q.pruefen_bis)) : ""}</small></div></div>`).join("");
  const wt = p.watcher.length ? `<div class="v2-chips">${p.watcher.map(t => `<span class="v2-chip">${esc(t)}</span>`).join("")}</div>` : emptyRow("Keine Watcher-Themen.");
  const fu = p.funde.map(f => `<div class="v2-list-row"><span>🛰</span><div class="grow"><b><a href="${esc(f.url || "#")}" target="_blank" rel="noopener">${esc(f.titel || "")}</a></b><small>${esc(zeitKurz(f.ts))}</small></div></div>`).join("");
  const h = (t) => `<div class="v2-sub" style="margin:16px 0 4px"><b>${t}</b></div>`;
  openModal(agTitel(c.titel), kopf + h("Nutzung") + nz + h(`Skills (${p.skills.length})`) + sk
    + (qs ? h(`Quellen (${p.quellen.length}) – nachts auf Änderungen geprüft`) + qs : "")
    + h("Watcher-Themen") + wt + (fu ? h(`Letzte Funde (${p.funde_gesamt} gesamt)`) + fu : "")
    + `<div class="v2-sub" style="margin-top:14px">Charta: <code>${esc(c.datei)}</code> – ändert nur der Head of Agents auf deine Anweisung.</div>`);
}

/* =========================== System (Sub-Tabs) =========================== */
RENDER.system = renderSystem;
const AMPEL_FARBE = { gruen: "var(--v2-green)", gelb: "var(--v2-amber)", rot: "var(--v2-red)" };
const ampelDot = (a) => `<span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${AMPEL_FARBE[a] || "var(--v2-line)"};margin-right:8px"></span>`;
function leistungHtml(p) {
  if (!p) return emptyRow("Leistungsbericht nicht verfügbar.");
  const w = p.woche || {}, v = p.vorwoche || {};
  const pct = (q) => q == null ? "keine Entscheidungen" : Math.round(q * 100) + " %";
  const delta = (a, b, einheit = "") => (a == null || b == null) ? "" : ` · Vorwoche ${b}${einheit} ${a > b ? "↗" : a < b ? "↘" : "→"}`;
  const zeile = (ampel, titel, text) => `<div class="v2-list-row">${ampelDot(ampel)}<div class="grow"><b>${esc(titel)}</b><small>${text}</small></div></div>`;
  const ampelLbl = { gruen: "Grün", gelb: "Gelb", rot: "Rot" };
  let h = `<div class="v2-kpi" style="margin-bottom:6px">${ampelDot(p.gesamt)} Gesamt: ${esc(ampelLbl[p.gesamt] || "keine Daten")} <span class="v2-sub" style="font-size:13px">(letzte ${p.fenster_tage} Tage vs. Vorwoche)</span></div>`;
  if (w.reels) h += zeile(p.ampeln.reel_qualitaet, "Reels — Qualität (deine Freigaben)",
    `${w.reels.erstellt} erstellt${delta(w.reels.erstellt, (v.reels || {}).erstellt)} · Freigabequote ${pct(w.reels.freigabequote)} (${w.reels.freigegeben} frei / ${w.reels.abgelehnt} abgelehnt) · ${w.reels.gepostet} gepostet · ${w.reels.fehler} Fehler`);
  if (w.antraege) h += zeile(p.ampeln.antrag_qualitaet, "Anträge — Qualität",
    `${w.antraege.eingereicht} neu${delta(w.antraege.eingereicht, (v.antraege || {}).eingereicht)} · Freigabequote ${pct(w.antraege.freigabequote)} · ${w.antraege.erledigt} erledigt`);
  if (w.cutter) h += zeile(p.ampeln.pipeline, "Cutter-Pipeline — Zuverlässigkeit",
    `${w.cutter.jobs} Jobs · Erfolg ${w.cutter.erfolgsquote == null ? "keine Jobs" : Math.round(w.cutter.erfolgsquote * 100) + " %"} (${w.cutter.done} ok / ${w.cutter.failed} Fehler)`);
  if (w.aktivitaet) h += zeile(null, "Durchsatz",
    `${w.aktivitaet.aktionen} Aktionen${delta(w.aktivitaet.aktionen, (v.aktivitaet || {}).aktionen)} · aktiv: ${Object.entries(w.aktivitaet.top_akteure || {}).slice(0, 3).map(([k, n]) => `${esc(k)} (${n})`).join(", ") || "—"}`);
  if (w.kosten) {
    const treiber = Object.entries(w.kosten.top_quellen || {}).map(([q, e2]) => `${esc(q)} ${e2.toFixed(2)} €`).join(", ");
    h += zeile(null, "Kosten (Token/API)",
      `${(w.kosten.eur).toFixed(2)} € · ${w.kosten.aufrufe} Aufrufe${delta(w.kosten.eur, (v.kosten || {}).eur, " €")}${treiber ? " · Treiber: " + treiber : ""}`);
  }
  const rz = w.reaktionszeiten || {};
  const rzTeile = [rz.cutter_h != null ? `Cutter ${rz.cutter_h.toFixed(1)} h` : null,
    rz.antrag_h != null ? `Anträge ${rz.antrag_h.toFixed(1)} h` : null,
    rz.reel_entscheidung_h != null ? `Reel-Entscheidung ${rz.reel_entscheidung_h.toFixed(1)} h` : null].filter(Boolean);
  if (rzTeile.length) h += zeile(null, "Reaktionszeiten (Median, abgeschlossene Vorgänge)", rzTeile.join(" · "));
  if (w.nutzung) {
    const topApps = Object.entries(w.nutzung.je_app || {}).slice(0, 4).map(([a, n]) => `${esc(a)} (${n})`).join(", ");
    h += zeile(null, "Nutzung (App-Öffnungen)", `${w.nutzung.oeffnungen} diese Woche${topApps ? " · meist: " + topApps : ""}`);
  }
  if (w.fachagenten) {
    const top = Object.entries(w.fachagenten.je_agent || {}).slice(0, 5).map(([a, n]) => `${esc(a.toUpperCase())} (${n})`).join(", ");
    h += zeile(null, "Fachagenten — wer wird gefragt", `${w.fachagenten.anfragen} Anfragen (${w.fachagenten.direkt || 0} direkt, ${w.fachagenten.werkzeug || 0} über Werkzeuge)${delta(w.fachagenten.anfragen, (v.fachagenten || {}).anfragen)}${top ? " · " + top : " · niemand gefragt"}${w.fachagenten.fehler ? ` · ${w.fachagenten.fehler} Fehler` : ""}`);
  }
  if (w.injection) {   // PROMPT_INJECTION_SCHUTZ I4: abgewehrte Versuche (ohne Inhalte)
    const ij = w.injection, q = Object.entries(ij.je_quelle || {}).slice(0, 3).map(([k, n]) => `${esc(k)} (${n})`).join(", ");
    const mu = Object.keys(ij.je_muster || {}).slice(0, 3).map(esc).join(", ");
    h += zeile(ij.gesperrt || ij.links_entfernt ? "gelb" : ij.verdacht ? null : "gruen", "🛡️ Injection-Schutz — abgewehrte Versuche",
      `${ij.verdacht} Verdacht${delta(ij.verdacht, (v.injection || {}).verdacht)} · ${ij.gesperrt} Aktion(en) gesperrt · ${ij.links_entfernt} Link(s) entfernt${q ? " · Quellen: " + q : ""}${mu ? " · Muster: " + mu : ""}`);
  }
  if (p.friedhof && p.friedhof.length) h += zeile("gelb", `Feature-Friedhof (> ${p.friedhof_tage} Tage nicht geöffnet)`, p.friedhof.map(esc).join(", "));
  h += zeile(p.ampeln.fehler, "Fehler gesamt", String(p.fehler_gesamt));
  if (p.historie && p.historie.length) {
    const rows = p.historie.map(hh => `<tr><td><b>${esc(hh.label)}</b></td><td>${hh.reels_erstellt}</td><td>${hh.freigabequote == null ? "–" : Math.round(hh.freigabequote * 100) + " %"}</td><td style="color:${hh.fehler ? "var(--v2-red)" : "var(--v2-muted)"}">${hh.fehler}</td><td>${hh.aktionen}</td><td>${(hh.kosten_eur || 0).toFixed(2)} €</td></tr>`).join("");
    h += `<div class="v2-sub" style="margin:14px 0 4px"><b>Verlauf (${p.historie.length} Wochen)</b></div><table class="v2-table"><thead><tr><th>Woche</th><th>Reels</th><th>Freigabequote</th><th>Fehler</th><th>Aktionen</th><th>Kosten</th></tr></thead><tbody>${rows}</tbody></table>`;
  }
  h += `<div class="v2-sub" style="margin-top:10px">Ampeln: Freigabequote ≥70 % grün / ≥40 % gelb · Pipeline-Erfolg ≥90 % grün / ≥70 % gelb · Fehler 0 grün / ≤2 gelb. Regelbasiert aus den Ereignis-Protokollen — kein LLM, keine Kosten. Wochenbericht kommt montags 9:00 per Telegram. Nutzung zählt nur App-Öffnungen (ts + App).</div>`;
  return h;
}
// VORSCHLAGSPAUSE_ANBIETER P2: alle externen Anbieter mit Zweck, Stand (nur Schluesselnamen) und Kostenhinweis
const ANB_STAND = { "eingerichtet": ["eingerichtet", "ok"], "teilweise": ["teilweise", "wartet"], "nicht eingerichtet": ["nicht eingerichtet", "neutral"], "ohne Zugang": ["ohne Zugang", "neutral"] };
const TURNUS_KURZ = { woechentlich: "Woche", monatlich: "Monat", zweimonatlich: "2 Monate", vierteljaehrlich: "Quartal", halbjaehrlich: "Halbjahr", jaehrlich: "Jahr" };
function anbieterKosten(k) {      // P3: Abo und Einzelkosten getrennt -- nie eine gemeinsame Summe
  if (!k) return "";
  const abos = k.abos.map(a => `${esc(a.bezeichnung)} ${cent2eur(a.betrag_cent)}/${esc(TURNUS_KURZ[a.turnus] || a.turnus)}${a.laeuft ? "" : " (beendet)"}`).join(", ");
  return `<div class="v2-anb-kosten"><span><b>🔁 Abo</b> ${k.abo_monat_cent ? cent2eur(k.abo_monat_cent) + "/Monat" : "läuft nicht"}${k.abo_jahr_cent ? " · " + KOSTEN_JAHR + " bezahlt " + cent2eur(k.abo_jahr_cent) : ""}${abos ? `<small>${abos}</small>` : ""}</span>
    <span><b>➕ Einzelkosten ${KOSTEN_JAHR}</b> ${k.einzel_anzahl ? cent2eur(k.einzel_jahr_cent) + ` <small>${k.einzel_anzahl} Beleg(e) – Credits, Aufladungen, Nutzung</small>` : "keine"}</span></div>`;
}
let KOSTEN_JAHR = "";
function anbieterZeile(a, k) {
  const [st, cl] = ANB_STAND[a.stand] || [a.stand, "neutral"];
  return `<div class="v2-anb">
    <div class="v2-anb-kopf"><b>${esc(a.name)}</b><span class="v2-badge ${cl}">${esc(st)}</span><span class="v2-badge ${a.kann_kosten ? "wartet" : "ok"}">${a.kann_kosten ? "💶 " : ""}${esc(a.tarif_text)}</span></div>
    <small>${esc(a.zweck)} · Daten: ${esc(a.daten)}</small>
    ${anbieterKosten(k)}
    <small>${a.schluessel.length ? "Zugang: " + a.schluessel.map(k => `<code>${esc(k)}</code>`).join(" ") : "kein Zugang nötig"}${a.kosten_erfasst || k ? " · Kosten werden erfasst" : a.kann_kosten ? " · Kosten werden <b>nicht</b> erfasst" : ""}${a.konto ? ` · <a href="${esc(a.konto)}" target="_blank" rel="noopener">Konto / Abrechnung ↗</a>` : ""}</small></div>`;
}
let ANB_FILTER = "alle";
RENDER.anbieter = renderAnbieter;
async function renderAnbieter() {
  const d = await jget("/api/anbieter");
  if (!d) { $("#v2-app").innerHTML = secHead("Anbieter & Datenquellen", "") + emptyRow("Nur für den CEO sichtbar."); return; }
  const K = d.kosten || null; KOSTEN_JAHR = K ? String(K.jahr) : "";
  const liste = d.anbieter.filter(a => ANB_FILTER === "alle" || (ANB_FILTER === "eingerichtet" ? a.stand === "eingerichtet" : a.kann_kosten && a.stand === "eingerichtet"));
  const bereiche = [...new Set(d.anbieter.map(a => a.bereich))];
  const chips = [["alle", "Alle"], ["eingerichtet", "Eingerichtet"], ["kosten", "💶 Eingerichtet & kann kosten"]].map(([k, l]) => `<button class="v2-chip ${ANB_FILTER === k ? "on" : ""}" data-act="anb-filter" data-val="${k}">${l}</button>`).join("");
  $("#v2-app").innerHTML = secHead("Anbieter & Datenquellen", "") + `<div class="v2-grid">
    ${kpiTile("Eingerichtet", String(d.eingerichtet), null, `von ${d.anbieter.length} Anbietern`)}
    ${kpiTile("Können Kosten verursachen", String(d.kann_kosten), null, "eingerichtet, nicht gratis")}
    ${K ? kpiTile("Abos (laufend)", cent2eur(K.abos_monat_cent), null, "je Monat – nur Abos") + kpiTile(`Einzelkosten ${K.jahr}`, cent2eur(K.einzel_jahr_cent), null, "Credits, Aufladungen, Nutzung – getrennt von den Abos") : ""}
    ${tile("Hinweis", `<small class="v2-sub">„Eingerichtet“ heißt: der Zugang ist hinterlegt (nur der Name des Schlüssels wird gezeigt, nie der Wert). Die Kosten stammen aus deinen gebuchten Belegen und Abos: <b>Abo</b> und <b>Einzelkosten</b> (Credits, Aufladungen) stehen immer getrennt. Fehlt ein Beleg, fehlt er auch hier – im Zweifel über „Konto / Abrechnung“ prüfen.</small>`, "w6")}
    ${tile("Filter", `<div class="v2-chips">${chips}</div>`, "w12")}
    ${bereiche.map(b => { const z = liste.filter(a => a.bereich === b); return z.length ? tile(b, z.map(a => anbieterZeile(a, K && K.anbieter[a.id])).join(""), "w6") : ""; }).join("")}
  </div>`;
}
/* SKILL_WERKSTATT S1-S4: eigene Skills -- Werkstatt (Entwurf -> Probelauf mit/ohne -> Freigabe), Rueckmeldungen, Skill-Radar */
RENDER.skillwerkstatt = renderSkills;
let SK = { tab: "werkstatt", d: null, ab: "" };
const SK_STATUS = { idee: ["neutral", "💡 Idee"], entwurf_angefragt: ["wartet", "✍️ Entwurf läuft"], probelauf: ["wartet", "🧪 Probelauf"], urteil: ["wartet", "⚖️ Bewertung"],
  zur_freigabe: ["ok", "✅ besser – Freigabe"], nicht_besser: ["neutral", "➖ nicht besser"], aktiv: ["ok", "aktiv"], verworfen: ["neutral", "verworfen"], fehler: ["err", "⚠️ Fehler"] };
async function renderSkills() {
  const d = SK.d = await jget("/api/skills");
  if (!d) { $("#v2-app").innerHTML = secHead("🛠 Skill-Werkstatt", "") + emptyRow("Nur für Administratoren sichtbar."); return; }
  const A = d.abteilungen || {}, w = d.werkstatt || [];
  const offen = w.filter(e => !["aktiv", "verworfen"].includes(e.status));
  const tabsHtml = [["werkstatt", `Werkstatt (${offen.length})`], ["skills", `Unsere Skills (${(d.skills || []).length})`], ["radar", `Skill-Radar (${(d.radar || []).filter(x => x.status === "luecke").length} Lücken)`]]
    .map(([k, l]) => `<button class="v2-chip ${SK.tab === k ? "on" : ""}" data-act="sk-tab" data-val="${k}">${l}</button>`).join("");
  let body = "";
  if (SK.tab === "werkstatt") {
    const zeile = (e) => { const s = SK_STATUS[e.status] || ["neutral", e.status]; const r = e.ergebnis;
      return `<div class="v2-list-row v2-sk-zeile"><span class="v2-badge ${s[0]}">${s[1]}</span><div class="grow"><b>${esc(e.titel)}</b>
        <small>${esc(A[e.abteilung] || e.abteilung)} · ${esc(e.quelle)}${e.art === "verbesserung" ? " · Verbesserung" : ""} · ${esc(e.warum || "")}</small>
        ${r ? `<small class="v2-sk-ergebnis">${e.art === "verbesserung" ? "neu" : "mit Skill"} ${r.kandidat}/${r.max} · ${e.art === "verbesserung" ? "alt" : "ohne"} ${r.vergleich}/${r.max} Kriterien</small>` : ""}
        <small class="v2-sub">${esc((e.verlauf || []).slice(-1)[0]?.text || "")}</small></div>
        <div class="v2-sk-akt">${["idee", "nicht_besser", "fehler"].includes(e.status) ? `<button class="v2-btn sm pri" data-act="sk-aktion" data-id="${esc(e.id)}" data-val="bauen">🛠 Entwurf bauen</button>` : ""}
          ${e.skill_md ? `<button class="v2-btn sm" data-act="sk-ansehen" data-id="${esc(e.id)}">Ansehen</button>` : ""}
          ${e.status === "zur_freigabe" ? `<button class="v2-btn sm ok" data-act="sk-aktion" data-id="${esc(e.id)}" data-val="aktivieren">✅ Aktivieren</button>` : ""}
          ${!["aktiv", "verworfen"].includes(e.status) ? `<button class="v2-btn sm" data-act="sk-aktion" data-id="${esc(e.id)}" data-val="verwerfen">Verwerfen</button>` : ""}</div></div>`; };
    body = tile("Neuen Skill wünschen", `<div class="v2-an-zeile"><label class="v2-feld"><small>Abteilung</small><select class="v2-inp" id="sk-ab">${Object.entries(A).map(([k, l]) => `<option value="${k}">${esc(l)}</option>`).join("")}</select></label>
        <label class="v2-feld"><small>Was soll der Skill können?</small><input class="v2-inp" id="sk-titel" maxlength="120" placeholder="z. B. Angebotstext für Gastronomie"></label></div>
      <label class="v2-feld"><small>Warum / Beispiel (optional)</small><input class="v2-inp" id="sk-warum" maxlength="600"></label>
      <div class="v2-card-actions"><button class="v2-btn pri" data-act="sk-neu">🛠 Entwurf bauen lassen</button></div><div class="v2-msg" id="sk-msg"></div>
      <small class="v2-sub">LUNA schreibt den Skill selbst (lokales Modell, kostenlos), legt Prüffälle an und testet mit und ohne Skill. Aktiv wird er erst nach deiner Freigabe.</small>`, "w12")
      + tile(`In Arbeit und Ideen (${offen.length})`, offen.map(zeile).join("") || emptyRow("Keine offenen Einträge."), "w12")
      + (w.length > offen.length ? tile("Erledigt", w.filter(e => !offen.includes(e)).slice(0, 20).map(zeile).join(""), "w12") : "");
  } else if (SK.tab === "skills") {
    const liste = (d.skills || []).filter(s => !SK.ab || s.abteilung === SK.ab);
    body = tile("Unsere Skills", `<select class="v2-inp v2-sk-ab" style="max-width:280px;margin-bottom:8px"><option value="">Alle Abteilungen</option>${Object.entries(A).map(([k, l]) => `<option value="${k}" ${k === SK.ab ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`
      + liste.map(s => `<div class="v2-list-row v2-sk-zeile"><span class="v2-badge ${s.quelle === "werkstatt" ? "ok" : "neutral"}">${s.quelle === "werkstatt" ? "Werkstatt" : "Repo"}</span>
        <div class="grow"><b>${esc(s.name)}</b> <small class="v2-sub">v${esc(s.version || "–")}</small><small>${esc(A[s.abteilung] || s.abteilung)} · ${esc(s.beschreibung)}</small>
        ${s.rueckmeldungen ? `<small class="v2-sub">${s.rueckmeldungen} Rückmeldung(en), ${s.offen} neu – ab 3 baut die Werkstatt eine neue Fassung</small>` : ""}</div>
        <div class="v2-sk-akt"><button class="v2-btn sm" data-act="sk-rm" data-id="${esc(s.abteilung + "/" + s.name)}" data-val="1" title="Gut">👍</button><button class="v2-btn sm" data-act="sk-rm" data-id="${esc(s.abteilung + "/" + s.name)}" data-val="0" title="Verbessern">👎 …</button>
          ${s.zurueck_moeglich ? `<button class="v2-btn sm" data-act="sk-zurueck" data-id="${esc(s.abteilung)}" data-val="${esc(s.ordner)}" title="Vorige Fassung">↩️</button>` : ""}</div></div>`).join("") || emptyRow("Keine Skills."), "w12");
  } else {
    body = tile("Skill-Radar – was andere bauen (nur Ideen)", (d.radar || []).map(x => `<div class="v2-list-row v2-sk-zeile"><span class="v2-badge ${x.status === "luecke" ? "warn" : x.status === "vorhanden" ? "ok" : "neutral"}">${x.status === "luecke" ? "Lücke" : x.status === "vorhanden" ? "haben wir" : "ohne Bezug"}</span>
        <div class="grow"><a href="${esc(x.url)}" target="_blank" rel="noopener"><b>${esc(x.name)}</b></a> <small class="v2-sub">${x.sterne}★</small><small>${esc(x.kurz)}</small>
        <small class="v2-sub">${(x.abteilungen || []).map(a => `${esc(A[a] || a)}${x.eigener[a] ? " (eigener: " + esc(x.eigener[a]) + ")" : ""}`).join(" · ") || "keiner Abteilung zugeordnet"}</small></div></div>`).join("")
      || emptyRow("Noch kein Lauf – einmal im Monat ab 08:00."), "w12", `<span class="v2-sk-kopf"><small class="v2-sub">Übernommen wird nichts – eigene Skills baut die Werkstatt.${d.radar_stand ? " Stand " + esc(zeitKurz(d.radar_stand)) : ""}</small><button class="v2-btn sm" data-act="sk-radar-jetzt">Jetzt prüfen</button></span>`);
  }
  $("#v2-app").innerHTML = secHead("🛠 Skill-Werkstatt", "") + `<div class="v2-chips" style="margin:0 0 12px">${tabsHtml}</div><div class="v2-grid">${body}</div>`;
  const s = $(".v2-sk-ab"); if (s) s.addEventListener("change", () => { SK.ab = s.value; renderSkills(); });
}
async function skAnsehen(wid) {
  const e = await jget(`/api/skills/werkstatt/${encodeURIComponent(wid)}`); if (!e) return;
  openModal(`🛠 ${e.titel}`, `<div class="v2-form"><small class="v2-sub">${esc((e.verlauf || []).map(v => v.text).join(" → "))}</small>
    <h3>Skill</h3><pre class="v2-sk-md">${esc(e.skill_md || "")}</pre>
    <h3>Prüffälle</h3>${(e.pruffaelle || []).map((f, i) => `<div class="v2-kv"><span>${i + 1}. ${esc(f.eingabe)}</span></div><small class="v2-sub">${f.kriterien.map(esc).join(" · ")}</small>`).join("") || emptyRow("–")}
    ${e.status === "zur_freigabe" ? `<div class="v2-card-actions"><button class="v2-btn ok" data-act="sk-aktion" data-id="${esc(e.id)}" data-val="aktivieren">✅ Aktivieren</button></div>` : ""}</div>`, true);
}
/* MODELL_RADAR R3: Hersteller-News, unsere Modelle vs. Artificial Analysis, Vorschlaege (Antraege) -- nur Anzeige */
RENDER.modellradar = renderRadar;
let RADAR_FILTER = "wichtig", RADAR_HERST = "";
const RADAR_STUFE = { rot: ["err", "🔴 betrifft uns"], gelb: ["warn", "🟡 neu"], grau: ["neutral", "⚪ Archiv"] };
function radarLokal(L, zahl) {                              // MODELL_RADAR R4: bessere lokale Modelle
  const u = L.unser || {}, vor = new Set((L.vorschlaege || []).map(v => v.modell)), laeuft = new Set((L.tests || []).filter(t => ["laeuft", "urteil"].includes(t.status)).map(t => t.neu));
  const zeilen = [...(L.kandidaten || [])].sort((a, b) => (vor.has(b.modell) - vor.has(a.modell)) || ((b.iq ?? -1) - (a.iq ?? -1))).slice(0, 15).map(k => `<tr${vor.has(k.modell) ? ' class="v2-radar-vor"' : ""}>
    <td><b>${esc(k.modell)}</b>${vor.has(k.modell) ? ' <span class="v2-badge ok">Vorschlag</span>' : ""}<br><small class="v2-sub">${esc(k.kurz)}</small></td>
    <td class="num">${zahl(k.groesse_b, " Mrd.")}</td><td class="num">${zahl(k.iq)}</td><td><small>${esc(k.aktualisiert)}</small></td>
    <td>${laeuft.has(k.modell) ? '<span class="v2-badge wartet">🧪 läuft</span>' : `<button class="v2-btn sm" data-act="radar-lokaltest" data-id="${esc(k.modell)}">🧪 Probelauf</button>`}</td></tr>`).join("");
  const tests = (L.tests || []).map(t => `<div class="v2-kv"><span>${esc(t.neu)} gegen ${esc(t.alt)} <small class="v2-sub">${esc(zeitKurz(t.start))}</small></span><b>${t.status === "fertig" ? `${t.punkte_neu}/${t.max} gegen ${t.punkte_alt}/${t.max}${t.besser ? " ✅ besser" : ""} · ${t.dauer_neu} s / ${t.dauer_alt} s` : t.status === "fehler" ? `⚠️ ${esc(t.grund || "Fehler")}` : t.status === "urteil" ? "⚖️ wird bewertet" : "🧪 läuft (meist nachts)"}</b></div>`).join("");
  return tile("Lokale Modelle (MACO470)", `<div class="v2-kv"><span>Heute</span><b>${esc(u.modell || "–")} · ${zahl(u.groesse_b, " Mrd.")}${u.iq != null ? " · Qualität " + zahl(u.iq) : ""}</b></div>
    <small class="v2-sub">Kandidaten: offene Modelle mit Werkzeug-Fähigkeit bis ${zahl(u.grenze_b, " Mrd.")} Parameter (Ollama-Bibliothek${L.stand ? ", Stand " + esc(zeitKurz(L.stand)) : ""}). Qualität nur mit Artificial-Analysis-Schlüssel. Ein Probelauf lädt das Modell auf den MACO470 und vergleicht es nachts an festen Prüffällen – umgestellt wird nur auf deine Entscheidung.</small>
    ${zeilen ? `<div class="v2-tab-scroll"><table class="v2-table"><thead><tr><th>Modell</th><th class="num">Größe</th><th class="num">Qualität</th><th>Aktualisiert</th><th></th></tr></thead><tbody>${zeilen}</tbody></table></div>` : emptyRow("Noch keine Liste – der Researcher prüft täglich ab 07:00.")}
    ${tests ? `<h3>Probeläufe</h3>${tests}` : ""}`, "w12");
}
async function renderRadar() {
  const d = await jget("/api/modell-radar");
  if (!d) { $("#v2-app").innerHTML = secHead("🧭 Modell-Radar", "") + emptyRow("Nur für Administratoren sichtbar."); return; }
  const n = d.news || [], woche = new Date(Date.now() - 7 * 864e5).toISOString().slice(0, 19);
  const neu7 = n.filter(x => !x.bestand && x.gesehen >= woche);
  const fehler = (d.quellen || []).filter(q => q.fehler), ok = (d.quellen || []).filter(q => q.ts && !q.fehler);
  const zahl = (x, s = "") => x == null ? "–" : (Math.round(x * 10) / 10).toLocaleString("de-DE") + s;
  const modelle = (d.modelle || []).map(m => `<tr><td>${esc(m.einsatz)}</td><td><b>${esc(m.modell)}</b>${m.aa ? `<br><small class="v2-sub">${esc(m.aa.name)}</small>` : ""}</td>
    <td class="num">${m.aa ? zahl(m.aa.iq) : "–"}</td><td class="num">${m.aa ? zahl(m.aa.preis, " $") : "–"}</td><td class="num">${m.aa ? zahl(m.aa.tempo, " t/s") : "–"}</td>
    <td>${(m.alternativen || []).map(a => { const [r, name] = a.split(":"); return `<span class="v2-badge ${r === "besser" ? "ok" : "warn"}">${r === "besser" ? "besser" : "günstiger"}: ${esc(name)}</span>`; }).join(" ") || `<small class="v2-sub">${d.aa_aktiv ? "keine bessere Alternative" : "–"}</small>`}</td></tr>`).join("");
  const sicht = n.filter(x => (RADAR_FILTER === "alle" || (RADAR_FILTER === "wichtig" ? x.stufe !== "grau" && !x.bestand : x.stufe === "rot")) && (!RADAR_HERST || x.hersteller === RADAR_HERST));
  const chips = [["wichtig", `Neu & wichtig (${n.filter(x => x.stufe !== "grau" && !x.bestand).length})`], ["rot", `Betrifft uns (${n.filter(x => x.stufe === "rot").length})`], ["alle", `Alle (${n.length})`]]
    .map(([k, l]) => `<button class="v2-chip ${RADAR_FILTER === k ? "on" : ""}" data-act="radar-filter" data-val="${k}">${l}</button>`).join("");
  const herst = `<select class="v2-inp v2-radar-herst" data-act-change="radar-herst"><option value="">Alle Hersteller</option>${(d.hersteller || []).map(h => `<option ${h === RADAR_HERST ? "selected" : ""}>${esc(h)}</option>`).join("")}</select>`;
  const zeile = (x) => `<div class="v2-list-row v2-radar-zeile"><span class="v2-badge ${RADAR_STUFE[x.stufe][0]}">${RADAR_STUFE[x.stufe][1]}</span>
    <div class="grow"><a href="${esc(x.link)}" target="_blank" rel="noopener"><b>${esc(x.titel)}</b></a>
      <small>${esc(x.hersteller)}${x.datum && !x.titel.startsWith(x.datum) ? " · " + esc(x.datum.slice(0, 16)) : ""} · gefunden ${esc(zeitKurz(x.gesehen))}${(x.betroffen || []).length ? " · betrifft " + esc(x.betroffen.join(", ")) : ""}${x.bestand ? " · Bestand" : ""}</small>
      ${x.anriss && !x.titel.includes(x.anriss.slice(0, 40)) ? `<small class="v2-radar-anriss">${esc(x.anriss.slice(0, 220))}</small>` : ""}</div></div>`;
  $("#v2-app").innerHTML = secHead("🧭 Modell-Radar", "") + `<div class="v2-grid">
    ${kpiTile("Neu in 7 Tagen", String(neu7.length), null, `${neu7.filter(x => x.stufe === "rot").length} betreffen uns`)}
    ${kpiTile("Quellen", `${ok.length}/${(d.quellen || []).length}`, null, fehler.length ? `${fehler.length} mit Fehler` : "alle erreichbar")}
    ${kpiTile("Vorschläge", String((d.vorschlaege || []).length), null, d.aa_aktiv ? "als Antrag unter Freigaben" : "Artificial Analysis noch ohne Schlüssel")}
    ${tile("Unsere Modelle", `<div class="v2-tab-scroll"><table class="v2-table"><thead><tr><th>Einsatz</th><th>Modell</th><th class="num">Qualität</th><th class="num">Preis/1 Mio.</th><th class="num">Tempo</th><th>Vorschlag</th></tr></thead><tbody>${modelle}</tbody></table></div>
      <small class="v2-sub">${d.aa_aktiv ? `${esc(d.quelle_aa)}${d.aa_stand ? " · Stand " + esc(zeitKurz(d.aa_stand)) : ""} · Qualität = Intelligenz-Index, Preis gemischt (3:1). Gewechselt wird nie automatisch.` : "Für Qualität, Preise und Vorschläge fehlt noch der Gratis-Schlüssel von Artificial Analysis (ARTIFICIALANALYSIS_API_KEY in der NAS-.env)."}</small>`, "w12")}
    ${d.lokal ? radarLokal(d.lokal, zahl) : ""}
    ${tile("Neuigkeiten der Hersteller", `<div class="v2-chips" style="margin-bottom:8px">${chips}${herst}</div>` + (sicht.slice(0, 80).map(zeile).join("") || emptyRow(n.length ? "Nichts in dieser Auswahl." : "Noch kein Lauf – der Researcher prüft täglich ab 07:00.")), "w12")}
    ${tile("Quellen", (d.quellen || []).map(q => `<div class="v2-kv"><span>${esc(q.hersteller)} <small class="v2-sub">${esc(q.id)} · ${esc(q.art)}</small></span><b>${q.fehler ? `<span style="color:var(--v2-red)">⚠️ ${esc(q.fehler)}</span>` : q.ts ? "✅ " + esc(zeitKurz(q.ts)) : "–"}</b></div>`).join(""), "w12")}
  </div>`;
  const s = $(".v2-radar-herst"); if (s) s.addEventListener("change", () => { RADAR_HERST = s.value; renderRadar(); });
}
/* TODOS_ROADMAP T1/T2: eigene To-dos -- Schnell-Eingabe, Gruppen nach Faelligkeit, abhaken, bearbeiten; Erinnerung
   = Kalendertermin in LUNAs Kalender (CEO als Gast) + Telegram. Per Telegram: einfach „To-do: … Freitag 10 Uhr“ schreiben. */
RENDER.aufgaben = renderAufgaben;
const AUF_GRUPPEN = [["ueberfaellig", "⚠️ Überfällig"], ["heute", "📌 Heute"], ["demnaechst", "🗓 Demnächst"], ["ohne_datum", "📝 Ohne Datum"], ["erledigt", "✓ Erledigt (30 Tage)"]];
const AUF_WDH = [["", "nicht wiederholen"], ["woechentlich", "wöchentlich"], ["monatlich", "monatlich"], ["quartalsweise", "quartalsweise"], ["jaehrlich", "jährlich"]];
const aufWdhSelect = (id, wert) => `<label class="v2-feld"><small>Wiederholen</small><select id="${id}" class="v2-inp">${AUF_WDH.map(([k, l]) => `<option value="${k}" ${k === (wert || "") ? "selected" : ""}>${l}</option>`).join("")}</select></label>`;
/* ---- Reichweiten je Plattform (MONETARISIERUNG M3) ---- */
/* OFC_ROADMAP O1: Fanclub HSVInside -- Spiele, Tickets, Hinweise (nur CEO; getrennt von der Buchhaltung; keine Telegram-Nachrichten) */
/* =========================== App-Kennzahlen (APP_KENNZAHLEN AK2, nur CEO) ===========================
   Tagessummen der Hanserautisch-App aus dem NAS-Archiv. Nur Anzeige im Browser -- die Zahlen gehen an kein KI-Modell. */
RENDER.appkennzahlen = renderAppKennzahlen;
const AK = { zeitraum: "30", d: null, ch: {} };
const AK_ZEITRAUM = [["7", "7 Tage"], ["30", "30 Tage"], ["saison", "Saison"], ["alles", "Alles"]];
const AK_DIM = { ergebnis: "Ergebnis", startelf: "Startelf", wechsel: "Wechsel", spielernote: "Spielernote", player_of_the_match: "Player of the Match",
  standort: "Standort", manuell: "Manuell", nachtrag: "Nachtrag", legacy: "Alt (legacy)", community: "Community", freunde: "Freunde",
  eingereicht: "Eingereicht", freigegeben: "Freigegeben", abgelehnt: "Abgelehnt", suche: "Suche", biete: "Biete",
  app_store: "App Store", google_play: "Google Play", geschenk: "Geschenk", monatlich: "monatlich", jaehrlich: "jährlich", gesamt: "Gesamt",
  ios: "iOS", android: "Android", unbekannt: "unbekannt", sent: "zugestellt", failed: "fehlgeschlagen", no_tokens: "kein Gerät",
  preference_skipped: "abbestellt", dedup_skipped: "doppelt", blocked_skipped: "blockiert",
  neu: "Neu", verlaengert: "Verlängert", verlaengerung_aus: "Verlängerung aus", verlaengerung_wieder_an: "Verlängerung wieder an",
  abgelaufen: "Abgelaufen", erstattet: "Erstattet", zahlungsproblem: "Zahlungsproblem", reaktiviert: "Reaktiviert", tarifwechsel: "Tarifwechsel",
  meldungen: "Meldungen", fangesaenge: "Fangesänge", herren: "Herren", frauen: "Frauen", weniger_als_3: "Vereine mit weniger als 3 Fans" };
const AK_LIGA = { "78": "Bundesliga", "79": "2. Bundesliga", "81": "DFB-Pokal" };
const akDim = (x) => AK_DIM[x] || (x && x.startsWith("rejected_") ? "abgelehnt (" + x.slice(9) + ")" : x || "–");
const akZahl = (v, nk = 0) => v == null ? "–" : Number(v).toLocaleString("de-DE", { maximumFractionDigits: nk, minimumFractionDigits: nk });
const akEuro = (v) => v == null ? "–" : Number(v).toLocaleString("de-DE", { style: "currency", currency: "EUR" });
const akPct = (v) => v == null ? "–" : (Number(v) * 100).toLocaleString("de-DE", { maximumFractionDigits: 1 }) + " %";
// Reihen (Zeitraum) und letzte Werte (gesamtes Archiv); f = {dim1, dim2} filtert, fehlende Felder = alle
const akReihen = (k, f = {}) => (AK.d ? AK.d.reihen : []).filter(r => r.kennzahl === k && (f.dim1 == null || r.dim1 === f.dim1) && (f.dim2 == null || r.dim2 === f.dim2));
function akTage(k, f = {}) {
  const rs = akReihen(k, f), n = AK.d ? AK.d.tage.length : 0;
  return Array.from({ length: n }, (_, i) => { const v = rs.map(r => r.werte[i]).filter(x => x != null); return v.length ? v.reduce((a, b) => a + b, 0) : null; });
}
const akSumme = (k, f = {}) => { const t = akTage(k, f).filter(x => x != null); return t.length ? t.reduce((a, b) => a + b, 0) : null; };
function akLetzt(k, f = {}) {   // letzter bekannter Wert (Summe ueber passende Reihen am juengsten Tag)
  const rs = akReihen(k, f).filter(r => r.letzter_tag); if (!rs.length) return null;
  const tag = rs.map(r => r.letzter_tag).sort().pop();
  return { tag, wert: rs.filter(r => r.letzter_tag === tag).reduce((a, r) => a + (r.letzter_wert || 0), 0) };
}
function akJeDim(k, dim = "dim1", f = {}) {   // Summe im Zeitraum je Auspraegung, absteigend
  const m = {}; akReihen(k, f).forEach(r => { const s = r.werte.filter(x => x != null).reduce((a, b) => a + b, 0); m[r[dim]] = (m[r[dim]] || 0) + s; });
  return Object.entries(m).filter(([, v]) => v).sort((a, b) => b[1] - a[1]);
}
function akLetztJeDim(k, dim = "dim1", f = {}) {
  const m = {}; akReihen(k, f).forEach(r => { if (r.letzter_tag) { const x = m[r[dim]]; if (!x || r.letzter_tag > x.tag) m[r[dim]] = { tag: r.letzter_tag, wert: r.letzter_wert }; else if (r.letzter_tag === x.tag) x.wert += r.letzter_wert; } });
  return Object.entries(m).map(([d, x]) => [d, x.wert]).sort((a, b) => b[1] - a[1]);
}
function akBalkenListe(eintraege, fmt = akZahl, max = 12) {
  if (!eintraege.length) return emptyRow("Im Zeitraum keine Werte.");
  const mx = Math.max(...eintraege.map(e => Math.abs(e[1])), 1);
  return eintraege.slice(0, max).map(([l, v]) => `<div class="v2-ak-row"><span class="lbl v2-umbruch">${esc(l)}</span><div class="v2-bar"><i style="width:${Math.max(2, Math.round(Math.abs(v) / mx * 100))}%"></i></div><b>${esc(fmt(v))}</b></div>`).join("")
    + (eintraege.length > max ? `<div class="v2-sub">… ${eintraege.length - max} weitere</div>` : "");
}
function akStunden(werte) {   // 24 Saeulen 00-23 Uhr (Berlin), Wert per Hover/Tippen im title
  const mx = Math.max(...werte, 1);
  if (!werte.some(v => v)) return emptyRow("Im Zeitraum keine Werte.");
  return `<div class="v2-ak-std">${werte.map((v, h) => `<div title="${String(h).padStart(2, "0")} Uhr: ${akZahl(v)}"><i style="height:${v ? Math.max(3, Math.round(v / mx * 100)) : 0}%"></i></div>`).join("")}</div>
    <div class="v2-ak-std-x">${[0, 6, 12, 18, 23].map(h => `<span style="left:${(h + .5) / 24 * 100}%">${h} Uhr</span>`).join("")}</div>
    <div class="v2-sub" style="margin-top:4px">Meiste Nachrichten um ${werte.indexOf(Math.max(...werte))} Uhr (${akZahl(Math.max(...werte))})</div>`;
}
const akKv = (zeilen) => zeilen.map(([l, v]) => `<div class="v2-kv"><span>${esc(l)}</span><b>${esc(v)}</b></div>`).join("");
// Diagramm-Platzhalter; gezeichnet wird nach dem Rendern breiten-bewusst (akZeichnen)
function akChart(id, serien, art = "balken", fmt = akZahl, tage = null, zeit = false) {
  AK.ch[id] = { serien: serien.filter(s => s.werte.some(v => v != null)), art, fmt, tage: tage || AK.d.tage, zeit };
  const s = AK.ch[id].serien;
  if (!s.length) return emptyRow("Im Zeitraum keine Werte.");
  const leg = s.length > 1 ? `<div class="v2-legend">${s.map((x, i) => `<span><i class="v2-ak-f${i}${x.gestrichelt ? " v2-ak-fdash" : ""}"></i>${esc(x.name)}</span>`).join("")}</div>` : "";
  return `<div class="v2-ak-chart" data-ak="${id}" role="img" aria-label="${esc(s.map(x => x.name).join(", "))}"></div>${leg}`;
}
let _akRO = null;
function akMount() {
  const els = document.querySelectorAll(".v2-ak-chart"); els.forEach(akZeichnen);
  if (!_akRO) _akRO = new ResizeObserver(es => es.forEach(e => akZeichnen(e.target)));
  try { _akRO.disconnect(); els.forEach(el => _akRO.observe(el)); } catch { }
}
function akZeichnen(el) {
  const c = AK.ch[el.dataset.ak]; if (!c) return;
  const n = c.tage.length, W = Math.max(260, Math.round(el.clientWidth || 600)), H = 150, padL = 40, padR = 8, padT = 10, padB = 22;
  const alle = c.serien.flatMap(s => s.werte).filter(v => v != null);
  const max = Math.max(1e-9, ...alle) * 1.08, min = Math.min(0, ...alle);
  const x = i => padL + (n <= 1 ? (W - padL - padR) / 2 : i * (W - padL - padR) / (n - 1));
  const y = v => H - padB - ((v - min) / (max - min)) * (H - padT - padB);
  const grid = [0, .5, 1].map(f => { const t = min + (max - min) / 1.08 * f, yy = y(t).toFixed(1); return `<line x1="${padL}" y1="${yy}" x2="${W - padR}" y2="${yy}" class="v2-cgrid"/><text x="${padL - 5}" y="${+yy + 3}" class="v2-cax" text-anchor="end">${esc(c.fmt(t))}</text>`; }).join("");
  const xi = n > 2 ? [0, Math.floor((n - 1) / 2), n - 1] : [...Array(n).keys()];
  const xlab = (i) => c.zeit ? new Date(c.tage[i]).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }) : datumDe(c.tage[i]).replace(/\.\d{4}$/, "");
  const xl = xi.map(i => `<text x="${x(i).toFixed(1)}" y="${H - 6}" class="v2-cax" text-anchor="${i === 0 ? "start" : i === n - 1 ? "end" : "middle"}">${esc(xlab(i))}</text>`).join("");
  let marks = "";
  if (c.art === "balken" && c.serien.length === 1) {
    const bw = Math.max(1, Math.min(18, (W - padL - padR) / n - 2)), y0 = y(0);
    marks = c.serien[0].werte.map((v, i) => { if (v == null || v === 0) return ""; const yy = y(v), h = Math.max(1, y0 - yy), r = Math.min(4, bw / 2, h);
      return `<path class="v2-ak-bar0" d="M${(x(i) - bw / 2).toFixed(1)} ${y0.toFixed(1)}V${(yy + r).toFixed(1)}q0 -${r} ${r} -${r}h${(bw - 2 * r).toFixed(1)}q${r} 0 ${r} ${r}V${y0.toFixed(1)}Z"/>`; }).join("");
  } else {
    marks = c.serien.map((s, si) => { let d = "", auf = false;
      s.werte.forEach((v, i) => { if (v == null) { auf = false; return; } d += `${auf ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`; auf = true; });
      const pkt = s.werte.filter(v => v != null).length <= 2 ? s.werte.map((v, i) => v == null ? "" : `<circle cx="${x(i).toFixed(1)}" cy="${y(v).toFixed(1)}" r="4" class="v2-ak-p${si}"/>`).join("") : "";
      return `<path d="${d}" class="v2-ak-l${si}${s.gestrichelt ? " v2-ak-dash" : ""}"/>${pkt}`; }).join("");
  }
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" class="v2-chart">${grid}${marks}${xl}<line class="v2-ak-cross" x1="0" x2="0" y1="${padT}" y2="${H - padB}" style="display:none"/></svg><div class="v2-ctip" style="display:none"></div>`;
  const svg = el.querySelector("svg"), tip = el.querySelector(".v2-ctip"), cross = el.querySelector(".v2-ak-cross");
  const zeig = (ev) => { const r = svg.getBoundingClientRect(); let i = Math.round(((ev.clientX - r.left) / r.width * W - padL) / ((W - padL - padR) / Math.max(1, n - 1))); i = Math.max(0, Math.min(n - 1, i));
    cross.setAttribute("x1", x(i)); cross.setAttribute("x2", x(i)); cross.style.display = "";
    tip.innerHTML = `<b>${esc(c.zeit ? xlab(i) + " Uhr" : datumDe(c.tage[i]))}</b>` + c.serien.map((s, si) => `<br>${c.serien.length > 1 ? `<i class="v2-ak-f${si}"></i>${esc(s.name)}: ` : ""}${esc(s.werte[i] == null ? "keine Daten" : c.fmt(s.werte[i]))}`).join("");
    tip.style.display = "block"; tip.style.left = Math.max(0, Math.min(r.width - 170, ev.clientX - r.left - 70)) + "px"; };
  svg.addEventListener("pointermove", zeig); svg.addEventListener("pointerdown", zeig);
  svg.addEventListener("pointerleave", () => { tip.style.display = "none"; cross.style.display = "none"; });
}
async function renderAppKennzahlen(meldung, fehler) {
  const zr = AK_ZEITRAUM.map(([id, l]) => `<button class="v2-btn ${AK.zeitraum === id ? "pri" : ""}" data-act="ak-zeitraum" data-val="${id}">${l}</button>`).join(" ");
  const kopf = secHead("📱 Hanserautisch-App", `${zr} <button class="v2-btn" data-act="ak-abrufen">⟳ Jetzt abrufen</button> <button class="v2-btn" data-act="ak-abgleich">✓ Abgleich</button>`);
  const [d, lv] = await Promise.all([jget("/api/app-kennzahlen?zeitraum=" + AK.zeitraum), jget("/api/app-kennzahlen/live")]);
  AK.d = d; AK.lv = lv;
  if (!d || !d.ok) { $("#v2-app").innerHTML = kopf + emptyRow("App-Kennzahlen nicht erreichbar (nur für den CEO)."); return; }
  AK.ch = {};
  const st = d.status || {}, la = st.letzter_abruf;
  const msg = meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}">${esc(meldung)}</div>` : "";
  if (!st.zeilen) {
    $("#v2-app").innerHTML = kopf + msg + emptyRow(st.token ? (la ? `Noch keine Daten. Letzter Abruf ${zeit(la.ts)}: ${la.ok ? "ok" : "gescheitert (" + (la.status || "Netz") + ")"}.` : "Noch keine Daten – der erste Abruf läuft kurz nach dem Start von selbst, oder oben „Jetzt abrufen“.") : "Token fehlt in der Umgebung von LUNA-OS.");
    return;
  }
  const aeq = akLetzt("abo_aequivalente"), abos = akLetzt("abos_aktiv", { dim1: "gesamt" }), mrr = akLetzt("abo_mrr_brutto", { dim1: "gesamt" });
  const regT = akTage("registrierungen"), regS = akSumme("registrierungen"), regG = akLetzt("registrierte_gesamt");
  const ziel = d.ziel_abo_aequivalente || 1000, anteil = aeq ? Math.min(1, aeq.wert / ziel) : 0;
  const stand = (x) => x ? `Stand ${datumDe(x.tag)}` : "noch keine Momentaufnahme";
  const oben = `
    ${tile("Abo-Äquivalente", `<div class="v2-kpi">${esc(akZahl(aeq && aeq.wert, 1))}</div><div class="v2-ak-ziel" role="progressbar" aria-valuemin="0" aria-valuemax="${ziel}" aria-valuenow="${aeq ? aeq.wert : 0}"><i style="width:${(anteil * 100).toFixed(1)}%"></i></div><div class="v2-sub">Ziel ${akZahl(ziel)} · ${esc(stand(aeq))}</div>`, "w3 v2-ofc-kpi")}
    ${tile("Aktive Abos", `<div class="v2-kpi">${esc(akZahl(abos && abos.wert))}</div><div class="v2-sub">${esc(stand(abos))}</div>`, "w3 v2-ofc-kpi")}
    ${tile("MRR brutto", `<div class="v2-kpi">${esc(akEuro(mrr && mrr.wert))}</div><div class="v2-sub">monatlicher Abo-Wert · ${esc(stand(mrr))}</div>`, "w3 v2-ofc-kpi")}
    ${tile("Registrierte", `<div class="v2-kpi">${esc(akZahl(regG && regG.wert))}</div><div class="v2-sub">+${esc(akZahl(regS))} im Zeitraum</div>`, "w3 v2-ofc-kpi")}
    ${tile("Registrierungen pro Tag", akChart("reg", [{ name: "Registrierungen", werte: regT }]), "w6")}
    ${tile("Registrierte gesamt", akChart("regg", [{ name: "Registrierte", werte: akTage("registrierte_gesamt") },
      ...(akTage("anmeldungen_ohne_abschluss", { dim1: "ohne_profil" }).some(v => v != null) ? [{ name: "Anmeldungen ohne Profil", werte: akTage("anmeldungen_ohne_abschluss", { dim1: "ohne_profil" }), gestrichelt: true }] : [])], "linie"), "w6")}`;
  const spieltage = akReihen("tippquote_registriert").flatMap(r => r.werte.map((v, i) => v == null ? null : { tag: d.tage[i], liga: r.dim1, runde: r.dim2, quote: v,
    konten: (akReihen("tippende_konten", { dim1: r.dim1, dim2: r.dim2 })[0] || { werte: [] }).werte[i] })).filter(Boolean).sort((a, b) => b.tag.localeCompare(a.tag));
  const sumKv = (paare) => akKv(paare.map(([l, k, f]) => [l, akZahl(akSumme(k, f || {}) ?? 0)]));   // Ereignisse: fehlend = 0
  const community = `
    ${tile("Tipps pro Tag", akChart("tipps", [{ name: "Tipps", werte: akTage("tipps") }]), "w8")}
    ${tile("Tipps je Art", akBalkenListe(akJeDim("tipps").map(([k, v]) => [akDim(k), v])), "w4")}
    ${tile("Tippquote je Spieltag", spieltage.length ? spieltage.slice(0, 12).map(s => `<div class="v2-kv"><span>${esc(AK_LIGA[s.liga] || "Liga " + s.liga)} · ${esc(s.runde)}<br><small class="v2-sub">${esc(datumDe(s.tag))}${s.konten != null ? " · " + esc(akZahl(s.konten)) + " Konten" : ""}</small></span><b>${esc(akPct(s.quote))}</b></div>`).join("") : emptyRow("Im Zeitraum kein Spieltag."), "w4")}
    ${tile("Chatnachrichten pro Tag", akChart("chat", [{ name: "Community", werte: akTage("chatnachrichten", { dim1: "community" }) }, { name: "Freunde", werte: akTage("chatnachrichten", { dim1: "freunde" }) }], "linie"), "w8")}
    ${tile("Chat je Stunde (Summe im Zeitraum)", akStunden(Array.from({ length: 24 }, (_, h) => { const hh = String(h).padStart(2, "0"); return akJeDim("chatnachrichten_stunde", "dim2").filter(([k]) => k === hh).reduce((a, [, v]) => a + v, 0); })), "w6")}
    ${tile("Check-ins je Methode", akBalkenListe(akJeDim("checkins").map(([k, v]) => [akDim(k), v])), "w6")}
    ${tile("Community im Zeitraum", sumKv([["Freundschaften angenommen", "freundschaften_angenommen"], ["Fangesänge eingereicht", "fangesaenge", { dim1: "eingereicht" }], ["Fangesänge freigegeben", "fangesaenge", { dim1: "freigegeben" }], ["Fangesänge abgelehnt", "fangesaenge", { dim1: "abgelehnt" }], ["Fangesang-Bewertungen", "fangesang_bewertungen"], ["Mitfahren: Suche", "mitfahrangebote", { dim1: "suche" }], ["Mitfahren: Biete", "mitfahrangebote", { dim1: "biete" }], ["Stadionbewertungen", "stadionbewertungen"], ["Chat entfernt (Moderation)", "chatnachrichten_entfernt"]])
      + akKv([["Offene Freundschaftsanfragen", akZahl((akLetzt("freundschaftsanfragen_offen") || {}).wert)]]), "w6")}
    ${tile("Lieblingsvereine", ["herren", "frauen"].map(g => `<div class="v2-sub" style="margin:6px 0 2px"><b>${AK_DIM[g]}</b></div>` + akBalkenListe(akLetztJeDim("lieblingsverein", "dim2", { dim1: g }).map(([k, v]) => [akDim(k), v]), akZahl, 8)).join(""), "w6")}`;
  const BEW = ["neu", "verlaengert", "verlaengerung_aus", "verlaengerung_wieder_an", "abgelaufen", "erstattet", "zahlungsproblem", "reaktiviert", "tarifwechsel"];
  const bew = akJeDim("abo_bewegungen"), bewM = Object.fromEntries(bew);
  const geld = `
    ${tile("Abo-Bewegungen im Zeitraum", akKv(BEW.map(b => [akDim(b), akZahl(bewM[b] || 0)])) + (d.tage.length && d.tage[0] < "2026-11-25" ? `<div class="v2-sub" style="margin-top:6px">Gemessen erst ab 25.11.2026.</div>` : ""), "w4")}
    ${tile("Neue Abos je Store", akBalkenListe(akJeDim("abos_neu").map(([k, v]) => [akDim(k), v])), "w4")}
    ${tile("Umwandlung und Geschenke", akKv([["Umwandlung (zahlend / registriert)", akPct((akLetzt("umwandlung_registriert") || {}).wert)], ["Geschenke, die in 30 Tagen auslaufen", akZahl((akLetzt("geschenke_auslaufend_30_tage") || {}).wert)],
      ...akLetztJeDim("abo_mrr_netto").map(([k, v]) => ["MRR netto " + akDim(k) + " (Schätzung)", akEuro(v)])]), "w4")}`;
  const modA = akLetztJeDim("moderation_aeltester_stunden"), modO = akLetztJeDim("moderation_offen");
  const fnSt = akLetzt("function_fehler_stunden_erfasst");
  const betrieb = `
    ${tile("Pushes je Status", akBalkenListe(akJeDim("pushes").map(([k, v]) => [akDim(k), v])), "w4")}
    ${tile("Pushes je Plattform", akBalkenListe(akJeDim("pushes", "dim2").map(([k, v]) => [akDim(k), v])) + akKv([["Push-Quote iOS", akPct((akLetzt("push_quote", { dim1: "ios" }) || {}).wert)], ["Push-Quote Android", akPct((akLetzt("push_quote", { dim1: "android" }) || {}).wert)], ["Geräte mit Push", akZahl((akLetzt("push_geraete", { dim1: "gesamt" }) || {}).wert)]]), "w4")}
    ${tile("Moderation", akKv(["meldungen", "fangesaenge"].map(k => [k, (modO.find(x => x[0] === k) || [k, akLetzt("moderation_offen") ? 0 : null])[1]]).map(([k, v]) => { const a = modA.find(x => x[0] === k); return [akDim(k) + " offen", akZahl(v) + (a ? ` · ältester ${akZahl(a[1], 1)} h` : "")]; })), "w4")}
    ${tile("Cron- und Function-Fehler", akChart("fehler", [{ name: "Cron-Fehlschläge", werte: akTage("cron_fehlschlaege") }, { name: "Function-Fehler", werte: akTage("function_fehler") }], "linie")
      + akKv([["Cron-Läufe im Zeitraum", akZahl(akSumme("cron_laeufe"))], ["Function-Fehler erfasst", fnSt ? akZahl(fnSt.wert) + " von 24 Stunden (" + datumDe(fnSt.tag) + ")" : "–"]]), "w8")}
    ${tile("Daten und Stand", akKv([["Datenbankgröße", (akLetzt("datenbank_mb") ? akZahl(akLetzt("datenbank_mb").wert, 1) + " MB" : "–")],
      ...akLetztJeDim("store_datenstand_stunden").map(([k, v]) => ["Store-Meldung " + akDim(k), "vor " + akZahl(v, 1) + " h"]),
      ["Datenstand (letzte Berechnung)", st.datenstand ? zeit(st.datenstand) : "–"], ["Letzter Abruf", la ? `${zeit(la.ts)} · ${la.ok ? "ok" : "gescheitert (" + (la.status || "Netz") + ")"}` : "–"],
      ["Archiv", `${akZahl(st.zeilen)} Werte · ${akZahl(st.tage)} Tage ab ${datumDe(st.erster_tag)}`]]), "w4")}`;
  const abschnitt = (t) => `<div class="v2-ak-abschnitt">${esc(t)}</div>`;
  $("#v2-app").innerHTML = kopf + msg
    + `<div class="v2-sub" style="margin:-8px 0 12px">${esc(datumDe(d.von))} bis ${esc(datumDe(d.bis))} · Tagessummen der App, ohne Personen · nur für dich sichtbar, an kein KI-Modell${d.unbekannt ? ` · ${d.unbekannt} neue Kennzahl(en) gespeichert, noch nicht angezeigt` : ""}</div>`
    + akLiveBlock(lv)
    + abschnitt("Überblick · bis gestern") + `<div class="v2-grid">${oben}</div>`
    + abschnitt("Community · bis gestern") + `<div class="v2-grid">${community}</div>`
    + abschnitt("Geld · bis gestern") + `<div class="v2-grid">${geld}</div>`
    + abschnitt("Betrieb · bis gestern") + `<div class="v2-grid">${betrieb}</div>`;
  akMount();
}
/* AK6: „Heute live“ – vorläufige Live-Zahlen (alle 15 Min.), grau ab 45 Min. ohne erfolgreichen Abruf */
function akLiveBlock(lv) {
  if (!lv || !lv.ok) return "";
  const e = lv.einstellung || {};
  const kopf = `<div class="v2-ak-abschnitt">Heute live</div>`;
  const knoepfe = `<button class="v2-btn sm" data-act="ak-live-takt" data-val="${e.takt_min || 15}">⏱ alle ${e.takt_min || 15} Min.</button>
    ${lv.gestoppt ? `<button class="v2-btn sm pri" data-act="ak-live-start">▶ Live wieder starten</button>` : ""} <button class="v2-btn sm" data-act="ak-live-abgleich">✓ Live-Abgleich</button>`;
  if (!lv.vorhanden) return kopf + `<div class="v2-sub" style="margin-bottom:8px">${lv.gestoppt ? "Live-Abruf angehalten (401)." : "Noch kein Live-Stand – der erste Abruf kommt im nächsten Takt."} ${knoepfe}</div>`;
  const w = {}; (lv.zeilen || []).forEach(z => { const k = z.kennzahl + "|" + (z.dim1 || "") + "|" + (z.dim2 || ""); w[k] = (w[k] || 0) + z.wert; });
  const sum = (k) => Object.entries(w).filter(([x]) => x.startsWith(k + "|")).reduce((a, [, v]) => a + v, 0);
  const wert = (k, d1 = "") => w[`${k}|${d1}|`];
  const aeq = wert("abo_aequivalente"), anteil = aeq ? Math.min(1, aeq / 1000) : 0;
  const stand = lv.stand ? new Date(lv.stand).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }) : "–";
  const ohneProfil = wert("anmeldungen_ohne_abschluss", "ohne_profil"), unbest = wert("anmeldungen_ohne_abschluss", "email_unbestaetigt");
  const t = (titel, gross, klein) => tile(titel, `<div class="v2-kpi">${esc(gross)}</div>${klein ? `<div class="v2-sub">${klein}</div>` : ""}`, "w3 v2-ofc-kpi");
  const kacheln = [
    t("Registrierte jetzt", akZahl(wert("registrierte_stand")), `+${esc(akZahl(sum("registrierungen")))} heute`
      + (ohneProfil != null || unbest != null ? `<br><span title="Supabase „Authentication“ zählt Anmeldungen, LUNA zählt Profile – der Unterschied ist „ohne Profil“.">Anmeldungen ohne Abschluss: ${esc(akZahl(ohneProfil || 0))} ohne Profil, ${esc(akZahl(unbest || 0))} E-Mail unbestätigt ⓘ</span>` : "")),
    tile("Abo-Äquivalente", `<div class="v2-kpi">${esc(akZahl(aeq, 1))}</div><div class="v2-ak-ziel"><i style="width:${(anteil * 100).toFixed(1)}%"></i></div><div class="v2-sub">Ziel 1.000</div>`, "w3 v2-ofc-kpi"),
    t("Aktive Abos", akZahl(wert("abos_aktiv", "gesamt"))), t("MRR brutto", akEuro(wert("abo_mrr_brutto", "gesamt"))),
    t("Neue Abos heute", akZahl(sum("abos_neu"))), t("Tipps heute", akZahl(sum("tipps"))), t("Check-ins heute", akZahl(sum("checkins"))),
    t("Chatnachrichten heute", akZahl(sum("chatnachrichten"))), t("Offene Moderation", akZahl(sum("moderation_offen")))].join("");
  const vl = lv.verlauf_heute || [];
  const kurve = vl.length > 1 ? tile("Registrierungen heute", akChart("live-reg", [{ name: "Registrierungen heute", werte: vl.map(x => x.registrierungen) }], "linie", akZahl, vl.map(x => x.ts), true), "w12") : "";
  return kopf + `<div class="v2-sub" style="margin:-4px 0 10px">${lv.veraltet ? `<span class="v2-badge warn">veraltet</span> ` : ""}Stand ${esc(stand)} Uhr · vorläufig, verbindlich ist der Nachtlauf ${lv.gestoppt ? "· <b>angehalten (401)</b>" : lv.fehlschlaege ? "· " + lv.fehlschlaege + " Abruf(e) gescheitert" : ""} · ${knoepfe}</div>`
    + `<div class="v2-grid${lv.veraltet ? " v2-ak-veraltet" : ""}">${kacheln}${kurve}</div>`;
}
async function akLiveTakt(alt) {
  const v = prompt("Live-Takt in Minuten (5–60):", alt || "15"); if (v == null) return;
  const r = await jpost("/api/app-kennzahlen/live/einstellung", { bestaetigt: true, takt_min: v });
  return renderAppKennzahlen(r && r.ok ? `Live-Takt: alle ${r.takt_min} Minuten.` : ((r && r.hinweis) || "Fehler."), !(r && r.ok));
}
async function akLiveStart() {
  if (!confirm("Live-Abruf wieder starten?")) return;
  const r = await jpost("/api/app-kennzahlen/live/einstellung", { bestaetigt: true, freigeben: true });
  return renderAppKennzahlen(r && r.ok ? "Live-Abruf freigegeben – der nächste Abruf kommt innerhalb einer Minute." : "Fehler.", !(r && r.ok));
}
function akLiveAbgleich() {
  openModal("Live-Abgleich", `<div class="v2-sub">In Supabase <code>select * from public.luna_live_kennzahlen_v1();</code> ausführen – möglichst zur Minute des LUNA-Stands – und das Ergebnis hier einfügen. LUNA vergleicht Kennzahl, Aufteilung und Wert; ein Zähler darf um 1 abweichen (dazwischen dazugekommen).</div>
    <textarea id="ak-lab-text" class="v2-inp" rows="10" style="width:100%;margin-top:8px;font-family:var(--v2-mono);font-size:12px" placeholder="datum | kennzahl | dim1 | dim2 | wert | stand"></textarea>
    <div style="margin-top:10px"><button class="v2-btn pri" data-act="ak-live-abgleich-los">Vergleichen</button></div><div id="ak-lab-erg" style="margin-top:12px"></div>`);
}
async function akLiveAbgleichLos() {
  const r = await jpost("/api/app-kennzahlen/live/abgleich", { text: $("#ak-lab-text").value }), el = $("#ak-lab-erg");
  if (!r || !r.ok) { el.innerHTML = `<div class="v2-msg err">${esc((r && r.hinweis) || "Abgleich nicht möglich.")}</div>`; return; }
  const sym = { gleich: "✅", knapp: "≈", abweichend: "❌" };
  el.innerHTML = `<div class="v2-msg ${r.gleich ? "ok" : "err"}">${r.gleich ? "✅ Alles gleich" : `❌ ${r.abweichend} Wert(e) weichen ab`}${r.knapp ? ` · ${r.knapp} um 1 (dazwischen dazugekommen)` : ""} · LUNA-Stand ${esc(r.live_stand ? new Date(r.live_stand).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }) : "–")}</div>`
    + r.zeilen.map(z => `<div class="v2-kv v2-ofc-feld"><span class="v2-umbruch">${sym[z.stufe]} ${esc([z.kennzahl, z.dim1, z.dim2].filter(Boolean).join(" · "))}</span><b>${z.stufe === "gleich" ? esc(akZahl(z.ist, 2)) : `LUNA ${esc(akZahl(z.ist, 2))} · Supabase ${esc(akZahl(z.soll, 2))}`}</b></div>`).join("");
}
async function akAbrufen(el) {
  if (el) { el.disabled = true; el.textContent = "Ruft ab …"; }
  const r = await jpost("/api/app-kennzahlen/abrufen", {});
  if (!r) return renderAppKennzahlen("Abruf nicht möglich.", true);
  return renderAppKennzahlen(r.ok ? `Abgerufen ${datumDe(r.von)}–${datumDe(r.bis)}: ${r.zeilen} Zeilen, ${r.neu} neu, ${r.aktualisiert} aktualisiert.` : `Abruf gescheitert (${r.status || "Netz"}: ${r.fehler || ""}).`, !r.ok);
}
function akAbgleich() {
  const gestern = new Date(Date.now() - 5 * 864e5).toISOString().slice(0, 10);
  openModal("Kontroll-Abgleich", `<div class="v2-sub">Ergebnis der Kontrollabfrage aus Supabase (Spalten kennzahl, zeilen, summe) für einen Stichtag einfügen. LUNA vergleicht Zeilenzahl und Summe je Kennzahl. Nimm einen Tag, der mindestens 4 Tage zurückliegt – die letzten drei Tage rechnet die App noch nach.</div>
    <label class="v2-sub" style="display:block;margin-top:10px">Stichtag <input id="ak-ab-datum" class="v2-inp" type="date" value="${gestern}"></label>
    <textarea id="ak-ab-text" class="v2-inp" rows="10" style="width:100%;margin-top:8px;font-family:var(--v2-mono);font-size:12px" placeholder="kennzahl | zeilen | summe | stand"></textarea>
    <div style="margin-top:10px"><button class="v2-btn pri" data-act="ak-abgleich-los">Vergleichen</button></div><div id="ak-ab-erg" style="margin-top:12px"></div>`);
}
async function akAbgleichLos() {
  const r = await jpost("/api/app-kennzahlen/abgleich", { datum: $("#ak-ab-datum").value, text: $("#ak-ab-text").value }), el = $("#ak-ab-erg");
  if (!r || !r.ok) { el.innerHTML = `<div class="v2-msg err">${esc((r && r.hinweis) || "Abgleich nicht möglich.")}</div>`; return; }
  el.innerHTML = `<div class="v2-msg ${r.gleich ? "ok" : "err"}">${r.gleich ? "✅ Alles gleich" : `❌ ${r.abweichend} Kennzahl(en) weichen ab`} · ${esc(datumDe(r.datum))}</div>`
    + r.zeilen.map(z => `<div class="v2-kv v2-ofc-feld"><span class="v2-umbruch">${z.gleich ? "✅" : "❌"} ${esc(z.kennzahl)}</span><b>${z.gleich ? esc(z.zeilen_ist + " Zeilen") : `LUNA ${esc(akZahl(z.zeilen_ist))} Zeilen · Σ ${esc(akZahl(z.summe_ist, 4))}<br>Supabase ${esc(akZahl(z.zeilen_soll))} Zeilen · Σ ${esc(akZahl(z.summe_soll, 4))}`}</b></div>`).join("");
}

RENDER.ofc = renderOfc;
const OFC_STATUS = { offen: ["wartet", "kommt"], vorbei: ["neutral", "vorbei"], abschliessbar: ["ok", "abschließbar"], abgeschlossen: ["ok", "abgeschlossen"] };
async function renderOfc(meldung, fehler) {
  if (SUBTAB.ofc === "anfragen") { SUBTAB.ofc = ""; OFC_V.ansicht = "anfrage"; return renderOfcVz(); }   // MP3: aus der Glocke
  if (SUBTAB.ofc === "bereich") { SUBTAB.ofc = ""; return renderOfcBereich(); }   // MP5: Kuendigungsanfragen aus der Glocke
  if (SUBTAB.ofc === "hsv") { SUBTAB.ofc = ""; return renderOfcHsv(); }
  if (SUBTAB.ofc === "loeschung") { SUBTAB.ofc = ""; OFC_V.ansicht = "archiv"; await renderOfcVz(); return ofcLoe(); }           // MP9: offene HSV-Bewerbungen aus der Glocke
  OFC_M_AKTIV = false;
  const [d, pst] = await Promise.all([jget("/api/ofc/uebersicht"), jget("/api/ofc/post/status")]);
  const kopf = secHead("⚽ OFC · HSVInside", `<button class="v2-btn" data-act="ofc-saison">📊 Saison</button> <button class="v2-btn" data-act="ofc-beitraege">🎫 Beiträge</button> <button class="v2-btn" data-act="ofc-kasse">💰 Kasse</button> <button class="v2-btn" data-act="ofc-mitglieder">👥 Mitglieder</button> <button class="v2-btn" data-act="ofc-hsv">🏟 HSV-Bewerbungen</button> <button class="v2-btn" data-act="ofc-eingaenge">💶 Eingänge</button> <button class="v2-btn" data-act="ofc-zahlungen">💳 Zahlungen</button> <button class="v2-btn" data-act="ofc-post">📬 Postfach</button> <button class="v2-btn" data-act="ofc-import">🔄 Ordner einlesen</button> <button class="v2-btn" data-act="ofc-wallet-holen">📱 Wallet-Links holen</button>`, "stapel");
  if (!d) { $("#v2-app").innerHTML = kopf + emptyRow("OFC nicht erreichbar (nur für den CEO)."); return; }
  const su = d.summe, zeile = (x) => `<div class="v2-list-row klick v2-ofc-zeile" data-act="ofc-spiel" data-id="${esc(x.id)}">
      <div class="v2-ofc-datum"><b>${x.spieltag ? esc(datumDe(x.spieltag)) : "–"}</b><small>${esc(x.uhrzeit || "")}</small></div>
      <div class="grow"><b class="v2-umbruch">${esc(x.spiel)}</b>
        <small>${[x.heimspiel === true ? "🏠 Heim" : x.heimspiel === false ? "🚌 Auswärts" : "", x.wettbewerb && x.wettbewerb !== "Auswärts" ? esc(x.wettbewerb) : "",
          x.kennung ? (x.kennung.startsWith("P") ? "Pokal " + x.kennung.slice(1) + ". Runde" : x.kennung.startsWith("S") ? x.kennung : x.kennung + ". Spieltag") : "",
          `🎟 ${x.karten} Karte${x.karten === 1 ? "" : "n"}`, `👤 ${x.mit_name}/${x.karten} mit Namen`, x.wallet ? `📱 ${x.wallet}/${x.karten} Wallet` : "", x.karten_bezahlt ? `💶 ${x.karten_bezahlt}/${x.karten} bezahlt` : "", x.bezahlt_cent ? "💳 " + esc(cent2eur(x.bezahlt_cent)) : ""].filter(Boolean).join(" · ")}</small>
        ${x.status !== "abgeschlossen" && x.hinweise.length ? `<div class="v2-ofc-hinweise">${x.hinweise.map(h => `<span class="v2-badge warn">${esc(h)}</span>`).join("")}</div>` : ""}</div>
      <span class="v2-badge ${OFC_STATUS[x.status][0]}">${OFC_STATUS[x.status][1]}</span></div>`;
  const offen = d.spiele.filter(x => x.status !== "abgeschlossen"), fertig = d.spiele.filter(x => x.status === "abgeschlossen");
  $("#v2-app").innerHTML = kopf + (meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}">${esc(meldung)}</div>` : "")
    + `<div class="v2-grid">
      ${tile("Saison", `<div class="v2-kpi">${su.spiele}</div><div class="v2-sub">Spiele · Ordner „${esc(d.saison_ordner)}“</div>`, "v2-ofc-kpi")}
      ${tile("Karten", `<div class="v2-kpi">${su.karten}</div><div class="v2-sub">insgesamt</div>`, "v2-ofc-kpi")}
      ${tile("Ohne Namen", `<div class="v2-kpi">${su.ohne_name}</div><div class="v2-sub">bei offenen Spielen</div>`, "v2-ofc-kpi")}
      ${tile("Hinweise", `<div class="v2-kpi">${su.hinweise}</div><div class="v2-sub">bei offenen Spielen</div>`, "v2-ofc-kpi")}
      <div class="v2-tile w12"><div class="v2-tile-h"><span class="t">Offene Spiele</span></div>${offen.map(zeile).join("") || emptyRow(d.spiele.length ? "Keine offenen Spiele." : "Noch nichts eingelesen – oben „Ordner einlesen“.")}</div>
      ${fertig.length ? `<div class="v2-tile w12"><div class="v2-tile-h"><span class="t">Abgeschlossen</span></div>${fertig.map(zeile).join("")}</div>` : ""}
    </div><div class="v2-sub" style="margin-top:8px">${[d.letzter_import ? "Zuletzt eingelesen: " + esc(zeit(d.letzter_import)) : "",
      d.eingaenge_offen ? `<a href="#" data-act="ofc-eingaenge">💶 ${d.eingaenge_offen} Eingang/Eingänge zuordnen</a>` : "",
      d.zahlungen_offen ? `<a href="#" data-act="ofc-zahlungen">💳 ${d.zahlungen_offen} Zahlung(en) zuordnen</a>` : "",
      pst && pst.zeit ? `Postfach geprüft: ${esc(zeit(pst.zeit))}${pst.ok === false ? " (" + esc(pst.hinweis || "Fehler") + ")" : pst.wartet ? ` · ${pst.wartet} Bestellung(en) warten auf die Rechnung` : ""}` : "",
      d.verworfen && d.verworfen.length ? `${d.verworfen.length} verworfen` : ""].filter(Boolean).join(" · ")}<span id="ofc-b-hinweis"></span></div>`;
  ofcBHinweis();
}
async function ofcBHinweis() {
  const h = await jget("/api/ofc/beitraege/hinweis"), el = $("#ofc-b-hinweis");
  if (el && h && h.ok && h.ueberfaellig) el.innerHTML = ` · <a href="#" data-act="ofc-beitraege">🎫 ${h.ueberfaellig} Beitrag/Beiträge ${h.jahr} seit über 4 Wochen offen (${esc(cent2eur(h.offen_cent))})</a>`;
}
/* Ganzseite am Rechner (CEO 2026-11-30): ab 1100 px Breite das Spiel als ganze Seite, sonst das Seitenfenster */
const ofcSpielBreit = () => window.matchMedia("(min-width: 1100px)").matches;
async function ofcSpiel(sid) {
  const breit = ofcSpielBreit();
  openModal("⚽ Spiel", `<div class="v2-empty">Lade…</div>`, breit);
  const d = await jget("/api/ofc/spiel/" + encodeURIComponent(sid)); if (!d) return openModal("⚽ Spiel", emptyRow("Spiel nicht gefunden."), breit);
  OFC_SP = d;
  if (breit) return ofcSpielSeite(sid, d);
  const s = d.spiel, datei = (n) => `/api/ofc/spiel/${encodeURIComponent(sid)}/datei?name=${encodeURIComponent(n)}`;
  const rg = (s.rechnungen || []).map(r => `<div class="v2-kv"><span>Rechnung ${esc(r.rechnungsnr)}</span><b>${esc(cent2eur(r.summe_cent || 0))} · ${r.anzahl} Karte(n)</b></div>
      <div class="v2-kv"><span>Auftrag / Kunde</span><b>${esc(r.auftragsnr || "–")} / ${esc(r.kundennr || "–")}</b></div>
      <div class="v2-kv"><span>Datum · Zahlart</span><b>${r.datum ? esc(datumDe(r.datum)) : "–"} · ${esc(r.zahlart || "–")}</b></div>
      ${r.datei ? `<div class="v2-card-actions"><a class="v2-btn sm" href="${datei(r.datei)}" target="_blank" rel="noopener">📄 ${esc(r.datei)}</a></div>` : ""}`).join("") || emptyRow("Keine Rechnung im Ordner.");
  const tk = d.tickets.map(t => `<div class="v2-list-row"><span class="v2-badge neutral">${esc(t.ticketnr.split("-")[1] || "")}</span>
      <div class="grow"><b>${t.name ? esc(t.name) : `<span class="v2-sub">ohne Namen</span>`}</b> ${t.mitglied ? `<span class="v2-badge neutral">${t.begleit ? "🎟 Begleitkarte über " : ""}${t.mitglied.startsWith("G") ? "extern " + esc(t.mitglied) : "Nr. " + esc(t.mitglied)}</span>` : ""} ${ofcBezKnopf(t)}
        <small>${[t.block ? "Block " + esc(t.block) : "", t.reihe && t.reihe !== "-" ? "Reihe " + esc(t.reihe) : "", t.sitz && t.sitz !== "-" ? "Sitz " + esc(t.sitz) : "",
          t.preis_cent ? esc(cent2eur(t.preis_cent)) : "", t.ohne_rechnung ? "Bestellung " + esc(t.rechnungsnr) + " (keine Rechnung)" : ""].filter(Boolean).join(" · ")}</small></div>
      <div class="v2-ofc-knoepfe"><button class="v2-btn sm" data-act="ofc-name" data-id="${esc(t.ticketnr)}" aria-label="Name und Person ändern" title="Name und Person ändern">✏️<span class="v2-knopf-txt"> Person</span></button>
      ${t.datei ? `<a class="v2-btn sm" href="${datei(t.datei)}" target="_blank" rel="noopener" aria-label="PDF-Ticket öffnen" title="PDF-Ticket öffnen">📄<span class="v2-knopf-txt"> PDF</span></a>` : `<span class="v2-badge warn">Datei fehlt</span>`}
      ${t.wallet ? `<a class="v2-btn sm" href="${esc(t.wallet)}" target="_blank" rel="noopener noreferrer" aria-label="Wallet-Ticket öffnen" title="Wallet-Ticket öffnen">📱<span class="v2-knopf-txt"> Wallet</span></a><button class="v2-btn sm" data-act="ofc-wallet-kopie" data-id="${esc(t.ticketnr)}" aria-label="Wallet-Link kopieren" title="Wallet-Link kopieren">📋<span class="v2-knopf-txt"> Link</span></button>`
        : `<button class="v2-btn sm" data-act="ofc-wallet-hand" data-id="${esc(t.ticketnr)}" aria-label="Wallet-Link eintragen" title="Wallet fehlt – Link eintragen">📱＋<span class="v2-knopf-txt"> Wallet</span></button>`}</div></div>`).join("") || emptyRow("Keine Tickets.");
  const kn = s.kennung || {};
  openModal(`⚽ ${s.spiel}`, `<div class="v2-kv"><span>Spieltag für den Verwendungszweck</span><b>${kn.kennung ? esc(kn.kennung.startsWith("P") ? "Pokal " + kn.kennung.slice(1) + ". Runde" : kn.kennung.startsWith("S") ? "Sonstiges Spiel " + kn.kennung.slice(1) : kn.kennung + ". Spieltag") + ` <small class="v2-sub">(${kn.quelle === "hand" ? "von dir" : "aus dem Spielplan"})</small>` : `<span class="v2-badge warn">fehlt</span>`} <button class="v2-btn sm" data-act="ofc-spieltag" data-id="${esc(sid)}" data-val="${esc(kn.quelle === "hand" ? kn.kennung : "")}" aria-label="Spieltag ändern">✏️</button></b></div>
    <div class="v2-sub">${[s.spieltag ? datumDe(s.spieltag) + (s.uhrzeit ? ", " + s.uhrzeit : "") : "", s.ort, s.wettbewerb, s.heimspiel === true ? "Heimspiel" : s.heimspiel === false ? "Auswärtsspiel" : "", "Ordner „" + s.pfad + "“"].filter(Boolean).map(esc).join(" · ")}</div>
    ${d.hinweise.length ? `<div class="v2-ofc-hinweise" style="margin-top:8px">${d.hinweise.map(h => `<span class="v2-badge warn">${esc(h)}</span>`).join("")}</div>` : ""}
    <h3>🎟 Tickets (${d.tickets.length})</h3>${tk}
    ${(d.hand_verlauf || []).length ? `<h3>🖐 Von Hand geändert</h3>${d.hand_verlauf.map(h => `<div class="v2-kv v2-ofc-feld"><span>${esc(zeit(h.ts))} · Karte ${esc(h.ticketnr.split("-")[1] || h.ticketnr)}${h.name ? " · " + esc(h.name) : ""}</span><b class="v2-umbruch">${h.bezahlt ? "bezahlt (" + esc(OFC_BEZ_ART[h.art] || h.art) + ")" : h.nicht_bezahlt ? "nicht bezahlt" : "zurückgenommen"}${h.notiz ? " – " + esc(h.notiz) : ""}</b></div>`).join("")}` : ""}
    ${(d.uebertragungen || []).length ? `<h3>🔁 Übertragen</h3>${d.uebertragungen.map(u => `<div class="v2-kv v2-ofc-feld"><span>${esc(zeit(u.ts))} · Karte ${esc(u.ticketnr.split("-")[1] || u.ticketnr)}</span><b class="v2-umbruch">${esc(u.von_name || u.von_nummer)} → ${esc(u.an_name || u.an_nummer)}${u.bezahlt ? " (bezahlt, privat)" : ""}${u.grund ? " – " + esc(u.grund) : ""}</b></div>`).join("")}` : ""}
    <h3>✉️ Zahlungsbitten</h3><div id="ofc-zb"><div class="v2-empty">Lade…</div></div>
    <h3>🎟 Ticketversand</h3><div id="ofc-tv"><div class="v2-empty">Lade…</div></div>
    <h3>🧾 Rechnung</h3>${rg}
    <h3>💳 Eigene Zahlung</h3>${(d.zahlungen || []).map(z => z.hand ? ofcZhZeile(z)
        : `<div class="v2-kv"><span>${esc(datumDe(z.datum))} · ${esc(OFC_ZART[z.art] || z.art)}${z.transaktionscode ? " · " + esc(z.transaktionscode) : ""}</span><b>${z.art === "erstattung" ? "−" : ""}${esc(cent2eur(z.betrag_cent))}</b></div>`).join("")
      || emptyRow("Noch keine Zahlung zugeordnet – z. B. privat bezahlt? Dann von Hand vermerken.")}
    ${(d.zahlungen || []).length ? `<div class="v2-kv"><span>Bezahlt / Rechnung</span><b>${esc(cent2eur(d.bezahlt_cent))} / ${esc(cent2eur((s.rechnungen || []).reduce((a, r) => a + (r.summe_cent || 0), 0)))}</b></div>` : ""}
    <div class="v2-card-actions"><button class="v2-btn sm" data-act="ofc-zh-neu" data-id="${esc(sid)}">✏️ Von Hand vermerken</button></div>
    ${(d.zahlung_verlauf || []).length ? `<h3>🖐 Eigene Zahlung – Verlauf</h3>${d.zahlung_verlauf.map(v => `<div class="v2-kv v2-ofc-feld"><span>${esc(zeit(v.ts))} · ${esc(cent2eur(v.betrag_cent))}</span><b class="v2-umbruch">${esc(v.aktion)}${v.grund ? " – " + esc(v.grund) : ""}</b></div>`).join("")}` : ""}
    <div class="v2-sub" style="margin-top:10px">✏️ Person: Mitglied aus der Liste oder externe Person (Name, E-Mail) – die Ticket-Datei auf der NAS wird passend umbenannt, nie gelöscht. 🔁 Übertragen (im Dialog ✏️ Person): Karte an eine andere Person, mit Grund und Verlauf. 📄 PDF-Ticket · 📱 Wallet-Ticket · 📋 Wallet-Link kopieren.</div>
    <div class="v2-card-actions">${s.abgeschlossen ? `<button class="v2-btn sm" data-act="ofc-abschluss" data-id="${esc(sid)}" data-val="1">↩︎ Wieder öffnen</button>`
      : `<button class="v2-btn sm pri" data-act="ofc-abschluss" data-id="${esc(sid)}" data-val="">✅ Abschließen</button>`}
      <button class="v2-btn sm" data-act="ofc-verwerfen" data-id="${esc(sid)}">🗑 Spiel im Reiter verwerfen</button></div>`);
  ofcZb(sid); ofcTv(sid);
}
/* Ganzseite: Kopf, Kennzahlen, Personen (Zahlungsbitte + Ticketversand zusammen), Karten; rechts Rechnung, Zahlung, Verlauf, Mails.
   Gleich hohe Zeilen, einzeilige Abzeichen, Knoepfe in festen Plaetzen (CEO 2026-11-30). Daten und Pruefungen wie im Seitenfenster. */
let OFC_SP_FILTER = "alle";
const ofcTag = (ts) => ts ? datumDe(String(ts).slice(0, 10)).replace(/\d{4}$/, "") : "";
const ofcSpVz = (oben, links, rechts) => `<div class="v2-sp-vz"><small>${oben}</small><div><span>${links}</span><b>${rechts}</b></div></div>`;
async function ofcSpielSeite(sid, d) {
  const [zb, tv] = await Promise.all([jget(`/api/ofc/spiel/${encodeURIComponent(sid)}/zahlungsbitten`), jget(`/api/ofc/spiel/${encodeURIComponent(sid)}/ticketversand`)]);
  if (OFC_SP !== d) return;                                        // inzwischen anderes Spiel geoeffnet
  const s = d.spiel, kn = s.kennung || {}, datei = (n) => `/api/ofc/spiel/${encodeURIComponent(sid)}/datei?name=${encodeURIComponent(n)}`;
  const tks = d.tickets, alle = tks.length, vergeben = tks.filter(t => t.mitglied).length, bez = tks.filter(t => t.bezahlt).length;
  const gesTk = new Set(), tvG = (tv && tv.ok ? tv.gruppen : []), zbG = {};
  tvG.forEach(g => g.tickets.forEach(x => { if (x.gesendet_am) gesTk.add(x.ticketnr); }));
  ((zb && zb.ok ? zb.gruppen : []) || []).forEach(g => { zbG[g.nummer] = g; });
  const gebeten = {};
  (d.mails || []).forEach(m => { if (m.art === "zahlungsbitte" && !m.test && m.status === "gesendet" && !gebeten[m.nummer]) gebeten[m.nummer] = m.ts; });
  const offenCent = tks.reduce((a, t) => a + (t.bezahlt ? 0 : Math.max(0, (t.preis_cent || 0) - (t.bezahlt_cent || 0))), 0);
  const summe = tks.reduce((a, t) => a + (t.preis_cent || 0), 0);
  const pct = (a, b) => b ? Math.round(100 * a / b) : 0;
  const kpi = (titel, wert, p, farbe = "") => `<div class="v2-sp-kpi"><small>${titel}</small><b>${wert}</b><div class="v2-sp-bar"><i style="width:${p}%${farbe ? ";background:" + farbe : ""}"></i></div></div>`;
  const badge = (cls, txt, tip = "") => `<span class="v2-badge ${cls}"${tip ? ` title="${esc(tip)}"` : ""}>${esc(txt)}</span>`;
  const leer = `<span class="v2-sp-slot"></span>`;
  const namen = {}; tvG.forEach(g => { namen[g.nummer] = g.name; }); d._namen = namen;
  const frei = tks.filter(t => !t.mitglied).length;
  const platz = (t) => [t.block ? "Block " + t.block : "", t.reihe && t.reihe !== "-" ? "Reihe " + t.reihe : "", t.sitz && t.sitz !== "-" ? "Sitz " + t.sitz : ""].filter(Boolean).join(" · ");
  const pz = tvG.map(g => {
    const kt = tks.filter(t => t.mitglied === g.nummer), unbez = kt.filter(t => !t.bezahlt), z = zbG[g.nummer];
    const arten = [...new Set(kt.filter(t => t.bezahlt).map(t => (t.hand && t.hand.bezahlt) ? (OFC_BEZ_ART[t.hand.art] || "von Hand") : "PayPal"))];
    const zahlung = !unbez.length ? badge("ok", "bezahlt" + (arten.length === 1 ? " · " + arten[0] : ""))
      : unbez.length < kt.length ? badge("warn", `teils ${kt.length - unbez.length}/${kt.length}`) : badge("warn", "offen");
    const bitte = gebeten[g.nummer] ? badge("ok", "gebeten " + ofcTag(gebeten[g.nummer]))
      : !z ? `<span class="v2-sub">–</span>` : z.status === "gesperrt" ? badge("neutral", "fehlt etwas", z.hinweis) : badge("warn", "bereit");
    const ticket = g.status === "gesendet" ? badge("ok", "gesendet " + ofcTag(g.gesendet_am)) : g.status === "gesperrt" ? badge("neutral", "fehlt etwas", g.hinweis)
      : g.vor_zahlung ? badge("neutral", "vor Zahlung") : badge("warn", "bereit", g.hinweis);
    const filt = unbez.length ? "offen" : (g.status === "bereit" ? "bereit" : "");
    const s1 = unbez.length && z && z.status !== "gesperrt" ? `<button class="v2-btn sm v2-sp-slot" data-act="ofc-zb-vs" data-id="${esc(sid)}" data-val="${esc(g.nummer)}" title="Zahlungsbitte ansehen und senden">✉️ Bitte</button>` : leer;
    const s2 = g.status !== "gesperrt" ? `<button class="v2-btn sm v2-sp-slot" data-act="ofc-tv-vs" data-id="${esc(sid)}" data-val="${esc(g.nummer)}" title="${g.vor_zahlung ? "Tickets vor der Zahlung senden (mit Kommentar)" : g.status === "gesendet" ? "Ticketmail ansehen oder erneut senden" : "Tickets senden"}">🎟 ${g.status === "gesendet" ? "Mail" : "Senden"}</button>` : leer;
    const s3 = unbez.length ? `<button class="v2-btn sm v2-sp-slot" data-act="ofc-bez" data-id="${esc(unbez.map(t => t.ticketnr).join(","))}" title="Offene Karten dieser Person in diesem Spiel als bezahlt markieren">💶 Bezahlt</button>` : leer;
    const s4 = frei ? `<button class="v2-btn sm v2-sp-slot" data-act="ofc-begleit-neu" data-id="${esc(g.nummer)}" title="Begleitkarte hinzufügen: freie Karte dieses Spiels für eine andere Person, bezahlt und zugestellt über ${esc(g.name || g.nummer)}" aria-label="Begleitkarte hinzufügen">＋🎟</button>` : leer;
    const nb = kt.filter(t => t.begleit).length;
    return `<tr data-filter="${filt}"><td><div class="v2-sp-zwei"><b title="${esc(g.name || "")}">${esc(g.name || "Person")}</b><small>${g.extern ? "extern " + esc(g.nummer) : "Nr. " + esc(g.nummer)}${nb ? ` · ${nb} Begleitkarte${nb > 1 ? "n" : ""}` : ""}${g.adresse_maskiert ? " · " + esc(g.adresse_maskiert) : ""}</small></div></td>
      <td class="r">${kt.length}</td><td class="r">${esc(cent2eur(kt.reduce((a, t) => a + (t.preis_cent || 0), 0)))}</td><td>${g.verwendungszweck ? `<code>${esc(g.verwendungszweck)}</code>` : "–"}</td>
      <td>${zahlung}</td><td>${bitte}</td><td>${ticket}</td><td><div class="v2-sp-slots p">${s1}${s2}${s3}${s4}</div></td></tr>`;
  }).join("");
  const kz = tks.map(t => `<tr><td><span class="v2-badge neutral v2-sp-nr">${esc(t.ticketnr.split("-")[1] || "")}</span></td>
      <td><div class="v2-sp-zwei">${t.name ? `<b title="${esc(t.name)}">${esc(t.name)}</b>` : `<b class="v2-sub">ohne Namen</b>`}<small>${t.begleit ? `🎟 Begleitkarte · über ${esc(namen[t.mitglied] || t.mitglied)}` : t.mitglied ? (t.mitglied.startsWith("G") ? "extern " + esc(t.mitglied) : "Nr. " + esc(t.mitglied)) : "keine Person"}${(t.uebertragungen || []).length ? ` · 🔁 von ${esc(t.uebertragungen[t.uebertragungen.length - 1].von_name || t.uebertragungen[t.uebertragungen.length - 1].von_nummer)}` : ""}</small></div></td>
      <td class="nw" title="${esc(platz(t))}">${esc(platz(t) || "–")}</td>
      <td class="r">${t.preis_cent ? esc(cent2eur(t.preis_cent)) : "–"}</td><td>${ofcBezKnopf(t)}</td>
      <td>${gesTk.has(t.ticketnr) ? badge("ok", "gesendet") : `<span class="v2-sub">–</span>`}</td>
      <td><div class="v2-sp-slots k"><button class="v2-btn sm v2-sp-slot${t.mitglied ? "" : " pri"}" data-act="ofc-name" data-id="${esc(t.ticketnr)}" title="Name und Person ändern">✏️ Person</button>${t.datei ? `<a class="v2-btn sm v2-sp-slot" href="${datei(t.datei)}" target="_blank" rel="noopener" title="PDF-Ticket öffnen">📄 PDF</a>` : `<span class="v2-sp-slot">${badge("warn", "fehlt")}</span>`}${t.wallet ? `<a class="v2-btn sm v2-sp-slot" href="${esc(t.wallet)}" target="_blank" rel="noopener noreferrer" title="Wallet-Ticket öffnen">📱 Wallet</a><button class="v2-btn sm v2-sp-slot" data-act="ofc-wallet-kopie" data-id="${esc(t.ticketnr)}" title="Wallet-Link kopieren" aria-label="Wallet-Link kopieren">📋</button>`
          : `<button class="v2-btn sm v2-sp-slot" data-act="ofc-wallet-hand" data-id="${esc(t.ticketnr)}" title="Wallet fehlt – Link eintragen">📱＋ Wallet</button>${leer}`}</div></td></tr>`).join("");
  const rg = (s.rechnungen || []).map(r => ofcSpVz(`${r.datum ? esc(datumDe(r.datum)) : "–"} · ${esc(r.zahlart || "–")}`, `Rechnung ${esc(r.rechnungsnr)}`, `${esc(cent2eur(r.summe_cent || 0))}`)
      + ofcSpVz("Auftrag / Kunde", `${esc(r.auftragsnr || "–")} / ${esc(r.kundennr || "–")}`, `${r.anzahl} Karte(n)`)
      + (r.datei ? `<div class="v2-card-actions"><a class="v2-btn sm" href="${datei(r.datei)}" target="_blank" rel="noopener">📄 ${esc(r.datei)}</a></div>` : "")).join("") || emptyRow("Keine Rechnung im Ordner.");
  const zahl = (d.zahlungen || []).map(z => z.hand ? ofcZhZeile(z)
      : ofcSpVz(`${esc(datumDe(z.datum))}${z.transaktionscode ? " · " + esc(z.transaktionscode) : ""}`, esc(OFC_ZART[z.art] || z.art), `${z.art === "erstattung" ? "−" : ""}${esc(cent2eur(z.betrag_cent))}`)).join("")
    || emptyRow("Noch keine Zahlung zugeordnet – z. B. privat bezahlt? Dann von Hand vermerken.");
  const mails = (d.mails || []).filter(m => !m.test).slice(0, 12).map(m => ofcSpVz(esc(zeit(m.ts)), esc(namen[m.nummer] || m.nummer || ""),
      `${m.art === "tickets" ? "Tickets" + (m.auto ? " (automatisch)" : m.vor_zahlung ? " (vor Zahlung)" : "") : "Zahlungsbitte"}${m.status !== "gesendet" ? " " + badge("err", "Fehler") : ""}`)).join("");
  const hv = (d.hand_verlauf || []).map(h => ofcSpVz(`${esc(zeit(h.ts))}${h.name ? " · " + esc(h.name) : ""}`, `Karte ${esc(h.ticketnr.split("-")[1] || h.ticketnr)}`,
      `${h.bezahlt ? "bezahlt (" + esc(OFC_BEZ_ART[h.art] || h.art) + ")" : h.nicht_bezahlt ? "nicht bezahlt" : "zurückgenommen"}${h.notiz ? " – " + esc(h.notiz) : ""}`)).join("");
  const uev = (d.uebertragungen || []).map(u => ofcSpVz(esc(zeit(u.ts)), `Karte ${esc(u.ticketnr.split("-")[1] || u.ticketnr)}`,
      `${esc(u.von_name || u.von_nummer)} → ${esc(u.an_name || u.an_nummer)}${u.bezahlt ? " (bezahlt, privat)" : ""}${u.grund ? " – " + esc(u.grund) : ""}`)).join("");
  const zv = (d.zahlung_verlauf || []).map(v => ofcSpVz(esc(zeit(v.ts)), esc(cent2eur(v.betrag_cent)), `${esc(v.aktion)}${v.grund ? " – " + esc(v.grund) : ""}`)).join("");
  const spt = kn.kennung ? (kn.kennung.startsWith("P") ? "Pokal " + kn.kennung.slice(1) + ". Runde" : kn.kennung.startsWith("S") ? "Sonstiges Spiel " + kn.kennung.slice(1) : kn.kennung + ". Spieltag") : "";
  openModal(`⚽ ${s.spiel}`, `<div class="v2-sp">
    <div class="v2-sp-kopf"><div class="v2-sp-titel"><h2>${esc(s.spiel)}</h2>
      <div class="v2-sub">${[s.spieltag ? datumDe(s.spieltag) + (s.uhrzeit ? ", " + s.uhrzeit : "") : "", s.ort, s.wettbewerb, s.heimspiel === true ? "Heimspiel" : s.heimspiel === false ? "Auswärtsspiel" : ""].filter(Boolean).map(esc).join(" · ")}
        · ${spt ? `<b>${esc(spt)}</b> (Verwendungszweck ${esc(kn.kennung)}-&lt;Nr&gt;, ${kn.quelle === "hand" ? "von dir" : "aus dem Spielplan"})` : `<span class="v2-badge warn">Spieltag fehlt</span>`}
        <button class="v2-btn sm" data-act="ofc-spieltag" data-id="${esc(sid)}" data-val="${esc(kn.quelle === "hand" ? kn.kennung : "")}" aria-label="Spieltag ändern" title="Spieltag ändern">✏️</button>
        · Ordner „${esc(s.pfad)}“</div></div>
      <div class="v2-sp-aktionen">${zb && zb.ok && zb.bereit ? `<button class="v2-btn sm pri" data-act="ofc-zb-alle" data-id="${esc(sid)}">✉️ Zahlungsbitten an alle bereiten (${zb.bereit})</button>` : ""}
        ${s.abgeschlossen ? `<button class="v2-btn sm" data-act="ofc-abschluss" data-id="${esc(sid)}" data-val="1">↩︎ Wieder öffnen</button>` : `<button class="v2-btn sm" data-act="ofc-abschluss" data-id="${esc(sid)}" data-val="">✅ Abschließen</button>`}
        <button class="v2-btn sm" data-act="ofc-verwerfen" data-id="${esc(sid)}">🗑 Verwerfen</button></div></div>
    <div class="v2-sp-kpis">${kpi("Karten vergeben", `${vergeben} von ${alle}`, pct(vergeben, alle))}${kpi("Bezahlt", `${bez} von ${alle}`, pct(bez, alle))}${kpi("Tickets gesendet", `${gesTk.size} von ${alle}`, pct(gesTk.size, alle))}${kpi("Noch offen", esc(cent2eur(offenCent)), pct(offenCent, summe), "var(--v2-amber)")}</div>
    <div class="v2-sp-hinweise">${d.hinweise.map(h => badge("warn", h)).join("")}${tv && tv.ok ? (tv.auto ? badge("ok", "⚡ Automatik an – sendet nach Zahlung") : badge("neutral", "Automatik aus – Tickets per Knopf")) : ""}</div>
    <div class="v2-sp-raster"><div class="v2-sp-haupt">
      <div class="v2-card"><h3>👥 Personen <small class="v2-sub">Zahlungsbitte und Ticketversand zusammen</small>
        <span class="v2-sp-filter">${[["alle", "Alle"], ["offen", "Offen"], ["bereit", "Bereit"]].map(([k, l]) => `<button class="v2-btn sm${OFC_SP_FILTER === k ? " an" : ""}" data-act="ofc-sp-filter" data-val="${k}">${l}</button>`).join("")}</span></h3>
        ${pz ? `<table class="v2-table v2-sp-tab"><colgroup><col><col style="width:56px"><col style="width:84px"><col style="width:84px"><col style="width:128px"><col style="width:120px"><col style="width:128px"><col style="width:336px"></colgroup>
          <thead><tr><th>Person</th><th class="r">Karten</th><th class="r">Betrag</th><th>Zweck</th><th>Zahlung</th><th>Zahlungsbitte</th><th>Ticket</th><th></th></tr></thead><tbody id="v2-sp-personen">${pz}</tbody></table>`
          : emptyRow("Noch keine Karten mit Person – bei ✏️ Person ein Mitglied wählen.")}</div>
      <div class="v2-card"><h3>🎟 Karten (${alle})</h3>
        <table class="v2-table v2-sp-tab"><colgroup><col style="width:52px"><col><col style="width:196px"><col style="width:84px"><col style="width:156px"><col style="width:100px"><col style="width:316px"></colgroup>
          <thead><tr><th>Nr</th><th>Person</th><th>Platz</th><th class="r">Preis</th><th>Zahlung</th><th>Ticket</th><th></th></tr></thead><tbody>${kz}</tbody></table></div>
    </div><div class="v2-sp-seite">
      <div class="v2-card"><h3>🧾 Rechnung</h3>${rg}</div>
      <div class="v2-card"><h3>💳 Eigene Zahlung <button class="v2-btn sm" data-act="ofc-zh-neu" data-id="${esc(sid)}">✏️ Von Hand</button></h3>${zahl}
        ${(d.zahlungen || []).length ? `<div class="v2-kv"><span>Bezahlt / Rechnung</span><b>${esc(cent2eur(d.bezahlt_cent))} / ${esc(cent2eur((s.rechnungen || []).reduce((a, r) => a + (r.summe_cent || 0), 0)))}</b></div>` : ""}
        ${zv ? `<div class="v2-sp-unter">Verlauf</div>${zv}` : ""}</div>
      ${hv ? `<div class="v2-card"><h3>🖐 Von Hand geändert</h3>${hv}</div>` : ""}
      ${uev ? `<div class="v2-card"><h3>🔁 Übertragen</h3>${uev}</div>` : ""}
      <div class="v2-card"><h3>📜 Mails</h3>${mails || emptyRow("Noch keine Mails zu diesem Spiel.")}</div>
    </div></div></div>`, true);
  ofcSpFilter(OFC_SP_FILTER);
}
/* OFC_PORTAL MP1a: Schnellweg „＋ Begleitkarte“ -- freie Karte des Spiels fuer eine andere Person ueber diesen Besteller */
function ofcBegleitNeu(nummer) {
  if (!OFC_SP) return;
  const frei = OFC_SP.tickets.filter(t => !t.mitglied), sid = OFC_SP.spiel.id;
  const name = (((OFC_SP._namen || {})[nummer]) || "");
  openModal("🎟 Begleitkarte", `<div class="v2-sub">${esc(OFC_SP.spiel.spiel)} · bestellt, bezahlt und zugestellt über ${nummer.startsWith("G") ? "Person " : "Nr. "}${esc(nummer)}${name ? " – " + esc(name) : ""}. Eine Zahlungsbitte und eine Ticketmail für alle Karten.</div>
    <div class="v2-sp-unter">Freie Karte</div>
    <div class="v2-ofc-wahl-liste">${frei.map((t, i) => `<label class="v2-ofc-check"><input type="radio" name="ofc-bg-karte" value="${esc(t.ticketnr)}"${i === 0 ? " checked" : ""}>
      <span>Karte ${esc(t.ticketnr.split("-")[1] || t.ticketnr)}${[t.block ? " · Block " + t.block : "", t.reihe && t.reihe !== "-" ? " · Reihe " + t.reihe : "", t.sitz && t.sitz !== "-" ? " · Sitz " + t.sitz : ""].map(esc).join("")}${t.name ? " · jetzt „" + esc(t.name) + "“" : ""}</span></label>`).join("") || emptyRow("Keine freie Karte in diesem Spiel.")}</div>
    <div class="v2-ofc-person">
      <label class="v2-feld"><small>Vorname der Begleitperson</small><input id="ofc-bg-vn" class="v2-inp" autocomplete="off"></label>
      <label class="v2-feld"><small>Nachname</small><input id="ofc-bg-nn" class="v2-inp" autocomplete="off"></label></div>
    <div class="v2-card-actions">${frei.length ? `<button class="v2-btn pri" data-act="ofc-begleit-ok" data-id="${esc(nummer)}">Speichern</button>` : ""}
      <button class="v2-btn" data-act="ofc-spiel" data-id="${esc(sid)}">← Zurück</button></div><div class="v2-msg" id="ofc-bg-msg"></div>`);
}
async function ofcBegleitOk(el) {
  const m = $("#ofc-bg-msg"), nr = (document.querySelector('input[name="ofc-bg-karte"]:checked') || {}).value || "";
  const name = `${($("#ofc-bg-vn").value || "").trim()} ${($("#ofc-bg-nn").value || "").trim()}`.trim();
  if (!nr) { m.className = "v2-msg err"; m.textContent = "Bitte eine Karte wählen."; return; }
  if (!name) { m.className = "v2-msg err"; m.textContent = "Bitte den Namen der Begleitperson eintragen."; return; }
  el.disabled = true; m.className = "v2-msg"; m.textContent = "Speichere …";
  const r = await jpost(`/api/ofc/ticket/${encodeURIComponent(nr)}/name`, { bestaetigt: true, name, mitglied: el.dataset.id, inhaber: { begleit: true, ref: "" } });
  el.disabled = false;
  if (!r || r.ok === false) { m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Fehler."; return; }
  OFC_NAMEN = null; await ofcSpiel(OFC_SP.spiel.id);
}
/* OFC_PORTAL MP1: Ticket an eine andere Person uebertragen (nur in unserem System, E8). Bezahlt bleibt bezahlt (privat neu -> alt),
   unbezahlt wird fuer die neue Person offen (E7), Teilzahlung nur nach Rueckfrage; Pflicht-Grund, Vorschau vor dem Speichern. */
let OFC_UE = null, _ofcUeTimer = null;
async function ofcUe(nr, zurueck) {
  const tk = OFC_SP && OFC_SP.tickets.find(x => x.ticketnr === nr); if (!tk) return;
  if (!OFC_NAMEN) { const r = await jget("/api/ofc/namen"); OFC_NAMEN = (r && r.namen) || []; OFC_PERSONEN = (r && r.personen) || []; OFC_EXTERN = (r && r.extern) || []; OFC_UEBER = (r && r.bestellt_ueber) || {}; }
  const ue = tk.uebertragungen || [], letzte = ue[ue.length - 1];
  OFC_UE = zurueck && letzte ? letzte.von_nummer : null;
  const opt = [...OFC_PERSONEN.map(ofcPersonText), ...OFC_EXTERN.map(ofcExternText)];
  const bisher = ofcPersonName(tk.mitglied) || tk.name || "";
  openModal(`🔁 Ticket ${tk.ticketnr} übertragen`, `<div class="v2-sub">${esc(OFC_SP.spiel.spiel)}${tk.block ? " · Block " + esc(tk.block) : ""}${tk.reihe && tk.reihe !== "-" ? " · Reihe " + esc(tk.reihe) : ""}${tk.sitz && tk.sitz !== "-" ? " · Sitz " + esc(tk.sitz) : ""}</div>
    <div class="v2-kv v2-ofc-feld" style="margin-top:8px"><span>Bisher</span><b class="v2-umbruch">${esc(bisher || "–")} (${tk.mitglied.startsWith("G") ? esc(tk.mitglied) + ", extern" : "Nr. " + esc(tk.mitglied)})${tk.begleit ? " · Begleitkarte" : ""}</b></div>
    <label class="v2-feld" style="margin-top:8px"><small>Neue Person: Mitglied oder bekannte Person suchen</small>
      <input id="ofc-ue-such" class="v2-inp" style="width:100%;box-sizing:border-box" list="ofc-ue-dl" autocomplete="off" placeholder="Name oder Nummer tippen und auswählen"></label>
    <datalist id="ofc-ue-dl">${opt.map(n => `<option value="${esc(n)}">`).join("")}</datalist>
    <div id="ofc-ue-wahl" style="margin:6px 0"></div>
    <details id="ofc-ue-neu"><summary class="v2-sub">Neue externe Person (nicht in der Liste)</summary>
      <div class="v2-ofc-person">
        <label class="v2-feld"><small>Vorname</small><input id="ofc-ue-vn" class="v2-inp" autocomplete="off"></label>
        <label class="v2-feld"><small>Nachname</small><input id="ofc-ue-nn" class="v2-inp" autocomplete="off"></label>
        <label class="v2-feld ofc-voll"><small>E-Mail (für Zahlungsbitte und Tickets)</small><input id="ofc-ue-mail" class="v2-inp" type="email" autocomplete="off"></label></div></details>
    <label class="v2-feld" style="margin-top:8px"><small>Grund (Pflicht)</small><input id="ofc-ue-grund" class="v2-inp" style="width:100%;box-sizing:border-box" autocomplete="off" maxlength="200" placeholder="z. B. kann nicht, Karte geht an …"${zurueck ? ` value="Zurück – falsche Person"` : ""}></label>
    <div id="ofc-ue-vs" class="v2-ofc-vorschau"></div>
    <label class="v2-ofc-check" id="ofc-ue-teil-zeile" hidden><input type="checkbox" id="ofc-ue-teil"><span>Teilzahlung ist bekannt – trotzdem übertragen (der bezahlte Teil bleibt am Ticket, die neue Person zahlt den Rest).</span></label>
    <div class="v2-card-actions"><button class="v2-btn pri" id="ofc-ue-ok" data-act="ofc-ue-ok" data-id="${esc(nr)}" disabled>🔁 Übertragen</button>
      <button class="v2-btn" data-act="ofc-name" data-id="${esc(nr)}">← Zurück</button></div>
    <div class="v2-sub">Umgeschrieben wird nur bei uns (Name, Ticket-Datei, Zahlungsbitte, Ticketversand) – nicht bei Eventim oder dem HSV. Es geht keine Mail raus; die Tickets an die neue Person gehen per Knopf oder bei bezahlten Karten automatisch.</div>
    ${ue.length ? `<div class="v2-sp-unter" style="margin-top:10px">Bisherige Übertragungen</div>${ue.slice().reverse().map(u => `<div class="v2-kv v2-ofc-feld"><span>${esc(zeit(u.ts))}</span><b class="v2-umbruch">${esc(u.von_name || u.von_nummer)} → ${esc(u.an_name || u.an_nummer)} – ${esc(u.grund || "")}</b></div>`).join("")}` : ""}
    <div class="v2-msg" id="ofc-ue-msg"></div>`);
  const neu = () => { clearTimeout(_ofcUeTimer); _ofcUeTimer = setTimeout(() => ofcUeVorschau(nr), 250); };
  $("#ofc-ue-such").addEventListener("input", (ev) => {
    const w = ev.target.value.trim();
    const m = OFC_PERSONEN.find(p => ofcPersonText(p) === w), e = OFC_EXTERN.find(p => ofcExternText(p) === w);
    if (!m && !e) return;
    OFC_UE = m ? m.nummer : e.id; ev.target.value = ""; $("#ofc-ue-neu").open = false; neu();
  });
  ["#ofc-ue-vn", "#ofc-ue-nn", "#ofc-ue-mail"].forEach(x => $(x).addEventListener("input", () => { if (($(x).value || "").trim()) OFC_UE = null; neu(); }));
  $("#ofc-ue-grund").addEventListener("input", neu); $("#ofc-ue-teil").addEventListener("change", neu);
  ofcUeVorschau(nr);
}
function ofcUeExtern() {
  const vn = ($("#ofc-ue-vn").value || "").trim(), nn = ($("#ofc-ue-nn").value || "").trim(), email = ($("#ofc-ue-mail").value || "").trim();
  return !OFC_UE && (vn || nn) ? { vorname: vn, nachname: nn, email } : null;
}
async function ofcUeVorschau(nr) {
  const el = $("#ofc-ue-vs"), ok = $("#ofc-ue-ok"); if (!el) return;
  const tk = OFC_SP.tickets.find(x => x.ticketnr === nr), ex = ofcUeExtern(), grund = ($("#ofc-ue-grund").value || "").trim();
  const wahl = $("#ofc-ue-wahl");
  wahl.innerHTML = OFC_UE ? `<span class="v2-badge ok">👤 ${esc(ofcPersonName(OFC_UE) || OFC_UE)} (${OFC_UE.startsWith("G") ? esc(OFC_UE) + ", extern" : "Nr. " + esc(OFC_UE)})</span> <button class="v2-btn sm" data-act="ofc-ue-weg" data-id="${esc(nr)}" aria-label="Auswahl lösen">✕</button>`
    : ex ? `<span class="v2-badge neutral">👤 neue externe Person: ${esc(`${ex.vorname} ${ex.nachname}`.trim())}</span>` : `<span class="v2-sub">Noch keine neue Person gewählt.</span>`;
  let v = null;
  if (OFC_UE) v = await jget(`/api/ofc/ticket/${encodeURIComponent(nr)}/uebertragen/vorschau?an=${encodeURIComponent(OFC_UE)}`);
  else if (ex) { const n = `${ex.vorname} ${ex.nachname}`.trim(), teil = !tk.bezahlt && (tk.bezahlt_cent || 0) > 0;
    v = { ok: true, an_name: n, name_alt: tk.name || "", name_neu: n, teil_cent: teil ? tk.bezahlt_cent : 0, bezahlt: !!tk.bezahlt,
          folge: tk.bezahlt ? `Bleibt bezahlt – ${n} zahlt privat an ${ofcPersonName(tk.mitglied) || tk.name || "die bisherige Person"}. Kasse und PayPal unverändert.`
            : teil ? `Teilzahlung (${cent2eur(tk.bezahlt_cent)}) vorhanden – sie bleibt am Ticket, ${n} soll den Rest zahlen. Nur nach Rückfrage.`
            : `Nicht bezahlt – das Ticket ist dann für ${n} offen (neue Nummer „G…“).` }; }
  if (!$("#ofc-ue-vs")) return;
  if (!v) { el.innerHTML = ""; ok.disabled = true; return; }
  if (!v.ok) { el.innerHTML = `<div class="v2-msg err">${esc(v.hinweis || "Fehler.")}</div>`; ok.disabled = true; $("#ofc-ue-teil-zeile").hidden = true; return; }
  const zeile = (l, a, b) => `<div class="v2-kv v2-ofc-feld"><span>${l}</span><b class="v2-umbruch">${a === b ? esc(a || "–") : `<s class="v2-sub">${esc(a || "–")}</s><br>→ ${esc(b || "–")}`}</b></div>`;
  el.innerHTML = zeile("Name auf dem Ticket", v.name_alt || "ohne Namen", v.name_neu) + (v.datei_alt ? zeile("Datei auf der NAS", v.datei_alt, v.datei_neu) : "")
    + (v.begleit_aufheben ? `<div class="v2-sub">Die Begleitkarte wird aufgehoben – die neue Person bekommt Zahlungsbitte und Tickets selbst.</div>` : "")
    + `<div class="v2-msg ${v.bezahlt ? "ok" : ""}">${v.bezahlt ? "✅ " : "💶 "}${esc(v.folge)}</div>`;
  $("#ofc-ue-teil-zeile").hidden = !v.teil_cent;
  ok.disabled = grund.length < 3 || (v.teil_cent && !$("#ofc-ue-teil").checked);
  ok.title = grund.length < 3 ? "Bitte einen Grund angeben (mindestens 3 Zeichen)." : "";
}
async function ofcUeOk(el) {
  const nr = el.dataset.id, m = $("#ofc-ue-msg"), ex = ofcUeExtern();
  if (!OFC_UE && !ex) return;
  const wer = OFC_UE ? (ofcPersonName(OFC_UE) || OFC_UE) : `${ex.vorname} ${ex.nachname}`.trim();
  if (!confirm(`Ticket ${nr} an ${wer} übertragen?`)) return;
  el.disabled = true; m.className = "v2-msg"; m.textContent = "Übertrage …";
  const body = { bestaetigt: true, grund: ($("#ofc-ue-grund").value || "").trim(), teil_ok: !!$("#ofc-ue-teil").checked, ...(OFC_UE ? { an: OFC_UE } : { extern: ex }) };
  const r = await jpost(`/api/ofc/ticket/${encodeURIComponent(nr)}/uebertragen`, body);
  el.disabled = false;
  if (!r || r.ok === false) { m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Fehler."; if (r && r.rueckfrage === "teilzahlung") $("#ofc-ue-teil-zeile").hidden = false; return; }
  OFC_NAMEN = null; await ofcSpiel(OFC_SP.spiel.id);
  if (AKTIV === "ofc" && !OFC_M_AKTIV) renderOfc();
}
function ofcSpFilter(k) {
  OFC_SP_FILTER = k;
  document.querySelectorAll("#v2-sp-personen tr").forEach(tr => { tr.hidden = k !== "alle" && tr.dataset.filter !== k; });
  document.querySelectorAll('[data-act="ofc-sp-filter"]').forEach(b => b.classList.toggle("an", b.dataset.val === k));
}
/* OFC_TICKETVERSAND TV4: Tickets nach Zahlung senden (PDF-Anhang + Wallet-Links), automatisch nur eindeutige Fälle */
const OFC_TV_STATUS = { bereit: ["warn", "bereit"], gesendet: ["ok", "gesendet"], gesperrt: ["neutral", "fehlt etwas"] };
async function ofcTv(sid) {
  const p = await jget(`/api/ofc/spiel/${encodeURIComponent(sid)}/ticketversand`), el = $("#ofc-tv"); if (!el) return;
  if (!p || !p.ok) { el.innerHTML = emptyRow((p && p.hinweis) || "Nicht erreichbar."); return; }
  el.innerHTML = `<div class="v2-sub" style="margin-bottom:6px">${p.auto ? "🤖 Automatik an: Nach einer PayPal-Zahlung mit passendem Verwendungszweck schickt LUNA die Tickets selbst." : "Automatik aus – Tickets per Knopf senden (einschalten nach der Abnahme)."}</div>`
    + (p.gruppen.map(g => `<div class="v2-list-row"><div class="grow"><b class="v2-umbruch">${esc(g.name || "Person")}</b> <span class="v2-badge neutral">${g.extern ? "extern " + esc(g.nummer) : "Nr. " + esc(g.nummer)}</span>
        <small>${[`${g.tickets.length} Karte(n)`, g.unbezahlt ? `${g.unbezahlt} unbezahlt` : "alle bezahlt", g.tickets.every(x => x.wallet) ? "📱 Wallet ok" : "📱 Wallet fehlt", g.adresse_maskiert, g.gesendet_am ? "gesendet " + zeit(g.gesendet_am) : "", g.hinweis].filter(Boolean).map(esc).join(" · ")}</small></div>
      <div class="v2-ofc-knoepfe">${g.vor_zahlung && g.status === "bereit" ? `<span class="v2-badge warn">vor Zahlung</span>` : `<span class="v2-badge ${OFC_TV_STATUS[g.status][0]}">${OFC_TV_STATUS[g.status][1]}</span>`}
        ${g.status !== "gesperrt" ? `<button class="v2-btn sm" data-act="ofc-tv-vs" data-id="${esc(sid)}" data-val="${esc(g.nummer)}">${g.vor_zahlung && g.status === "bereit" ? "🎟 Vor Zahlung senden" : "👁 Mail"}</button>` : ""}</div></div>`).join("")
      || emptyRow("Noch keine Karten mit Person."));
}
async function ofcTvVorschau(sid, nummer) {
  const v = await jget(`/api/ofc/spiel/${encodeURIComponent(sid)}/ticketversand?nummer=${encodeURIComponent(nummer)}`);
  if (!v || !v.ok) return alert((v && v.hinweis) || "Nicht erreichbar.");
  const g = v.gruppe, schon = g.status === "gesendet";
  openModal("🎟 Tickets senden", `<div class="v2-kv v2-ofc-feld"><span>An</span><b>${esc(g.name)} · ${esc(g.adresse_maskiert)}</b></div>
    <div class="v2-kv v2-ofc-feld"><span>Betreff</span><b class="v2-umbruch">${esc(v.betreff)}</b></div>
    <div class="v2-kv v2-ofc-feld"><span>Anhänge</span><b class="v2-umbruch">${v.anhaenge.length ? v.anhaenge.map(esc).join("<br>") : "–"}</b></div>
    <pre class="v2-ofc-mail">${esc(v.text)}</pre>
    ${schon ? `<div class="v2-msg">Schon gesendet am ${esc(zeit(g.gesendet_am))}.</div>` : ""}
    ${g.vor_zahlung ? `<div class="v2-msg err">Die Zahlung ist noch nicht abgehakt (${esc(String(g.unbezahlt))} Karte(n) offen${g.offen_cent ? ", " + esc(cent2eur(g.offen_cent)) : ""}). Senden nur mit Kommentar – die Mail enthält dann den Zahlungshinweis statt eines Danks.</div>
      <label class="v2-feld"><small>Kommentar (Pflicht)</small><input id="ofc-tv-kommentar" class="v2-inp" autocomplete="off" maxlength="300" placeholder="z. B. zahlt bar am Stadion"></label>` : ""}
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-tv-senden" data-id="${esc(sid)}" data-val="${esc(nummer)}" data-erneut="${schon ? "1" : ""}">${schon ? "Erneut senden" : "Senden"}</button>
      <button class="v2-btn" data-act="ofc-tv-test" data-id="${esc(sid)}" data-val="${esc(nummer)}">Testmail an moin@</button>
      <button class="v2-btn" data-act="ofc-spiel" data-id="${esc(sid)}">← Zurück</button></div><div class="v2-msg" id="ofc-tv-msg"></div>`);
}
async function ofcTvSenden(el, test) {
  const sid = el.dataset.id, nummer = el.dataset.val, erneut = !!el.dataset.erneut;
  const ki = $("#ofc-tv-kommentar"), kommentar = ki ? ki.value.trim() : "", m = $("#ofc-tv-msg");
  if (ki && !test && kommentar.length < 3) { m.className = "v2-msg err"; m.textContent = "Bitte einen Kommentar angeben (mindestens 3 Zeichen)."; return; }
  if (!test && !confirm(`Tickets jetzt an ${nummer.startsWith("G") ? "Person " : "Mitglied "}${nummer} senden?${ki ? "\n\nDie Zahlung ist noch nicht abgehakt." : ""}`)) return;
  el.disabled = true; m.className = "v2-msg"; m.textContent = "Sende …";
  const r = await jpost(`/api/ofc/spiel/${encodeURIComponent(sid)}/tickets_senden`, { bestaetigt: true, nummer, test, erneut, kommentar });
  el.disabled = false;
  if (!r || !r.ok) { m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Fehler."; return; }
  m.className = "v2-msg ok"; m.textContent = `${test ? "Testmail" : "Tickets"} an ${r.an} gesendet (${r.karten} Karte(n), ${r.anhaenge} PDF).`;
}
/* OFC_TICKETVERSAND TV3c: Karten von Hand als bezahlt markieren (Bar, Überweisung …) – Kasse (PayPal) bleibt unberührt */
const OFC_BEZ_ART = { bar: "Bar", ueberweisung: "Überweisung", paypal: "PayPal", sonstiges: "Sonstiges" };
function ofcBez(ids) {
  const nrn = String(ids || "").split(",").filter(Boolean); if (!nrn.length || !OFC_SP) return;
  const heute = new Date().toISOString().slice(0, 10);
  openModal("💶 Als bezahlt markieren", `<div class="v2-sub">${nrn.length === 1 ? "Karte " + esc(nrn[0]) : nrn.length + " Karten"} · ${esc(OFC_SP.spiel.spiel)}</div>
    <label class="v2-feld" style="margin-top:10px"><small>Zahlart</small><select id="ofc-bez-art" class="v2-inp">${Object.entries(OFC_BEZ_ART).map(([k, l]) => `<option value="${k}">${esc(l)}</option>`).join("")}</select></label>
    <label class="v2-feld"><small>Datum</small><input id="ofc-bez-datum" class="v2-inp" type="date" value="${heute}"></label>
    <label class="v2-feld"><small>Grund (Pflicht)</small><input id="ofc-bez-notiz" class="v2-inp" autocomplete="off" maxlength="200" placeholder="z. B. bar am Stadion"></label>
    <div class="v2-sub">Die Karte zählt dann überall als bezahlt (keine Zahlungsbitte mehr, nichts offen beim Mitglied). Bar und Überweisung kommen nicht in die Kasse – die Kasse ist das PayPal-Konto.</div>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-bez-ok" data-id="${esc(nrn.join(","))}">Als bezahlt markieren</button>
      <button class="v2-btn" data-act="ofc-spiel" data-id="${esc(OFC_SP.spiel.id)}">← Zurück</button></div><div class="v2-msg" id="ofc-bez-msg"></div>`);
}
/* TV6 (CEO 2026-11-28): der Bezahlt-Stand ist selbst der Knopf – Klick öffnet „Status ändern“ (bezahlt / nicht bezahlt /
   zurück zu LUNA), immer mit Grund. Keine eigenen Knöpfe mehr in der Zeile. */
function ofcBezKnopf(t) {
  const h = t.hand || {}, nr = esc(t.ticketnr);
  const [cls, txt] = t.bezahlt ? ["ok", "bezahlt" + (h.bezahlt ? " (" + (OFC_BEZ_ART[h.art] || "von Hand") + ")" : "")]
    : h.nicht_bezahlt ? ["warn", "nicht bezahlt (von Hand)"] : t.bezahlt_cent ? ["warn", "teilweise " + cent2eur(t.bezahlt_cent)] : ["neutral", "offen"];
  const tip = (h.notiz ? "Grund: " + h.notiz + " · " : "") + "Klicken, um den Status zu ändern";
  return `<button type="button" class="v2-badge ${cls} v2-badge-knopf" data-act="ofc-bez-status" data-id="${nr}" title="${esc(tip)}" aria-label="Status ${esc(txt)} – ändern">${esc(txt)} ▾</button>`;
}
function ofcBezStatus(nr) {
  const t = ((OFC_SP && OFC_SP.tickets) || []).find(x => x.ticketnr === nr); if (!t) return;
  const h = t.hand || {}, heute = new Date().toISOString().slice(0, 10);
  const ziele = [!t.bezahlt ? ["bezahlt", "💶 Bezahlt (Bar, Überweisung …)"] : null, t.bezahlt ? ["nicht", "❌ Nicht bezahlt"] : null,
    h.bezahlt || h.nicht_bezahlt ? ["zurueck", "↩︎ Markierung zurücknehmen – LUNA entscheidet wieder nach den Zahlungen"] : null].filter(Boolean);
  const jetzt = t.bezahlt ? "bezahlt" + (h.bezahlt ? " (von Hand, " + (OFC_BEZ_ART[h.art] || h.art) + ")" : " (PayPal)") : h.nicht_bezahlt ? "nicht bezahlt (von Hand)" : "offen";
  openModal("Status ändern", `<div class="v2-sub">Karte ${esc(nr.split("-")[1] || nr)}${t.name ? " · " + esc(t.name) : ""} · ${esc(OFC_SP.spiel.spiel)}</div>
    <div class="v2-kv v2-ofc-feld"><span>Aktuell</span><b>${esc(jetzt)}${h.notiz ? " – " + esc(h.notiz) : ""}</b></div>
    ${t.paypal_zugeordnet ? `<div class="v2-sub">Eine PayPal-Zahlung ist zugeordnet, zählt aber wegen „nicht bezahlt“ nicht.</div>` : ""}
    <div style="margin:10px 0 12px">${ziele.map(([k, l], i) => `<label class="v2-feld" style="flex-direction:row;align-items:center;gap:8px"><input type="radio" name="ofc-bez-ziel" value="${k}" ${i === 0 ? "checked" : ""}> <span>${esc(l)}</span></label>`).join("")}</div>
    <div id="ofc-bez-felder"><label class="v2-feld"><small>Zahlart</small><select id="ofc-bez-art" class="v2-inp">${Object.entries(OFC_BEZ_ART).map(([k, l]) => `<option value="${k}">${esc(l)}</option>`).join("")}</select></label>
      <label class="v2-feld"><small>Datum</small><input id="ofc-bez-datum" class="v2-inp" type="date" value="${heute}"></label></div>
    <label class="v2-feld"><small>Grund (Pflicht)</small><input id="ofc-bez-notiz" class="v2-inp" autocomplete="off" maxlength="200"></label>
    <div class="v2-sub" id="ofc-bez-hinweis"></div>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-bez-status-ok" data-id="${esc(nr)}">Speichern</button>
      <button class="v2-btn" data-act="ofc-spiel" data-id="${esc(OFC_SP.spiel.id)}">← Zurück</button></div><div class="v2-msg" id="ofc-bez-msg"></div>`);
  const HINW = { bezahlt: ["z. B. bar am Stadion", "Die Karte zählt dann überall als bezahlt. Bar und Überweisung kommen nicht in die Kasse – die Kasse ist das PayPal-Konto."],
    nicht: ["z. B. PayPal-Zahlung zurückgebucht", "Die Karte gilt dann als offen – auch wenn LUNA eine PayPal-Zahlung zugeordnet hat (Zuordnung und Kasse bleiben). Zahlungsbitte wieder möglich, die Automatik sendet keine Tickets."],
    zurueck: ["z. B. versehentlich markiert", "LUNA entscheidet dann wieder allein nach den zugeordneten Zahlungen."] };
  const anpassen = () => { const z = (document.querySelector('input[name="ofc-bez-ziel"]:checked') || {}).value || "bezahlt";
    $("#ofc-bez-felder").style.display = z === "bezahlt" ? "" : "none"; $("#ofc-bez-notiz").placeholder = HINW[z][0]; $("#ofc-bez-hinweis").textContent = HINW[z][1]; };
  document.querySelectorAll('input[name="ofc-bez-ziel"]').forEach(r => r.addEventListener("change", anpassen)); anpassen();
}
async function ofcBezSenden(ids, bezahlt, nicht) {
  const nrn = String(ids || "").split(",").filter(Boolean);
  const notiz = ($("#ofc-bez-notiz") || {}).value || "";
  if (notiz.trim().length < 3) { const m = $("#ofc-bez-msg"); if (m) { m.className = "v2-msg err"; m.textContent = "Bitte einen Grund angeben (mindestens 3 Zeichen)."; } return; }
  const body = bezahlt ? { bestaetigt: true, tickets: nrn, bezahlt: true, art: $("#ofc-bez-art").value, datum: $("#ofc-bez-datum").value, notiz }
    : { bestaetigt: true, tickets: nrn, bezahlt: false, nicht: !!nicht, notiz };
  const r = await jpost("/api/ofc/tickets/bezahlt", body);
  if (!r || r.ok === false) { const m = $("#ofc-bez-msg"); if (m) { m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Fehler."; } else alert((r && r.hinweis) || "Fehler."); return; }
  await ofcSpiel(OFC_SP.spiel.id);
  if (AKTIV === "ofc" && !OFC_M_AKTIV) renderOfc();
}
/* E1/E2: eigene Zahlung von Hand (privat/bar ausgelegt oder vom Fanclub-Konto) und Erstattung der Auslage */
const OFC_WEGE = { privat: "Privat ausgelegt (Konto/PayPal)", bar: "Bar ausgelegt", fanclub: "Vom Fanclub-Konto" };
function ofcZhZeile(z) {
  const a = z.auslage;
  const badge = a ? (a.erstattet ? `<span class="v2-badge ok">erstattet</span>` : `<span class="v2-badge warn">Auslage offen</span>`) : "";
  return `<div class="v2-kv v2-ofc-feld"><span class="v2-umbruch">🖐 ${esc(datumDe(z.datum))} · ${esc(z.weg_text || "")}${z.notiz ? " – " + esc(z.notiz) : ""} ${badge}</span>
    <b>${esc(cent2eur(z.betrag_cent))} <button class="v2-btn sm" data-act="ofc-zh-edit" data-id="${esc(z.id)}" aria-label="Eigene Zahlung ändern">✏️</button></b></div>`;
}
function ofcZhDialog(sid, zid) {
  const z = zid ? ((OFC_SP && OFC_SP.zahlungen) || []).find(x => x.id === zid) : null; if (zid && !z) return;
  const sp = OFC_SP.spiel, rg = (sp.rechnungen || []).reduce((a, r) => a + (r.summe_cent || 0), 0);
  const w = z ? z.weg : "privat", dat = z ? z.datum : new Date().toISOString().slice(0, 10);
  const betr = z ? z.betrag_cent : Math.max(rg - (OFC_SP.bezahlt_cent || 0), 0);
  const a = z && z.auslage;
  openModal(z ? "Eigene Zahlung ändern" : "Eigene Zahlung von Hand", `<div class="v2-sub">${esc(sp.spiel)}${rg ? " · Rechnung " + esc(cent2eur(rg)) : ""}</div>
    ${z ? `<div style="margin:10px 0"><label class="v2-feld" style="flex-direction:row;align-items:center;gap:8px"><input type="radio" name="ofc-zh-ziel" value="aendern" checked> <span>✏️ Ändern</span></label>
      <label class="v2-feld" style="flex-direction:row;align-items:center;gap:8px"><input type="radio" name="ofc-zh-ziel" value="zurueck"> <span>↩︎ Zurücknehmen (bleibt im Verlauf)</span></label></div>` : ""}
    <div id="ofc-zh-felder"><label class="v2-feld"><small>Wie bezahlt</small><select id="ofc-zh-weg" class="v2-inp">${Object.entries(OFC_WEGE).map(([k, l]) => `<option value="${k}" ${k === w ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></label>
      <label class="v2-feld"><small>Datum</small><input id="ofc-zh-datum" class="v2-inp" type="date" value="${esc(dat)}"></label>
      <label class="v2-feld"><small>Betrag (€)</small><input id="ofc-zh-betrag" class="v2-inp" inputmode="decimal" autocomplete="off" value="${betr ? esc((betr / 100).toFixed(2).replace(".", ",")) : ""}"></label>
      <label class="v2-feld"><small>Text (Pflicht)</small><input id="ofc-zh-notiz" class="v2-inp" autocomplete="off" maxlength="200" placeholder="z. B. privat per PayPal, Abbuchung Comdirect" value="${esc(z ? z.notiz || "" : "")}"></label></div>
    ${z ? `<label class="v2-feld"><small>Grund der Änderung (Pflicht)</small><input id="ofc-zh-grund" class="v2-inp" autocomplete="off" maxlength="200"></label>` : ""}
    <div class="v2-sub" id="ofc-zh-hinweis"></div>
    ${a ? `<div class="v2-kv v2-ofc-feld"><span>Erstattung an dich</span><b class="v2-umbruch">${a.erstattet ? "erstattet am " + esc(datumDe(a.erstattung.datum)) + " · " + esc(cent2eur(-a.erstattung.betrag_cent)) : "noch offen"}
      <button class="v2-btn sm" data-act="ofc-zh-erst" data-id="${esc(z.id)}">💶 ${a.erstattet ? "Ändern" : "Erstattung zuordnen"}</button></b></div>` : ""}
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-zh-ok" data-id="${esc(z ? z.id : sid)}" data-val="${z ? "edit" : "neu"}">Speichern</button>
      <button class="v2-btn" data-act="ofc-spiel" data-id="${esc(sp.id)}">← Zurück</button></div><div class="v2-msg" id="ofc-zh-msg"></div>`);
  const HINW = { privat: "Kommt nicht in die Fanclub-Kasse (das Geld kam nicht vom Fanclub-Konto). Bleibt als offene Auslage stehen, bis du die Erstattung aus der Kasse zuordnest.",
    bar: "Kommt nicht in die Fanclub-Kasse. Bleibt als offene Auslage stehen, bis du die Erstattung aus der Kasse zuordnest.",
    fanclub: "Zählt als Abgang in der Fanclub-Kasse, wie eine PayPal-Zahlung an Eventim/HSV." };
  const anpassen = () => { const zu = ((document.querySelector('input[name="ofc-zh-ziel"]:checked') || {}).value) === "zurueck";
    $("#ofc-zh-felder").style.display = zu ? "none" : ""; $("#ofc-zh-hinweis").textContent = zu ? "Die Zahlung zählt dann nicht mehr; der Eintrag bleibt im Verlauf." : HINW[$("#ofc-zh-weg").value]; };
  $("#ofc-zh-weg").addEventListener("change", anpassen);
  document.querySelectorAll('input[name="ofc-zh-ziel"]').forEach(r => r.addEventListener("change", anpassen)); anpassen();
}
async function ofcZhOk(el) {
  const msg = $("#ofc-zh-msg"), fehler = (t) => { msg.className = "v2-msg err"; msg.textContent = t; };
  const edit = el.dataset.val === "edit", zurueck = ((document.querySelector('input[name="ofc-zh-ziel"]:checked') || {}).value) === "zurueck";
  const notiz = $("#ofc-zh-notiz").value.trim(), grund = edit ? $("#ofc-zh-grund").value.trim() : "", betrag = eurZuCent($("#ofc-zh-betrag").value);
  if (edit && grund.length < 3) return fehler("Bitte einen Grund angeben (mindestens 3 Zeichen).");
  if (!zurueck) { if (notiz.length < 3) return fehler("Bitte einen Text angeben (mindestens 3 Zeichen).");
    if (!betrag || betrag <= 0) return fehler("Bitte einen Betrag eingeben."); }
  const felder = { weg: $("#ofc-zh-weg").value, datum: $("#ofc-zh-datum").value, betrag_cent: betrag, notiz };
  el.disabled = true;
  const r = edit ? await jpost(`/api/ofc/zahlung/${encodeURIComponent(el.dataset.id)}/hand`, zurueck ? { bestaetigt: true, zuruecknehmen: true, grund } : { bestaetigt: true, grund, ...felder })
    : await jpost(`/api/ofc/spiel/${encodeURIComponent(el.dataset.id)}/eigene_zahlung`, { bestaetigt: true, ...felder });
  el.disabled = false;
  if (!r || r.ok === false) return fehler((r && r.hinweis) || "Fehler.");
  await ofcSpiel(OFC_SP.spiel.id);
  if (AKTIV === "ofc" && !OFC_M_AKTIV) renderOfc();
}
async function ofcZhErst(zid) {
  const k = await jget(`/api/ofc/zahlung/${encodeURIComponent(zid)}/erstattung`);
  if (!k || !k.ok) return openModal("Erstattung", `<div class="v2-msg err">${esc((k && k.hinweis) || "Nicht erreichbar.")}</div>`);
  openModal("Erstattung der Auslage", `<div class="v2-sub">Ausgelegt: ${esc(cent2eur(k.betrag_cent))} · ${esc(OFC_SP.spiel.spiel)}. Wähle die Buchung in der Fanclub-Kasse, mit der du dir das Geld zurückgezahlt hast (z. B. aus dem CSV-Import oder eine Handbuchung).</div>
    <div style="margin:10px 0">${k.kandidaten.map(b => `<label class="v2-feld" style="flex-direction:row;align-items:flex-start;gap:8px"><input type="radio" style="flex-shrink:0;margin-top:3px" name="ofc-zh-b" value="${esc(b.id)}" ${b.id === k.aktuell ? "checked" : ""}>
      <span class="v2-umbruch">${esc(datumDe(b.datum))} · ${esc(cent2eur(b.betrag_cent))} · ${esc(b.text)} <small class="v2-sub">${esc(b.herkunft)}</small>${b.passt ? ` <span class="v2-badge ok">Betrag passt</span>` : ""}</span></label>`).join("")
      || emptyRow("Keine Abgänge in der Kasse – zuerst die Rückzahlung buchen oder den PayPal-Auszug importieren.")}</div>
    ${k.aktuell ? `<label class="v2-feld"><small>Grund (Pflicht nur zum Lösen)</small><input id="ofc-zh-egrund" class="v2-inp" autocomplete="off" maxlength="200"></label>` : ""}
    <div class="v2-card-actions">${k.kandidaten.length ? `<button class="v2-btn pri" data-act="ofc-zh-erst-ok" data-id="${esc(zid)}" data-val="">Zuordnen</button>` : ""}
      ${k.aktuell ? `<button class="v2-btn" data-act="ofc-zh-erst-ok" data-id="${esc(zid)}" data-val="loesen">Erstattung lösen</button>` : ""}
      <button class="v2-btn" data-act="ofc-zh-edit" data-id="${esc(zid)}">← Zurück</button></div><div class="v2-msg" id="ofc-zh-emsg"></div>`);
}
async function ofcZhErstOk(el) {
  const msg = $("#ofc-zh-emsg"), loesen = el.dataset.val === "loesen";
  const b = loesen ? "" : ((document.querySelector('input[name="ofc-zh-b"]:checked') || {}).value || "");
  const grund = (($("#ofc-zh-egrund") || {}).value || "").trim();
  if (!loesen && !b) { msg.className = "v2-msg err"; msg.textContent = "Bitte eine Buchung wählen."; return; }
  if (loesen && grund.length < 3) { msg.className = "v2-msg err"; msg.textContent = "Bitte einen Grund angeben (mindestens 3 Zeichen)."; return; }
  const r = await jpost(`/api/ofc/zahlung/${encodeURIComponent(el.dataset.id)}/erstattung`, { bestaetigt: true, buchung: b, grund });
  if (!r || r.ok === false) { msg.className = "v2-msg err"; msg.textContent = (r && r.hinweis) || "Fehler."; return; }
  await ofcSpiel(OFC_SP.spiel.id);
  ofcZhDialog(OFC_SP.spiel.id, el.dataset.id);
}
/* OFC_TICKETVERSAND TV3: Zahlungsbitte je Mitglied per Mail aus moin@ (Vorschau, Bestätigung, Testmail an moin@) */
const OFC_ZB_STATUS = { bereit: ["warn", "bereit"], gebeten: ["ok", "gebeten"], gesperrt: ["neutral", "fehlt etwas"] };
async function ofcZb(sid) {
  const p = await jget(`/api/ofc/spiel/${encodeURIComponent(sid)}/zahlungsbitten`), el = $("#ofc-zb"); if (!el) return;
  if (!p || !p.ok) { el.innerHTML = emptyRow((p && p.hinweis) || "Nicht erreichbar."); return; }
  el.innerHTML = (p.bereit ? `<div class="v2-card-actions"><button class="v2-btn sm pri" data-act="ofc-zb-alle" data-id="${esc(sid)}">✉️ An alle bereiten senden (${p.bereit})</button></div>` : "")
    + (p.gruppen.map(g => `<div class="v2-list-row"><div class="grow"><b class="v2-umbruch">${esc(g.name || "Mitglied")}</b> <span class="v2-badge neutral">${g.extern ? "extern " + esc(g.nummer) : "Nr. " + esc(g.nummer)}</span>
        <small>${[`${g.tickets.length} Karte(n)`, cent2eur(g.betrag_cent), g.verwendungszweck ? "Zweck " + g.verwendungszweck : "", g.adresse_maskiert, g.gebeten_am ? "gebeten " + zeit(g.gebeten_am) : "", g.hinweis].filter(Boolean).map(esc).join(" · ")}</small></div>
      <div class="v2-ofc-knoepfe"><span class="v2-badge ${OFC_ZB_STATUS[g.status][0]}">${OFC_ZB_STATUS[g.status][1]}</span>
        ${g.status !== "gesperrt" ? `<button class="v2-btn sm" data-act="ofc-zb-vs" data-id="${esc(sid)}" data-val="${esc(g.nummer)}">👁 Mail</button>` : ""}
        <button class="v2-btn sm" data-act="ofc-bez" data-id="${esc(g.tickets.map(x => x.ticketnr).join(","))}" title="Offene Karten dieser Person in diesem Spiel als bezahlt markieren">💶 ${g.tickets.length === 1 ? "Ticket" : "Tickets"} bezahlt</button></div></div>`).join("")
      || emptyRow("Keine offenen Karten mit Mitglied."))
    + (p.ohne_mitglied ? `<div class="v2-sub" style="margin-top:6px">${p.ohne_mitglied} offene Karte(n) ohne Person – bei ✏️ ein Mitglied wählen oder eine Person mit E-Mail eintragen.</div>` : "");
}
async function ofcZbVorschau(sid, nummer) {
  const v = await jget(`/api/ofc/spiel/${encodeURIComponent(sid)}/zahlungsbitten?nummer=${encodeURIComponent(nummer)}`);
  if (!v || !v.ok) return alert((v && v.hinweis) || "Nicht erreichbar.");
  const g = v.gruppe;
  openModal("✉️ Zahlungsbitte", `<div class="v2-kv v2-ofc-feld"><span>An</span><b>${esc(g.name)} · ${esc(g.adresse_maskiert)}</b></div>
    <div class="v2-kv v2-ofc-feld"><span>Von</span><b>HSVInside &lt;moin@hsvinside.de&gt;</b></div>
    <div class="v2-kv v2-ofc-feld"><span>Betreff</span><b class="v2-umbruch">${esc(v.betreff)}</b></div>
    <pre class="v2-ofc-mail">${esc(v.text)}</pre>
    ${g.gebeten_am ? `<div class="v2-msg">Schon gebeten am ${esc(zeit(g.gebeten_am))}.</div>` : ""}
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-zb-senden" data-id="${esc(sid)}" data-val="${esc(nummer)}" data-erneut="${g.gebeten_am ? "1" : ""}">${g.gebeten_am ? "Erneut senden" : "Senden"}</button>
      <button class="v2-btn" data-act="ofc-zb-test" data-id="${esc(sid)}" data-val="${esc(nummer)}">Testmail an moin@</button>
      <button class="v2-btn" data-act="ofc-spiel" data-id="${esc(sid)}">← Zurück</button></div><div class="v2-msg" id="ofc-zb-msg"></div>`);
}
async function ofcZbSenden(el, test) {
  const sid = el.dataset.id, nummer = el.dataset.val, erneut = !!el.dataset.erneut;
  if (!test && !confirm(`Zahlungsbitte jetzt an Mitglied ${nummer} senden?`)) return;
  el.disabled = true; const m = $("#ofc-zb-msg"); m.className = "v2-msg"; m.textContent = "Sende …";
  const r = await jpost(`/api/ofc/spiel/${encodeURIComponent(sid)}/zahlungsbitte`, { bestaetigt: true, nummer, test, erneut });
  el.disabled = false;
  if (!r || !r.ok) { m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Fehler."; return; }
  m.className = "v2-msg ok"; m.textContent = test ? `Testmail an ${r.an} gesendet – schau ins Fanclub-Postfach.` : `Gesendet an ${r.an} (Kopie in „${r.gesendet_ordner || "Gesendet"}“).`;
}
async function ofcZbAlle(sid) {
  const p = await jget(`/api/ofc/spiel/${encodeURIComponent(sid)}/zahlungsbitten`); if (!p || !p.ok) return;
  const b = p.gruppen.filter(g => g.status === "bereit");
  if (!b.length || !confirm(`Zahlungsbitten an ${b.length} Mitglied(er) senden?\n\n` + b.map(g => `${g.name} (Nr. ${g.nummer}) – ${cent2eur(g.betrag_cent)} – ${g.verwendungszweck}`).join("\n"))) return;
  const r = await jpost(`/api/ofc/spiel/${encodeURIComponent(sid)}/zahlungsbitte`, { bestaetigt: true, alle: true });
  alert(r ? `${r.gesendet} gesendet.` + (r.fehler && r.fehler.length ? `\nNicht gesendet: ` + r.fehler.map(f => `Nr. ${f.nummer}: ${f.hinweis}`).join("; ") : "") : "Fehler.");
  return ofcSpiel(sid);
}
async function ofcImport() {
  openModal("🔄 Ordner einlesen", `<div class="v2-empty">Prüfe den Ordner auf der NAS … (dauert einige Sekunden)</div>`);
  const v = await jget("/api/ofc/import/vorschau");
  if (!v || !v.ok) return openModal("🔄 Ordner einlesen", `<div class="v2-msg err">${esc((v && v.hinweis) || "Keine Verbindung.")}</div>`);
  const nix = !v.spiele_neu.length && !v.spiele_geaendert.length && !v.tickets_neu && !v.tickets_geaendert;
  openModal("🔄 Ordner einlesen", `<div class="v2-sub">Vorschau für „${esc(v.saison)}“ – noch nichts gespeichert. Auf der NAS wird nichts verändert.</div>
    <div class="v2-kv"><span>Neue Spiele</span><b>${v.spiele_neu.length}</b></div>${v.spiele_neu.length ? `<small class="v2-sub">${esc(v.spiele_neu.join(", "))}</small>` : ""}
    <div class="v2-kv"><span>Geänderte Spiele</span><b>${v.spiele_geaendert.length}</b></div>${v.spiele_geaendert.length ? `<small class="v2-sub">${esc(v.spiele_geaendert.join(", "))}</small>` : ""}
    <div class="v2-kv"><span>Neue Tickets</span><b>${v.tickets_neu} (davon ${v.namen_neu} mit Namen aus dem Dateinamen)</b></div>
    <div class="v2-kv"><span>Geänderte Tickets</span><b>${v.tickets_geaendert}</b></div>
    ${v.fehler.length ? `<div class="v2-msg err">Nicht lesbar: ${esc(v.fehler.map(f => f.ordner).join(", "))}</div>` : ""}
    <div class="v2-card-actions">${nix ? `<span class="v2-sub">Alles aktuell – nichts zu übernehmen.</span>` : `<button class="v2-btn pri" data-act="ofc-import-ok">Übernehmen</button>`}</div><div class="v2-msg" id="ofc-msg"></div>`);
}
async function ofcImportOk(el) {
  el.disabled = true; $("#ofc-msg").textContent = "Übernehme …";
  const r = await jpost("/api/ofc/import", { bestaetigt: true }); el.disabled = false;
  if (!r || r.ok === false) { $("#ofc-msg").className = "v2-msg err"; $("#ofc-msg").textContent = (r && r.hinweis) || "Fehler."; return; }
  closeModal(); return renderOfc(`Eingelesen: ${r.spiele_neu.length} neue und ${r.spiele_geaendert.length} geänderte Spiele, ${r.tickets_neu} neue Tickets.`);
}
/* OFC_ROADMAP O6: Abschluss (E7), offene Posten mit Text zum Kopieren, Saisonübersicht, Statistik, Export */
let OFC_S_ALLE = false;
async function renderOfcSaison() {
  OFC_M_AKTIV = true;
  const kopf = secHead("📊 OFC · Saison", `<button class="v2-btn" data-act="ofc-zurueck">← Spiele</button> <a class="v2-btn" href="/api/ofc/export.pdf" target="_blank" rel="noopener">📄 PDF</a> <a class="v2-btn" href="/api/ofc/export.csv">⬇︎ CSV</a>`);
  const d = await jget("/api/ofc/saison" + (OFC_S_ALLE ? "?alle=1" : ""));
  if (!d) { $("#v2-app").innerHTML = kopf + emptyRow("Nicht erreichbar."); return; }
  const su = d.summen, kpi = (l, v, s) => tile(l, `<div class="v2-kpi">${esc(v)}</div><div class="v2-sub">${esc(s)}</div>`, "v2-ofc-kpi");
  const st = d.statistik;
  $("#v2-app").innerHTML = kopf + `<div class="v2-grid">
      ${kpi("Eingekauft", cent2eur(su.eingekauft_cent), `${su.spiele} Spiele · ${su.karten} Karten`)}
      ${kpi("Eingenommen", cent2eur(su.eingenommen_cent), `${su.karten_bezahlt} Karten bezahlt`)}
      ${kpi("Offen", cent2eur(su.offen_cent), su.nicht_zugeordnet_cent ? `+ ${cent2eur(su.nicht_zugeordnet_cent)} nicht zugeordnet` : "bei den Mitgliedern")}
      ${kpi("Differenz", cent2eur(su.differenz_cent), `eigene Zahlungen ${cent2eur(su.eigene_zahlungen_cent)}`)}
      ${su.ausgelegt_offen_cent ? kpi("Von dir ausgelegt", cent2eur(su.ausgelegt_offen_cent), "noch nicht aus der Kasse erstattet") : ""}
      <div class="v2-tile w12"><div class="v2-tile-h"><span class="t">Offene Posten (${d.posten.length})</span>
        <label class="v2-sub"><input type="checkbox" data-act="ofc-s-alle" ${OFC_S_ALLE ? "checked" : ""}> inkl. abgeschlossene Spiele</label></div>
        ${d.posten.map((x, i) => `<div class="v2-list-row v2-ofc-zeile"><div class="grow"><b class="v2-umbruch">${esc(x.name)}</b>
          <small class="v2-umbruch">${x.posten.map(y => `${esc(y.spiel)}${y.spieltag ? " (" + esc(datumDe(y.spieltag)) + ")" : ""}${y.preis_bekannt ? " " + esc(cent2eur(y.offen_cent)) : " Betrag unbekannt"}`).join(" · ")}</small></div>
          <div class="v2-ofc-knoepfe"><b>${x.summe_cent ? esc(cent2eur(x.summe_cent)) : "–"}</b>${x.text ? `<button class="v2-btn sm" data-act="ofc-s-kopieren" data-val="${i}" aria-label="Text kopieren">📋</button>` : ""}</div></div>`).join("")
          || emptyRow("Keine offenen Posten.")}</div>
      <div class="v2-tile w12"><div class="v2-tile-h"><span class="t">Statistik je Mitglied</span><span class="v2-sub">${st.ohne_namen ? st.ohne_namen + " Karten ohne Namen nicht gezählt" : ""}</span></div>
        <div class="v2-ofc-tabelle"><table><thead><tr><th>Name</th><th>Karten</th><th>Spiele</th>${st.wettbewerbe.map(w => `<th>${esc(w)}</th>`).join("")}</tr></thead>
        <tbody>${st.personen.map(x => `<tr><td>${esc(x.name)}</td><td><b>${x.karten}</b></td><td>${x.spiele}</td>${st.wettbewerbe.map(w => `<td>${x.je_wettbewerb[w] || ""}</td>`).join("")}</tr>`).join("")}</tbody></table></div></div>
    </div><div class="v2-sub" style="margin-top:8px">📋 kopiert eine Erinnerung zum Einfügen (z. B. WhatsApp) – LUNA verschickt nichts.</div>`;
  OFC_S_DATEN = d;
}
let OFC_S_DATEN = null;
async function ofcSKopieren(i, el) {
  const x = OFC_S_DATEN && OFC_S_DATEN.posten[Number(i)]; if (!x || !x.text) return;
  try { await navigator.clipboard.writeText(x.text); const o = el.textContent; el.textContent = "✓"; setTimeout(() => { el.textContent = o; }, 1500); }
  catch (e) { openModal("📋 Text kopieren", `<textarea class="v2-inp" style="width:100%;min-height:160px;box-sizing:border-box">${esc(x.text)}</textarea>`); }
}
async function ofcAbschluss(sid, zurueck) {
  const v = await jget(`/api/ofc/spiel/${encodeURIComponent(sid)}/abschluss/vorschau${zurueck ? "?zurueck=1" : ""}`);
  if (!v || !v.ok) return alert((v && v.hinweis) || "Fehler.");
  const frage = `${zurueck ? "Wieder öffnen" : "Abschließen"}: Ordner „${v.von}“ → „${v.nach}“ verschieben?\nEs wird nichts gelöscht.`
    + (!zurueck && !v.abschliessbar ? `\n\n⚠️ ${v.hinweis}\nTrotzdem abschließen?` : "");
  if (!confirm(frage)) return;
  const r = await jpost(`/api/ofc/spiel/${encodeURIComponent(sid)}/abschluss`, { bestaetigt: true, zurueck: !!zurueck, trotzdem: !zurueck && !v.abschliessbar });
  if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler.");
  closeModal(); return renderOfc(zurueck ? "Spiel wieder geöffnet." : "Spiel abgeschlossen – Ordner liegt in „Abgeschlossen“.");
}
/* OFC_ROADMAP O5: Zahlungseingänge der Mitglieder -> Tickets (E6: eindeutig automatisch, sonst per Klick), Saldo je Zahler */
let OFC_E = null;
async function renderOfcEingaenge() {
  OFC_M_AKTIV = true;
  const kopf = secHead("💶 OFC · Zahlungseingänge", `<button class="v2-btn" data-act="ofc-zurueck">← Spiele</button> <button class="v2-btn" data-act="ofc-ein-holen">📬 Aus Postfach holen</button>`);
  OFC_E = await jget("/api/ofc/eingaenge");
  if (!OFC_E) { $("#v2-app").innerHTML = kopf + emptyRow("Nicht erreichbar."); return; }
  const tk = Object.fromEntries(OFC_E.tickets.map(x => [x.ticketnr, x]));
  OFC_E.spiele = Object.fromEntries(OFC_E.tickets.map(x => [x.spiel, x.spiel_titel]));
  const tkText = (nrs) => nrs.map(nr => tk[nr] ? `${tk[nr].name || "ohne Namen"} (${tk[nr].spiel_titel})` : nr).join(", ");
  const zeile = (e) => `<div class="v2-list-row v2-ofc-zeile"><div class="v2-ofc-datum"><b>${esc(datumDe(e.datum))}</b><small>${e.betrag_cent < 0 ? "−" : ""}${esc(cent2eur(Math.abs(e.betrag_cent)))}</small></div>
      <div class="grow"><b class="v2-umbruch">${esc(e.name)}</b>${e.rueckzahlung ? ` <span class="v2-badge neutral">Rückzahlung</span>` : ""}
        ${e.mitteilung ? `<small class="v2-umbruch">„${esc(e.mitteilung)}“</small>` : ""}
        ${(e.tickets || []).length ? `<small class="v2-umbruch">→ ${esc(tkText(e.tickets))}${e.grund ? " · " + esc(e.grund) : ""} <a href="#" data-act="ofc-ein-zu" data-id="${esc(e.id)}" data-val="">lösen</a></small>`
          : ofcEinArtZu(e) ? `<small class="v2-umbruch">→ ${esc(ofcEinArtText(e))} <a href="#" data-act="ofc-ein-zu" data-id="${esc(e.id)}" data-val="">lösen</a></small>`
          : e.zuordnung === "ignoriert" || e.zuordnung === "info" ? `<div class="v2-sub">${esc(e.grund || "kein Ticket (z. B. Beitrag)")} · <a href="#" data-act="ofc-ein-zu" data-id="${esc(e.id)}" data-val="">wieder aufnehmen</a></div>`
          : `${e.wahl && OFC_E.spiele[e.wahl.spiel] ? `<div class="v2-sub v2-umbruch">📌 Mitteilung nennt ${esc(OFC_E.spiele[e.wahl.spiel])}: ${e.wahl.karten} Karte(n) à ${esc(cent2eur(e.wahl.preis_cent))} – bitte die Tickets wählen.</div>` : ""}
             ${(e.vorschlaege || []).map((v, i) => !v.tickets.length ? "" : `<div class="v2-ofc-zuordnen"><span class="v2-sub v2-umbruch">★ ${esc(tkText(v.tickets))} · ${esc(cent2eur(v.summe))} (${esc(v.gruende.join(", "))})</span>
               <button class="v2-btn sm pri" data-act="ofc-ein-vs" data-id="${esc(e.id)}" data-val="${i}">Übernehmen</button></div>`).join("")}
             ${(e.beitrag_vorschlaege || []).map((v, i) => `<div class="v2-ofc-zuordnen"><span class="v2-sub v2-umbruch">★ Beitrag ${esc(v.beitrag.map(b => b.jahr + ": " + b.name + " (" + b.nummer + ")").join(", "))} · ${esc(cent2eur(v.summe))} (${esc(v.gruende.join(", "))})</span>
               <button class="v2-btn sm pri" data-act="ofc-ein-bvs" data-id="${esc(e.id)}" data-val="${i}">Übernehmen</button></div>`).join("")}
             <div class="v2-ofc-zuordnen"><button class="v2-btn sm" data-act="ofc-ein-waehlen" data-id="${esc(e.id)}">Tickets wählen …</button>
             <button class="v2-btn sm" data-act="ofc-ein-artwahl" data-id="${esc(e.id)}">Beitrag / andere Art …</button></div>`}</div>
      <span class="v2-badge ${OFC_ZUO[e.zuordnung][0]}">${OFC_ZUO[e.zuordnung][1].replace("kein Ticketkauf", "kein Ticket")}</span></div>`;
  const offen = OFC_E.eingaenge.filter(e => e.zuordnung === "offen"), zu = OFC_E.eingaenge.filter(e => (e.tickets || []).length || ofcEinArtZu(e)), ign = OFC_E.eingaenge.filter(e => e.zuordnung === "ignoriert" || e.zuordnung === "info");
  $("#v2-app").innerHTML = kopf + `<div class="v2-grid">
      <div class="v2-tile w12"><div class="v2-tile-h"><span class="t">Zuordnen (${offen.length})</span></div>${offen.map(zeile).join("") || emptyRow("Alles zugeordnet.")}</div>
      <div class="v2-tile w12"><div class="v2-tile-h"><span class="t">Zugeordnet (${zu.length})</span></div>${zu.map(zeile).join("") || emptyRow(OFC_E.eingaenge.length ? "Noch nichts zugeordnet." : "Noch keine Eingänge – oben „Aus Postfach holen“.")}</div>
      ${OFC_E.saldo.length ? `<div class="v2-tile w12"><div class="v2-tile-h"><span class="t">Saldo je Zahler</span></div>${OFC_E.saldo.map(s => `<div class="v2-kv"><span>${esc(s.name)}</span><b>${s.saldo_cent > 0 ? "Guthaben " : "offen "}${esc(cent2eur(Math.abs(s.saldo_cent)))}</b></div>`).join("")}</div>` : ""}
      ${ign.length ? `<div class="v2-tile w12"><div class="v2-tile-h"><span class="t">Kein Ticket (${ign.length})</span></div>${ign.map(zeile).join("")}</div>` : ""}
    </div><div class="v2-sub" style="margin-top:8px">Zahlungseingänge der Mitglieder aus PayPal · nur für dich sichtbar · LUNA schreibt niemandem · prüft alle 15 Minuten.</div>`;
}
const OFC_EART = { beitrag: "Beitrag", merch: "Merch", spende: "Spende", sonstiges: "Sonstiges (kein Ticket)" };
function ofcEinArtZu(e) { return ["auto", "manuell"].includes(e.zuordnung) && ["beitrag", "merch", "spende", "sonstiges"].includes(e.art) && !(e.tickets || []).length; }
function ofcEinArtText(e) { return e.art === "beitrag" ? "Beitrag " + (e.beitrag || []).map(b => b.jahr + ": " + b.name + " (" + b.nummer + ")").join(", ") : OFC_EART[e.art] || e.art; }
async function ofcEinArt(id, art, beitrag) {
  const r = await jpost(`/api/ofc/eingang/${encodeURIComponent(id)}/art`, { art, beitrag: beitrag || [] });
  if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler.");
  closeModal(); return renderOfcEingaenge();
}
async function ofcEinArtWahl(id) {
  const e = OFC_E.eingaenge.find(x => x.id === id); if (!e) return;
  const jahr = Math.max(new Date().getFullYear() + (new Date().getMonth() >= 10 ? 1 : 0), 2027);
  openModal(`💶 ${e.name} · ${cent2eur(e.betrag_cent)}`, `<div class="v2-sub">${e.mitteilung ? "„" + esc(e.mitteilung) + "“ · " : ""}Was ist diese Zahlung?</div>
    <div class="v2-card-actions" style="margin-top:8px"><button class="v2-btn" data-act="ofc-ein-artset" data-id="${esc(id)}" data-val="merch">Merch</button>
      <button class="v2-btn" data-act="ofc-ein-artset" data-id="${esc(id)}" data-val="spende">Spende</button>
      <button class="v2-btn" data-act="ofc-ein-ign" data-id="${esc(id)}">Sonstiges (kein Ticket)</button></div>
    <div class="v2-tile-h" style="margin-top:12px"><span class="t">Beitrag – Mitglied(er) wählen</span></div>
    <div class="v2-kv"><span>Beitragsjahr</span><b><input id="ofc-ein-bjahr" class="v2-inp" type="number" min="2020" max="2100" value="${jahr}" style="width:90px"></b></div>
    <input id="ofc-ein-bq" class="v2-inp" style="width:100%;box-sizing:border-box;margin-top:8px" type="search" placeholder="Name oder Nummer suchen" value="${esc(e.name)}">
    <div id="ofc-ein-bliste" style="margin-top:8px"><div class="v2-empty">Lese die Mitgliederliste …</div></div>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-ein-bok" data-id="${esc(id)}">Als Beitrag zuordnen</button></div>`);
  const d = await jget(`/api/ofc/beitraege?jahr=${jahr}`);
  const el = $("#ofc-ein-bliste"); if (!el) return;
  if (!d || !d.ok) { el.innerHTML = `<div class="v2-msg err">${esc((d && d.hinweis) || "Mitgliederliste nicht erreichbar.")}</div>`; return; }
  el.innerHTML = d.mitglieder.filter(x => x.jahresbeitrag_cent > 0).map(x => `<label class="v2-list-row v2-ofc-bwahl" data-such="${esc((x.name + " " + x.nummer).toLowerCase())}"><input type="checkbox" value="${esc(x.nummer)}">
      <div class="grow"><b>${esc(x.name)}</b><small>${esc(x.nummer)} · ${esc(x.art_text)}</small></div><span>${esc(cent2eur(x.jahresbeitrag_cent))}</span></label>`).join("") || emptyRow("Keine beitragspflichtigen Mitglieder.");
  el.insertAdjacentHTML("afterbegin", `<div class="v2-sub" id="ofc-ein-bhint" style="display:none">Kein Mitglied passt zum Suchbegriff – alle werden angezeigt.</div>`);
  const filtern = () => { const w = $("#ofc-ein-bq").value.trim().toLowerCase().split(/\s+/).filter(Boolean), zeilen = [...document.querySelectorAll(".v2-ofc-bwahl")];
    const passt = (l) => !w.length || w.some(x => x.length > 2 && l.dataset.such.includes(x)) || l.querySelector("input").checked;
    const keiner = w.length && !zeilen.some(passt);
    zeilen.forEach(l => { l.style.display = keiner || passt(l) ? "" : "none"; });
    $("#ofc-ein-bhint").style.display = keiner ? "" : "none"; };
  $("#ofc-ein-bq").addEventListener("input", filtern); filtern();
}
async function ofcEinZu(id, tickets, ignorieren) {
  const r = await jpost(`/api/ofc/eingang/${encodeURIComponent(id)}/zuordnen`, ignorieren ? { ignorieren: true } : { tickets });
  if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler.");
  closeModal(); return renderOfcEingaenge();
}
function ofcEinWaehlen(id) {
  const e = OFC_E.eingaenge.find(x => x.id === id); if (!e) return;
  const liste = OFC_E.tickets.filter(x => !x.bezahlt);
  openModal(`💶 ${e.name} · ${cent2eur(e.betrag_cent)}`, `<div class="v2-sub">${e.mitteilung ? "„" + esc(e.mitteilung) + "“ · " : ""}Tickets wählen – auch mehrere Spiele. Passt die Summe nicht, bleibt der Rest als Saldo.</div>
    <input id="ofc-ein-q" class="v2-inp" style="width:100%;box-sizing:border-box;margin-top:8px" type="search" placeholder="Name oder Spiel filtern" value="${esc(e.wahl && OFC_E.spiele[e.wahl.spiel] ? OFC_E.spiele[e.wahl.spiel] : "")}">
    <div id="ofc-ein-liste" style="margin-top:8px">${liste.map(x => `<label class="v2-list-row v2-ofc-wahl" data-such="${esc((x.name + " " + x.spiel_titel).toLowerCase())}"><input type="checkbox" value="${esc(x.ticketnr)}" data-preis="${x.offen_cent}"${e.wahl && (e.wahl.tickets || []).includes(x.ticketnr) ? " checked" : ""}>
      <div class="grow"><b>${esc(x.name || "ohne Namen")}</b><small>${esc(x.spiel_titel)}${x.spieltag ? " · " + esc(datumDe(x.spieltag)) : ""} · ${esc(x.ticketnr)}</small></div><span>${esc(cent2eur(x.offen_cent))}</span></label>`).join("") || emptyRow("Keine offenen Tickets.")}</div>
    <div class="v2-kv"><span>Ausgewählt</span><b id="ofc-ein-summe">0,00 €</b></div>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-ein-ok" data-id="${esc(id)}">Zuordnen</button></div>`);
  const sum = () => { const s = [...document.querySelectorAll("#ofc-ein-liste input:checked")].reduce((a, i) => a + Number(i.dataset.preis || 0), 0);
    $("#ofc-ein-summe").textContent = cent2eur(s) + (s === e.betrag_cent ? " ✓" : ` (Zahlung ${cent2eur(e.betrag_cent)})`); };
  const filtern = () => { const q = $("#ofc-ein-q").value.trim().toLowerCase(); document.querySelectorAll(".v2-ofc-wahl").forEach(l => { l.style.display = !q || l.dataset.such.includes(q) ? "" : "none"; }); };
  $("#ofc-ein-liste").addEventListener("change", sum);
  $("#ofc-ein-q").addEventListener("input", filtern);
  filtern(); sum();
}
async function ofcEinHolen() {
  openModal("📬 Eingänge aus dem Postfach", `<div class="v2-empty">Lese die PayPal-Mails … (dauert einige Sekunden)</div>`);
  const v = await jget("/api/ofc/eingaenge/vorschau");
  if (!v || !v.ok) return openModal("📬 Eingänge aus dem Postfach", `<div class="v2-msg err">${esc((v && v.hinweis) || "Keine Verbindung.")}</div>`);
  openModal("📬 Eingänge aus dem Postfach", `<div class="v2-sub">Vorschau – noch nichts gespeichert. Neu: ${v.neu.length}, davon ${v.auto} automatisch zugeordnet, ${v.offen} zum Zuordnen.</div>
    ${v.neu.map(e => `<div class="v2-kv"><span>${esc(datumDe(e.datum))} · ${esc(e.name)}</span><b>${esc(cent2eur(e.betrag_cent))} · ${e.zuordnung === "auto" ? e.tickets.length + " Ticket(s)" : "zuordnen"}</b></div>`).join("") || emptyRow("Keine neuen Eingänge.")}
    <div class="v2-card-actions">${v.neu.length ? `<button class="v2-btn pri" data-act="ofc-ein-holen-ok">Übernehmen</button>` : ""}</div><div class="v2-msg" id="ofc-ein-msg"></div>`);
}
async function ofcEinHolenOk(el) {
  el.disabled = true;
  const r = await jpost("/api/ofc/eingaenge/abholen", { bestaetigt: true }); el.disabled = false;
  if (!r || r.ok === false) { $("#ofc-ein-msg").className = "v2-msg err"; $("#ofc-ein-msg").textContent = (r && r.hinweis) || "Fehler."; return; }
  closeModal(); return renderOfcEingaenge();
}
/* OFC_ROADMAP O4: Eigene PayPal-Zahlungen (Eventim/HSV) den Spielen zuordnen; „Später bezahlen“ mit Fälligkeit */
const OFC_ZART = { gesendet: "PayPal-Zahlung", spaeter: "Später bezahlen", erstattung: "Erstattung" };
const OFC_ZUO = { auto: ["ok", "automatisch"], manuell: ["ok", "zugeordnet"], offen: ["warn", "zuordnen"], ignoriert: ["neutral", "kein Ticketkauf"], info: ["neutral", "kein Ticket"] };
let OFC_Z = null;
async function renderOfcZahlungen() {
  OFC_M_AKTIV = true;
  const kopf = secHead("💳 OFC · Eigene Zahlungen", `<button class="v2-btn" data-act="ofc-zurueck">← Spiele</button> <button class="v2-btn" data-act="ofc-zahl-holen">📬 Aus Postfach holen</button>`);
  OFC_Z = await jget("/api/ofc/zahlungen");
  if (!OFC_Z) { $("#v2-app").innerHTML = kopf + emptyRow("Nicht erreichbar."); return; }
  const sp = Object.fromEntries(OFC_Z.spiele.map(s => [s.id, s]));
  const zeile = (z) => {
    const opt = [...(z.vorschlaege || []).filter(v => sp[v.spiel]).map(v => ({ id: v.spiel, l: `★ ${sp[v.spiel].spiel} (${v.gruende.join(", ") || "Vorschlag"})` })),
      ...OFC_Z.spiele.map(s => ({ id: s.id, l: `${s.spieltag ? datumDe(s.spieltag) + " · " : ""}${s.spiel}` }))];
    const spz = z.abbuchung ? ` · fällig ${datumDe(z.faellig)} · ${z.abbuchung === "abgebucht" ? "abgebucht" : z.abbuchung === "fehlgeschlagen" ? "⚠️ Abbuchung fehlgeschlagen" : "noch offen"}` : "";
    return `<div class="v2-list-row v2-ofc-zeile"><div class="v2-ofc-datum"><b>${esc(datumDe(z.datum))}</b><small>${esc(cent2eur(z.betrag_cent))}</small></div>
      <div class="grow"><b class="v2-umbruch">${esc(z.haendler || "PayPal")}</b>
        <small>${[z.hand ? "🖐 von Hand · " + (OFC_WEGE[z.weg] || "") + (z.notiz ? " – " + z.notiz : "") : OFC_ZART[z.art] || z.art, z.bestellnr ? "Bestellnr. " + z.bestellnr : "", z.transaktionscode ? "Transaktion " + z.transaktionscode : ""].filter(Boolean).map(esc).join(" · ")}${esc(spz)}</small>
        ${z.spiel ? `<small>→ ${esc((sp[z.spiel] || {}).spiel || z.spiel)} ${z.hand ? `<a href="#" data-act="ofc-spiel" data-id="${esc(z.spiel)}">im Spiel ändern</a>` : `<a href="#" data-act="ofc-zahl-zu" data-id="${esc(z.id)}" data-val="">lösen</a>`}</small>`
          : z.zuordnung === "ignoriert" ? `<small><a href="#" data-act="ofc-zahl-zu" data-id="${esc(z.id)}" data-val="">wieder aufnehmen</a></small>`
          : `<div class="v2-ofc-zuordnen"><select class="v2-inp" id="zs-${esc(z.id)}">${opt.map(o => `<option value="${esc(o.id)}">${esc(o.l)}</option>`).join("")}</select>
             <button class="v2-btn sm pri" data-act="ofc-zahl-zu" data-id="${esc(z.id)}" data-val="?">Zuordnen</button>
             <button class="v2-btn sm" data-act="ofc-zahl-ign" data-id="${esc(z.id)}">Kein Ticketkauf</button></div>`}</div>
      <span class="v2-badge ${OFC_ZUO[z.zuordnung][0]}">${OFC_ZUO[z.zuordnung][1]}</span></div>`;
  };
  const offen = OFC_Z.zahlungen.filter(z => z.zuordnung === "offen"), zu = OFC_Z.zahlungen.filter(z => z.spiel), ign = OFC_Z.zahlungen.filter(z => z.zuordnung === "ignoriert");
  $("#v2-app").innerHTML = kopf + `<div class="v2-grid">
      <div class="v2-tile w12"><div class="v2-tile-h"><span class="t">Zuordnen (${offen.length})</span></div>${offen.map(zeile).join("") || emptyRow("Alles zugeordnet.")}</div>
      <div class="v2-tile w12"><div class="v2-tile-h"><span class="t">Zugeordnet (${zu.length})</span></div>${zu.map(zeile).join("") || emptyRow(OFC_Z.zahlungen.length ? "Noch nichts zugeordnet." : "Noch keine Zahlungen – oben „Aus Postfach holen“.")}</div>
      ${ign.length ? `<div class="v2-tile w12"><div class="v2-tile-h"><span class="t">Kein Ticketkauf (${ign.length})</span></div>${ign.map(zeile).join("")}</div>` : ""}
    </div><div class="v2-sub" style="margin-top:8px">Nur deine eigenen PayPal-Zahlungen an Eventim/HSV · getrennt von der Buchhaltung · LUNA prüft alle 15 Minuten.</div>`;
}
async function ofcZahlZu(el, ignorieren) {
  const id = el.dataset.id; let spiel = el.dataset.val || "";
  if (spiel === "?") { const s = document.getElementById("zs-" + id); spiel = s ? s.value : ""; }
  const r = await jpost(`/api/ofc/zahlung/${encodeURIComponent(id)}/zuordnen`, ignorieren ? { ignorieren: true } : { spiel });
  if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler.");
  return renderOfcZahlungen();
}
async function ofcZahlHolen() {
  openModal("📬 Zahlungen aus dem Postfach", `<div class="v2-empty">Lese die PayPal-Mails … (dauert einige Sekunden)</div>`);
  const v = await jget("/api/ofc/zahlungen/vorschau");
  if (!v || !v.ok) return openModal("📬 Zahlungen aus dem Postfach", `<div class="v2-msg err">${esc((v && v.hinweis) || "Keine Verbindung.")}</div>`);
  openModal("📬 Zahlungen aus dem Postfach", `<div class="v2-sub">Vorschau – noch nichts gespeichert. Neu: ${v.neu.length}, davon ${v.auto} automatisch zugeordnet, ${v.offen} zum Zuordnen.</div>
    ${v.neu.filter(z => z.zuordnung !== "info").map(z => `<div class="v2-kv"><span>${esc(datumDe(z.datum))} · ${esc(z.haendler || "PayPal")} · ${esc(OFC_ZART[z.art] || z.art)}</span><b>${esc(cent2eur(z.betrag_cent))} · ${z.spiel ? "→ " + esc(z.spiel) : "zuordnen"}</b></div>`).join("") || emptyRow("Keine neuen Zahlungen.")}
    <div class="v2-card-actions">${v.neu.length ? `<button class="v2-btn pri" data-act="ofc-zahl-holen-ok">Übernehmen</button>` : ""}</div><div class="v2-msg" id="ofc-zahl-msg"></div>`);
}
async function ofcZahlHolenOk(el) {
  el.disabled = true;
  const r = await jpost("/api/ofc/zahlungen/abholen", { bestaetigt: true }); el.disabled = false;
  if (!r || r.ok === false) { $("#ofc-zahl-msg").className = "v2-msg err"; $("#ofc-zahl-msg").textContent = (r && r.hinweis) || "Fehler."; return; }
  closeModal(); return renderOfcZahlungen();
}
/* OFC_ROADMAP O3: Neue Bestellungen aus dem Postfach (HSV-Mails); läuft auch automatisch alle 15 Minuten */
const OFC_POST_STATUS = { neu: ["ok", "neues Spiel"], ergaenzen: ["wartet", "ergänzen"], vorhanden: ["neutral", "schon da"], wartet: ["warn", "wartet"], verworfen: ["neutral", "verworfen"] };
async function ofcPost() {
  openModal("📬 Postfach", `<div class="v2-empty">Lese die HSV-Mails im Postfach moin@ … (dauert einige Sekunden)</div>`);
  const v = await jget("/api/ofc/post/vorschau");
  if (!v || !v.ok) return openModal("📬 Postfach", `<div class="v2-msg err">${esc((v && v.hinweis) || "Keine Verbindung.")}</div>`);
  const zeile = (b) => `<div class="v2-list-row"><span class="v2-badge ${OFC_POST_STATUS[b.status][0]}">${OFC_POST_STATUS[b.status][1]}</span>
      <div class="grow"><b class="v2-umbruch">${esc(b.spiel || "Bestellung " + b.rechnungsnr)}</b>
        <small>${[b.spieltag ? datumDe(b.spieltag) : "", "Rechnung " + b.rechnungsnr, b.ordner ? "Ordner „" + b.ordner + "“" : "", `${b.tickets_in_mails} Ticket-PDF(s) in Mails`].filter(Boolean).map(esc).join(" · ")}</small>
        ${b.dateien_neu.length ? `<small class="v2-umbruch">Neu: ${esc(b.dateien_neu.join(", "))}</small>` : ""}
        ${b.hinweis ? `<div class="v2-ofc-hinweise"><span class="v2-badge warn">${esc(b.hinweis)}</span></div>` : ""}</div></div>`;
  openModal("📬 Postfach", `<div class="v2-sub">Vorschau aus ${v.mails} HSV-Mail(s) mit PDF – noch nichts angelegt. Dateien werden nur neu angelegt, nie überschrieben oder gelöscht. LUNA prüft das Postfach außerdem alle 15 Minuten selbst.</div>
    <div style="margin-top:8px">${v.bestellungen.map(zeile).join("") || emptyRow("Keine HSV-Bestellungen in den letzten Wochen.")}</div>
    <div class="v2-card-actions">${v.dateien ? `<button class="v2-btn pri" data-act="ofc-post-ok">${v.dateien} Datei(en) anlegen</button>` : `<span class="v2-sub">Alles aktuell – nichts anzulegen.</span>`}</div><div class="v2-msg" id="ofc-post-msg"></div>`);
}
async function ofcPostOk(el) {
  el.disabled = true; $("#ofc-post-msg").textContent = "Lege an …";
  const r = await jpost("/api/ofc/post", { bestaetigt: true }); el.disabled = false;
  if (!r || r.ok === false) { $("#ofc-post-msg").className = "v2-msg err"; $("#ofc-post-msg").textContent = (r && r.hinweis) || "Fehler."; return; }
  closeModal(); return renderOfc(`Aus dem Postfach angelegt: ${r.geschrieben} Datei(en)${r.fehler && r.fehler.length ? `, ${r.fehler.length} nicht möglich` : ""}.`, !!(r.fehler && r.fehler.length));
}
async function ofcVerwerfen(sid) {
  if (!confirm(`Spiel „${sid}“ im Reiter ausblenden?\nOrdner und Dateien auf der NAS bleiben unverändert.`)) return;
  const r = await jpost(`/api/ofc/spiel/${encodeURIComponent(sid)}/verwerfen`, { bestaetigt: true });
  if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler.");
  closeModal(); return renderOfc("Spiel verworfen – Ordner auf der NAS ist unverändert.");
}
/* OFC_TICKETVERSAND TV1/TV2: Wallet-Links, Spieltag je Spiel */
async function ofcWalletKopie(nr, el) {
  const t = OFC_SP && OFC_SP.tickets.find(x => x.ticketnr === nr); if (!t || !t.wallet) return;
  try { await navigator.clipboard.writeText(t.wallet); const alt = el.innerHTML; el.textContent = "✓ kopiert"; setTimeout(() => { el.innerHTML = alt; }, 1500); }
  catch { prompt("Wallet-Link (kopieren):", t.wallet); }
}
async function ofcWalletHand(nr) {
  const url = prompt("Wallet-Link für Ticket " + nr + " einfügen (https://…):", ""); if (url == null) return;
  const r = await jpost(`/api/ofc/ticket/${encodeURIComponent(nr)}/wallet`, { bestaetigt: true, url });
  if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler.");
  return ofcSpiel(OFC_SP.spiel.id);
}
async function ofcWalletHolen(el) {
  if (el) { el.disabled = true; el.textContent = "Hole Wallet-Links …"; }
  const r = await jpost("/api/ofc/wallet/abholen", { tage: 365 });
  return renderOfc(r && r.ok ? `Wallet-Links aus den HSV-Mails der letzten ${r.tage} Tage: ${r.neu} neu zugeordnet, ${r.unveraendert} schon vorhanden.` : ((r && r.hinweis) || "Abruf nicht möglich."), !(r && r.ok));
}
async function ofcSpieltag(sid, alt) {
  const k = prompt("Spieltag für den Verwendungszweck:\n1–34 = Bundesliga-Spieltag, P1–P6 = Pokalrunde, S1, S2 … = sonstiges Spiel.\nLeer lassen = aus dem Spielplan.", alt || ""); if (k == null) return;
  const r = await jpost(`/api/ofc/spiel/${encodeURIComponent(sid)}/spieltag`, { kennung: k });
  if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler.");
  return ofcSpiel(sid);
}
/* OFC_ROADMAP O2: Namen je Ticket ändern, Datei umbenennen (Vorschau, Bestätigung, Rückgängig; nie löschen) */
let OFC_SP = null, OFC_NAMEN = null, _ofcNameTimer = null;
/* OFC_TICKETVERSAND TV3b: Person am Ticket = Mitglied (aus der Liste) oder externe Person (Vorname, Nachname, E-Mail, G<Nr>) */
let OFC_PERSONEN = [], OFC_EXTERN = [], OFC_WAHL = null;
const ofcPersonText = (p) => `${p.name} (Nr. ${p.nummer})`;
const ofcExternText = (p) => `${`${p.vorname || ""} ${p.nachname || ""}`.trim()} (${p.id}, extern)`;
async function ofcName(nr) {
  const tk = OFC_SP && OFC_SP.tickets.find(x => x.ticketnr === nr); if (!tk) return;
  if (!OFC_NAMEN) { const r = await jget("/api/ofc/namen"); OFC_NAMEN = (r && r.namen) || []; OFC_PERSONEN = (r && r.personen) || []; OFC_EXTERN = (r && r.extern) || []; OFC_UEBER = (r && r.bestellt_ueber) || {}; }
  OFC_WAHL = null; OFC_INH = tk.begleit ? (tk.inhaber || "") : "";
  let vn = "", nn = "", mail = "";
  const z = (tk.mitglied || "").trim();
  if (z) {
    const p = z.startsWith("G") ? OFC_EXTERN.find(x => x.id === z) : OFC_PERSONEN.find(x => x.nummer === z);
    if (p) { OFC_WAHL = { typ: z.startsWith("G") ? "extern" : "mitglied", id: z }; vn = p.vorname || ""; nn = p.nachname || ""; mail = p.email || ""; }
    else OFC_WAHL = { typ: "mitglied", id: z };
  }
  // Beim Oeffnen bleibt der Name auf dem Ticket (keine ungewollte Umbenennung); der Name der Person greift nur bei aktiver Auswahl
  if (tk.name && `${vn} ${nn}`.trim() !== tk.name.trim()) { const t = tk.name.trim().split(/\s+/); vn = t[0] || ""; nn = t.slice(1).join(" "); }
  if (!vn && !nn) { const t = (tk.name || "").trim().split(/\s+/); vn = t[0] || ""; nn = t.slice(1).join(" "); }
  const opt = [...OFC_PERSONEN.map(ofcPersonText), ...OFC_EXTERN.map(ofcExternText)];
  const ueL = (tk.uebertragungen || []).slice(-1)[0];
  const la = tk.letzte_aenderung && !(ueL && (tk.letzte_aenderung.seq || 0) < (ueL.seq || 0)) ? tk.letzte_aenderung : null;   // MP1: nach Uebertragung nur „Zurück an …“
  openModal(`✏️ Ticket ${tk.ticketnr}`, `<div class="v2-sub">${esc(OFC_SP.spiel.spiel)}${tk.block ? " · Block " + esc(tk.block) : ""}${tk.reihe && tk.reihe !== "-" ? " · Reihe " + esc(tk.reihe) : ""}${tk.sitz && tk.sitz !== "-" ? " · Sitz " + esc(tk.sitz) : ""}</div>
    <label class="v2-feld" style="margin-top:10px"><small>Mitglied oder bekannte Person suchen</small>
      <input id="ofc-such" class="v2-inp" style="width:100%;box-sizing:border-box" list="ofc-namen-dl" autocomplete="off" placeholder="Name oder Nummer tippen und auswählen"></label>
    <datalist id="ofc-namen-dl">${opt.map(n => `<option value="${esc(n)}">`).join("")}</datalist>
    <div id="ofc-wahl" style="margin:6px 0"></div>
    <div id="ofc-vorschlag"></div>
    <label class="v2-ofc-check" id="ofc-begleit-zeile"><input type="checkbox" id="ofc-begleit"${tk.begleit ? " checked" : ""}>
      <span>🎟 <b>Begleitkarte</b> – die Karte ist für jemand anderen. Zahlungsbitte und Tickets gehen an die gewählte Person.</span></label>
    <div id="ofc-begleit-box" hidden><label class="v2-feld"><small>Begleitperson aus der Liste (optional, sonst nur Namen eintragen)</small>
      <input id="ofc-inh-such" class="v2-inp" style="width:100%;box-sizing:border-box" list="ofc-namen-dl" autocomplete="off" placeholder="Name oder Nummer tippen und auswählen"></label>
      <div id="ofc-inh" style="margin:6px 0"></div></div>
    <div class="v2-ofc-person">
      <label class="v2-feld"><small>Vorname</small><input id="ofc-vn" class="v2-inp" autocomplete="off" value="${esc(vn)}"></label>
      <label class="v2-feld"><small>Nachname</small><input id="ofc-nn" class="v2-inp" autocomplete="off" value="${esc(nn)}"></label>
      <label class="v2-feld ofc-voll"><small>E-Mail (für Zahlungsbitte und Tickets)</small><input id="ofc-mail" class="v2-inp" type="email" autocomplete="off" value="${esc(mail)}"></label>
    </div>
    <div class="v2-sub" id="ofc-person-hinweis">Ohne Mitglied: Vorname, Nachname und E-Mail eintragen – LUNA merkt sich die Person (Nummer „G…“) für das nächste Mal. Nur ein Name (z. B. „Frei“) geht auch, dann gibt es keine Zahlungsbitte.</div>
    <div id="ofc-name-vs" class="v2-ofc-vorschau"></div>
    <div class="v2-card-actions"><button class="v2-btn pri" id="ofc-name-ok" data-act="ofc-name-ok" data-id="${esc(nr)}" disabled>Speichern</button>
      ${la ? `<button class="v2-btn" data-act="ofc-name-rueck" data-id="${esc(nr)}">↩︎ Rückgängig</button>` : ""}
      ${tk.mitglied ? `<button class="v2-btn" data-act="ofc-ue" data-id="${esc(nr)}" title="Ticket an eine andere Person übertragen (mit Grund und Verlauf)">🔁 Übertragen</button>` : ""}
      ${(tk.uebertragungen || []).length ? `<button class="v2-btn" data-act="ofc-ue" data-id="${esc(nr)}" data-val="zurueck" title="Letzte Übertragung zurück an die vorige Person">↩︎ Zurück an ${esc(tk.uebertragungen[tk.uebertragungen.length - 1].von_name || tk.uebertragungen[tk.uebertragungen.length - 1].von_nummer)}</button>` : ""}</div>
    ${la ? `<div class="v2-sub">Letzte Änderung ${esc(zeit(la.ts))}: „${esc(la.name_alt || "ohne Namen")}“ → „${esc(la.name_neu || "ohne Namen")}“</div>` : ""}
    <div class="v2-msg" id="ofc-name-msg"></div>`);
  const neu = () => { clearTimeout(_ofcNameTimer); _ofcNameTimer = setTimeout(() => ofcNameVorschau(nr), 250); };
  $("#ofc-such").addEventListener("input", (ev) => {
    const w = ev.target.value.trim();
    const m = OFC_PERSONEN.find(p => ofcPersonText(p) === w), e = OFC_EXTERN.find(p => ofcExternText(p) === w);
    if (!m && !e) return;
    OFC_WAHL = m ? { typ: "mitglied", id: m.nummer } : { typ: "extern", id: e.id };
    const p = m || e;
    if (!ofcBegleit()) { $("#ofc-vn").value = p.vorname || (m ? m.name.split(" ")[0] : ""); $("#ofc-nn").value = p.nachname || (m ? m.name.split(" ").slice(1).join(" ") : ""); }
    $("#ofc-mail").value = p.email || ""; ev.target.value = ""; ofcWahlZeigen(); neu();
  });
  $("#ofc-inh-such").addEventListener("input", (ev) => {
    const w = ev.target.value.trim();
    const m = OFC_PERSONEN.find(p => ofcPersonText(p) === w), e = OFC_EXTERN.find(p => ofcExternText(p) === w);
    if (!m && !e) return;
    OFC_INH = m ? m.nummer : e.id;
    $("#ofc-vn").value = m ? (m.vorname || m.name.split(" ")[0]) : (e.vorname || ""); $("#ofc-nn").value = m ? (m.nachname || m.name.split(" ").slice(1).join(" ")) : (e.nachname || "");
    ev.target.value = ""; ofcWahlZeigen(); neu();
  });
  $("#ofc-begleit").addEventListener("change", (ev) => {
    if (ev.target.checked && !tk.begleit) { $("#ofc-vn").value = ""; $("#ofc-nn").value = ""; }
    if (!ev.target.checked) { OFC_INH = ""; const p = ofcWahlPerson(); if (p) { $("#ofc-vn").value = p.vorname || ""; $("#ofc-nn").value = p.nachname || ""; } }
    ofcWahlZeigen(); neu();
  });
  ["#ofc-vn", "#ofc-nn", "#ofc-mail"].forEach(s => $(s).addEventListener("input", neu));
  ofcWahlZeigen(); ofcNameVorschau(nr);
}
/* OFC_PORTAL MP1a: Begleitkarte -- Besteller (zahlt, bekommt die Mails) und Inhaber (Name auf dem Ticket) getrennt */
let OFC_INH = "", OFC_UEBER = {};
const ofcBegleit = () => !!($("#ofc-begleit") && $("#ofc-begleit").checked && OFC_WAHL);
function ofcWahlPerson() {
  if (!OFC_WAHL) return null;
  const p = OFC_WAHL.typ === "mitglied" ? OFC_PERSONEN.find(x => x.nummer === OFC_WAHL.id) : OFC_EXTERN.find(x => x.id === OFC_WAHL.id);
  return p ? { vorname: p.vorname || (p.name || "").split(" ")[0], nachname: p.nachname || (p.name || "").split(" ").slice(1).join(" "), email: p.email || "" } : null;
}
const ofcPersonName = (id) => { const m = OFC_PERSONEN.find(x => x.nummer === id), e = OFC_EXTERN.find(x => x.id === id);
  return m ? m.name : e ? `${e.vorname || ""} ${e.nachname || ""}`.trim() : ""; };
function ofcVorschlagZeigen() {
  const el = $("#ofc-vorschlag"); if (!el) return;
  let v = null;
  if (OFC_WAHL && !ofcBegleit()) {
    const ueber = OFC_UEBER[OFC_WAHL.id];                          // E14: bestellt meist ueber ...
    const ex = OFC_WAHL.typ === "extern" && OFC_EXTERN.find(x => x.id === OFC_WAHL.id);
    const gleich = ex && ex.email && OFC_PERSONEN.find(p => (p.email || "").toLowerCase() === ex.email.toLowerCase());
    if (ueber && ueber !== OFC_WAHL.id) v = { besteller: ueber, text: `Bestellt meist über Nr. ${ueber} (${ofcPersonName(ueber)}).` };
    else if (gleich) v = { besteller: gleich.nummer, text: `Gleiche E-Mail wie Nr. ${gleich.nummer} (${gleich.name}).` };
  }
  el.innerHTML = v ? `<div class="v2-msg">${esc(v.text)} <button class="v2-btn sm" data-act="ofc-begleit-vorschlag" data-id="${esc(v.besteller)}">🎟 Als Begleitkarte von Nr. ${esc(v.besteller)}</button></div>` : "";
}
function ofcBegleitVorschlag(besteller) {
  const inh = OFC_WAHL ? OFC_WAHL.id : "";
  OFC_WAHL = { typ: besteller.startsWith("G") ? "extern" : "mitglied", id: besteller }; OFC_INH = inh;
  $("#ofc-begleit").checked = true; const p = ofcWahlPerson(); $("#ofc-mail").value = p ? p.email : "";
  ofcWahlZeigen(); const b = $("#ofc-name-ok"); if (b) ofcNameVorschau(b.dataset.id);
}
function ofcWahlZeigen() {
  const el = $("#ofc-wahl"); if (!el) return;
  const mg = OFC_WAHL && OFC_WAHL.typ === "mitglied", bg = ofcBegleit();
  ["#ofc-vn", "#ofc-nn"].forEach(s => { const i = $(s); if (i) i.readOnly = mg && !bg; });
  const mi = $("#ofc-mail"); if (mi) { mi.readOnly = mg || bg; mi.closest("label").hidden = bg; }
  const bz = $("#ofc-begleit-zeile"); if (bz) bz.hidden = !OFC_WAHL;
  const bb = $("#ofc-begleit-box"); if (bb) bb.hidden = !bg;
  const ph = $("#ofc-person-hinweis"); if (ph) ph.hidden = bg;
  const ih = $("#ofc-inh"); if (ih) ih.innerHTML = bg && OFC_INH ? `<span class="v2-badge neutral">👤 Begleitperson ${esc(OFC_INH.startsWith("G") ? OFC_INH + " (extern)" : "Nr. " + OFC_INH)}${ofcPersonName(OFC_INH) ? " – " + esc(ofcPersonName(OFC_INH)) : ""}</span>
      <button class="v2-btn sm" data-act="ofc-inh-weg" aria-label="Begleitperson lösen">✕</button>` : "";
  ofcVorschlagZeigen();
  el.innerHTML = OFC_WAHL ? `<span class="v2-badge ${mg ? "ok" : "neutral"}">${bg ? "💳 Besteller " : "👤 "}${mg ? (bg ? "" : "Mitglied ") + "Nr. " + esc(OFC_WAHL.id) + (bg ? " – " + esc(ofcPersonName(OFC_WAHL.id)) : " – Daten aus der Mitgliederliste") : "Person " + esc(OFC_WAHL.id) + " (extern)"}</span>
      <button class="v2-btn sm" data-act="ofc-wahl-weg" aria-label="Zuordnung lösen">✕ lösen</button>` : `<span class="v2-sub">Kein Mitglied gewählt.</span>`;
}
function ofcNameDaten() {
  const vn = ($("#ofc-vn") || {}).value || "", nn = ($("#ofc-nn") || {}).value || "", mail = (($("#ofc-mail") || {}).value || "").trim();
  const name = `${vn.trim()} ${nn.trim()}`.trim();
  if (ofcBegleit()) return { name, mitglied: OFC_WAHL.id, inhaber: { begleit: true, ref: OFC_INH } };
  if (OFC_WAHL && OFC_WAHL.typ === "mitglied") return { name, mitglied: OFC_WAHL.id };
  if (OFC_WAHL || mail) return { name, extern: { id: OFC_WAHL ? OFC_WAHL.id : "", vorname: vn.trim(), nachname: nn.trim(), email: mail } };
  return { name, mitglied: "" };
}
function ofcVsHtml(v) {
  if (!v) return `<div class="v2-msg err">Keine Verbindung.</div>`;
  const zeile = (l, a, b) => `<div class="v2-kv v2-ofc-feld"><span>${l}</span><b class="v2-umbruch">${a === b ? esc(a || "–") : `<s class="v2-sub">${esc(a || "–")}</s><br>→ ${esc(b || "–")}`}</b></div>`;
  return zeile("Name", v.name_alt || "ohne Namen", v.name_neu || "ohne Namen") + (v.datei_alt ? zeile("Datei auf der NAS", v.datei_alt, v.datei_neu) : "")
    + (v.hinweis && v.hinweis !== "Keine Änderung." ? `<div class="v2-msg ${v.ok ? "" : "err"}">${esc(v.hinweis)}</div>` : "");
}
async function ofcNameVorschau(nr) {
  if (!$("#ofc-vn")) return;
  const d = ofcNameDaten(), tk = OFC_SP && OFC_SP.tickets.find(x => x.ticketnr === nr);
  const v = await jget(`/api/ofc/ticket/${encodeURIComponent(nr)}/name/vorschau?name=${encodeURIComponent(d.name)}`);
  if (!$("#ofc-name-vs")) return;
  $("#ofc-name-vs").innerHTML = ofcVsHtml(v);
  const ex = d.extern && OFC_EXTERN.find(p => p.id === d.extern.id);
  const bg = !!(d.inhaber && d.inhaber.begleit);
  const personNeu = tk && ((!!tk.begleit !== bg) || (bg && (tk.inhaber || "") !== (d.inhaber.ref || "")) || (d.extern ? (!ex || ex.vorname !== d.extern.vorname || ex.nachname !== d.extern.nachname || (ex.email || "") !== d.extern.email || tk.mitglied !== ex.id)
    : (tk.mitglied || "") !== d.mitglied));
  $("#ofc-name-ok").disabled = !(v && v.ok && (v.umbenennen || v.name_neu !== v.name_alt || personNeu));
  $("#ofc-name-ok").textContent = v && v.umbenennen ? "Speichern und umbenennen" : "Speichern";
}
async function ofcNameOk(el, rueck) {
  const nr = el.dataset.id, m = $("#ofc-name-msg");
  if (rueck) {
    const v = await jget(`/api/ofc/ticket/${encodeURIComponent(nr)}/name/vorschau?rueckgaengig=1`);
    $("#ofc-name-vs").innerHTML = ofcVsHtml(v);
    if (!v || !v.ok) return;
    if (!confirm("Letzte Änderung rückgängig machen?" + (v.umbenennen ? `\nDatei: ${v.datei_alt} → ${v.datei_neu}` : ""))) return;
  }
  el.disabled = true; m.className = "v2-msg"; m.textContent = "Speichere …";
  const r = await jpost(`/api/ofc/ticket/${encodeURIComponent(nr)}/name`, rueck ? { bestaetigt: true, rueckgaengig: true } : { bestaetigt: true, ...ofcNameDaten() });
  el.disabled = false;
  if (!r || r.ok === false) { m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Fehler."; return; }
  OFC_NAMEN = null; await ofcSpiel(OFC_SP.spiel.id);
  if (AKTIV === "ofc" && !OFC_M_AKTIV) renderOfc();
}
/* OFC_MITGLIEDER MV0/MV1: eigenes Verzeichnis in LUNA – Import-Vorschau, Konflikte, einmaliger Import, Abgleich */
async function ofcVz() {
  openModal("🗂 LUNA-Verzeichnis", `<div class="v2-empty">Lade…</div>`);
  const a = await jget("/api/ofc/mitglieder/abgleich");
  if (!a || !a.ok) return openModal("🗂 LUNA-Verzeichnis", emptyRow((a && a.hinweis) || "Nicht erreichbar."));
  if (a.importiert) {
    return openModal("🗂 LUNA-Verzeichnis", `<div class="v2-msg ${a.abweichungen ? "" : "ok"}">${a.abweichungen ? `${a.abweichungen} Abweichung(en) zwischen Google-Tabelle und LUNA` : "✅ Google-Tabelle und LUNA stimmen überein"}</div>
      <div class="v2-kv"><span>Einträge in LUNA / in der Tabelle</span><b>${a.luna} / ${a.tabelle}</b></div>
      ${Object.entries(a.je_feld).map(([f, n]) => `<div class="v2-kv"><span>Abweichend: ${esc(f)}</span><b>${n}</b></div>`).join("")}
      ${a.zeilen.length ? `<div class="v2-sub" style="margin-top:6px">Zeilen der Tabelle: ${esc(a.zeilen.map(z => z.zeile + " (" + z.felder.join(", ") + ")").join(" · "))}</div>` : ""}
      <div class="v2-sub" style="margin-top:10px">Seit der Umstellung ist LUNA die Quelle für Beiträge, Zahlungsbitten, Ticketversand und Suche. Der Abgleich zeigt nur noch Unterschiede zur alten Google-Tabelle (Archiv) – Änderungen in LUNA erscheinen hier als Abweichung, das ist gewollt.</div>`);
  }
  const v = await jget("/api/ofc/mitglieder/import/vorschau");
  if (!v || !v.ok) return openModal("🗂 LUNA-Verzeichnis", emptyRow((v && v.hinweis) || "Nicht erreichbar."));
  const dopp = Object.entries(v.doppelte_nummern);
  openModal("🗂 Mitglieder in LUNA übernehmen", `<div class="v2-sub">Vorschau – noch nichts gespeichert. Danach liegen die Mitglieder in LUNA (Fanclub-Speicher auf der NAS, nur für dich, keine KI). Die Google-Tabelle bleibt unverändert.</div>
    <div class="v2-kv"><span>Mitglieder / Anfragen</span><b>${v.mitglieder} / ${v.anfragen}</b></div>
    ${Object.entries(v.mitgliedschaften).map(([k, n]) => `<div class="v2-kv"><span>${esc(k)}</span><b>${n}</b></div>`).join("")}
    <div class="v2-kv"><span>davon Vorstand</span><b>${v.vorstand}</b></div>
    <div class="v2-kv"><span>ohne E-Mail</span><b>${v.ohne_email}</b></div>
    ${dopp.length ? `<h3>Doppelte Mitgliedsnummern – wer behält die Nummer?</h3>` + dopp.map(([n, ps]) => `<div class="v2-ofc-feld" style="margin:6px 0"><b>Nr. ${esc(n)}</b>${ps.map(p => `<label style="display:block;margin:4px 0"><input type="radio" name="vz-${esc(n)}" value="${p.zeile}"> ${esc(p.name)} <small class="v2-sub">(${esc(p.email || "ohne E-Mail")}, Zeile ${p.zeile})</small></label>`).join("")}<small class="v2-sub">Die andere Person bekommt die nächste freie Nummer (ab ${esc(v.naechste_nummer)}).</small></div>`).join("") : ""}
    ${v.doppelte_namen.length ? `<div class="v2-msg">Doppelte Namen (nur Hinweis, evtl. Namensvettern): ${esc(v.doppelte_namen.join(", "))}</div>` : ""}
    ${v.unklar.length ? `<div class="v2-msg">Mitgliedschaft unklar (später in LUNA setzen): ${esc(v.unklar.map(u => u.name).join(", "))}</div>` : ""}
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-vz-ok">In LUNA übernehmen</button></div><div class="v2-msg" id="ofc-vz-msg"></div>`);
}
async function ofcVzOk(el) {
  const behalten = {}; document.querySelectorAll("#v2-modal input[type=radio]:checked").forEach(r => { behalten[r.name.slice(3)] = Number(r.value); });
  if (!confirm("Mitglieder jetzt einmalig in LUNA übernehmen?")) return;
  el.disabled = true; const m = $("#ofc-vz-msg"); m.className = "v2-msg"; m.textContent = "Übernehme …";
  const r = await jpost("/api/ofc/mitglieder/import", { bestaetigt: true, behalten });
  el.disabled = false;
  if (!r || !r.ok) { m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Fehler."; return; }
  m.className = "v2-msg ok"; m.textContent = `${r.uebernommen} Einträge übernommen.` + (r.neue_nummern.length ? " Neue Nummern: " + r.neue_nummern.map(x => `${x.alt} → ${x.neu}`).join(", ") : "");
  setTimeout(ofcVz, 1500);
}
/* OFC_ROADMAP OM: Mitgliederliste (Google-Forms-Tabelle, nur lesend, nichts gespeichert, keine KI) */
const OFC_M = { daten: null, suche: "", ansicht: "mitglied" };
let OFC_M_AKTIV = false;
/* OFC_KASSE_ROADMAP KA0/KA2: Beiträge je Jahr – Soll aus der Mitgliederliste (nur lesend), bezahlt aus PayPal-Eingängen,
   offen mit Text zum Kopieren (LUNA schreibt niemandem), per Klick bezahlt/erlassen, Export CSV/PDF */
const OFC_B = { jahr: new Date().getFullYear() + (new Date().getMonth() >= 10 ? 1 : 0), daten: null, filter: "offen", suche: "" };
const OFC_BST = { bezahlt: ["ok", "bezahlt"], teilweise: ["warn", "teilweise"], offen: ["warn", "offen"], erlassen: ["neutral", "erlassen"],
  frei: ["neutral", "kostenfrei"], nicht_erfasst: ["neutral", "nicht erfasst"] };
async function renderOfcBeitraege(neu) {
  OFC_M_AKTIV = true;
  const kopf = secHead("🎫 OFC · Beiträge", `<button class="v2-btn" data-act="ofc-zurueck">← Spiele</button> <button class="v2-btn" data-act="ofc-b-jahr" data-val="-1">‹ ${OFC_B.jahr - 1}</button> <button class="v2-btn" data-act="ofc-b-jahr" data-val="1">${OFC_B.jahr + 1} ›</button> <button class="v2-btn" data-act="ofc-b-neu">🔄 Neu laden</button>`);
  if (!OFC_B.daten || OFC_B.daten.jahr !== OFC_B.jahr || neu) { $("#v2-app").innerHTML = kopf + `<div class="v2-empty">Lese die Mitgliederliste …</div>`; OFC_B.daten = await jget(`/api/ofc/beitraege?jahr=${OFC_B.jahr}` + (neu ? "&neu=1" : "")); }
  const d = OFC_B.daten;
  if (!d || !d.ok) { OFC_B.daten = null; $("#v2-app").innerHTML = kopf + `<div class="v2-msg err">${esc((d && d.hinweis) || "Mitgliederliste nicht erreichbar.")}</div>`; return; }
  const s = d.summen, st = d.stand, n = (f) => d.mitglieder.filter(f).length;
  const tab = (k, l, z) => `<button class="v2-btn ${OFC_B.filter === k ? "pri" : ""}" data-act="ofc-b-filter" data-id="${k}">${l} (${z})</button>`;
  $("#v2-app").innerHTML = kopf + `<div class="v2-grid">
      ${tile("Soll " + d.jahr, `<div class="v2-kpi">${esc(cent2eur(d.erfasst ? st.soll_cent : s.soll_cent))}</div><div class="v2-sub">${s.beitragspflichtig} beitragspflichtig · fällig 01.01.${d.jahr}</div>`, "v2-ofc-kpi")}
      ${d.erfasst ? tile("Bezahlt", `<div class="v2-kpi">${esc(cent2eur(st.bezahlt_cent))}</div><div class="v2-sub">${st.bezahlt} Mitglieder · Quote ${st.quote} %</div>`, "v2-ofc-kpi")
        + tile("Offen", `<div class="v2-kpi">${esc(cent2eur(st.offen_cent))}</div><div class="v2-sub">${st.offen + st.teilweise} Mitglieder${st.ueberfaellig ? ` · <b>${st.ueberfaellig} seit über 4 Wochen</b>` : ""}</div>`, "v2-ofc-kpi")
        : tile("Nicht erfasst", `<div class="v2-kpi">–</div><div class="v2-sub">Beiträge vor ${d.start_jahr} liefen vor LUNA</div>`, "v2-ofc-kpi")}
      ${tile("Mitglieder", `<div class="v2-kpi">${s.mitglieder}</div><div class="v2-sub">Gold ${s.gold} · kostenfrei ${s.standard} · Förder ${s.foerder} · Vorstand ${s.vorstand}${s.unbekannt ? " · unklar " + s.unbekannt : ""}</div>`, "v2-ofc-kpi")}
      <div class="v2-tile w12"><div class="v2-card-actions" style="margin:0 0 8px">${d.erfasst ? tab("offen", "Offen", n(x => x.offen_cent > 0)) + " " + tab("bezahlt", "Bezahlt", n(x => x.status === "bezahlt")) + " " : ""}${tab("pflichtig", "Beitragspflichtig", s.beitragspflichtig)} ${tab("hinweis", "Mit Hinweis", n(x => x.hinweise.length))} ${tab("alle", "Alle", s.mitglieder)}
          <a class="v2-btn" href="/api/ofc/beitraege/export.pdf?jahr=${d.jahr}" target="_blank" rel="noopener">📄 PDF</a> <a class="v2-btn" href="/api/ofc/beitraege/export.csv?jahr=${d.jahr}">⬇︎ CSV</a></div>
        ${d.hinweise.length ? `<div class="v2-ofc-hinweise" style="margin-bottom:8px">${d.hinweise.map(h => `<span class="v2-badge warn">${esc(h)}</span>`).join("")}</div>` : ""}
        <input id="ofc-b-suche" class="v2-inp" style="width:100%;box-sizing:border-box" type="search" autocomplete="off" placeholder="Name oder Nummer suchen" value="${esc(OFC_B.suche)}">
        <div id="ofc-b-liste" style="margin-top:8px"></div></div>
    </div><div class="v2-sub" style="margin-top:8px">Soll aus ${d.blatt === "LUNA-Verzeichnis" ? "dem LUNA-Verzeichnis (👥 Mitglieder)" : "der Tabelle „Mitgliedschaftsanfrage“ (nur lesend)"} · Kalenderjahr, fällig 01.01. · Gold 40 € · Eintritt im Jahr anteilig ab Beitrittsmonat · bezahlt aus den PayPal-Eingängen (💶) · erfasst ab ${d.start_jahr} · gelesen ${esc(zeit(d.gelesen))} · LUNA schreibt niemandem.</div>`;
  const q = $("#ofc-b-suche"); q.addEventListener("input", () => { OFC_B.suche = q.value; ofcBListe(); });
  if (!d.erfasst && ["offen", "bezahlt"].includes(OFC_B.filter)) OFC_B.filter = "pflichtig";
  ofcBListe();
}
function ofcBListe() {
  const d = OFC_B.daten, q = OFC_B.suche.trim().toLowerCase(), el = $("#ofc-b-liste"); if (!d || !el) return;
  const f = OFC_B.filter;
  const liste = d.mitglieder.filter(x => f === "alle" || (f === "hinweis" ? x.hinweise.length : f === "offen" ? x.offen_cent > 0 : f === "bezahlt" ? x.status === "bezahlt" : x.soll_cent > 0))
    .filter(x => !q || [x.name, x.nummer].some(v => (v || "").toLowerCase().includes(q)));
  el.innerHTML = liste.map(x => { const i = d.mitglieder.indexOf(x), b = OFC_BST[x.status] || ["neutral", x.status || ""];
    return `<div class="v2-list-row">
      <span class="v2-badge neutral">${esc(x.nummer)}</span>
      <div class="grow"><b class="v2-umbruch">${esc(x.name || "–")}</b>
        <small>${[x.art_text, x.seit ? "seit " + datumDe(x.seit) : "", x.anteilig ? "anteilig, fällig " + datumDe(x.faellig) : "",
          ...(x.zahlungen || []).map(z => "💶 " + datumDe(z.datum) + " " + cent2eur(z.cent) + (z.name && z.name !== x.name ? " von " + z.name : "")),
          x.status_hand ? "per Klick: " + x.status_hand : ""].filter(Boolean).map(esc).join(" · ")}</small>
        ${x.hinweise.length || x.ueberfaellig ? `<div class="v2-ofc-hinweise">${x.ueberfaellig ? `<span class="v2-badge warn">seit über 4 Wochen offen</span>` : ""}${x.hinweise.map(h => `<span class="v2-badge warn">${esc(h)}</span>`).join("")}</div>` : ""}
        ${d.erfasst && x.soll_cent ? `<div class="v2-ofc-zuordnen">${x.text ? `<button class="v2-btn sm" data-act="ofc-b-kopieren" data-val="${i}">📋 Erinnerung</button>` : ""}
          ${x.status !== "bezahlt" && x.status !== "erlassen" ? `<button class="v2-btn sm" data-act="ofc-b-setzen" data-id="${esc(x.nummer)}" data-val="bezahlt">✓ bezahlt</button> <button class="v2-btn sm" data-act="ofc-b-setzen" data-id="${esc(x.nummer)}" data-val="erlassen">Erlassen</button>` : ""}
          ${x.status_hand && x.status_hand !== "offen" ? `<button class="v2-btn sm" data-act="ofc-b-setzen" data-id="${esc(x.nummer)}" data-val="offen">↩︎ zurücksetzen</button>` : ""}</div>` : ""}</div>
      <div style="text-align:right"><b>${esc(cent2eur(x.offen_cent > 0 ? x.offen_cent : x.soll_cent))}</b><br><span class="v2-badge ${b[0]}">${esc(b[1])}</span></div></div>`; }).join("")
    || emptyRow(q ? "Kein Treffer." : f === "offen" ? "Keine offenen Beiträge." : "Keine Einträge.");
}
async function ofcBKopieren(i, el) {
  const x = OFC_B.daten && OFC_B.daten.mitglieder[Number(i)]; if (!x || !x.text) return;
  try { await navigator.clipboard.writeText(x.text); const o = el.textContent; el.textContent = "✓ kopiert"; setTimeout(() => { el.textContent = o; }, 1500); }
  catch (e) { openModal("📋 Erinnerung kopieren", `<textarea class="v2-inp" style="width:100%;min-height:160px;box-sizing:border-box">${esc(x.text)}</textarea>`); }
}
async function ofcBSetzen(nummer, status) {
  const x = OFC_B.daten.mitglieder.find(m => m.nummer === nummer); if (!x) return;
  const t = { bezahlt: "als bezahlt markieren (z. B. vor der Erfassung bezahlt)", erlassen: "erlassen", offen: "zurücksetzen" }[status];
  if (!confirm(`Beitrag ${OFC_B.jahr} von ${x.name} ${t}?`)) return;
  const r = await jpost("/api/ofc/beitrag", { nummer, jahr: OFC_B.jahr, status, bestaetigt: true });
  if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler.");
  return renderOfcBeitraege();
}
/* OFC_KASSE_ROADMAP KA3: Kassenbuch (nur PayPal) – Buchungen aus Eingängen, eigenen Zahlungen und Handbuchungen */
const OFC_K = { jahr: 0, kat: "", suche: "", daten: null };
const eurZuCent = (s) => { const t = String(s || "").replace(/[^0-9,.-]/g, ""); if (!t) return NaN; const n = t.includes(",") ? t.replace(/\./g, "").replace(",", ".") : t; return Math.round(parseFloat(n) * 100); };
async function renderOfcKasse(meldung) {
  OFC_M_AKTIV = true;
  const jahrNav = OFC_K.jahr ? `<button class="v2-btn" data-act="ofc-k-jahr" data-val="${OFC_K.jahr - 1}">‹ ${OFC_K.jahr - 1}</button> <button class="v2-btn" data-act="ofc-k-jahr" data-val="0">Alle</button> <button class="v2-btn" data-act="ofc-k-jahr" data-val="${OFC_K.jahr + 1}">${OFC_K.jahr + 1} ›</button>`
    : `<button class="v2-btn" data-act="ofc-k-jahr" data-val="${new Date().getFullYear()}">Jahr ${new Date().getFullYear()}</button>`;
  const kopf = secHead("💰 OFC · Kasse" + (OFC_K.jahr ? " " + OFC_K.jahr : ""), `<button class="v2-btn" data-act="ofc-zurueck">← Spiele</button> ${jahrNav} <button class="v2-btn pri" data-act="ofc-k-neu">＋ Buchung</button> <button class="v2-btn" data-act="ofc-k-start">Anfangsbestand</button> <span id="ofc-k-extra"></span>`);
  const d = OFC_K.daten = await jget("/api/ofc/kasse" + (OFC_K.jahr ? "?jahr=" + OFC_K.jahr : ""));
  if (!d || !d.ok) { $("#v2-app").innerHTML = kopf + emptyRow("Kasse nicht erreichbar."); return; }
  const a = d.anfangsbestand;
  const kats = Object.entries(d.kategorien).map(([k, l]) => `<option value="${k}" ${OFC_K.kat === k ? "selected" : ""}>${esc(l)}</option>`).join("");
  $("#v2-app").innerHTML = kopf + (meldung ? `<div class="v2-msg ok">${esc(meldung)}</div>` : "") + `<div class="v2-grid">
      ${tile("Kassenstand", d.kassenstand_cent === null ? `<div class="v2-kpi">–</div><div class="v2-sub"><a href="#" data-act="ofc-k-start">Anfangsbestand eintragen</a>, dann rechnet LUNA den Stand</div>`
        : `<div class="v2-kpi">${esc(cent2eur(d.kassenstand_cent))}</div><div class="v2-sub">PayPal · ab ${esc(datumDe(a.datum))} mit ${esc(cent2eur(a.betrag_cent))}</div>`, "v2-ofc-kpi")}
      ${tile("Einnahmen" + (OFC_K.jahr ? " " + OFC_K.jahr : ""), `<div class="v2-kpi">${esc(cent2eur(d.einnahmen_cent))}</div><div class="v2-sub">gebucht</div>`, "v2-ofc-kpi")}
      ${tile("Ausgaben" + (OFC_K.jahr ? " " + OFC_K.jahr : ""), `<div class="v2-kpi">${esc(cent2eur(Math.abs(d.ausgaben_cent)))}</div><div class="v2-sub">gebucht</div>`, "v2-ofc-kpi")}
      ${tile("Vorgemerkt", `<div class="v2-kpi">${esc(cent2eur(Math.abs(d.vorgemerkt_cent)))}</div><div class="v2-sub">„Später bezahlen“ noch nicht abgebucht</div>`, "v2-ofc-kpi")}
      ${(d.auslagen || []).length ? `<div class="v2-tile w12"><div class="v2-tile-h"><span class="t">Auslagen – der OFC schuldet dir ${esc(cent2eur(d.auslagen_offen_cent))}</span></div>
        ${d.verfuegbar_cent === null || d.verfuegbar_cent === undefined ? "" : `<div class="v2-kv"><span>Kassenstand nach Auslagen</span><b>${esc(cent2eur(d.verfuegbar_cent))}</b></div>`}
        <div class="v2-sub">Privat oder bar bezahlt – kein Abgang vom PayPal-Konto. Zahlst du dir das Geld aus der Kasse zurück, ordne die Buchung im Spiel unter „Eigene Zahlung“ zu; sie zählt dann als Ausgabe Tickets.</div>
        ${d.auslagen.map(x => `<div class="v2-list-row v2-ofc-zeile"><div class="v2-ofc-datum"><b>${esc(datumDe(x.datum))}</b><small>${esc(cent2eur(x.betrag_cent))}</small></div>
          <div class="grow"><b class="v2-umbruch"><a href="#" data-act="ofc-spiel" data-id="${esc(x.spiel_id)}">${esc(x.spiel)}</a></b><small class="v2-umbruch">${esc(OFC_WEGE[x.weg] || "")}${x.notiz ? " – " + esc(x.notiz) : ""}${x.erstattet ? " · erstattet am " + esc(datumDe(x.erstattung.datum)) : ""}</small></div>
          <span class="v2-badge ${x.erstattet ? "ok" : "warn"}">${x.erstattet ? "erstattet" : "offen"}</span></div>`).join("")}</div>` : ""}
      <div class="v2-tile w12"><div class="v2-tile-h"><span class="t">Nach Kategorie</span></div>
        ${d.je_kategorie.map(k => `<div class="v2-kv"><span><a href="#" data-act="ofc-k-filter" data-val="${k.kategorie}">${esc(k.text)}</a></span><b>${k.einnahmen_cent ? "+" + esc(cent2eur(k.einnahmen_cent)) : ""}${k.einnahmen_cent && k.ausgaben_cent ? " · " : ""}${k.ausgaben_cent ? "−" + esc(cent2eur(Math.abs(k.ausgaben_cent))) : ""}</b></div>`).join("") || emptyRow("Noch keine Buchungen.")}
        ${d.nicht_zugeordnet ? `<div class="v2-sub" style="margin-top:6px"><a href="#" data-act="ofc-eingaenge">💶 ${d.nicht_zugeordnet} Eingang/Eingänge noch nicht zugeordnet</a></div>` : ""}</div>
      <div class="v2-tile w12"><div class="v2-tile-h"><span class="t">Buchungen</span></div>
        <div class="v2-ofc-filter"><select id="ofc-k-kat" class="v2-inp"><option value="">Alle Kategorien</option>${kats}</select>
          <input id="ofc-k-suche" class="v2-inp" type="search" autocomplete="off" placeholder="Text suchen" value="${esc(OFC_K.suche)}" style="flex:1;min-width:140px"></div>
        <div id="ofc-k-liste"></div></div>
    </div><div class="v2-sub" style="margin-top:8px">Kasse = PayPal-Konto des Fanclubs · getrennt von der Buchhaltung · Buchungen aus Mails ändern sich über die Zuordnung (💶/💳), Handbuchungen per Storno · nichts wird gelöscht.</div>`;
  $("#ofc-k-kat").addEventListener("change", (ev) => { OFC_K.kat = ev.target.value; ofcKListe(); });
  $("#ofc-k-suche").addEventListener("input", (ev) => { OFC_K.suche = ev.target.value; ofcKListe(); });
  ofcKListe();
  if (typeof ofcKExtra === "function") ofcKExtra();
}
function ofcKListe() {
  const d = OFC_K.daten, el = $("#ofc-k-liste"); if (!d || !el) return;
  const q = OFC_K.suche.trim().toLowerCase();
  const liste = d.buchungen.filter(b => (!OFC_K.kat || b.kategorie === OFC_K.kat) && (!q || b.text.toLowerCase().includes(q)));
  el.innerHTML = liste.slice(0, 400).map(b => `<div class="v2-list-row v2-ofc-zeile" ${b.status !== "gebucht" ? 'style="opacity:.6"' : ""}>
      <div class="v2-ofc-datum"><b>${esc(datumDe(b.datum))}</b><small>${esc(b.herkunft)}</small></div>
      <div class="grow"><b class="v2-umbruch">${esc(b.text)}</b>
        <small><a href="#" data-act="ofc-k-katwahl" data-id="${esc(b.id)}">${esc(d.kategorien[b.kategorie] || b.kategorie)} ✎</a>${b.vor_stichtag ? " · vor dem Anfangsbestand" : ""}${b.beleg ? ` · <a href="/api/ofc/kasse/beleg/${esc(b.id.split(":")[1])}" target="_blank" rel="noopener">📎 Beleg</a>` : ""}
          ${["hand", "import"].includes(b.quelle) ? ` · <a href="#" data-act="ofc-k-storno" data-id="${esc(b.id.split(":")[1])}" data-val="${b.status === "storniert" ? "1" : ""}">${b.status === "storniert" ? "Storno aufheben" : "stornieren"}</a>` : ""}</small></div>
      <div style="text-align:right"><b>${b.betrag_cent > 0 ? "+" : "−"}${esc(cent2eur(Math.abs(b.betrag_cent)))}</b>${b.status !== "gebucht" ? `<br><span class="v2-badge ${b.status === "vorgemerkt" ? "warn" : "neutral"}">${esc(b.status)}</span>` : ""}</div></div>`).join("")
    + (liste.length > 400 ? `<div class="v2-sub">… ${liste.length - 400} weitere – bitte filtern.</div>` : "") || emptyRow("Keine Buchungen.");
}
function ofcKNeu() {
  const heute = new Date().toISOString().slice(0, 10), d = OFC_K.daten;
  openModal("＋ Buchung (Kasse)", `<div class="v2-sub">Für alles, was nicht aus den PayPal-Mails kommt: Gebühren, Auslagen, Korrekturen. Vorschau vor dem Speichern.</div>
    <div class="v2-ofc-eingabe"><label>Datum</label><input id="ofc-k-datum" class="v2-inp" type="date" value="${heute}"></div>
    <div class="v2-ofc-eingabe"><label>Richtung</label><select id="ofc-k-richtung" class="v2-inp"><option value="-1">Ausgabe (−)</option><option value="1">Einnahme (+)</option></select></div>
    <div class="v2-ofc-eingabe"><label>Betrag in €</label><input id="ofc-k-betrag" class="v2-inp" inputmode="decimal" placeholder="z. B. 3,49"></div>
    <div class="v2-ofc-eingabe"><label>Kategorie</label><select id="ofc-k-katneu" class="v2-inp">${Object.entries(d.kategorien).filter(([k]) => k !== "offen").map(([k, l]) => `<option value="${k}" ${k === "gebuehren" ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></div>
    <div class="v2-ofc-eingabe"><label>Text</label><input id="ofc-k-text" class="v2-inp" maxlength="200" placeholder="z. B. PayPal-Gebühr Oktober"></div>
    <div class="v2-ofc-eingabe"><label>Beleg (optional)</label><input id="ofc-k-beleg" class="v2-inp" type="file" accept="application/pdf,image/*"></div>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-k-neu-ok">Weiter</button></div><div class="v2-msg" id="ofc-k-msg"></div>`);
}
async function ofcKNeuOk(el) {
  const betrag = eurZuCent($("#ofc-k-betrag").value), richtung = Number($("#ofc-k-richtung").value), msg = $("#ofc-k-msg");
  if (!betrag || betrag <= 0) { msg.className = "v2-msg err"; msg.textContent = "Bitte einen Betrag eingeben."; return; }
  const kat = $("#ofc-k-katneu").value, text = $("#ofc-k-text").value.trim(), datum = $("#ofc-k-datum").value;
  if (!text) { msg.className = "v2-msg err"; msg.textContent = "Bitte einen Text eingeben."; return; }
  if (!confirm(`Buchung speichern?\n${datumDe(datum)} · ${richtung > 0 ? "+" : "−"}${cent2eur(betrag)} · ${OFC_K.daten.kategorien[kat]}\n${text}`)) return;
  let beleg = null; const f = $("#ofc-k-beleg").files[0];
  if (f) { if (f.size > 10 * 1024 * 1024) { msg.className = "v2-msg err"; msg.textContent = "Beleg ist größer als 10 MB."; return; }
    const b64 = await new Promise((ok) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1] || ""); r.readAsDataURL(f); });
    beleg = { name: f.name, daten: b64 }; }
  el.disabled = true;
  const r = await jpost("/api/ofc/kasse/buchung", { datum, betrag_cent: richtung * betrag, kategorie: kat, text, beleg, bestaetigt: true }); el.disabled = false;
  if (!r || r.ok === false) { msg.className = "v2-msg err"; msg.textContent = (r && r.hinweis) || "Fehler."; return; }
  closeModal(); return renderOfcKasse("Buchung gespeichert.");
}
function ofcKStart() {
  const a = OFC_K.daten && OFC_K.daten.anfangsbestand;
  openModal("Anfangsbestand der Kasse", `<div class="v2-sub">PayPal-Guthaben zu Beginn eines Stichtags (z. B. aus der PayPal-App). Ab diesem Tag rechnet LUNA den Kassenstand. Frühere Werte bleiben in der Historie.</div>
    <div class="v2-ofc-eingabe"><label>Stichtag</label><input id="ofc-k-sdatum" class="v2-inp" type="date" value="${a ? a.datum : new Date().toISOString().slice(0, 10)}"></div>
    <div class="v2-ofc-eingabe"><label>Guthaben in €</label><input id="ofc-k-sbetrag" class="v2-inp" inputmode="decimal" value="${a ? (a.betrag_cent / 100).toFixed(2).replace(".", ",") : ""}"></div>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-k-start-ok">Speichern</button></div><div class="v2-msg" id="ofc-k-smsg"></div>`);
}
async function ofcKStartOk() {
  const b = eurZuCent($("#ofc-k-sbetrag").value), datum = $("#ofc-k-sdatum").value;
  if (isNaN(b)) { $("#ofc-k-smsg").className = "v2-msg err"; $("#ofc-k-smsg").textContent = "Bitte einen Betrag eingeben."; return; }
  if (!confirm(`Anfangsbestand ${cent2eur(b)} zum ${datumDe(datum)} speichern?`)) return;
  const r = await jpost("/api/ofc/kasse/anfangsbestand", { datum, betrag_cent: b, bestaetigt: true });
  if (!r || r.ok === false) { $("#ofc-k-smsg").className = "v2-msg err"; $("#ofc-k-smsg").textContent = (r && r.hinweis) || "Fehler."; return; }
  closeModal(); return renderOfcKasse("Anfangsbestand gespeichert.");
}
function ofcKKatWahl(quelle) {
  const d = OFC_K.daten, b = d.buchungen.find(x => x.id === quelle); if (!b) return;
  openModal("Kategorie ändern", `<div class="v2-sub">${esc(datumDe(b.datum))} · ${esc(b.text)} · ${esc(cent2eur(b.betrag_cent))}</div>
    <div class="v2-card-actions" style="flex-wrap:wrap">${Object.entries(d.kategorien).filter(([k]) => k !== "offen").map(([k, l]) => `<button class="v2-btn ${k === b.kategorie ? "pri" : ""}" data-act="ofc-k-katset" data-id="${esc(quelle)}" data-val="${k}">${esc(l)}</button>`).join(" ")}</div>
    ${b.quelle === "eingang" ? `<div class="v2-sub" style="margin-top:8px">Tipp: Tickets und Beiträge ordnest du besser unter <a href="#" data-act="ofc-eingaenge">💶 Eingänge</a> zu – dann stimmen auch Ticket- und Beitragsstatus.</div>` : ""}`);
}
async function ofcKKatSet(quelle, kat) {
  const r = await jpost("/api/ofc/kasse/kategorie", { quelle, kategorie: kat });
  if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler.");
  closeModal(); return renderOfcKasse();
}
async function ofcKStorno(id, zurueck) {
  if (!confirm(zurueck ? "Storno aufheben?" : "Buchung stornieren? Sie bleibt sichtbar, zählt aber nicht mehr.")) return;
  const r = await jpost("/api/ofc/kasse/storno", { id, zurueck: !!zurueck, bestaetigt: true });
  if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler.");
  return renderOfcKasse();
}
/* OFC_KASSE_ROADMAP KA4: Abgleich mit dem PayPal-Kontoauszug (CSV-Upload, Vorschau, Übernehmen, Import stornieren) */
let OFC_KI = null;
async function ofcKExtra() {
  const el = $("#ofc-k-extra"); if (!el) return;
  el.innerHTML = `<button class="v2-btn" data-act="ofc-ki-start">⬆︎ PayPal-CSV</button> <button class="v2-btn" data-act="ofc-kb">📄 Kassenbericht</button>`;
  const r = await jget("/api/ofc/kasse/importe"), liste = (r && r.importe) || [];
  const g = $("#v2-app .v2-grid"); if (!g || !liste.length) return;
  g.insertAdjacentHTML("beforeend", `<div class="v2-tile w12"><div class="v2-tile-h"><span class="t">CSV-Importe (${liste.length})</span></div>
    ${liste.map(x => `<div class="v2-list-row"><div class="grow"><b class="v2-umbruch">${esc(x.datei || x.id)}</b><small>${esc(zeit(x.ts))} · ${x.zeilen} Zeilen · ${x.gebucht} gebucht · ${esc(datumDe(x.von_datum))}–${esc(datumDe(x.bis_datum))}${x.storniert ? " · storniert" : ""}</small></div>
      ${x.storniert ? "" : `<button class="v2-btn sm" data-act="ofc-ki-storno" data-id="${esc(x.id)}">Import stornieren</button>`}</div>`).join("")}</div>`);
}
/* OFC_KASSE_ROADMAP KA5: Kassenbericht je Geschäftsjahr (Kalenderjahr) mit PDF/CSV */
async function ofcKB(jahr) {
  jahr = jahr || OFC_K.jahr || new Date().getFullYear();
  openModal(`📄 Kassenbericht ${jahr}`, `<div class="v2-empty">Rechne …</div>`);
  const b = await jget(`/api/ofc/kasse/bericht?jahr=${jahr}`);
  if (!b || !b.ok) return openModal("📄 Kassenbericht", `<div class="v2-msg err">${esc((b && b.hinweis) || "Fehler.")}</div>`);
  const e = (c) => c === null || c === undefined ? "unbekannt" : cent2eur(c);
  openModal(`📄 Kassenbericht ${jahr}`, `<div class="v2-card-actions" style="margin:0 0 8px"><button class="v2-btn" data-act="ofc-kb-jahr" data-val="${jahr - 1}">‹ ${jahr - 1}</button> <button class="v2-btn" data-act="ofc-kb-jahr" data-val="${jahr + 1}">${jahr + 1} ›</button></div>
    ${b.ab !== jahr + "-01-01" ? `<div class="v2-sub">Bericht ab dem Stichtag des Anfangsbestands (${esc(datumDe(b.ab))}).</div>` : ""}
    ${b.anfangsbestand_cent === null ? `<div class="v2-msg err">Ohne Anfangsbestand kennt LUNA Anfangs- und Endbestand nicht – unter „Anfangsbestand“ eintragen oder per PayPal-CSV übernehmen.</div>` : ""}
    <div class="v2-ofc-vorschau">
      <div class="v2-kv"><span>Anfangsbestand ${esc(datumDe(b.ab))}</span><b>${esc(e(b.anfangsbestand_cent))}</b></div>
      ${b.je_kategorie.map(k => `<div class="v2-kv"><span>${esc(k.text)} (${k.anzahl})</span><b>${k.einnahmen_cent ? "+" + esc(cent2eur(k.einnahmen_cent)) : ""}${k.einnahmen_cent && k.ausgaben_cent ? " · " : ""}${k.ausgaben_cent ? "−" + esc(cent2eur(Math.abs(k.ausgaben_cent))) : ""}</b></div>`).join("")}
      <div class="v2-kv"><span>Einnahmen / Ausgaben</span><b>+${esc(cent2eur(b.einnahmen_cent))} · −${esc(cent2eur(Math.abs(b.ausgaben_cent)))}</b></div>
      <div class="v2-kv"><span><b>Endbestand ${esc(datumDe(b.bis))}</b></span><b>${esc(e(b.endbestand_cent))}</b></div>
      <div class="v2-kv"><span>Offene Tickets</span><b>${esc(cent2eur(b.tickets_offen_cent))}</b></div>
      ${b.auslagen_offen_cent ? `<div class="v2-kv"><span>Offene Auslagen (schuldet der OFC)</span><b>${esc(cent2eur(b.auslagen_offen_cent))}</b></div>` : ""}
      ${b.beitraege ? `<div class="v2-kv"><span>Beiträge ${jahr} offen · Quote</span><b>${esc(cent2eur(b.beitraege.offen_cent))} · ${b.beitraege.quote} %</b></div>` : ""}
      ${b.vorgemerkt_cent ? `<div class="v2-kv"><span>„Später bezahlen“ noch nicht abgebucht</span><b>${esc(cent2eur(Math.abs(b.vorgemerkt_cent)))}</b></div>` : ""}
      ${b.nicht_zugeordnet ? `<div class="v2-sub">${b.nicht_zugeordnet} Eingang/Eingänge noch nicht zugeordnet – <a href="#" data-act="ofc-eingaenge">💶 Eingänge</a></div>` : ""}
    </div>
    <div class="v2-card-actions"><a class="v2-btn pri" href="/api/ofc/kasse/bericht.pdf?jahr=${jahr}" target="_blank" rel="noopener">📄 PDF</a> <a class="v2-btn" href="/api/ofc/kasse/bericht.csv?jahr=${jahr}">⬇︎ CSV (Kassenbuch)</a></div>
    <div class="v2-sub">Kein Steuer- oder Rechtsdokument · Veröffentlichung nur durch dich.</div>`);
}
function ofcKIStart() {
  OFC_KI = null;
  openModal("⬆︎ PayPal-Kontoauszug abgleichen", `<div class="v2-sub">In PayPal unter <b>Aktivitäten → Kontoauszüge → Aktivitäten herunterladen</b> eine CSV-Datei erstellen und hier hochladen. LUNA zeigt erst eine Vorschau; übernommen wird nur, was du bestätigst.</div>
    <div class="v2-ofc-eingabe"><label>CSV-Datei</label><input id="ofc-ki-datei" class="v2-inp" type="file" accept=".csv,text/csv"></div>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-ki-vorschau">Vorschau</button></div><div id="ofc-ki-ergebnis"></div>`);
}
async function ofcKIVorschau(el) {
  const f = $("#ofc-ki-datei").files[0], box = $("#ofc-ki-ergebnis"); if (!f) return;
  if (f.size > 5 * 1024 * 1024) { box.innerHTML = `<div class="v2-msg err">Die Datei ist größer als 5 MB.</div>`; return; }
  const b64 = await new Promise((ok) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1] || ""); r.readAsDataURL(f); });
  OFC_KI = { name: f.name, daten: b64 }; el.disabled = true; box.innerHTML = `<div class="v2-empty">Gleiche ab …</div>`;
  const v = await jpost("/api/ofc/kasse/import/vorschau", { datei: OFC_KI }); el.disabled = false;
  if (!v || v.ok === false) { box.innerHTML = `<div class="v2-msg err">${esc((v && v.hinweis) || "Fehler.")}</div>`; return; }
  if (!(v.zeilen || []).length) { box.innerHTML = `<div class="v2-msg err">${esc(v.hinweis || "Keine Buchungszeilen in der Datei.")}</div>`; return; }
  const ve = v.vergleich, kat = (OFC_K.daten && OFC_K.daten.kategorien) || {};
  const ERG = { bekannt: ["ok", "schon da"], passt: ["ok", "passt"], neu: ["warn", "neu"], uebersprungen: ["neutral", "zählt nicht"],
    technisch: ["neutral", "PayPal-intern"], finanziert: ["neutral", "Später bezahlen"], bestaetigt: ["ok", "jetzt abgebucht"] };
  box.innerHTML = `<div class="v2-ofc-vorschau">
      <div class="v2-kv"><span>Zeilen</span><b>${v.anzahl} · schon da ${v.bekannt} · passt ${v.passt} · neu ${v.neu} · zählt nicht ${v.uebersprungen}</b></div>
      ${v.technisch || v.finanziert ? `<div class="v2-kv"><span>Heben sich auf (nicht gebucht)</span><b>${v.technisch ? `${v.technisch} PayPal-intern` : ""}${v.technisch && v.finanziert ? " · " : ""}${v.finanziert ? `${v.finanziert} Kauf mit „Später bezahlen“ (zählt bei Abbuchung)` : ""}</b></div>` : ""}
      ${v.lastschrift_zurueck ? `<div class="v2-msg err">${v.lastschrift_zurueck} Lastschrift(en) vom Bankkonto wurden zurückgegeben (${esc(cent2eur(v.lastschrift_zurueck_cent))}). PayPal hat die Abbuchung dann erneut versucht – bitte im PayPal-Konto prüfen, ob noch etwas offen ist.</div>` : ""}
      <div class="v2-kv"><span>Neu zu buchen</span><b>${esc(cent2eur(v.neu_cent))}${v.gebuehren ? ` + ${v.gebuehren} Gebühr(en) ${esc(cent2eur(v.gebuehren_cent))}` : ""}</b></div>
      ${ve ? `<div class="v2-kv"><span>Guthaben laut PayPal am ${esc(datumDe(ve.datum))}</span><b>${esc(cent2eur(ve.paypal_cent))}</b></div>
        ${ve.luna_cent !== undefined ? `<div class="v2-kv"><span>Kassenstand in LUNA danach</span><b>${esc(cent2eur(ve.luna_cent))}${ve.abweichung_cent ? ` · Abweichung ${esc(cent2eur(ve.abweichung_cent))}` : " ✓"}</b></div>`
          : `<label class="v2-list-row v2-ofc-wahl"><input type="checkbox" id="ofc-ki-start" checked><div class="grow"><b>Anfangsbestand übernehmen</b><small>${esc(cent2eur(ve.start_vorschlag.betrag_cent))} zum ${esc(datumDe(ve.start_vorschlag.datum))} (aus der ersten Zeile)</small></div></label>`}` : ""}
    </div>
    <div style="max-height:320px;overflow:auto">${v.zeilen.filter(x => !["bekannt", "technisch"].includes(x.ergebnis)).map(x => `<div class="v2-list-row"><div class="v2-ofc-datum"><b>${esc(datumDe(x.datum))}</b></div>
      <div class="grow"><b class="v2-umbruch">${esc([x.beschreibung, x.name].filter(Boolean).join(" – ") || "PayPal")}</b><small>${x.ergebnis === "neu" || x.ergebnis === "bestaetigt" ? "→ " + esc(kat[x.kategorie] || x.kategorie) : ""}${x.gebuehr_neu ? " · Gebühr " + esc(cent2eur(x.gebuehr_cent)) : ""}${x.status ? " · " + esc(x.status) : ""}</small></div>
      <div style="text-align:right"><b>${esc(cent2eur(x.brutto_cent))}</b><br><span class="v2-badge ${ERG[x.ergebnis][0]}">${ERG[x.ergebnis][1]}</span></div></div>`).join("") || emptyRow("Alle Zeilen sind schon in der Kasse.")}</div>
    <div class="v2-card-actions">${v.neu || v.gebuehren || (ve && ve.luna_cent === undefined) ? `<button class="v2-btn pri" data-act="ofc-ki-ok">Übernehmen</button>` : ""}</div><div class="v2-msg" id="ofc-ki-msg"></div>`;
}
async function ofcKIOk(el) {
  if (!OFC_KI) return;
  const start = $("#ofc-ki-start"); el.disabled = true;
  const r = await jpost("/api/ofc/kasse/import", { datei: OFC_KI, bestaetigt: true, anfangsbestand: !!(start && start.checked) }); el.disabled = false;
  if (!r || r.ok === false) { $("#ofc-ki-msg").className = "v2-msg err"; $("#ofc-ki-msg").textContent = (r && r.hinweis) || "Fehler."; return; }
  closeModal(); return renderOfcKasse(r.hinweis || `${r.gebucht} Buchung(en) übernommen.`);
}
async function ofcKIStorno(iid) {
  if (!confirm("Diesen Import stornieren? Seine Buchungen bleiben sichtbar, zählen aber nicht mehr.")) return;
  const r = await jpost(`/api/ofc/kasse/import/${encodeURIComponent(iid)}/storno`, { bestaetigt: true });
  if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler.");
  return renderOfcKasse(`${r.storniert} Buchung(en) storniert.`);
}
/* OFC_MITGLIEDER MV2: Mitglieder in LUNA bearbeiten – Liste, Filter, Anlegen, Bearbeiten, Aufnehmen, Kündigen (Archiv), Verlauf, Export */
const OFC_V = { daten: null, ansicht: "mitglied", suche: "", filter: "" };
const OFC_V_ART = { gold: "Gold", standard: "Standard", foerder: "Förder" };
const OFC_V_FELDER = [["nummer", "Mitgliedsnummer"], ["anrede", "Anrede"], ["vorname", "Vorname"], ["nachname", "Nachname"], ["email", "E-Mail"],
  ["handy", "Handy"], ["adresse", "Adresse"], ["geburtstag", "Geburtstag"], ["mitgliedschaft", "Mitgliedschaft"], ["foerder_betrag", "Förderbetrag"],
  ["vorstand", "Vorstand"], ["seit", "Mitglied seit"], ["beitrag", "Beitrag"], ["naechste_zahlung", "Nächste Zahlung"], ["hsv_mitglied", "HSV-Mitglied"],
  ["hsv_nr", "HSV-Mitgliedsnummer"], ["anderer_fanclub", "Anderer Fanclub"], ["paypal", "PayPal-Adresse"], ["kommentar", "Kommentar"], ["anfrage_am", "Anfrage am"],
  ["gekuendigt_am", "Gekündigt am"], ["kuendigung_notiz", "Notiz zur Kündigung"], ["erz_name", "Erziehungsberechtigt"], ["erz_email", "E-Mail Erziehungsberechtigt"],
  ["satzung_fassung", "Satzung bestätigt"], ["antrag_hinweis", "Hinweis LUNA"], ["abgelehnt_am", "Abgelehnt am"]];
const ofcVName = (p) => `${p.vorname || ""} ${p.nachname || ""}`.trim() || "–";
async function renderOfcVz(meldung, fehler) {
  OFC_M_AKTIV = true;
  const d = OFC_V.daten = await jget("/api/ofc/verzeichnis");
  const kopf = secHead("👥 OFC · Mitglieder", `<button class="v2-btn" data-act="ofc-zurueck">← Spiele</button> <button class="v2-btn pri" data-act="ofc-v-form" data-id="">＋ Mitglied</button> <a class="v2-btn" href="/api/ofc/verzeichnis/export.csv?ansicht=${OFC_V.ansicht}">⬇ Export</a> <button class="v2-btn" data-act="ofc-vz">🗂 Abgleich</button> <button class="v2-btn" data-act="ofc-satzung">📜 Satzung</button> <button class="v2-btn" data-act="ofc-bereich">🌐 Mitgliederbereich</button> <button class="v2-btn" data-act="ofc-loe">🧹 Löschfristen</button> <button class="v2-btn" data-act="ofc-zst">✉️ Zustellfehler prüfen</button>`);
  if (!d || !d.ok) { $("#v2-app").innerHTML = kopf + emptyRow("Verzeichnis nicht erreichbar."); return; }
  const tab = (k, l, n) => `<button class="v2-btn ${OFC_V.ansicht === k ? "pri" : ""}" data-act="ofc-v-ansicht" data-id="${k}">${l} (${n})</button>`;
  const chip = (k, l) => `<button class="v2-btn sm ${OFC_V.filter === k ? "pri" : ""}" data-act="ofc-v-filter" data-id="${k}">${l}</button>`;
  $("#v2-app").innerHTML = kopf + (meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}">${esc(meldung)}</div>` : "") + `<div class="v2-grid">
      ${tile("Mitglieder", `<div class="v2-kpi">${d.mitglieder}</div><div class="v2-sub">aktiv · nächste Nr. ${esc(d.naechste_nummer)}</div>`, "w3 v2-ofc-kpi")}
      ${tile("Gold", `<div class="v2-kpi">${d.je_art.Gold || 0}</div><div class="v2-sub">jährlicher Beitrag</div>`, "w3 v2-ofc-kpi")}
      ${tile("Standard / Förder", `<div class="v2-kpi">${d.je_art.Standard || 0} / ${d.je_art["Förder"] || 0}</div><div class="v2-sub">${d.je_art.unklar ? d.je_art.unklar + " ohne Mitgliedschaft" : "kostenfrei / freier Betrag"}</div>`, "w3 v2-ofc-kpi")}
      ${tile("Vorstand", `<div class="v2-kpi">${d.vorstand}</div><div class="v2-sub">${d.archiv} im Archiv</div>`, "w3 v2-ofc-kpi")}
      <div class="v2-tile w12"><div class="v2-card-actions" style="margin:0 0 8px">${tab("mitglied", "Mitglieder", d.mitglieder)} ${tab("anfrage", "Anfragen", d.anfragen)} ${tab("archiv", "🗄 Archiv", d.archiv + (d.abgelehnt || 0))}</div>
        <div class="v2-card-actions" style="margin:0 0 8px">${chip("", "Alle")} ${OFC_V.ansicht === "mitglied" ? `${chip("gold", "Gold")} ${chip("standard", "Standard")} ${chip("foerder", "Förder")} ${chip("vorstand", "Vorstand")} ${chip("unklar", "ohne Mitgliedschaft")} ` : ""}${chip("unzustellbar", `✉️ nicht zustellbar (${d.personen.filter(p => p.zustellung && (p.status === OFC_V.ansicht || (OFC_V.ansicht === "archiv" && p.status === "abgelehnt"))).length})`)}</div>
        <input id="ofc-v-suche" class="v2-inp" style="width:100%;box-sizing:border-box" type="search" autocomplete="off" placeholder="Name, Nummer oder E-Mail suchen" value="${esc(OFC_V.suche)}">
        <div id="ofc-v-liste" style="margin-top:8px"></div></div>
    </div><div class="v2-sub" style="margin-top:8px">Quelle: LUNA-Verzeichnis (Fanclub-Speicher auf der NAS, nur für dich, keine KI). Gekündigte stehen im Archiv und bekommen keine Nachrichten mehr.</div>`;
  const s = $("#ofc-v-suche"); s.addEventListener("input", () => { OFC_V.suche = s.value; ofcVListe(); });
  ofcVListe();
}
/* OFC_PORTAL MP9: HSV-OFC-Seite und Bewerbungsstand je Spieltag */
let OFC_HSV = null, OFC_HSV_ALLE = false;
const ofcHsvFrist = (f) => f && f.length >= 16 ? `${datumDe(f.slice(0, 10))}, ${f.slice(11, 16)} Uhr` : "";
async function renderOfcHsv(meldung, fehler) {
  OFC_M_AKTIV = true;
  const d = OFC_HSV = await jget("/api/ofc/hsv");
  const kopf = secHead("🏟 OFC · HSV-Bewerbungen", `<button class="v2-btn" data-act="ofc-zurueck">← Spiele</button> <button class="v2-btn pri" data-act="ofc-hsv-pruefen" data-id="60">🔄 Jetzt prüfen</button> <button class="v2-btn" data-act="ofc-hsv-pruefen" data-id="365">📬 Mails rückwirkend (1 Jahr)</button> <button class="v2-btn" data-act="ofc-hsv-mails">🔎 Mail-Erkennung</button>`);
  if (!d || !d.ok) { $("#v2-app").innerHTML = kopf + emptyRow("Nicht erreichbar."); return; }
  const zeilen = d.spieltage.filter(x => OFC_HSV_ALLE || !x.vorbei);
  const badge = (x) => x.abgesagt ? ["err", "Absage"] : x.bestellt ? ["ok", `bestellt (${x.bestellt})`] : x.zugesagt ? ["ok", "Zusage"] : x.angefragt ? ["info", "angefragt"]
    : x.offen ? ["warn", "Bewerbung offen"] : x.status === "keine" ? ["", "keine OFC-Bewerbung"] : x.status === "abgelaufen" ? ["", "Frist abgelaufen"] : ["", "–"];
  const zeile = (x) => { const [k, t] = badge(x); return `<div class="v2-list-row v2-ofc-zeile">
      <div class="v2-ofc-datum"><b>${x.datum ? esc(datumDe(x.datum)) : "–"}</b><small>${esc(x.titel)}</small></div>
      <div class="grow"><b class="v2-umbruch">${x.heim === true ? "🏠" : x.heim === false ? "🚌" : ""} ${esc(x.gegner || "–")}</b>
        <small>${[x.offen && x.frist ? `⏰ Frist ${esc(ofcHsvFrist(x.frist))}` : "", x.angefragt ? `📨 ${x.angefragt.anzahl || "?"} angefragt${x.angefragt.datum ? " am " + esc(datumDe(x.angefragt.datum)) : ""}${x.angefragt.quelle === "hand" ? " (von Hand)" : ""}` : "",
          x.zugesagt ? `✅ ${x.zugesagt.anzahl || "?"} zugesagt${x.zugesagt.ab ? " · bestellen ab " + esc(datumDe(x.zugesagt.ab)) : ""}${x.zugesagt.bis ? " bis " + esc(datumDe(x.zugesagt.bis)) : ""}` : "",
          x.bestellt ? `🎟 ${x.bestellt} Karte(n) im OFC-Reiter` : "", x.schritt ? "→ " + esc(x.schritt) : ""].filter(Boolean).join(" · ")}</small>
        ${x.mitglieder && (x.mitglieder.geoeffnet || x.mitglieder.bewerbungen) ? `<small class="v2-sub">👥 ${x.mitglieder.bewerbungen} Bewerbung(en) von Mitgliedern${x.mitglieder.zugeteilt ? ` · ${x.mitglieder.zugeteilt} zugeteilt` : ""}${x.mitglieder.offen ? ` · offen bis ${esc(datumDe(x.mitglieder.frist))}` : x.mitglieder.geoeffnet ? " · Frist für Mitglieder vorbei" : ""}${x.mitglieder.von_hand ? " (von Hand)" : ""}</small>` : ""}
        <div class="v2-card-actions" style="margin:6px 0 0">${x.link ? `<a class="v2-btn sm pri" href="${esc(x.link)}" target="_blank" rel="noopener noreferrer">📝 HSV-Formular</a>` : ""} <button class="v2-btn sm" data-act="ofc-bew" data-id="${esc(x.kennung)}">👥 Bewerbungen</button> <button class="v2-btn sm" data-act="ofc-hsv-hand" data-id="${esc(x.kennung)}">✏️ Stand</button></div></div>
      <span class="v2-badge ${k}">${t}</span></div>`; };
  const l = d.letzter_lauf || {};
  $("#v2-app").innerHTML = kopf + (meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}">${esc(meldung)}</div>` : "") + `<div class="v2-grid">
      ${tile("Offen beim HSV", `<div class="v2-kpi">${d.offen}</div><div class="v2-sub">Formular da, noch nicht angefragt</div>`, "w4 v2-ofc-kpi")}
      ${tile("Angefragt", `<div class="v2-kpi">${d.spieltage.filter(x => x.angefragt && !x.zugesagt && !x.abgesagt && !x.vorbei).length}</div><div class="v2-sub">warten auf den HSV</div>`, "w4 v2-ofc-kpi")}
      ${tile("Zugesagt", `<div class="v2-kpi">${d.spieltage.filter(x => x.zugesagt && !x.bestellt && !x.vorbei).length}</div><div class="v2-sub">noch nicht bestellt</div>`, "w4 v2-ofc-kpi")}
      <div class="v2-tile w12"><div class="v2-card-actions" style="margin:0 0 8px"><button class="v2-btn sm ${OFC_HSV_ALLE ? "" : "pri"}" data-act="ofc-hsv-alle" data-id="0">Kommende</button> <button class="v2-btn sm ${OFC_HSV_ALLE ? "pri" : ""}" data-act="ofc-hsv-alle" data-id="1">Alle</button></div>
        ${zeilen.map(zeile).join("") || emptyRow("Noch nichts – oben „Jetzt prüfen“.")}</div>
    </div><div class="v2-sub" style="margin-top:8px">${l.ts ? `Zuletzt geprüft: ${esc(zeit(l.ts))}${l.ok === false ? " (Seite nicht erreichbar" + (l.fehler ? ": " + esc(l.fehler) : "") + ")" : ""}` : "Noch nicht geprüft."} · ${d.an ? "LUNA prüft täglich ab 7 Uhr die HSV-Seite (über den Netz-Agenten) und die HSV-Mails." : "Tägliche Prüfung ist aus (OFC_HSV_AN)."} Neue Bewerbungsformulare landen als To-do bei dir. Keine KI.</div>`;
}
async function ofcBew(k, meldung, fehler) {
  const x = OFC_HSV && OFC_HSV.spieltage.find(y => y.kennung === k) || { kennung: k, titel: k, mitglieder: {} };
  const d = await jget(`/api/ofc/hsv/${encodeURIComponent(k)}/bewerbungen`), m = x.mitglieder || {};
  if (!d || !d.ok) { openModal("Bewerbungen", emptyRow("Nicht erreichbar.")); return; }
  // CEO 2026-12-02: Vorschlag aus den Namen am Spiel – nur bei noch offenen Bewerbungen vorbelegt, gespeichert erst per Klick
  const wahl = (b) => { const soll = b.status === "beworben" && b.laut_spiel ? b.laut_spiel : b.status;
    return `<select class="v2-inp" data-bew="${esc(b.id)}">${[["beworben", "offen"], ["zugeteilt", "✅ zugeteilt"], ["abgesagt", "❌ abgesagt"]].map(([v, l]) => `<option value="${v}" ${soll === v ? "selected" : ""}>${l}${b.laut_spiel === v ? " (laut Spiel)" : ""}</option>`).join("")}</select>`; };
  const sp = d.spiel || {}, vorschlaege = d.bewerbungen.filter(b => b.status === "beworben" && b.laut_spiel).length,
    abweichend = d.bewerbungen.filter(b => b.status !== "beworben" && b.laut_spiel && b.status !== b.laut_spiel);
  const spielInfo = `<div class="v2-sub" style="margin-top:6px">🎟 ${sp.tickets ? `Am Spiel eingetragen: ${sp.tickets} Ticket(s).${vorschlaege ? ` ${vorschlaege} Auswahl(en) laut Spiel vorbelegt – erst „Vergabe speichern“ übernimmt sie.` : ""}` : sp.spiele ? "Am Spiel sind noch keine Tickets eingetragen – deshalb noch kein Vorschlag." : "Kein Spiel zu diesem Spieltag angelegt – deshalb noch kein Vorschlag."}</div>`
    + (abweichend.length ? `<div class="v2-msg err">Gespeichert anders als laut Spiel: ${abweichend.map(b => esc(b.name || b.mitglied)).join(", ")}</div>` : "")
    + (sp.ohne_bewerbung && sp.ohne_bewerbung.length ? `<div class="v2-msg">Ticket am Spiel, aber keine Bewerbung: ${sp.ohne_bewerbung.map(esc).join(", ")}</div>` : "");
  openModal(`👥 Bewerbungen · ${esc(x.titel)}${x.gegner ? " · " + esc(x.gegner) : ""}`, (meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}">${esc(meldung)}</div>` : "")
    + `<div class="v2-sub">${d.anzahl} Bewerbung(en), ${d.zugeteilt} zugeteilt. ${m.offen ? `Für Mitglieder offen bis ${esc(datumDe(m.frist))}.` : m.geoeffnet ? "Frist für Mitglieder ist vorbei." : "Für Mitglieder nicht geöffnet."}</div>${spielInfo}
    ${d.bewerbungen.map(b => `<div class="v2-list-row"><div class="grow"><b>${esc(b.name)} · ${esc(b.mitglied)}</b><small class="v2-sub">HSV-Nr. ${esc(b.hsv_nr || "–")}${b.besteller && b.besteller !== b.mitglied ? " · über " + esc(b.besteller_name) : ""} · ${b.karten_saison} Karte(n) diese Saison · ${esc(zeit(b.beworben_am))}</small></div>${wahl(b)}</div>`).join("") || emptyRow("Noch keine Bewerbungen.")}
    <div class="v2-card-actions"><a class="v2-btn" href="/api/ofc/hsv/${encodeURIComponent(k)}/bewerbungen.csv">⬇ Liste fürs HSV-Formular</a>
      ${d.anzahl ? `<button class="v2-btn pri" data-act="ofc-bew-ok" data-id="${esc(k)}">Vergabe speichern</button>` : ""}</div>
    ${d.anzahl ? `<label class="v2-ofc-haken"><input type="checkbox" id="ofc-bew-mail" ${OFC_HSV.texte_mp78 ? "" : "disabled"}><span>Ergebnis per Mail an die Besteller (eine Mail je Besteller)${OFC_HSV.texte_mp78 ? "" : " – Mailtexte noch nicht freigegeben"}</span></label>` : ""}
    <h3 style="margin-top:14px">Für Mitglieder</h3><div class="v2-ofc-felder">
      <label class="v2-feld"><small>Bewerbung</small><select id="ofc-bew-offen" class="v2-inp"><option value="">wie HSV-Seite</option><option value="1" ${m.von_hand && m.geoeffnet ? "selected" : ""}>geöffnet</option><option value="0" ${m.von_hand && !m.geoeffnet ? "selected" : ""}>geschlossen</option></select></label>
      <label class="v2-feld"><small>Frist für Mitglieder (leer = HSV-Frist minus 2 Tage)</small><input id="ofc-bew-frist" class="v2-inp" type="date" value="${m.von_hand ? esc(m.frist || "") : ""}"></label>
      <label class="v2-feld"><small>Hinweis im Mitgliederbereich (optional)</small><input id="ofc-bew-hinweis" class="v2-inp" maxlength="300" value="${esc(m.hinweis || "")}"></label></div>
    <div class="v2-card-actions"><button class="v2-btn" data-act="ofc-bew-spiel" data-id="${esc(k)}">Für Mitglieder speichern</button></div>`);
}
async function ofcBewOk(el) {
  const z = {}; document.querySelectorAll("[data-bew]").forEach(s => { z[s.dataset.bew] = s.value; });
  const mail = $("#ofc-bew-mail") && $("#ofc-bew-mail").checked;
  if (mail && !confirm("Ergebnis jetzt per Mail an die Besteller senden?")) return;
  el.disabled = true;
  const r = await jpost(`/api/ofc/hsv/${encodeURIComponent(el.dataset.id)}/bewerbungen`, { bestaetigt: true, zuteilung: z, mail });
  el.disabled = false;
  await renderOfcHsv();
  ofcBew(el.dataset.id, r && r.ok ? `Gespeichert (${r.geaendert} geändert)${r.mail ? (r.mail.ok ? `, ${r.mail.gesendet} Mail(s) gesendet` : " – " + r.mail.hinweis) : ""}.` : (r && r.hinweis) || "Fehler.", !(r && r.ok));
}
async function ofcBewSpiel(el) {
  const o = $("#ofc-bew-offen").value;
  const r = await jpost(`/api/ofc/hsv/${encodeURIComponent(el.dataset.id)}/mitglieder`, { bestaetigt: true, offen: o === "" ? null : o === "1",
    frist: $("#ofc-bew-frist").value, hinweis: $("#ofc-bew-hinweis").value });
  await renderOfcHsv();
  ofcBew(el.dataset.id, r && r.ok ? "Gespeichert." : (r && r.hinweis) || "Fehler.", !(r && r.ok));
}
async function ofcHsvPruefen(tage, el) {
  el.disabled = true; el.textContent = "⏳ prüft … (bis 3 Min.)";
  const r = await jpost("/api/ofc/hsv/pruefen", { bestaetigt: true, tage: Number(tage) });
  renderOfcHsv(r && r.ok !== false ? `Geprüft: ${r.seite || 0} Spieltag(e) auf der HSV-Seite, ${r.neu || 0} neu, ${r.geaendert || 0} geändert, ${r.todo || 0} To-do(s), ${r.mails_neu || 0} Mail(s) erkannt.`
    : `Prüfung unvollständig${r && r.seite_fehler ? " – HSV-Seite: " + r.seite_fehler : ""}${r && r.mail_fehler ? " – Mails: " + r.mail_fehler : ""}.`, !(r && r.ok !== false));
}
async function ofcHsvMails() {
  openModal("🔎 Mail-Erkennung (HSV)", `<div class="v2-sub">lädt … (Postfach, bis 1 Jahr)</div>`);
  const v = await jget("/api/ofc/hsv/mails/vorschau?tage=365");
  if (!v || !v.ok) { openModal("🔎 Mail-Erkennung (HSV)", emptyRow((v && v.hinweis) || "Fehler.")); return; }
  const art = { bewerbung: "📨 Bewerbung", zusage: "✅ Zusage", absage: "❌ Absage", "": "❓ unerkannt" };
  openModal("🔎 Mail-Erkennung (HSV)", `<div class="v2-sub">${v.erkannt} erkannt, ${v.unerkannt} nicht (vollständig) erkannt. Gezeigt werden nur Betreff und erkannte Felder; gespeichert wird beim Prüfen nur Erkanntes.</div>
    ${v.mails.map(m => `<div class="v2-list-row"><div class="grow"><b class="v2-umbruch">${esc(m.betreff || "(ohne Betreff)")}</b><small class="v2-sub">${esc(datumDe(m.datum))} · ${art[m.art] || m.art}${m.kennung ? " · " + esc(m.kennung.startsWith("P") ? "Pokal " + m.kennung.slice(1) : m.kennung + ". Spieltag") : " · Spieltag ?"}${m.anzahl ? " · " + m.anzahl + " Karte(n)" : ""}${m.bestell_ab ? " · ab " + esc(datumDe(m.bestell_ab)) : ""}${m.bestell_bis ? " bis " + esc(datumDe(m.bestell_bis)) : ""}</small></div></div>`).join("") || emptyRow("Keine passenden HSV-Mails.")}`);
}
function ofcHsvHand(k) {
  const x = OFC_HSV && OFC_HSV.spieltage.find(y => y.kennung === k) || { kennung: k, titel: k };
  const a = x.angefragt || {}, z = x.zugesagt || {};
  openModal(`✏️ Stand ${esc(x.titel)}${x.gegner ? " · " + esc(x.gegner) : ""}`, `<div class="v2-sub">Nur nötig, wenn eine HSV-Mail nicht erkannt wurde. 0 = zurücksetzen.</div>
    <div class="v2-ofc-felder" style="margin-top:8px">
      <label class="v2-feld"><small>Beim HSV angefragte Karten</small><input id="ofc-h-a" class="v2-inp" type="number" min="0" max="50" value="${a.anzahl || 0}"></label>
      <label class="v2-feld"><small>Zugesagte Karten</small><input id="ofc-h-z" class="v2-inp" type="number" min="0" max="50" value="${z.anzahl || 0}"></label>
      <label class="v2-feld"><small>Bestellen ab</small><input id="ofc-h-ab" class="v2-inp" type="date" value="${esc(z.ab || "")}"></label>
      <label class="v2-feld"><small>Bestellen bis</small><input id="ofc-h-bis" class="v2-inp" type="date" value="${esc(z.bis || "")}"></label>
    </div><label class="v2-ofc-haken"><input type="checkbox" id="ofc-h-abs" ${x.abgesagt ? "checked" : ""}><span>Absage vom HSV</span></label>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-hsv-hand-ok" data-id="${esc(k)}">Speichern</button></div><div class="v2-msg" id="ofc-h-msg"></div>`);
}
async function ofcHsvHandOk(el) {
  const r = await jpost(`/api/ofc/hsv/stand/${encodeURIComponent(el.dataset.id)}`, { bestaetigt: true, angefragt: Number($("#ofc-h-a").value || 0),
    zugesagt: Number($("#ofc-h-z").value || 0), bestell_ab: $("#ofc-h-ab").value, bestell_bis: $("#ofc-h-bis").value, abgesagt: $("#ofc-h-abs").checked });
  if (!r || !r.ok) { const m = $("#ofc-h-msg"); m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Fehler."; return; }
  closeModal(); renderOfcHsv("Stand gespeichert.");
}
/* OFC_PORTAL MP2: Mitgliederbereich -- nur Zaehlungen + WhatsApp-Links (E17) */
async function renderOfcBereich(meldung, fehler) {
  OFC_M_AKTIV = true;
  const [d, e18] = await Promise.all([jget("/api/ofc/bereich"), jget("/api/ofc/bereich/e18")]);
  const kopf = secHead("🌐 OFC · Mitgliederbereich", `<button class="v2-btn" data-act="ofc-v-zurueck">← Mitglieder</button>`);
  if (!d || !d.ok) { $("#v2-app").innerHTML = kopf + emptyRow("Mitgliederbereich nicht erreichbar."); return; }
  const feld = (id, l, v, h) => `<label class="v2-feld" style="margin-top:8px"><small>${l}</small><input id="${id}" class="v2-inp" style="width:100%;box-sizing:border-box" inputmode="url" autocomplete="off" placeholder="https://chat.whatsapp.com/…" value="${esc(v || "")}"><small class="v2-sub">${h}</small></label>`;
  $("#v2-app").innerHTML = kopf + (meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}">${esc(meldung)}</div>` : "") + `<div class="v2-grid">
      ${tile("Zugang", `<div class="v2-kpi">${d.zugelassen}</div><div class="v2-sub">Mitglieder können sich anmelden · ${d.auszug} im Auszug</div>`, "w3 v2-ofc-kpi")}
      ${tile("Angemeldet", `<div class="v2-kpi">${d.sitzungen}</div><div class="v2-sub">offene Sitzungen (30 Tage)</div>`, "w3 v2-ofc-kpi")}
      ${tile("Anmelde-Links", `<div class="v2-kpi">${d.links_24h}</div><div class="v2-sub">in 24 Stunden · ${d.links_benutzt_24h} benutzt</div>`, "w3 v2-ofc-kpi")}
      ${tile("Tickets", `<div class="v2-kpi">${d.pdf}</div><div class="v2-sub">bezahlte Tickets zum Herunterladen</div>`, "w3 v2-ofc-kpi")}
      ${(d.kuendigungen || []).length ? `<div class="v2-tile w12"><h3>Kündigungsanfragen</h3>${d.kuendigungen.map(k => `<div class="v2-list-row"><div class="grow"><b>${esc(k.name)} · Nr. ${esc(k.nummer)}</b><small class="v2-sub">angefragt am ${esc(datumDe(k.am))}${k.nachricht ? " · „" + esc(k.nachricht) + "“" : ""}</small></div>
          <button class="v2-btn sm pri" data-act="ofc-kue-vorschau" data-id="${esc(k.id)}">Bestätigen …</button> <button class="v2-btn sm" data-act="ofc-kue-ablehnen" data-id="${esc(k.id)}">Ablehnen …</button></div>`).join("")}</div>` : ""}
      ${(d.mailwechsel || []).length ? `<div class="v2-tile w12"><h3>Offene Änderungen der E-Mail-Adresse</h3><div class="v2-sub">Wird übernommen, sobald das Mitglied den Link an die neue Adresse klickt (24 Stunden). Meldet sich jemand auf den Hinweis an die alte Adresse: sperren.</div>${d.mailwechsel.map(w => `<div class="v2-list-row"><div class="grow"><b>Nr. ${esc(w.nr)} → ${esc(w.neu)}</b><small class="v2-sub">${esc(zeit(w.erstellt))}</small></div><button class="v2-btn sm" data-act="ofc-mw-sperren" data-id="${esc(w.hash)}">Sperren</button></div>`).join("")}</div>` : ""}
      <div class="v2-tile w12"><h3>Mitbestellen (verbundene Mitglieder)</h3>${(d.verbindungen || []).map(v => `<div class="v2-list-row"><div class="grow"><b>${esc(v.besteller_name)} (${esc(v.besteller)}) → ${esc(v.mitglied_name)} (${esc(v.mitglied)})</b><small class="v2-sub">${v.status === "aktiv" ? "verbunden" : "angefragt, wartet auf Annahme"}</small></div>${v.status === "aktiv" ? `<button class="v2-btn sm" data-act="ofc-vb-loesen" data-id="${esc(v.vid)}">Lösen</button>` : ""}</div>`).join("") || emptyRow("Noch keine Verbindungen.")}
        <div class="v2-sub" style="margin-top:8px">Mailtexte für Mitbestellen und Bewerbungsergebnis (M10, M11, M13): ${d.texte_mp78 ? "<b>freigegeben</b>" : "<b>noch nicht freigegeben</b> – bis dahin gehen diese Mails nicht raus"} <button class="v2-btn sm" data-act="ofc-texte78" data-val="${d.texte_mp78 ? "0" : "1"}">${d.texte_mp78 ? "Freigabe zurücknehmen" : "Freigeben"}</button></div></div>
      ${e18 && e18.ok ? `<div class="v2-tile w12"><h3>Info-Mail an alle (E18, zum Start)</h3><div class="v2-sub">${e18.adressen} Adressen (${e18.mitglieder} Mitglieder, ${e18.anfragen} offene Anfragen) · ${e18.gesendet} gesendet · ${e18.offen} offen · Texte ${e18.text_frei ? "<b>freigegeben</b>" : "<b>noch nicht freigegeben</b>"} · Versand ${e18.laeuft ? "<b>läuft</b> (30 je Stunde)" : "aus"}</div>
        ${(e18.vorschauen || []).map(v => `<details style="margin-top:8px"><summary>Vorschau ${esc(v.gruppe)} (an ${esc(v.an)})</summary><div class="v2-sub"><b>${esc(v.betreff)}</b></div><pre class="v2-ofc-mailtext">${esc(v.text)}</pre></details>`).join("")}
        <div class="v2-card-actions">${e18.text_frei ? `<button class="v2-btn sm" data-act="ofc-e18" data-val="text_zurueck">Freigabe zurücknehmen</button>` : `<button class="v2-btn sm" data-act="ofc-e18" data-val="text_frei">Text freigeben</button>`}
          ${e18.laeuft ? `<button class="v2-btn sm" data-act="ofc-e18" data-val="stop">Versand anhalten</button>` : e18.text_frei && e18.offen ? `<button class="v2-btn sm pri" data-act="ofc-e18" data-val="start">Versand starten</button>` : ""}</div>
        <div class="v2-sub">Erst senden, wenn Website und Mitgliederbereich von außen erreichbar sind (MP6).</div></div>` : ""}
      <div class="v2-tile w12"><h3>WhatsApp-Links</h3><div class="v2-sub">Stehen in der Willkommensmail und im Mitgliederbereich. Gespeichert nur auf der NAS.</div>
        ${feld("ofc-wa-g", "Fanclub-Gruppe (alle Mitglieder)", d.wa_gruppe, "Bekommen alle Mitglieder.")}
        ${feld("ofc-wa-t", "Ticketinfos (Gold und Förder)", d.wa_tickets, "Bekommen nur Gold- und Fördermitglieder.")}
        <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-wa-ok">Speichern</button></div></div>
    </div><div class="v2-sub" style="margin-top:8px">${d.an ? `Adresse für Mitglieder: ${esc(d.url || "–")}/anmelden` : "Portal ist aus (OFC_PORTAL_AN)."} · Anmeldung per Link an die hinterlegte Adresse, keine Passwörter. Mitglieder sehen nur ihre eigenen Daten und nur bezahlte Tickets. Keine KI.</div>`;
}
async function ofcKueVorschau(pid) {
  const v = await jget(`/api/ofc/bereich/kuendigung/${encodeURIComponent(pid)}`);
  if (!v || !v.ok) return renderOfcBereich((v && v.hinweis) || "Fehler.", true);
  openModal("✅ Kündigung bestätigen", `<div class="v2-sub">Das Mitglied kommt ins Archiv (Ende heute, Satzung § 6). ${v.karten_frei ? `<b>${v.karten_frei} unbezahlte Karte(n)</b> kommender Spiele gehen an den Fanclub zurück (Besteller leer).` : "Keine unbezahlten Karten."} ${v.bezahlt_kommend ? "Bezahlte Karten bleiben gültig und werden weiter verschickt." : ""}</div>
    <div class="v2-sub" style="margin-top:8px">Mail an ${esc(v.an)} · <b>${esc(v.betreff)}</b></div><pre class="v2-ofc-mailtext">${esc(v.text)}</pre>
    <label class="v2-ofc-haken"><input type="checkbox" id="ofc-kue-mail" checked><span>Bestätigungsmail senden</span></label>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-kue-ok" data-id="${esc(pid)}">Kündigung bestätigen</button></div><div class="v2-msg" id="ofc-kue-msg"></div>`);
}
async function ofcKueOk(el) {
  el.disabled = true;
  const r = await jpost(`/api/ofc/bereich/kuendigung/${encodeURIComponent(el.dataset.id)}/bestaetigen`, { bestaetigt: true, mail: $("#ofc-kue-mail").checked });
  el.disabled = false;
  if (!r || !r.ok) { const m = $("#ofc-kue-msg"); m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Fehler."; return; }
  closeModal(); renderOfcBereich(`Kündigung bestätigt${r.karten_frei ? ` – ${r.karten_frei} Karte(n) zurück an den Fanclub` : ""}${r.mail ? ", Mail gesendet" : ""}.`);
}
function ofcKueAblehnen(pid) {
  openModal("Kündigung ablehnen", `<div class="v2-sub">Die Anfrage wird zurückgenommen, das Mitglied bleibt Mitglied. Es geht keine Mail raus – bitte sprich das Mitglied selbst an.</div>
    <label class="v2-feld" style="margin-top:8px"><small>Grund (für den Verlauf)</small><input id="ofc-kue-grund" class="v2-inp" style="width:100%;box-sizing:border-box"></label>
    <div class="v2-card-actions"><button class="v2-btn" data-act="ofc-kue-abl-ok" data-id="${esc(pid)}">Ablehnen</button></div><div class="v2-msg" id="ofc-kue-msg"></div>`);
}
async function ofcKueAblOk(el) {
  const r = await jpost(`/api/ofc/bereich/kuendigung/${encodeURIComponent(el.dataset.id)}/ablehnen`, { bestaetigt: true, grund: $("#ofc-kue-grund").value });
  if (!r || !r.ok) { const m = $("#ofc-kue-msg"); m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Fehler."; return; }
  closeModal(); renderOfcBereich("Kündigungsanfrage abgelehnt.");
}
async function ofcMwSperren(k) {
  if (!confirm("Diese Änderung der E-Mail-Adresse sperren? Der Bestätigungslink gilt dann nicht mehr.")) return;
  const r = await jpost(`/api/ofc/bereich/mailwechsel/${encodeURIComponent(k)}/sperren`, { bestaetigt: true });
  renderOfcBereich(r && r.ok ? "Änderung gesperrt." : (r && r.hinweis) || "Fehler.", !(r && r.ok));
}
async function ofcVbLoesen(vid) {
  if (!confirm("Diese Verbindung lösen? Beide bewerben sich dann wieder getrennt.")) return;
  const r = await jpost(`/api/ofc/bereich/verbindung/${encodeURIComponent(vid)}/loesen`, { bestaetigt: true });
  renderOfcBereich(r && r.ok ? "Verbindung gelöst." : (r && r.hinweis) || "Fehler.", !(r && r.ok));
}
async function ofcTexte78(el) {
  const frei = el.dataset.val === "1";
  if (frei && !confirm("Mailtexte M10 (Anfrage Mitbestellen), M11 (Mitbestellen beendet) und M13 (Ergebnis der Bewerbung) freigeben? Ab dann gehen sie bei Bedarf raus.")) return;
  const r = await jpost("/api/ofc/bereich/texte_mp78", { bestaetigt: true, frei });
  renderOfcBereich(r && r.ok ? (frei ? "Mailtexte freigegeben." : "Freigabe zurückgenommen.") : "Fehler.", !(r && r.ok));
}
/* OFC_PORTAL MP10: Loeschfristen -- faellige Loeschungen, Trockenlauf, Loeschen nur nach Bestaetigung */
async function ofcLoe(meldung, fehler) {
  const d = await jget("/api/ofc/loeschung");
  openModal("🧹 Löschfristen (Datenschutz)", (meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}">${esc(meldung)}</div>` : "")
    + `<div class="v2-sub">Abgelehnte Anträge nach 3 Monaten, ehemalige Mitglieder ab dem Ende des Folgejahres (Datenschutzerklärung). Gelöscht wird nur nach deiner Bestätigung: Name, Kontakt, Anschrift und Geburtstag werden unkenntlich, Nummer und Beiträge bleiben für Kasse und Statistik.</div>`
    + ((d && d.faellig || []).map(x => `<div class="v2-list-row"><div class="grow"><b>${esc(x.name || "–")}${x.nummer ? " · " + esc(x.nummer) : ""}</b><small class="v2-sub">${esc(x.grund)} · fällig seit ${esc(datumDe(x.faellig_ab))}</small></div><button class="v2-btn sm" data-act="ofc-loe-vor" data-id="${esc(x.id)}">Löschen …</button></div>`).join("") || emptyRow("Gerade ist nichts fällig.")));
}
async function ofcLoeVor(pid, wunsch) {
  const v = await jget(`/api/ofc/loeschung/${encodeURIComponent(pid)}${wunsch ? "?auf_wunsch=1" : ""}`);
  if (!v || !v.ok) return wunsch ? alert((v && v.hinweis) || "Fehler.") : ofcLoe((v && v.hinweis) || "Fehler.", true);
  openModal("🧹 Löschen bestätigen", `<div class="v2-sub"><b>${esc(v.name || "–")}${v.nummer ? " · Nr. " + esc(v.nummer) : ""}</b> – ${esc(v.grund)}.</div>
    <div class="v2-sub" style="margin-top:8px">Unkenntlich gemacht werden ${v.ereignisse} Einträge (${esc(v.felder.join(", ") || "–")})${v.antrag_kopien ? ` und ${v.antrag_kopien} Antragskopie(n)` : ""}. Das lässt sich nicht rückgängig machen (nur aus einem Backup der letzten 30 Tage).</div>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-loe-ok" data-id="${esc(pid)}" data-val="${wunsch ? "1" : ""}">Endgültig löschen</button> ${wunsch ? `<button class="v2-btn" data-modal-close>Abbrechen</button>` : `<button class="v2-btn" data-act="ofc-loe">Zurück</button>`}</div>`);
}
async function ofcLoeOk(el) {
  if (!confirm("Wirklich endgültig löschen?")) return;
  el.disabled = true;
  const r = await jpost(`/api/ofc/loeschung/${encodeURIComponent(el.dataset.id)}`, { bestaetigt: true, auf_wunsch: el.dataset.val === "1" });
  if (el.dataset.val === "1" && OFC_M_AKTIV && OFC_V.daten) { closeModal(); return renderOfcVz(r && r.ok ? "Gelöscht – persönliche Daten unkenntlich, Nummer und Beiträge bleiben." : (r && r.hinweis) || "Fehler.", !(r && r.ok)); }
  ofcLoe(r && r.ok ? `Gelöscht (${r.felder} Felder${r.antrag_kopien ? `, ${r.antrag_kopien} Antragskopie(n)` : ""}).` : (r && r.hinweis) || "Fehler.", !(r && r.ok));
}
async function ofcE18(el) {
  const a = el.dataset.val;
  if (a === "start" && !confirm("Info-Mail jetzt an alle Mitglieder senden (30 je Stunde, jede Adresse einmal)?")) return;
  const r = await jpost("/api/ofc/bereich/e18", { bestaetigt: true, aktion: a });
  renderOfcBereich(r && r.ok ? "Gespeichert." : (r && r.hinweis) || "Fehler.", !(r && r.ok));
}
async function ofcWaOk(el) {
  el.disabled = true;
  const r = await jpost("/api/ofc/bereich/whatsapp", { bestaetigt: true, gruppe: $("#ofc-wa-g").value.trim(), tickets: $("#ofc-wa-t").value.trim() });
  el.disabled = false;
  renderOfcBereich(r && r.ok ? (r.geaendert ? "WhatsApp-Links gespeichert." : "Keine Änderung.") : (r && r.hinweis) || "Fehler.", !(r && r.ok));
}
/* OFC_PORTAL MP0a: Satzung in LUNA -- gueltige Fassung lesen, Entwurf bearbeiten, freigeben (Vorstandsbeschluss § 20), PDF */
let OFC_SZ = null, OFC_SZ_SICHT = "";
const ofcSzStand = (f) => f && f.ausgabestand ? datumDe(f.ausgabestand) : "";
async function renderOfcSatzung(meldung, fehler) {
  OFC_M_AKTIV = true;
  const d = OFC_SZ = await jget("/api/ofc/satzung");
  const kopf = secHead("📜 OFC · Satzung", `<button class="v2-btn" data-act="ofc-v-zurueck">← Mitglieder</button>`);
  if (!d || !d.ok) { $("#v2-app").innerHTML = kopf + emptyRow("Satzung nicht erreichbar."); return; }
  const g = d.gueltig, e = d.entwurf;
  if (!OFC_SZ_SICHT || !(d.fassungen || []).some(f => f.id === OFC_SZ_SICHT)) OFC_SZ_SICHT = e ? e.id : g ? g.id : "";
  const sicht = [g, e].find(f => f && f.id === OFC_SZ_SICHT) || null;
  const pdfKnopf = (f, pri) => `<a class="v2-btn ${pri ? "pri" : ""}" href="/api/ofc/satzung/${encodeURIComponent(f.id)}/pdf" target="_blank" rel="noopener">⬇ PDF${f.freigegeben_am ? "" : " (Entwurf)"}</a>`;
  const geaendert = new Set(d.entwurf_geaendert || []);
  const text = sicht ? (sicht.paragraphen || []).map(x => `<div class="v2-sz-para${!sicht.freigegeben_am && geaendert.has(x.nr) ? " neu" : ""}">
      <div class="v2-sz-kopf"><h3>§ ${x.nr} ${esc(x.titel)}</h3>${!sicht.freigegeben_am ? `<button class="v2-btn sm" data-act="ofc-sz-para" data-id="${x.nr}" aria-label="§ ${x.nr} bearbeiten">✏️</button>` : ""}</div>
      ${x.absaetze.map(a => `<p class="${/^\(?[a-z]\)/.test(a) ? "ein" : ""}">${esc(a)}</p>`).join("")}</div>`).join("") : "";
  $("#v2-app").innerHTML = kopf + (meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}">${esc(meldung)}</div>` : "") + (!g && !e
    ? `<div class="v2-tile w12">${emptyRow("Noch keine Satzung in LUNA. Der Erst-Import übernimmt die bisherige Fassung (PDF).")}</div>`
    : `<div class="v2-grid">
      ${tile("Gültige Fassung", g ? `<div class="v2-kpi">${esc(ofcSzStand(g) || "–")}</div><div class="v2-sub">Ausgabestand · Fassung ${esc(g.id)}</div><div class="v2-card-actions">${pdfKnopf(g, true)}</div>` : emptyRow("Noch keine."), "w4")}
      ${tile("Entwurf", e ? `<div class="v2-kpi">${geaendert.size} §</div><div class="v2-sub">geändert gegenüber Fassung ${esc(e.basis || "–")}${(e.hinweise || []).length ? " · " + e.hinweise.map(esc).join(" · ") : ""}</div>
          <div class="v2-card-actions">${pdfKnopf(e)} <button class="v2-btn pri" data-act="ofc-sz-frei" data-id="${esc(e.id)}">✅ Freigeben</button></div>`
        : `<div class="v2-sub">Kein Entwurf offen.</div><div class="v2-card-actions"><button class="v2-btn" data-act="ofc-sz-entwurf">＋ Neuer Entwurf</button></div>`, "w4")}
      ${tile("Logo", `${d.logo ? `<img class="v2-sz-logo" src="/api/ofc/satzung/logo.png" alt="HSVInside-Logo">` : `<div class="v2-sub">Noch kein Logo – das PDF erscheint ohne.</div>`}
          <div class="v2-card-actions"><label class="v2-btn sm">🖼 ${d.logo ? "Logo ersetzen" : "Logo hochladen"}<input type="file" id="ofc-sz-logo" accept="image/png,image/jpeg" hidden></label></div>`, "w4")}
      <div class="v2-tile w12"><div class="v2-card-actions" style="margin:0 0 8px">${[g, e].filter(Boolean).map(f => `<button class="v2-btn ${f.id === OFC_SZ_SICHT ? "pri" : ""}" data-act="ofc-sz-sicht" data-id="${esc(f.id)}">${f.freigegeben_am ? "Gültig (" + esc(ofcSzStand(f)) + ")" : "Entwurf"}</button>`).join(" ")}</div>
        ${sicht ? `<div class="v2-sz"><div class="v2-sz-titel"><b>${esc(sicht.titel)}</b><div class="v2-sub">${esc(sicht.untertitel || "")}${ofcSzStand(sicht) ? " · Ausgabestand " + esc(ofcSzStand(sicht)) : " · Ausgabestand wird mit der Freigabe gesetzt"}</div></div>${text}</div>` : ""}</div>
      ${(d.fassungen || []).length > 1 ? `<div class="v2-tile w12"><h3>Fassungen</h3>${d.fassungen.map(f => `<div class="v2-kv v2-ofc-feld"><span>${esc(f.id)}${f.gueltig ? " · gilt" : ""}</span><b>${f.freigegeben_am ? "freigegeben, Ausgabestand " + esc(datumDe(f.ausgabestand || f.freigegeben_am)) : "Entwurf"}</b></div>`).join("")}</div>` : ""}
    </div>`) + `<div class="v2-sub" style="margin-top:8px">Freigegebene Fassungen bleiben unverändert; bearbeitet wird nur der Entwurf. Die Freigabe ist der Vorstandsbeschluss nach § 20 – ab dann gilt die Fassung, Ausgabestand = Datum der Freigabe. Gespeichert auf der NAS, keine KI.</div>`;
  const lg = $("#ofc-sz-logo"); if (lg) lg.addEventListener("change", () => ofcSzLogo(lg.files[0]));
}
function ofcSzLogo(datei) {
  if (!datei) return;
  const r = new FileReader();
  r.onload = async () => { const x = await jpost("/api/ofc/satzung/logo", { bestaetigt: true, bild_base64: String(r.result) });
    renderOfcSatzung(x && x.ok ? "Logo gespeichert." : (x && x.hinweis) || "Fehler.", !(x && x.ok)); };
  r.readAsDataURL(datei);
}
function ofcSzPara(nr) {
  const e = OFC_SZ && OFC_SZ.entwurf, x = e && e.paragraphen.find(p => p.nr === Number(nr)); if (!x) return;
  openModal(`✏️ § ${x.nr} im Entwurf`, `<label class="v2-feld"><small>Überschrift</small><input id="ofc-sz-t" class="v2-inp" style="width:100%;box-sizing:border-box" value="${esc(x.titel)}"></label>
    <label class="v2-feld" style="margin-top:8px"><small>Text – eine Leerzeile trennt die Absätze</small><textarea id="ofc-sz-a" class="v2-inp" rows="14" style="width:100%;box-sizing:border-box">${esc(x.absaetze.join("\n\n"))}</textarea></label>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-sz-para-ok" data-id="${x.nr}">Speichern</button></div><div class="v2-msg" id="ofc-sz-msg"></div>`);
}
async function ofcSzParaOk(el) {
  const e = OFC_SZ.entwurf, ab = $("#ofc-sz-a").value.split(/\n\s*\n/).map(a => a.replace(/\s*\n\s*/g, " ").trim()).filter(Boolean);
  el.disabled = true;
  const r = await jpost(`/api/ofc/satzung/${encodeURIComponent(e.id)}/paragraph`, { bestaetigt: true, nr: Number(el.dataset.id), titel: $("#ofc-sz-t").value, absaetze: ab });
  el.disabled = false;
  if (!r || !r.ok) { const m = $("#ofc-sz-msg"); m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Fehler."; return; }
  closeModal(); renderOfcSatzung(r.geaendert ? `§ ${el.dataset.id} im Entwurf gespeichert.` : "Keine Änderung.");
}
function ofcSzFrei(fid) {
  const heute = new Date().toISOString().slice(0, 10);
  openModal("✅ Satzung freigeben", `<div class="v2-sub">Die Freigabe ist der Vorstandsbeschluss nach § 20 (einstimmig). Danach gilt diese Fassung, die bisherige bleibt als Historie erhalten und lässt sich nicht mehr ändern.</div>
    <label class="v2-feld" style="margin-top:10px"><small>Ausgabestand (Datum der Freigabe)</small><input id="ofc-sz-datum" class="v2-inp" type="date" value="${heute}"></label>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-sz-frei-ok" data-id="${esc(fid)}">Fassung freigeben</button></div><div class="v2-msg" id="ofc-sz-msg"></div>`);
}
async function ofcSzFreiOk(el) {
  if (!confirm("Diese Fassung jetzt freigeben? Sie gilt dann als aktuelle Satzung.")) return;
  el.disabled = true;
  const r = await jpost(`/api/ofc/satzung/${encodeURIComponent(el.dataset.id)}/freigeben`, { bestaetigt: true, datum: $("#ofc-sz-datum").value });
  el.disabled = false;
  if (!r || !r.ok) { const m = $("#ofc-sz-msg"); m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Fehler."; return; }
  closeModal(); OFC_SZ_SICHT = ""; renderOfcSatzung(`Fassung ${r.id} freigegeben – Ausgabestand ${datumDe(r.ausgabestand)}.`);
}
/* OFC_PORTAL MP3: Aufnehmen mit Willkommensmail (M3, anteiliger erster Beitrag) bzw. Ablehnen (M4 optional) */
async function ofcVAufnehmen(pid) {
  const p = OFC_V.daten.personen.find(x => x.id === pid) || {};
  const v = await jget(`/api/ofc/verzeichnis/${encodeURIComponent(pid)}/willkommen`);
  openModal(`✅ ${ofcVName(p)} aufnehmen`, `<div class="v2-sub">${p.quelle === "formular" ? "Antrag aus dem Online-Formular" : "Anfrage"}${p.anfrage_am ? " vom " + esc(datumDe(p.anfrage_am)) : ""}${p.antrag_hinweis ? ` · <span class="v2-badge warn">${esc(p.antrag_hinweis)}</span>` : ""}</div>
    <label class="v2-feld" style="margin-top:10px"><small>Mitgliedsnummer (leer = nächste freie)</small><input id="ofc-auf-nr" class="v2-inp" autocomplete="off" placeholder="nächste freie"></label>
    <label class="v2-ofc-check"><input type="checkbox" id="ofc-auf-mail" ${p.email ? "checked" : "disabled"}><span>📧 Willkommensmail an ${esc(p.email || "– keine Adresse –")} senden (mit Satzung als PDF)</span></label>
    ${v && v.ok ? `<details style="margin-top:8px"><summary class="v2-sub">Vorschau der Mail</summary><div class="v2-sub"><b>${esc(v.betreff)}</b></div><pre class="v2-ofc-mailtext">${esc(v.text)}</pre></details>` : ""}
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-v-aufnehmen-ok" data-id="${esc(pid)}">Aufnehmen</button></div><div class="v2-msg" id="ofc-auf-msg"></div>`);
}
async function ofcVAufnehmenOk(el) {
  const m = $("#ofc-auf-msg"), mail = !!$("#ofc-auf-mail").checked;
  if (!confirm(mail ? "Aufnehmen und Willkommensmail senden?" : "Aufnehmen (ohne Mail)?")) return;
  el.disabled = true; m.className = "v2-msg"; m.textContent = "Speichere …";
  const r = await jpost(`/api/ofc/verzeichnis/${encodeURIComponent(el.dataset.id)}/aufnehmen`, { bestaetigt: true, nummer: ($("#ofc-auf-nr").value || "").trim(), mail });
  el.disabled = false;
  if (!r || !r.ok) { m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Fehler."; return; }
  closeModal();
  return renderOfcVz(`Aufgenommen als Nr. ${r.nummer}.` + (mail ? (r.mail ? " Willkommensmail gesendet." : " Mail NICHT gesendet: " + (r.mail_hinweis || "Fehler")) : ""), mail && !r.mail);
}
function ofcVAblehnen(pid) {
  const p = OFC_V.daten.personen.find(x => x.id === pid) || {};
  openModal(`Anfrage ablehnen`, `<div class="v2-sub">${esc(ofcVName(p))} – ohne Begründung (Satzung § 4 Abs. 2). Der Eintrag bleibt als „abgelehnt“ im Archiv, nichts wird gelöscht.</div>
    <label class="v2-ofc-check"><input type="checkbox" id="ofc-abl-mail" ${p.email ? "" : "disabled"}><span>📧 Absage-Mail an ${esc(p.email || "– keine Adresse –")} senden</span></label>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-v-ablehnen-ok" data-id="${esc(pid)}">Ablehnen</button></div><div class="v2-msg" id="ofc-abl-msg"></div>`);
}
async function ofcVAblehnenOk(el) {
  const m = $("#ofc-abl-msg"), mail = !!$("#ofc-abl-mail").checked;
  if (!confirm("Anfrage wirklich ablehnen?")) return;
  el.disabled = true;
  const r = await jpost(`/api/ofc/verzeichnis/${encodeURIComponent(el.dataset.id)}/ablehnen`, { bestaetigt: true, mail });
  el.disabled = false;
  if (!r || !r.ok) { m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Fehler."; return; }
  closeModal(); return renderOfcVz("Anfrage abgelehnt." + (mail ? (r.mail ? " Absage-Mail gesendet." : " Mail NICHT gesendet.") : ""), mail && !r.mail);
}
/* CEO 2026-12-02: Archivieren/Loeschen direkt in der Zeile (vor der Info-Mail die Liste durchgehen) */
function ofcVZeilenKnopf(p) {
  if (p.status === "mitglied") return `<button class="v2-btn sm" data-act="ofc-v-kuendigen" data-id="${esc(p.id)}" title="Ausgetreten/gekündigt: ins Archiv, keine Nachrichten mehr" aria-label="${esc(ofcVName(p))} archivieren">🗄<span class="v2-knopf-txt"> Archivieren</span></button>`;
  if (["archiv", "abgelehnt"].includes(p.status) && !p.geloescht_am) return `<button class="v2-btn sm" data-act="ofc-loe-wunsch" data-id="${esc(p.id)}" title="Persönliche Daten endgültig löschen" aria-label="${esc(ofcVName(p))} löschen">🗑<span class="v2-knopf-txt"> Löschen</span></button>`;
  return "";
}
function ofcVListe() {
  const d = OFC_V.daten, q = OFC_V.suche.trim().toLowerCase(), el = $("#ofc-v-liste"); if (!d || !el) return;
  const f = OFC_V.filter;
  const liste = d.personen.filter(p => p.status === OFC_V.ansicht || (OFC_V.ansicht === "archiv" && p.status === "abgelehnt"))
    .filter(p => !f || (f === "unzustellbar" ? p.zustellung : OFC_V.ansicht !== "mitglied" || (f === "vorstand" ? p.vorstand : f === "unklar" ? !p.mitgliedschaft : p.mitgliedschaft === f)))
    .filter(p => !q || [ofcVName(p), p.nummer, p.email].some(x => String(x || "").toLowerCase().includes(q)));
  el.innerHTML = liste.map(p => `<div class="v2-list-row klick" data-act="ofc-v-person" data-id="${esc(p.id)}">
      <span class="v2-badge ${p.status === "anfrage" ? "wartet" : "neutral"}">${esc(p.nummer || (p.status === "abgelehnt" ? "abgelehnt" : "Anfrage"))}</span>
      <div class="grow"><b class="v2-umbruch">${esc(ofcVName(p))}</b>
        <small>${[OFC_V_ART[p.mitgliedschaft] || (p.status === "mitglied" ? "ohne Mitgliedschaft" : ""), p.vorstand ? "Vorstand" : "", p.seit ? "seit " + p.seit : "",
          p.status === "anfrage" && p.anfrage_am ? "angefragt " + datumDe(p.anfrage_am) : "", p.quelle === "formular" ? "📝 Formular" : "", p.antrag_hinweis ? "⚠ " + p.antrag_hinweis : "",
          p.status === "abgelehnt" && p.abgelehnt_am ? "abgelehnt " + datumDe(p.abgelehnt_am) : "", p.status === "archiv" && p.gekuendigt_am ? "gekündigt " + datumDe(p.gekuendigt_am) : "",
          p.zustellung ? "✉️ nicht zustellbar: " + p.zustellung.grund : ""].filter(Boolean).map(esc).join(" · ")}</small></div>${ofcVZeilenKnopf(p)}</div>`).join("")
    || emptyRow(q || f ? "Kein Treffer." : "Keine Einträge.");
}
async function ofcVPerson(pid) {
  const r = await jget("/api/ofc/verzeichnis/" + encodeURIComponent(pid)); if (!r || !r.ok) return alert("Eintrag nicht gefunden.");
  const p = r.person;
  const wert = (k) => k === "vorstand" ? (p.vorstand ? "ja" : "") : k === "hsv_mitglied" ? ({ ja: "Ja", nein: "Nein" }[String(p.hsv_mitglied || "").toLowerCase()] || p.hsv_mitglied || "") : k === "mitgliedschaft" ? (OFC_V_ART[p.mitgliedschaft] || "") : (k.endsWith("_am") && p[k] ? datumDe(p[k]) : p[k]);
  const knoepfe = p.status === "mitglied" ? `<button class="v2-btn" data-act="ofc-v-kuendigen" data-id="${esc(pid)}">🗄 Archivieren (gekündigt/ausgetreten)</button>`
    : p.status === "anfrage" ? `<button class="v2-btn pri" data-act="ofc-v-aufnehmen" data-id="${esc(pid)}">Als Mitglied aufnehmen</button> <button class="v2-btn" data-act="ofc-v-ablehnen" data-id="${esc(pid)}">Ablehnen</button>`
    : p.status === "abgelehnt" ? ""
    : `<button class="v2-btn" data-act="ofc-v-wieder" data-id="${esc(pid)}">Wieder aufnehmen</button>`;
  const wunsch = ["anfrage", "abgelehnt", "archiv"].includes(p.status) && !p.geloescht_am ? ` <button class="v2-btn" data-act="ofc-loe-wunsch" data-id="${esc(pid)}">🗑 Löschen</button>` : "";
  openModal(`👤 ${ofcVName(p)}`, `<div class="v2-sub">${p.status === "mitglied" ? "Mitglied Nr. " + esc(p.nummer) : p.status === "anfrage" ? "Anfrage (noch keine Nummer)" : p.status === "abgelehnt" ? "Anfrage abgelehnt – bleibt zur Nachvollziehbarkeit erhalten" : "Gekündigt – im Archiv, keine Nachrichten mehr"}</div>
    ${p.zustellung ? `<div class="v2-msg err">✉️ Mail an ${esc(p.email || "")} nicht zustellbar: ${esc(p.zustellung.grund)}${p.zustellung.code ? " (" + esc(p.zustellung.code) + ")" : ""}${p.zustellung.datum ? " · " + esc(datumDe(p.zustellung.datum)) : ""}. Neue Adresse unter „Bearbeiten“ eintragen – dann verschwindet der Hinweis. <button class="v2-btn sm" data-act="ofc-v-zok" data-id="${esc(pid)}">Wieder zustellbar</button></div>` : ""}
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-v-form" data-id="${esc(pid)}">✏️ Bearbeiten</button> ${knoepfe}${wunsch}</div>
    <div>${OFC_V_FELDER.filter(([k]) => wert(k)).map(([k, l]) => `<div class="v2-kv v2-ofc-feld"><span>${esc(l)}</span><b class="v2-umbruch">${esc(wert(k))}</b></div>`).join("")}</div>
    <h3>🎟 Tickets</h3><div id="ofc-person-tk">${p.nummer ? `<div class="v2-empty">Lade…</div>` : emptyRow("Noch keine Mitgliedsnummer.")}</div>
    <h3>🕘 Verlauf</h3>${r.verlauf.slice().reverse().map(v => `<div class="v2-kv v2-ofc-feld"><span>${esc(zeit(v.ts))}${v.von ? " · " + esc(v.von) : ""}</span><b class="v2-umbruch">${esc(v.felder.join(", "))}</b></div>`).join("") || emptyRow("–")}`);
  if (p.nummer) ofcPersonTickets(p.nummer);
}
function ofcVForm(pid) {
  const p = pid ? (OFC_V.daten.personen.find(x => x.id === pid) || {}) : { nummer: OFC_V.daten.naechste_nummer, mitgliedschaft: "gold" };
  const feld = (k, l, typ = "text") => `<label class="v2-feld"><small>${esc(l)}</small><input id="ofc-vf-${k}" class="v2-inp" type="${typ}" autocomplete="off" value="${esc(p[k] || "")}"></label>`;
  openModal(pid ? `✏️ ${ofcVName(p)}` : "＋ Neues Mitglied", `<div class="v2-ofc-person">
      ${feld("nummer", "Mitgliedsnummer")}${feld("anrede", "Anrede")}${feld("vorname", "Vorname")}${feld("nachname", "Nachname")}
      <label class="v2-feld ofc-voll"><small>E-Mail</small><input id="ofc-vf-email" class="v2-inp" type="email" autocomplete="off" value="${esc(p.email || "")}"></label>
      ${feld("handy", "Handy", "tel")}${feld("geburtstag", "Geburtstag")}
      <label class="v2-feld ofc-voll"><small>Adresse</small><input id="ofc-vf-adresse" class="v2-inp" autocomplete="off" value="${esc(p.adresse || "")}"></label>
      <label class="v2-feld"><small>Mitgliedschaft</small><select id="ofc-vf-mitgliedschaft" class="v2-inp"><option value="">– bitte wählen –</option>${Object.entries(OFC_V_ART).map(([k, l]) => `<option value="${k}" ${p.mitgliedschaft === k ? "selected" : ""}>${l}</option>`).join("")}</select></label>
      ${feld("foerder_betrag", "Förderbetrag (nur Förder)")}
      <label class="v2-feld"><small>Vorstand</small><span><input id="ofc-vf-vorstand" type="checkbox" ${p.vorstand ? "checked" : ""}> im Vorstand</span></label>
      ${feld("seit", "Mitglied seit")}${feld("beitrag", "Beitrag")}${feld("naechste_zahlung", "Nächste Zahlung")}
      <label class="v2-feld"><small>HSV-Mitglied</small><select id="ofc-vf-hsv_mitglied" class="v2-inp">${[["", "– bitte wählen –"], ["ja", "Ja"], ["nein", "Nein"]].map(([k, l]) => `<option value="${k}" ${String(p.hsv_mitglied || "").toLowerCase() === k ? "selected" : ""}>${l}</option>`).join("")}</select></label>${feld("hsv_nr", "HSV-Mitgliedsnummer")}
      <label class="v2-feld ofc-voll"><small>Anderer Fanclub</small><input id="ofc-vf-anderer_fanclub" class="v2-inp" autocomplete="off" value="${esc(p.anderer_fanclub || "")}"></label>
      <label class="v2-feld ofc-voll"><small>PayPal-Adresse (falls anders als die E-Mail)</small><input id="ofc-vf-paypal" class="v2-inp" type="email" autocomplete="off" value="${esc(p.paypal || "")}"></label>
      <label class="v2-feld ofc-voll"><small>Kommentar</small><textarea id="ofc-vf-kommentar" class="v2-inp" rows="3">${esc(p.kommentar || "")}</textarea></label></div>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-v-speichern" data-id="${esc(pid || "")}">Speichern</button></div><div class="v2-msg" id="ofc-vf-msg"></div>`);
}
async function ofcVSpeichern(el) {
  const felder = {};
  ["nummer", "anrede", "vorname", "nachname", "email", "handy", "geburtstag", "adresse", "mitgliedschaft", "foerder_betrag", "seit", "beitrag",
    "naechste_zahlung", "hsv_mitglied", "hsv_nr", "anderer_fanclub", "paypal", "kommentar"].forEach(k => { const i = $("#ofc-vf-" + k); if (i) felder[k] = i.value; });
  felder.vorstand = !!($("#ofc-vf-vorstand") || {}).checked;
  el.disabled = true;
  const r = await jpost("/api/ofc/verzeichnis", { bestaetigt: true, id: el.dataset.id, felder });
  el.disabled = false;
  if (!r || !r.ok) { const m = $("#ofc-vf-msg"); m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Fehler."; return; }
  closeModal(); return renderOfcVz(r.neu ? `Mitglied Nr. ${r.nummer} angelegt.` : (r.geaendert.length ? "Gespeichert: " + r.geaendert.join(", ") : "Keine Änderung."));
}
function ofcVKuendigen(pid) {
  const p = OFC_V.daten.personen.find(x => x.id === pid) || {};
  openModal("🗄 Archivieren", `<div class="v2-sub">${esc(ofcVName(p))} (Nr. ${esc(p.nummer || "–")}) kommt ins Archiv: aus Liste und Suche ausgeblendet, <b>keine Nachrichten mehr</b> (keine Zahlungsbitten, keine Tickets), kein Beitrag ab dem Folgejahr. Gelöscht wird nichts – „Wieder aufnehmen“ geht jederzeit.</div>
    <label class="v2-feld" style="margin-top:10px"><small>Gekündigt/ausgetreten am</small><input id="ofc-vk-datum" class="v2-inp" type="date" value="${new Date().toISOString().slice(0, 10)}"></label>
    <label class="v2-feld"><small>Notiz (optional)</small><input id="ofc-vk-notiz" class="v2-inp" autocomplete="off" maxlength="200"></label>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="ofc-v-kuendigen-ok" data-id="${esc(pid)}">Ins Archiv</button></div><div class="v2-msg" id="ofc-vk-msg"></div>`);
}
async function ofcVAktion(pid, aktion, body, text) {
  if (text && !confirm(text)) return;
  const r = await jpost(`/api/ofc/verzeichnis/${encodeURIComponent(pid)}/${aktion}`, { bestaetigt: true, ...(body || {}) });
  if (!r || !r.ok) return alert((r && r.hinweis) || "Fehler.");
  closeModal();
  return renderOfcVz(aktion === "aufnehmen" ? `Aufgenommen als Mitglied Nr. ${r.nummer}.` : aktion === "kuendigen" ? "Ins Archiv verschoben – bekommt keine Nachrichten mehr (auch nicht die Info-Mail)." : "Wieder aufgenommen.");
}
async function renderOfcMitglieder(neu) {
  OFC_M_AKTIV = true;
  if (!neu) { const u = await jget("/api/ofc/verzeichnis"); if (u && u.ok && u.importiert) return renderOfcVz(); }   // MV2: LUNA-Verzeichnis
  const kopf = secHead("👥 OFC · Mitglieder", `<button class="v2-btn" data-act="ofc-zurueck">← Spiele</button> <button class="v2-btn" data-act="ofc-mitglieder-neu">🔄 Neu laden</button> <button class="v2-btn" data-act="ofc-vz">🗂 LUNA-Verzeichnis</button>`);
  if (!OFC_M.daten || neu) { $("#v2-app").innerHTML = kopf + `<div class="v2-empty">Lese die Tabelle …</div>`; OFC_M.daten = await jget("/api/ofc/mitglieder" + (neu ? "?neu=1" : "")); }
  const d = OFC_M.daten;
  if (!d || !d.ok) { OFC_M.daten = null; $("#v2-app").innerHTML = kopf + `<div class="v2-msg err">${esc((d && d.hinweis) || "Mitgliederliste nicht erreichbar.")}</div>`; return; }
  const tab = (k, l, n) => `<button class="v2-btn ${OFC_M.ansicht === k ? "pri" : ""}" data-act="ofc-m-ansicht" data-id="${k}">${l} (${n})</button>`;
  $("#v2-app").innerHTML = kopf + `<div class="v2-grid">
      ${tile("Mitglieder", `<div class="v2-kpi">${d.summe.mitglieder}</div><div class="v2-sub">mit HSVInside-Nummer</div>`, "v2-ofc-kpi")}
      ${tile("Anfragen", `<div class="v2-kpi">${d.summe.anfragen}</div><div class="v2-sub">ohne Nummer</div>`, "v2-ofc-kpi")}
      <div class="v2-tile w12"><div class="v2-card-actions" style="margin:0 0 8px">${tab("mitglied", "Mitglieder", d.summe.mitglieder)} ${tab("anfrage", "Anfragen", d.summe.anfragen)}</div>
        ${d.hinweise.length ? `<div class="v2-ofc-hinweise" style="margin-bottom:8px">${d.hinweise.map(h => `<span class="v2-badge warn">${esc(h)}</span>`).join("")}</div>` : ""}
        <input id="ofc-m-suche" class="v2-inp" style="width:100%;box-sizing:border-box" type="search" autocomplete="off" placeholder="Name, Nummer oder E-Mail suchen" value="${esc(OFC_M.suche)}">
        <div id="ofc-m-liste" style="margin-top:8px"></div></div>
    </div><div class="v2-sub" style="margin-top:8px">Quelle: Tabelle „Mitgliedschaftsanfrage“, Blatt „${esc(d.blatt)}“ · gelesen ${esc(zeit(d.gelesen))} · nur lesend, nichts gespeichert.</div>`;
  const s = $("#ofc-m-suche"); s.addEventListener("input", () => { OFC_M.suche = s.value; ofcMListe(); });
  ofcMListe();
}
function ofcMListe() {
  const d = OFC_M.daten, q = OFC_M.suche.trim().toLowerCase(), el = $("#ofc-m-liste"); if (!d || !el) return;
  const liste = (OFC_M.ansicht === "mitglied" ? d.mitglieder : d.anfragen)
    .filter(p => !q || [p.name, p.nummer, p.email].some(x => (x || "").toLowerCase().includes(q)));
  el.innerHTML = liste.map(p => `<div class="v2-list-row klick" data-act="ofc-person" data-id="${p.zeile}">
      <span class="v2-badge ${p.nummer ? "neutral" : "wartet"}">${esc(p.nummer || "Anfrage")}</span>
      <div class="grow"><b class="v2-umbruch">${esc(p.name || "–")}</b>
        <small>${[p.mitgliedschaft, p.seit ? "seit " + p.seit : "", !p.nummer && p.eingang ? "eingegangen " + datumDe(p.eingang) : ""].filter(Boolean).map(esc).join(" · ")}</small>
        ${p.hinweise.length ? `<div class="v2-ofc-hinweise">${p.hinweise.map(h => `<span class="v2-badge warn">${esc(h)}</span>`).join("")}</div>` : ""}</div></div>`).join("")
    || emptyRow(q ? "Kein Treffer." : "Keine Einträge.");
}
function ofcPerson(zeile) {
  const d = OFC_M.daten; if (!d) return;
  const p = [...d.mitglieder, ...d.anfragen].find(x => String(x.zeile) === String(zeile)); if (!p) return;
  openModal(`👤 ${p.name || "Person"}`, `<div class="v2-sub">${p.nummer ? "Mitglied Nr. " + esc(p.nummer) : "Anfrage (noch keine Nummer)"} · Zeile ${p.zeile} der Tabelle</div>
    ${p.hinweise.length ? `<div class="v2-ofc-hinweise" style="margin-top:8px">${p.hinweise.map(h => `<span class="v2-badge warn">${esc(h)}</span>`).join("")}</div>` : ""}
    <div style="margin-top:8px">${p.felder.map(([k, v]) => `<div class="v2-kv v2-ofc-feld"><span>${esc(k)}</span><b class="v2-umbruch">${esc(v)}</b></div>`).join("")}</div>
    <h3>🎟 Tickets</h3><div id="ofc-person-tk">${p.nummer ? `<div class="v2-empty">Lade…</div>` : emptyRow("Noch keine Mitgliedsnummer.")}</div>
    <div class="v2-sub" style="margin-top:10px">Ändern nur in der Google-Tabelle – LUNA liest nur. Tickets erscheinen hier, sobald am Ticket das Mitglied gewählt ist.</div>`);
  if (p.nummer) ofcPersonTickets(p.nummer);
}
async function ofcPersonTickets(nummer) {
  const d = await jget(`/api/ofc/mitglied/${encodeURIComponent(nummer)}/tickets`), el = $("#ofc-person-tk"); if (!el) return;
  if (!d || !d.ok) { el.innerHTML = emptyRow("Tickets nicht erreichbar."); return; }
  el.innerHTML = `<div class="v2-kv"><span>${d.anzahl} Ticket(s) bei ${d.spiele} Spiel(en)</span><b>${d.offen_cent ? `<span class="v2-badge warn">offen ${esc(cent2eur(d.offen_cent))}</span>` : `<span class="v2-badge ok">nichts offen</span>`}</b></div>`
    + (d.tickets.map((t, i) => `<div class="v2-list-row klick" data-act="ofc-spiel" data-id="${esc(t.spiel_id)}"><div class="grow"><b class="v2-umbruch">${esc(t.spiel)}</b>
        <small>${[t.spieltag ? datumDe(t.spieltag) : "", t.kennung ? (t.kennung.startsWith("P") ? "Pokal " + t.kennung.slice(1) : t.kennung.startsWith("S") ? t.kennung : t.kennung + ". Spieltag") : "", t.block ? "Block " + t.block : "", t.reihe && t.reihe !== "-" ? "Reihe " + t.reihe : "", t.sitz && t.sitz !== "-" ? "Sitz " + t.sitz : "", t.wallet ? "📱 Wallet" : ""].filter(Boolean).map(esc).join(" · ")}</small></div>
        <div style="text-align:right"><b>${esc(cent2eur(t.preis_cent))}</b><br>${t.bezahlt ? `<span class="v2-badge ok">bezahlt</span>` : `<span class="v2-badge warn">offen</span>`}</div></div>`
        + ((d.tickets[i + 1] || {}).spiel_id !== t.spiel_id ? ofcPersonSpielKnoepfe(d, t.spiel_id, nummer) : "")).join("") || emptyRow("Noch keine Tickets mit dieser Mitgliedsnummer."));
}
/* TV7/E10: je Spiel Zahlungsbitte und Ticketmail direkt aus der Mitgliederansicht (dieselbe Vorschau wie im Spiel) */
function ofcPersonSpielKnoepfe(d, sid, nummer) {
  const tks = d.tickets.filter(x => x.spiel_id === sid), offen = tks.some(x => !x.bezahlt);
  return `<div class="v2-card-actions" style="margin:0 0 10px">${offen ? `<button class="v2-btn sm" data-act="ofc-zb-vs" data-id="${esc(sid)}" data-val="${esc(nummer)}">✉️ Zahlungsbitte</button>` : ""}
    <button class="v2-btn sm" data-act="ofc-tv-vs" data-id="${esc(sid)}" data-val="${esc(nummer)}">🎟 Tickets senden${offen ? " (vor Zahlung)" : ""}</button></div>`;
}
RENDER.reichweite = renderReichweite;
let RW = null, RW_PL = "instagram", RW_CSV = null;
const rwZahl = (n) => n == null ? "–" : Number(n).toLocaleString("de-DE");
const rwDelta = (n) => n == null ? "" : `<span class="delta ${n >= 0 ? "up" : "down"}">${n >= 0 ? "↗ +" : "↘ "}${rwZahl(n)}</span>`;
function rwKurve(p) {   // eine Reihe je Plattform, eigene Skala (Werte liegen um Groessenordnungen auseinander)
  const pkt = p.wochen.filter(w => w.werte.follower != null).map(w => ({ w: w.woche, v: w.werte.follower }));
  if (pkt.length < 2) return `<small class="v2-sub">${pkt.length ? "Verlauf ab der zweiten Woche." : "Noch keine Follower-Zahl."}</small>`;
  const B = 300, H = 70, min = Math.min(...pkt.map(x => x.v)), max = Math.max(...pkt.map(x => x.v)), sp = Math.max(1, max - min);
  const x = (i) => 6 + i * (B - 12) / (pkt.length - 1), y = (v) => H - 8 - (v - min) / sp * (H - 16);
  return `<svg class="v2-rw-kurve" viewBox="0 0 ${B} ${H}" role="img" aria-label="Follower-Verlauf ${esc(p.name)}: ${rwZahl(pkt[0].v)} bis ${rwZahl(pkt[pkt.length - 1].v)}">
    <polyline points="${pkt.map((q, i) => `${x(i).toFixed(1)},${y(q.v).toFixed(1)}`).join(" ")}" fill="none" stroke="var(--v2-accent)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>
    ${pkt.map((q, i) => `<g><circle cx="${x(i).toFixed(1)}" cy="${y(q.v).toFixed(1)}" r="9" fill="transparent"><title>Woche ab ${datumDe(q.w)}: ${rwZahl(q.v)} Follower</title></circle><circle cx="${x(i).toFixed(1)}" cy="${y(q.v).toFixed(1)}" r="${i === pkt.length - 1 ? 4 : 2.5}" fill="var(--v2-accent)" pointer-events="none"/></g>`).join("")}</svg>
    <small class="v2-sub">${datumDe(pkt[0].w)} – ${datumDe(pkt[pkt.length - 1].w)} · ${pkt.length} Wochen</small>`;
}
// META_ZAHLEN MZ5: Meta-Zahlen in Social-Media -> Reichweiten (Tageskurven, Top-Beitraege, Zielgruppe, Stories, Einnahmen)
function mzLinie(pkt, titel) {   // pkt: [{d, v}] Tageswerte; eigene Skala
  const p = pkt.filter(q => q.v != null);
  if (p.length < 2) return `<small class="v2-sub">Verlauf ab dem zweiten Tag.</small>`;
  const B = 300, H = 60, max = Math.max(...p.map(q => q.v), 1);
  const x = (i) => 4 + i * (B - 8) / (p.length - 1), y = (v) => H - 4 - v / max * (H - 10);
  return `<svg class="v2-rw-kurve v2-mz-linie" viewBox="0 0 ${B} ${H}" preserveAspectRatio="none" role="img" aria-label="${esc(titel)}: ${p.length} Tage">
    <polyline points="${p.map((q, i) => `${x(i).toFixed(1)},${y(q.v).toFixed(1)}`).join(" ")}" fill="none" stroke="var(--v2-accent)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>
    ${p.map((q, i) => `<circle cx="${x(i).toFixed(1)}" cy="${y(q.v).toFixed(1)}" r="7" fill="transparent"><title>${datumDe(q.d)}: ${rwZahl(q.v)}</title></circle>`).join("")}</svg>`;
}
function mzSumme(tage, k) { return tage.reduce((a, t) => a + (t[k] || 0), 0); }
function mzPlattform(name, x, felder) {   // felder: [[schluessel, anzeige]]
  const t = x.tage || [];
  if (!t.length) return tile(`${name} · letzte 28 Tage`, emptyRow("Noch keine Tageswerte – LUNA holt sie jede Nacht."), "w6");
  const kv = felder.map(([k, n]) => `<div class="v2-kv"><span>${esc(n)}</span><b>${rwZahl(mzSumme(t, k))}</b></div>`).join("");
  const netto = mzSumme(t, "follows") - mzSumme(t, "unfollows");
  return tile(`${name} · letzte 28 Tage`, `<small class="v2-sub">Aufrufe je Tag</small>${mzLinie(t.map(q => ({ d: q.datum, v: q.aufrufe })), name + " Aufrufe je Tag")}
    <div class="v2-mz-kv">${kv}<div class="v2-kv"><span>Follower netto</span><b>${netto >= 0 ? "+" : ""}${rwZahl(netto)}</b></div></div>
    <small class="v2-sub">${t.length} Tage, ${esc(datumDe(t[0].datum))} – ${esc(datumDe(t[t.length - 1].datum))}. Summen je Tag; Personen können an mehreren Tagen zählen.</small>`, "w6");
}
function mzTop(name, liste) {
  const pl = name === "Facebook" ? "facebook" : "instagram";
  const FMT = { REEL: "🎬 Reel", REELS: "🎬 Reel", FEED: "🖼 Beitrag", added_photos: "🖼 Foto", added_video: "🎞 Video", CAROUSEL_ALBUM: "🖼 Karussell", STORY: "⏱ Story" };
  const zeilen = liste.map(b => { const w = b.werte || {}, extra = [];
    const sh = w.shares ?? w.post_activity_by_action_type_share, sa = w.saved, wz = w.ig_reels_avg_watch_time ?? w.post_video_avg_time_watched;
    if (sh != null) extra.push(`${rwZahl(sh)} Shares`); if (sa != null) extra.push(`${rwZahl(sa)} Saves`);
    if (wz != null) extra.push(`Ø ${(wz / 1000).toFixed(1).replace(".", ",")} s angesehen`);
    const p2 = (x) => Number(x).toLocaleString("de-DE", { maximumFractionDigits: 2 });
    if (b.er_follower != null) extra.push(`Engagement ${p2(b.er_follower)} %${b.er_reichweite != null ? ` (${p2(b.er_reichweite)} % der Erreichten)` : ""}`);
    return `<div class="v2-list-row klick" data-act="mz-beitrag" data-pl="${esc(pl)}" data-id="${esc(b.id)}" role="button" tabindex="0" title="Verlauf ansehen"><span>${esc((FMT[b.format] || "📄").split(" ")[0])}</span><div class="grow"><b>${rwZahl(b.aufrufe)} Aufrufe</b><small>${esc((FMT[b.format] || b.format || "Beitrag").replace(/^\S+ /, ""))} vom ${esc(datumDe(b.datum))}${extra.length ? " · " + extra.join(" · ") : ""}</small></div></div>`; }).join("");
  return zeilen || emptyRow(`Noch keine ${name}-Beiträge gesichert.`);
}
function mzBalken(liste) {
  return liste.map(x => `<div class="v2-mz-bar"><span>${esc(x.name)}</span><i><b style="width:${Math.max(2, Math.min(100, x.prozent))}%"></b></i><small>${esc(String(x.prozent).replace(".", ","))} %</small></div>`).join("");
}
function mzErKurve(v) {   // MZ8: Engagement-Rate je Tag (Prozent), drei Reihen, gemeinsame Skala
  const S = [["gesamt", "Gesamt", "var(--v2-ak-1)"], ["instagram", "Instagram", "var(--v2-ak-2)"], ["facebook", "Facebook", "var(--v2-ak-0)"]].filter(([k]) => v.some(r => r[k] != null));
  const pz = (x) => x == null ? "–" : String(x).replace(".", ",") + " %";
  const letzte = v[v.length - 1] || {};
  const kopf = `<div class="v2-legend" style="flex-wrap:wrap;row-gap:4px">${S.map(([k, n, f]) => `<span style="white-space:nowrap"><i style="background:${f}"></i>${n} ${pz(letzte[k])}</span>`).join("")}</div>`;
  if (v.length < 2) return kopf + `<small class="v2-sub">${v.length ? `Erster Tageswert vom ${esc(datumDe(v[0].datum))} – der Verlauf entsteht ab dem zweiten Tag.` : "Ab heute Nacht schreibt LUNA jeden Tag einen Wert."}</small>`;
  const B = 600, H = 130, max = Math.max(0.01, ...v.flatMap(r => S.map(([k]) => r[k] || 0)));
  const x = (i) => 4 + i * (B - 8) / (v.length - 1), y = (w) => H - 6 - w / max * (H - 16);
  const linien = S.map(([k, , f]) => `<polyline points="${v.map((r, i) => r[k] == null ? null : `${x(i).toFixed(1)},${y(r[k]).toFixed(1)}`).filter(Boolean).join(" ")}" fill="none" stroke="${f}" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>`).join("");
  const treffer = v.map((r, i) => `<rect x="${(x(i) - B / v.length / 2).toFixed(1)}" y="0" width="${(B / v.length).toFixed(1)}" height="${H}" fill="transparent"><title>${datumDe(r.datum)}: ${S.map(([k, n]) => `${n} ${pz(r[k])}`).join(" · ")}</title></rect>`).join("");
  return kopf + `<svg class="v2-sm-kurve" viewBox="0 0 ${B} ${H}" preserveAspectRatio="none" role="img" aria-label="Engagement-Rate je Tag">${linien}${treffer}</svg>
    <small class="v2-sub">${esc(datumDe(v[0].datum))} – ${esc(datumDe(v[v.length - 1].datum))} · Interaktionen je Beitrag ÷ Follower, Beiträge der letzten 30 Tage</small>`;
}
function mzNach(n) {   // MZ10: Stand der Nachfuehrung
  if (!n || !Object.keys(n).length) return "";
  const z = (p) => n[p] ? `${n[p].aktiv} laufend, ${n[p].fertig} fertig` : "–";
  return ` Nachführung: Facebook ${z("facebook")} · Instagram ${z("instagram")}.`;
}
function mzHtml(m) {
  if (!m || !m.facebook) return "";
  const fb = m.facebook, ig = m.instagram, z = ig.zielgruppe || {}, s = ig.stories_7t || {};
  const GES = { M: "Männer", F: "Frauen", U: "ohne Angabe" };
  const warn = (m.fehler || []).length ? `<div class="v2-msg err w12" style="grid-column:1/-1">📉 ${m.fehler.map(f => `Meta-Zahlen ${esc(f.quelle)}: „${esc(f.art)}“ liefert seit ${f.n} Läufen nichts (${esc((f.text || "").slice(0, 80))})`).join("<br>")}</div>` : "";
  const ziel = (z.geschlecht || []).length ? `<h3 class="v2-h3">Geschlecht</h3>${mzBalken(z.geschlecht.map(x => ({ ...x, name: GES[x.name] || x.name })))}
      <h3 class="v2-h3">Alter</h3>${mzBalken(z.alter || [])}<h3 class="v2-h3">Top-Städte</h3>${mzBalken(z.staedte || [])}<h3 class="v2-h3">Top-Länder</h3>${mzBalken(z.laender || [])}
      <small class="v2-sub">Follower-Zielgruppe laut Instagram (Stand ${esc(datumDe(ig.stand_am || m.heute))}).</small>` : emptyRow("Zielgruppe kommt mit dem nächsten Nachtlauf.");
  return warn
    + mzPlattform("Facebook", fb, [["aufrufe", "Aufrufe"], ["zuschauer", "Zuschauer (Summe der Tage)"], ["interaktionen", "Interaktionen"]])
    + mzPlattform("Instagram", ig, [["aufrufe", "Aufrufe"], ["reichweite", "Erreichte Konten (Summe der Tage)"], ["interaktionen", "Interaktionen"], ["profilbesuche", "Profilbesuche"]])
    + tile("Top-Beiträge · 30 Tage", `<div class="v2-mz-zwei"><div><h3 class="v2-h3">Facebook</h3>${mzTop("Facebook", fb.top || [])}</div><div><h3 class="v2-h3">Instagram</h3>${mzTop("Instagram", ig.top || [])}</div></div>
      <small class="v2-sub">Nach Aufrufen; Stand der letzten Sicherung. LUNA führt jeden Beitrag nach, bis Meta keine neuen Zahlen mehr liefert: die ersten 24 Stunden stündlich, bis 48 Stunden alle 2 Stunden, bis Tag 7 alle 6 Stunden, bis Tag 30 alle 3 Tage, bis Tag 90 wöchentlich, danach monatlich.${mzNach(m.nachfuehrung)}</small>`, "w12")
    + tile("Engagement-Rate · Verlauf", mzErKurve(m.engagement_verlauf || []), "w12")
    + tile("Instagram-Zielgruppe", ziel, "w6")
    + tile("Stories & Einnahmen", `<div class="v2-kv"><span>Stories der letzten 7 Tage</span><b>${rwZahl(s.anzahl || 0)}</b></div>
      <div class="v2-kv"><span>Story-Aufrufe (7 Tage)</span><b>${rwZahl(s.aufrufe || 0)}</b></div>
      <div class="v2-kv"><span>Story-Reichweite (Summe je Story)</span><b>${rwZahl(s.reichweite || 0)}</b></div>
      ${m.stories_er_reichweite != null ? `<div class="v2-kv"><span>Story-Engagement (Ø, je Erreichte)</span><b>${String(m.stories_er_reichweite).replace(".", ",")} %</b></div>` : ""}
      ${fb.einnahmen_tage === undefined ? "" : `<div class="v2-kv"><span>Facebook-Einnahmen 30 Tage (Meta-Schätzung)</span><b>${fb.einnahmen_tage ? fremdTxt(fb.einnahmen_30t_usd_cent, "USD") : "–"}</b></div>`}
      <small class="v2-sub">Stories sichert LUNA stündlich, weil Instagram sie nach 24 Stunden löscht. Einnahmen: Metas Schätzung ohne Boni, keine Buchung – Details unter Finanzen → Plattform-Einnahmen.</small>`, "w6");
}
async function renderReichweite(meldung, fehler) {
  const [d, mzd] = await Promise.all([jget("/api/reichweite"), jget("/api/reichweite/meta")]);
  RW = d;
  if (!d) { $("#v2-app").innerHTML = secHead("📊 Reichweiten") + emptyRow("Reichweiten nicht erreichbar (Modul Content nötig)."); return; }
  const M = d.metriken, Q = { hand: "✍️ von Hand", csv: "📄 CSV", api: "🔄 automatisch" };
  const karte = (p) => tile(p.name, `<div class="v2-kpi">${rwZahl(p.follower)} ${rwDelta(p.delta_4w)}</div>
    <div class="v2-sub">Follower${p.stand_woche ? " · Stand Woche ab " + esc(datumDe(p.stand_woche)) : ""}${p.delta_4w != null ? " · Veränderung 4 Wochen" : ""}${p.delta_12w != null ? ` · 12 Wochen ${p.delta_12w >= 0 ? "+" : ""}${rwZahl(p.delta_12w)}` : ""}</div>
    ${rwKurve(p)}${p.luecken.length ? `<div class="v2-rw-luecke"><span class="v2-badge wartet">Lücke</span> <small>keine Werte für ${p.luecken.length === 4 ? "die letzten 4 Wochen" : p.luecken.map(w => "Woche ab " + datumDe(w)).join(", ")}</small></div>` : ""}`, "w3 v2-sl");
  const p = d.plattformen.find(x => x.id === RW_PL) || d.plattformen[0];
  const spalten = Object.keys(M).filter(k => p.wochen.some(w => w.werte[k] != null));
  const tabelle = p.wochen.length ? `<div class="v2-tab-scroll"><table class="v2-table v2-rw-tab"><thead><tr><th>Woche ab</th>${spalten.map(k => `<th style="text-align:right">${esc(M[k].name)}</th>`).join("")}<th>Quelle</th><th></th></tr></thead><tbody>
    ${[...p.wochen].reverse().map(w => `<tr><td>${esc(datumDe(w.woche))}${w.bruch ? ` <span class="v2-badge neutral" title="${esc(d.hinweis)}">vor 15.06.</span>` : ""}</td>${spalten.map(k => `<td style="text-align:right">${rwZahl(w.werte[k])}</td>`).join("")}
      <td><small>${esc([...new Set(Object.values(w.quellen))].map(q => Q[q] || q).join(", "))}</small></td><td style="text-align:right"><button class="v2-btn sm" data-act="rw-weg" data-id="${esc(p.id)}" data-val="${esc(w.woche)}" aria-label="Woche entfernen">✕</button></td></tr>`).join("")}</tbody></table></div>`
    : emptyRow("Noch keine Werte für " + p.name + ".");
  const plWahl = (id, wert) => `<select id="${id}" class="v2-inp">${Object.entries(d.plattform_namen).map(([k, n]) => `<option value="${k}" ${k === wert ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>`;
  const form = `<div class="v2-form"><div class="v2-an-zeile"><label class="v2-feld"><small>Plattform</small>${plWahl("rw-pl", RW_PL)}</label>
      <label class="v2-feld"><small>Woche (ein Tag der Woche)</small><input id="rw-woche" type="date" class="v2-inp" value="${esc(d.letzte_volle_woche)}"></label></div>
    <div class="v2-rw-felder">${Object.entries(M).filter(([k]) => k !== "reichweite_28t").map(([k, m]) => `<label class="v2-feld"><small>${esc(m.name)}${m.art === "stand" ? " (Stand)" : ""}</small><input class="v2-inp rw-wert" data-k="${k}" inputmode="numeric"></label>`).join("")}</div>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="rw-speichern">Speichern</button></div><div id="rw-msg" class="v2-msg"></div>
    <small class="v2-sub">Leere Felder bleiben unverändert. Follower = Stand am Ende der Woche, alle anderen Werte = Summe der Woche.</small></div>`;
  const imp = `<div class="v2-form"><div class="v2-an-zeile"><label class="v2-feld"><small>Plattform</small>${plWahl("rw-csv-pl", RW_PL)}</label>
      <label class="v2-feld"><small>CSV-Export</small><input id="rw-csv" type="file" accept=".csv,text/csv" class="v2-inp"></label></div>
    <div class="v2-card-actions"><button class="v2-btn" data-act="rw-csv-pruefen">Vorschau</button></div><div id="rw-csv-box"></div>
    <small class="v2-sub">Facebook: Business Suite → Insights → Exportieren. TikTok Studio und YouTube Studio: Export als CSV. Erst Vorschau mit Spaltenzuordnung, dann speichern.</small></div>`;
  const rhythmus = rwRhythmus(d.rhythmus);
  $("#v2-app").innerHTML = secHead("📊 Reichweiten", `<span class="v2-sub">${rwZahl(d.follower_summe)} Follower gesamt</span><div class="v2-rw-abruf"><button class="v2-btn" data-act="rw-ig">🔄 Instagram <span class="v2-rw-lang">jetzt </span>abrufen</button><button class="v2-btn" data-act="rw-fb">🔄 Facebook <span class="v2-rw-lang">jetzt </span>abrufen</button></div>`)
    + (meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}" style="margin-bottom:12px">${esc(meldung)}</div>` : "")
    + `<div class="v2-grid">${d.plattformen.map(karte).join("")}
      ${mzHtml(mzd)}
      ${rhythmus}
      ${tile("Wochenwerte", `<div class="v2-tabs" style="margin-bottom:8px">${d.plattformen.map(x => `<button class="${x.id === p.id ? "active" : ""}" data-act="rw-tab" data-id="${esc(x.id)}">${esc(x.name)}</button>`).join("")}</div>${tabelle}<small class="v2-sub">${esc(d.hinweis)} Instagram und Facebook holt LUNA jede Nacht direkt von Meta und sichert alle Zahlen fortlaufend: Tageswerte, volle Wochen, Beiträge und Reels, Zielgruppe; Instagram-Stories stündlich, bevor sie nach 24 Stunden verschwinden. Montags zusätzlich die Instagram-Follower.</small>`, "w12 v2-sl")}
      ${tile("Woche eintragen", form, "w6 v2-sl")}${tile("CSV importieren", imp, "w6 v2-sl")}</div>`;
}
let RW_SOLL = "";   // "plattform:format" in Bearbeitung
const RW_ST = { ok: ["ok", "✓", "Soll erreicht"], unter: ["err", "✗", "unter Soll"], offen: ["warn", "…", "laufende Woche, noch unter Soll"], unbekannt: ["neutral", "–", "kein Wert"] };
function rwRhythmus(r) {   // MONETARISIERUNG M4: Posting-Rhythmus Soll/Ist je Plattform und Format
  if (!r) return "";
  const soll = (mn, mx) => mx == null ? `mind. ${mn}` : mn === mx ? String(mn) : `${mn}–${mx}`;
  const Q = { api: "automatisch gezählt", hand: "von Hand", csv: "aus CSV", pipeline: "von LUNA gepostete Reels (mindestens)" };
  const zeilen = r.plattformen.flatMap(p => p.formate.map(f => {
    const a = f.aktuell, st = RW_ST[a.status], key = `${p.id}:${f.id}`;
    const ist = a.ist == null ? "–" : (a.mindestens ? "≥ " : "") + rwZahl(a.ist);
    const reihe = f.verlauf.map(v => { const [k, z, t] = RW_ST[v.status];
      return `<span class="v2-rw-wk ${k}" title="Woche ab ${esc(datumDe(v.woche))}: ${v.ist == null ? "kein Wert" : (v.mindestens ? "mind. " : "") + v.ist} von ${esc(soll(v.soll_min, v.soll_max))} – ${t}">${z}</span>`; }).join("");
    const edit = RW_SOLL === key ? `<tr class="v2-rw-soll-edit"><td colspan="6"><div class="v2-an-zeile">
        <label class="v2-feld"><small>Mindestens je Woche</small><input id="rw-soll-min" class="v2-inp" type="number" min="0" max="50" value="${esc(String(f.soll_min))}"></label>
        <label class="v2-feld"><small>Höchstens (leer = offen)</small><input id="rw-soll-max" class="v2-inp" type="number" min="0" max="50" value="${f.soll_max == null ? "" : esc(String(f.soll_max))}"></label></div>
        <div class="v2-card-actions"><button class="v2-btn pri sm" data-act="rw-soll-speichern" data-id="${esc(key)}">Soll speichern</button><button class="v2-btn sm" data-act="rw-soll" data-id="">Abbrechen</button></div>
        <small class="v2-sub">Gilt ab dieser Woche; frühere Wochen bleiben am damaligen Soll gemessen.</small><div id="rw-soll-msg" class="v2-msg"></div></td></tr>` : "";
    return `<tr><td><b>${esc(p.name)}</b><br><small>${esc(f.name)}</small>${f.tipp ? `<br><small class="v2-sub">${esc(f.tipp)}</small>` : ""}</td>
      <td style="text-align:right">${esc(soll(f.soll_min, f.soll_max))}</td>
      <td style="text-align:right"><span class="v2-badge ${st[0]}" title="${esc(a.quelle ? Q[a.quelle] || a.quelle : "noch kein Wert")}">${ist}</span></td>
      <td><div class="v2-rw-reihe" role="img" aria-label="Letzte ${f.verlauf.length} Wochen: ${f.erfuellt} von ${f.bewertet} bewerteten Wochen im Soll">${reihe}</div></td>
      <td style="text-align:right"><small>${f.bewertet ? `${f.erfuellt}/${f.bewertet}` : "–"}</small></td>
      <td style="text-align:right"><button class="v2-btn sm" data-act="rw-soll" data-id="${esc(key)}" aria-label="Soll ändern">✎</button></td></tr>${edit}`; })).join("");
  return tile("📅 Posting-Rhythmus", `<div class="v2-tab-scroll"><table class="v2-table v2-rw-rh"><thead><tr><th>Format</th><th style="text-align:right">Soll/Woche</th><th style="text-align:right">diese Woche</th><th>letzte ${r.wochen.length} Wochen</th><th style="text-align:right">im Soll</th><th></th></tr></thead><tbody>${zeilen}</tbody></table></div>
    <small class="v2-sub">${esc(r.hinweis)} ${r.tage_rest ? `Noch ${r.tage_rest} Tag(e) bis Sonntag.` : "Heute endet die Woche."} ✓ erreicht · ✗ unter Soll · … läuft · – kein Wert.</small>`, "w12 v2-sl");
}
async function rwCsvSenden(speichern) {
  const box = $("#rw-csv-box"), f = $("#rw-csv").files[0];
  if (!f && !RW_CSV) return box.innerHTML = `<div class="v2-msg err">Bitte eine CSV-Datei wählen.</div>`;
  if (f) RW_CSV = await new Promise(ok => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1]); r.readAsDataURL(f); });
  const zuordnung = {}; document.querySelectorAll(".rw-zu").forEach(s => { zuordnung[s.dataset.sp] = s.value; });
  const r = await jpost("/api/reichweite/import", { plattform: $("#rw-csv-pl").value, datei: RW_CSV, ...(Object.keys(zuordnung).length ? { zuordnung } : {}), speichern });
  if (!r || !r.ok) return box.innerHTML = `<div class="v2-msg err">${esc((r && r.hinweis) || "Keine Verbindung zum Server.")}</div>`;
  if (speichern) { RW_CSV = null; RW_PL = $("#rw-csv-pl").value; return renderReichweite(`${r.gespeichert} Woche(n) aus der CSV gespeichert.`); }
  const v = r.vorschau, M = RW.metriken, opt = (wert) => `<option value="">— nicht übernehmen —</option><option value="_datum" ${wert === "_datum" ? "selected" : ""}>Datum</option>${Object.entries(M).map(([k, m]) => `<option value="${k}" ${k === wert ? "selected" : ""}>${esc(m.name)}</option>`).join("")}`;
  const ks = [...new Set(v.wochen.flatMap(w => Object.keys(w.werte)))];
  box.innerHTML = `<h3 class="v2-h3">Spalten</h3><div class="v2-rw-zuordnung">${v.spalten.map(sp => `<label class="v2-feld"><small>${esc(sp.name)}</small><select class="v2-inp rw-zu" data-sp="${esc(sp.name)}">${opt(sp.zuordnung)}</select></label>`).join("")}</div>
    <div class="v2-card-actions"><button class="v2-btn sm" data-act="rw-csv-pruefen">Zuordnung anwenden</button></div>
    <h3 class="v2-h3">${v.wochen.length} Woche(n) · ${esc(datumDe(v.von))} – ${esc(datumDe(v.bis))} · ${v.taeglich ? "Tageswerte, zu Wochen zusammengefasst" : "Wochenwerte"}</h3>
    ${v.hinweise.map(h => `<div class="v2-msg">${esc(h)}</div>`).join("")}
    <div class="v2-tab-scroll"><table class="v2-table"><thead><tr><th>Woche ab</th>${ks.map(k => `<th style="text-align:right">${esc(M[k].name)}</th>`).join("")}</tr></thead><tbody>${v.wochen.map(w => `<tr><td>${esc(datumDe(w.woche))}${w.vollstaendig ? "" : " <small>(unvollständig)</small>"}</td>${ks.map(k => `<td style="text-align:right">${rwZahl(w.werte[k])}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="rw-csv-speichern">✓ ${v.wochen.length} Woche(n) speichern</button></div>`;
}
async function renderAufgaben(meldung, fehler) {
  const [d, vl] = await Promise.all([jget("/api/aufgaben"), jget("/api/aufgaben/vorlagen")]);
  if (!d) { $("#v2-app").innerHTML = secHead("✅ To-dos", "") + emptyRow("Nur für Administratoren sichtbar."); return; }
  const g = d.gruppen || {};
  const offen = ["ueberfaellig", "heute", "demnaechst", "ohne_datum"].reduce((n, k) => n + (g[k] || []).length, 0);
  const zeile = (a) => { const er = a.status === "erledigt";
    const wann = [a.faellig ? datumDe(a.faellig) + (a.uhrzeit ? " " + a.uhrzeit : "") : "", a.wiederholung ? "🔁 " + (AUF_WDH.find(([k]) => k === a.wiederholung) || ["", a.wiederholung])[1] : "", a.erinnerung && !er ? "⏰ " + datumDe(a.erinnerung.slice(0, 10)) + " " + a.erinnerung.slice(11, 16) : "", a.quelle === "Telegram/Chat" ? "per Telegram" : "", aufWer(a)].filter(Boolean).join(" · ");
    return `<div class="v2-list-row v2-auf${er ? " erledigt" : ""}"><button class="v2-auf-haken" data-act="auf-haken" data-id="${esc(a.id)}" data-val="${er ? "auf" : "zu"}" aria-label="${er ? "wieder öffnen" : "erledigt"}">${er ? "✓" : ""}</button>
      <div class="grow klick" data-act="auf-bearbeiten" data-id="${esc(a.id)}"><b>${esc(a.titel)}</b><small>${esc(wann)}${a.notiz ? " · " + esc(a.notiz.slice(0, 120)) : ""}</small></div></div>`; };
  const gruppen = AUF_GRUPPEN.filter(([k]) => (g[k] || []).length).map(([k, n]) => tile(`${n} (${g[k].length})`, g[k].map(zeile).join(""), "w12")).join("");
  $("#v2-app").innerHTML = secHead("✅ To-dos", `${offen} offen`) + `${meldung ? `<div class="v2-msg ${fehler ? "err" : "ok"}">${esc(meldung)}</div>` : ""}<div class="v2-grid">
    ${tile("Neues To-do", `<div class="v2-form"><label class="v2-feld"><small>Was ist zu tun? *</small><input id="auf-titel" class="v2-inp" maxlength="200" placeholder="z. B. Kiez Alm wegen Dreh anrufen"></label>
      <div class="v2-an-zeile"><label class="v2-feld"><small>Fällig am</small><input id="auf-faellig" type="date"></label><label class="v2-feld"><small>Uhrzeit</small><input id="auf-uhrzeit" type="time"></label>${aufWdhSelect("auf-wdh", "")}</div>
      <label class="v2-modlbl"><input type="checkbox" id="auf-erinnern" checked> Erinnern (Kalender + Telegram; ohne Uhrzeit um 09:00)</label>
      <details><summary><small>Notiz</small></summary><textarea id="auf-notiz" class="v2-inp" rows="3"></textarea></details>
      <div class="v2-card-actions"><button class="v2-btn pri" data-act="auf-neu">✅ Anlegen</button></div><div id="auf-msg" class="v2-msg"></div>
      <small class="v2-sub">Unterwegs: LUNA per Telegram schreiben, z. B. „To-do: Steuer machen, morgen 9 Uhr“.${d.google ? "" : " Kalender ist nicht verbunden – erinnert wird dann nur per Telegram."}</small></div>`, "w12")}
    ${gruppen || tile("Alles erledigt", emptyRow("Keine offenen To-dos. 🎉"), "w12")}
    ${vl && (vl.vorlagen || []).length ? tile("🔁 Regelmäßige Datenlieferungen (Monetarisierung)", `<div class="v2-form">${vl.vorlagen.map(v => `<label class="v2-modlbl v2-auf-vorlage"><input type="checkbox" class="auf-vl" value="${esc(v.id)}" ${v.aktiv ? "disabled" : ""}> <span><b>${esc(v.titel)}</b><small>${esc(v.wann)}${v.aktiv ? " · ✓ läuft schon" : ""} — ${esc(v.notiz)}</small></span></label>`).join("")}
      <div class="v2-card-actions"><button class="v2-btn pri" data-act="auf-vorlagen">🔁 Ausgewählte anlegen</button></div><div id="auf-vl-msg" class="v2-msg"></div>
      <small class="v2-sub">Jede Vorlage wird ein wiederkehrendes To-do mit Erinnerung (Kalender + Telegram). Beim Erledigen legt LUNA den nächsten Termin an.</small></div>`, "w12") : ""}</div>`;
  const t = $("#auf-titel"); if (t) t.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); aufAktion("auf-neu"); } });
}
// KONTAKTE K2: Firma und Ansprechpartner am To-do
function aufWer(a) { return [a.kunde ? "🏢 " + (a.kunde_name || a.kunde) : "", a.ansprechpartner ? "👤 " + (a.ansprechpartner_name || a.ansprechpartner) : ""].filter(Boolean).join(" · "); }
async function aufBearbeiten(id) {
  const d = await jget("/api/aufgaben"); const g = (d && d.gruppen) || {};
  const a = Object.values(g).flat().find(x => x.id === id); if (!a) return renderAufgaben("To-do nicht gefunden.", true);
  openModal("✅ To-do bearbeiten", `<div class="v2-form"><label class="v2-feld"><small>Titel *</small><input id="aufb-titel" class="v2-inp" maxlength="200" value="${esc(a.titel)}"></label>
    <div class="v2-an-zeile"><label class="v2-feld"><small>Fällig am</small><input id="aufb-faellig" type="date" value="${esc(a.faellig)}"></label><label class="v2-feld"><small>Uhrzeit</small><input id="aufb-uhrzeit" type="time" value="${esc(a.uhrzeit)}"></label></div>
    <label class="v2-feld"><small>Erinnerung (leer = keine)</small><input id="aufb-erinnerung" type="datetime-local" value="${esc(a.erinnerung)}"></label>
    ${aufWdhSelect("aufb-wdh", a.wiederholung)}
    <label class="v2-feld"><small>Notiz</small><textarea id="aufb-notiz" class="v2-inp" rows="4">${esc(a.notiz)}</textarea></label>
    <div class="v2-card-actions"><button class="v2-btn pri" data-act="auf-speichern" data-id="${esc(id)}">Speichern</button><button class="v2-btn danger" data-act="auf-loeschen" data-id="${esc(id)}">Löschen</button></div><div id="aufb-msg" class="v2-msg"></div>
    ${a.kunde ? `<div class="v2-list-row klick" data-act="kunde-detail" data-id="${esc(a.kunde)}"><div class="grow"><b>${esc(aufWer(a))}</b><small>Firma öffnen</small></div></div>` : ""}
    <small class="v2-sub">Angelegt ${esc(zeit(a.angelegt))}${a.quelle ? " · " + esc(a.quelle) : ""}${a.termin_id ? " · 📅 im Kalender" : ""}</small></div>`);
}
async function aufAktion(act, id, val) {
  let r;
  if (act === "auf-neu") {
    const titel = ($("#auf-titel").value || "").trim(); if (!titel) return kundenMsg("auf-msg", "Bitte einen Titel eingeben.", false);
    const faellig = $("#auf-faellig").value, uhrzeit = $("#auf-uhrzeit").value;
    if (uhrzeit && !faellig) return kundenMsg("auf-msg", "Für eine Uhrzeit bitte auch ein Datum wählen.", false);
    const wiederholung = $("#auf-wdh").value;
    if (wiederholung && !faellig) return kundenMsg("auf-msg", "Für eine Wiederholung bitte ein Fälligkeitsdatum wählen.", false);
    r = await jpost("/api/aufgaben", { titel, faellig, uhrzeit, wiederholung, notiz: ($("#auf-notiz").value || "").trim(), ...($("#auf-erinnern").checked ? {} : { erinnerung: "" }) });
    if (!r || r.ok === false) return kundenMsg("auf-msg", (r && r.hinweis) || "Fehler.", false);
    return renderAufgaben("Angelegt: " + r.aufgabe.titel + (r.hinweis_kalender ? " – " + r.hinweis_kalender : ""), !!r.hinweis_kalender);
  }
  if (act === "auf-vorlagen") {
    const ids = [...document.querySelectorAll(".auf-vl:checked")].map(x => x.value);
    if (!ids.length) return kundenMsg("auf-vl-msg", "Bitte mindestens eine Vorlage ankreuzen.", false);
    r = await jpost("/api/aufgaben/vorlagen", { ids });
    if (!r || r.ok === false) return kundenMsg("auf-vl-msg", (r && r.hinweis) || "Fehler.", false);
    glockeAktualisieren();
    return renderAufgaben(`Angelegt: ${r.angelegt.join(", ") || "nichts (lief schon)"}` + (r.hinweis_kalender ? " – " + r.hinweis_kalender : ""), !!r.hinweis_kalender);
  }
  if (act === "auf-haken") r = await jpost(`/api/aufgaben/${encodeURIComponent(id)}/erledigen`, { erledigt: val === "zu" });
  if (act === "auf-bearbeiten") return aufBearbeiten(id);
  if (act === "auf-speichern") {
    r = await jpost(`/api/aufgaben/${encodeURIComponent(id)}`, { titel: $("#aufb-titel").value, faellig: $("#aufb-faellig").value, uhrzeit: $("#aufb-uhrzeit").value, erinnerung: ($("#aufb-erinnerung").value || "").slice(0, 16), notiz: $("#aufb-notiz").value, wiederholung: $("#aufb-wdh").value });
    if (!r || r.ok === false) return kundenMsg("aufb-msg", (r && r.hinweis) || "Fehler.", false);
    closeModal();
  }
  if (act === "auf-loeschen") {
    if (!confirm("To-do wirklich löschen?")) return;
    r = await jpost(`/api/aufgaben/${encodeURIComponent(id)}/loeschen`, {}); closeModal();
  }
  if (!r || r.ok === false) return renderAufgaben((r && r.hinweis) || "Fehler.", true);
  glockeAktualisieren();
  return renderAufgaben(r.hinweis_kalender || "", !!r.hinweis_kalender);
}

/* NETZWERK_WACHE N1-N3: nur lesen und melden -- Uebersicht, Befunde, Geraete benennen (abgefragt wird vom Bot) */
RENDER.netzwerk = renderNetzwerk;
let NW_FILTER = "pruefen";
const NW_AMPEL = { ok: ["ok", "🟢 in Ordnung"], info: ["neutral", "🔵 Hinweis"], warn: ["warn", "🟠 prüfen"], alarm: ["err", "🔴 handeln"] };
const NW_BEREICH = { fritz: "📶 Fritz!Box", nas: "🗄 NAS", aussen: "🌐 Außensicht" };
async function renderNetzwerk() {
  const d = await jget("/api/netzwerk");
  if (!d) { $("#v2-app").innerHTML = secHead("🛡 Netzwerk-Wache", "") + emptyRow("Nur für Administratoren sichtbar."); return; }
  const e = d.einstellungen || {}, B = d.bereiche || {}, A = d.ampel || {};
  const haken = (ok, t) => `<div class="v2-kv"><span>${t}</span><b>${ok ? "✅" : "—"}</b></div>`;
  const einrichten = !e.aktiv || !e.fritz ? tile("Einrichtung", `${haken(e.aktiv, "Wache eingeschaltet (NETZWERK_WACHE=1)")}${haken(e.fritz, "Fritz!Box-Konto (FRITZBOX_USER/FRITZBOX_PASSWORD)")}${haken(e.dsm, "NAS-Konto (DSM_USER/DSM_PASSWORD)")}
    <small class="v2-sub">Die Zugangsdaten trägst du selbst in die <code>.env</code> auf der NAS ein, danach Container neu starten. LUNA liest nur – sie ändert nichts an Fritz!Box oder NAS.</small>`, "w12") : "";
  const ampelKachel = (k) => { const a = NW_AMPEL[A[k] || (B[k] ? "ok" : "")] || ["neutral", "– noch kein Lauf"];
    return tile(NW_BEREICH[k], `<span class="v2-badge ${a[0]}">${a[1]}</span><small class="v2-sub" style="display:block;margin-top:6px">${B[k] ? "Stand " + esc(zeitKurz(B[k].ts)) : "noch nicht abgefragt"}</small>`, "w4"); };
  const befunde = Object.entries(B).flatMap(([k, x]) => (x.befunde || []).map(b => ({ ...b, k }))).sort((a, b) => ({ alarm: 0, warn: 1, info: 2 }[a.stufe] ?? 3) - ({ alarm: 0, warn: 1, info: 2 }[b.stufe] ?? 3));
  const befundListe = befunde.map(b => `<div class="v2-list-row"><span class="v2-badge ${(NW_AMPEL[b.stufe] || ["neutral"])[0]}">${esc((NW_AMPEL[b.stufe] || ["", b.stufe])[1])}</span><div class="grow"><b>${esc(b.text)}</b><small>${esc(NW_BEREICH[b.k] || b.k)}</small></div></div>`).join("");
  const f = (B.fritz || {}).roh || {}, n = (B.nas || {}).roh || {}, au = (B.aussen || {}).roh || {};
  const kv = (l, w) => w === undefined || w === null || w === "" ? "" : `<div class="v2-kv"><span>${l}</span><b>${w}</b></div>`;
  const fritz = B.fritz ? kv("Gerät", esc([(f.geraet || {}).NewModelName, (f.geraet || {}).NewSoftwareVersion].filter(Boolean).join(" · ")))
    + kv("Internet", f.internet ? (f.internet.verbunden ? "verbunden" : "<span style='color:var(--v2-red)'>getrennt</span>") + (f.internet.ip ? " · " + esc(f.internet.ip) : "") : "")
    + kv("Update", f.update ? (f.update.verfuegbar ? "⚠️ " + esc(f.update.version || "verfügbar") : "aktuell") : "")
    + kv("Portfreigaben", (f.ports || []).length ? (f.ports || []).map(p => esc(`${p.protokoll} ${p.extern} → ${p.ziel}:${p.intern}${p.aktiv ? "" : " (aus)"}`)).join("<br>") : "keine")
    + kv("Fernzugang", f.fernzugang ? (f.fernzugang.an ? "an" : "aus") : "") + kv("UPnP", f.upnp ? (f.upnp.an ? "an" : "aus") : "")
    + kv("WLAN", (f.wlan || []).map(w => esc(`${w.ssid || "Netz " + w.nr}: ${w.an ? "an" : "aus"}`)).join("<br>")) : emptyRow("Noch keine Abfrage.");
  const vol = ((n.speicher || {}).volumes || []).map(v => esc(`${v.name}: ${v.zustand || "–"}${v.frei_prozent != null ? ", " + v.frei_prozent + " % frei" : ""}`)).join("<br>");
  const pl = ((n.speicher || {}).platten || []).map(p => esc(`${p.name}: ${p.zustand || "–"}${p.temp ? ", " + p.temp + " °C" : ""}`)).join("<br>");
  const nas = B.nas ? kv("System", esc([(n.system || {}).model, (n.system || {}).firmware_ver].filter(Boolean).join(" · "))) + kv("Volumes", vol) + kv("Platten", pl)
    + kv("Update", n.update ? (n.update.verfuegbar ? "⚠️ " + esc(n.update.version || "verfügbar") : "aktuell") : "")
    + kv("Sicherheitsberater", n.sicherheitsberater ? esc(n.sicherheitsberater.stufe || "–") : "")
    + ((n.ohne_rechte || []).length ? `<small class="v2-sub">Ohne Rechte (in DSM ansehen): ${esc(n.ohne_rechte.join(", "))}</small>` : "") : emptyRow("Noch keine Abfrage (täglich 06:00).");
  const aussen = B.aussen ? kv("Zertifikat " + esc(e.host || ""), au.zert_tage != null ? `noch ${au.zert_tage} Tage` : "nicht lesbar")
    + kv("DDNS", au.dns ? esc(au.dns) + (au.wan_ip ? (au.dns === au.wan_ip ? " ✅" : " ⚠️ Fritz!Box: " + esc(au.wan_ip)) : "") : "") + kv("Freigaben-Soll", esc((e.ports_soll || []).join(", "))) : emptyRow("Noch keine Abfrage (täglich 06:00).");
  const g = d.geraete || [], neu = g.filter(x => x.bekannt !== true);
  const sicht = NW_FILTER === "pruefen" ? neu : NW_FILTER === "gast" ? g.filter(x => x.gast) : g;
  const chips = [["pruefen", `Zu prüfen (${neu.length})`], ["alle", `Alle (${g.length})`], ["gast", "Gastnetz"]].map(([k, l]) => `<button class="v2-chip ${NW_FILTER === k ? "on" : ""}" data-act="nw-filter" data-val="${k}">${l}</button>`).join("");
  const zeile = (x) => `<div class="v2-list-row v2-nw-geraet"><span class="v2-badge ${x.bekannt === true ? "ok" : x.bekannt === false ? "err" : "warn"}">${x.bekannt === true ? "bekannt" : x.bekannt === false ? "unbekannt" : "neu"}</span>
    <div class="grow"><b>${esc(x.name || x.fritz_name || "ohne Namen")}</b><small>${esc(x.ip || "–")} · ${esc(x.mac)} · ${esc(x.gast ? "Gastnetz" : x.schnittstelle || "–")}${x.zuletzt ? " · zuletzt " + esc(zeitKurz(x.zuletzt)) : ""}${x.quelle ? " · " + esc(x.quelle) : ""}</small></div>
    <div class="v2-nw-akt">${x.bekannt !== true ? `<button class="v2-btn sm" data-act="nw-bekannt" data-id="${esc(x.mac)}" data-val="1">✅ Kenne ich</button>` : ""}${x.bekannt !== false ? `<button class="v2-btn sm" data-act="nw-bekannt" data-id="${esc(x.mac)}" data-val="0">❓</button>` : ""}
      <button class="v2-btn sm" data-act="nw-name" data-id="${esc(x.mac)}" title="Umbenennen">✎</button><button class="v2-btn sm" data-act="nw-loeschen" data-id="${esc(x.mac)}" title="Aus der Liste entfernen">🗑</button></div></div>`;
  $("#v2-app").innerHTML = secHead("🛡 Netzwerk-Wache", "") + `<div class="v2-grid">${einrichten}
    ${["fritz", "nas", "aussen"].map(ampelKachel).join("")}
    ${tile(`Befunde (${befunde.length})`, befundListe || emptyRow("Keine offenen Befunde."), "w12", `<small class="v2-sub">nur lesen – LUNA ändert nichts selbst</small>`)}
    ${tile("📶 Fritz!Box", fritz, "w4")}${tile("🗄 NAS", nas, "w4")}${tile("🌐 Außensicht", aussen, "w4")}
    ${tile(`Geräte im Netz (${g.length})`, `<div class="v2-chips" style="margin-bottom:8px">${chips}</div>` + (sicht.map(zeile).join("") || emptyRow(NW_FILTER === "pruefen" ? "Alle Geräte sind als bekannt markiert." : "Noch keine Geräte.")), "w12")}</div>`;
}
async function renderSystem() {
  const sub = SUBTAB.system || "leistung";
  STATE = await jget("/api/state") || STATE;
  let body;
  if (sub === "leistung") body = leistungHtml(await jget("/api/performance"));
  if (sub === "research") body = (STATE.research || []).map(r => `<div class="v2-list-row"><span class="v2-badge neutral">${esc(firstOf(r, ["status", "abteilung"], ""))}</span><div class="grow"><b>${esc(firstOf(r, ["frage", "titel"], ""))}</b>${r.id ? `<small>${esc(r.id)}</small>` : ""}</div></div>`).join("") || emptyRow("Keine Research-Tickets.");
  if (sub === "meldungen") body = (STATE.meldungen || []).map(m => `<div class="v2-list-row"><span class="v2-badge neutral">${esc(m.abteilung || "")}</span><div class="grow"><b>${esc(m.text)}</b><small>${esc(zeitKurz(m.ts))}</small></div></div>`).join("") || emptyRow("Keine Meldungen.");
  if (sub === "aktivitaet") body = (STATE.aktivitaet || []).map(a => `<div class="v2-list-row"><span class="v2-badge live">Live</span><div class="grow"><b>${esc(a.akteur || "")}</b> ${esc(a.aktion || "")}<small>${esc(zeitKurz(a.ts))}</small></div></div>`).join("") || emptyRow("Keine Aktivität.");
  if (sub === "finanzen") { const f = STATE.finance || {}; body = `<div class="v2-kv"><span>Monatsbudget</span><b>${esc(f.monatsbudget || "unbekannt")}</b></div><div class="v2-kv"><span>Offene Aufträge</span><b>${(STATE.antraege || []).length}</b></div><div class="v2-kv"><span>Offene Research-Tickets</span><b>${(STATE.research || []).length}</b></div>`; }
  $("#v2-app").innerHTML = secHead("System") + tabs("system", [["leistung", "Leistung"], ["research", "Research"], ["meldungen", "Meldungen"], ["aktivitaet", "Aktivität"], ["finanzen", "Finanzen"]]) + `<div class="v2-tile w12">${body}</div>`;
}

/* =========================== Team =========================== */
RENDER.team = renderTeam;
async function renderTeam() {
  const t = await jget("/api/team") || {};
  if (!t.verfuegbar) { $("#v2-app").innerHTML = secHead("Team") + `<div class="v2-tile w12">${emptyRow("Nutzer-Tabelle nicht verfügbar — SQL-Migration luna_os_users in Supabase ausführen.")}</div>`; return; }
  const users = (t.users || []).map(u => `<div class="v2-card"><div class="v2-card-h"><span class="v2-badge ${u.is_active === false ? "neutral" : "aktiv"}">${u.is_active === false ? "Inaktiv" : "Aktiv"}</span><b>${esc(u.display_name || u.username)}</b></div>
    <div class="v2-sub">@${esc(u.username)} · ${esc(rolleLbl[u.role] || u.role || "")} · Module: ${(u.allowed_modules || []).map(esc).join(", ") || "—"}${u.role === "owner" ? " (alle)" : ""}</div>
    <div class="v2-card-actions"><button class="v2-btn" data-act="team-aktiv" data-id="${esc(u.username)}" data-val="${u.is_active === false ? "1" : "0"}">${u.is_active === false ? "Aktivieren" : "Deaktivieren"}</button></div></div>`).join("") || emptyRow("Noch keine Nutzer.");
  const mods = (t.module || []).map(m => `<label class="v2-modlbl"><input type="checkbox" class="team-mod" value="${esc(m.id)}"> ${esc(m.label)}</label>`).join("");
  const rollen = (t.rollen || ["content"]).map(r => `<option value="${esc(r)}">${esc(rolleLbl[r] || r)}</option>`).join("");
  const form = `<div class="v2-form"><input id="team-username" placeholder="Benutzername (Login)"><input id="team-name" placeholder="Anzeigename (optional)"><input id="team-pw" type="password" placeholder="Passwort"><select id="team-role">${rollen}</select><div class="v2-mods"><small>Module (leer = Standard der Rolle):</small>${mods}</div><button class="v2-btn pri" data-act="team-save">Anlegen / aktualisieren</button><div id="team-msg" class="v2-msg"></div></div>`;
  $("#v2-app").innerHTML = secHead("Team") + `<div class="v2-grid">${tile("Neuen Nutzer anlegen", form, "w5")}${tile("Nutzer", users, "w7")}</div>`;
}

/* =========================== Einstellungen =========================== */
const SETTING_KEYS = ["depot_stop_pct", "depot_target_pct", "depot_alerts", "paper_stop_pct", "paper_target_pct",
  "paper_order_betrag_usd", "paper_dip_schwelle_pct", "briefing_morgen_stunde", "briefing_abend_stunde",
  "ruhezeit_von", "ruhezeit_bis", "alert_investment", "alert_crm", "alert_security", "alert_content",
  "briefing_audio", "abfahrt_erinnerung", "kundenpflege_tage", "wochenplanung", "wochenrueckblick"];
const SETTING_BOOLS = new Set(["depot_alerts", "alert_investment", "alert_crm", "alert_security", "alert_content", "briefing_audio", "abfahrt_erinnerung", "wochenplanung", "wochenrueckblick"]);
const SETTING_OPT = new Set(["ruhezeit_von", "ruhezeit_bis"]);
RENDER.einstellungen = renderEinstellungen;
// BF-83: jede Einstellung speichert beim Umlegen bzw. Verlassen des Feldes (change) -- ein uebersehener
// Speichern-Knopf liess „Morgen-Briefing vorlesen“ ungespeichert. Fehlschlag: Schalter zurueck, Meldung rot.
document.addEventListener("change", async (e) => {
  const el = e.target; const k = el && el.id && el.id.startsWith("set-") ? el.id.slice(4) : "";
  if (!SETTING_KEYS.includes(k)) return;
  const wert = SETTING_BOOLS.has(k) ? el.checked : SETTING_OPT.has(k) && el.value.trim() === "" ? null : el.value;
  const msg = $("#set-msg"); if (msg) { msg.textContent = "Speichere …"; msg.className = "v2-msg"; }
  const r = await jpost("/api/settings", { settings: { [k]: wert } });
  const ok = !!(r && r.ok && (r.gespeichert || []).includes(k));
  if (!ok && SETTING_BOOLS.has(k)) el.checked = !el.checked;
  if (msg) { msg.textContent = ok ? "Gespeichert ✓" : "Fehler beim Speichern"; msg.className = "v2-msg " + (ok ? "ok" : "err"); }
});
RENDER.auftraege = () => { SUBTAB.angebote = "auftraege"; return renderAngebote(); };   // eigener Punkt, gleiche Seite
// VORSCHLAGSPAUSE P1: ein Schalter fuer alle Investment-Vorschlaege (Telegram + LUNA-OS); Tracking laeuft weiter
function invPauseHtml(p) {
  p = p || {};
  if (!p.pausiert) return `<div class="v2-inv-pause"><div class="grow"><b>Investment-Vorschläge sind an</b><small>Telegram-Freigaben, Hinweise, Glocke und Vorschlagsliste laufen normal.</small></div>
    <button class="v2-btn" data-act="inv-pause" data-val="an">⏸ Vorschläge pausieren</button></div>`;
  return `<div class="v2-inv-pause an"><div class="grow"><b>⏸ Investment-Vorschläge pausiert</b><small>seit ${esc(zeit(p.seit))}${p.von ? " · " + esc(p.von) : ""} · Tracking, Prognosen und Auswertung laufen weiter, der Paper-Stop-Loss schützt weiter.
    ${p.unterdrueckt ? ` ${p.unterdrueckt} Vorschlag/Vorschläge seitdem nur protokolliert.` : " Seitdem nichts unterdrückt."}</small></div>
    <button class="v2-btn pri" data-act="inv-pause" data-val="aus">▶ Vorschläge wieder an</button></div>`;
}
async function invPauseSetzen(an) {
  if (!an || confirm("Investment-Vorschläge systemweit pausieren?\n\nKeine Freigaben, Hinweise oder Vorschläge mehr – weder per Telegram noch in LUNA-OS. Tracking und Prognosen laufen weiter, der Paper-Stop-Loss schützt weiter.")) {
    const r = await jpost("/api/settings", { vorschlaege_pausiert: !!an });
    if (!r || !r.ok) return alert("Speichern fehlgeschlagen.");
    return AKTIV === "investment" ? renderInvestment() : renderEinstellungen();
  }
}
// KOPFZEILE K4: Erscheinungsbild (je Geraet) und LUNAs Darstellung (Orb/Hologramm, geraeteuebergreifend) -- aus der Kopfzeile hierher
function darstellungHtml() {
  let m = "light"; try { m = localStorage.getItem("luna-v2-theme") || "light"; } catch { }
  const seg = (act, wahl, opts) => `<div class="v2-seg" role="group">${opts.map(([v, l]) => `<button class="${wahl === v ? "on" : ""}" data-act="${act}" data-val="${v}" aria-pressed="${wahl === v}">${l}</button>`).join("")}</div>`;
  return `<div class="v2-set-row"><span class="v2-set-lbl">Erscheinungsbild<small>gilt für dieses Gerät</small></span>${seg("theme-setzen", m, [["light", "☀ Hell"], ["dark", "🌙 Dunkel"], ["auto", "◐ System"]])}</div>`
    + (ME.avatar_enabled === false ? "" : `<div class="v2-set-row"><span class="v2-set-lbl">LUNA erscheint als<small>Orb oder 3D-Hologramm – auf allen Geräten</small></span>${seg("avatar-setzen", PREFS.avatar === "hologramm" ? "hologramm" : "orb", [["orb", "● Orb"], ["hologramm", "✦ Hologramm"]])}</div>`);
}
async function renderEinstellungen() {
  const [cfg0, pause] = await Promise.all([jget("/api/settings"), jget("/api/investment/pause")]);
  const cfg = cfg0 || {};
  const nInp = (k, label, sub) => `<label class="v2-set-row"><span class="v2-set-lbl">${esc(label)}${sub ? `<small>${esc(sub)}</small>` : ""}</span><input id="set-${k}" class="v2-inp" type="number" step="any" value="${cfg[k] != null ? esc(String(cfg[k])) : ""}" style="width:120px"></label>`;
  const chk = (k, label, sub) => `<label class="v2-set-row"><span class="v2-set-lbl">${esc(label)}${sub ? `<small>${esc(sub)}</small>` : ""}</span><input id="set-${k}" type="checkbox" ${cfg[k] ? "checked" : ""}></label>`;
  const a = nInp("depot_stop_pct", "Stop-Loss-Hinweis", "ab −x %") + nInp("depot_target_pct", "Take-Profit-Hinweis", "ab +x %") + chk("depot_alerts", "Advisory-Alerts (Telegram)", "an/aus");
  const b = nInp("paper_stop_pct", "Auto-Stop-Loss", "verkauft ab −x %") + nInp("paper_target_pct", "Take-Profit-Vorschlag", "ab +x %") + nInp("paper_order_betrag_usd", "Standard-Order-Betrag", "USD je 1-Tap-Kauf") + nInp("paper_dip_schwelle_pct", "Live-Dip-Empfindlichkeit", "% Bewegung");
  const c = nInp("briefing_morgen_stunde", "Morgen-Briefing", "Stunde 0–23") + nInp("briefing_abend_stunde", "Abend-Briefing", "Stunde 0–23") + nInp("ruhezeit_von", "Nicht stören von", "Stunde (leer = aus)") + nInp("ruhezeit_bis", "Nicht stören bis", "Stunde (leer = aus)") + chk("alert_investment", "Alerts: Investment") + chk("alert_crm", "Alerts: CRM") + chk("alert_security", "Alerts: Security") + chk("alert_content", "Alerts: Content")
    + chk("briefing_audio", "Morgen-Briefing vorlesen", "kurze Sprach-Ergänzung in Telegram, ca. 1 Min. (lokale LUNA-Stimme, kostenlos, ca. 10 Min. nach dem Text)")
    + chk("abfahrt_erinnerung", "Abfahrts-Erinnerung", "bei Terminen mit Ort – ab Büro, ohne Live-Verkehr")
    + nInp("kundenpflege_tage", "Kundenpflege-Hinweis", "nach so vielen Tagen ohne Vorgang (0 = aus)")
    + chk("wochenplanung", "Wochenplanung (Montag)", "Zeitblöcke für offene To-dos vorschlagen – eingetragen wird erst nach deinem ✅")
    + chk("wochenrueckblick", "Wochenrückblick (Freitag 16 Uhr)", "erledigt, offen, Rechnungen, nächste Woche");
  const actions = `<span id="set-msg" class="v2-msg">Änderungen werden sofort gespeichert</span>`;   // BF-83: kein Speichern-Knopf mehr
  $("#v2-app").innerHTML = secHead("Einstellungen", actions) + `<div class="v2-grid">
    ${tile("🎨 Darstellung", darstellungHtml(), "w12")}
    ${pause ? tile("📈 Investment-Vorschläge", invPauseHtml(pause), "w12") : ""}
    ${tile("🏦 Echtes Depot (Beratung)", a, "w4")}
    ${tile("💼 Paper-Depot (Spielgeld)", b, "w4")}
    ${tile("🔔 Benachrichtigungen & Briefings", c, "w4")}
    ${tile("🧠 Feste Regeln für LUNA", `<div id="set-regeln"><div class="v2-empty">Lade …</div></div>`, "w12")}
    ${tile("✉️ Textbausteine & Signatur", `<div id="set-tb"><div class="v2-empty">Lade …</div></div>`, "w12")}
    ${tile("🔐 Anmeldung & Geräte", `<div id="set-anmeldung"><div class="v2-empty">Lade …</div></div>`, "w12")}
  </div><div class="v2-sub" style="margin-top:8px">Gilt für Anzeige, Telegram-Hinweise und Briefings. Moduswechsel (advisory→paper→live) und Budget bleiben separat abgesichert.</div>`;
  anmeldungBox(); tbLaden(); regelnLaden();
}
// JARVIS J7: Regeln, die der CEO LUNA per Korrektur beigebracht hat -- bestätigen, ablehnen, löschen
async function regelnLaden(meldung) {
  const box = $("#set-regeln"); if (!box) return;
  const d = await jget("/api/regeln"); if (!d) { box.innerHTML = emptyRow("Nicht verfügbar."); return; }
  const zeile = (r, offen) => `<div class="v2-regel"><div class="v2-regel-text">${esc(r.text)}${r.anlass ? `<small>Anlass: ${esc(r.anlass)}</small>` : ""}</div>
    <div class="v2-card-actions">${offen ? `<button class="v2-btn sm pri" data-act="regel" data-val="${esc(r.id)}:bestaetigen">✅ Als Regel merken</button><button class="v2-btn sm" data-act="regel" data-val="${esc(r.id)}:ablehnen">❌ Nein</button>`
      : `<button class="v2-btn sm" data-act="regel" data-val="${esc(r.id)}:loeschen">Löschen</button>`}</div></div>`;
  box.innerHTML = (meldung ? `<div class="v2-msg ${meldung.ok ? "ok" : "err"}" style="margin-bottom:10px">${esc(meldung.text)}</div>` : "")
    + `<small class="v2-sub">Korrigierst du LUNA, schlägt sie eine Regel vor. Erst nach deinem ✅ gilt sie – in jedem Gespräch, bis du sie löschst. Höchstens ${d.max} Regeln.</small>`
    + (d.offen.length ? `<div class="v2-sub" style="margin-top:10px"><b>Wartet auf dich (${d.offen.length})</b></div>` + d.offen.map(r => zeile(r, true)).join("") : "")
    + `<div class="v2-sub" style="margin-top:10px"><b>Aktiv (${d.aktiv.length})</b></div>`
    + (d.aktiv.length ? d.aktiv.map(r => zeile(r, false)).join("") : emptyRow("Noch keine Regeln – korrigiere LUNA einfach im Chat."));
}
// TEXTBAUSTEINE T1: Vorlagen je Belegart + Signatur (wirken ab dem naechsten Versand)
let TB = null;
const TB_BEISPIEL = { anrede: "Guten Tag Anna Muster,", anrede_moin: "Moin Anna Muster,", vorname: "Anna", nachname: "Muster", kunde: "Kiez Alm Gastro GmbH",
  nummer: "AN-2026-0012", titel: "Herbstkampagne", titel_zusatz: " – Herbstkampagne", zu_titel: " zu „Herbstkampagne“", titel_quote: " „Herbstkampagne“",
  betrag: "1.600,00 €", gueltig_bis: "19.10.2026", praesentation: "Unsere Präsentation ansehen: https://canva.link/…", angebot: "AN-2026-0012",
  zu_angebot: "zu unserem Angebot AN-2026-0012", faellig: "20.10.2026", rechnungsart: "Rechnung", bezug: "RE-2026-0007", rechnung: "RE-2026-0007",
  stufe: "1. Mahnung", mahnung_im_text: "1. Mahnung", frist: "27.10.2026", version_zusatz: "", titel_oder_vorgang: "Herbstkampagne" };
async function tbLaden(meldung) {
  const d = await jget("/api/crm/textbausteine"); if (!d) { const b = $("#set-tb"); if (b) b.innerHTML = emptyRow("Nicht verfügbar."); return; }
  TB = { d: d.textbausteine, arten: d.arten, ph: d.platzhalter, darf: d.darf_aendern, art: (TB && TB.art) || "angebot", fokus: null };
  tbZeichnen(meldung);
}
function tbVorschau(art, v) {
  const f = (t) => String(t || "").replace(/\{([a-z_]+)\}/g, (_, k) => TB_BEISPIEL[k] ?? "").replace(/[ \t]{2,}/g, " ").replace(/\n{3,}/g, "\n\n").trim();
  return `Betreff: ${f(v.betreff)}\n\n${f(v.text)}\n\n${TB.d.signatur || "(noch keine Signatur – es gilt „Mit freundlichen Grüßen …“)"}`;
}
function tbZeichnen(meldung) {
  const box = $("#set-tb"); if (!box || !TB) return;
  const art = TB.art, liste = TB.d.vorlagen[art] || [], ro = TB.darf ? "" : "disabled";
  box.innerHTML = (meldung ? `<div class="v2-msg ${meldung.ok ? "ok" : "err"}" style="margin-bottom:10px">${esc(meldung.text)}</div>` : "")
    + `<small class="v2-sub">Gilt für jede Mail ab dem nächsten Versand – „Senden …“ über LUNA und „✉️ Im Mail-Programm öffnen“. Vor dem Versand kannst du den Text für die eine Mail noch anpassen. Bereits versendete Mails bleiben unverändert.</small>
    <label class="v2-feld" style="margin-top:10px"><small>Signatur (steht unter jedem Text)</small><textarea id="tb-signatur" class="v2-inp" rows="7" ${ro}>${esc(TB.d.signatur)}</textarea></label>
    ${ro ? "" : `<div class="v2-tb-link"><button class="v2-btn sm" data-act="tb-link">🔗 Link einfügen</button><small class="v2-sub">Klickbare Wörter so schreiben: <code>[Instagram](https://instagram.com/hanserautisch)</code> – im Mail-Programm erscheint nur „Instagram“ als Link.</small></div>`}
    <div class="v2-chips v2-tb-arten">${Object.entries(TB.arten).map(([k, l]) => `<button class="v2-chip ${k === art ? "on" : ""}" data-act="tb-art" data-val="${esc(k)}">${esc(l)} <small>${(TB.d.vorlagen[k] || []).length}</small></button>`).join("")}</div>
    ${liste.map((v, i) => `<div class="v2-tb-vorlage" data-i="${i}"><div class="v2-an-zeile"><label class="v2-feld"><small>Name der Vorlage</small><input class="v2-inp tb-name" value="${esc(v.name)}" ${ro}></label>
        <label class="v2-modlbl"><input type="radio" name="tb-std" data-act="tb-standard" data-val="${i}" ${v.standard ? "checked" : ""} ${ro}> Standard</label></div>
      <label class="v2-feld"><small>Betreff</small><input class="v2-inp tb-betreff" value="${esc(v.betreff)}" ${ro}></label>
      <label class="v2-feld"><small>Text (Signatur kommt automatisch darunter)</small><textarea class="v2-inp tb-text" rows="8" ${ro}>${esc(v.text)}</textarea></label>
      <details class="v2-pz"><summary>Vorschau mit Beispielwerten</summary><pre class="v2-mail-text">${esc(tbVorschau(art, v))}</pre></details>
      ${TB.darf && liste.length > 1 ? `<div class="v2-card-actions"><button class="v2-btn sm" data-act="tb-weg" data-val="${i}">Vorlage löschen</button></div>` : ""}</div>`).join("")}
    <small class="v2-sub">Platzhalter (antippen = an der Cursor-Stelle einfügen):</small>
    <div class="v2-chips v2-tb-ph">${Object.entries(TB.ph[art] || {}).map(([k, l]) => `<button class="v2-chip" data-act="tb-ph" data-val="${esc(k)}" title="${esc(l)}">{${esc(k)}}</button>`).join("")}</div>
    ${TB.darf ? `<div class="v2-card-actions" style="margin-top:10px"><button class="v2-btn" data-act="tb-neu">+ Neue Vorlage (${esc(TB.arten[art])})</button><button class="v2-btn pri" data-act="tb-speichern">Textbausteine speichern</button></div>` : `<small class="v2-sub">Nur ansehen – ändern darf der CEO (Modul Finanzen).</small>`}
    <div id="tb-msg" class="v2-msg"></div>`;
  box.querySelectorAll(".tb-betreff, .tb-text, .tb-name").forEach(i => i.addEventListener("focus", () => { TB.fokus = i; }));
}
function tbUebernehmen() {                                    // Formularwerte der aktuellen Belegart in TB.d
  if (!TB || !$("#set-tb")) return;
  const sig = $("#tb-signatur"); if (sig) TB.d.signatur = sig.value;
  const liste = TB.d.vorlagen[TB.art] || [];
  document.querySelectorAll("#set-tb .v2-tb-vorlage").forEach(el => { const v = liste[Number(el.dataset.i)]; if (!v) return;
    v.name = $(".tb-name", el).value; v.betreff = $(".tb-betreff", el).value; v.text = $(".tb-text", el).value; });
}
async function tbAktion(act, id, val, el) {
  if (!TB) return;
  if (act === "tb-ph") { const f = TB.fokus; if (!f) return kundenMsg("tb-msg", "Erst in Betreff oder Text tippen, dann den Platzhalter wählen.", false);
    const p = f.selectionStart ?? f.value.length; f.value = f.value.slice(0, p) + `{${val}}` + f.value.slice(f.selectionEnd ?? p); f.focus(); return; }
  tbUebernehmen();
  const liste = TB.d.vorlagen[TB.art];
  if (act === "tb-art") { TB.art = val; TB.fokus = null; return tbZeichnen(); }
  if (act === "tb-neu") { const std = liste.find(v => v.standard) || liste[0]; liste.push({ id: "", name: "Neue Vorlage", betreff: std.betreff, text: std.text, standard: false }); return tbZeichnen(); }
  if (act === "tb-weg") { if (!confirm("Diese Vorlage löschen?")) return; const [weg] = liste.splice(Number(val), 1); if (weg && weg.standard && liste[0]) liste[0].standard = true; return tbZeichnen(); }
  if (act === "tb-standard") { liste.forEach((v, i) => { v.standard = i === Number(val); }); return; }
  if (act === "tb-speichern") {
    const r = await jpost("/api/crm/textbausteine", { textbausteine: TB.d });
    if (!r || r.ok === false) return kundenMsg("tb-msg", (r && r.hinweis) || "Keine Verbindung.", false);
    return tbLaden({ ok: true, text: r.geaendert === false ? "Keine Änderung." : "Gespeichert – gilt ab dem nächsten Versand." });
  }
}
// Etappe 2 + 6: Passkeys (Face ID) und angemeldete Geraete; Optionen fuer Face ID vorab holen (iOS: Abfrage direkt im Tipp)
let PK_VOR = null;
const pkVorbereiten = () => { PK_VOR = null; if (window.LunaPasskey && LunaPasskey.unterstuetzt()) LunaPasskey.vorbereitenEinrichten().then(v => { PK_VOR = v; }).catch(() => { }); };
async function anmeldungBox(meldung) {
  const box = $("#set-anmeldung"); if (!box) return;
  const d = await jget("/api/sitzungen"); if (!d) { box.innerHTML = emptyRow("Nicht verfügbar."); return; }
  const kann = window.LunaPasskey && LunaPasskey.unterstuetzt();
  const dt = (t) => t ? new Date(t).toLocaleString("de-DE", { day: "2-digit", month: "2-digit", year: "2-digit", hour: "2-digit", minute: "2-digit" }) : "–";
  box.innerHTML = (meldung ? `<div class="v2-msg ${meldung.ok ? "ok" : "err"}" style="margin-bottom:10px">${esc(meldung.text)}</div>` : "")
    + `<div class="v2-kv"><span><b>Face ID / Passkey</b><br><small class="v2-sub">Anmelden ohne Passwort. Der geheime Schlüssel bleibt auf dem Gerät.</small></span>
      ${kann ? `<button class="v2-btn pri" data-act="pk-einrichten">Auf diesem Gerät einrichten</button>` : `<small class="v2-sub">Einrichten geht in Safari/der WebApp über https://os.hanserautisch.synology.me</small>`}</div>`
    + (d.passkeys.length ? d.passkeys.map(p => `<div class="v2-kv"><span>🔑 ${esc(p.geraet || "Passkey")} <small class="v2-sub">eingerichtet ${esc(dt(p.erstellt))} · zuletzt ${esc(dt(p.zuletzt))}</small></span><button class="v2-btn" data-act="pk-loeschen" data-id="${esc(p.id)}">Entfernen</button></div>`).join("") : `<div class="v2-kv"><span class="v2-sub">Noch kein Passkey eingerichtet.</span></div>`)
    + `<div class="v2-kv" style="margin-top:10px"><span><b>Angemeldete Geräte</b><br><small class="v2-sub">Jede Anmeldung hält 30 Tage und verlängert sich bei Nutzung.</small></span>
      <span style="display:flex;gap:8px;flex-wrap:wrap">${d.sitzungen.length > 1 ? `<button class="v2-btn" data-act="sz-alle">Alle anderen abmelden</button>` : ""}${d.per_cookie ? `<button class="v2-btn" data-act="logout">Abmelden</button>` : ""}</span></div>`
    + (d.sitzungen.length ? d.sitzungen.map(z => `<div class="v2-kv"><span>${z.aktuell ? "📍" : "💻"} ${esc(z.geraet || "Gerät")}${z.aktuell ? " <b>(dieses Gerät)</b>" : ""} <small class="v2-sub">seit ${esc(dt(z.erstellt))} · zuletzt ${esc(dt(z.zuletzt))}</small></span>${z.aktuell ? "" : `<button class="v2-btn" data-act="sz-widerrufen" data-id="${esc(z.id)}">Abmelden</button>`}</div>`).join("")
      : `<div class="v2-kv"><span class="v2-sub">Keine Anmeldung per Login-Seite (dieser Browser nutzt noch das alte Login-Fenster).</span></div>`);
  pkVorbereiten();
}
async function passkeyEinrichten(nachher) {
  try {
    const vor = PK_VOR || await LunaPasskey.vorbereitenEinrichten(); PK_VOR = null;
    await LunaPasskey.einrichten(vor);
    try { localStorage.setItem("luna-pk-gefragt", "1"); } catch { }
    return nachher({ ok: true, text: "Face ID ist eingerichtet. Beim nächsten Login einfach „Mit Face ID anmelden“ tippen." });
  } catch (e) {
    return nachher({ ok: false, text: e && e.name === "NotAllowedError" ? "Abgebrochen." : e && e.name === "InvalidStateError" ? "Auf diesem Gerät ist schon ein Passkey eingerichtet." : ("Hat nicht geklappt: " + (e.message || e)) });
  }
}
// Nach einem Passwort-Login einmal je Geraet anbieten: „Beim naechsten Mal mit Face ID?“
function passkeyAngebot() {
  const hat = document.cookie.split(";").some(c => c.trim().startsWith("luna_pk_anbieten="));
  if (!hat) return;
  document.cookie = "luna_pk_anbieten=; Max-Age=0; path=/";
  let gefragt = false; try { gefragt = localStorage.getItem("luna-pk-gefragt") === "1"; } catch { }
  if (gefragt || !(window.LunaPasskey && LunaPasskey.unterstuetzt())) return;
  pkVorbereiten();
  const el = document.createElement("div"); el.className = "v2-pk-angebot"; el.id = "v2-pk-angebot";
  el.innerHTML = `<b>Beim nächsten Mal mit Face ID anmelden?</b><span>Dann brauchst du auf diesem Gerät kein Passwort mehr.</span>
    <div><button class="v2-btn pri" data-act="pk-angebot-ja">Einrichten</button><button class="v2-btn" data-act="pk-angebot-nein">Nicht jetzt</button></div>`;
  document.body.appendChild(el);
}

/* =========================== Aktionen =========================== */
const reFreig = () => AKTIV === "dash" ? renderDash() : renderFreigaben();  // Antrags-Aktion aus Dashboard ODER Freigaben
async function handleAct(act, el) {
  const id = el.dataset.id, val = el.dataset.val, asset = el.dataset.asset, typ = el.dataset.typ;
  const flash = (m) => { const o = el.textContent; el.textContent = m; return o; };
  if (formUngespeichert() && ["re-festschreiben", "an-senden", "an-versendet", "re-verwerfen", "an-status", "ab-neu", "ab-detail",
      "an-detail", "re-detail", "bv-oeffnen", "konzept", "ma-detail", "re-senden", "ab-senden", "ab-entsperren", "ab-rechnung", "ab-vorkasse",
      "ab-geliefert-form", "ab-status", "an-entsperren", "re-fest-senden", "re-bearbeiten"].includes(act)
      && !confirm("Im Formular gibt es ungespeicherte Änderungen. Ohne Speichern weitermachen?\n(Abbrechen = zurück, dann unten „Speichern“)")) return;
  switch (act) {
    case "pk-einrichten": return passkeyEinrichten(m => anmeldungBox(m));
    case "pk-angebot-ja": return passkeyEinrichten(m => { const b = $("#v2-pk-angebot"); if (b) b.innerHTML = `<b>${esc(m.text)}</b><div><button class="v2-btn" data-act="pk-angebot-nein">Schließen</button></div>`; });
    case "pk-angebot-nein": { try { localStorage.setItem("luna-pk-gefragt", "1"); } catch { } const b = $("#v2-pk-angebot"); if (b) b.remove(); return; }
    case "pk-loeschen": if (!confirm("Diesen Passkey entfernen? Auf dem Gerät klappt Face ID dann nicht mehr (Passwort geht weiter).")) return; await jpost("/api/passkey/loeschen", { id }); return anmeldungBox({ ok: true, text: "Passkey entfernt. Tipp: auch in den iPhone-Einstellungen unter Passwörter löschen." });
    case "sz-widerrufen": { const r = await jpost("/api/sitzungen/widerrufen", { id }); return anmeldungBox({ ok: true, text: `${(r && r.abgemeldet) || 0} Gerät abgemeldet.` }); }
    case "sz-alle": { if (!confirm("Alle anderen Geräte abmelden?")) return; const r = await jpost("/api/sitzungen/widerrufen", { alle: true }); return anmeldungBox({ ok: true, text: `${(r && r.abgemeldet) || 0} Gerät(e) abgemeldet.` }); }
    case "logout": await jpost("/api/logout"); location.href = "/login?abgemeldet=1"; return;
    case "antrag-freigeben": await jpost(`/api/antraege/${id}/freigeben`); return reFreig();
    case "antrag-ablehnen": { const grund = prompt("Grund der Ablehnung?", ""); if (grund === null) return; await jpost(`/api/antraege/${id}/ablehnen`, { grund }); return reFreig(); }
    case "antrag-revidieren": { const feedback = prompt("Was soll anders/besser sein? LUNA überarbeitet den Antrag (du musst neu freigeben).", ""); if (feedback === null) return; flash("⏳ überarbeitet…"); await jpost(`/api/antraege/${id}/revidieren`, { feedback }); return reFreig(); }
    case "antrag-loeschen": if (!confirm("Antrag wirklich löschen?")) return; await jpost(`/api/antraege/${id}/loeschen`); return reFreig();
    case "antrag-mehr": { flash("⏳ Agenten…"); const r = await jpost(`/api/antraege/${id}/mehr-info`); if (r && r.bewertung) alert("LUNA-Bewertung:\n\n" + r.bewertung); return reFreig(); }
    case "antrag-reformat": if (!confirm("Alle offenen Anträge neu formatieren? Freigegebene werden zurückgesetzt.")) return; flash("⏳ formatiert…"); await jpost("/api/antraege/neu-formatieren"); return reFreig();
    case "antrag-detail": return antragDetail(id);
    case "roadmap-detail": return roadmapDetail(id);
    case "crm-todo": await jpost(`/api/crm/todo/${id}/erledigen`); return renderCrm();
    case "crm-sync": { flash("⏳ synchronisiert…"); const r = await jpost("/api/crm/sync"); if (r && r.api_fehler) alert("Instagram-Sync-Fehler:\n" + r.api_fehler); else if (r && r.ok === false) alert("Sync nicht möglich:\n" + (r.hinweis || "unbekannt")); return renderCrm(); }
    case "crm-firma": return crmFirma(id);
    case "an-neu": return anEditor("", id || "");
    case "an-detail": return anDetail(id);
    case "an-bearbeiten": return anDetail(id);
    case "bl-ansicht": { const w = el.closest(".v2-ansicht"); if (!w) return; w.dataset.ansicht = val;
      w.querySelectorAll(".v2-ansicht-wahl button").forEach(b => b.classList.toggle("on", b.dataset.val === val));
      try { localStorage.setItem("luna-beleg-ansicht", val); } catch { } return; }
    case "an-pos-neu": { $("#an-pos").insertAdjacentHTML("beforeend", anProduktZeile()); const n = $("#an-pos").lastElementChild; anSumme(); const sel = n && $(".an-p-produkt", n); if (sel) sel.focus(); return; }
    case "an-firma-wahl": return firmaWaehlen(id);
    case "kat-speichern": return katalogSpeichern();
    case "kat-neu": return katalogFormatNeu(Number(id));
    case "pl-pdf": return preislistePdf();
    case "an-pos-weg": { const z = el.closest(".v2-an-pos"); if (z) z.remove(); return anSumme(); }
    case "an-speichern": return anSpeichern(id);
    case "ab-manuell": return anEditor("", "", "auftrag");
    case "ab-form-speichern": return abFormSpeichern(id);
    case "ab-entsperren": return abEntsperren(id);
    case "inv-pause": return invPauseSetzen(val === "an");
    case "ew-neu": return ewNeu(id);
    case "ew-speichern": return ewSpeichern(id);
    case "ew-sig-neu": return ewPadLeeren(id);
    case "ew-senden": return ewSenden(id);
    case "ew-senden-jetzt": return ewSendenJetzt(id);
    case "ew-widerruf": return ewWiderruf(id);
    case "theme-setzen": themeSetzen(val); return renderEinstellungen();
    case "avatar-setzen": await setAvatarPref(val); return renderEinstellungen();
    case "anb-filter": ANB_FILTER = val; return renderAnbieter();
    case "an-entsperren": { const grund = (prompt("Das Angebot ist schon versendet. Warum wird es geändert? (steht im Verlauf; die Erinnerungen der alten Fassung entfallen, danach neue Fassung senden)", "") || "").trim();
      if (!grund) return;
      const r = await jpost(`/api/crm/angebote/${encodeURIComponent(id)}/entsperren`, { grund });
      if (!r || !r.ok) return alert((r && r.hinweis) || "Keine Verbindung zum Server.");
      if (AKTIV === "angebote") renderAngebote();
      return anDetail(id, [`Version ${r.fassung} – jetzt im Formular ändern, speichern und erneut senden.`, ...(r.hinweise || [])].join("\n")); }
    case "ab-manuell-speichern": return abManuellSpeichern();
    case "an-mail": { flash("⏳ erstellt…"); const r = await jpost(`/api/crm/angebote/${encodeURIComponent(id)}/mailentwurf`, {}); return anDetail(id, r && r.ok ? `Gmail-Entwurf an ${r.an} mit PDF angelegt — in Gmail prüfen und selbst senden. Danach hier „Als versendet markieren“.` : ((r && r.hinweis) || "Fehler."), !(r && r.ok)); }
    case "an-versendet": {
      if (!confirm("Hast du das Angebot auf anderem Weg verschickt (nicht über „Senden“)? Danach ist es nicht mehr änderbar, und die Kalender-Erinnerungen werden angelegt.")) return;
      flash("⏳ …"); const r = await jpost(`/api/crm/angebote/${encodeURIComponent(id)}/versendet`, {});
      if ((AKTIV === "angebote" || AKTIV === "auftraege")) renderAngebote();
      return anDetail(id, r && r.ok ? ["Als versendet markiert.", ...(r.termine || []).map(t => `📅 ${t.titel} (${new Date(t.datum).toLocaleDateString("de-DE")})`), ...(r.hinweise || [])].join("\n") : ((r && r.hinweis) || "Fehler."), !(r && r.ok));
    }
    case "bl-detail": return blDetail(id);
    case "bl-buchen": return blBuchen(id);
    case "bl-bezahlt-form": return blBezahltForm(id);
    case "bl-pos-neu": { $("#bl-pos").insertAdjacentHTML("beforeend", blPosZeile({})); return blPosSync(); }
    case "bl-pos-weg": { el.closest(".v2-bl-pos").remove(); return blPosSync(); }
    case "bl-pos-diff": {
      const w = blPosWerte(), diff = feld2cent(($("#bl-betrag") || {}).value) - w.reduce((x, p) => x + feld2cent(p.betrag), 0);
      if (!diff) return;
      $("#bl-pos").insertAdjacentHTML("beforeend", blPosZeile({ text: diff > 0 ? "Versand / Sonstiges" : "Rabatt", betrag: cent2feld(diff), kategorie: (w.find(p => p.kategorie && p.kategorie !== "privat") || {}).kategorie || "" }));
      return blPosSync();
    }
    case "bl-box-zu": { const bx = $("#bl-aktion-box"); if (bx) bx.innerHTML = ""; return; }
    case "bl-bezahlt": {
      const r = await jpost(`/api/finanzen/belege/${encodeURIComponent(id)}/bezahlt`, { datum: $("#blz-datum").value, betrag: $("#blz-betrag").value.trim() || null, notiz: $("#blz-notiz").value.trim(), zuordnung_jahr: zehnTageWert("blz-zuord") });
      if (!r || !r.ok) return kundenMsg("blz-msg", (r && r.hinweis) || "Fehler.", false);
      if (AKTIV === "belege") renderBelege(); if (AKTIV === "finanzen") renderFinanzen();
      return blDetail(id, r.rest_cent ? `Zahlung ${cent2eur(Math.abs(r.betrag_cent))} gebucht — offen: ${cent2eur(Math.abs(r.rest_cent))}.` : "Vollständig bezahlt.");
    }
    case "bl-zahlung-storno": case "re-zahlung-storno": {
      const grund = prompt("Zahlung zurücknehmen — Grund (z. B. „falsches Datum“, „Rücklastschrift“):", ""); if (!grund) return;
      const pfad = act === "re-zahlung-storno" ? "rechnungen" : "belege";
      const r = await jpost(`/api/finanzen/${pfad}/${encodeURIComponent(id)}/zahlung-stornieren`, { index: Number(val), grund });
      if (AKTIV === "finanzen") renderFinanzen(); if (AKTIV === "belege") renderBelege(); if (AKTIV === "rechnungen") renderRechnungen();
      const ok = !!(r && r.ok), m = ok ? "Zahlung storniert — sie bleibt sichtbar, zählt aber nicht mehr." : ((r && r.hinweis) || "Fehler.");
      return act === "re-zahlung-storno" ? reDetail(id, m, !ok) : blDetail(id, m, !ok);
    }
    case "hb-filter": HB_FILTER = val || ""; return renderHandlung();
    case "vs-neu": return vsDialog(id || "", val === "nachfassen");
    case "nw-filter": NW_FILTER = val; return renderNetzwerk();
    case "radar-filter": RADAR_FILTER = val; return renderRadar();
    case "radar-lokaltest": { if (!confirm(`Probelauf mit ${id} starten?\n\nDer MACO470 lädt das Modell (einige GB) und vergleicht es nachts mit dem heutigen. Umgestellt wird nichts automatisch.`)) return;
      const r = await jpost("/api/modell-radar/lokal-test", { modell: id }); if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler."); return renderRadar(); }
    case "sk-radar-jetzt": { const b = el; b.disabled = true; b.textContent = "Prüfe …"; const r = await jpost("/api/skills/radar", {});
      if (!r || r.ok === false) { b.disabled = false; b.textContent = "Jetzt prüfen"; return alert((r && r.hinweis) || "Fehler."); }
      if (r.schluessel_ungueltig) alert("Hinweis: Der GitHub-Schlüssel (GITHUB_TOKEN) auf der NAS ist ungültig – geprüft wurde ohne Schlüssel. Bitte erneuern oder entfernen.");
      return renderSkills(); }
    case "sk-tab": SK.tab = val; return renderSkills();
    case "sk-ansehen": return skAnsehen(id);
    case "sk-neu": { const r = await jpost("/api/skills/werkstatt", { abteilung: $("#sk-ab").value, titel: $("#sk-titel").value.trim(), warum: $("#sk-warum").value.trim(), gleich_bauen: true });
      if (!r || r.ok === false) return kundenMsg("sk-msg", (r && r.hinweis) || "Fehler.", false); return renderSkills(); }
    case "sk-aktion": { if (val === "aktivieren" && !confirm("Skill aktivieren? Der Fachagent nutzt ihn ab sofort; die vorige Fassung bleibt als Rückweg.")) return;
      const r = await jpost(`/api/skills/werkstatt/${encodeURIComponent(id)}/${val}`, {}); if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler.");
      closeModal(); return renderSkills(); }
    case "sk-rm": { const text = val === "0" ? prompt("Was soll besser werden?", "") : ""; if (val === "0" && text === null) return;
      const r = await jpost("/api/skills/rueckmeldung", { skill: id, gut: val === "1", text: text || "" }); if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler.");
      return renderSkills(); }
    case "sk-zurueck": { if (!confirm("Vorige Fassung dieses Skills wiederherstellen?")) return; const r = await jpost("/api/skills/zurueck", { abteilung: id, ordner: val });
      if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler."); return renderSkills(); }
    case "nw-bekannt": { const r = await jpost(`/api/netzwerk/geraete/${encodeURIComponent(id)}`, { bekannt: val === "1" }); if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler."); return renderNetzwerk(); }
    case "nw-name": { const n = prompt("Name für dieses Gerät:", ""); if (!n || !n.trim()) return; const r = await jpost(`/api/netzwerk/geraete/${encodeURIComponent(id)}`, { name: n.trim(), bekannt: true }); if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler."); return renderNetzwerk(); }
    case "nw-loeschen": { if (!confirm("Gerät aus der Liste entfernen? Taucht es wieder auf, meldet LUNA es als neu.")) return; await jpost(`/api/netzwerk/geraete/${encodeURIComponent(id)}/loeschen`, {}); return renderNetzwerk(); }
    case "idee-form": return ideeForm(id || "");
    case "idee-speichern": return ideeSpeichern(id || "");
    case "idee-trotzdem": return ideeSpeichern("", true);
    case "idee-suchen": return ideeSuchen(id);
    case "idee-loeschen": { const x = (IDEEN.ideen || []).find(i => i.id === id); if (!confirm(`Idee „${x ? x.name : id}“ endgültig löschen?`)) return;
      const r = await jpost(`/api/crm/ideen/${encodeURIComponent(id)}/loeschen`, {}); if (!r || r.ok === false) return kundenMsg("idee-msg", (r && r.hinweis) || "Fehler.", false);
      closeModal(); return renderKunden(); }
    case "idee-anschreiben": { const x = (IDEEN.ideen || []).find(i => i.id === id); if (!x) return; return vsDialog("", false, x); }
    case "suche-oeffnen": return sucheOeffnen();
    case "suche-treffer": return sucheTreffer(val, id);
    case "impressum-suchen": return impressumSuchen(val, el);
    case "vs-senden": return vsSenden(el);
    case "km-neu": return kmDialog(id, val || "");
    case "ak-zeitraum": AK.zeitraum = val; return renderAppKennzahlen();
    case "ak-abrufen": return akAbrufen(el);
    case "ak-abgleich": return akAbgleich();
    case "ak-abgleich-los": return akAbgleichLos();
    case "ak-live-takt": return akLiveTakt(val);
    case "ak-live-start": return akLiveStart();
    case "ak-live-abgleich": return akLiveAbgleich();
    case "ak-live-abgleich-los": return akLiveAbgleichLos();
    case "ofc-spiel": return ofcSpiel(id);
    case "ofc-sp-filter": return ofcSpFilter(val);
    case "ofc-wallet-kopie": return ofcWalletKopie(id, el);
    case "ofc-zb-vs": return ofcZbVorschau(id, val);
    case "ofc-bez": return ofcBez(id);
    case "ofc-vz": return ofcVz();
    case "ofc-v-ansicht": OFC_V.ansicht = id; OFC_V.filter = ""; return renderOfcVz();
    case "ofc-v-filter": OFC_V.filter = id; return ofcVListe();
    case "ofc-v-person": return ofcVPerson(id);
    case "ofc-v-form": return ofcVForm(id);
    case "ofc-v-speichern": return ofcVSpeichern(el);
    case "ofc-v-kuendigen": return ofcVKuendigen(id);
    case "ofc-v-kuendigen-ok": return ofcVAktion(id, "kuendigen", { datum: $("#ofc-vk-datum").value, notiz: $("#ofc-vk-notiz").value });
    case "ofc-v-wieder": return ofcVAktion(id, "wieder", {}, "Aus dem Archiv wieder aufnehmen?");
    case "ofc-v-aufnehmen": return ofcVAufnehmen(id);
    case "ofc-v-aufnehmen-ok": return ofcVAufnehmenOk(el);
    case "ofc-v-ablehnen": return ofcVAblehnen(id);
    case "ofc-v-ablehnen-ok": return ofcVAblehnenOk(el);
    case "ofc-vz-ok": return ofcVzOk(el);
    case "ofc-tv-vs": return ofcTvVorschau(id, val);
    case "ofc-tv-senden": return ofcTvSenden(el, false);
    case "ofc-tv-test": return ofcTvSenden(el, true);
    case "ofc-bez-ok": return ofcBezSenden(id, true);
    case "ofc-bez-status": return ofcBezStatus(id);
    case "ofc-zh-neu": return ofcZhDialog(id, "");
    case "ofc-zh-edit": return ofcZhDialog(OFC_SP.spiel.id, id);
    case "ofc-zh-ok": return ofcZhOk(el);
    case "ofc-zh-erst": return ofcZhErst(id);
    case "ofc-zh-erst-ok": return ofcZhErstOk(el);
    case "ofc-bez-status-ok": { const z = (document.querySelector('input[name="ofc-bez-ziel"]:checked') || {}).value; return ofcBezSenden(id, z === "bezahlt", z === "nicht"); }
    case "ofc-begleit-vorschlag": return ofcBegleitVorschlag(id);
    case "ofc-inh-weg": { OFC_INH = ""; ofcWahlZeigen(); const b = $("#ofc-name-ok"); return b && ofcNameVorschau(b.dataset.id); }
    case "ofc-begleit-neu": return ofcBegleitNeu(id);
    case "ofc-begleit-ok": return ofcBegleitOk(el);
    case "ofc-wahl-weg": { const mg = OFC_WAHL && OFC_WAHL.typ === "mitglied"; OFC_WAHL = null; if (mg && $("#ofc-mail")) $("#ofc-mail").value = ""; ofcWahlZeigen(); const b = $("#ofc-name-ok"); return b && ofcNameVorschau(b.dataset.id); }
    case "ofc-zb-senden": return ofcZbSenden(el, false);
    case "ofc-zb-test": return ofcZbSenden(el, true);
    case "ofc-zb-alle": return ofcZbAlle(id);
    case "ofc-wallet-hand": return ofcWalletHand(id);
    case "ofc-wallet-holen": return ofcWalletHolen(el);
    case "ofc-spieltag": return ofcSpieltag(id, val);
    case "ofc-import": return ofcImport();
    case "ofc-post": return ofcPost();
    case "ofc-zahlungen": return renderOfcZahlungen();
    case "ofc-saison": return renderOfcSaison();
    case "ofc-beitraege": return renderOfcBeitraege();
    case "ofc-b-neu": return renderOfcBeitraege(true);
    case "ofc-b-jahr": OFC_B.jahr += Number(val); return renderOfcBeitraege();
    case "ofc-b-filter": OFC_B.filter = id; return renderOfcBeitraege();
    case "ofc-b-kopieren": return ofcBKopieren(val, el);
    case "ofc-kasse": return renderOfcKasse();
    case "ofc-k-jahr": OFC_K.jahr = Number(val) || 0; return renderOfcKasse();
    case "ofc-k-filter": OFC_K.kat = val; return renderOfcKasse();
    case "ofc-k-neu": return ofcKNeu();
    case "ofc-k-neu-ok": return ofcKNeuOk(el);
    case "ofc-k-start": return ofcKStart();
    case "ofc-k-start-ok": return ofcKStartOk();
    case "ofc-k-katwahl": return ofcKKatWahl(id);
    case "ofc-k-katset": return ofcKKatSet(id, val);
    case "ofc-k-storno": return ofcKStorno(id, val);
    case "ofc-ki-start": return ofcKIStart();
    case "ofc-kb": return ofcKB();
    case "ofc-kb-jahr": return ofcKB(Number(val));
    case "ofc-ki-vorschau": return ofcKIVorschau(el);
    case "ofc-ki-ok": return ofcKIOk(el);
    case "ofc-ki-storno": return ofcKIStorno(id);
    case "ofc-b-setzen": return ofcBSetzen(id, val);
    case "ofc-s-alle": OFC_S_ALLE = !OFC_S_ALLE; return renderOfcSaison();
    case "ofc-s-kopieren": return ofcSKopieren(val, el);
    case "ofc-abschluss": return ofcAbschluss(id, !!val);
    case "ofc-eingaenge": return renderOfcEingaenge();
    case "ofc-ein-holen": return ofcEinHolen();
    case "ofc-ein-holen-ok": return ofcEinHolenOk(el);
    case "ofc-ein-zu": return ofcEinZu(id, [], false);
    case "ofc-ein-ign": return ofcEinZu(id, [], true);
    case "ofc-ein-vs": { const e = OFC_E.eingaenge.find(x => x.id === id); return ofcEinZu(id, e.vorschlaege[Number(val)].tickets, false); }
    case "ofc-ein-waehlen": return ofcEinWaehlen(id);
    case "ofc-ein-artwahl": return ofcEinArtWahl(id);
    case "ofc-ein-artset": return ofcEinArt(id, val);
    case "ofc-ein-bvs": { const e = OFC_E.eingaenge.find(x => x.id === id); return ofcEinArt(id, "beitrag", e.beitrag_vorschlaege[Number(val)].beitrag.map(b => ({ nummer: b.nummer, jahr: b.jahr }))); }
    case "ofc-ein-bok": { const j = Number(($("#ofc-ein-bjahr") || {}).value || 0), nrs = [...document.querySelectorAll("#ofc-ein-bliste input:checked")].map(i => i.value);
      if (!nrs.length) return alert("Bitte mindestens ein Mitglied wählen."); return ofcEinArt(id, "beitrag", nrs.map(nummer => ({ nummer, jahr: j }))); }
    case "ofc-ein-ok": return ofcEinZu(id, [...document.querySelectorAll("#ofc-ein-liste input:checked")].map(i => i.value), false);
    case "ofc-zahl-holen": return ofcZahlHolen();
    case "ofc-zahl-holen-ok": return ofcZahlHolenOk(el);
    case "ofc-zahl-zu": return ofcZahlZu(el, false);
    case "ofc-zahl-ign": return ofcZahlZu(el, true);
    case "ofc-post-ok": return ofcPostOk(el);
    case "ofc-verwerfen": return ofcVerwerfen(id);
    case "ofc-mitglieder": return renderOfcMitglieder(false);
    case "ofc-mitglieder-neu": return renderOfcMitglieder(true);
    case "ofc-zurueck": return renderOfc();
    case "ofc-m-ansicht": OFC_M.ansicht = id; return renderOfcMitglieder(false);
    case "ofc-person": return ofcPerson(id);
    case "ofc-name": return ofcName(id);
    case "ofc-ue": return ofcUe(id, el.dataset.val === "zurueck");
    case "ofc-satzung": return renderOfcSatzung();
    case "ofc-bereich": return renderOfcBereich();
    case "ofc-hsv": return renderOfcHsv();
    case "ofc-hsv-pruefen": return ofcHsvPruefen(id, el);
    case "ofc-hsv-mails": return ofcHsvMails();
    case "ofc-hsv-hand": return ofcHsvHand(id);
    case "ofc-hsv-hand-ok": return ofcHsvHandOk(el);
    case "ofc-hsv-alle": OFC_HSV_ALLE = id === "1"; return renderOfcHsv();
    case "ofc-bew": return ofcBew(id);
    case "ofc-loe": return ofcLoe();
    case "ofc-loe-vor": return ofcLoeVor(id);
    case "ofc-loe-wunsch": return ofcLoeVor(id, true);
    case "ofc-v-zok": return jpost(`/api/ofc/verzeichnis/${encodeURIComponent(id)}/zustellung_ok`, { bestaetigt: true }).then(() => { closeModal(); renderOfcVz("Als wieder zustellbar markiert."); });
    case "ofc-zst": el.disabled = true; el.textContent = "⏳ prüft …"; return jpost("/api/ofc/zustellung/pruefen", { bestaetigt: true }).then(r => { OFC_V.filter = "unzustellbar"; renderOfcVz(r && r.ok ? `Postfach geprüft: ${r.neu} neue Zustellfehler.` : "Postfach nicht lesbar.", !(r && r.ok)); });
    case "ofc-loe-ok": return ofcLoeOk(el);
    case "ofc-e18": return ofcE18(el);
    case "ofc-bew-ok": return ofcBewOk(el);
    case "ofc-bew-spiel": return ofcBewSpiel(el);
    case "ofc-vb-loesen": return ofcVbLoesen(id);
    case "ofc-texte78": return ofcTexte78(el);
    case "ofc-wa-ok": return ofcWaOk(el);
    case "ofc-kue-vorschau": return ofcKueVorschau(id);
    case "ofc-kue-ok": return ofcKueOk(el);
    case "ofc-kue-ablehnen": return ofcKueAblehnen(id);
    case "ofc-kue-abl-ok": return ofcKueAblOk(el);
    case "ofc-mw-sperren": return ofcMwSperren(id);
    case "ofc-v-zurueck": return renderOfcVz();
    case "ofc-sz-sicht": OFC_SZ_SICHT = id; return renderOfcSatzung();
    case "ofc-sz-para": return ofcSzPara(id);
    case "ofc-sz-para-ok": return ofcSzParaOk(el);
    case "ofc-sz-frei": return ofcSzFrei(id);
    case "ofc-sz-frei-ok": return ofcSzFreiOk(el);
    case "ofc-sz-entwurf": return jpost("/api/ofc/satzung/entwurf", { bestaetigt: true }).then(r => { OFC_SZ_SICHT = ""; renderOfcSatzung(r && r.ok ? "Neuer Entwurf angelegt." : (r && r.hinweis) || "Fehler.", !(r && r.ok)); });
    case "ofc-ue-ok": return ofcUeOk(el);
    case "ofc-ue-weg": OFC_UE = null; return ofcUeVorschau(id);
    case "ofc-name-ok": return ofcNameOk(el, false);
    case "ofc-name-rueck": return ofcNameOk(el, true);
    case "ofc-import-ok": return ofcImportOk(el);
    case "km-entwurf": return kmEntwurf(el);
    case "km-senden": return kmSenden(el);
    case "km-verlauf": return kmVerlauf(id, val, el.dataset.name || "");
    case "km-datei": window.open(`/api/crm/akte/${encodeURIComponent(id)}/datei`, "_blank", "noopener"); return;
    case "kunde-detail-zurueck": return kundeDetail(id);
    case "vs-trotzdem": return vsSenden($("#vs-senden-knopf"), true);
    case "vs-dublette-nehmen": { const s = $("#vs-firma"); if (!s) return; if (![...s.options].some(o => o.value === id)) s.insertAdjacentHTML("beforeend", `<option value="${esc(id)}">${esc(id)}</option>`);
      s.value = id; s.dispatchEvent(new Event("change")); const m = $("#vs-msg"); if (m) { m.className = "v2-msg"; m.textContent = "Vorhandene Firma gewählt – bitte prüfen und senden."; } return; }
    case "vs-erledigt": { if (!confirm("Als „kein Interesse“ abschließen? LUNA erinnert dann nicht mehr ans Nachfassen.")) return;
      const r = await jpost(`/api/crm/vorstellungen/${encodeURIComponent(id)}/erledigt`, {}); if (!r || r.ok === false) return alert((r && r.hinweis) || "Fehler."); return renderKunden(); }
    case "todo-oeffnen": {
      if (val.startsWith("go:")) { const [, s, t] = val.split(":"); return go(s, t); }
      return handleAct(val, el);
    }
    case "todo-erledigen": {
      el.disabled = true; const r = await jpost(val, el.dataset.schluessel ? { schluessel: el.dataset.schluessel } : {});
      if (!r || r.ok === false) { el.disabled = false; return alert((r && r.hinweis) || "Fehler."); }
      glockeAktualisieren();
      return AKTIV === "handlung" ? renderHandlung() : renderDash();
    }
    case "sl-uebernehmen": { const v = ((SL && SL.belege) || []).filter(b => !b.saeule && b.vorschlag); if (!v.length) return;
      el.disabled = true; return slZuordnen(v.map(b => ({ bezug: b.bezug, saeule: b.vorschlag })), `${v.length} Vorschläge übernommen.`); }
    case "sl-stunden": case "sl-stunden-weg": {
      const [monat, person, saeule] = act === "sl-stunden" ? [$("#sl-monat").value, $("#sl-person").value, $("#sl-saeule").value] : val.split("|");
      if (act === "sl-stunden-weg" && !confirm("Diese Schätzung löschen?")) return;
      const r = await jpost("/api/finanzen/saeulen/stunden", { jahr: FIN_JAHR, monat, person, saeule, stunden: act === "sl-stunden" ? $("#sl-std").value : "0" });
      if (!r || !r.ok) { const m = $("#sl-std-msg"); if (m) m.innerHTML = `<div class="v2-msg err">${esc((r && r.hinweis) || "Keine Verbindung zum Server.")}</div>`; return; }
      return renderFinanzen(act === "sl-stunden" ? "Stunden gespeichert." : "Schätzung gelöscht."); }
    case "plan-bearbeiten": { if (!PL) PL = await jget("/api/finanzen/plan"); return plEditor(JSON.parse(JSON.stringify(PL.plan))); }
    case "plan-gate-neu": { const p = plSammeln(); p.gates.push({ code: "G" + p.gates.length, name: "", ziele: {}, regeln: [], kriterien: [] }); p._offen = p.gates.length - 1; return plEditor(p); }
    case "plan-gate-weg": { if (!confirm("Dieses Gate aus dem Formular entfernen? (Erst „Speichern“ übernimmt es.)")) return; const p = plSammeln(); p.gates.splice(Number(id), 1); return plEditor(p); }
    case "plan-regel-neu": { const p = plSammeln(); p.gates[Number(id)].regeln.push({ was: "gewinn", art: "in_folge", monate: 6, schwelle: "" }); p._offen = Number(id); return plEditor(p); }
    case "plan-regel-weg": { const p = plSammeln(); p.gates[Number(id)].regeln.splice(Number(val), 1); p._offen = Number(id); return plEditor(p); }
    case "plan-speichern": {
      el.disabled = true; const r = await jpost("/api/finanzen/plan", { plan: plSammeln(), notiz: ($("#pl-notiz") || {}).value || "" }); el.disabled = false;
      if (!r || !r.ok) { const m = $("#pl-msg"); if (m) m.innerHTML = `<div class="v2-msg err">${esc((r && r.hinweis) || "Keine Verbindung zum Server.")}</div>`; return; }
      closeModal(); return renderFinanzen(r.geaendert ? "Plan gespeichert." : "Keine Änderung."); }
    case "plan-krit": {
      const r = await jpost("/api/finanzen/plan/kriterium", { gate: id, index: Number(val), erledigt: el.checked });
      if (!r || !r.ok) { el.checked = !el.checked; return alert((r && r.hinweis) || "Fehler."); } return renderFinanzen("Kriterium gespeichert."); }
    case "re-folge": { el.disabled = true; const r = await jpost(`/api/finanzen/rechnungen/${encodeURIComponent(id)}/folgerechnung`, {}); el.disabled = false;
      if (!r || !r.ok) return alert((r && r.hinweis) || "Keine Verbindung zum Server.");
      return reDetail(r.entwurf_id, r.vorhanden ? "Es gab schon einen Entwurf der Folgerechnung." : "Entwurf der Folgerechnung angelegt — Zahlen eintragen, dann senden."); }
    case "rw-tab": RW_PL = id; return renderReichweite();
    case "rw-soll": RW_SOLL = id; return renderReichweite();
    case "rw-soll-speichern": { const [plattform, format] = id.split(":");
      const r = await jpost("/api/reichweite/soll", { plattform, format, min: $("#rw-soll-min").value, max: $("#rw-soll-max").value });
      if (!r || !r.ok) return kundenMsg("rw-soll-msg", (r && r.hinweis) || "Keine Verbindung zum Server.", false);
      RW_SOLL = ""; return renderReichweite("Soll gespeichert (gilt ab dieser Woche)."); }
    case "rw-csv-pruefen": return rwCsvSenden(false);
    case "rw-csv-speichern": el.disabled = true; return rwCsvSenden(true);
    case "rw-weg": { if (!confirm(`Werte der Woche ab ${datumDe(val)} entfernen?`)) return; const r = await jpost("/api/reichweite/entfernen", { plattform: id, woche: val }); return renderReichweite(r && r.ok ? "Woche entfernt." : (r && r.hinweis) || "Fehler.", !(r && r.ok)); }
    case "mz-beitrag": return mzBeitragDetail(el.dataset.pl, el.dataset.id);
    case "rw-fb": { el.disabled = true; el.textContent = "Lade …"; const r = await jpost("/api/reichweite/facebook", {}); RW_PL = "facebook"; return renderReichweite(r && r.ok ? `Facebook: ${r.tage_neu} Tag(e), ${r.beitraege_neu || 0} Beitrag/Beiträge und ${r.wochen.length} Woche(n) aktualisiert${r.letzter_tag ? ` (Stand ${r.letzter_tag})` : ""}${Object.keys(r.fehler || {}).length ? ` – nicht abrufbar: ${Object.keys(r.fehler).join(", ")}` : ""}.` : (r && r.hinweis) || "Fehler.", !(r && r.ok)); }
    case "rw-ig": { el.disabled = true; el.textContent = "Lade …"; const r = await jpost("/api/reichweite/instagram", {}); RW_PL = "instagram"; return renderReichweite(r && r.ok ? `Instagram: ${rwZahl(r.eintrag.werte.follower)} Follower gespeichert${r.beitraege_wochen == null ? ", Beiträge nicht abrufbar" : `, Beiträge gezählt${r.beitraege_wochen.length ? ` (${r.beitraege_wochen.length} Woche(n) aktualisiert)` : ""}`}${r.voll ? `; gesichert: ${r.voll.tage_neu} Tag(e), ${r.voll.neu.beitrag} Beitrag/Beiträge, ${r.voll.wochen.length} Woche(n)${Object.keys(r.voll.fehler || {}).length ? ` – nicht abrufbar: ${Object.keys(r.voll.fehler).length}` : ""}` : ""}.` : (r && r.hinweis) || "Fehler.", !(r && r.ok)); }
    case "rw-speichern": {
      const werte = {}; document.querySelectorAll(".rw-wert").forEach(i => { if (i.value.trim() !== "") werte[i.dataset.k] = i.value.trim(); });
      const r = await jpost("/api/reichweite", { plattform: $("#rw-pl").value, woche: $("#rw-woche").value, werte });
      if (!r || !r.ok) return kundenMsg("rw-msg", (r && r.hinweis) || "Keine Verbindung zum Server.", false);
      RW_PL = $("#rw-pl").value; return renderReichweite("Gespeichert."); }
    case "fin-drill": return finDrill(val);
    case "fin-vv": {
      const betrag = prompt(`Verbleibender Verlust aus ${val} in € (z. B. 2.622,59):`, ""); if (betrag === null) return;
      const r = await jpost("/api/finanzen/verlustvortrag", { jahr: Number(val), betrag, notiz: "per LUNA-OS" });
      if (!r || !r.ok) return alert((r && r.hinweis) || "Fehler.");
      return renderFinanzen(`Verlustvortrag ${val}: ${cent2eur(r.betrag_cent)} gespeichert.`);
    }
    case "eb-neu": return ebNeu(val);
    case "tb-link": { const t = $("#tb-signatur"); if (!t) return;                 // klickbares Wort in die Signatur einfuegen
      const wort = (prompt("Welches Wort soll klickbar sein? (z. B. Instagram)", t.value.slice(t.selectionStart, t.selectionEnd)) || "").trim(); if (!wort) return;
      let url = (prompt(`Link für „${wort}“ (z. B. https://instagram.com/hanserautisch)`, "https://") || "").trim(); if (!url || url === "https://") return;
      if (!/^https?:\/\//i.test(url)) url = "https://" + url;
      const a = t.selectionStart, e = t.selectionEnd; t.setRangeText(`[${wort}](${url})`, a, e, "end");
      t.dispatchEvent(new Event("input", { bubbles: true })); t.focus(); return; }
    case "eb-aus-mail": { const v = await jget(`/api/finanzen/bestellung/${encodeURIComponent(id)}/vorschlag`);
      if (!v) return alert("Die Bestellbestätigung konnte nicht gelesen werden."); return ebNeu("ausgabe", v); }
    case "eb-speichern": return ebSpeichern(val);
    case "eb-detail": return ebDetail(id);
    case "eb-storno": {
      const grund = prompt("Eigenbeleg stornieren — Grund:", ""); if (!grund) return;
      const r = await jpost(`/api/finanzen/eigenbelege/${encodeURIComponent(id)}/stornieren`, { grund });
      if (AKTIV === "finanzen") renderFinanzen();
      return ebDetail(id, r && r.ok ? "Storniert — bleibt im Journal sichtbar, zählt aber nicht." : ((r && r.hinweis) || "Fehler."), !(r && r.ok));
    }
    case "bl-nachweis": { const zu = (prompt("Zu welchem Beleg gehört diese Quittung? (z. B. ER-2026-0033)", "") || "").trim(); if (!zu) return; const r = await jpost(`/api/finanzen/belege/${encodeURIComponent(id)}/als-nachweis`, { zu }); if (AKTIV === "belege") renderBelege(); return blDetail(r && r.ok ? zu.toUpperCase() : id, r && r.ok ? `Als Zahlungsnachweis an ${zu.toUpperCase()} gehängt; ${id} ist verworfen (Datei bleibt archiviert).` : ((r && r.hinweis) || "Fehler."), !(r && r.ok)); }
    case "bl-reaktivieren": { const grund = (prompt("Warum wird der Beleg doch gebraucht? (steht im Verlauf)", "") || "").trim(); if (!grund) return; const r = await jpost(`/api/finanzen/belege/${encodeURIComponent(id)}/reaktivieren`, { grund }); if (AKTIV === "belege") renderBelege(); return blDetail(id, r && r.ok ? "Wieder zu prüfen – jetzt buchen." : ((r && r.hinweis) || "Fehler."), !(r && r.ok)); }
    case "bl-verwerfen": { const grund = prompt("Warum ist das kein Beleg? (z. B. versehentlich hochgeladen)", ""); if (!grund) return; const r = await jpost(`/api/finanzen/belege/${encodeURIComponent(id)}/verwerfen`, { grund }); if (AKTIV === "belege") renderBelege(); return blDetail(id, r && r.ok ? "Verworfen — die Datei bleibt archiviert." : ((r && r.hinweis) || "Fehler."), !(r && r.ok)); }
    case "re-neu": return reEditor("");
    case "re-alt-form": return reAltForm();
    case "fin-kalk": { try { localStorage.setItem("luna-fin-kalk", el.checked ? "an" : "aus"); } catch (e) {} return renderFinanzen(); }
    case "fin-kalk-export": { const box = el.closest(".v2-card-actions"); (box ? box.querySelectorAll("a[data-kalk-link]") : []).forEach(a => {
      const u2 = new URL(a.getAttribute("href"), location.origin); if (el.checked) u2.searchParams.set("kalkulatorisch", "1"); else u2.searchParams.delete("kalkulatorisch");
      a.setAttribute("href", u2.pathname + u2.search); }); return; }
    case "zeit-start": case "zeit-stopp": case "zeit-storno": case "zeit-km": case "zeit-eintragen": case "zeit-satz": { const r = await zeitAktion(act, id, val); zeitLaden(); return r; }
    case "zt-fenster": ladeZu(); ZEIT.ergebnis = null; return zeitFenster();
    case "zt-korr-form": return ztKorrForm(id, val);
    case "zt-korr-speichern": { const r = await jpost(`/api/finanzen/zeit/${encodeURIComponent(id)}/korrigieren`, { datum: $("#zk-datum").value, von: $("#zk-von").value, bis: $("#zk-bis").value, pause_min: $("#zk-pause").value, ...ztGrund("zk"), grund: $("#zk-grund").value.trim() });
      if (!r || r.ok === false) return kundenMsg("zk-msg", (r && r.hinweis) || "Fehler.", false); return abDetail(val, "Zeit korrigiert."); }
    case "zt-start": return zeitStart();
    case "zt-stopp": return zeitStopp();
    case "zt-neu": ZEIT.ergebnis = null; closeModal(); return AKTIV === "dash" ? renderDash() : undefined;
    case "zt-nachtragen-form": { const b = $("#zt-box"); if (b) b.innerHTML = ztNachtragenForm() + `<div id="zt-msg-n" class="v2-msg"></div>`; return; }
    case "zt-nachtragen": return ztNachtragen();
    case "zt-km": { const km = (($("#zt-km") || {}).value || "").trim(), g = ztGrund("zt-e"), pause = (($("#zt-e-pause") || {}).value || "").trim();
      if (!km && !g.arbeit && !pause) return zeitNeuZeichnen("Bitte Grund, Pause oder km eintragen – oder „Fertig“.", true);
      const teile = [];
      if (g.arbeit || pause) { const r = await jpost(`/api/finanzen/zeit/${encodeURIComponent(id)}/details`, { ...(g.arbeit ? g : {}), ...(pause ? { pause_min: pause } : {}) });
        if (!r || r.ok === false) { ZEIT.ergebnis = ZEIT.ergebnis || { id }; return kundenMsg("zt-msg-e", (r && r.hinweis) || "Fehler.", false); }
        teile.push(g.arbeit ? `„${ZT_ARBEITEN[g.arbeit].replace(/^\S+ /, "")}“` : "", pause ? `${pause} min Pause` : ""); }
      if (km) { const r = await jpost(`/api/finanzen/zeit/${encodeURIComponent(id)}/fahrt`, { km }); if (!r || r.ok === false) return zeitNeuZeichnen((r && r.hinweis) || "Fehler.", true); teile.push(`${km} km`); }
      ZEIT.ergebnis = null; return zeitNeuZeichnen(`Gespeichert: ${teile.filter(Boolean).join(", ")}.`); }
    case "akte-hochladen": return akteHochladen(id);
    case "fk-reiter": return fkReiter(val);       // FIRMENSEITE F2
    case "fk-springe": {                           // Kopf-Knopf: passenden Reiter oeffnen und zum Bereich springen
      fkReiter({ "gl-box": "projekte", "akte-box": "dokumente", "ko-box": "dokumente" }[val] || "uebersicht");
      if (val === "akte-box") { const h = $("#ak-hoch"); if (h) { h.open = true; h.scrollIntoView({ behavior: "smooth", block: "center" }); } return; }
      const ziel = $("#" + val); if (ziel) (ziel.previousElementSibling || ziel).scrollIntoView({ behavior: "smooth", block: "start" });
      return;
    }
    case "fk-bearbeiten": {                        // FIRMENSEITE F4: Stammdaten-Formular erst auf Knopfdruck
      if (val === "zu") { FORM_GEAENDERT = false; return kundeDetail(FK.nr, null, "kontakt"); }
      const fo = $("#fk-stamm-form"), le = $("#fk-stamm-lesen"); if (!fo) return;
      fo.hidden = false; fo.classList.remove("gesperrt"); if (le) le.hidden = true; FORM_GEAENDERT = false;
      const erst = fo.querySelector("input, select, textarea"); if (erst) erst.focus();
      return;
    }
    case "zl-filter": return zlLaden(FK.nr, val || "");
    case "zl-mehr": return zlLaden(FK.nr, undefined, true);
    case "kunde-unterlagen": return kundeDetail(id, null, "dokumente");   // Suchtreffer „Unterlagen“ (U5) -> Reiter Dokumente
    case "ul-korr": {                              // UNTERLAGEN U3: Art/Richtung korrigieren, ausblenden
      const box = $(`#ulk-${CSS.escape(id)}-${val}`); if (!box) return;
      if (box.innerHTML) { box.innerHTML = ""; return; }
      const d = UL.daten || {}, x = [...(d.erhalten || []), ...(d.gesendet || [])].find(y => y.id === id && String(y.i) === String(val)) || {};
      box.innerHTML = `<div class="v2-form"><div class="v2-an-zeile"><label class="v2-feld"><small>Art</small><select id="ulk-art">${Object.entries(d.arten || {}).filter(([k]) => k !== "offen").map(([k, l]) => `<option value="${esc(k)}" ${x.art === k ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></label>
        <label class="v2-feld"><small>Richtung</small><select id="ulk-ri"><option value="erhalten" ${x.richtung !== "gesendet" ? "selected" : ""}>📥 von der Firma erhalten</option><option value="gesendet" ${x.richtung === "gesendet" ? "selected" : ""}>📤 an die Firma gesendet</option></select></label></div>
        <label class="v2-modlbl"><input type="checkbox" id="ulk-aus"> Ausblenden (z. B. Logo, Signatur, Doppel)</label>
        <div class="v2-card-actions"><button class="v2-btn pri sm" data-act="ul-korr-speichern" data-id="${esc(id)}" data-val="${esc(val)}">Speichern</button><button class="v2-btn sm" data-act="ul-korr" data-id="${esc(id)}" data-val="${esc(val)}">Abbrechen</button></div><div id="ulk-msg" class="v2-msg"></div></div>`;
      return;
    }
    case "ul-korr-speichern": case "ul-einblenden": {
      const body = act === "ul-einblenden" ? { i: Number(val), ausgeblendet: false }
        : { i: Number(val), art: $("#ulk-art").value, richtung: $("#ulk-ri").value, ausgeblendet: $("#ulk-aus").checked };
      const r = await jpost(`/api/crm/akte/${encodeURIComponent(id)}/unterlage`, body);
      if (!r || !r.ok) { const m = $("#ulk-msg"); if (m) { m.textContent = (r && r.hinweis) || "Keine Verbindung."; m.className = "v2-msg err"; } return; }
      FK.zl = null; return ulLaden(UL.nr);
    }
    case "ul-reiter": UL.reiter = val === "gesendet" ? "gesendet" : "erhalten"; return ulZeigen();
    case "gl-neu": {
      const r = await jpost(`/api/crm/kunden/${encodeURIComponent(id)}/leitfaeden`, { titel: (($("#gl-titel") || {}).value || "").trim() });
      if (!r || !r.ok) return kundenMsg("gl-msg", (r && r.hinweis) || "Fehler.", false);
      return glOeffnen(r.id);
    }
    case "gl-oeffnen": return glOeffnen(id);
    case "gl-abschliessen": {
      await glAlleSpeichern();
      const r = await jpost(`/api/crm/leitfaden/${encodeURIComponent(id)}/abschliessen`, {});
      if (!r || !r.ok) return kundenMsg("gla-msg", (r && r.hinweis) || "Fehler.", false);
      return glOeffnen(id, `Fassung ${r.fassung} als PDF in der Akte abgelegt.${r.offen_pflicht.length ? " Noch offen: " + r.offen_pflicht.join(", ") + "." : ""}`);
    }
    case "gl-vorschau": return glVorschau(id);
    case "gl-uebernehmen": {
      const felder = [...document.querySelectorAll("[data-gl-ueb]")].filter(x => x.checked).map(x => x.dataset.glUeb);
      if (!felder.length) return kundenMsg("glu-msg", "Kein Feld ausgewählt.", false);
      const r = await jpost(`/api/crm/leitfaden/${encodeURIComponent(id)}/uebernahme`, { vorgang: val, felder, bestaetigt: true });
      if (!r || !r.ok) return kundenMsg("glu-msg", (r && r.hinweis) || "Fehler.", false);
      $("#glu-box").innerHTML = `<div class="v2-msg ok">Ins Briefing von ${esc(r.vorgang)} übernommen.</div><div class="v2-card-actions"><button class="v2-btn" data-act="konzept" data-id="${esc(r.vorgang)}">🎬 Konzept-Mappe öffnen</button></div>`;
      return;
    }
    case "ko-anlegen": return koAnlegen(id);
    case "ko-hochladen": return koHochladen(id, val, el);
    case "ko-datei-weg": { if (!confirm("Datei endgültig aus dem Kundenordner löschen?")) return;
      const r = await jpost(`/api/crm/kundenordner/${encodeURIComponent(id)}/datei/${val}/entfernen`, {});
      if (KO_NR) await koLaden(KO_NR, id); return kundenMsg("ko-msg", r && r.ok ? `${r.entfernt} gelöscht.` : (r && r.hinweis) || "Fehler.", !!(r && r.ok)); }
    case "lf-ordner": return koLieferungForm(id, val);
    case "ko-fg-anlegen": return koFreigabeAnlegen(id);
    case "ko-fg-senden": return koLinkDialog(id);
    case "kfs-senden": return koLinkSenden(el);
    case "ko-fg-widerrufen": { if (!confirm("Link zurückziehen? Der Kunde kann den Ordner danach nicht mehr öffnen.")) return;
      const r = await jpost(`/api/crm/freigaben/${encodeURIComponent(id)}/widerrufen`, {}); await koLaden(KO_NR, val);
      return kundenMsg("ko-msg", r && r.ok ? "Link zurückgezogen." : (r && r.hinweis) || "Fehler.", !!(r && r.ok)); }
    case "ko-link-kopieren": { try { await navigator.clipboard.writeText(val); kundenMsg("ko-msg", "Link kopiert.", true); } catch (e) { kundenMsg("ko-msg", val, true); } return; }
    case "ko-lief-ok": return koLieferungOk(id, val);
    case "akte-zuordnen": return akteZuordnenForm(id);
    case "akte-zuordnen-ok": case "akte-zuordnen-keine": { const r = await jpost(`/api/crm/akte/${encodeURIComponent(id)}/zuordnen`, { firma: act === "akte-zuordnen-ok" ? $("#az-firma").value : "" });
      if (!r || !r.ok) return alert((r && r.hinweis) || "Fehler."); closeModal(); return renderDash(); }
    case "kunde-recherche": { el.disabled = true; el.textContent = "⏳ suche …"; const r = await jpost(`/api/crm/kunden/${encodeURIComponent(id)}/recherche`, {});
      return kundeDetail(id, !r || !r.ok ? ((r && r.hinweis) || "Suche fehlgeschlagen.") : Object.keys(r.vorschlaege || {}).length ? `${Object.keys(r.vorschlaege).length} Vorschlag/Vorschläge gefunden – bitte prüfen.` : "Nichts Passendes gefunden."); }
    case "kunde-vorschlag": { const r = await jpost(`/api/crm/kunden/${encodeURIComponent(id)}/vorschlaege`, val ? { felder: [val] } : {});
      return kundeDetail(id, r && r.ok ? `Übernommen: ${Object.keys(r.uebernommen || {}).join(", ") || "–"}.` : (r && r.hinweis) || "Fehler."); }
    case "kunde-vorschlag-weg": { const r = await jpost(`/api/crm/kunden/${encodeURIComponent(id)}/vorschlaege`, { verwerfen: true });
      return kundeDetail(id, r && r.ok ? "Vorschläge verworfen." : (r && r.hinweis) || "Fehler."); }
    case "lg-buchen": return lagerBuchen();
    case "re-alt-speichern": return reAltSpeichern();
    case "re-altmahn-form": return reAltMahnForm(id);
    case "re-mv-form": return reMvForm(id);
    case "re-mv-speichern": return reMvSpeichern(id);
    case "re-altmahn-speichern": return reAltMahnSpeichern(id);
    case "re-detail": return reDetail(id);
    case "re-bearbeiten": return reDetail(id);
    case "re-speichern": return reSpeichern(id);
    case "re-verwerfen": { if (!confirm("Entwurf verwerfen? (Er hatte noch keine Nummer.)")) return; const r = await jpost(`/api/finanzen/rechnungen/${encodeURIComponent(id)}/verwerfen`, {}); closeModal(); return AKTIV === "rechnungen" ? renderRechnungen() : null; }
    case "re-fest-senden": {                                     // BELEG_BEARBEITBAR B3: Festschreiben erst beim Versand
      if (!confirm("Rechnung jetzt senden?\n\nSie bekommt dabei ihre Rechnungsnummer und wird festgeschrieben. Danach öffnet sich der Versand (über LUNA oder dein Mail-Programm).\nÄndern geht danach nur noch über „✎ Bearbeiten …“ (Storno + Korrektur).")) return;
      flash("⏳ …"); const r = await jpost(`/api/finanzen/rechnungen/${encodeURIComponent(id)}/festschreiben`, { bestaetigt: true });
      if (AKTIV === "rechnungen") renderRechnungen();
      if (!r || !r.ok) return reDetail(id, (r && r.hinweis) || "Fehler.", true);
      await reDetail(r.nummer, [`${r.nummer} vergeben — fällig am ${datumDe(r.faellig_am)}. Jetzt senden:`, ...(r.hinweise || [])].join("\n"));
      return reSendenVorschau(r.nummer);
    }
    case "re-bearbeiten": {
      const grund = (prompt("Rechnung ändern – Grund (erscheint auf der Stornorechnung):\n\nLUNA storniert die Rechnung und legt einen Korrektur-Entwurf mit allen Daten an. Den änderst du und sendest ihn neu.", "") || "").trim();
      if (!grund) return;
      const r = await jpost(`/api/finanzen/rechnungen/${encodeURIComponent(id)}/stornieren`, { grund, korrektur: true });
      if (AKTIV === "rechnungen") renderRechnungen();
      if (!r || !r.ok) return reDetail(id, (r && r.hinweis) || "Fehler.", true);
      return reDetail(r.korrektur_entwurf || r.storno, `Stornorechnung ${r.storno} erstellt – der Korrektur-Entwurf ist offen: ändern, speichern und senden.${r.korrektur_entwurf ? "" : " (Kein Korrektur-Entwurf angelegt.)"}`);
    }
    case "re-festschreiben": {
      if (!confirm("Rechnung ohne Mail festschreiben (z. B. ausgedruckt übergeben)?\n\nSie bekommt jetzt ihre Rechnungsnummer. Ändern geht danach nur noch über „✎ Bearbeiten …“ (Storno + Korrektur).")) return;
      flash("⏳ …"); const r = await jpost(`/api/finanzen/rechnungen/${encodeURIComponent(id)}/festschreiben`, { bestaetigt: true });
      if (AKTIV === "rechnungen") renderRechnungen();
      if (!r || !r.ok) return reDetail(id, (r && r.hinweis) || "Fehler.", true);
      return reDetail(r.nummer, [`${r.nummer} festgeschrieben — fällig am ${datumDe(r.faellig_am)}.`, ...(r.hinweise || [])].join("\n"));
    }
    case "re-senden": return reSendenVorschau(id);
    case "re-senden-jetzt": {
      const an = $("#res-an").value.trim(); if (!an.includes("@")) return kundenMsg("res-msg", "Bitte eine gültige Empfänger-Adresse eintragen.", false);
      if (!confirm(`${id} jetzt an ${an} senden?`)) return;
      const r = await jpost(`/api/finanzen/rechnungen/${encodeURIComponent(id)}/senden`, { an, betreff: $("#res-betreff").value.trim(), text: $("#res-text").value.trim(), bestaetigt: true });
      if (!r || !r.ok) return kundenMsg("res-msg", (r && r.hinweis) || "Senden fehlgeschlagen.", false);
      if (AKTIV === "rechnungen") renderRechnungen(); return reDetail(id, `An ${r.an} gesendet.`);
    }
    case "re-bezahlt-form": return reBezahltForm(id);
    case "re-ware-form": return reWareForm(id);
    case "re-ware-speichern": {
      const dateien = await Promise.all([...(($("#rw-dateien") || {}).files || [])].slice(0, 5).map(blLesen));
      const r = await jpost(`/api/finanzen/rechnungen/${encodeURIComponent(id)}/ware-erhalten`, { datum: $("#rw-datum").value, text: $("#rw-text").value.trim(),
        wert_marke: $("#rw-marke").value.trim(), wert_nachweis: $("#rw-nachweis").value.trim(), verwendung: $("#rw-verw").value,
        kategorie: $("#rw-verw").value === "content" ? $("#rw-kat").value : "", nutzungsdauer_jahre: $("#rw-nd").value, nachweise: dateien });
      if (!r || !r.ok) return kundenMsg("rw-msg", (r && r.hinweis) || "Fehler.", false);
      if (AKTIV === "rechnungen") renderRechnungen(); if (AKTIV === "finanzen") renderFinanzen();
      const text = r.verwendung === "leihgabe" ? "Leihgabe dokumentiert – keine Einnahme, nichts gebucht."
        : `Ware-Eingang gebucht: ${cent2eur(r.wert_cent)} Einnahme` + (r.verwendung === "content" ? ` + gleiche Anschaffung (${BL_KAT[r.kategorie] || r.kategorie})` : " (privat behalten)") + ".";
      return reDetail(id, text);
    }
    case "re-ware-storno": {
      const grund = prompt("Ware-Eingang stornieren — Grund:", ""); if (!grund) return;
      const r = await jpost(`/api/finanzen/rechnungen/${encodeURIComponent(id)}/ware-stornieren`, { grund });
      return reDetail(id, r && r.ok ? "Ware-Eingang storniert — bleibt sichtbar, zählt nicht mehr." : ((r && r.hinweis) || "Fehler."), !(r && r.ok));
    }
    case "an-ware-alles": {
      const t = [...document.querySelectorAll("#an-summe-box .v2-kv b")]; const g = t.length ? t[[...document.querySelectorAll("#an-summe-box .v2-kv span")].findIndex(s => s.textContent.includes("Gesamtbetrag"))] : null;
      if (g) { $("#an-ware-wert").value = g.textContent.replace(/[^\d,.-]/g, ""); anSumme(); } return;
    }
    case "ma-form": return maForm(id, 7, val === "erinnerung");
    case "ma-erstellen": {
      const frist = Number(($("#ma-frist") || {}).value) || 7;
      const r = await jpost(`/api/finanzen/rechnungen/${encodeURIComponent(id)}/mahnung`, { frist_tage: frist, bestaetigt: true, erinnerung: val === "erinnerung" });
      if (!r || !r.ok) return kundenMsg("ma-msg", (r && r.hinweis) || "Fehler.", false);
      if (AKTIV === "rechnungen") renderRechnungen();
      await reDetail(id, `${r.nummer} festgeschrieben — jetzt prüfen und senden.`); return maSendenVorschau(r.nummer);
    }
    case "ma-senden": return maSendenVorschau(id, val === "erneut");
    case "ma-senden-jetzt": {
      const r = await jpost(`/api/finanzen/mahnungen/${encodeURIComponent(id)}/senden`, { an: $("#mas-an").value.trim(), betreff: $("#mas-betreff").value.trim(), text: $("#mas-text").value, bestaetigt: true, erneut: val === "erneut" });
      if (!r || !r.ok) return kundenMsg("mas-msg", (r && r.hinweis) || "Fehler.", false);
      const was = id.startsWith("ZE-") ? "Zahlungserinnerung" : "Mahnung";
      if (AKTIV !== "rechnungen" && !RE_DETAIL) return maDetail(id, `${was} ${id} an ${r.an} ${val === "erneut" ? "erneut " : ""}gesendet.`);
      return reDetail(RE_DETAIL && RE_DETAIL.rechnung ? RE_DETAIL.rechnung.nummer : id, `${was} ${id} an ${r.an} ${val === "erneut" ? "erneut " : ""}gesendet.`);
    }
    case "re-bezahlt": {
      const r = await jpost(`/api/finanzen/rechnungen/${encodeURIComponent(id)}/bezahlt`, { datum: $("#rez-datum").value, betrag: $("#rez-betrag").value.trim() || null, notiz: $("#rez-notiz").value.trim(), zuordnung_jahr: zehnTageWert("rez-zuord"), nebenforderung: ($("#rez-neben") || {}).value || null });
      if (!r || !r.ok) return kundenMsg("rez-msg", (r && r.hinweis) || "Fehler.", false);
      if (AKTIV === "rechnungen") renderRechnungen(); return reDetail(id, [r.rest_cent > 0 ? `Zahlung ${cent2eur(r.betrag_cent)} gebucht — offen: ${cent2eur(r.rest_cent)}.` : "Vollständig bezahlt.", ...(r.hinweise || [])].join("\n"));
    }
    case "re-storno": {
      const grund = prompt("Stornieren — Grund (erscheint auf der Stornorechnung):", ""); if (!grund) return;
      const korrektur = confirm("Direkt einen Korrektur-Entwurf mit denselben Positionen anlegen?");
      const r = await jpost(`/api/finanzen/rechnungen/${encodeURIComponent(id)}/stornieren`, { grund, korrektur });
      if (AKTIV === "rechnungen") renderRechnungen();
      if (!r || !r.ok) return reDetail(id, (r && r.hinweis) || "Fehler.", true);
      return r.korrektur_entwurf ? reDetail(r.korrektur_entwurf, `Stornorechnung ${r.storno} erstellt – der Korrektur-Entwurf ist offen und kann bearbeitet werden.`) : reDetail(r.storno, [`Stornorechnung ${r.storno} erstellt.`, ...(r.hinweise || [])].join("\n"));
    }
    case "re-box-zu": { const bx = $("#re-aktion-box"); if (bx) bx.innerHTML = ""; return; }
    case "bl-posten": { const r = await jpost(`/api/finanzen/belege/${encodeURIComponent(id)}/posten`, { zeilen: ($("#bl-posten") || {}).value || "", zahlungs_id: ($("#bl-posten-id") || {}).value || "", waehrung: ($("#bl-posten-wg") || {}).value || "USD" }); return blDetail(id, r && r.ok ? "Zeiträume gespeichert." : (r && r.hinweis) || "Fehler.", !(r && r.ok)); }
    case "bl-zweck": { const r = await jpost(`/api/finanzen/belege/${encodeURIComponent(id)}/zweck`, { zweck: ($("#bl-zweck") || {}).value || "" }); return blDetail(id, r && r.ok ? "Zweck gespeichert." : (r && r.hinweis) || "Fehler.", !(r && r.ok)); }
    case "ab-vorkasse": { const r = await jpost(`/api/finanzen/rechnungen/aus-auftrag/${encodeURIComponent(id)}`, { vorkasse: true }); if (!r || !r.ok) return abDetail(id, (r && r.hinweis) || "Fehler.", true); return reDetail(r.entwurf_id, r.vorhanden ? "Es gab schon einen Vorkasse-Entwurf — hier ist er." : "Vorkasse-Rechnung als Entwurf angelegt. Prüfen und senden — dann legt LUNA den Payment-Check in den Kalender."); }
    case "ab-rechnung": { const r = await jpost(`/api/finanzen/rechnungen/aus-auftrag/${encodeURIComponent(id)}`, {}); if (!r || !r.ok) return abDetail(id, (r && r.hinweis) || "Fehler.", true); return reEditor(r.entwurf_id); }
    case "ab-neu": return abNeu(id, val === "annehmen");
    case "ab-anlegen": return abAnlegen(id, val === "annehmen");
    case "ab-detail": return abDetail(id);
    case "ab-senden": return abSendenVorschau(id);
    case "ab-senden-jetzt": return abSendenJetzt(id);
    case "ab-senden-abbruch": { const bx = $("#ab-senden-box"); if (bx) bx.innerHTML = ""; return; }
    case "ab-speichern": { const r = await jpost(`/api/crm/auftraege/${encodeURIComponent(id)}`, { auftrag: { leistung_von: $("#abe-von").value, leistung_bis: $("#abe-bis").value, notiz: $("#abe-notiz").value.trim() } }); if (!r || !r.ok) return kundenMsg("abe-msg", (r && r.hinweis) || "Fehler.", false); return abDetail(id, r.geaendert && r.geaendert.length ? "Gespeichert." : "Keine Änderung."); }
    case "ab-geliefert-form": { const box = $("#ab-senden-box"); if (box) { box.innerHTML = `<h3>Als geliefert markieren</h3>${lfFormular(id, true)}`; box.scrollIntoView({ block: "nearest" }); } return; }
    case "ab-geliefert": { el.disabled = true; try { await lfSpeichern(id, false);
        const r = await jpost(`/api/crm/auftraege/${encodeURIComponent(id)}/status`, { status: "erledigt", datum: ($("#lf-datum-st") || {}).value || "" });
        if (!r || r.ok === false) throw new Error((r && r.hinweis) || "Status nicht gesetzt.");
        if ((AKTIV === "angebote" || AKTIV === "auftraege")) renderAngebote(); glockeAktualisieren();
        return abDetail(id, "Als geliefert markiert — bereit für die Rechnung. Zeit ist für diesen Auftrag jetzt gesperrt."); }
      catch (e) { el.disabled = false; return kundenMsg("lf-msg", e.message, false); } }
    case "ber-vorschlag": { const d = await jget(`/api/crm/auftraege/${encodeURIComponent(id)}/bericht`); if (d && $("#ber-fazit")) $("#ber-fazit").value = d.fazit_vorschlag; return; }
    case "ber-vorschau": { const w = window.open("about:blank", "_blank"); if (await berSpeichern(id)) { if (w) w.location = `/api/crm/auftraege/${encodeURIComponent(id)}/bericht/pdf`; kundenMsg("ber-msg", "Gespeichert.", true); } else if (w) w.close(); return; }
    case "ber-senden-form": return berSendenForm(id);
    case "ber-senden": return berSenden(id);
    case "ber-entfaellt": { const g = prompt("Warum ist kein Bericht nötig? (z. B. reiner Dreh ohne Postings)", ""); if (!g) return;
      const r = await jpost(`/api/crm/auftraege/${encodeURIComponent(id)}/bericht/entfaellt`, { grund: g }); return abDetail(id, r && r.ok ? "Vermerkt: kein Bericht nötig." : (r && r.hinweis) || "Fehler.", !(r && r.ok)); }
    case "zt-pos-speichern": { const r = await jpost(`/api/finanzen/zeit/${encodeURIComponent(id)}/details`, { position: $("#zk-pos").value });
      if (!r || r.ok === false) return kundenMsg("zk-msg", (r && r.hinweis) || "Fehler.", false); return abZeitLaden(val); }
    case "kat-ist": { const z = el.closest(".v2-kat-zeile"), i = z && $(".kat-kontakte", z); if (i) { i.value = val; i.classList.add("v2-erkannt"); i.focus(); } return; }
    case "ab-folge": { const r = await jpost(`/api/crm/auftraege/${encodeURIComponent(id)}/folge-erledigt`, {}); return abDetail(id, r && r.ok ? "Folgeauftrag-Nachfassen erledigt." : (r && r.hinweis) || "Fehler.", !(r && r.ok)); }
    case "ber-stimme": { if (!confirm("Bitte um eine Kundenstimme als Gmail-Entwurf in LUNAs Konto anlegen? (Es wird nichts gesendet.)")) return;
      const r = await jpost(`/api/crm/auftraege/${encodeURIComponent(id)}/kundenstimme-entwurf`, {});
      return kundenMsg("ber-msg2", r && r.ok ? `Entwurf an ${r.an} liegt in Gmail (LUNAs Konto) – dort prüfen und selbst senden.` : (r && r.hinweis) || "Fehler.", !!(r && r.ok)); }
    case "bv-oeffnen": return belegVerfolgung(id);
    case "konzept": return konzeptFenster(id, val);
    case "kz-vid": case "kz-vid-ueb": case "kz-vid-weg": return kzVid(act, id, val);
    case "kz-iv": case "kz-iv-ueb": case "kz-iv-weg": return kzIv(act, val);
    case "auf-neu": case "auf-vorlagen": case "auf-haken": case "auf-bearbeiten": case "auf-speichern": case "auf-loeschen": return aufAktion(act, id, val);
    case "kz-tab": case "kz-briefing": case "kz-idee": case "kz-idee-status": case "kz-skript": case "kz-szene": case "kz-erledigt": case "kz-szene-weg":
    case "kz-dreh": case "kz-freigabe": case "kz-senden-form": case "kz-senden": case "kz-drehmodus": return kzAktion(act, id, val, el);
    case "dreh-haken": { const v = KZ.d ? KZ.d.kontext.vorgang : ""; const d = v ? null : await jget(`/api/crm/konzept/${encodeURIComponent(val)}`);
      const vg = v || (d && d.kontext.vorgang); await jpost(`/api/crm/konzept/${encodeURIComponent(vg)}/erledigt`, { id, erledigt: !el.dataset.ok }); return drehModus(val); }
    case "vt-clo-version": case "vt-entwuerfe": case "vt-detail": case "vt-status": case "vt-pruef-form": case "vt-pruefen": case "vt-vergleich": case "vt-neu": case "vt-par-neu": case "vt-speichern": return vtAktion(act, id, val);
    case "vt-par-weg": { const z = el.closest(".v2-vt-feld"); if (z) z.remove(); return; }
    case "ma-detail": return maDetail(id);
    case "mp-oeffnen": case "mp-eml": case "mp-adresse": case "mp-versendet": return mpAktion(act, id, val);
    case "tb-art": case "tb-neu": case "tb-weg": case "tb-standard": case "tb-ph": case "tb-speichern": return tbAktion(act, id, val, el);
    case "regel": { const [rid, aktion] = String(val).split(":");
      if (aktion === "loeschen" && !confirm("Diese Regel löschen? LUNA hält sich danach nicht mehr daran.")) return;
      const r = await jpost(`/api/regeln/${encodeURIComponent(rid)}`, { aktion });
      const ok = !!(r && r.ok);
      return regelnLaden({ ok, text: ok ? { bestaetigen: "Regel gilt ab der nächsten Nachricht ✓", ablehnen: "Verworfen ✓", loeschen: "Gelöscht ✓" }[aktion] : ((r && r.hinweis) || "Fehler") }); }
    case "ag-profil": return agentProfil(id);
    case "bl-reiter": { const w = el.closest(".v2-beleg"); if (!w) return; w.dataset.tab = val; w.querySelectorAll(".v2-beleg-reiter button").forEach(b => b.classList.toggle("on", b.dataset.val === val)); return; }
    case "zt-auswertung": return val === "frei" ? ztAuswertung("frei", $("#aw-von").value, $("#aw-bis").value) : ztAuswertung(val);
    case "pz-speichern": case "pz-aus": return rePzSpeichern(id, act === "pz-aus");
    case "cp-ansicht": CP.ansicht = val; try { localStorage.setItem("luna-cp-ansicht", val); } catch { } return renderContentplan();
    case "cp-blaettern": { const t = CP.tag || heuteIso(), n = Number(val);
      if (!n) CP.tag = heuteIso(); else if (CP.ansicht === "woche") CP.tag = cpPlus(t, 7 * n); else { const d = cpDatum(t.slice(0, 8) + "01"); d.setMonth(d.getMonth() + n); CP.tag = cpIso(d); }
      return renderContentplan(); }
    case "cp-neu": if (val && CP.ansicht === "monat" && innerWidth <= 700) { CP.ansicht = "woche"; CP.tag = val; return renderContentplan(); }   // Handy: Tag antippen = Woche
      return cpForm("", val);
    case "cp-eintrag": return cpEintragOeffnen(id);
    case "cp-speichern": { el.disabled = true; const ok = await cpSpeichern(id, val); if (!ok) el.disabled = false; return; }
    case "cp-serie-auslassen": case "cp-serie-ende": { const [sid, tag] = id.split("@"), ende = act === "cp-serie-ende";
      if (!confirm(ende ? `Serie ab ${datumDe(tag)} beenden? Frühere Termine bleiben.` : `Termin am ${datumDe(tag)} auslassen?`)) return;
      const r = ende ? await jpost(`/api/contentplan/serie/${encodeURIComponent(sid)}/beenden`, { ab: tag })
        : await jpost(`/api/contentplan/serie/${encodeURIComponent(sid)}/termin/${tag}`, { entfaellt: true });
      closeModal(); return renderContentplan(r && r.ok !== false ? (ende ? "Serie beendet." : "Termin ausgelassen.") : ((r && r.hinweis) || "Fehler.")); }
    case "cp-entfernen": { if (!confirm("Diesen Eintrag aus dem Content-Plan entfernen?")) return; const r = await jpost(`/api/contentplan/${encodeURIComponent(id)}/entfernen`); closeModal(); return renderContentplan(r && r.ok !== false ? "Eintrag entfernt." : ""); }
    case "cp-anlaesse": return cpAnlaesse();
    case "cp-anlass-neu": { const f = $("#cp-anl"), daten = Object.fromEntries([...f.querySelectorAll("[name]")].map(i => [i.name, i.value.trim()]));
      const r = await jpost("/api/contentplan/anlass", daten); if (!r || r.ok === false) { const m = $("#cp-anl-msg"); m.className = "v2-msg err"; m.textContent = (r && r.hinweis) || "Keine Verbindung."; return; }
      closeModal(); return renderContentplan("Anlass angelegt."); }
    case "cp-anlass-weg": { if (!confirm("Diesen Anlass entfernen?")) return; await jpost(`/api/contentplan/anlass/${encodeURIComponent(id)}/entfernen`); closeModal(); return renderContentplan("Anlass entfernt."); }
    case "cp-vorschlag": return cpVorschlag(el);
    case "cp-vorschlag-zu": { const b = $("#cp-vorschlag-box"); if (b) b.innerHTML = ""; return; }
    case "cp-v-uebernehmen": { const x = (CP.vorschlaege || [])[Number(val)]; if (!x) return; el.disabled = true;
      const r = await jpost("/api/contentplan", { datum: x.datum, kanal: x.kanal, format: x.format, titel: x.titel, notiz: x.notiz || "", status: "idee" });
      if (!r || r.ok === false) { el.disabled = false; alert((r && r.hinweis) || "Keine Verbindung."); return; }
      el.textContent = "✓ übernommen"; const box = $("#cp-vorschlag-box"), html = box ? box.innerHTML : "";
      await renderContentplan(); const nb = $("#cp-vorschlag-box"); if (nb) nb.innerHTML = html; return; }
    case "po-form-v": case "po-form-k": case "po-form-l": return poForm(id, val, act.slice(-1));
    case "po-speichern-v": case "po-speichern-k": case "po-speichern-l": { el.disabled = true; await poSpeichern(id, val, act.slice(-1)); el.disabled = false; return; }
    case "lf-speichern": { el.disabled = true; try { await lfSpeichern(id, true); return abDetail(id, "Lieferung gespeichert."); }
      catch (e) { el.disabled = false; return kundenMsg("lf-msg", e.message, false); } }
    case "lf-entfernen": { const grund = prompt("Lieferung samt Dateien entfernen – Grund:", ""); if (!grund) return;
      const r = await jpost(`/api/crm/lieferungen/${encodeURIComponent(id)}/entfernen`, { grund }); return abDetail(val, r && r.ok ? "Lieferung entfernt." : (r && r.hinweis) || "Fehler.", !(r && r.ok)); }
    case "ab-wieder-offen": { const grund = prompt("Auftrag wieder öffnen (z. B. Nachlieferung) – Grund:", ""); if (!grund) return;
      const r = await jpost(`/api/crm/auftraege/${encodeURIComponent(id)}/status`, { status: "beauftragt", grund });
      if ((AKTIV === "angebote" || AKTIV === "auftraege")) renderAngebote();
      return abDetail(id, r && r.ok ? "Wieder geöffnet — Zeit ist wieder buchbar." : (r && r.hinweis) || "Fehler.", !(r && r.ok)); }
    case "ab-status": {
      const grund = prompt(val === "erledigt" ? "Erledigt — Notiz (optional):" : "Stornieren — Grund:", ""); if (grund === null) return;
      const r = await jpost(`/api/crm/auftraege/${encodeURIComponent(id)}/status`, { status: val, grund });
      if ((AKTIV === "angebote" || AKTIV === "auftraege")) renderAngebote();
      return abDetail(id, r && r.ok ? (val === "erledigt" ? "Als erledigt markiert — bereit für die Rechnung." : "Storniert.") : ((r && r.hinweis) || "Fehler."), !(r && r.ok));
    }
    case "an-senden": return anSendenVorschau(id, val === "erneut");
    case "an-senden-jetzt": return anSendenJetzt(id, val === "erneut");
    case "an-senden-abbruch": { const bx = $("#an-senden-box"); if (bx) bx.innerHTML = ""; return; }
    case "an-erinnerungen": {
      flash("⏳ …"); const r = await jpost(`/api/crm/angebote/${encodeURIComponent(id)}/erinnerungen`, {});
      return anDetail(id, r && r.ok ? [...(r.termine || []).map(t => `📅 ${t.titel} (${new Date(t.datum).toLocaleDateString("de-DE")})`), ...(r.hinweise || [])].join("\n") || "Erledigt." : ((r && r.hinweis) || "Fehler."), !(r && r.ok) || !(r.termine || []).length && (r.hinweise || []).some(h => h.startsWith("Kalender") || h.startsWith("Google")));
    }
    case "an-status": {
      const grund = prompt(val === "angenommen" ? "Angenommen — Notiz (optional, z. B. „per Mail vom …“):" : "Abgelehnt — Grund (optional):", ""); if (grund === null) return;
      const r = await jpost(`/api/crm/angebote/${encodeURIComponent(id)}/status`, { status: val, grund });
      if ((AKTIV === "angebote" || AKTIV === "auftraege")) renderAngebote();
      return anDetail(id, r && r.ok ? [val === "angenommen" ? "Angenommen." : "Abgelehnt.", ...(r.hinweise || [])].join("\n") : ((r && r.hinweis) || "Fehler."), !(r && r.ok));
    }
    case "abo-neu": return aboForm("", null);
    case "abo-detail": return aboDetail(id);
    case "abo-bearbeiten": return aboForm(id);
    case "abo-speichern": return aboSpeichern(id);
    case "abo-buchen": { const r = await jpost(`/api/finanzen/abos/${encodeURIComponent(id)}/buchen`, { faellig: val }); if (AKTIV === "finanzen") renderFinanzen(); return aboDetail(id, r && r.ok ? `Gebucht als ${r.eigenbeleg}.` : ((r && r.hinweis) || "Fehler."), !(r && r.ok)); }
    case "abo-skip": { const grund = prompt("Warum überspringen? (z. B. Gratismonat)", ""); if (!grund) return; const r = await jpost(`/api/finanzen/abos/${encodeURIComponent(id)}/ueberspringen`, { faellig: val, grund }); return aboDetail(id, r && r.ok ? "Übersprungen." : ((r && r.hinweis) || "Fehler."), !(r && r.ok)); }
    case "abo-beenden": { const ende = prompt("Abo endet zum (JJJJ-MM-TT):", heuteIso()); if (!ende) return; const grund = prompt("Grund (z. B. gekündigt):", "gekündigt") || ""; const r = await jpost(`/api/finanzen/abos/${encodeURIComponent(id)}/beenden`, { ende, grund }); if (AKTIV === "finanzen") renderFinanzen(); return aboDetail(id, r && r.ok ? "Abo beendet – es wird nichts mehr fällig." : ((r && r.hinweis) || "Fehler."), !(r && r.ok)); }
    case "abo-aus-firma": { const d = await jget("/api/crm/kunden/" + encodeURIComponent(id)); const f = d && d.firma, ab = d && d.buchungen && d.buchungen.abo; ABOS = await jget("/api/finanzen/abos") || ABOS; const letzte = ((d && d.buchungen && d.buchungen.belege) || [])[0] || {}; return aboForm("", { bezeichnung: letzte.text || (f && f.name) || "", firma: f && f.nummer, betrag_cent: ab && ab.monatlich_cent, turnus: "monatlich", kategorie: "", zahlungsweg: f && f.zahlungsweg, beleg_per_mail: true }); }
    case "vertrag-neu": { const box = $("#" + id); if (box) box.insertAdjacentHTML("beforeend", vertragZeile()); return; }
    case "kunde-neu": return kundeNeu(id || "");
    case "kunde-anlegen": return kundeAnlegen(id || "");
    case "kunde-detail": return kundeDetail(id);
    case "kunde-speichern": return kundeSpeichern(id);
    case "kunde-ap-neu": return kundeApForm(id, null);
    case "kunde-ap-edit": { const d = await jget("/api/crm/kunden/" + encodeURIComponent(val)); const ap = d && d.firma && (d.firma.ansprechpartner_liste || []).find(a => a.nummer === id); return kundeApForm(val, ap); }
    case "kunde-ap-speichern": return kundeApSpeichern(id, val);
    case "kunde-collab-zu": return kundeCollabZu(id);
    case "kunde-collab-ok": { const nr = ($("#kcz-nr") || {}).value; const r = await jpost(`/api/crm/kunden/${encodeURIComponent(nr)}/collab`, { collab: id }); if (!r || !r.ok) return kundenMsg("kcz-msg", (r && r.hinweis) || "Fehler.", false); await renderKunden(); return kundeDetail(nr, `${id} verknüpft.`); }
    case "kunde-collab-los": { if (!confirm(`Verknüpfung mit „${val}“ lösen? (Der Verlauf bleibt erhalten.)`)) return; await jpost(`/api/crm/kunden/${encodeURIComponent(id)}/collab`, { collab: val, loesen: true }); await renderKunden(); return kundeDetail(id, "Verknüpfung gelöst."); }
    case "reel-freigeben": { const t = (($(`#cap-${id}`) || {}).value || "").trim(); flash("⏳ …"); await jpost(`/api/reel/${id}/freigeben`, { caption: t }); return renderReels(); }
    case "reel-ablehnen": {
      if (!confirm("Reel ablehnen? Es wird nicht gepostet.")) return;
      const neu = confirm("Soll direkt ein NEUES Reel gebaut werden (gleiches Thema/Spiel)?");
      const r = await jpost(`/api/reel/${id}/ablehnen`, { neu });
      if (neu) flash(r && r.neu_job ? "Abgelehnt — Ersatz angefordert." : "Abgelehnt (Ersatz nicht möglich).");
      return renderReels();
    }
    case "reel-posten": flash("⏳ …"); await jpost(`/api/reel/${id}/posten`); return renderReels();
    case "radar-kontakt": return radarKontakt(id);
    case "status": {
      const map = { trend: ["/api/trends/", "status", renderContent], idea: ["/api/ideas/", "status", renderContent], draft: ["/api/drafts/", "status", renderContent], ai: ["/api/ai-inbox/", "recommendation", renderContent] };
      const [base, key, re] = map[typ]; await jpost(`${base}${encodeURIComponent(id)}/${key === "recommendation" ? "recommendation" : "status"}`, key === "recommendation" ? { recommendation: val } : { status: val }); return re();
    }
    case "src-toggle": await jpost(`/api/sources/${encodeURIComponent(id)}/aktiv`, { is_active: val === "1" }); return renderContent();
    case "inv-sammeln": flash("⏳ sammelt…"); await jpost("/api/investment/sammeln"); return renderInvestment();
    case "inv-backfill": flash("⏳ Historie…"); await jpost("/api/investment/backfill", { seit: "2026-01-01" }); return renderInvestment();
    case "inv-screen": flash("⏳ Screen…"); await jpost("/api/investment/screen"); return AKTIV === "investment" ? renderInvestment() : go("investment");
    case "inv-insider": flash("⏳ Insider…"); await jpost("/api/investment/insider-scan"); return renderInvestment();
    case "inv-add": await jpost("/api/investment/watchlist", { symbol: id, asset: asset || "aktie" }); return renderInvestment();
    case "inv-remove": await jpost("/api/investment/watchlist/remove", { symbol: id }); return renderInvestment();
    case "inv-detail": return invDetail(id, asset);
    case "depot-trade": {
      const sym = (($("#dep-sym") || {}).value || "").trim();
      if (!sym) { flash("Symbol fehlt."); return; }
      const side = ($("#dep-side") || {}).value || "kauf";
      const stueck = Number(($("#dep-stueck") || {}).value || 0);
      if (!(stueck > 0)) { flash("Stück fehlt."); return; }
      const r = await jpost("/api/investment/depot/trade", { symbol: sym, side, klasse: ($("#dep-klasse") || {}).value || "aktie",
        stueck, preis: ($("#dep-preis") || {}).value || 0, gebuehr: ($("#dep-gebuehr") || {}).value || 0,
        kurs_id: (($("#dep-id") || {}).value || "").trim() });
      flash(r && r.ok ? `${side === "verkauf" ? "Verkauf" : "Kauf"} „${sym.toUpperCase()}" gebucht.` : "Fehler beim Buchen.");
      return renderInvestment();
    }
    case "depot-storno": if (!confirm("Diese Buchung stornieren?")) return; await jpost("/api/investment/depot/storno", { id }); return renderInvestment();
    case "paper-sell": {
      const set = (k, v) => { const e = $("#" + k); if (e) e.value = v; };
      set("po-side", "sell"); set("po-sym", id); set("po-klasse", asset === "krypto" ? "krypto" : "aktie"); set("po-qty", val || "");
      const e = $("#po-sym"); if (e) e.scrollIntoView({ block: "center" });
      flash("Verkauf vorbereitet — Stück prüfen und auf Order klicken."); return;
    }
    case "paper-order": {
      const sym = (($("#po-sym") || {}).value || "").trim();
      if (!sym) { flash("Symbol fehlt."); return; }
      const side = ($("#po-side") || {}).value || "buy";
      const assetK = ($("#po-klasse") || {}).value || "aktie";
      const qty = Number(($("#po-qty") || {}).value || 0);
      if (!(qty > 0)) { flash("Stück fehlt."); return; }
      const est = await jpost("/api/investment/paper-order", { symbol: sym, side, asset: assetK, qty });
      if (!est) { flash("Order fehlgeschlagen."); return; }
      if (est.abgelehnt) { alert("Risk-Ablehnung:\n" + (est.grund || "")); return; }
      if (est.bestaetigung_noetig) {
        if (!confirm(`${side === "sell" ? "VERKAUF" : "KAUF"} ${qty} ${sym.toUpperCase()} (~${geld(est.geschaetzter_wert, "USD")}).\nRisk: ${est.risk || "ok"}\n\nPaper-Order (Spielgeld) ausführen?`)) return;
        const done = await jpost("/api/investment/paper-order", { symbol: sym, side, asset: assetK, qty, bestaetigt: true });
        flash(done && done.ok ? "✅ Paper-Order platziert." : "Fehler: " + ((done && done.hinweis) || "unbekannt"));
        return renderInvestment();
      }
      flash(est.ok ? "✅ platziert." : "Hinweis: " + (est.hinweis || "unbekannt"));
      return renderInvestment();
    }
    case "cutter-job": { const p = ($("#cut-projekt") || {}).value || "", n = ($("#cut-note") || {}).value || "", msg = $("#cut-msg"); if (!p.trim()) { if (msg) { msg.textContent = "Ordnername ist Pflicht."; msg.className = "v2-msg err"; } return; } const r = await jpost("/api/cutter/job", { projekt: p.trim(), note: n.trim() }); if (msg) { msg.textContent = r && r.ok ? `Job „${p}" in Warteschlange.` : "Fehler: " + ((r && (r.hinweis || r.fehler)) || "unbekannt"); msg.className = "v2-msg " + (r && r.ok ? "ok" : "err"); } if (r && r.ok) renderCutter(); return; }
    case "reel-auftrag": {
      const thema = ($("#rl-thema") || {}).value || "", alle = (($("#rl-modus") || {}).value === "alle");
      const spiel = (($("#rl-spiel") || {}).value || "").trim(), msg = $("#rl-msg");
      if (!alle && !spiel) { if (msg) { msg.textContent = "Spielordner-Namen angeben oder Über alle Spiele wählen."; msg.className = "v2-msg err"; } return; }
      const r = await jpost("/api/cutter/reel", { thema, alle_spiele: alle, spiel, min_dauer: ($("#rl-min") || {}).value || 15, max_dauer: ($("#rl-max") || {}).value || 45 });
      if (msg) { const ok = r && r.ok; msg.textContent = ok ? "Auftrag in der Warteschlange — der Cutter-Rechner baut das Reel." : "Fehler: " + ((r && (r.hinweis || r.fehler)) || "unbekannt"); msg.className = "v2-msg " + (ok ? "ok" : "err"); }
      if (r && r.ok) renderCutter(); return;
    }
    case "brain-suchen": { const q = ($("#brain-q") || {}).value || ""; const d = await jget("/api/brain?q=" + encodeURIComponent(q)) || {}; const box = $("#brain-results"); if (box) box.innerHTML = (d.items || []).map(e => `<div class="v2-card"><div class="v2-card-h"><b>${esc(e.titel || (e.text || "").slice(0, 50))}</b></div><div class="v2-desc">${esc(e.text)}</div></div>`).join("") || emptyRow("Keine Treffer."); return; }
    case "brain-merken": { const inp = $("#brain-note"); const v = (inp && inp.value || "").trim(); if (!v) return; await jpost("/api/brain", { text: v }); if (inp) inp.value = ""; return renderWissen(); }
    case "team-aktiv": await jpost(`/api/team/${encodeURIComponent(id)}/aktiv`, { is_active: val === "1" }); return renderTeam();
    case "team-save": { const g = (i) => ($("#" + i) || {}).value || ""; const mods = [...document.querySelectorAll(".team-mod:checked")].map(c => c.value); const msg = $("#team-msg"); const r = await jpost("/api/team", { username: g("team-username").trim(), display_name: g("team-name").trim(), passwort: g("team-pw"), role: g("team-role"), allowed_modules: mods }); if (msg) { msg.textContent = r && r.ok ? "Gespeichert." : "Fehler: " + ((r && r.hinweis) || "unbekannt"); msg.className = "v2-msg " + (r && r.ok ? "ok" : "err"); } if (r && r.ok) renderTeam(); return; }
  }
}
async function antragDetail(id) {
  openModal("Antrag " + id, `<div class="v2-empty">Lade Details…</div>`);
  const a = await jget(`/api/antraege/${encodeURIComponent(id)}`); if (!a) { openModal("Antrag " + id, emptyRow("Konnte Details nicht laden.")); return; }
  const verlauf = (a.verlauf || []).map(s => `<div class="v2-list-row"><span>${esc(zeit(s.ts))}</span><div class="grow"><b>${esc(evLbl[s.event] || s.event)}</b>${s.akteur ? " · " + esc(s.akteur) : ""}${s.grund ? `<br><small>${esc(s.grund)}</small>` : ""}</div></div>`).join("") || emptyRow("noch keine Schritte");
  openModal(a.titel || ("Antrag " + id), `<div class="v2-card-h"><span class="v2-badge ${badgeCls(a.status)}">${esc(a.status)}</span></div>
    <div class="v2-sub">von ${esc(a.von)}${a.kategorie ? " · " + esc(a.kategorie) : ""} · ${esc(a.id)}</div>
    <div class="v2-desc">${fmtBeschreibung(a.beschreibung)}</div>${a.betroffen ? `<div class="v2-kv"><span>Betroffen</span><b>${esc(a.betroffen)}</b></div>` : ""}
    <h3>Verlauf</h3>${verlauf}`);
}

/* =========================== LUNA-Chat + Voice =========================== */
let CHAT_OPEN = false, REC = null, LISTENING = false, AUDIO = null;
let AVATAR = null, AV_MOD = null;   // 3D-Hologramm (lazy geladen)

function updateHoloToggle() {
  const b = $("#v2-holo-toggle"); if (!b) return;
  b.hidden = ME.avatar_enabled === false;
  const on = PREFS.avatar === "hologramm";
  b.textContent = on ? "🌙" : "◐"; b.classList.toggle("on", on);
  b.title = on ? "Hologramm aktiv — zum Orb wechseln" : "Orb aktiv — zum 3D-Hologramm wechseln";
}
async function applyAvatar() {
  updateHoloToggle();
  const holo = $("#luna-holo"), orb = $("#v2-orb"); if (!holo || !orb) return;
  const on = ME.avatar_enabled !== false && PREFS.avatar === "hologramm";
  if (on) {
    holo.hidden = false; orb.style.display = "none";
    if (!AVATAR) {
      try { AV_MOD = AV_MOD || await import("/static/luna-avatar.js?v=11");
        AVATAR = AV_MOD.createAvatar(holo, { reducedMotion: matchMedia("(prefers-reduced-motion: reduce)").matches }); }
      catch (e) { console.warn("[luna] Avatar-Ladefehler", e); AVATAR = null; }
      if (!AVATAR) { holo.hidden = true; orb.style.display = ""; }   // Fallback auf Orb
    }
  } else {
    if (AVATAR) { AVATAR.dispose(); AVATAR = null; }
    holo.hidden = true; orb.style.display = "";
  }
}
async function setAvatarPref(mode) {
  PREFS = { ...PREFS, avatar: mode };
  try { localStorage.setItem("luna-v2-avatar", mode); } catch { }
  jpost("/api/prefs", { prefs: PREFS });
  await applyAvatar();
}
function chatShell() {
  $("#v2-chat").innerHTML = `<header>LUNA <button class="v2-icon" id="v2-mic" title="Sprechen">🎙</button></header>
    <div class="log" id="v2-log"><div class="msg luna">Hallo! Wie kann ich helfen?</div></div>
    <form id="v2-chatform"><input id="v2-chatin" placeholder="Frag LUNA …" autocomplete="off"><button class="v2-btn pri" type="submit">↑</button></form>`;
  $("#v2-chatform").addEventListener("submit", (e) => { e.preventDefault(); const v = $("#v2-chatin").value.trim(); if (v) { $("#v2-chatin").value = ""; sendChat(v); } });
  $("#v2-mic").addEventListener("click", toggleVoice);
}
function toggleChat(open) { CHAT_OPEN = open == null ? !CHAT_OPEN : open; const c = $("#v2-chat"); c.hidden = !CHAT_OPEN; if (CHAT_OPEN && !c.dataset.init) { chatShell(); c.dataset.init = "1"; } }
function addMsg(who, text) { const log = $("#v2-log"); if (!log) return; const d = document.createElement("div"); d.className = "msg " + who; d.textContent = text; log.appendChild(d); log.scrollTop = log.scrollHeight; }
async function sendChat(text) { addMsg("me", text); setOrb("thinking"); const r = await jpost("/api/chat", { text }); const reply = (r && (r.reply || r.antwort)) || "…"; addMsg("luna", reply); lunaSpeak(reply); }
function setOrb(state) {
  const o = $("#v2-orb"); if (o) o.className = "v2-orb " + state;
  if (AVATAR) AVATAR.setState(state);
  const holo = $("#luna-holo"); if (holo) holo.classList.toggle("big", state === "speaking" || state === "listening");
}
async function lunaSpeak(text) {
  let raf = 0;
  try {
    const r = await fetch("/api/tts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: String(text).slice(0, 600) }) });
    if (!r.ok) { setOrb("idle"); return; }
    const buf = await r.arrayBuffer(); const ctx = AUDIO || (AUDIO = new (window.AudioContext || window.webkitAudioContext)());
    const audio = await ctx.decodeAudioData(buf); const src = ctx.createBufferSource(); src.buffer = audio;
    if (AVATAR) {   // Lip-Sync: Amplitude von Lolas Stimme -> Avatar-Energie (Mund/Glow)
      const an = ctx.createAnalyser(); an.fftSize = 64; an.smoothingTimeConstant = 0.7; src.connect(an); an.connect(ctx.destination);
      const data = new Uint8Array(an.frequencyBinCount);
      const loop = () => { an.getByteFrequencyData(data); let s = 0; for (const v of data) s += v; AVATAR.setEnergy(Math.min(1, (s / data.length) / 105)); raf = requestAnimationFrame(loop); }; loop();
    } else src.connect(ctx.destination);
    setOrb("speaking");
    src.onended = () => { setOrb("idle"); if (raf) cancelAnimationFrame(raf); if (AVATAR) AVATAR.setEnergy(0); };
    src.start();
  } catch { setOrb("idle"); if (raf) cancelAnimationFrame(raf); }
}
function toggleVoice() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition; if (!SR) { toggleChat(true); return; }
  if (LISTENING) { REC && REC.stop(); return; }
  REC = new SR(); REC.lang = "de-DE"; REC.interimResults = false;
  REC.onstart = () => { LISTENING = true; setOrb("listening"); }; REC.onend = () => { LISTENING = false; setOrb("idle"); };
  REC.onresult = (e) => { const t = e.results[0][0].transcript; toggleChat(true); sendChat(t); }; REC.start();
}

/* =========================== SSE Live =========================== */
function connectSSE() { try { const es = new EventSource("/api/events"); es.onmessage = () => { if (AKTIV === "dash" && !EDIT2) renderDash(); clearTimeout(GLOCKE_T); GLOCKE_T = setTimeout(glockeAktualisieren, 10000); }; } catch { } }

/* =========================== Events + Boot =========================== */
document.addEventListener("click", (e) => {
  const at = $("#an-firma-treffer"); if (at && !at.hidden && !e.target.closest(".v2-auto-feld")) at.hidden = true;
  const ed = e.target.closest("[data-editdash]"); if (ed) { EDIT2 = !EDIT2; renderDash(); return; }
  const wh2 = e.target.closest("[data-whide2]"); if (wh2) { hideW2(wh2.dataset.whide2); return; }
  const wa2 = e.target.closest("[data-wadd2]"); if (wa2) { showW2(wa2.dataset.wadd2); return; }
  const ac0 = e.target.closest("[data-act]"); if (ac0) { handleAct(ac0.dataset.act, ac0); return; }  // Aktionen VOR Navigation (Inline-Buttons in klickbaren Kacheln)
  const g = e.target.closest("[data-go]"); if (g) { go(g.dataset.go); return; }
  const tb = e.target.closest("[data-tab]"); if (tb) { const [sec, id] = tb.dataset.tab.split(":"); go(sec, id); return; }
  const tc = e.target.closest("[data-toggle-chat]"); if (tc) { ladeZu(); toggleChat(); return; }
  const orb = e.target.closest("#v2-orb"); if (orb) { toggleVoice(); return; }
  const holo = e.target.closest("#luna-holo"); if (holo) { toggleVoice(); return; }
  const ht = e.target.closest("#v2-holo-toggle"); if (ht) { setAvatarPref(PREFS.avatar === "hologramm" ? "orb" : "hologramm"); return; }
  const th = e.target.closest("#v2-theme"); if (th) { toggleTheme(); return; }
  if (e.target.closest("#v2-burger")) { ladeAuf(); return; }
  if (e.target.closest("#v2-lade-zu") || e.target.closest("#v2-schleier")) { ladeZu(); return; }
  const mc = e.target.closest("[data-modal-close]"); if (mc) { closeModal(); return; }
  const ac = e.target.closest("[data-act]"); if (ac) { handleAct(ac.dataset.act, ac); return; }
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") { ladeZu(); closeModal(); nmZu(); return; }
  if (e.key === "/" && !e.ctrlKey && !e.metaKey && !e.altKey && !(e.target.closest && e.target.closest("input, textarea, select, [contenteditable]"))) {
    e.preventDefault(); const q = $("#v2-q"); if (q && q.offsetParent !== null) { q.focus(); q.select(); return; } return sucheOeffnen(); }   // Taste „/“
  if ((e.key === "Enter" || e.key === " ") && e.target.matches && e.target.matches('.v2-tile.klick[role="button"]')) {
    e.preventDefault(); const el = e.target;
    if (el.dataset.go) go(el.dataset.go); else if (el.dataset.tab) { const [s, i] = el.dataset.tab.split(":"); go(s, i); }
  }
  if (e.key === "Enter" && e.target.matches && e.target.matches(".v2-todo-titel")) { e.preventDefault(); handleAct(e.target.dataset.act, e.target); }
});

/* Drag&Drop zum Anordnen der Dashboard-Widgets (nur im Edit-Modus) */
document.addEventListener("dragstart", (e) => { const t = e.target.closest("[data-wid]"); if (!t || !EDIT2) return; DRAG2 = t.dataset.wid; t.classList.add("dragging"); });
document.addEventListener("dragend", (e) => { const t = e.target.closest("[data-wid]"); if (t) t.classList.remove("dragging"); DRAG2 = null; });
document.addEventListener("dragover", (e) => { if (EDIT2 && DRAG2) e.preventDefault(); });
document.addEventListener("drop", (e) => { if (!EDIT2 || !DRAG2) return; const t = e.target.closest("[data-wid]"); if (!t || t.dataset.wid === DRAG2) return; e.preventDefault(); reorder2(DRAG2, t.dataset.wid); });

(async function boot() {
  applyTheme();
  [ME, PREFS] = await Promise.all([jget("/api/me").then(x => x || ME), jget("/api/prefs").then(x => (x && x.prefs) || {})]);
  let saved = PREFS.v2_dashboard; if (!saved) { try { saved = JSON.parse(localStorage.getItem("luna-v2-dash") || "null"); } catch { } }
  DASH2 = normDash2(saved);
  if (!PREFS.avatar) { try { const a = localStorage.getItem("luna-v2-avatar"); if (a) PREFS.avatar = a; } catch { } }
  buildShell(); kopfsucheVerdrahten(); navmenueVerdrahten(); go("dash"); connectSSE(); applyAvatar(); passkeyAngebot();
  glockeAktualisieren(); setInterval(glockeAktualisieren, 5 * 60 * 1000);
  zeitLaden(); setInterval(zeitLaden, 60 * 1000);                        // auch per Telegram gestartete Zeiten
})();
