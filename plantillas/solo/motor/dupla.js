/*
 * DUPLA v2 (1-nov-2026): la animación es el centro y los personajes la cuentan desde las esquinas.
 *   - Cada fila del guion tiene un PLANO (R.planos: [ini, fin, 'X' | 'B' | 'XB', quien habla, [caras], cara al escuchar]).
 *     Solo sale quien está en el plano: entra desde su esquina de abajo con un muelle y sale por ella.
 *   - Los personajes van grandes y cortados por abajo (medio cuerpo): X abajo a la izquierda, B abajo a la derecha.
 *   - CÁMARA: cada vez que se pasa de X solo a B solo (o al revés), la cámara barre en horizontal hacia el otro,
 *     que está «mucho más a la derecha». En un corte de escena barre también la escena; dentro de la misma escena,
 *     la escena se queda y barren el personaje y el fondo. Lo normal es que salga uno solo; los dos, cuando lo pida el guion.
 *   - CARAS: cada personaje cambia de expresión con su fila (CARA: / ESCUCHA:), mezclando de una a otra.
 *   Dupla.para(R, OP) → { R: plan solo de este personaje, estado(t): {transform, visible, filter}, caras, habla(t) }
 *   Dupla.cortes(R)   → los cortes con su barrido de cámara (lo usa index.html para la escena y el fondo).
 *   Dupla.camara(R,t) → cuánto se ha movido la cámara en x (para el fondo).
 *   Dupla.mezclaCara(lista, TABLA, BASE, t) → los parámetros de cara del momento, mezclados.
 * OP.quien = 'B' | 'X', OP.espejo, OP.plano = { ancla: [x, y] del rig, pantalla: [x, y], escala, salida: [dx, dy, giro] }.
 */
(function () {
  const W0 = 13, Z = 0.5, WD = W0 * Math.sqrt(1 - Z * Z)
  const paso = (u) => (u <= 0 ? 0 : 1 - Math.exp(-Z * W0 * u) * (Math.cos(WD * u) + (Z * W0 / WD) * Math.sin(WD * u)))
  const PAN = 1080, PAN_SALE = 0.2, PAN_ENTRA = 0.34
  const cl = (u) => Math.max(0, Math.min(1, u))
  const easeIn = (u) => { u = cl(u); return u * u * u }
  const easeOut = (u) => { u = cl(u); return 1 - Math.pow(1 - u, 3) }

  const cacheCortes = new WeakMap()
  function cortes(R) {
    if (cacheCortes.has(R)) return cacheCortes.get(R)
    const P = R.planos || [], ESC = new Set((R.escenas || []).map((e) => e.s.toFixed(3)))
    const out = []
    for (let k = 1; k < P.length; k++) {
      const a = P[k - 1][2], b = P[k][2], t = P[k][0]
      let pan = 0
      // barrido SIEMPRE que se pasa de uno solo al otro (decisión 1-nov). Si coincide con un corte
      // de escena barre también la escena; si no, la escena se queda en el centro y barren el personaje y el fondo.
      if (a.length === 1 && b.length === 1 && a !== b) pan = b === 'B' ? 1 : -1
      out.push({ t, de: a, a: b, pan })
    }
    cacheCortes.set(R, out)
    return out
  }
  // desplazamiento acumulado de la cámara (positivo = la cámara se ha ido a la derecha)
  function camara(R, t) {
    let x = 0
    for (const c of cortes(R)) {
      if (!c.pan) continue
      if (t >= c.t) x += c.pan * PAN * (0.5 + 0.5 * easeOut((t - c.t) / PAN_ENTRA))
      else if (t > c.t - PAN_SALE) x += c.pan * PAN * 0.5 * easeIn((t - (c.t - PAN_SALE)) / PAN_SALE)
    }
    return x
  }
  // cuánto se mueve la cámara en este instante (para el desenfoque de movimiento), 0..1
  function prisa(R, t) {
    let v = 0
    for (const c of cortes(R)) if (c.pan && t > c.t - PAN_SALE && t < c.t + PAN_ENTRA) {
      v = Math.max(v, t < c.t ? easeIn((t - (c.t - PAN_SALE)) / PAN_SALE) : 1 - easeOut((t - c.t) / PAN_ENTRA))
    }
    return v
  }

  function caras(R, quien) {
    const out = []
    ;(R.planos || []).forEach(([s, e, plano, q, habla, escucha]) => {
      if (q === quien) {
        const hs = habla && habla.length ? habla : ['neutro']
        hs.forEach((n, i) => out.push([i ? s + (e - s) * i / hs.length : s + 0.02, n]))
      } else if (plano.includes(quien)) out.push([s + 0.3, escucha || 'neutro'])
    })
    return out
  }
  const DISCRETOS = new Set(['boca', 'teeth', 'tongue', 'sweat'])
  function mezclaCara(lista, TABLA, BASE, t) {
    let i = -1
    for (let k = 0; k < lista.length; k++) if (lista[k][0] <= t) i = k
    const de = (n) => Object.assign({}, BASE, (n && TABLA[n]) || {})
    const B = de(i >= 0 ? lista[i][1] : null)
    if (i < 0) return B
    const A = de(i > 0 ? lista[i - 1][1] : null)
    const k = easeOut((t - lista[i][0]) / 0.22)
    const out = {}
    for (const key in B) {
      const a = A[key], b = B[key]
      if (DISCRETOS.has(key) || typeof b === 'string') out[key] = k > 0.35 ? b : a
      else if (Array.isArray(b)) out[key] = b.map((v, j) => +((a ? a[j] : 0) + (v - (a ? a[j] : 0)) * k).toFixed(2))
      else out[key] = +((a || 0) + (b - (a || 0)) * k).toFixed(2)
    }
    return out
  }

  function para(R, OP) {
    const quien = OP.quien, T = R.turnos || [], P = R.planos || []
    const suyo = (t) => { for (const [a, b, q] of T) if (t >= a && t < b) return q === quien; return false }
    const dentro = (t) => suyo(t + 0.001)
    const boca = (R.boca || []).slice().sort((x, y) => x[0] - y[0])
    // la boca solo se mueve en sus turnos; fuera, cerrada
    const bocaPropia = []
    const marcas = new Set([0, R.duracion])
    boca.forEach(([t]) => marcas.add(t)); T.forEach(([a, b]) => { marcas.add(a); marcas.add(b) })
    const orden = [...marcas].sort((x, y) => x - y)
    let forma = boca.length ? boca[0][1] : 'cerrada'
    for (const t of orden) {
      for (const [tt, ff] of boca) { if (tt <= t + 1e-6) forma = ff; else break }
      const f = dentro(t) ? forma : 'cerrada'
      if (!bocaPropia.length || bocaPropia[bocaPropia.length - 1][1] !== f) bocaPropia.push([t, f])
    }
    if (bocaPropia.length) bocaPropia[0][0] = 0
    const propio = Object.assign({}, R, {
      boca: bocaPropia,
      gestos: (R.gestos || []).filter((g) => (g[3] || 'B') === quien),
      palabras: (R.palabras || []).filter((p) => dentro((p.s + p.e) / 2)),
      parpadeos: (R.parpadeos || []).map(([t, d]) => [t + (quien === 'X' ? 0.9 : 0), d]),
    })

    const PL = OP.plano || {}
    const ANCLA = PL.ancla || [260, 300], PANT = PL.pantalla || [540, 1400], S0 = PL.escala || 1.8, SAL = PL.salida || [0, 700, 0]
    const sg = OP.espejo ? -1 : 1
    const O = [299, 719]   // origen de la transformación: los pies, en la caja de 598 × 736 (el rig la fija)
    const C = cortes(R)
    const enPlano = (k) => !!P[k] && (P[k][2].includes(quien))
    const fila = (t) => { let k = 0; for (let i = 0; i < P.length; i++) if (P[i][0] <= t) k = i; return k }
    const ESCUCHA = 0.92

    function estado(t) {
      const k = fila(t)
      let dx = 0, dy = 0, giro = 0, visible = true
      const cAct = k > 0 ? C[k - 1] : null, cSig = C[k] || null
      if (enPlano(k)) {
        if (k === 0 || !enPlano(k - 1)) {           // entra
          const u = t - P[k][0]
          if (cAct && cAct.pan) dx = cAct.pan * PAN * (1 - easeOut(u / PAN_ENTRA))
          else { const s = paso(u); dx = SAL[0] * (1 - s); dy = SAL[1] * (1 - s); giro = SAL[2] * (1 - s) }
        }
        if (cSig && cSig.pan && !enPlano(k + 1)) {  // sale con el barrido de cámara, justo antes del corte
          const u = (t - (cSig.t - PAN_SALE)) / PAN_SALE
          if (u > 0) dx -= cSig.pan * PAN * easeIn(u)
        }
      } else if (k > 0 && enPlano(k - 1) && !(cAct && cAct.pan)) {   // sale por su esquina
        const u = (t - P[k][0]) / 0.32
        if (u < 1) { const e = easeIn(u); dx = SAL[0] * e; dy = SAL[1] * e; giro = SAL[2] * e } else visible = false
      } else visible = false
      // el que escucha (los dos en plano) se queda un poco más pequeño y hundido; mezcla con muelle al cambiar el turno
      const habla = (i) => !P[i] || P[i][3] === quien || !P[i][2].includes(quien === 'X' ? 'B' : 'X')
      const ini = P[k] ? P[k][0] : 0
      const kk = k === 0 ? 1 : paso(t - ini)
      const de = habla(k - 1) ? 1 : ESCUCHA, a = habla(k) ? 1 : ESCUCHA
      const esc = de + (a - de) * kk
      dy += (1 - esc) * 500
      const S = S0 * esc
      const Tx = PANT[0] + dx - O[0] - sg * S * (1.15 * ANCLA[0] - O[0])
      const Ty = PANT[1] + dy - O[1] - S * (1.15 * ANCLA[1] - O[1])
      const blur = 14 * prisa(R, t)
      return {
        visible,
        transform: 'translate(' + Tx.toFixed(1) + 'px,' + Ty.toFixed(1) + 'px) rotate(' + giro.toFixed(2) + 'deg) scale(' + (sg * S).toFixed(3) + ',' + S.toFixed(3) + ')',
        filter: blur > 0.3 ? 'blur(' + blur.toFixed(1) + 'px)' : 'none',
      }
    }
    return { R: propio, estado, caras: caras(R, quien), habla: dentro }
  }
  window.Dupla = { para, cortes, camara, prisa, mezclaCara, PAN, PAN_SALE, PAN_ENTRA }
})()
