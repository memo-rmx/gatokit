"""Cámara y encuadre sobre ilustraciones fijas.

Extraído de: weeps/corto-v01/montar.py (crop por warpAffine con escala, resize Lanczos,
acercamientos interpolados con smoothstep, ventana fija registrada 9:16) y de la guía
'Corregir el encuadre de una toma aprobada' (no salir de la ilustración).
"""
from __future__ import annotations
import numpy as np
import cv2
from .tiempo import smooth

ANCHO, ALTO = 1080, 1920


def recortar(im, izquierda, arriba, ancho_fuente, salida=(ANCHO, ALTO), borde=cv2.BORDER_REPLICATE):
    """Ventana de `ancho_fuente` px desde (izquierda, arriba), escalada a la salida (crop de montar.py)."""
    escala = salida[0] / ancho_fuente
    M = np.float64([[escala, 0, -izquierda * escala], [0, escala, -arriba * escala]])
    return cv2.warpAffine(im, M, salida, flags=cv2.INTER_LANCZOS4, borderMode=borde)


def a_salida(im, salida=(ANCHO, ALTO)):
    return cv2.resize(im, salida, interpolation=cv2.INTER_LANCZOS4)


def ventana_fija(im, y0, y1, x0, x1, salida=(ANCHO, ALTO)):
    """Recorta una ventana registrada a resolución de origen y luego escala (acústica cerrada v03)."""
    return a_salida(im[y0:y1, x0:x1], salida)


def movimiento(f, inicio, duracion, desde, hasta):
    """Interpola una caja (izq, arriba, ancho) entre dos posiciones con smoothstep."""
    t = smooth((f - inicio) / duracion)
    d, h = np.float64(desde), np.float64(hasta)
    return tuple(d + (h - d) * t)


def sale_de_la_imagen(caja, forma_fuente, salida=(ANCHO, ALTO), margen=1.0):
    """True si la ventana (izq, arriba, ancho) se sale de la ilustración (estiraría bordes)."""
    izq, arr, ancho = caja
    alto = ancho * salida[1] / salida[0]
    H, W = forma_fuente[:2]
    return izq < -margen or arr < -margen or izq + ancho > W + margen or arr + alto > H + margen


def revisar_recorrido(cajas, forma_fuente, salida=(ANCHO, ALTO)):
    """Devuelve los índices de cuadro donde la cámara se sale (revisar los cuatro bordes en todo el recorrido)."""
    return [i for i, c in enumerate(cajas) if sale_de_la_imagen(c, forma_fuente, salida)]


class Camara:
    """Cámara declarativa: lista de claves (cuadro, izq, arriba, ancho) interpoladas con smoothstep."""
    def __init__(self, claves, salida=(ANCHO, ALTO)):
        self.claves = sorted(claves)
        self.salida = salida

    def caja(self, f):
        c = self.claves
        if f <= c[0][0]:
            return c[0][1:]
        for a, b in zip(c, c[1:]):
            if a[0] <= f <= b[0]:
                return movimiento(f, a[0], b[0] - a[0], a[1:], b[1:])
        return c[-1][1:]

    def __call__(self, im, f):
        return recortar(im, *self.caja(f), salida=self.salida)
