"""Montaje: planos en orden + una sola mezcla de audio que corre a través de los cortes.

Extraído de: weeps/corto-v01/montar.py (assemble: ffconcat con duraciones exactas, verificación
de cuadros por plano, -c copy, audio de la mezcla aprobada, timescale 24000, faststart).
"""
from __future__ import annotations
import subprocess
from pathlib import Path
from .tiempo import validar_tramos, Tramo
from .render import renderizar_plano, contar_cuadros
from . import plano as _plano, registro


def planos_del_proyecto(proyecto):
    registro.cargar_cancion(proyecto)
    return [_plano.desde_config(e, proyecto) for e in proyecto.planos]


def montar(proyecto, planos=None, salida=None, audio="proyecto", forzar=False, recodificar=False, ganchos=()):
    """Renderiza (con caché) y une los planos. audio: 'proyecto' (mezcla de proyecto.toml), ruta o None."""
    planos = planos if planos is not None else planos_del_proyecto(proyecto)
    validar_tramos([Tramo(p.nombre, p.inicio, p.fin) for p in planos])
    partes = []
    for p in planos:
        ruta, _ = renderizar_plano(p, proyecto, forzar=forzar, ganchos=ganchos)
        n = contar_cuadros(ruta)
        if n != p.fin - p.inicio:
            raise ValueError(f"{p.nombre}: {n} frente a {p.fin - p.inicio}")
        partes.append(f"file '{ruta.as_posix()}'\nduration {round((p.fin - p.inicio) / proyecto.fps, 9)}")
    lista = proyecto.trabajo / "planos.ffconcat"
    lista.write_text("ffconcat version 1.0\n" + "\n".join(partes) + "\n", encoding="utf-8")
    salida = Path(salida) if salida else proyecto.final / f"{proyecto.nombre}.mp4"
    salida.parent.mkdir(parents=True, exist_ok=True)
    mezcla = proyecto.mezcla if audio == "proyecto" else (Path(audio) if audio else None)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lista)]
    if mezcla:
        cmd += ["-i", str(mezcla), "-map", "0:v:0", "-map", "1:a:0", "-shortest"]
    else:
        cmd += ["-map", "0:v:0"]
    if recodificar:
        c = proyecto.codificar
        cmd += ["-c:v", "libx264", "-crf", str(c["crf"]), "-preset", c["preset"], "-g", str(c["gop"]), "-pix_fmt", "yuv420p"]
    else:
        cmd += ["-c:v", "copy"]
    if mezcla:
        cmd += ["-c:a", "copy"] if Path(mezcla).suffix.lower() in (".m4a", ".aac", ".mp4") else ["-c:a", "aac", "-b:a", "320k"]
    cmd += ["-video_track_timescale", "24000", "-movie_timescale", "24000", "-movflags", "+faststart", str(salida)]
    subprocess.run(cmd, check=True)
    total = sum(p.fin - p.inicio for p in planos)
    n = contar_cuadros(salida, decodificar=True)
    if n != total:
        raise ValueError(f"Montaje con {n} cuadros, se esperaban {total}")
    return salida
