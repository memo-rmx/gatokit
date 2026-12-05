"""Luz y sombras simples sobre la pintura.

Extraído de: weeps/corto-v01/acustica/plano.py (sombra de contacto proyectada desde el alfa
desplazado y desenfocado), real-love-placas/registro.py (sombra elíptica de un pie de micrófono).
"""
from __future__ import annotations
import numpy as np
import cv2


def sombra_proyectada(alfa, dx=4, dy=11, desenfoque=9.0):
    """Sombra suave a partir del alfa de un objeto, desplazada (dx, dy). Devuelve float 0..1."""
    h, w = alfa.shape[:2]
    cast = cv2.warpAffine(np.float32(alfa), np.float32([[1, 0, dx], [0, 1, dy]]), (w, h))
    return cv2.GaussianBlur(cast, (0, 0), desenfoque)


def oscurecer(fondo, sombra, fuerza=.29):
    """Multiplica el fondo por (1 - fuerza*sombra)."""
    return fondo.astype(np.float32) * (1. - fuerza * sombra[:, :, None])


def sombra_eliptica(forma, centro, radios, fuerza=.5, desenfoque=5):
    """Mancha elíptica de contacto (pie de un objeto sobre el piso). float 0..1."""
    m = np.zeros(forma[:2], np.float32)
    cv2.ellipse(m, (int(centro[0]), int(centro[1])), (int(radios[0]), int(radios[1])), 0, 0, 360, fuerza, -1, cv2.LINE_AA)
    return cv2.GaussianBlur(m, (0, 0), desenfoque)


def obturador(capa_rgba, desplazamiento, peso=None):
    """Desenfoque de movimiento corto en la dirección del gesto (obturador físico de la púa).

    capa_rgba: float32 HxWx4 premultiplicada; desplazamiento: (dx, dy) en px por medio cuadro.
    peso: HxWx1 0..1 para limitarlo a la parte que se mueve.
    """
    dx, dy = desplazamiento
    half = int(np.ceil(max(abs(dx), abs(dy)))) + 1
    if half <= 2:
        return capa_rgba
    k = np.zeros((2 * half + 1, 2 * half + 1), np.uint8)
    cv2.line(k, (round((half - dx) * 16), round((half - dy) * 16)), (round((half + dx) * 16), round((half + dy) * 16)), 255, 1, cv2.LINE_AA, shift=4)
    k = k.astype(np.float32) / k.sum()
    optico = cv2.filter2D(capa_rgba, -1, k, borderType=cv2.BORDER_REPLICATE)
    return capa_rgba + (optico - capa_rgba) * (1 if peso is None else peso)
