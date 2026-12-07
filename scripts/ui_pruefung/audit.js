window.__audit = function () {
  var W = document.documentElement.clientWidth, app = document.getElementById("v2-app");
  var out = { W: W, SW: document.documentElement.scrollWidth, H: document.documentElement.scrollHeight, fehler: window.__fehler, titel: document.title, erg: window.__erg, b: [] };
  function sichtbar(el) { var r = el.getBoundingClientRect(); var cs = getComputedStyle(el); return r.width > 0 && r.height > 0 && cs.visibility !== "hidden" && cs.display !== "none"; }
  function titel(el) { var t = el.querySelector(".v2-tile-h .t, h2, h3, b"); return t ? t.textContent.trim().slice(0, 50) : (el.className || "").toString().slice(0, 40); }
  // Inhaltsgrenzen: sichtbare Blatt-Elemente mit Text, Bild, Grafik oder Eingabe
  function inhalt(el) {
    var maxB = -1e9, maxR = -1e9, minL = 1e9;
    el.querySelectorAll("*").forEach(function (x) {
      if (!sichtbar(x)) return;
      var tag = x.tagName, blatt = !x.children.length && x.textContent.trim().length;
      if (blatt || /^(IMG|SVG|CANVAS|INPUT|SELECT|TEXTAREA|BUTTON|VIDEO|svg|TABLE)$/.test(tag)) {
        var r = x.getBoundingClientRect(); maxB = Math.max(maxB, r.bottom); maxR = Math.max(maxR, r.right); minL = Math.min(minL, r.left);
      }
    });
    return { b: maxB, r: maxR, l: minL };
  }
  if (!app) return out;
  // 1) Kachel-Raster: Reihen bilden, Luecke rechts, leere Hoehe in Kacheln, Inhalt viel schmaler als Kachel
  app.querySelectorAll(".v2-grid").forEach(function (g) {
    var gr = g.getBoundingClientRect(); if (gr.width < 50) return;
    var kids = [].filter.call(g.children, sichtbar), reihen = {};
    kids.forEach(function (c) { var r = c.getBoundingClientRect(); var k = Math.round(r.top / 6); (reihen[k] = reihen[k] || []).push({ el: c, r: r }); });
    Object.keys(reihen).forEach(function (k) {
      var row = reihen[k], rechts = Math.max.apply(null, row.map(function (x) { return x.r.right; }));
      var frei = (gr.right - rechts) / gr.width;
      if (frei > 0.12 && W > 700) out.b.push({ art: "reihe-luecke", frei: Math.round(frei * 100), n: row.length, kacheln: row.map(function (x) { return titel(x.el); }), y: Math.round(row[0].r.top + scrollY) });
      var hs = row.map(function (x) { return x.r.height; });
      row.forEach(function (x) {
        var i = inhalt(x.el), pb = parseFloat(getComputedStyle(x.el).paddingBottom) || 0;
        var leer = x.r.bottom - pb - i.b;
        if (i.b > -1e8 && leer > 110) out.b.push({ art: "kachel-leer", leer: Math.round(leer), hoehe: Math.round(x.r.height), nachbarn: row.length, titel: titel(x.el), y: Math.round(x.r.top + scrollY) });
        var pr = parseFloat(getComputedStyle(x.el).paddingRight) || 0, breite = x.r.width - pr - (parseFloat(getComputedStyle(x.el).paddingLeft) || 0);
        if (i.r > -1e8 && breite > 600 && (i.r - (x.r.left + (parseFloat(getComputedStyle(x.el).paddingLeft) || 0))) / breite < 0.45 && x.r.height > 140)
          out.b.push({ art: "inhalt-schmal", anteil: Math.round((i.r - x.r.left) / x.r.width * 100), breite: Math.round(x.r.width), titel: titel(x.el), y: Math.round(x.r.top + scrollY) });
      });
      if (row.length > 1) { var mx = Math.max.apply(null, hs), mn = Math.min.apply(null, hs); if (mx - mn > 80) out.b.push({ art: "reihe-ungleich", diff: Math.round(mx - mn), kacheln: row.map(function (x) { return titel(x.el); }) }); }
    });
  });
  // 2) Grosse senkrechte Luecken zwischen aufeinanderfolgenden Bloecken der Seite
  var bl = [].filter.call(app.children, sichtbar);
  for (var i = 1; i < bl.length; i++) { var a = bl[i - 1].getBoundingClientRect(), c = bl[i].getBoundingClientRect(); if (c.top - a.bottom > 90) out.b.push({ art: "luecke-senkrecht", px: Math.round(c.top - a.bottom), y: Math.round(a.bottom + scrollY) }); }
  // 3) Seiteninhalt: wie weit reicht er, wie breit wird die Seite genutzt
  var ia = inhalt(app); out.inhaltUnten = Math.round(ia.b + scrollY); out.inhaltRechts = Math.round(ia.r);
  if (W > 700 && ia.r > -1e8 && ia.r < W * 0.6) out.b.push({ art: "seite-schmal", rechts: Math.round(ia.r), W: W });
  // 4) seitlicher Ueberlauf
  if (out.SW > W + 1) out.b.push({ art: "ueberlauf", SW: out.SW, W: W });
  // 5) leere Zustaende
  out.leer = [].map.call(app.querySelectorAll(".v2-empty"), function (e) { return e.textContent.trim().slice(0, 60); }).slice(0, 6);
  return out;
};
