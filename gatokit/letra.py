"""La letra como capa de tinta aparte.

Extraído de: uncle-albert/corto-v03/montar.py (ink_reel: exposiciones.json con celdas RGBA a 12
dibujos/s sobre 24 fps, compuesta con overlay alfa sobre el máster aprobado) y letra/estampar.py.
Formato compatible: {"size":[w,h], "fps":24, "drawing_fps":12, "exposures":[{start,end,path,rect}]}.
"""
from __future__ import annotations
import json
from functools import lru_cache
from pathlib import Path
import numpy as np
import cv2
from .alfa import over


class CapaTinta:
    def __init__(self, exposiciones_json, salida=None):
        self.ruta = Path(exposiciones_json)
        self.datos = json.loads(self.ruta.read_text(encoding="utf-8"))
        self.tam = tuple(self.datos["size"])
        self.salida = salida or self.tam
        self.exp = self.datos["exposures"]
        self._validar()

    def _validar(self):
        fin = self.exp[0]["start"] if self.exp else 0
        for e in self.exp:
            if e["start"] != fin:
                raise ValueError(f"Hueco en la capa de tinta en el cuadro {fin}")
            fin = e["end"]

    @lru_cache(maxsize=64)
    def _celda(self, path):
        from PIL import Image
        return np.asarray(Image.open(self.ruta.parent / path).convert("RGBA"))

    def exposicion(self, f):
        for e in self.exp:
            if e["start"] <= f < e["end"]:
                return e
        return None

    def rgba(self, f):
        """Lienzo RGBA del cuadro f a tamaño de salida (transparente si no hay tinta)."""
        w, h = self.tam
        lienzo = np.zeros((h, w, 4), np.uint8)
        e = self.exposicion(f)
        if e and e.get("path"):
            c = self._celda(e["path"]); x, y = e["rect"][:2]
            lienzo[y:y + c.shape[0], x:x + c.shape[1]] = c[:h - y, :w - x]
        if self.salida != self.tam:
            lienzo = cv2.resize(lienzo, self.salida, interpolation=cv2.INTER_LANCZOS4)
        return lienzo

    def sobre(self, imagen, f):
        """Compone la tinta del cuadro f sobre `imagen` (in situ)."""
        return over(imagen, self.rgba(f), 0, 0)


def exposiciones_desde_frases(frases, total, celdas, a_dos=True):
    """Genera exposiciones a partir de [(inicio, fin, 'celdas/x.png', [x,y,w,h])] rellenando huecos."""
    out, f = [], 0
    for a, b, path, rect in sorted(frases):
        if a_dos:
            a, b = a - a % 2, b - b % 2
        if a > f:
            out.append({"start": f, "end": a, "path": None, "rect": None})
        out.append({"start": a, "end": b, "path": path, "rect": rect}); f = b
    if f < total:
        out.append({"start": f, "end": total, "path": None, "rect": None})
    return out
