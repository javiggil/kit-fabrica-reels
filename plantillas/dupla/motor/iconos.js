/*
 * ICONOS DEL MOTOR: la economía de cada día, en el estilo limpio de la marca (contorno de tinta de 9 y colores
 * de la paleta). Cada icono tiene una SILUETA (un solo trazo cerrado, en una caja de 200 × 200) y sus DETALLES
 * (rayas, ruedas, símbolos).
 *
 *   el.innerHTML = ICONO('hucha', { color: 'apoyo1', tam: 220 })   // svg listo para meter en una escena
 *   ICONOS_LISTA                                                    // los nombres que hay
 * Colores: los de config.json por nombre (fondo, papel, tinta, acento, apoyo1, apoyo2, apoyo3).
 */
(function () {
  const C = (n) => 'var(--' + n + ')'
  const I = {
    moneda: { c: 'acento', s: 'M100 22 A78 78 0 1 1 99.9 22 Z', d: '<path d="M126 72 Q104 56 84 74 Q72 88 72 100 Q72 114 84 127 Q104 144 126 128 M58 92 H112 M58 110 H106"/>' },
    hucha: { c: 'apoyo1', s: 'M30 112 Q30 52 100 52 Q170 52 170 112 Q170 152 130 160 L130 180 H90 L90 162 Q30 156 30 112 Z', d: '<path d="M84 52 H120" stroke-width="14"/><circle cx="140" cy="96" r="7" fill="' + C('tinta') + '" stroke="none"/><path d="M30 104 L12 94"/>' },
    carro: { c: 'papel', s: 'M44 62 H178 L156 134 H66 Z', d: '<path d="M8 38 H34 L66 134 H156"/><circle cx="82" cy="162" r="14"/><circle cx="146" cy="162" r="14"/>' },
    casa: { c: 'apoyo3', s: 'M100 24 L182 96 H160 V178 H40 V96 H18 Z', d: '<path d="M84 178 V132 H116 V178"/><path d="M58 110 H80 V128 H58 Z"/>' },
    edificio: { c: 'papel', s: 'M28 182 V70 L100 28 L172 70 V182 Z', d: '<path d="M62 104 V170 M100 104 V170 M138 104 V170 M18 182 H182"/>' },
    billete: { c: 'apoyo1', s: 'M18 54 H182 V146 H18 Z', d: '<circle cx="100" cy="100" r="28"/><path d="M114 86 Q102 78 92 88 Q86 96 86 100 Q86 106 92 112 Q102 122 114 114 M80 96 H104 M80 106 H102"/><path d="M36 72 V128 M164 72 V128"/>' },
    tarjeta: { c: 'apoyo2', s: 'M28 50 H172 Q186 50 186 64 V136 Q186 150 172 150 H28 Q14 150 14 136 V64 Q14 50 28 50 Z', d: '<path d="M14 78 H186" stroke-width="16"/><rect x="36" y="104" width="40" height="28" rx="6" fill="' + C('acento') + '"/>' },
    bombilla: { c: 'acento', s: 'M100 20 Q160 20 162 82 Q164 118 132 142 V158 H68 V142 Q36 118 38 82 Q40 20 100 20 Z', d: '<path d="M74 174 H126 M84 190 H116"/><path d="M84 112 L100 90 L116 112"/>' },
    pan: { c: 'apoyo3', s: 'M30 142 Q14 116 60 86 L136 40 Q176 20 186 52 Q190 76 156 98 L80 146 Q44 166 30 142 Z', d: '<path d="M70 112 L94 98 M102 88 L126 72 M132 62 L152 50"/>' },
    cafe: { c: 'papel', s: 'M34 76 H146 V136 Q146 172 110 172 H70 Q34 172 34 136 Z', d: '<path d="M146 92 Q184 92 180 122 Q176 146 146 144"/><path d="M70 56 Q60 40 70 24 M110 56 Q100 40 110 24" stroke="' + C('apoyo2') + '"/>' },
    ticket: { c: 'papel', s: 'M50 18 H150 V182 L134 170 L117 182 L100 170 L83 182 L66 170 L50 182 Z', d: '<path d="M72 52 H128 M72 82 H116 M72 112 H128 M72 142 H104"/>' },
    grafica: { c: 'papel', s: 'M24 24 H176 V176 H24 Z', d: '<path d="M44 150 L82 112 L108 128 L156 66" stroke="' + C('apoyo2') + '" stroke-width="12"/><path d="M134 64 H158 V88" stroke="' + C('apoyo2') + '" stroke-width="12"/>' },
    cartera: { c: 'apoyo2', s: 'M20 56 H168 Q182 56 182 70 V164 Q182 178 168 178 H32 Q18 178 18 164 V60 Z', d: '<path d="M128 98 H190 V138 H128 Q112 138 112 118 Q112 98 128 98 Z" fill="' + C('acento') + '"/><circle cx="134" cy="118" r="7" fill="' + C('tinta') + '" stroke="none"/><path d="M34 56 L140 26 L156 56" fill="' + C('apoyo1') + '"/>' },
    calendario: { c: 'papel', s: 'M28 44 H172 V178 H28 Z', d: '<path d="M28 76 H172" stroke-width="14"/><path d="M62 30 V54 M138 30 V54"/><path d="M56 108 H76 M92 108 H112 M128 108 H148 M56 142 H76 M92 142 H112"/>' },
    reloj: { c: 'papel', s: 'M100 22 A78 78 0 1 1 99.9 22 Z', d: '<path d="M100 56 V100 L130 120"/>' },
    coche: { c: 'acento', s: 'M18 132 V106 L48 70 H142 L178 106 V132 Z', d: '<circle cx="58" cy="140" r="18" fill="' + C('tinta') + '"/><circle cx="140" cy="140" r="18" fill="' + C('tinta') + '"/><path d="M60 102 L74 82 H126 L140 102 Z"/>' },
    gasolina: { c: 'acento', s: 'M42 30 H124 V182 H42 Z', d: '<path d="M58 52 H108 V88 H58 Z" fill="' + C('papel') + '"/><path d="M124 66 H148 Q160 66 160 80 V146 Q160 158 170 158"/><path d="M30 182 H136"/>' },
    bolsa: { c: 'apoyo1', s: 'M40 72 H160 L150 182 H50 Z', d: '<path d="M72 72 Q72 30 100 30 Q128 30 128 72"/>' },
    porcentaje: { c: 'apoyo2', s: 'M100 22 A78 78 0 1 1 99.9 22 Z', d: '<path d="M70 132 L130 68" stroke="' + C('papel') + '"/><circle cx="74" cy="76" r="11" stroke="' + C('papel') + '"/><circle cx="126" cy="124" r="11" stroke="' + C('papel') + '"/>' },
    lupa: { c: 'papel', s: 'M86 22 A64 64 0 1 1 85.9 22 Z', d: '<path d="M132 132 L180 180" stroke-width="18"/>' },
    movil: { c: 'papel', s: 'M62 14 H138 Q156 14 156 32 V168 Q156 186 138 186 H62 Q44 186 44 168 V32 Q44 14 62 14 Z', d: '<path d="M84 32 H116"/><path d="M66 150 L88 122 L104 136 L134 96" stroke="' + C('apoyo2') + '"/>' },
    banco: { c: 'papel', s: 'M100 18 L186 62 V80 H170 V160 H186 V182 H14 V160 H30 V80 H14 V62 Z', d: '<path d="M62 96 V150 M100 96 V150 M138 96 V150"/>' },
    flecha: { c: 'apoyo2', s: 'M100 18 L172 96 H126 V182 H74 V96 H28 Z', d: '' },
    escudo: { c: 'apoyo1', s: 'M100 18 L170 46 V100 Q170 152 100 184 Q30 152 30 100 V46 Z', d: '<path d="M68 104 L92 128 L136 80" stroke-width="12"/>' },
    saco: { c: 'apoyo3', s: 'M80 38 H120 L112 62 Q178 96 168 150 Q162 184 100 184 Q38 184 32 150 Q22 96 88 62 Z', d: '<path d="M80 38 Q100 50 120 38"/><path d="M118 106 Q104 96 92 108 Q86 116 86 124 Q86 132 92 140 Q104 152 118 142 M78 118 H106 M78 130 H104"/>' },
  }
  window.ICONOS = I
  window.ICONOS_LISTA = Object.keys(I)

  window.ICONO = function (nombre, o) {
    o = o || {}
    const ic = I[nombre]
    if (!ic) throw new Error('ICONO: no existe ' + nombre)
    const tam = o.tam || 200
    return '<svg viewBox="-12 -12 224 224" width="' + tam + '" height="' + tam + '" style="overflow:visible" data-icono="' + nombre + '">' +
      '<path class="sil" d="' + ic.s + '" fill="' + C(o.color || ic.c) + '" stroke="' + C('tinta') + '" stroke-width="9" stroke-linejoin="round"/>' +
      '<g class="det" fill="none" stroke="' + C('tinta') + '" stroke-width="9" stroke-linecap="round" stroke-linejoin="round">' + ic.d + '</g></svg>'
  }

})()
