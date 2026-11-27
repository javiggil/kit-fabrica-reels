# Licencias de fabrica-reels

> Qué lleva el repo que no es propio, con qué licencia, y lo que hay que mirar antes de usar una cuenta para facturar. El detalle de la plantilla de vídeo (con el texto entero de la OFL) está en `plantillas/dupla/LICENCIAS.md` (igual en `plantillas/solo/`).

Resumen de lo que hay que vigilar:

- **F5-TTS en español es NO COMERCIAL.** Para uso comercial, usa Chatterbox (MIT, el motor por defecto) o Kokoro (Apache 2.0).
- **El sonido `pop.wav` no viene incluido:** pon uno CC0 propio (ver abajo).
- **La música es de cada cuenta.**

Antes de publicar en una cuenta que facture, mira la tabla de abajo.

## Lo que va dentro del repo

| Qué | Dónde | Licencia | Estado |
|---|---|---|---|
| Código, prompts, plantillas, escenas, recetas y documentación | todo el repo | propio | — |
| GSAP 3.14.2 | `plantillas/*/motor/gsap.min.js` | GSAP Standard License (https://gsap.com/standard-license); gratis también en uso comercial, salvo herramientas de animación sin código que compitan con Webflow | aviso en la cabecera del archivo: no se borra |
| Montserrat, IBM Plex Mono, VT323, Silkscreen y Fraunces (cursiva 600) | `plantillas/*/motor/fuentes/*.woff2` | SIL Open Font License 1.1 (se pueden meter en un producto y venderlo; no se vende la fuente sola) | bajadas de Google Fonts, sin modificar |
| `whoosh-in-*.wav`, `bump-suave-*.wav`, `onda-*.wav`, `tick-*.wav`, `clic-*.wav`, `tecla-*.wav`, `burbuja-*.wav`, `gota-*.wav`, `nota-*.wav`, `contador-*.wav`, `moneda-*.wav`, `exito-*.wav`, `brillo-*.wav`, `papel-*.wav`, `swipe-*.wav` y el resto del banco | `plantillas/*/motor/sonidos/` | propios: sintetizados con `plantillas/kit/sintetiza-golpes.py` | sin restricciones |
| Paquetes de npm del embudo (Next, React, `@neondatabase/serverless`, TypeScript) | `embudo/app/package.json` (no se suben: `npm install`) | la de cada paquete (en `node_modules/<paquete>/LICENSE`) | — |

### Sonido que tienes que poner tú

El «pop» de la palabra clave de los subtítulos (`plantillas/*/motor/sonidos/pop.wav`) **no viene con el repo** porque
no tenía una licencia clara. Pon ahí un sonido CC0 o propio con ese nombre (lo explica `sonidos/LEEME.md`). Sin él,
el vídeo sale igual, solo que sin ese pop.

## Lo que se usa y no va dentro

- **Voces** (`personajes/CONTRATO.md`). Las grabaciones de referencia viven en la carpeta de cada personaje, fuera del repo, y siempre con el permiso de quien habla. Los motores:
  - **Chatterbox Multilingual** (Resemble AI): MIT. **Es el motor por defecto** y el recomendado para uso comercial.
  - **Kokoro**: Apache 2.0. Es una voz de catálogo y no clona a nadie. También vale para uso comercial.
  - **F5-TTS con el modelo F5-Spanish: CC-BY-NC 4.0, NO COMERCIAL.** Solo para pruebas o cuentas que no facturan. Si tu cuenta vende algo (y una fábrica de leads vende), usa `chatterbox` o `kokoro` (`voz.motor` del personaje).
  - **`say`** de macOS: solo para la voz de prueba, nunca se publica.
- **HyperFrames** (`npx hyperframes@0.8.142`) monta y renderiza; tiene su propia licencia. El modelo de transcripción que descarga (Parakeet) tiene también la suya.
- **whisper.cpp** (MIT) y la skill **ig-research** (`~/.claude/skills/ig-research`) los usa el radar para bajar y transcribir reels de otros. Esos reels y sus transcripciones se usan solo como referencia para escribir guiones propios: no se republican, y viven en los datos de la cuenta, nunca en el repo.
- **La música de cada cuenta** (`estilo.musica`) vive fuera del repo con la licencia de la cuenta. Usa música con licencia para uso comercial en redes (o la del reel original, que `motor/musica_original.py` separa con demucs: revisa tú si ese uso te vale).
- **Personajes** (rigs, dibujos y cartas): son de cada cuenta y viven fuera del repo.
- **El original de cada calco** (19-nov-2026, `motor/movimiento.py`): se baja para medir su movimiento, alinearlo y ponerlo al lado del nuestro en el QA. El lado a lado es solo para revisar: vive en los datos de la cuenta y nunca se publica.
- **Lo real dentro de las escenas** (`plantillas/*/motor/recursos.py`; cada recurso apunta su procedencia en `assets/fuentes.txt`): los logos y las fotos de `wiki` salen de Wikimedia Commons (licencias libres, casi siempre con atribución; una foto que no está en Commons no se baja). Las **miniaturas de vídeos** (`miniatura`, con yt-dlp) son de sus autores: se enseñan como cita, dentro de una ventana y con su canal y sus vistas reales, nunca como si fueran nuestras. Antes de facturar, confirma que ese uso te vale.
