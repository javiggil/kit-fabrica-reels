# El oficio del movimiento · Stageshow + Emil Kowalski, en el escritorio de los 90

> Entró el 18-nov-2026, adaptado de un editor de reels anterior (16-nov), donde se
> tradujeron dos fuentes: **Stageshow** (Benji Taylor, jefe de diseño de X: la UI falsa de demo) y la coreografía de **Emil Kowalski**
> (qué se mueve, en qué orden y qué se queda quieto). Aquí está traducido a esta plantilla: ventanas de Windows 98, pixel art, dos personajes
> abajo, un corte cada ~2 s, visto UNA vez en el móvil.
>
> **No cambia el estilo.** El escritorio de los 90 se queda entero: ventanas que se abren a saltos (`steps`), texto tecleado, barras de
> bloques, botones que se hunden, el rectángulo punteado que crece desde el icono. Eso es cómo se movía un Windows 98 de verdad: es el
> carácter de la cuenta y no se suaviza. Lo que cambia es el **oficio** con el que se reparte y se encadena todo lo demás.

Se lee antes de dibujar cualquier escena con **más de dos piezas que se mueven** o con **cursor**. Para una ventana sola con un rótulo,
basta el `LEEME.md`.

## La idea única

**Cada escena se lee como un programa de verdad, simplificado a lo que el que mira necesita, encuadrado con intención, y todo lo que
se mueve tiene una causa en la voz.**

Las cinco maneras de fallar (todas han salido ya en algún reel):

1. **Demasiado.** Texto real en cada fila, cifras por todas partes. Cuanto más detalle, más «generado» parece.
2. **Wireframe.** Dos barras grises y un botón: ya no se reconoce el programa ni la metáfora.
3. **Encajonado.** Una ventana pequeña flotando en mitad del cielo con aire por los cuatro lados.
4. **Plano.** Todo con el mismo peso, ventanas iguales en fila. El ojo no sabe dónde caer.
5. **Soso.** Una ventana gris con texto, diga lo que diga el guion. La metáfora visual (el pixel art, el objeto) tiene que estar.

El arreglo: una ventana protagonista grande y con estructura, **palabras reales solo en lo que cuenta la historia (3 a 7) y barras de
relleno grises en el resto**, y la metáfora en pixel art grande. Se simplifican las palabras, no el contexto.

## Encuadre

- **La ventana protagonista ocupa al menos dos tercios del ancho** de la zona de la escena (≥ 720 px de 1080) y manda: si hay dos
  ventanas, una es claramente la grande. Nunca dos ventanas iguales en fila.
- **Un satélite** (una alerta, un post-it, un recibo, una notificación pequeña montada sobre el borde de la protagonista) llega en el beat
  que lo paga, ya con su contenido. Nunca aparcado vacío esperando.
- **Sin esquinas muertas** ni una banda de cielo vacía entre la ventana y los personajes cuando la escena dura más de 1,5 s: la metáfora
  en pixel art o la ventana crecen hasta ocupar la zona.
- **El primer fotograma de la escena ya cuenta algo.** A los 0,2 s de empezar la escena hay una pieza en pantalla (la ventana, el objeto
  o el rectángulo que se abre). Nunca un trozo de cielo vacío al cortar: el corte con cielo vacío es lo que más se nota a 30 fps.
- Los márgenes de Instagram, los subtítulos y la esquina del quesito, los del `LEEME.md`.

## Coreografía: papeles antes de tiempos

**Antes de escribir un solo tiempo, reparte papeles** a cada cosa que se mueve en la escena (en un comentario al principio del script):

| Papel | Qué es | Cómo se mueve |
|---|---|---|
| **Protagonista** | Lo único que hay que ver: la cifra, el objeto de la metáfora, la ventana nueva | Primero, con más recorrido, y se queda |
| **Apoyo** | Lo que acompaña: el rótulo de debajo, el resto de la lista, la fuente | Después y con menos recorrido |
| **Decoración** | Chispas, sellos pequeños, iconos sueltos, el «Fuente: …» | Aparece sin desplazarse (o a saltos de Windows). O nada |
| **Quieto** | Todo lo demás, incluido el contenedor cuyo contenido se anima | No se anima |

Si dos cosas quieren ser protagonista, el problema es de jerarquía y el movimiento no lo arregla: se quita una.

Reglas duras:

1. **Una entrada por contenedor.** Si la ventana se abre (`A.abre`, `A.abreDesde`), su contenido ya viene dentro, o entra UNA cosa
   (la protagonista) después. Nunca ventana que se abre y luego cinco hijos en cascada: son dos entradas y el que mira espera a las dos.
2. **Cascada nunca uniforme.** Mismo retardo, recorrido y duración para todos es un metrónomo. Usa `A.cascada(...)`: los huecos se acortan
   según avanza el grupo. 40-80 ms entre filas de una lista; 80-120 ms entre baldosas de una rejilla. En listas largas, cascada solo de las
   tres primeras y el resto llega con la última.
3. **Por defecto, a la vez.** Se secuencia solo si el orden significa algo (causa → efecto, lo que dice la voz primero). Orden sin
   significado es retraso.
4. **El relevo se solapa.** Lo segundo empieza justo antes de que acabe lo primero (unos 0,05-0,1 s antes): una cola se vuelve un gesto.
5. **Los secundarios se enganchan a un momento del protagonista** (su arranque, su impacto o su asiento), no a un retardo «que queda
   bien». Chispas, sellos y temblores rematan en el último ~20 % del gesto principal. El protagonista, a su vez, a su palabra
   (`E.t("palabra")`).
6. **Las salidas, todas a la vez, más cortas y como su entrada** (lo que entró por la derecha se va por la derecha; lo que se abrió desde un
   icono se minimiza a la barra de tareas). Nunca en cascada inversa. `A.salida([...], t)`.

## Ritmo y curvas

Los reels se ven una vez y el movimiento es parte del mensaje. Hay tres familias de curvas y cada una va con su trabajo:

- **El sistema (Windows 98): `steps(n)`.** Ventanas que se abren y cierran, barras de bloques, el rectángulo punteado, el texto que se
  teclea. Como lo hacía el ordenador de verdad. Se queda tal cual (`A.abre`, `A.abreDesde`, `A.llena`, `A.escribe`, `A.minimiza`).
- **Lo que viaja: `CURVA.viaje`** (bezier 0.45, 0, 0.1, 1): salida, travesía limpia, llegada suave. El cursor, un arrastre, una pieza
  que cruza la escena, una flecha que crece hacia su sitio. `A.cursor` y `A.arrastra` ya la usan.
- **Lo que llega desde la nada: `CURVA.llegada`** (bezier 0.25, 0.8, 0.25, 1), 0,5 a 0,8 s: un objeto pixel art grande que entra, una
  tarjeta, la cifra protagonista. `A.entra(el, t)`.
- `back.out` (el rebote de `A.salta`) solo para lo pequeño y con gracia (una chispa, un sello, una pegatina); nunca para la ventana
  protagonista ni para dos cosas a la vez.

Más:

- **La respuesta del programa va tan rápida como en el real** (un clic, un botón que se hunde, una casilla): solo se ralentiza el
  movimiento que cuenta la historia.
- **Mantener el resultado es pararse.** El payoff (la cifra, el sello, el «SIGUIENDO») se queda quieto el tiempo de leerlo, sin pulsos
  ni parpadeos de relleno. La deriva lenta de la cámara ya da vida.
- **Cambios entre colores lejanos, ~0,2 s**, o a saltos de Windows; nunca un fundido largo de rojo a verde.

## Lo que aparece, cambia y se va

- **Nada aparece de golpe sin causa.** Todo lo que no es del sistema tiene entrada. Un `tl.set(..., {opacity: 1})` o `A.sale` en mitad de
  la escena es un salto (lo caza `motor/saltos.py` en el control de calidad). Lo que sí aparece de golpe, porque así era Windows: la
  ventana que se abre a saltos, la letra tecleada, el botón hundido, la casilla marcada, el error que salta. Eso es el sistema y vale.
- **Los números ruedan** (`A.rueda(el, de, a, t, d)`): el valor final se sostiene. Un número que cambia de golpe a otro es un salto.
- **Se cambia solo lo que cambió.** El texto de un botón (SEGUIR → SIGUIENDO) cambia sobre sí mismo; nunca otro botón encima.
- **Una fila nueva empuja a las de debajo:** los vecinos hacen sitio moviéndose, no se recolocan de golpe.
- **Lo sólido no se funde.** Ventanas, objetos pixel y tarjetas llegan moviéndose u abriéndose, opacos; una ventana medio transparente es un
  fantasma. (El fundido se reserva para luces, sombras, chispas y destellos.)
- **El contenido llega después de su contenedor,** y la ventana que se abre llega ya llena: nunca un cuarto de segundo de ventana gris
  vacía.

## El cursor

- **Cada viaje del cursor se explica:** va a algo que va a pulsar o señalar. Ningún paseo.
- **Entre clics descansa en superficie vacía,** cerca de su siguiente movimiento; nunca encima del rótulo que hay que leer.
- **El resultado aparece bajo su mano y después del clic** (`A.clic` → `A.pulsa` → resultado).

## La cámara

Los golpes de zoom los pone el motor y solo donde se mueve el original (`motor/calco.py`, 19-nov-2026): una escena no lleva zooms, sacudidas ni movimientos de cámara propios. Si el original está quieto, lo que se mueve es el contenido de la ventana, no la cámara. Dentro de una escena:

- **Acercarse solo si el payoff no se leería al tamaño real.** Un zoom que nadie echaría de menos, fuera.
- **El plano general tiene que ser un buen fotograma antes de cualquier acercamiento.**
- **El cursor se queda quieto mientras la vista se mueve.**

## El fotograma que ve todo el mundo

Portada, primer fotograma y pantallazo: el beat que cuenta la historia solo (la cifra ya puesta, el sello sobre la ventana). Tapa el
movimiento y pregúntate qué ha pasado; si no se sabe, ese fotograma no vale.

## Ayudas (en `motor/index.plantilla.html`)

```js
const A = ANIM95(tl);
CURVA.viaje, CURVA.llegada                 // curvas para tl.to/fromTo({... ease: CURVA.viaje })
A.entra(el, t, { desde: "arriba" })       // llega moviéndose y opaco (arriba | abajo | izquierda | derecha | nada), CURVA.llegada
A.cascada([el1, el2, el3], t, { gap: 0.08, decae: 0.75, como: "entra" })   // cascada que se acelera; como: entra | abre | salta
A.salida([el1, el2], t, { hacia: "derecha" })   // todos a la vez, corta (0,2 s); hacia: arriba | abajo | izquierda | derecha | barra
A.rueda(el, 0, 1000000, t, 0.9, { fmt: (v) => v.toLocaleString("es-ES") + " €" })   // número que rueda y se sostiene
A.cursor(el, x, y, t, d)                    // ya con CURVA.viaje
A.arrastra(el, cur, ex, ey, cx, cy, t, d)   // ya con CURVA.viaje
```

## Antes de dar una escena por buena

1. Reparte papeles (comentario arriba del script) y comprueba que hay UN protagonista.
2. Snapshots en el arranque de la escena (`+0,05 s` y `+0,2 s`), en cada beat y al final: que el primero ya cuente algo y que el payoff
   se quede quieto.
3. Arregla el fallo más gordo primero: **encuadre → jerarquía → movimiento → pulido.**
4. En el control de calidad, `motor/saltos.py` sobre el MP4 marca los saltos de un fotograma. Cada SALTO en una pieza que no es del
   sistema (no es una ventana abriéndose ni texto tecleado) se arregla; cada CORTE es un cambio de escena o un destello y se mira.
