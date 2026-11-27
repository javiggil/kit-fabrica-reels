/*
 * FONDO «prado-win98»: el escritorio de los 90 a pantalla completa (prado verde bajo cielo azul con nubes, dibujado aquí
 * en SVG: nada de fotos), con paralaje por capas para los barridos de cámara. Es el del estilo v2 (1-nov-2026).
 * Parámetros en fondo.json (los lee construir.py y los deja en window.FONDO); sin ellos sale igual que siempre.
 *
 *   const mueve = window.FONDO_MONTA(elemento, window.FONDO)   // dibuja dentro de #fondo
 *   mueve(cx, t)   // cx = cuánto se ha ido la cámara en x (px), t = segundos; es una función pura (seek-safe)
 * Lo usan motor/index.plantilla.html (vídeo) y miniaturas/plantilla/portada.html (portada, quieto).
 */
(function () {
  const DEF = {
    fondo: "#2f7fe0",
    cielo: ["#0f4fb8 0%", "#2a74da 26%", "#5aa2ea 48%", "#a9d4f6 64%", "#dcefff 74%"],
    sol: true,
    nubes: [[180, 330, 1.0], [760, 520, 0.7], [1180, 290, 1.25], [1640, 610, 0.8], [1960, 410, 0.95]],
    lejos: { y: 1060, colores: ["#8cc46e", "#5f9e4c", "#3f7a35"] },
    colina: { y: 1190, colores: ["#a6e05a", "#7cc843", "#4ea42c", "#2b7a1d"], hierba: "#2f7d22", luz: "#e9ff9a" },
    prado: { y: 1560, colores: ["#5db535", "#3f962a", "#22631a"], hierba: "#1d5a15" },
    paralaje: { nubes: 0.12, viento: 9, lejos: 0.3, colina: 0.55, prado: 0.85 },
  };
  const mezcla = (a, b) => { const o = Object.assign({}, a); for (const k in b || {}) o[k] = b[k] && typeof b[k] === "object" && !Array.isArray(b[k]) ? Object.assign({}, a[k], b[k]) : b[k]; return o; };
  window.FONDO_MONTA = function (fondoEl, opciones) {
    const F = mezcla(DEF, opciones || {});
    const PERIODO = 2160;
    fondoEl.style.background = F.fondo;
    fondoEl.innerHTML = '<div id="cielo" style="position:absolute;left:0;top:0;width:1080px;height:1920px;background:linear-gradient(180deg, ' + F.cielo.join(", ") + ')"></div>' +
      (F.sol ? '<div id="sol" data-layout-allow-overflow style="position:absolute;left:-220px;top:-260px;width:900px;height:900px;border-radius:50%;background:radial-gradient(circle, rgba(255, 255, 240, 0.55) 0%, rgba(255, 255, 240, 0.18) 38%, rgba(255, 255, 240, 0) 70%)"></div>' : "");
    function onda(base, ondas) {
      let d = "M0 1920 ";
      for (let x = 0; x <= 2 * PERIODO; x += 18) {
        let y = base; ondas.forEach(([a, k, f]) => { y += a * Math.sin(2 * Math.PI * k * x / PERIODO + f); });
        d += "L" + x + " " + y.toFixed(1) + " ";
      }
      return d + "L" + 2 * PERIODO + " 1920 Z";
    }
    function capa(id, interior) {
      const d = document.createElement("div"); d.className = "capa"; d.id = id; d.setAttribute("data-layout-allow-overflow", "");
      d.style.position = "absolute"; d.style.left = "0"; d.style.top = "0";
      d.innerHTML = '<svg width="' + 2 * PERIODO + '" height="1920" viewBox="0 0 ' + 2 * PERIODO + ' 1920">' + interior + "</svg>";
      fondoEl.appendChild(d); return d;
    }
    // nubes esponjosas: bolas blancas con la base un poco azulada, desenfoque suave
    let nubes = '<defs><filter id="nb" x="-20%" y="-40%" width="140%" height="180%"><feGaussianBlur stdDeviation="5"/></filter>' +
      '<linearGradient id="ng" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="0.7" stop-color="#f4f8ff"/><stop offset="1" stop-color="#c9daf2"/></linearGradient></defs>';
    [0, PERIODO].forEach((dx) => F.nubes.forEach(([x, y, k]) => {
      nubes += '<g transform="translate(' + (x + dx) + " " + y + ") scale(" + k + ')" filter="url(#nb)" fill="url(#ng)">' +
        '<ellipse cx="0" cy="40" rx="190" ry="46"/><circle cx="-90" cy="10" r="62"/><circle cx="-10" cy="-30" r="86"/><circle cx="90" cy="0" r="70"/><circle cx="160" cy="28" r="44"/><circle cx="-160" cy="34" r="40"/></g>';
    }));
    const L = F.lejos, C = F.colina, P = F.prado;
    const cNubes = capa("nubes", nubes);
    const cLejos = capa("lejos", '<defs><linearGradient id="gl" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="' + L.colores[0] + '"/><stop offset="0.25" stop-color="' + L.colores[1] + '"/><stop offset="1" stop-color="' + L.colores[2] + '"/></linearGradient></defs>' +
      '<path d="' + onda(L.y, [[46, 2, 0.4], [24, 5, 1.3], [10, 9, 2.2]]) + '" fill="url(#gl)"/>');
    const cColina = capa("colina", '<defs><linearGradient id="gc" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="' + C.colores[0] + '"/><stop offset="0.12" stop-color="' + C.colores[1] + '"/><stop offset="0.4" stop-color="' + C.colores[2] + '"/><stop offset="1" stop-color="' + C.colores[3] + '"/></linearGradient>' +
      '<filter id="lb"><feGaussianBlur stdDeviation="28"/></filter><pattern id="hb" width="26" height="22" patternUnits="userSpaceOnUse"><path d="M4 22 L7 12 M13 22 L15 14 M21 22 L19 11" stroke="' + C.hierba + '" stroke-width="2.4" opacity="0.32"/></pattern></defs>' +
      '<path d="' + onda(C.y, [[95, 1, 0.9], [38, 3, 2.0], [12, 7, 0.4]]) + '" fill="url(#gc)"/>' +
      '<path d="' + onda(C.y, [[95, 1, 0.9], [38, 3, 2.0], [12, 7, 0.4]]) + '" fill="url(#hb)"/>' +
      '<g filter="url(#lb)" opacity="0.5"><ellipse cx="420" cy="' + (C.y - 40) + '" rx="380" ry="60" fill="' + C.luz + '"/><ellipse cx="2580" cy="' + (C.y - 40) + '" rx="380" ry="60" fill="' + C.luz + '"/><ellipse cx="1500" cy="' + (C.y + 40) + '" rx="300" ry="50" fill="' + C.luz + '"/><ellipse cx="3660" cy="' + (C.y + 40) + '" rx="300" ry="50" fill="' + C.luz + '"/></g>');
    const cPrado = capa("prado", '<defs><linearGradient id="gp" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="' + P.colores[0] + '"/><stop offset="0.3" stop-color="' + P.colores[1] + '"/><stop offset="1" stop-color="' + P.colores[2] + '"/></linearGradient>' +
      '<pattern id="hp" width="34" height="30" patternUnits="userSpaceOnUse"><path d="M5 30 L9 15 M17 30 L18 18 M27 30 L24 13" stroke="' + P.hierba + '" stroke-width="3" opacity="0.35"/></pattern></defs>' +
      '<path d="' + onda(P.y, [[44, 2, 2.5], [18, 5, 0.2]]) + '" fill="url(#gp)"/><path d="' + onda(P.y, [[44, 2, 2.5], [18, 5, 0.2]]) + '" fill="url(#hp)"/>');
    const modP = (v) => ((v % PERIODO) + PERIODO) % PERIODO, K = F.paralaje;
    const mueve = (cx, t) => {
      cNubes.style.transform = "translateX(" + (-modP(cx * K.nubes + t * K.viento)).toFixed(1) + "px)";
      cLejos.style.transform = "translateX(" + (-modP(cx * K.lejos)).toFixed(1) + "px)";
      cColina.style.transform = "translateX(" + (-modP(cx * K.colina)).toFixed(1) + "px)";
      cPrado.style.transform = "translateX(" + (-modP(cx * K.prado)).toFixed(1) + "px)";
    };
    mueve(0, 0);
    return mueve;
  };
})();
