"""Boca y labios: curvas de sincronía y morfología por malla.

Extraído de: weeps/corto-v01/george/actuacion_george.py (curvas jaw/lips/pucker desde la guía
por cuadro del juego, sobre de voz; clase Dibujo = mezcla de varias fotos de boca/párpado sobre una
malla triangulada) y weeps/ensayo-v01/george/actuar.py (mesh_sample), uncle-albert/corto-v03/objetos/gestos.py
(silbar: deformación local por remap para proyectar labios).
"""
from __future__ import annotations
import csv
import numpy as np
import cv2
from .tiempo import normalizar, smooth
from .alfa import mate_poligono, bytes8


def curvas_desde_csv(ruta, prefijo, columnas=("jaw_open", "m_lips_close", "r_mouth_pucker"), maximos=(244, 204, 166), voz=None):
    """Lee una guía de actuación por cuadro (CSV) y devuelve {'jaw','lips','pucker'} 0..1.

    Como en George: los labios cerrados frenan la mandíbula (jaw *= 1-.95*lips).
    """
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        filas = list(csv.DictReader(f))
    vals = [normalizar([float(r[prefijo + c]) for r in filas], m) for c, m in zip(columnas, maximos)]
    if voz is not None:
        vals = [v * voz for v in vals]
    jaw, lips, pucker = vals
    return {"jaw": jaw * (1 - .95 * lips), "lips": lips, "pucker": pucker}


def muestreo_malla(textura, src, dst, triangulos):
    """Mapa inverso por triángulos: lleva `textura` de los puntos src a dst (mesh_sample)."""
    h, w = textura.shape[:2]
    yy, xx = np.indices((h, w), np.float32)
    for ids in triangulos:
        a = np.float32(dst[ids]); b = np.float32(src[ids]); x, y, r, s = cv2.boundingRect(a)
        x = max(0, x); y = max(0, y); r = min(w - x, r + 1); s = min(h - y, s + 1)
        if r < 1 or s < 1:
            continue
        py, px = np.indices((s, r), np.float32); X = px + x; Y = py + y
        p1 = a[1] - a[0]; p2 = a[2] - a[0]; den = p1[0] * p2[1] - p1[1] * p2[0]
        if abs(den) < .002:
            continue
        u = ((X - a[0, 0]) * p2[1] - (Y - a[0, 1]) * p2[0]) / den
        v = (p1[0] * (Y - a[0, 1]) - p1[1] * (X - a[0, 0])) / den
        keep = (u >= -.0001) & (v >= -.0001) & (u + v <= 1.0001)
        for canal, i in ((xx, 0), (yy, 1)):
            arr = canal[y:y + s, x:x + r]
            arr[keep] = (b[0, i] + u[keep] * (b[1, i] - b[0, i]) + v[keep] * (b[2, i] - b[0, i]))
    return cv2.remap(textura, xx, yy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


class MorfoMalla:
    """Mezcla varias fotos de un rasgo (boca abierta/cerrada/redonda, párpado) sobre una malla.

    imagenes: lista de imágenes completas alineadas; rect: (x, y, w, h) del rasgo;
    formas: lista de arrays de puntos (uno por imagen, coordenadas de escena);
    contorno: polígono del mate; desenfoque del mate en px. (Clase `Dibujo` de George.)
    """
    def __init__(self, imagenes, rect, formas, contorno, desenfoque=3.):
        x, y, w, h = rect
        self.slice = np.s_[y:y + h, x:x + w]
        self.texturas = [v[self.slice].copy() for v in imagenes]
        borde = np.float32([(0, 0), (w // 2, 0), (w - 1, 0), (w - 1, h // 2), (w - 1, h - 1), (w // 2, h - 1), (0, h - 1), (0, h // 2)])
        self.puntos = np.float32([np.vstack((borde, np.float32(s) - [x, y])) for s in formas])
        media = self.puntos.mean(axis=0)
        sub = cv2.Subdiv2D((-2, -2, w + 4, h + 4))
        for px, py in media:
            sub.insert((float(px), float(py)))
        self.tri = []
        for t in sub.getTriangleList().reshape(-1, 3, 2):
            d = np.linalg.norm(t[:, None, :] - media[None, :, :], axis=2)
            if d.min(axis=1).max() < .10:
                self.tri.append(d.argmin(axis=1))
        self.alfa = mate_poligono((h, w), np.float32(contorno) - [x, y], desenfoque)[:, :, None]
        self._ultimo = None

    def poner(self, cara, pesos):
        """Escribe en `cara` (in situ) la mezcla con `pesos` (uno por imagen). Cachea pesos iguales."""
        q = np.uint8(np.clip(np.rint(np.float64(pesos) * 255.), 0, 255))
        clave = tuple(q)
        if self._ultimo != clave:
            w = q.astype(np.float32); w /= max(w.sum(), 1e-6)
            dst = (self.puntos * w[:, None, None]).sum(axis=0)
            final = np.zeros_like(self.texturas[0], dtype=np.float32)
            for arte, src, mix in zip(self.texturas, self.puntos, w):
                if mix > .001:
                    if mix > .999:
                        final = arte.astype(np.float32); break
                    final += muestreo_malla(arte, src, dst, self.tri) * mix
            self._comp = final; self._ultimo = clave
        parte = cara[self.slice]
        parte[:] = bytes8(parte + (self._comp - parte) * self.alfa)
        return cara


def deformar_local(imagen, centro, radios, desplazar=(0., 0.), escala=(1., 1.), escala_px=1.0):
    """Deformación elíptica local por remap (proyectar/redondear labios, `silbar`). In situ.

    centro y radios en px de la imagen de origen (se multiplican por escala_px si la salida es otra resolución).
    """
    k = escala_px
    cx, cy = centro[0] * k, centro[1] * k
    rx, ry = radios
    x0, x1 = round(cx - rx * 1.1 * k), round(cx + rx * 1.1 * k + 1)
    y0, y1 = round(cy - ry * 1.25 * k), round(cy + ry * 1.25 * k + 1)
    img = imagen[y0:y1, x0:x1]
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx, dy = (xx - cx) / k, (yy - cy) / k
    w = (1 - smooth((np.sqrt((dx / rx) ** 2 + (dy / ry) ** 2) - .39) / .61)).astype(np.float32)
    sx = xx + ((dx - desplazar[0]) / escala[0] - dx) * k * w
    sy = yy + ((dy - desplazar[1]) / escala[1] - dy) * k * w
    imagen[y0:y1, x0:x1] = cv2.remap(img, sx - x0, sy - y0, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return imagen


def frases_a_apertura(t, frases, ataque=.17, suelta=.11, antes=.10):
    """Apertura 0..1 de labios en el tiempo t (s) dadas frases [(inicio, fin)] (fliscorno de Paul)."""
    for a, b in frases:
        if a - antes < t < b:
            return float(smooth((t - a + antes) / ataque) * (1 - smooth((t - b + suelta) / suelta)))
    return 0.
