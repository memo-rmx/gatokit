"""Párpados y mirada.

Extraído de: uncle-albert/corto-v03/objetos/gestos.py (cerrar_perfil: el párpado superior baja hasta
la costura curva con nudos interpolados) y actuacion_george.py (parpadeo desde la curva 'lids' del juego,
apagado en tramos donde no debe parpadear).
"""
from __future__ import annotations
import numpy as np
import cv2
from .tiempo import normalizar


def curva_parpadeo(valores, maximo=255, apagar=()):
    """Curva 0..1 de parpadeo desde datos (0..255). `apagar`: rangos [(a,b)] sin parpadeo."""
    c = normalizar(valores, maximo)
    F = np.arange(len(c))
    for a, b in apagar:
        c[(F > a) & (F < b)] = 0.
    return c


def parpadeos_regulares(n, cada=96, duracion=5, fase=17):
    """Parpadeo genérico si no hay datos: un cierre suave cada `cada` cuadros."""
    F = np.arange(n)
    pos = (F - fase) % cada
    return np.clip(1 - np.abs(pos - duracion / 2) / (duracion / 2), 0, 1)


def cerrar_parpado(imagen, nudos, cantidad, caja, ancla=12):
    """Baja el párpado superior hacia el inferior (remap vertical por columnas). In situ.

    nudos: [[x, y_superior, y_inferior], ...] en coordenadas de imagen; caja: (x0, x1, y0, y1).
    """
    x0, x1, y0, y1 = caja
    img = imagen[y0:y1, x0:x1]
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    k = np.float32(nudos)
    arriba = np.interp(xx[0], k[:, 0], k[:, 1]).astype(np.float32)
    abajo = np.interp(xx[0], k[:, 0], k[:, 2]).astype(np.float32)
    esquina = np.clip(np.minimum(xx[0] - k[0, 0], k[-1, 0] - xx[0]) / 1.7, 0, 1)
    objetivo = arriba + (abajo - arriba + 1) * cantidad * esquina
    base = arriba - ancla
    # Entre `base` y `objetivo` se estira la piel del párpado; debajo se muestrea el borde.
    t = np.clip((yy - base) / np.maximum(objetivo - base, 1e-3), 0, 1)
    src_y = np.where(yy < base, yy, np.where(yy < objetivo, base + t * (arriba - base), yy))
    imagen[y0:y1, x0:x1] = cv2.remap(img, xx - x0, src_y - y0, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return imagen
