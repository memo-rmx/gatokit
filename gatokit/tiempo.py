"""Relojes, rangos de cuadros y curvas.

Extraído de: weeps/montar.py (smooth, tramos [a,b) exclusivos),
weeps/george/actuacion_george.py (curve por claves, normalized, sobres de voz),
uncle-albert/corto-v01/escora/animar.py (s(a,b,t)), im-the-greatest/espejo-v02 (hold),
weeps-audio/mapeo.py y Direccion.md (desplazamiento reloj juego→FLAC, muestras exactas).
La función `smooth` aparecía copiada 86 veces en 9 canciones.
"""
from __future__ import annotations
from bisect import bisect_right
from dataclasses import dataclass
import numpy as np


def smooth(t):
    """Smoothstep 0→1 (t*t*(3-2t)) con recorte. Acepta escalares o arrays."""
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


ease = smooth


def paso(a, b, t):
    """Transición suave entre los instantes a y b (s(a,b,t) de Uncle Albert)."""
    return smooth((np.asarray(t, float) - a) / (b - a))


def curva(claves, cuadros):
    """Interpola claves [(cuadro, valor), ...] con smoothstep entre claves (actuacion_george.curve)."""
    claves = np.asarray(claves, float)
    F = np.asarray(cuadros, float)
    i = np.clip(np.searchsorted(claves[:, 0], F, side="right") - 1, 0, len(claves) - 2)
    a, b = claves[i], claves[i + 1]
    t = smooth((F - a[:, 0]) / (b[:, 0] - a[:, 0]))
    return a[:, 1] + (b[:, 1] - a[:, 1]) * t


def retener(claves, f):
    """Valor de la última clave <= f (exposición sostenida, `hold` de El espejo)."""
    tiempos = [c[0] for c in claves]
    return claves[max(0, bisect_right(tiempos, f) - 1)][1]


def sobre(cuadros, frases):
    """Envolvente 0..1 a partir de frases [(inicio, subida, fin, caida)] (voz de George)."""
    F = np.asarray(cuadros, float)
    return sum(smooth((F - a) / r) * (1 - smooth((F - b) / c)) for a, r, b, c in frases)


def normalizar(valores, maximo, nucleo=(.13, .74, .13)):
    """Normaliza una curva 0..maximo y la suaviza con un núcleo de 3 (curvas lipsync 0-255)."""
    v = np.asarray(valores, float) / maximo
    return np.convolve(np.pad(v, 1, mode="edge"), nucleo, mode="valid").clip(0, 1)


def a_dos(f, inicio=0):
    """Cuadro del dibujo cuando se anima 'a dos' (12 dibujos/s sobre 24 fps)."""
    return f - ((f - inicio) % 2)


@dataclass
class Reloj:
    """Reloj de la película a `fps`, con un origen en segundos dentro del audio fuente.

    `desplazamiento` convierte otro reloj (p. ej. el MIDI del juego) al del audio:
    t_audio = t_otro + desplazamiento (en Weeps: -4,37 s).
    """
    fps: int = 24
    origen: float = 0.0
    desplazamiento: float = 0.0
    tasa_audio: int = 44100

    def segundos(self, f): return self.origen + np.asarray(f, float) / self.fps
    def cuadro(self, t): return np.rint((np.asarray(t, float) - self.origen) * self.fps).astype(int)
    def desde_otro(self, t_otro): return np.asarray(t_otro, float) + self.desplazamiento
    def muestras(self, inicio_s, fin_s):
        """Intervalo exacto de muestras [a, b) por canal (como en Direccion.md)."""
        return int(round(inicio_s * self.tasa_audio)), int(round(fin_s * self.tasa_audio))


@dataclass(frozen=True)
class Tramo:
    nombre: str
    inicio: int
    fin: int  # exclusivo

    @property
    def cuadros(self): return self.fin - self.inicio
    def contiene(self, f): return self.inicio <= f < self.fin


def validar_tramos(tramos, total=None, contiguos=True):
    """Comprueba que los tramos [a,b) sean crecientes, sin huecos y sumen `total`."""
    tramos = [t if isinstance(t, Tramo) else Tramo(*t) for t in tramos]
    for t in tramos:
        if t.fin <= t.inicio:
            raise ValueError(f"Tramo vacío o invertido: {t}")
    if contiguos:
        for a, b in zip(tramos, tramos[1:]):
            if a.fin != b.inicio:
                raise ValueError(f"Hueco o solape entre {a.nombre} ({a.fin}) y {b.nombre} ({b.inicio})")
    if total is not None and tramos and tramos[-1].fin - tramos[0].inicio != total:
        raise ValueError(f"Los tramos suman {tramos[-1].fin - tramos[0].inicio}, se esperaban {total}")
    return tramos
