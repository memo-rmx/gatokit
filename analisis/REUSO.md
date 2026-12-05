# Cuánto código se repite en GatoBeatles (medido el 4-dic-2026 sobre una copia de solo lectura)

Fuente: 1.113 scripts `.py` propios (se excluye yt_dlp, que viene incluido en strawberry-fields/audio/tools),
129.431 líneas, 5.155 funciones de 3+ líneas (88.871 líneas). Script: `analisis/medir_reuso.py`.

## Lo que se copia
| Medida | Resultado |
|---|---|
| Archivos idénticos repetidos | 86 grupos, 231 copias sobrantes = 35.762 líneas (27,6 % del total) |
| Funciones idénticas (sin docstring ni nombre) | 553 grupos, 2.249 copias, 31.566 líneas redundantes |
| Funciones con la misma forma (cambian solo nombres o números) | 538 grupos, 32.751 líneas redundantes |
| …de esas, compartidas entre canciones distintas | solo 30 grupos, 953 líneas |
| …copiadas entre versiones de la misma canción | 31.798 líneas: Strawberry 26.176, Uncle Albert 3.934, Weeps 971, Can You 272, Greatest 166, Real Love 151 |
| Líneas de funciones que existen en una sola canción | 87.711 de 88.871 (98,7 %) |

Conclusión: entre versiones se copia y pega (sobre todo en Strawberry Fields), y entre canciones
casi todo se reescribe de cero. Las ideas se repiten, pero el código no: cada canción vuelve a escribir su versión.

## Ideas que se reescriben en casi todas las canciones (archivos que contienen el patrón)
| Idea | Archivos | Canciones |
|---|---|---|
| alpha over `a*fg+(1-a)*bg` | 248 | 10 |
| `cv2.remap` (deformar boca, brazo, cuerdas) | 151 | 9 |
| revisión "teléfono" / contactos / cotejo | 138 | 10 |
| recorte de cámara con `warpAffine` | 129 | 9 |
| importar la versión anterior con `spec_from_file_location` | 120 | 9 |
| ffmpeg por tubería `rawvideo` (codificar) | 115 | 9 |
| lipsync / mandíbula / apertura | 95 | 9 |
| smoothstep `t*t*(3-2*t)` (86 copias de smooth/ease) | 86 | 9 |
| rutas absolutas `C:\` | 76 | 7 |
| cadencia "a dos" (12 dibujos/s) | 75 | 11 |
| `nb_frames` para verificar cuadros | 71 | 10 |
| parpadeo | 68 | 10 |
| rife (intermedios) | 45 | 8 |
| grabCut (mates) | 43 | 7 |
| faster-whisper | 33 | 7 |
| flujo espectral / ataques | 27 | 8 |
| Blender (bpy) | 291 | 5 |
| API de imágenes OpenAI | 8 | 2 (más "ImageGen integrado" en hojas) |

## Lo que es propio de cada canción (y debe seguir siéndolo)
Contornos, puntos de malla y coordenadas de cada dibujo; curvas de actuación (mirada, respiración,
inclinación); el gesto musical concreto (rasgueo de George, timbre de Paul, bigote de Ringo); la dirección de
arte (rojo de Lucy, teletexto, títeres); el texto de dirección y el copy.
