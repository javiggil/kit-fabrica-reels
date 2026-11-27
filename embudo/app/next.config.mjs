/** @type {import('next').NextConfig} */
export default {
  // embudo:noindex · las guías de los magnets no se indexan: además de la metadata, la cabecera (la ve un `curl -I`)
  async headers() {
    return [{ source: '/guia/:codigo*', headers: [{ key: 'X-Robots-Tag', value: 'noindex, nofollow' }] }]
  },
}
