- `weeps-acustica/`: reproducción del plano "acustica" (cuadros 216–263) de *While My Guitar Gently Weeps · El rojo de Lucy*.
  - `planos/acustica/plano.py` es el original sin cambios.
  - `planos/acustica_cerrada.py` es la v03 (ventana fija del kit).
  - `planos/acustica_migrada.py` es la misma toma reescrita con piezas del kit.
  - Para comparar: `python comparar.py` (deja el informe y las comparaciones en `salida/`).
- `mezcla/`: montaje de tres planos con una mezcla de audio sintética:
  - un plano libre con el código original de Weeps;
  - un plano por capas que usa una idea suelta (`ideas/notas_que_viajan.py`);
  - un plano libre nuevo (`planos/radio.py`).
  - Además, un parche de los cuadros 60–70 (`parches/mancha.py`).
- `adoptar-weeps-v01.toml`: propuesta generada desde el `montar.py` viejo de Weeps v01.

## Archivos que no están en el repositorio

- `weeps-acustica/referencia/*.mp4`: tramos del corto original para `comparar.py`. Cópialos desde
  tu carpeta `beatles` (o apunta `GATOBEATLES_SRC` a ella) antes de comparar.
- `mezcla/audio/tono.m4a`: tono de prueba; cualquier audio corto sirve (o `ffmpeg -f lavfi -i sine=440:d=6 audio/tono.m4a`).
