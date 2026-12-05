"""Plano libre de ejemplo. Puedes borrar todo y escribir lo que quieras: sólo hace falta cuadro(f, ctx)."""
import numpy as np
import cv2


def cuadro(f, ctx):
    img = np.full((ctx.alto, ctx.ancho, 3), (40, 30, 25), np.uint8)
    r = int(80 + 40 * np.sin(f / 6))
    cv2.circle(img, (ctx.ancho // 2, ctx.alto // 2), r, (60, 60, 200), -1, cv2.LINE_AA)
    return img
