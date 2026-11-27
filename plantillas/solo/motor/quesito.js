/* QUESITO · el diagrama de quesitos que se queda en pantalla (4-nov-2026)
   «En los vídeos de agrupaciones (tanto de tu salario a esto, tanto a esto otro): un diagrama de quesitos; en el 40 % te saca
   las imágenes del coche… y el resto está en gris. En ese momento se hace grande esa ventana y se rellena. Luego lo hacemos
   chiquitín, se va a un lado, pero nunca la perdemos.»
   - Lo pide el guion (marca QUESITO: al final de PANTALLA; sintaxis en motor/quesito.py) y lo monta construir.py solo si hay marcas:
     este archivo se carga después de la línea de tiempo principal y le añade sus pasos.
   - Una ventana «Reparto.xls» (estilo Windows 98, como la tarta de «Propiedades de disco») en su capa: por encima de las escenas
     (z 10) y por debajo de los personajes (z 50), la barra de tareas, los rótulos y los subtítulos.
   - GRANDE: x 60-960, y 330-1010 (la zona de las escenas). ESQUINA: la ventana se recorta a la tarta sola y se encoge a 0,42,
     arriba a la derecha bajo el indicador del sistema (x 770-960, y 318-566): no pisa los márgenes de Instagram, ni el indicador del sistema, ni los rótulos,
     ni los subtítulos, ni la barra; sí tapa esa esquina de la escena (las escenas de un vídeo con quesito la dejan libre).
   - En los barridos de cámara se queda quieta en su esquina (es del escritorio, como el indicador del sistema); en las filas con los dos en
     plano (piques) se atenúa al 85 % (003, QA 4-nov: al 55 % quedaba casi borrada en los piques). Nunca desaparece una vez ha salido.
   - Todo por tiempo y con fromTo/set: determinista y se puede saltar a cualquier instante. Colores solo con var(--…). */
(function () {
  const R = window.REEL, Q = R && R.quesito;
  if (!Q || !Q.marcas || !Q.marcas.length) return;
  const tl = window.__timelines && window.__timelines.main;
  if (!tl) throw new Error("QUESITO: no encuentro la línea de tiempo principal (quesito.js va después del script del index)");
  const NS = "http://www.w3.org/2000/svg";
  const FIN = R.duracion - 0.04;
  const cl = (t) => Math.max(0.001, Math.min(FIN, t));

  // ---------- medidas
  const WIN = { x: 60, y: 330, w: 900, h: 680 };
  // en la esquina la ventana se recorta a la tarta sola (la leyenda no se leería) y se encoge: 452 × 590 a escala 0,42 = 190 × 248
  const DS = 0.42, DW = 452, DH = 590;
  const DOCK = { x: 960 - DW * DS - WIN.x, y: 318 - WIN.y, scale: DS, width: DW, height: DH };
  const BIG = { x: 0, y: 0, scale: 1, width: WIN.w, height: WIN.h };
  const CUERPO_H = WIN.h - 93, CUERPO_DOCK = { height: CUERPO_H - (WIN.h - DH) }, CUERPO_BIG = { height: CUERPO_H };
  const CX = 226, CY = 200, RX = 192, RY = 140, PROF = 52;   // la tarta, en coordenadas del svg (que empieza en y 44 del cuerpo)
  const SVG_TOP = 44, LEY = { x: 448, y: 14, w: 410, h: 506 };
  const COLORES = ["--acento", "--apoyo2", "--verde-osc", "--carpeta", "--celeste-osc", "--rosa-osc", "--marron"];
  const T = Q.tramos;

  // ---------- estilos
  const css = document.createElement("style");
  css.textContent = `
    #qs-capa { position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; z-index: 40; pointer-events: none; }
    #qs-win { left: ${WIN.x}px; top: ${WIN.y}px; width: ${WIN.w}px; height: ${WIN.h}px; opacity: 0; }
    #qs-win .w95-tit svg { display: block; }
    #qs-cuerpo { height: ${WIN.h - 93}px; }
    #qs-todo { position: absolute; left: 10px; top: 8px; width: 432px; text-align: center; font: 700 30px "Plex", monospace; text-transform: uppercase; white-space: nowrap; }
    #qs-svg { position: absolute; left: 0; top: ${SVG_TOP}px; overflow: visible; }
    .qs-fila { position: absolute; left: ${LEY.x}px; width: ${LEY.w}px; }
    .qs-chip { position: absolute; left: 0; top: 4px; width: 36px; height: 36px; border: 4px solid var(--tinta); background: var(--apoyo1); }
    .qs-chip.color { opacity: 0; }
    .qs-tx { position: absolute; left: 50px; top: 0; height: 44px; line-height: 44px; font: 700 30px "Plex", monospace; white-space: nowrap; text-transform: uppercase; }
    .qs-tx.gris { color: var(--gris-osc); }
    .qs-tx.nuevo { opacity: 0; }
    .qs-cosas { position: absolute; left: 50px; top: 50px; width: ${LEY.w - 50}px; height: 88px; transform-origin: 0 0; }
    .qs-cosa { position: absolute; bottom: 0; display: flex; flex-direction: column; align-items: center; gap: 2px; font: 700 17px "Plex", monospace; white-space: nowrap; opacity: 0; }
    .qs-cosa .ic { display: flex; align-items: flex-end; }
    .qs-cosa .et { padding: 6px 10px; border: 3px solid var(--tinta); background: var(--papel); font: 700 22px "Plex", monospace; }
    .qs-duda { opacity: 0; font-size: 72px; padding: 2px 20px 8px; }
    .qs-sello { position: absolute; left: 60px; top: 170px; padding: 14px 30px 18px; border: 10px solid var(--apoyo2); color: var(--apoyo2); background: var(--papel);
      font: 700 58px "Pixel", monospace; line-height: 1.1; text-align: center; white-space: nowrap; opacity: 0; box-shadow: 10px 10px 0 rgba(var(--tinta-rgb), 0.35); }
    #qs-fuente span { display: none; }
  `;
  document.head.appendChild(css);

  // ---------- la ventana
  const capa = document.createElement("div"); capa.id = "qs-capa"; capa.setAttribute("data-layout-allow-overflow", "");
  const icoTit = '<svg width="44" height="40" viewBox="0 0 44 40"><ellipse cx="22" cy="24" rx="19" ry="12" fill="var(--gris-osc)" stroke="var(--tinta)" stroke-width="2.5"/>' +
    '<ellipse cx="22" cy="18" rx="19" ry="12" fill="var(--apoyo1)" stroke="var(--tinta)" stroke-width="2.5"/><path d="M22 18 L22 6 A19 12 0 0 1 40 21 Z" fill="var(--acento)" stroke="var(--tinta)" stroke-width="2.5"/></svg>';
  capa.innerHTML =
    '<div class="w95" id="qs-win" data-layout-allow-overlap><div class="w95-tit">' + icoTit + '<span>Reparto.xls</span><span class="w95-btns"><i>_</i><i>□</i><i>×</i></span></div>' +
    '<div class="w95-cuerpo" id="qs-cuerpo"><div id="qs-todo"></div><svg id="qs-svg" width="452" height="470" viewBox="0 0 452 470"></svg><div id="qs-ley"></div>' +
    '<div class="fuente95" id="qs-fuente"></div></div></div>';
  document.getElementById("root").appendChild(capa);
  const win = capa.querySelector("#qs-win"), cuerpo = capa.querySelector("#qs-cuerpo"), svg = capa.querySelector("#qs-svg");
  if (Q.todo) capa.querySelector("#qs-todo").textContent = Q.todo + " = 100 %"; else capa.querySelector("#qs-todo").style.display = "none";

  // ---------- geometría de la tarta 3D (como la de «Propiedades de disco» de Windows 98)
  const ang = (pc) => -Math.PI / 2 + (2 * Math.PI * pc) / 100;
  const P = (th, k, dy) => [CX + RX * (k || 1) * Math.cos(th), CY + RY * (k || 1) * Math.sin(th) + (dy || 0)];
  const f = (p) => p[0].toFixed(1) + " " + p[1].toFixed(1);
  const tapa = (a, b) => "M" + f([CX, CY]) + " L" + f(P(a)) + " A" + RX + " " + RY + " 0 " + (b - a > Math.PI ? 1 : 0) + " 1 " + f(P(b)) + " Z";
  const pared = (a, b) => {
    const s = Math.max(a, 0), e = Math.min(b, Math.PI);
    if (e - s < 1e-4) return null;
    return "M" + f(P(s)) + " A" + RX + " " + RY + " 0 0 1 " + f(P(e)) + " L" + f(P(e, 1, PROF)) + " A" + RX + " " + RY + " 0 0 0 " + f(P(s, 1, PROF)) + " Z";
  };
  const anillo = (a, b, k0, k1) => "M" + f(P(a, k0)) + " A" + RX * k0 + " " + RY * k0 + " 0 " + (b - a > Math.PI ? 1 : 0) + " 1 " + f(P(b, k0)) +
    " L" + f(P(b, k1)) + " A" + RX * k1 + " " + RY * k1 + " 0 " + (b - a > Math.PI ? 1 : 0) + " 0 " + f(P(a, k1)) + " Z";
  const el = (tag, at, padre) => { const e = document.createElementNS(NS, tag); Object.keys(at).forEach((k) => e.setAttribute(k, at[k])); (padre || svg).appendChild(e); return e; };
  const OSC = "fill: rgba(var(--tinta-rgb), 0.32)";
  // la base: todo en gris (la parte de delante con su canto)
  const defs = el("defs", {});
  el("path", { d: pared(0, Math.PI), style: "fill: var(--apoyo1)" });
  el("path", { d: pared(0, Math.PI), style: OSC + "; stroke: var(--tinta); stroke-width: 4px; stroke-linejoin: round" });
  el("ellipse", { cx: CX, cy: CY, rx: RX, ry: RY, style: "fill: var(--apoyo1); stroke: var(--tinta); stroke-width: 4px" });
  // cada tramo: su porción a color (en 8 pasos, que se encienden uno a uno), su cifra y, si es un tramo «50-60», la franja rayada
  let acum = 0;
  const G = T.map((t, j) => {
    const col = "var(" + COLORES[j % COLORES.length] + ")";
    const a0 = ang(acum), a1 = ang(acum + t.a), a2 = ang(Math.min(100, acum + t.b));
    acum += t.a;
    const g = el("g", { opacity: 0 });
    const pasos = [];
    for (let k = 1; k <= 8; k++) {
      const gk = el("g", { opacity: k === 8 ? 1 : 0 }, g), b = a0 + ((a1 - a0) * k) / 8;
      const pd = pared(a0, b);
      if (pd) { el("path", { d: pd, style: "fill: " + col }, gk); el("path", { d: pd, style: OSC + "; stroke: var(--tinta); stroke-width: 4px; stroke-linejoin: round" }, gk); }
      el("path", { d: tapa(a0, b), style: "fill: " + col + "; stroke: var(--tinta); stroke-width: 4px; stroke-linejoin: round" }, gk);
      pasos.push(gk);
    }
    let banda = null;
    if (t.b > t.a) {
      const pat = el("pattern", { id: "qs-raya" + j, width: 14, height: 14, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, defs);
      el("rect", { width: 7, height: 14, style: "fill: " + col }, pat);
      banda = el("path", { d: anillo(a1, a2, 1.04, 1.17), opacity: 0, style: "fill: url(#qs-raya" + j + "); stroke: var(--tinta); stroke-width: 3px; stroke-linejoin: round" });
    }
    const mid = (a0 + a1) / 2, grande = t.a >= 14, k = grande ? 0.6 : 0.78;
    let [lx, ly] = P(mid, k);
    // la cifra no se sale de la tarta: «50-60 %» es ancha y, en una porción del borde, se va hacia dentro
    const lfs = grande ? (t.pc.length > 5 ? 38 : 48) : 30, lw = 0.62 * lfs * t.pc.length;
    lx = Math.max(CX - RX * 0.8 + lw / 2, Math.min(CX + RX * 0.8 - lw / 2, lx));   // 003 v4: 0,8 (con 0,9 «50-60 %» se cortaba en la esquina)
    const lab = el("text", { x: lx.toFixed(1), y: (ly + (grande ? 15 : 10)).toFixed(1), "text-anchor": "middle", opacity: 0,
      style: 'font: 700 ' + lfs + 'px "Plex", monospace; fill: var(--papel); stroke: var(--tinta); stroke-width: ' + (grande ? 10 : 7) + 'px; stroke-linejoin: round; paint-order: stroke' }, g);
    lab.textContent = t.pc;
    return { g, pasos, banda, lab, col, centro: P(mid, 0.55), mid };
  });
  // la cifra de cada tramo va por encima de todas las porciones
  G.forEach((x) => svg.appendChild(x.lab));

  // ---------- la leyenda: una fila por tramo (gris con «? %» hasta que se rellena)
  const ley = capa.querySelector("#qs-ley");
  const filaH = Math.min(150, LEY.h / Math.max(1, T.length));
  const quita = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]/g, "");
  const ICO_H = 64;
  const dibujo = (n) => {
    let s = null;
    if (window.PIXART && PIXART.lista.includes(n)) { const h = +/height="([\d.]+)"/.exec(PIXART(n, 1))[1]; s = PIXART(n, ICO_H / h); }
    else if (window.PIX && PIX.lista.includes(n)) { const h = +/height="([\d.]+)"/.exec(PIX(n, 1))[1]; s = PIX(n, ICO_H / h); }
    if (s) return { html: s, w: +/width="([\d.]+)"/.exec(s)[1] };
    return { html: '<span class="et">' + n.toUpperCase() + "</span>", w: 0.62 * 22 * n.length + 26 };
  };
  const L = T.map((t, j) => {
    const fila = document.createElement("div"); fila.className = "qs-fila"; fila.style.top = LEY.y + j * filaH + "px"; fila.style.height = filaH + "px";
    const txt = t.pc + " " + t.nombre;
    const fs = (s) => Math.max(14, Math.min(30, Math.floor((LEY.w - 56) / (0.62 * s.length))));
    fila.innerHTML = '<div class="qs-chip"></div><div class="qs-chip color" style="background:' + G[j].col + '"></div>' +
      '<div class="qs-tx gris">? %</div><div class="qs-tx real" style="font-size:' + fs(txt) + 'px"><span>' + txt + "</span></div><div class=\"qs-cosas\"></div>";
    ley.appendChild(fila);
    // los dibujos (los del tramo y los que se añaden después), en fila; si no caben, la fila entera se encoge
    const cont = fila.querySelector(".qs-cosas"), todas = t.cosas.concat(t.extra || []);
    let x = 0; const cosas = [];
    todas.forEach(([n, cap]) => {
      const d = dibujo(n), wcap = cap ? 0.62 * 17 * cap.length : 0, w = Math.max(d.w, wcap);
      const c = document.createElement("div"); c.className = "qs-cosa"; c.style.left = x + "px"; c.style.width = w + "px";
      c.innerHTML = '<span class="ic">' + d.html + "</span>" + (cap ? "<span>" + cap + "</span>" : "");
      cont.appendChild(c); cosas.push({ el: c, n, cap, cx: x + w / 2 }); x += w + 14;
    });
    const ancho = Math.max(1, x - 14), altoMax = Math.max(30, filaH - 54);
    const sc = Math.min(1, (LEY.w - 50) / ancho, altoMax / 88);
    cont.style.transform = "scale(" + sc.toFixed(3) + ")";
    return { fila, cosas, sc, gris: fila.querySelector(".qs-tx.gris"), real: fila.querySelector(".qs-tx.real"), chip: fila.querySelector(".qs-chip.color"), usadas: 0 };
  });
  // la fuente, en la barra de abajo de la ventana (la última que se ha dicho)
  const fuentes = [], fuenteEl = capa.querySelector("#qs-fuente");
  T.forEach((t) => { if (t.fuente && !fuentes.includes(t.fuente)) fuentes.push(t.fuente); });
  Q.marcas.forEach((m) => { if (m.fuente && !fuentes.includes(m.fuente)) fuentes.push(m.fuente); });
  const fuenteSpans = fuentes.map((txt) => { const s = document.createElement("span"); s.textContent = txt; fuenteEl.appendChild(s); return s; });
  if (!fuentes.length) fuenteEl.style.display = "none";
  let fuenteAct = -1;
  const ponFuente = (txt, t) => {
    const i = fuentes.indexOf(txt); if (i < 0 || i === fuenteAct) return;
    if (fuenteAct >= 0) tl.set(fuenteSpans[fuenteAct], { display: "none" }, t);
    tl.set(fuenteSpans[i], { display: "inline" }, t); fuenteAct = i;
  };
  // el interrogante (QUESITO: mira N ?)
  const duda = document.createElement("div"); duda.className = "pildora alarma qs-duda"; duda.textContent = "?"; cuerpo.appendChild(duda);

  // capa a propósito por encima de las escenas: cada texto suyo lleva su permiso de solaparse (HyperFrames no lo hereda)
  win.setAttribute("data-layout-allow-occlusion", "");
  capa.querySelectorAll("*").forEach((e) => { if ([...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) e.setAttribute("data-layout-allow-overlap", ""); });

  const A = ANIM95(tl);
  const teclea = (e, t) => { A.escribe(e, t, 46); e.querySelectorAll("span").forEach((c) => c.setAttribute("data-layout-allow-overlap", "")); };
  gsap.set(win, { x: 0, y: 0, scale: 1, opacity: 0, transformOrigin: "0 0" });
  gsap.set(capa, { opacity: 1 });

  // ---------- los pasos, en el orden del guion
  const M = Q.marcas.slice().sort((a, b) => a.s - b.s);
  let estado = "oculto";
  const cambios = [[0, "oculto"]];
  const llenos = [], apagados = new Set();
  const zoom = document.createElement("div"); zoom.className = "zoom95"; capa.appendChild(zoom);
  const rect = (st) => [WIN.x + st.x, WIN.y + st.y, st.width * st.scale, st.height * st.scale];
  function abre(t, st) {
    const [x, y, w, h] = rect(st), d = 0.24;
    tl.set(win, st, t); tl.set(cuerpo, st === DOCK ? CUERPO_DOCK : CUERPO_BIG, t);
    tl.fromTo(zoom, { left: 520, top: 1860, width: 40, height: 30 }, { left: x, top: y, width: w, height: h, duration: d, ease: "steps(6)", immediateRender: false }, t);
    tl.set(zoom, { opacity: 1 }, t); tl.set(zoom, { opacity: 0 }, t + d);
    tl.set(win, { opacity: 1 }, t + d - 0.01);
    return t + d;
  }
  function crece(t) {
    t = cl(t);
    if (estado === "grande") return t;
    let listo;
    if (estado === "oculto") listo = abre(t, BIG);
    else {
      tl.fromTo(win, DOCK, Object.assign({}, BIG, { duration: 0.28, ease: "steps(6)", immediateRender: false }), t);
      tl.fromTo(cuerpo, CUERPO_DOCK, Object.assign({}, CUERPO_BIG, { duration: 0.28, ease: "steps(6)", immediateRender: false }), t);
      listo = t + 0.28;
    }
    estado = "grande"; cambios.push([t, estado]);
    return listo;
  }
  // «lo ya repartido, con su color apagado» mientras se explica otro tramo; en la esquina, todo encendido
  const partes = (j) => [G[j].g, G[j].lab, G[j].banda, L[j].fila].filter(Boolean);
  function enciende(t) { apagados.forEach((j) => partes(j).forEach((x) => tl.set(x, { opacity: 1 }, t))); apagados.clear(); }
  function apaga(menos, t) {
    llenos.forEach((j) => { if (j !== menos && !apagados.has(j)) { partes(j).forEach((x) => tl.set(x, { opacity: 0.4 }, t)); apagados.add(j); } });
    if (apagados.has(menos)) { partes(menos).forEach((x) => tl.set(x, { opacity: 1 }, t)); apagados.delete(menos); }
  }
  function encoge(t) {
    t = cl(t);
    if (estado === "esquina") return;
    if (estado === "oculto") abre(t, DOCK);
    else {
      tl.fromTo(win, BIG, Object.assign({}, DOCK, { duration: 0.3, ease: "steps(6)", immediateRender: false }), t);
      tl.fromTo(cuerpo, CUERPO_BIG, Object.assign({}, CUERPO_DOCK, { duration: 0.3, ease: "steps(6)", immediateRender: false }), t);
    }
    enciende(t);
    estado = "esquina"; cambios.push([t, estado]);
  }
  // cuándo sale cada dibujo: con su palabra (el rótulo o el nombre), y si no se dice, uno detrás de otro
  function tiempos(m, items, t0) {
    const pal = R.palabras.slice(m.i0, m.i1 + 1);
    let prev = t0, out = [];
    items.forEach((c, k) => {
      let t = null;
      for (const key of [c.cap, c.n].filter(Boolean).map(quita)) {
        if (key.length < 3) continue;
        const p = pal.find((w) => w.s >= t0 - 0.05 && (quita(w.t) === key || (key.length >= 4 && quita(w.t).startsWith(key))));
        if (p) { t = p.s - 0.05; break; }
      }
      if (t == null) t = t0 + 0.4 + k * 0.3;
      t = Math.max(prev + 0.12, t);
      t = Math.min(t, Math.max(prev + 0.12, m.e - 0.12));
      out.push(t); prev = t;
    });
    return out;
  }
  // los dibujos salen de su porción y vuelan a su fila de la leyenda
  function salen(j, items, ts) {
    const [cx, cy] = G[j].centro, fila = L[j];
    const top = LEY.y + j * filaH + 50 + 44 * fila.sc;
    items.forEach((c, k) => {
      const dx = (cx - (LEY.x + 50 + c.cx * fila.sc)) / fila.sc, dy = (cy + SVG_TOP - top) / fila.sc;
      // desde opacidad 0: si se salta hacia atrás, el dibujo vuelve a estar escondido
      tl.fromTo(c.el, { x: dx, y: dy, scale: 1.7 / fila.sc, opacity: 0 }, { x: 0, y: 0, scale: 1, opacity: 1, duration: 0.34, ease: "back.out(1.4)", immediateRender: false }, cl(ts[k]));
    });
  }
  function ancla(m, porDefecto) { return m.ancla != null && R.palabras[m.ancla] ? R.palabras[m.ancla].s - 0.05 : porDefecto; }

  M.forEach((m, i) => {
    const sig = M[i + 1];
    if (m.tipo === "esquina") { encoge(m.s + 0.03); return; }
    // 003 (QA 4-nov): con @palabra (m.espera) crece justo antes de esa palabra y deja ver antes la escena de detrás
    const listo = crece(m.espera ? Math.max(m.s + 0.03, ancla(m, m.s) - 0.4) : m.s + 0.03);
    if (m.tipo === "llena") {
      const j = m.tramo, g = G[j], fila = L[j];
      if (!llenos.includes(j)) {
        const tf = cl(Math.max(listo + 0.08, ancla(m, m.vs + 0.25)));
        apaga(j, tf);
        tl.set(g.g, { opacity: 1 }, tf);
        g.pasos.forEach((p, k) => { if (k < 7) { tl.set(p, { opacity: 0 }, 0.001); tl.set(p, { opacity: 1 }, tf + k * 0.045); tl.set(p, { opacity: 0 }, tf + (k + 1) * 0.045); } });
        tl.set(g.pasos[7], { opacity: 0 }, 0.001); tl.set(g.pasos[7], { opacity: 1 }, tf + 7 * 0.045);
        tl.fromTo(g.g, { y: 0 }, { y: -12, duration: 0.08, yoyo: true, repeat: 3, ease: "steps(1)", immediateRender: false }, tf + 0.4);
        tl.fromTo(g.lab, { opacity: 0 }, { opacity: 1, duration: 0.01, immediateRender: false }, tf + 0.38);
        tl.fromTo(g.lab, { scale: 1.6 }, { scale: 1, duration: 0.16, ease: "steps(4)", svgOrigin: g.lab.getAttribute("x") + " " + g.lab.getAttribute("y"), immediateRender: false }, tf + 0.38);
        if (g.banda) tl.fromTo(g.banda, { opacity: 0 }, { opacity: 1, duration: 0.2, ease: "steps(4)", immediateRender: false }, tf + 0.5);
        // la leyenda: el color, la cifra y el nombre (se teclean)
        tl.set(fila.chip, { opacity: 1 }, tf); tl.set(fila.gris, { opacity: 0 }, tf);
        teclea(fila.real.querySelector("span"), tf + 0.05);
        const items = fila.cosas.slice(0, T[j].cosas.length);
        salen(j, items, tiempos(m, items, tf + 0.25));
        fila.usadas = items.length;
        if (T[j].fuente) ponFuente(T[j].fuente, tf);
        llenos.push(j);
      }
    } else if (m.tipo === "mira") {
      const j = m.tramo, tm = cl(listo + 0.08);
      apaga(j, tm);
      tl.fromTo(G[j].g, { y: 0 }, { y: -14, duration: 0.09, yoyo: true, repeat: 5, ease: "steps(1)", immediateRender: false }, tm);
      if (m.duda) {
        const [cx, cy] = G[j].centro;
        gsap.set(duda, { left: cx - 38, top: cy + SVG_TOP - 150 });   // encima de su porción, sin tapar su cifra
        const td = cl(Math.max(tm, ancla(m, tm)));
        A.salta(duda, td, -6);
        tl.set(duda, { opacity: 0 }, cl(m.e));
      }
    } else if (m.tipo === "anade") {
      const j = m.tramo, fila = L[j], ta = cl(Math.max(listo + 0.08, ancla(m, m.vs + 0.2)));
      apaga(j, ta);
      const items = fila.cosas.slice(fila.usadas, fila.usadas + (m.cosas || []).length);
      salen(j, items, tiempos(m, items, ta));
      fila.usadas += items.length;
      if (m.nombre) {
        const nuevo = document.createElement("div"); nuevo.className = "qs-tx nuevo";
        const txt = T[j].pc + " " + m.nombre; nuevo.style.fontSize = Math.max(14, Math.min(30, Math.floor((LEY.w - 56) / (0.62 * txt.length)))) + "px";
        nuevo.innerHTML = "<span data-layout-allow-overlap>" + txt + "</span>"; fila.fila.appendChild(nuevo);
        const tn = cl(ta + 0.5);
        tl.set(fila.real, { opacity: 0 }, tn); tl.set(nuevo, { opacity: 1 }, tn);
        teclea(nuevo.querySelector("span"), tn);
      }
    } else if (m.tipo === "parte") {
      // «parte N P % nombre» (004 v4, 4-nov-2026): una parte rayada dentro del tramo, de su principio al p % del todo, con la raya roja
      // en el p % y su rótulo dentro («ALQUILER» / «MÁX. 30 %»); la cifra del tramo baja al trozo que queda
      const j = m.tramo, g = G[j], tp = cl(listo + 0.08);
      apaga(j, tp);
      let ini = 0; for (let k = 0; k < j; k++) ini += T[k].a;
      const b0 = ang(ini), bfin = ang(ini + T[j].a), b1 = ang(Math.min(ini + T[j].a, ini + m.p));
      const pid = "qs-parte" + i;
      const pat = el("pattern", { id: pid, width: 18, height: 18, patternUnits: "userSpaceOnUse", patternTransform: "rotate(-45)" }, defs);
      el("rect", { width: 8, height: 18, style: "fill: var(--papel); fill-opacity: 0.55" }, pat);
      const gp = el("g", { opacity: 0 }, g.g);
      const pd = pared(b0, b1); if (pd) el("path", { d: pd, style: "fill: url(#" + pid + ")" }, gp);
      el("path", { d: tapa(b0, b1), style: "fill: url(#" + pid + "); stroke: var(--tinta); stroke-width: 4px; stroke-linejoin: round" }, gp);
      const dr = "M" + f([CX, CY]) + " L" + f(P(b1, 1.1)) + (b1 > 0 && b1 < Math.PI ? " M" + f(P(b1)) + " L" + f(P(b1, 1, PROF)) : "");
      const raya = el("g", { opacity: 0 }, g.g);
      el("path", { d: dr, style: "fill: none; stroke: var(--tinta); stroke-width: 18px; stroke-linecap: round" }, raya);
      el("path", { d: dr, style: "fill: none; stroke: var(--apoyo2); stroke-width: 10px; stroke-linecap: round" }, raya);
      const [tx, ty] = P((b0 + b1) / 2, 0.62);
      const rot = el("text", { x: tx.toFixed(1), y: (ty - 8).toFixed(1), "text-anchor": "middle", opacity: 0, "data-layout-allow-overlap": "",
        style: 'font: 700 30px "Plex", monospace; fill: var(--papel); stroke: var(--tinta); stroke-width: 8px; stroke-linejoin: round; paint-order: stroke' }, g.g);
      [m.nombre.toUpperCase(), "MÁX. " + m.pc].forEach((linea, k) => { const sp = el("tspan", { x: tx.toFixed(1), dy: k ? "34" : "0", "data-layout-allow-overlap": "" }, rot); sp.textContent = linea; });
      // cuándo: la parte rayada con el nombre («alquiler»), la raya roja con la cifra («treinta»)
      const clave = quita(m.nombre.split(/\s+/)[0] || "");
      const pn = clave.length >= 4 ? R.palabras.slice(m.i0, m.i1 + 1).find((w) => quita(w.t).startsWith(clave)) : null;
      const th = cl(Math.max(tp + 0.05, pn ? pn.s - 0.05 : m.vs + 0.2));
      tl.fromTo(gp, { opacity: 0 }, { opacity: 1, duration: 0.2, ease: "steps(4)", immediateRender: false }, th);
      tl.fromTo(rot, { opacity: 0 }, { opacity: 1, duration: 0.01, immediateRender: false }, th + 0.15);
      const [lx, ly] = P((b1 + bfin) / 2, 0.6);
      tl.set(g.lab, { attr: { x: lx.toFixed(1), y: (ly + 15).toFixed(1) } }, th);
      const tr = cl(Math.max(th + 0.35, ancla(m, th + 0.6)));
      tl.fromTo(raya, { opacity: 0 }, { keyframes: [{ opacity: 1 }, { opacity: 0.2 }, { opacity: 1 }, { opacity: 0.2 }, { opacity: 1 }], duration: 0.4, ease: "steps(5)", immediateRender: false }, tr);
    } else if (m.tipo === "sello") {
      // «sello TEXTO» (004 v4, 4-nov-2026): todo encendido y un sello rojo que cae encima; se va cuando la ventana se encoge
      const ts = cl(Math.max(listo + 0.1, ancla(m, m.vs + 0.3)));
      enciende(ts);
      const se = document.createElement("div"); se.className = "qs-sello"; se.setAttribute("data-layout-allow-overlap", "");
      se.innerHTML = m.texto.replace(/,\s*/, ",<br>"); cuerpo.appendChild(se);
      tl.fromTo(se, { scale: 2.6, opacity: 0, rotation: -14 }, { scale: 1, opacity: 1, rotation: -6, duration: 0.18, ease: "power4.in", transformOrigin: "50% 50%", immediateRender: false }, ts);
      tl.fromTo(svg, { x: 0 }, { keyframes: [{ x: -10 }, { x: 10 }, { x: -6 }, { x: 0 }], duration: 0.24, ease: "steps(4)", immediateRender: false }, ts + 0.18);
      tl.set(se, { opacity: 0 }, cl(m.e));
    }
    if (m.fuente) ponFuente(m.fuente, cl(listo));
    // sin marca en la fila siguiente: a la esquina en cuanto empieza
    if (!sig || Math.abs(sig.s - m.e) > 0.01) encoge(m.e + 0.02);
  });

  // ---------- en las filas con los dos en plano (los piques), en la esquina y atenuada
  const estadoEn = (t) => { let e = "oculto"; cambios.forEach(([tt, ee]) => { if (tt <= t) e = ee; }); return e; };
  const dos = [];
  (R.planos || []).forEach(([s, e, plano]) => {
    if (plano !== "XB") return;
    if (dos.length && Math.abs(dos[dos.length - 1][1] - s) < 0.01) dos[dos.length - 1][1] = e; else dos.push([s, e]);
  });
  dos.forEach(([s, e]) => {
    if (estadoEn(s + 0.06) !== "esquina" || cambios.some(([t]) => t > s + 0.06 && t < e)) return;
    tl.fromTo(capa, { opacity: 1 }, { opacity: 0.85, duration: 0.15, ease: "steps(3)", immediateRender: false }, cl(s + 0.06));
    if (e < R.duracion - 0.05) tl.fromTo(capa, { opacity: 0.85 }, { opacity: 1, duration: 0.15, ease: "steps(3)", immediateRender: false }, cl(e));
  });
})();
