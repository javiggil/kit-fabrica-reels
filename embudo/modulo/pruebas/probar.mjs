// Pruebas sin red ni base del embudo: normalizar la palabra, encontrar el destino, el email, la baja, las
// variaciones, los textos de la cuenta, el rango del recuento, el markdown de las guías y la firma del webhook.
// Uso: npm run probar:bot (Node 22 con --experimental-strip-types),
// o desde el repo: node --experimental-strip-types --no-warnings embudo/modulo/pruebas/probar.mjs
import assert from 'node:assert/strict'
import { createHmac } from 'node:crypto'
import { test } from 'node:test'
import { bloques, enLinea, secciones } from '../markdown.ts'
import {
  codigoValido, contienePalabra, elegir, elegirDestino, emailValido, esBaja, extraerEmail, porAqui, keyValida, mezclarTextos, normalizarPalabra,
  palabraPorDm, palabraSola, pareceEmail, rangoFechas, rellenar, sinEmails, textosDelRecurso, textosPorDefecto, validarTextosVideo,
  votoDe,
} from '../reglas.ts'
import { firmaValida, traducir } from '../zernio-eventos.ts'

// Los textos de referencia: con marca y firma «Ana», los de por defecto tienen que salir letra por letra iguales
const TEXTOS_ANA = {
  publica: [
    '¡Te lo he mandado por DM! 📩',
    'Hecho, mira tus mensajes.',
    'Enviado. Lo tienes en privado 👀',
    'Listo, te escribo por DM.',
    'Ya te lo he pasado por mensaje.',
  ],
  pedir_email: [
    '¡Hola! Soy Ana. Te paso «{titulo}» encantado. ¿Me dejas tu email y te mando aquí el enlace?\n\nLo guardamos para mandarte cosas de Ana; BAJA cuando quieras. Privacidad: {privacidad}',
    '¡Hecho! ¿Me dejas tu email y te paso «{titulo}» por aquí?\n\nLo guardamos para mandarte cosas de Ana; BAJA cuando quieras. Privacidad: {privacidad}',
    'Hola, aquí Ana. Para mandarte «{titulo}» solo necesito tu email. ¿Me lo escribes?\n\nLo guardamos para mandarte cosas de Ana; BAJA cuando quieras. Privacidad: {privacidad}',
  ],
  email_no_valido: 'Ese email no me cuadra. ¿Me lo escribes otra vez? Algo como nombre@correo.com',
  recordar_email: 'Para mandarte la guía necesito tu email (algo como nombre@correo.com). Si no la quieres, no pasa nada.',
  entrega: [
    'Aquí la tienes 👉 {url}\n\nGuardamos tu email para mandarte cosas de Ana; te das de baja cuando quieras escribiendo BAJA aquí. Privacidad: {privacidad}',
    '¡Gracias! Tu guía, «{titulo}»: {url}\n\nGuardamos tu email para mandarte cosas de Ana; te das de baja cuando quieras escribiendo BAJA aquí. Privacidad: {privacidad}',
  ],
  entrega_conocido: [
    '¡Otra vez por aquí! Ya te tengo apuntado. «{titulo}»: {url}\n\nPara darte de baja, escribe BAJA. Privacidad: {privacidad}',
    'Aquí tienes «{titulo}» 👉 {url}\n\nYa tenía tu email; si quieres darte de baja, escribe BAJA. Privacidad: {privacidad}',
  ],
  entrega_sin_lista: [
    'Aquí tienes «{titulo}» 👉 {url}',
  ],
  baja: 'Hecho: te he dado de baja y no te mandaremos nada más. Si algún día quieres otra guía, comenta su palabra y te la paso.',
  votos: {},
}

const TEXTOS = textosPorDefecto({ marca: 'Ana', firma: 'Ana' })

test('normalizar la palabra: mayúsculas, sin tildes, sin puntuación', () => {
  assert.equal(normalizarPalabra('Millón'), 'MILLON')
  assert.equal(normalizarPalabra('MILLÓN'), normalizarPalabra('MILLON'))
  assert.equal(normalizarPalabra('  ¡millón!!  '), 'MILLON')
  assert.equal(normalizarPalabra('interés   compuesto.'), 'INTERES COMPUESTO')
  assert.equal(normalizarPalabra(null), '')
})

test('la palabra suelta dentro del comentario', () => {
  assert.ok(contienePalabra('Quiero el millón! 🙏', 'MILLÓN'))
  assert.ok(contienePalabra('MILLON', 'millón'))
  assert.ok(!contienePalabra('millonario', 'MILLON'))
  assert.ok(!contienePalabra('jajaja', 'MILLON'))
  assert.ok(!contienePalabra('algo', ''))
})

const recursos = [
  { key: 'vid10', palabra: 'DEUDA', codigo: 'aaaaaaaaaaaa', titulo: 'La deuda' },
  { key: 'vid09', palabra: 'MILLON', codigo: 'bbbbbbbbbbbb', titulo: 'El millón' },
  { key: 'vid03', palabra: 'DEUDA', codigo: 'cccccccccccc', titulo: 'La deuda vieja' },
]

test('el destino: primero el del post, después la palabra sola', () => {
  // Post desconocido: solo la palabra sola (o con número); la más nueva gana
  assert.equal(elegirDestino(recursos, 'MILLÓN!! 🙏')?.key, 'vid09')
  assert.equal(elegirDestino(recursos, 'deuda')?.key, 'vid10')
  assert.equal(elegirDestino(recursos, 'DEUDA 3')?.key, 'vid03')         // el número elige el vídeo
  assert.equal(elegirDestino(recursos, 'MILLÓN porfa'), null)            // dentro de una frase, no
  // Post conocido: solo su recurso, con su palabra en el texto
  assert.equal(elegirDestino(recursos, 'deuda', 'vid03')?.key, 'vid03')
  assert.equal(elegirDestino(recursos, 'quiero la deuda porfa', 'vid03')?.key, 'vid03')
  assert.equal(elegirDestino(recursos, 'deuda', 'vid09'), null)          // el Reel es de MILLON: no se ofrece otra guía
  assert.equal(elegirDestino(recursos, 'qué bueno', 'vid09'), null)      // sin palabra no hay DM
  assert.equal(elegirDestino(recursos, 'MILLON', 'vid99'), null)         // su recurso no está activo
})

test('las palabras corrientes de Ana no saltan en una charla', () => {
  const ana = [
    { key: 'vid08', palabra: 'LIBRE', codigo: '888888888888', titulo: 'Libre' },
    { key: 'vid03', palabra: 'DEUDA', codigo: '333333333333', titulo: 'Deuda' },
    { key: 'vid01', palabra: 'BUENA', codigo: '111111111111', titulo: 'Buena' },
  ]
  assert.equal(elegirDestino(ana, 'qué buena explicación', 'vid03'), null)
  assert.equal(elegirDestino(ana, 'yo tengo deuda', 'vid08'), null)
  assert.equal(elegirDestino(ana, 'qué buena explicación'), null)
  assert.equal(palabraPorDm(ana, 'muy buena'), null)
  assert.equal(palabraPorDm(ana, 'buena noche'), null)
  assert.equal(palabraPorDm(ana, 'Buena!')?.key, 'vid01')
})

test('la palabra sola por DM', () => {
  assert.equal(palabraPorDm(recursos, 'Millón!')?.key, 'vid09')
  assert.equal(palabraPorDm(recursos, ' MILLON ')?.key, 'vid09')
  assert.equal(palabraPorDm(recursos, 'deuda 3')?.key, 'vid03')
  assert.equal(palabraPorDm(recursos, 'millon porfa'), null)
  assert.equal(palabraPorDm(recursos, 'hola, me gustó mucho lo del millón de euros'), null)
  assert.equal(palabraPorDm(recursos, 'ana@correo.com'), null)
  assert.equal(palabraSola('DEUDA', 'deuda'), null)
  assert.equal(palabraSola('deuda 12', 'DEUDA'), 12)
  assert.equal(palabraSola('deudas', 'DEUDA'), false)
  assert.equal(palabraSola('INTERÉS compuesto', 'INTERES COMPUESTO'), null)
})

test('email: extraer y validar', () => {
  assert.equal(extraerEmail('es Ana.Perez@Correo.com, gracias'), 'ana.perez@correo.com')
  assert.equal(extraerEmail('ana@correo.es.'), 'ana@correo.es')
  assert.equal(extraerEmail('ana@correo'), null)
  assert.equal(extraerEmail('hola'), null)
  assert.ok(emailValido('a@b.co'))
  assert.ok(!emailValido('a@b.c'))
  assert.ok(!emailValido(`${'a'.repeat(250)}@b.com`))
  assert.ok(pareceEmail('ana arroba gmail'))
  assert.ok(pareceEmail('ana@'))
  assert.ok(!pareceEmail('hola qué tal'))
})

test('baja', () => {
  assert.ok(esBaja('BAJA'))
  assert.ok(esBaja('baja por favor'))
  assert.ok(esBaja('quiero darme de baja'))
  assert.ok(!esBaja('la bolsa está muy baja hoy y no sé qué pensar de todo esto'))
  assert.ok(!esBaja('bajada'))
})

test('variaciones estables y repartidas', () => {
  assert.equal(elegir(TEXTOS.publica, 'c1'), elegir(TEXTOS.publica, 'c1'))
  const vistas = new Set(Array.from({ length: 40 }, (_, i) => elegir(TEXTOS.publica, `comentario-${i}`)))
  assert.ok(vistas.size >= 4, `solo ${vistas.size} variaciones`)
  assert.ok(TEXTOS.publica.length >= 4 && TEXTOS.publica.length <= 5)
})

test('los textos: la privada lleva el botón, después se pide el correo y la entrega lleva el botón de la guía', () => {
  // Decisión 5-nov-2026: como en su cuenta personal. Un solo texto por paso y sin la página de privacidad en el chat
  assert.match(TEXTOS.oferta, /he visto tu comentario/i)
  assert.ok(TEXTOS.oferta_boton.length > 0 && TEXTOS.oferta_boton.length <= 20)
  assert.equal(TEXTOS.pedir_email.length, 1)
  assert.match(TEXTOS.pedir_email[0], /correo/i)
  for (const t of [TEXTOS.oferta, ...TEXTOS.pedir_email]) assert.ok(!/privacidad/i.test(t))
  // La entrega: texto corto y la guía en un botón de enlace; ni la URL a la vista ni la BAJA (5-nov)
  assert.ok(TEXTOS.entrega_boton.length > 0 && TEXTOS.entrega_boton.length <= 20)
  for (const t of [...TEXTOS.entrega, ...TEXTOS.entrega_conocido]) assert.ok(!/\{url\}|BAJA|privacidad/i.test(t))
})

test('claves, códigos y el registro sin emails', () => {
  assert.ok(codigoValido('0123456789ab'))
  assert.ok(!codigoValido('0123456789AB'))
  assert.ok(!codigoValido('0123456789a'))
  assert.ok(keyValida('vid09'))
  assert.ok(!keyValida('vid 09'))
  assert.equal(sinEmails('falló con ana@correo.com hoy'), 'falló con [email] hoy')
})

test('firma del webhook', () => {
  const raw = JSON.stringify({ id: 'evt_1', event: 'comment.received' })
  const secreto = 'secreto-de-prueba'
  const firma = createHmac('sha256', secreto).update(raw).digest('hex')
  assert.ok(firmaValida(raw, firma, secreto))
  assert.ok(firmaValida(raw, `sha256=${firma}`, secreto))
  assert.ok(!firmaValida(raw + ' ', firma, secreto))
  assert.ok(!firmaValida(raw, firma, 'otro'))
  assert.ok(!firmaValida(raw, null, secreto))
  assert.ok(!firmaValida(raw, firma, undefined))
  assert.ok(!firmaValida(raw, 'é'.repeat(64), secreto))     // no ASCII del mismo largo: false, no RangeError
  assert.ok(!firmaValida(raw, 'z'.repeat(64), secreto))
  assert.ok(firmaValida(raw, firma.toUpperCase(), secreto))
})

test('traducir los eventos de Zernio', () => {
  const com = traducir({
    id: 'e1', event: 'comment.received', account: { accountId: 'acc' },
    comment: { id: 'c1', platform: 'instagram', platformPostId: 'p1', text: 'MILLÓN', author: { id: 'u1', username: 'alguien' } },
  })
  assert.deepEqual(com, { tipo: 'comentario', cuenta: 'acc', id: 'c1', post: 'p1', texto: 'MILLÓN', autor: { id: 'u1', usuario: 'alguien' } })
  assert.equal(traducir({ event: 'comment.received', comment: { id: 'c', platform: 'instagram', platformPostId: 'p', author: { id: 'u', isOwnAccount: true } } }), null)
  const msg = traducir({
    id: 'e2', event: 'message.received', account: { id: 'acc' }, conversation: { id: 'conv' },
    message: { id: 'm1', platform: 'instagram', direction: 'incoming', text: 'hola', sender: { id: 'u1' } },
  })
  assert.equal(msg?.tipo, 'mensaje')
  assert.equal(msg?.conversacion, 'conv')
  assert.equal(traducir({ event: 'message.received', message: { platform: 'instagram', direction: 'outgoing', sender: { id: 'x' }, conversationId: 'c' } }), null)
  const pub = traducir({ id: 'e3', event: 'post.published', post: { id: 'zp', platforms: [{ platform: 'instagram', accountId: 'acc', platformPostId: 'ig1' }] } })
  assert.deepEqual(pub, { tipo: 'post', evento: 'publicado', cuenta: 'acc', zernioPostId: 'zp', platformPostId: 'ig1', error: null })
  const fal = traducir({ id: 'e4', event: 'post.failed', post: { id: 'zp', platforms: [{ platform: 'instagram', error: 'boom', errorCategory: 'auth_expired' }] } })
  assert.equal(fal?.tipo === 'post' && fal.evento, 'fallido')
  assert.equal(fal?.tipo === 'post' && fal.error, 'auth_expired: boom')
})

// ── Lo nuevo del módulo: la cuenta en config, el recuento y el markdown propio ──────────────────────

test('los textos de por defecto con marca y firma Ana se presentan como Ana', () => {
  assert.match(TEXTOS.oferta, /^Hola, soy Ana\. /)
})

test('los textos neutros: sin firma no se presenta y nunca dice Ana', () => {
  const n = textosPorDefecto({})
  assert.ok(!JSON.stringify(n).includes('Ana'))
  assert.ok(!/soy/i.test(n.oferta))
  const leo = textosPorDefecto({ marca: 'Mi Marca', firma: 'Leo' })
  assert.match(leo.oferta, /^Hola, soy Leo\. /)
  // Las mismas claves y el mismo número de variaciones, con firma o sin ella
  assert.deepEqual(Object.keys(n), Object.keys(TEXTOS))
  for (const k of Object.keys(TEXTOS)) assert.equal(Array.isArray(n[k]) ? n[k].length : 'texto', Array.isArray(TEXTOS[k]) ? TEXTOS[k].length : 'texto')
})

test('EMBUDO_TEXTOS cambia solo lo que trae bien', () => {
  const base = textosPorDefecto({ marca: 'X' })
  const m = mezclarTextos(base, { baja: 'Fuera.', publica: ['Uno', 'Dos'], entrega_sin_lista: 'Toma {url}', nada: 'x' })
  assert.equal(m.baja, 'Fuera.')
  assert.deepEqual(m.publica, ['Uno', 'Dos'])
  assert.deepEqual(m.entrega_sin_lista, ['Toma {url}'])                // una cadena suelta es una lista de una
  assert.ok(!('nada' in m))
  assert.deepEqual(mezclarTextos(base, { publica: [] }).publica, base.publica)          // vacía: la de por defecto
  assert.deepEqual(mezclarTextos(base, { publica: [1, 2] }).publica, base.publica)      // de otro tipo, también
  assert.equal(mezclarTextos(base, { baja: ['a'] }).baja, base.baja)
  assert.equal(mezclarTextos(base, null), base)
  assert.equal(mezclarTextos(base, ['x']), base)
})

test('el rango del recuento', () => {
  const ahora = new Date('2026-11-04T20:30:00Z')
  const r = rangoFechas(null, null, ahora)
  assert.equal(r.hasta.toISOString(), '2026-11-04T20:30:00.000Z')
  assert.equal(r.desde.toISOString(), '2026-11-03T20:30:00.000Z')      // sin desde, las 24 h anteriores
  const d = rangoFechas('2026-11-01', '2026-11-04T21:30:00+01:00', ahora)
  assert.equal(d.desde.toISOString(), '2026-11-01T00:00:00.000Z')
  assert.equal(d.hasta.toISOString(), '2026-11-04T20:30:00.000Z')
  assert.ok('error' in rangoFechas('2026-11-04T10:00:00', null, ahora))  // sin zona, no
  assert.ok('error' in rangoFechas('ayer', null, ahora))
  assert.ok('error' in rangoFechas('2026-11-05', '2026-11-04', ahora))   // al revés
  assert.ok('error' in rangoFechas('2024-01-01', '2026-11-04', ahora))   // más de un año
})

test('el markdown de las guías: secciones, bloques y enlaces seguros', () => {
  const md = '# Título\n\nIntro con **negrita**.\n\n## Paso 1\n\n- uno\n- dos\n\n1. a\n2) b\n\n> cita\n> larga\n\n### Sub\n\n| A | B |\n|---|:-:|\n| 1 | *2* |\n\n## Vacía\n\n## Fin\n\nVer [web](https://ejemplo.com) y [malo](javascript:alert(1)).'
  const s = secciones(md)
  assert.deepEqual(s.map((x) => x.titulo), ['', 'Paso 1', 'Fin'])     // el «# » se va; la vacía no sale
  const b = bloques(s[1].cuerpo)
  assert.deepEqual(b.map((x) => x.tipo), ['lista', 'numerada', 'cita', 'parrafo', 'tabla'])
  assert.deepEqual(b[1].items, ['a', 'b'])
  assert.equal(b[2].texto, 'cita larga')
  assert.equal(b[3].texto, '**Sub**')                                 // el «### » es un subtítulo en negrita
  assert.deepEqual(b[4], { tipo: 'tabla', cabeza: ['A', 'B'], filas: [['1', '*2*']] })
  const t = enLinea(bloques(s[2].cuerpo)[0].texto)
  assert.deepEqual(t.filter((x) => x.tipo === 'enlace'), [{ tipo: 'enlace', texto: 'web', href: 'https://ejemplo.com' }])
  assert.ok(t.some((x) => x.tipo === 'texto' && x.texto.includes('javascript:')))  // se queda en texto, no es enlace
  assert.deepEqual(enLinea('a **b** *c*').map((x) => x.tipo), ['texto', 'negrita', 'texto', 'cursiva'])
  assert.deepEqual(secciones('a\r\n\r\n## B\r\nc').map((x) => x.titulo), ['', 'B'])
})

test('los votos: la palabra sola de un voto da una respuesta pública; lo demás, nada', () => {
  const votos = { CRISIS: ['a1', 'a2'], BAJITO: ['b1'] }
  assert.equal(votoDe(votos, 'CRISIS')?.palabra, 'CRISIS')
  assert.equal(votoDe(votos, 'crisis!')?.palabra, 'CRISIS')
  assert.equal(votoDe(votos, 'Bajito')?.respuestas[0], 'b1')
  assert.equal(votoDe(votos, 'menuda crisis'), null)
  assert.equal(votoDe(votos, 'jajaja'), null)
  assert.equal(votoDe({}, 'CRISIS'), null)
  assert.equal(votoDe(undefined, 'CRISIS'), null)
  // por defecto no hay votos, y EMBUDO_TEXTOS los trae: sin listas vacías ni textos en blanco
  const base = textosPorDefecto({})
  assert.deepEqual(base.votos, {})
  const t = mezclarTextos(base, { votos: { CRISIS: ['x'], BAJITO: [], MAL: [''], SOLA: 'y' } })
  assert.deepEqual(t.votos, { CRISIS: ['x'], SOLA: ['y'] })
  assert.deepEqual(mezclarTextos(base, { votos: ['no'] }).votos, {})
})

// ── Los textos de cada vídeo (4-nov-2026) ───────────────────────────────────────────────────────────

const AVISO = 'Lo guardamos para mandarte cosas de Leo; BAJA cuando quieras. Privacidad: {privacidad}'
const GUARDADO = 'Guardamos tu email para mandarte cosas de Leo; te das de baja cuando quieras escribiendo BAJA aquí. Privacidad: {privacidad}'
const DEL_VIDEO = {
  publica: ['Mandado, criatura. Lo del sueldo, por DM.', 'En tu DM. Y no te lo gastes todo el viernes.', 'Ya lo tienes, pimpollo.', 'Hecho. Luego me cuentas.'],
  pedir_email: [`¿Quieres saber dónde se va tu sueldo? Tu email y te paso «{titulo}».\n\n${AVISO}`, `Tu email, alma de cántaro.\n\n${AVISO}`, `Venga, el email.\n\n${AVISO}`],
  entrega: [`Toma 👉 {url}\n\n${GUARDADO}`, `«{titulo}»: {url}\n\n${GUARDADO}`],
  entrega_conocido: ['¿Otra vez tú? {url}\n\nPara darte de baja, escribe BAJA. Privacidad: {privacidad}', 'Aquí {url}\n\nBAJA para irte. Privacidad: {privacidad}'],
}

test('los textos de un vídeo: solo sus cuatro claves y con sus marcadores', () => {
  assert.deepEqual(validarTextosVideo(DEL_VIDEO), { textos: DEL_VIDEO, errores: [] })
  assert.deepEqual(validarTextosVideo(null), { textos: null, errores: [] })            // sin textos: los de la cuenta
  assert.deepEqual(validarTextosVideo(undefined), { textos: null, errores: [] })
  assert.deepEqual(validarTextosVideo({}), { textos: null, errores: [] })
  assert.deepEqual(validarTextosVideo({ publica: ['Uno'] }).textos, { publica: ['Uno'] })   // algunas claves valen
  const mal = (v) => validarTextosVideo(v).errores
  assert.ok(mal(['x']).length)
  assert.ok(mal('x').length)
  assert.match(mal({ baja: 'Fuera' })[0], /textos\.baja/)                                  // la baja es de la cuenta
  assert.match(mal({ votos: { CRISIS: ['a'] } })[0], /textos\.votos/)                      // los votos, también
  assert.match(mal({ entrega_sin_lista: ['{url}'] })[0], /entrega_sin_lista/)
  assert.ok(mal({ publica: [] }).length)
  assert.ok(mal({ publica: 'suelta' }).length)                                            // aquí una cadena suelta no vale
  assert.ok(mal({ publica: ['', 'b'] }).length)
  assert.ok(mal({ publica: ['a'.repeat(301)] }).length)
  assert.ok(mal({ publica: Array(9).fill('a') }).length)
  assert.deepEqual(mal({ pedir_email: ['¿A qué correo te lo mando?'] }), [])             // sin privacidad en el chat (5-nov)
  assert.deepEqual(mal({ entrega: ['Aquí la tienes, criatura.'] }), [])                 // la guía va en el botón (5-nov)
  // si algo falla no se guarda nada
  assert.equal(validarTextosVideo({ ...DEL_VIDEO, entrega: ['a'.repeat(1001)] }).textos, null)
})

test('para un recurso: primero los de su vídeo, si no los de la cuenta y si no los genéricos', () => {
  const genericos = textosPorDefecto({ marca: 'Leo', firma: 'Leo' })
  const cuenta = mezclarTextos(genericos, { publica: ['Te lo he mandado, criatura.'], baja: 'Fuera, pimpollo.', votos: { CRISIS: ['Apuntado.'] } })
  const t = textosDelRecurso(cuenta, DEL_VIDEO)
  assert.deepEqual(t.publica, DEL_VIDEO.publica)
  // los DMs, siempre los de la cuenta: por vídeo solo cambia la pública (decisión 5-nov-2026)
  assert.deepEqual(t.pedir_email, cuenta.pedir_email)
  assert.deepEqual(t.entrega, cuenta.entrega)
  assert.deepEqual(t.entrega_conocido, cuenta.entrega_conocido)
  assert.equal(t.baja, 'Fuera, pimpollo.')                                  // lo demás, de la cuenta
  assert.deepEqual(t.votos, { CRISIS: ['Apuntado.'] })                      // los votos no se tocan
  assert.deepEqual(t.entrega_sin_lista, genericos.entrega_sin_lista)        // y lo que la cuenta no pone, genérico
  // un recurso sin textos (null, de una base sin la columna o de una cuenta sin textos por vídeo): los de la cuenta
  assert.equal(textosDelRecurso(cuenta, null), cuenta)
  assert.equal(textosDelRecurso(cuenta, undefined), cuenta)
  assert.deepEqual(textosDelRecurso(cuenta, { publica: ['Solo esta'] }).pedir_email, genericos.pedir_email)
  // lo de la base se vuelve a mirar: una lista sin el aviso o sin la BAJA se queda con la de la cuenta
  const roto = textosDelRecurso(cuenta, { pedir_email: ['Tu email.'], entrega: ['Toma {url}'], publica: ['Vale.'], nada: ['x'] })
  assert.deepEqual(roto.pedir_email, cuenta.pedir_email)
  assert.deepEqual(roto.entrega, cuenta.entrega)
  assert.deepEqual(roto.publica, ['Vale.'])
  assert.ok(!('nada' in roto))
})

test('los textos de un vídeo se alternan: estables por comentario y repartidos', () => {
  const t = textosDelRecurso(textosPorDefecto({}), DEL_VIDEO)
  assert.equal(elegir(t.publica, 'c-1'), elegir(t.publica, 'c-1'))
  const vistas = new Set(Array.from({ length: 60 }, (_, i) => elegir(t.publica, `17890${i}`)))
  assert.equal(vistas.size, 4)
  const dm = rellenar(elegir(t.pedir_email, 'm-1'), { titulo: 'El sueldo' })
  assert.match(dm, /correo/)
  const e = rellenar(elegir(t.entrega, 'm-2'), { titulo: 'El sueldo' })
  assert.ok(e.length && !/\{\w+\}/.test(e))
})


test('el correo como se escribe en el móvil y la guía por aquí (5-nov)', () => {
  assert.equal(extraerEmail('ana @gmail.com'), 'ana@gmail.com')
  assert.equal(extraerEmail('ana@ gmail .com'), 'ana@gmail.com')
  assert.equal(extraerEmail('ana arroba gmail.com'), 'ana@gmail.com')
  assert.equal(extraerEmail('Ana@Gmail.con'), 'ana@gmail.com')
  assert.equal(extraerEmail('mi correo es ana@gmai.com, gracias'), 'ana@gmail.com')
  assert.equal(extraerEmail('Ana.Perez-90@outlook.es'), 'ana.perez-90@outlook.es')
  assert.equal(extraerEmail('hola, cómo va. bien'), null)
  assert.equal(extraerEmail('ana@gmail'), null)
  for (const t of ['por aquí', 'Aquí', 'mándamela por aquí', 'no tengo correo', 'por dm porfa']) assert.ok(porAqui(t), t)
  for (const t of ['ana@gmail.com', 'gracias', 'aquí te dejo mi correo ana@gmail.com que me interesa mucho todo esto']) assert.ok(!porAqui(t), t)
})
