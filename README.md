> **English summary.** `gatokit` is the shared toolkit behind *GatoBeatles*, a personal series of
> hand-directed vertical animated shorts (1080×1920, 24 fps). It packages the pieces every short kept
> rewriting — alpha compositing, mouth/eyelid morphing, arm and hand rigs, objects with inertia, ink-style
> on-screen drawings, camera moves, frame clock and audio-onset alignment, cached rendering, single-mix
> ffmpeg montage, surgical segment patching and phone-size review sheets — while keeping full creative
> freedom: a shot can be a free-form script, a declarative layer list, or an approved rehearsal video, and
> any new idea dropped into `ideas/` becomes usable immediately and can later be promoted into the library
> (`gatokit promover`). It was extracted from real production code (measured reuse: see `analisis/REUSO.md`)
> and validated by re-rendering an existing shot pixel-identically (47/47 frames). Docs below are in Spanish.

# gatokit · la caja de herramientas de GatoBeatles

`gatokit` junta en un solo paquete las piezas que los cortos ya reescriben una y otra vez
(componer con alfa, boca, párpados, manos, objetos con inercia, letra en tinta, cámara, reloj de cuadros,
render, montaje con una sola mezcla, parche quirúrgico, revisión en teléfono, generación de hojas).
**Nada obliga a usarlo**: un plano puede ser código libre de principio a fin, y las canciones viejas siguen
funcionando tal como están.

Valores por defecto (los de los cortos aprobados): 1080×1920, 24 fps, h264 high 4.1, crf 15, GOP 24, bt709.

```
gatokit/
  tiempo.py    smooth/paso/curva/retener, Reloj (fps, origen, desplazamiento juego→audio, muestras), tramos [a,b)
  alfa.py      over, mezclar, resize premultiplicado, mates (polígono, grabCut), quitar placa de color clave, 9:16
  camara.py    recortar (warpAffine), ventana fija, movimientos con smoothstep, Camara por claves, control de bordes
  luz.py       sombra proyectada desde el alfa, sombra elíptica, obturador (motion blur del gesto)
  hojas.py     cortar hojas de poses, anclas, registro.json + prompt + sha256 (compatible con El espejo)
  boca.py      curvas desde la guía por cuadro, MorfoMalla (mezcla de fotos de boca/párpado), deformación local
  ojos.py      curva de parpadeo, parpadeos regulares, cerrar párpado por nudos
  manos.py     Brazo (codo/muñeca con mapa inverso), cruces y vibración de cuerdas, cambios de agarre
  inercia.py   desplazamientos suaves, sacudida amortiguada por golpes, Resorte
  letra.py     CapaTinta (exposiciones.json a 12 dibujos/s), exposiciones desde frases
  audio.py     leer PCM, flujo espectral, ajustar marcas a ataques, estimar desplazamiento, recortar con fundidos
  midi.py      lector MIDI mínimo (tempo, notas, letras) del material del juego
  plano.py     PlanoLibre (cualquier script), PlanoCapas (declarativo), PlanoVideo (ensayo aprobado)
  registro.py  efectos e ideas: soltar un .py en ideas/ o efectos/ y queda disponible
  render.py    codificar cuadros numpy, caché por huella, verificación de cuadros
  montaje.py   ffconcat + una sola mezcla de audio, -c copy
  parche.py    reemplazar un tramo sin tocar el resto (paquetes de fuera y audio copiados, framemd5 verificado)
  revision.py  copia 360×640, hoja de contactos, cortes, bordes estirados, PSNR, apoyos quietos
  imagen.py    API de imágenes (clave solo desde OPENAI_API_KEY), prompt y metadatos junto a la imagen
  herramientas.py  faster-whisper, rife-ncnn-vulkan, Blender en batch (opcionales)
  efectos/     fondo, sprite, tinta, grano, viñeta, texto
  contrib/     ideas promovidas desde las canciones
docs/metodo.md     la guía de dirección musical (la SKILL de tmp/skills)
analisis/          la medición de reuso (REUSO.md)
ejemplos/          weeps-acustica (reproducción) y mezcla (plano libre + idea + montaje + parche)
```

## Instalar
```bash
python -m pip install -e ".[parche,pruebas]"     # en Windows: py -3.11 -m pip install -e ".[parche,pruebas]"
python -m pytest -q                               # 22 pruebas
```
Si `gatokit` no queda en el PATH, `python -m gatokit ...` hace lo mismo.

## Hacer un video desde cero
```bash
nuevo-corto blackbird                 # crea README, Direccion.md, proyecto.toml, planos/, ideas/, efectos/, hojas/, ensayos/, final/
cd blackbird
```
1. **Direccion.md**: el gesto central, el corte (inicio y fin en segundos), qué va en cámara. Ver `docs/metodo.md`.
2. **Audio**: `gatokit.audio.recortar("fuente.flac", "audio/mezcla.m4a", 101.333, 137.417)`, y luego en `proyecto.toml`, `[audio] mezcla = "audio/mezcla.m4a"`.
3. **Hojas**: genera con `gatokit.imagen.generar(prompt, "hojas/x/hoja.png")` (o con ImageGen), corta con
   `hojas.cortar_hoja` y guarda con `hojas.guardar_hoja` (queda el prompt y `registro.json`).
4. **Planos** en `proyecto.toml`, en la numeración de la música:
   ```toml
   [[planos]]                       # libre: cualquier código
   nombre = "estudio"
   inicio = 0
   fin = 126
   script = "planos/estudio.py"     # define cuadro(f, ctx) o image_at(f) o render(f) o una clase (objeto = "Clase")

   [[planos]]                       # por capas, con efectos del kit o tuyos
   nombre = "rotulo"
   inicio = 126
   fin = 216
   capas = [ { efecto = "fondo", imagen = "hojas/estudio.png" }, { efecto = "tinta", exposiciones = "letra/exposiciones.json" } ]

   [[planos]]                       # un ensayo aprobado, en su lugar exacto (se copia sin recodificar)
   nombre = "relevo"
   inicio = 216
   fin = 336
   video = "ensayos/relevo.mp4"
   ```
5. **Probar un cuadro**: `gatokit plano estudio --cuadro 60` deja un PNG en `.trabajo/`.
6. **Render y montaje**: `gatokit render`. Solo se vuelve a renderizar un plano si cambió su código, sus archivos o su rango.
7. **Revisar**: `gatokit revisar` genera la copia 360×640 con sonido, los contactos, cada corte y los bordes, en `.trabajo/revision/`.
8. **Pulir un tramo**: `gatokit parchar final/blackbird.mp4 1667 1752 parches/mano.py` (el script define
   `parche(f, imagen, ctx)`). Crea un MP4 nuevo, nunca pisa el original. Fuera del tramo, video y audio quedan bit a bit iguales.
   El tramo se amplía al GOP (cada 24 cuadros). Conviene que coincida con el inicio de un plano.

## Agregar una idea nueva (sin tocar el kit)
Suelta un archivo en `ideas/` (o `efectos/`) de la canción:
```python
# ideas/estela.py: no hace falta importar nada del kit
def aplicar(imagen, f, ctx, color=(40, 40, 210)):
    ...                       # numpy/OpenCV libre; modifica imagen o devuelve una nueva
    return imagen
```
Ya se puede usar como `{ efecto = "estela", color = [0, 0, 255] }`. Con decorador: `from gatokit import efecto` y `@efecto("estela")`.
`gatokit ideas` lista todo lo disponible y de dónde viene. Lo de la canción gana sobre lo del kit si se llaman igual.

**Salidas a numpy en cualquier punto**:
- un plano libre devuelve cualquier array;
- en una lista de capas se puede poner una función Python;
- `montar(..., ganchos=[fn])` aplica `fn(cuadro, f, ctx)` a cada cuadro antes de codificar;
- `render.codificar(cualquier_iterador_de_arrays, "x.mp4")` codifica lo que le pases.
- Si un script define `renderizar(inicio, fin, salida, ctx)`, se encarga él del MP4 (Blender, otra herramienta, lo que sea).

## Promover una idea al kit
```bash
gatokit promover ideas/estela.py          # copia a gatokit/contrib/estela.py con fecha y origen
```
El original se queda en la canción. Si ya existía uno igual en el kit, pide `--forzar` y guarda la copia anterior.

## Migrar una canción vieja, poco a poco
- No hace falta migrar nada: las carpetas viejas siguen con sus `montar.py`.
- `gatokit adoptar output/<cancion>/corto-v03` lee la lista de planos (SHOTS/SEGMENTS/TRACKS) y propone un `proyecto.toml`. No escribe en la carpeta vieja (ver `ejemplos/adoptar-weeps-v01.toml`).
- Primer paso: usar el `plano.py` viejo **tal cual** como plano libre (`script = ...`, `objeto = "Acustica"`, `funcion = "render"`).
- Después, si quieres, cambias piezas por las del kit, una por una, comparando con `revision.psnr`. Así se hizo `ejemplos/weeps-acustica/planos/acustica_migrada.py`, que sale idéntica bit a bit al original.

## Seguridad
- La clave de la API solo se lee de `OPENAI_API_KEY`, o de un `.env` que indiques a mano. Nunca se guarda en metadatos ni se imprime.
- `--dry-run` no lee credenciales.
- Ninguna orden borra archivos.
- `parchar` y `promover` escriben siempre archivos nuevos o guardan la copia anterior.
