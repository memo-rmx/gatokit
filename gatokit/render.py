"""Codificar cuadros numpy a MP4 con los mismos parámetros de los cortos aprobados.

Extraído de: weeps/corto-v01/montar.py (encode: rawvideo bgr24 por stdin → libx264 high 4.1,
crf 15, g 24, bt709 tv, timescale 24000; verificación de nb_frames por plano).
Mismo patrón en 115 archivos de 9 canciones.
"""
from __future__ import annotations
import json
import subprocess
from pathlib import Path
from .plano import contexto


def comando_x264(salida, ancho=1080, alto=1920, fps=24, crf=15, preset="fast", gop=24, perfil="high",
                 nivel="4.1", hilos=6, pix_entrada="bgr24", x264_params=None):
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-s", f"{ancho}x{alto}", "-pix_fmt", pix_entrada,
           "-framerate", str(fps), "-i", "pipe:0", "-an",
           "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
           "-colorspace", "bt709", "-color_range", "tv", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-c:v", "libx264", "-profile:v", perfil, "-level", nivel, "-preset", preset, "-crf", str(crf),
           "-threads", str(hilos), "-g", str(gop)]
    if x264_params:
        cmd += ["-x264-params", x264_params]
    return cmd + ["-video_track_timescale", "24000", "-movie_timescale", "24000", str(salida)]


def codificar(cuadros, salida, ancho=1080, alto=1920, fps=24, **opciones):
    """Escribe un iterable de cuadros HxWx3 uint8 (BGR) a `salida`. Devuelve el número de cuadros."""
    salida = Path(salida); salida.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.Popen(comando_x264(salida, ancho, alto, fps, **opciones), stdin=subprocess.PIPE)
    n = 0
    try:
        for img in cuadros:
            if img.shape != (alto, ancho, 3):
                raise ValueError(f"Cuadro {n}: {img.shape}, se esperaba {(alto, ancho, 3)}")
            p.stdin.write(img.tobytes()); n += 1
        p.stdin.close()
        if p.wait():
            raise RuntimeError(f"ffmpeg falló al escribir {salida}")
    finally:
        if p.poll() is None:
            p.kill()
    return n


def contar_cuadros(ruta, decodificar=False):
    if decodificar:
        out = subprocess.check_output(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                                       "stream=nb_read_frames", "-of", "default=nw=1:nk=1", str(ruta)])
    else:
        out = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                       "stream=nb_frames", "-of", "default=nw=1:nk=1", str(ruta)])
    return int(out.strip())


def cuadros_de_plano(plano, ctx):
    for f in range(plano.inicio, plano.fin):
        img = plano.cuadro(f, ctx)
        for gancho in ctx.crudo:
            r = gancho(img, f, ctx)
            img = img if r is None else r
        yield img


def renderizar_plano(plano, proyecto, salida=None, forzar=False, ganchos=()):
    """Renderiza un plano a `.trabajo/planos/<nombre>.mp4`, con caché por huella (código + assets + rango)."""
    carpeta = proyecto.trabajo / "planos"; carpeta.mkdir(parents=True, exist_ok=True)
    salida = Path(salida) if salida else carpeta / f"{plano.nombre}.mp4"
    meta = salida.with_suffix(".json")
    huella = plano.huella()
    if not forzar and salida.is_file() and meta.is_file():
        m = json.loads(meta.read_text())
        if m.get("huella") == huella and m.get("cuadros") == plano.fin - plano.inicio:
            return salida, False
    ctx = contexto(plano, proyecto); ctx.crudo.extend(ganchos)
    plano.preparar(ctx)
    if not plano.renderizar_directo(ctx, salida):
        codificar(cuadros_de_plano(plano, ctx), salida, proyecto.ancho, proyecto.alto, proyecto.fps, **proyecto.codificar)
    n = contar_cuadros(salida)
    if n != plano.fin - plano.inicio:
        raise ValueError(f"{plano.nombre}: {n} cuadros frente a {plano.fin - plano.inicio}")
    meta.write_text(json.dumps({"plano": plano.nombre, "inicio": plano.inicio, "fin": plano.fin, "cuadros": n, "huella": huella}, indent=1))
    return salida, True
