"""Efectos de base, para planos por capas. Todos son opcionales y reemplazables desde la canción."""
from functools import lru_cache
import numpy as np
import cv2
from gatokit.registro import efecto
from gatokit import alfa, camara, tiempo
from gatokit.letra import CapaTinta


@lru_cache(maxsize=32)
def _leer(ruta, rgba=False):
    from PIL import Image
    im = Image.open(ruta).convert("RGBA" if rgba else "RGB")
    a = np.asarray(im)
    return a[:, :, [2, 1, 0, 3]] if rgba else a[:, :, ::-1].copy()


@efecto("fondo")
def fondo(img, f, ctx, imagen=None, color=(0, 0, 0), camara_claves=None):
    """Pinta una imagen (o color BGR) de fondo; con camara_claves [[f, izq, arriba, ancho], ...] la encuadra."""
    if imagen is None:
        img[:] = color; return img
    src = _leer(str(imagen))
    if camara_claves:
        return camara.Camara([tuple(c) for c in camara_claves], (ctx.ancho, ctx.alto))(src, f)
    return camara.a_salida(src, (ctx.ancho, ctx.alto))


@efecto("sprite")
def sprite(img, f, ctx, imagen=None, carpeta=None, poses=None, x=0, y=0, ancho=None):
    """Pega una pose RGBA. Con `carpeta` (hoja con registro.json) y `poses` [[cuadro, indice], ...] la retiene."""
    if carpeta:
        from gatokit.hojas import Hoja
        hoja = ctx.cache.setdefault(("hoja", carpeta), Hoja(carpeta))
        rgba = hoja.pose(tiempo.retener(poses or [[0, 0]], f))[:, :, [2, 1, 0, 3]]
    else:
        rgba = _leer(str(imagen), True)
    if ancho:
        rgba = alfa.redimensionar_rgba(np.ascontiguousarray(rgba), int(ancho))
    return alfa.over(img, rgba, x, y)


@efecto("tinta")
def tinta(img, f, ctx, exposiciones=None):
    """Capa de letra/tinta desde exposiciones.json (12 dibujos/s)."""
    capa = ctx.cache.setdefault(("tinta", exposiciones), CapaTinta(exposiciones, (ctx.ancho, ctx.alto)))
    rgba = capa.rgba(f)
    return alfa.over(img, rgba[:, :, [2, 1, 0, 3]], 0, 0)


@efecto("grano")
def grano(img, f, ctx, fuerza=6.0, semilla=0):
    """Grano de película determinista por cuadro."""
    rng = np.random.default_rng(semilla + f)
    g = rng.normal(0, fuerza, img.shape[:2]).astype(np.float32)[:, :, None]
    return alfa.bytes8(img.astype(np.float32) + g)


@efecto("vineta")
def vineta(img, f, ctx, fuerza=.35):
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    m = 1 - fuerza * tiempo.smooth((r - .6) / .8)
    return alfa.bytes8(img * m[:, :, None])


@efecto("texto")
def texto(img, f, ctx, texto="", x=60, y=200, escala=2.0, color=(255, 255, 255), grosor=3, aparece=None, dura=None):
    """Rótulo provisional (placa de prueba). aparece/dura en cuadros globales."""
    if aparece is not None and not (aparece <= f < aparece + (dura or 10 ** 9)):
        return img
    cv2.putText(img, texto, (int(x), int(y)), cv2.FONT_HERSHEY_DUPLEX, escala, tuple(color), grosor, cv2.LINE_AA)
    return img
