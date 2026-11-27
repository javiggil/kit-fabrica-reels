# Plantilla solo · reel con un personaje

Lo mismo que `../dupla/` con un solo personaje: la animación (una escena de Windows 98 por idea) en el centro y el personaje de la cuenta abajo a la derecha, de medio cuerpo, contándola de principio a fin. Entra con un muelle en la primera fila, cambia de cara con cada fila y gesticula con la voz; no hay barridos de cámara (no hay a quién barrer).

**El motor es el mismo que el de dupla** (`motor/`, idéntico; se cambia allí y se copia con `../igualar_motor.py`): todo el detalle (escenas, quesito, voz, cola de GPU, render, música) está en `../dupla/LEEME.md`. Aquí solo lo que cambia. Interfaz para la fábrica: `../INTERFAZ.md`.

**No lleva ningún personaje dentro.** La cuenta tiene que tener UN personaje en `personajes.lista` (con dos, `proyecto.py` se para y pide `plantillas/dupla`).

## Lo que cambia frente a dupla

- **Guion:** la columna VOZ va sin marcas (`frase`), o con la del personaje (`B: frase`, `<ID>: frase`). `PLANO:` y `ESCUCHA:` no hacen falta; `CARA:` y los gestos, igual que en dupla.
- **config.base.json:** un solo hueco (`huecos.B`: dónde cae el ancla del personaje, su escala y por dónde entra) y `dupla_siempre`, que pone `proyecto.py`: el único personaje usa la puesta en escena de la dupla (medio cuerpo en su esquina) sin el segundo.
- **Barra de tareas:** un solo botón (`<Nombre>.exe`). Las escenas de la biblioteca que nombran al segundo personaje ({{PJ_X}}) dicen el del único.

## Para cada vídeo

```
python3 <repo>/plantillas/nuevo-proyecto.py --cuenta <nombre> --destino <proyectos>/NNN-tema --guion <guion.md>
cd <proyectos>/NNN-tema
python kit/cola_gpu.py --log voz.log -- ~/venvs/voz/bin/python motor/voz.py guion/guion.md   # (en segundo plano: nohup … & en Mac, start /b en Windows)      # o la voz de prueba con say
python3 motor/hacer-reel.py guion/guion.md voz/voz.wav --keyword PALABRA
npx hyperframes@0.8.142 check
```

El resto (snapshots, hoja, render, verificar, exportar con música), como en `../dupla/LEEME.md`.

El ejemplo neutro de guion de un personaje está en `ejemplo/guion.md`.
