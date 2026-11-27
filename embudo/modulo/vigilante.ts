// El vigilante: la red de seguridad del Instagram de la cuenta (cada 10 min, GET /api/embudo/vigilar con el Bearer
// CRON_SECRET que manda el cron de Vercel). La tarea se llama
// como diga EMBUDO_TAREA. El webhook de Zernio lo hace casi todo; esto recoge lo que se le escape:
// 1. Reels con la hora pasada que siguen sin post.published: mira el post en Zernio y lo marca publicado o fallido
//    (con sus 2 reintentos). Si pasa una hora y sigue sin salir, lo apunta en el registro. Si en Zernio ya no está
//    (404) o está cancelado, pasa a 'cancelado' y no se vuelve a mirar. Solo las últimas 48 h: lo más viejo que siga
//    en 'programado' no tapa a los Reels nuevos (si se publica, lo marca igual el webhook).
// 2. Comentarios recientes no atendidos de los Reels de la última semana (la respuesta privada caduca a los 7 días):
//    los pasa por el bot como si hubieran llegado por el webhook. Cada comentario se reclama una vez (ig_comentarios).
// Sin ZERNIO_API_KEY o ZERNIO_ACCOUNT_ID no hace nada.
import { alComentario, alFallar, marcarPublicado, prefijo, recursosActivos } from './bot'
import { config } from './config'
import { registrar, sql } from './conexion'
import { ErrorZernio, comentariosDe, enviar, hayZernio, leerPost } from './zernio'

export async function vigilarIg() {
  if (!hayZernio()) return { saltado: 'sin ZERNIO_API_KEY o ZERNIO_ACCOUNT_ID' }
  const r = { posts: 0, publicados: 0, fallidos: 0, cancelados: 0, comentarios: 0, atendidos: 0, errores: 0 }
  const cancelar = (id: string, error: string) =>
    sql`UPDATE publicaciones SET estado = 'cancelado', error = ${error}, actualizado = now() WHERE zernio_post_id = ${id} AND estado = 'programado'`

  const atrasados = await sql`SELECT zernio_post_id, programado_para < now() - interval '60 minutes' AS tarde,
                                     programado_para < now() - interval '70 minutes' AS avisado
                              FROM publicaciones WHERE estado = 'programado' AND programado_para < now() - interval '15 minutes'
                                AND programado_para > now() - interval '48 hours'
                              ORDER BY programado_para DESC LIMIT 20`
  for (const p of atrasados) {
    r.posts++
    try {
      const post = await leerPost(p.zernio_post_id)
      const ig = post?.platforms?.find((x) => x.platform === 'instagram')
      const estado = ig?.status ?? post?.status
      if (estado === 'published') { await marcarPublicado(p.zernio_post_id, ig?.platformPostId ?? null); r.publicados++ }
      else if (estado === 'cancelled' || estado === 'canceled') {
        await cancelar(p.zernio_post_id, 'cancelado en Zernio')
        await registrar('aviso', prefijo(`el post ${p.zernio_post_id} está cancelado en Zernio; no se vigila más`))
        r.cancelados++
      }
      else if (estado === 'failed' || estado === 'partial') {
        await alFallar(p.zernio_post_id, ig?.errorMessage ? `${ig.errorCategory ? `${ig.errorCategory}: ` : ''}${ig.errorMessage}` : null)
        r.fallidos++
      } else if (p.tarde && !p.avisado) {
        // Un solo aviso: la pasada que cae entre los 60 y los 70 minutos de retraso
        await registrar('aviso', prefijo(`el post ${p.zernio_post_id} lleva una hora sin publicarse (estado en Zernio: ${estado ?? 'desconocido'})`))
      }
    } catch (e) {
      if (e instanceof ErrorZernio && e.status === 404) {
        // Borrado en Zernio (por ejemplo, para rehacerlo): un aviso y fuera, no un error cada 10 minutos
        await cancelar(p.zernio_post_id, 'no existe en Zernio (404)')
        await registrar('aviso', prefijo(`el post ${p.zernio_post_id} ya no está en Zernio; no se vigila más`))
        r.cancelados++
        continue
      }
      r.errores++
      await registrar('error', prefijo(`no pude mirar el post ${p.zernio_post_id}: ${(e as Error).message}`))
    }
  }

  // 3. Quien tocó «Mándamelo» y no ha dado el correo: un recordatorio, una sola vez, entre 2 y 22 h después (Instagram
  //    deja escribirle 24 h desde su último mensaje, que es el toque del botón). decisión 5-nov-2026.
  const olvidados = await sql`SELECT subscriber_id, conversacion FROM dm_conversaciones
                              WHERE estado = 'esperando_email' AND conversacion IS NOT NULL
                                AND actualizado < now() - interval '2 hours' AND actualizado > now() - interval '22 hours'
                              LIMIT 20`
  for (const o of olvidados) {
    try {
      await enviar(o.conversacion, config().textos.recordar_email)
      await sql`UPDATE dm_conversaciones SET estado = 'recordado', actualizado = now()
                WHERE subscriber_id = ${o.subscriber_id} AND estado = 'esperando_email'`
    } catch (e) {
      await sql`UPDATE dm_conversaciones SET estado = 'recordado' WHERE subscriber_id = ${o.subscriber_id}`.catch(() => {})
      await registrar('aviso', prefijo(`no salió el recordatorio del correo: ${(e as Error).message}`))
    }
  }

  const recientes = await sql`SELECT zernio_post_id, platform_post_id FROM publicaciones
                              WHERE estado = 'publicado' AND platform_post_id IS NOT NULL
                                AND COALESCE(programado_para, creado) > now() - interval '7 days'
                              ORDER BY programado_para DESC NULLS LAST LIMIT 14`
  if (!recientes.length) return r
  const recursos = await recursosActivos()
  if (!recursos.length) return r
  for (const p of recientes) {
    try {
      const comentarios = (await comentariosDe(p.zernio_post_id)).filter((c) => c.autor && !c.propio)
      r.comentarios += comentarios.length
      if (!comentarios.length) continue
      const vistos = new Set((await sql`SELECT id FROM ig_comentarios WHERE id = ANY(${comentarios.map((c) => c.id)})`).map((x) => x.id as string))
      for (const c of comentarios) {
        if (vistos.has(c.id)) continue
        const hecho = await alComentario({ tipo: 'comentario', cuenta: null, id: c.id, post: p.platform_post_id, texto: c.texto, autor: c.autor! }, recursos)
        if (hecho === 'atendido') r.atendidos++
      }
    } catch (e) {
      r.errores++
      await registrar('error', prefijo(`no pude revisar los comentarios del post ${p.zernio_post_id}: ${(e as Error).message}`))
    }
  }
  return r
}
