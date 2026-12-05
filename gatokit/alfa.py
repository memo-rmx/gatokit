"""Composición con alfa, mates y recortes.

Extraído de: im-the-greatest/espejo-v02/montaje.py (over, resize premultiplicado),
weeps/ensayo-v01/george/actuar.py (mat, bytes8), weeps/corto-v01/acustica/plano.py (mate con grabCut),
real-love-placas/registro.py (desmezcla de placa de color clave → RGBA, recorte exacto 9:16).
'alpha over' aparece en 248 archivos de 10 canciones.
"""
from __future__ import annotations
import numpy as np
import cv2


def bytes8(a):
    return np.clip(np.rint(a), 0, 255).astype(np.uint8)


def over(destino, rgba, x, y):
    """Pega una imagen RGBA (uint8) sobre `destino` (RGB/BGR uint8) en (x, y), recortando bordes. In situ."""
    H, W = destino.shape[:2]
    x, y = int(round(x)), int(round(y))
    hi, wi = rgba.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + wi), min(H, y + hi)
    if x1 <= x0 or y1 <= y0:
        return destino
    parche = rgba[y0 - y:y1 - y, x0 - x:x1 - x]
    a = parche[:, :, 3:4].astype(np.float32) / 255
    destino[y0:y1, x0:x1] = (parche[:, :, :3] * a + destino[y0:y1, x0:x1] * (1 - a)).round().astype(np.uint8)
    return destino


def mezclar(fondo, frente, alfa):
    """fondo*(1-a) + frente*a con alfa float 0..1 (HxW o HxWx1)."""
    a = alfa if alfa.ndim == 3 else alfa[:, :, None]
    return bytes8(fondo.astype(np.float32) * (1 - a) + frente.astype(np.float32) * a)


def redimensionar_rgba(rgba, ancho):
    """Reescala RGBA premultiplicando (evita bordes oscuros en pelo/lana)."""
    from PIL import Image
    im = Image.fromarray(rgba, "RGBA").convert("RGBa")
    alto = round(im.height * ancho / im.width)
    return np.asarray(im.resize((ancho, alto), Image.Resampling.LANCZOS).convert("RGBA"))


def mate_poligono(forma, vertices, desenfoque=0.0):
    """Máscara float 0..1 a partir de un polígono antialias, opcionalmente desenfocada (mat)."""
    m = np.zeros(forma[:2], np.uint8)
    cv2.fillPoly(m, [np.int32(np.rint(vertices))], 255, lineType=cv2.LINE_AA)
    m = m.astype(np.float32) / 255
    return cv2.GaussianBlur(m, (0, 0), desenfoque) if desenfoque else m


def mate_grabcut(imagen, poligono, dilatar=19, erosionar=15, iteraciones=4, semilla=68, suavizado=.65,
                 huecos=(), seguros=(), region=None):
    """Mate suave con grabCut desde un contorno aproximado (técnica de la mano en la acústica).

    huecos: polígonos que deben quedar fuera; seguros: polígonos forzados como frente;
    region: slice (np.s_[y0:y1, x0:x1]) donde correr grabCut; el mate devuelto tiene ese tamaño.
    """
    h, w = imagen.shape[:2]
    duro = np.zeros((h, w), np.uint8)
    cv2.fillPoly(duro, [np.int32(np.rint(4 * np.float32(poligono)))], 255, cv2.LINE_AA, shift=2)
    for p in huecos:
        cv2.fillPoly(duro, [np.int32(np.rint(4 * np.float32(p)))], 0, cv2.LINE_AA, shift=2)
    afuera = cv2.dilate(duro, np.ones((dilatar, dilatar), np.uint8))
    adentro = cv2.erode(duro, np.ones((erosionar, erosionar), np.uint8))
    mask = np.where(duro > 128, cv2.GC_PR_FGD, cv2.GC_PR_BGD).astype(np.uint8)
    mask[afuera == 0] = cv2.GC_BGD
    mask[adentro == 255] = cv2.GC_FGD
    for p in seguros:
        cv2.fillPoly(mask, [np.int32(np.rint(4 * np.float32(p)))], cv2.GC_FGD, cv2.LINE_8, shift=2)
    if region is not None:
        mask = mask[region].copy(); imagen = imagen[region]
    cv2.setRNGSeed(semilla)
    cv2.grabCut(imagen, mask, None, np.zeros((1, 65)), np.zeros((1, 65)), iteraciones, cv2.GC_INIT_WITH_MASK)
    return cv2.GaussianBlur(np.float32(mask % 2), (0, 0), suavizado)


def quitar_clave(rgb, clave=None, umbral=3.0):
    """Extrae un objeto de una placa de color clave (magenta) conservando el antialias.

    Devuelve RGBA uint8 recortado al objeto mayor. (registro.py de Real Love: micrófono.)
    """
    a = rgb.astype(np.float32)
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    mag = (R - G > 60) & (B - G > 40) & (R > 116) & (B > 75)
    clave = np.median(a[mag], axis=0) if clave is None else np.float32(clave)
    rosa = np.minimum(R - G, B - G)
    fondo = min(clave[0] - clave[1], clave[2] - clave[1])
    alfa = 1 - np.clip((rosa - umbral) / (fondo - umbral), 0, 1)
    binario = (alfa > .40).astype(np.uint8)
    n, etiquetas, stats, _ = cv2.connectedComponentsWithStats(binario)
    if n < 2:
        raise ValueError("No hay objeto sobre la placa de color clave")
    mayor = max(range(1, n), key=lambda j: stats[j, cv2.CC_STAT_AREA])
    alfa *= cv2.dilate((etiquetas == mayor).astype(np.uint8), np.ones((3, 3), np.uint8))
    alfa[alfa < .035] = 0
    pix = (a - (1 - alfa[..., None]) * clave) / np.maximum(alfa[..., None], .01)
    rgba = np.dstack((np.clip(pix, 0, 255).astype(np.uint8), np.rint(255 * alfa).astype(np.uint8)))
    ys, xs = np.nonzero(rgba[..., 3])
    return rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def recorte_9_16(ancho, alto, sesgo_y=.5):
    """Mayor caja 9:16 dentro de (ancho, alto), centrada en x y con sesgo vertical."""
    k = min(ancho // 9, alto // 16)
    cw, ch = 9 * k, 16 * k
    x, y = (ancho - cw) // 2, round((alto - ch) * sesgo_y)
    return x, y, x + cw, y + ch
