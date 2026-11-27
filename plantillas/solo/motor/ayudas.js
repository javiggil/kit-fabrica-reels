/* AYUDAS PARA LAS ESCENAS (motor fijo, no se toca entre reels)
   Cada escena pide sus tiempos a la voz en vez de llevarlos escritos:
     const E = ESC("escena-movil");      // el id de la escena en escenas-plan.json
     E.dur                               // duracion de la escena
     E.t("cero")                         // inicio (segundos locales a la escena) de la palabra "cero"; falla en voz alta si no se dice
     E.fin("cero")                       // final de esa palabra
     E.t("segundos", 1)                  // la segunda vez que se dice
     E.ancla("cero", 0.5)                // como E.t, pero si la palabra no se dice en la escena devuelve 0.5 * duracion (no falla)
     E.anclaFin("cero", 0.6)             // lo mismo con el final de la palabra
     E.tiene("rutina")                   // true si esa palabra se dice en la escena
     E.i("cero")                         // indice global de la palabra en window.REEL.palabras
     E.filas[0].ls / .le                 // inicio / fin de cada fila del guion dentro de la escena
     E.filas[0].vs / .ve                 // donde empieza / acaba de verdad la voz de esa fila
     E.n                                 // 1 si es la primera vez que sale esta escena en el reel, 2 si es la segunda...
   Las escenas de ejemplo usan E.ancla: enganchan el golpe a una palabra y, si tu guion no la dice,
   caen en una fraccion de la escena. Para engancharlas a TU palabra, cambia la palabra en la linea E.ancla de la escena.
   Colores: PAL.tinta, PAL.acento... (los de config.json) y A("tinta", 0.2) = ese color con transparencia 0.2.
   En CSS de las escenas: var(--fondo) var(--papel) var(--tinta) var(--acento) var(--apoyo1) var(--apoyo2) var(--apoyo3)
   y rgba(var(--tinta-rgb), 0.2) para transparencias. Nunca un codigo de color escrito a mano. */
(function () {
  const quita = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]/g, "");
  const PAL = (window.REEL && window.REEL.paleta) || {};
  window.PAL = PAL;
  window.A = function (nombre, alfa) {
    const h = (PAL[nombre] || "#000000").replace("#", "");
    return "rgba(" + parseInt(h.slice(0, 2), 16) + "," + parseInt(h.slice(2, 4), 16) + "," + parseInt(h.slice(4, 6), 16) + "," + alfa + ")";
  };
  window.ESC = function (id) {
    const R = window.REEL;
    const E = R.escenas.find((e) => e.id === id);
    if (!E) throw new Error("ESC: no hay datos para la escena " + id);
    const filas = E.filas.map((f) => ({ n: f.n, i0: f.i0, i1: f.i1, ls: f.s - E.s, le: f.e - E.s, vs: f.vs - E.s, ve: f.ve - E.s }));
    const palabras = R.palabras.slice(E.filas[0].i0, E.filas[E.filas.length - 1].i1 + 1).map((p) => ({ i: p.i, t: p.t, k: quita(p.t), ls: p.s - E.s, le: p.e - E.s }));
    const dur = E.e - E.s;
    function busca(txt, n) {
      const k = quita(txt); let c = 0;
      for (const p of palabras) if (p.k === k) { if (c === (n || 0)) return p; c++; }
      throw new Error("ESC(" + id + "): la palabra '" + txt + "' (" + (n || 0) + ") no se dice en esta escena");
    }
    const tiene = (txt) => palabras.some((p) => p.k === quita(txt));
    return {
      id, n: E.n, s: E.s, e: E.e, dur, filas, palabras,
      t: (txt, n) => busca(txt, n).ls,
      fin: (txt, n) => busca(txt, n).le,
      i: (txt, n) => busca(txt, n).i,
      ancla: (txt, fr) => (tiene(txt) ? busca(txt).ls : fr * dur),
      anclaFin: (txt, fr) => (tiene(txt) ? busca(txt).le : fr * dur),
      tiene,
    };
  };
})();
