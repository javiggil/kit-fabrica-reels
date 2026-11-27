/*
 * FONDO «liso»: un color (var(--fondo) por defecto) con una rejilla de puntos suave que se desliza con la cámara.
 * Misma API que prado-win98: window.FONDO_MONTA(elemento, window.FONDO) → mueve(cx, t), función pura del tiempo.
 */
(function () {
  window.FONDO_MONTA = function (fondoEl, opciones) {
    const F = Object.assign({ color: "var(--fondo)", puntos: "rgba(var(--tinta-rgb), 0.10)", paso: 54, paralaje: 0.5 }, opciones || {});
    fondoEl.style.background = F.color;
    fondoEl.innerHTML = "";
    const capa = document.createElement("div"); capa.className = "capa"; capa.setAttribute("data-layout-allow-overflow", "");
    Object.assign(capa.style, { position: "absolute", left: "0", top: "0", width: 1080 + 2 * F.paso + "px", height: "1920px",
      backgroundImage: "radial-gradient(" + F.puntos + " 3px, transparent 3.5px)", backgroundSize: F.paso + "px " + F.paso + "px" });
    fondoEl.appendChild(capa);
    const mod = (v) => ((v % F.paso) + F.paso) % F.paso;
    return (cx) => { capa.style.transform = "translateX(" + (-mod(cx * F.paralaje)).toFixed(1) + "px)"; };
  };
})();
