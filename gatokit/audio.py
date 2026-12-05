"""Audio: recortes exactos, flujo espectral, ataques y alineación de relojes.

Extraído de: uncle-albert/corto-v03/objetos/objetos.py (source_audio/snap: llevar una marca al
ataque más cercano por flujo espectral), tmp/weeps-audio/mapeo.py (flujo por bandas y búsqueda del
desplazamiento MIDI↔FLAC), Direccion.md de Weeps (recorte en muestras con 28 ms de entrada y 462 ms de salida).
"""
from __future__ import annotations
import subprocess
from pathlib import Path
import numpy as np


def leer_pcm(ruta, inicio=0., duracion=None, tasa=22050, canales=1):
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{inicio}", "-i", str(ruta)]
    if duracion is not None:
        cmd += ["-t", f"{duracion}"]
    cmd += ["-vn", "-ac", str(canales), "-ar", str(tasa), "-f", "f32le", "-"]
    y = np.frombuffer(subprocess.check_output(cmd), "<f4")
    return (y.reshape(-1, canales) if canales > 1 else y), tasa


def flujo_espectral(y, tasa, ventana=1024, salto=128, banda=(300, 1800)):
    """Flujo espectral positivo en una banda. Devuelve (reloj_s, flujo)."""
    w = np.lib.stride_tricks.sliding_window_view(y, ventana)[::salto]
    esp = np.abs(np.fft.rfft(w * np.hanning(ventana)))
    freq = np.fft.rfftfreq(ventana, 1 / tasa)
    b = esp[:, (freq > banda[0]) & (freq < banda[1])]
    flujo = np.maximum(0, b[2:] - b[:-2]).sum(axis=1)
    reloj = (np.arange(len(flujo)) * salto + ventana * 5 // 8) / tasa
    return reloj, flujo


def ajustador(reloj, flujo, tolerancia=.075):
    """Devuelve snap(t): mueve una marca al pico de flujo dentro de ±tolerancia s."""
    def snap(t):
        r = (reloj >= t - tolerancia) & (reloj <= t + tolerancia)
        return float(reloj[r][np.argmax(flujo[r])]) if r.any() else float(t)
    return snap


def estimar_desplazamiento(eventos, reloj, flujo, rango=(-8., 8.), paso=.005):
    """Desplazamiento d que maximiza el flujo en (eventos + d). Para alinear MIDI/juego con el audio."""
    tasa = 1 / (reloj[1] - reloj[0])
    offs = np.arange(rango[0], rango[1], paso)
    idx = np.rint((offs[:, None] + np.asarray(eventos)[None, :] - reloj[0]) * tasa).astype(int)
    idx = np.clip(idx, 0, len(flujo) - 1)
    score = flujo[idx].mean(axis=1)
    return float(offs[int(np.argmax(score))]), float((score.max() - score.mean()) / (score.std() + 1e-9))


def recortar(fuente, salida, inicio, fin, entrada_ms=28, salida_ms=462, codec=None):
    """Recorta [inicio, fin) s con fundidos cortos, sin cambiar tono, tempo ni balance."""
    dur = fin - inicio
    af = f"afade=t=in:d={entrada_ms/1000},afade=t=out:st={dur - salida_ms/1000}:d={salida_ms/1000}"
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", f"{inicio}", "-t", f"{dur}", "-i", str(fuente), "-af", af]
    if codec or Path(salida).suffix in (".m4a", ".mp4"):
        cmd += ["-c:a", codec or "aac", "-b:a", "320k"]
    subprocess.run(cmd + [str(salida)], check=True)
    return Path(salida)
