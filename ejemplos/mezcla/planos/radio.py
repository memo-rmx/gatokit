"""Plano libre nuevo: una radio que tiembla con cada golpe. Usa sólo una función del kit (sacudida)."""
import numpy as np
import cv2
from gatokit.inercia import sacudida

GOLPES = [(0.3, 1.0), (0.8, .7), (1.25, 1.1)]


def cuadro(f, ctx):
    img = np.full((ctx.alto, ctx.ancho, 3), (45, 70, 95), np.uint8)
    ang = sacudida(ctx.t(f), GOLPES)
    caja = cv2.boxPoints(((ctx.ancho / 2, ctx.alto / 2), (300, 180), ang))
    cv2.fillPoly(img, [np.int32(caja)], (30, 40, 150), cv2.LINE_AA)
    cv2.circle(img, (ctx.ancho // 2 + 70, ctx.alto // 2), 45, (200, 200, 200), 4, cv2.LINE_AA)
    return img  # escape a numpy: cualquier array HxWx3 vale
