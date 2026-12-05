# Promovido al kit el 2026-12-04 desde mezcla/ideas/notas_que_viajan.py
"""Idea suelta: notas de tinta que nacen en un punto y viajan escalonadas (Real Love · El silbido).

No importa nada de gatokit: basta con definir aplicar(imagen, f, ctx, **params).
"""
import numpy as np
import cv2


def aplicar(imagen, f, ctx, desde=(0, 0), hasta=(100, 100), cantidad=3, separacion=6, vida=30, color=(40, 40, 210)):
    t0 = ctx.inicio
    for k in range(cantidad):
        edad = f - t0 - k * separacion
        if not 0 <= edad < vida:
            continue
        u = edad / vida
        u = u * u * (3 - 2 * u)
        x = desde[0] + (hasta[0] - desde[0]) * u + 18 * np.sin(edad / 3 + k)
        y = desde[1] + (hasta[1] - desde[1]) * u
        a = 1 - max(0, (edad - vida * .7) / (vida * .3))
        capa = imagen.copy()
        cv2.ellipse(capa, (int(x), int(y)), (14, 10), -20, 0, 360, color, -1, cv2.LINE_AA)
        cv2.line(capa, (int(x) + 12, int(y)), (int(x) + 12, int(y) - 44), color, 3, cv2.LINE_AA)
        imagen[:] = cv2.addWeighted(capa, a, imagen, 1 - a, 0)
    return imagen
